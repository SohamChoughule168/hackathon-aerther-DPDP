"""Redis fail-closed security checks, readiness probes, and Tesseract OCR PII-masking tests."""
from __future__ import annotations

import io
import os
import shutil
import uuid
from unittest.mock import patch

import httpx
import pytesseract
import pytest
import redis.exceptions
from fastapi import HTTPException
from PIL import Image, ImageDraw

from app.core.config import Settings
from app.core.pii_guard import ocr_and_redact_image_in_ram
from app.core.security import SecurityStore


class _BrokenRedisClient:
    """Simulate Redis network outage after startup to verify fail-closed security controls."""

    async def ping(self):
        raise redis.exceptions.ConnectionError("Simulated Redis outage")

    async def exists(self, *_args, **_kwargs):
        raise redis.exceptions.ConnectionError("Simulated Redis outage")

    async def set(self, *_args, **_kwargs):
        raise redis.exceptions.ConnectionError("Simulated Redis outage")

    async def setex(self, *_args, **_kwargs):
        raise redis.exceptions.ConnectionError("Simulated Redis outage")

    async def incr(self, *_args, **_kwargs):
        raise redis.exceptions.ConnectionError("Simulated Redis outage")

    async def get(self, *_args, **_kwargs):
        raise redis.exceptions.ConnectionError("Simulated Redis outage")

    async def aclose(self):
        return None


@pytest.mark.asyncio
async def test_redis_security_controls_fail_closed_when_unavailable():
    settings = Settings(app_env="test", redis_memory_fallback=False, redis_url="redis://127.0.0.1:6399/0")
    store = SecurityStore(settings)
    store.client = _BrokenRedisClient()
    store.using_memory_fallback = False

    # Every security-critical operation must raise 503 instead of failing open!
    for coro in (
        store.is_jti_denylisted("jti-123"),
        store.denylist_jti("jti-123", 60),
        store.claim_replay_nonce("ack:reliance", "nonce-123"),
        store.check_rate_limit("citizen:123", 100),
        store.get_idempotency_record("toggle:123", "idem-1"),
    ):
        with pytest.raises(HTTPException) as exc_info:
            await coro
        assert exc_info.value.status_code == 503
        assert exc_info.value.detail["error_code"] == "REDIS_SECURITY_BACKEND_UNAVAILABLE"

    ok, mode = await store.health_ok()
    assert ok is False
    assert mode == "unreachable"


@pytest.mark.asyncio
async def test_real_redis_replay_expiry_and_persistence_when_available():
    redis_url = os.environ.get("REDIS_URL", "")
    if os.environ.get("REDIS_MEMORY_FALLBACK", "true").lower() == "true" or not redis_url:
        pytest.skip("Live Redis 7 container not configured in local host test environment.")

    settings = Settings(app_env="test", redis_memory_fallback=False, redis_url=redis_url)
    store = SecurityStore(settings)
    await store.startup()
    try:
        assert store.using_memory_fallback is False
        ok, mode = await store.health_ok()
        assert ok is True
        assert mode == "redis-7"

        nonce = f"ci-nonce-{uuid.uuid4()}"
        assert await store.claim_replay_nonce("reliance", nonce, ttl_seconds=2) is True
        assert await store.claim_replay_nonce("reliance", nonce, ttl_seconds=2) is False

        # Reconnect fresh SecurityStore client (simulating client/worker restart against persistent Redis)
        store2 = SecurityStore(settings)
        await store2.startup()
        assert await store2.claim_replay_nonce("reliance", nonce, ttl_seconds=2) is False
        await store2.denylist_jti("restart-jti-check", 30)
        assert await store2.is_jti_denylisted("restart-jti-check") is True
        await store2.shutdown()
    finally:
        await store.shutdown()


@pytest.mark.asyncio
async def test_readiness_endpoint_and_correlation_id(aarav_client):
    client: httpx.AsyncClient = aarav_client["client"]
    resp = await client.get("/api/ready", headers={"X-Correlation-ID": "trace-phase4-ready"})
    assert resp.status_code == 200
    assert resp.headers.get("x-correlation-id") == "trace-phase4-ready"
    data = resp.json()
    assert data["ready"] is True
    assert data["database"] in ("sqlite", "postgresql")


def test_ocr_privacy_guard_fail_closed_and_box_redaction():
    img = Image.new("RGB", (500, 140), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "Mobile +919876543210\nPAN ABCDE1234F\nPre-ticked ads", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw_png = buf.getvalue()

    # 1. Fail closed when Tesseract runtime is missing
    with patch("pytesseract.get_languages", side_effect=pytesseract.TesseractNotFoundError()):
        with pytest.raises(HTTPException) as exc:
            ocr_and_redact_image_in_ram(raw_png)
        assert exc.value.status_code == 503
        assert exc.value.detail["error_code"] == "AI_PRIVACY_GUARD_UNAVAILABLE"

    # 2. Mocked OCR data verifies bounding boxes black out raw PII words in RAM
    mock_dict = {
        "text": ["Mobile", "9876543210", "PAN", "ABCDE1234F", "Pre-ticked", "ads"],
        "left": [10, 80, 10, 80, 10, 120],
        "top": [10, 10, 40, 40, 80, 80],
        "width": [50, 90, 40, 100, 90, 40],
        "height": [20, 20, 20, 20, 20, 20],
    }
    with patch("pytesseract.get_languages", return_value=["eng", "hin", "mar"]), patch(
        "pytesseract.image_to_data", return_value=mock_dict
    ):
        redacted_bytes, scrubbed_text, counts, langs = ocr_and_redact_image_in_ram(raw_png)
        assert langs == ["eng", "hin", "mar"]
        assert "9876543210" not in scrubbed_text
        assert "ABCDE1234F" not in scrubbed_text
        assert "[REDACTED_PHONE]" in scrubbed_text
        assert "[REDACTED_PAN]" in scrubbed_text
        assert counts["PHONE"] >= 1 and counts["PAN"] >= 1
        with Image.open(io.BytesIO(redacted_bytes)) as masked_img:
            # Verify black pixel mask covered the PAN bounding rectangle
            assert masked_img.getpixel((110, 50)) == (0, 0, 0)

    # 3. Live Tesseract runtime verification if binary exists (Ubuntu CI / Docker)
    if shutil.which("tesseract"):
        img_live = Image.new("RGB", (650, 180), color="white")
        d = ImageDraw.Draw(img_live)
        d.text((25, 30), "Phone 9876543210 PAN ABCDE1234F", fill="black")
        b = io.BytesIO()
        img_live.save(b, format="PNG")
        out_png, text_out, _cnts, active_langs = ocr_and_redact_image_in_ram(b.getvalue())
        assert {"eng", "hin", "mar"}.issubset(set(active_langs))
        assert "9876543210" not in text_out
        assert "ABCDE1234F" not in text_out
        assert len(out_png) > 0
