from __future__ import annotations

import hashlib
import hmac
import re
import time
from typing import Tuple

from fastapi import HTTPException, status

from app.config import SimulatorSettings, TenantSlug

_SIG_PART_RE = re.compile(r"^([a-z0-9_]+)=(.+)$")
_TENANT_PREFIX = {"reliance": "REL", "best": "BST", "tata": "TAT"}

# Runtime revocation & grace tracking mirrored by Consent Manager key governance APIs
REVOKED_KIDS: set[str] = set()
EXTRA_INBOUND_KEYS: dict[tuple[str, str], str] = {}
ACTIVE_INBOUND_KID_OVERRIDE: dict[str, str] = {}


def parse_webhook_signature_header(header_value: str) -> tuple[int, str | None, str]:
    parts: dict[str, str] = {}
    for segment in header_value.split(","):
        segment = segment.strip()
        m = _SIG_PART_RE.match(segment)
        if m:
            parts[m.group(1)] = m.group(2).strip()
    if "t" not in parts or "v1" not in parts:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_WEBHOOK_SIGNATURE", "message": "Malformed X-Webhook-Signature header."},
        )
    try:
        ts = int(parts["t"])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_WEBHOOK_SIGNATURE", "message": "Invalid timestamp in signature."},
        ) from exc
    return ts, parts.get("kid"), parts["v1"]


def verify_outbound_signature(
    *,
    settings: SimulatorSettings,
    tenant: TenantSlug,
    raw_body: bytes,
    x_webhook_key_id: str | None,
    x_webhook_signature: str | None,
) -> Tuple[str, int]:
    if not x_webhook_signature or not x_webhook_key_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "MISSING_OR_INVALID_SIGNATURE", "message": "Missing webhook signature or key ID."},
        )

    ts, sig_kid, received_v1 = parse_webhook_signature_header(x_webhook_signature)
    if sig_kid and sig_kid != x_webhook_key_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_WEBHOOK_SIGNATURE", "message": "Header X-Webhook-Key-Id mismatch."},
        )

    if abs(int(time.time()) - ts) > settings.webhook_timestamp_tolerance_seconds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TIMESTAMP_OUT_OF_WINDOW", "message": "Webhook timestamp outside ±300s replay window."},
        )

    if x_webhook_key_id in REVOKED_KIDS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "KEY_REVOKED", "message": f"Webhook key '{x_webhook_key_id}' has been revoked."},
        )

    # Strict directional & tenant isolation: simulator ONLY accepts tenant's OUTBOUND keys.
    outbound_ring = settings.get_keyring(tenant, "OUTBOUND")
    secret = outbound_ring.get(x_webhook_key_id)
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_WEBHOOK_SIGNATURE", "message": "Unknown or wrong-direction webhook key ID."},
        )

    signed_payload = f"{ts}.".encode("utf-8") + raw_body
    expected_v1 = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_v1, received_v1.lower()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_WEBHOOK_SIGNATURE", "message": "HMAC-SHA256 signature verification failed."},
        )
    return x_webhook_key_id, ts


def sign_inbound_ack(
    *,
    settings: SimulatorSettings,
    tenant: TenantSlug,
    raw_body: bytes,
    corrupt_sig: bool = False,
) -> tuple[str, str]:
    override_kid = ACTIVE_INBOUND_KID_OVERRIDE.get(tenant)
    ring = settings.get_keyring(tenant, "INBOUND")
    for (t, k), s in EXTRA_INBOUND_KEYS.items():
        if t == tenant and k not in REVOKED_KIDS:
            ring[k] = s
    if override_kid and override_kid in ring and override_kid not in REVOKED_KIDS:
        kid, secret = override_kid, ring[override_kid]
    else:
        available = [k for k in sorted(ring.keys()) if k not in REVOKED_KIDS]
        if not available:
            kid, secret = settings.get_active_inbound_kid(tenant)
        else:
            kid = available[-1]
            secret = ring[kid]

    ts = int(time.time())
    signed_payload = f"{ts}.".encode("utf-8") + raw_body
    sig = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    if corrupt_sig:
        sig = ("0" if sig[0] != "0" else "1") + sig[1:]
    return kid, f"t={ts},kid={kid},v1={sig}"


def make_tx_ref(tenant: TenantSlug, seed_hex: str) -> str:
    prefix = _TENANT_PREFIX[tenant]
    date_part = time.strftime("%Y%m%d", time.gmtime())
    return f"SIM-{prefix}-{date_part}-{seed_hex[:6].upper()}"
