"""Cryptographic primitives, Redis/memory state, JWT isolation, CSRF, and rate limiting."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
import uuid
from typing import Any

import jwt
import redis.asyncio as aioredis
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from fakeredis import aioredis as fakeredis_aio
from fastapi import HTTPException, status

from app.core.config import Settings


_PHONE_RE = re.compile(r"^\+?91?0?([6-9]\d{9})$")


def normalize_indian_phone(raw_phone: str) -> str:
    """Normalize an Indian mobile number transiently to E.164 without storing it."""
    cleaned = re.sub(r"[\s\-()]", "", raw_phone.strip())
    match = _PHONE_RE.match(cleaned)
    if not match:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "INVALID_PHONE_FORMAT",
                "message": "Provide a valid 10-digit Indian mobile number.",
            },
        )
    return f"+91{match.group(1)}"


def compute_phone_hmac(normalized_phone: str, pepper_key: str) -> str:
    return hmac.new(
        pepper_key.encode("utf-8"),
        normalized_phone.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def compute_pairwise_subject_id(
    user_id: str, fiduciary_slug: str, pairwise_key: str
) -> str:
    msg = f"pairwise:{fiduciary_slug.lower()}:{user_id}".encode("utf-8")
    return hmac.new(pairwise_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def sha256_hex(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def compute_audit_event_hash(
    *,
    user_id: str,
    user_chain_seq: int,
    prev_event_hash: str | None,
    fiduciary_id: str | None,
    consent_id: str | None,
    action: str,
    prior_state: dict[str, Any] | None,
    new_state: dict[str, Any],
    notice_version_id: str | None,
    notice_snapshot_hash: str | None,
    created_at_iso: str,
) -> str:
    """Compute canonical SHA-256 chain hash bound per citizen."""
    anchor = prev_event_hash or f"GENESIS:{user_id}"
    body = canonical_json_bytes(
        {
            "user_id": user_id,
            "user_chain_seq": user_chain_seq,
            "prev_event_hash": anchor,
            "fiduciary_id": fiduciary_id,
            "consent_id": consent_id,
            "action": action,
            "prior_state": prior_state,
            "new_state": new_state,
            "notice_version_id": notice_version_id,
            "notice_snapshot_hash": notice_snapshot_hash,
            "created_at": created_at_iso,
        }
    )
    return hashlib.sha256(body).hexdigest()


def sign_ed25519_payload(payload: dict[str, Any], private_b64: str) -> str:
    priv_raw = base64.b64decode(private_b64)
    priv = Ed25519PrivateKey.from_private_bytes(priv_raw)
    sig = priv.sign(canonical_json_bytes(payload))
    return base64.b64encode(sig).decode("ascii")


def verify_ed25519_payload(
    payload: dict[str, Any], signature_b64: str, public_b64: str
) -> bool:
    try:
        pub_raw = base64.b64decode(public_b64)
        pub = Ed25519PublicKey.from_public_bytes(pub_raw)
        sig = base64.b64decode(signature_b64)
        pub.verify(sig, canonical_json_bytes(payload))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def create_citizen_jwt(
    *,
    user_id: str,
    display_alias: str,
    is_demo_user: bool,
    settings: Settings,
) -> tuple[str, str]:
    jti = str(uuid.uuid4())
    now = int(time.time())
    payload = {
        "iss": settings.jwt_issuer,
        "aud": "aether-citizen",
        "sub": user_id,
        "alias": display_alias,
        "is_demo": is_demo_user,
        "jti": jti,
        "iat": now,
        "exp": now + settings.citizen_jwt_ttl_seconds,
    }
    token = jwt.encode(
        payload, settings.citizen_jwt_signing_secret, algorithm="HS256"
    )
    return token, jti


def create_admin_jwt(
    *,
    operator_id: str,
    username: str,
    role: str,
    settings: Settings,
) -> tuple[str, str]:
    jti = str(uuid.uuid4())
    now = int(time.time())
    payload = {
        "iss": settings.jwt_issuer,
        "aud": "aether-admin",
        "sub": operator_id,
        "username": username,
        "role": role,
        "jti": jti,
        "iat": now,
        "exp": now + settings.admin_jwt_ttl_seconds,
    }
    token = jwt.encode(payload, settings.admin_jwt_signing_secret, algorithm="HS256")
    return token, jti


def decode_citizen_jwt(token: str, settings: Settings) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.citizen_jwt_signing_secret,
        algorithms=["HS256"],
        audience="aether-citizen",
        issuer=settings.jwt_issuer,
    )


def decode_admin_jwt(token: str, settings: Settings) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.admin_jwt_signing_secret,
        algorithms=["HS256"],
        audience="aether-admin",
        issuer=settings.jwt_issuer,
    )


def sign_webhook_body(secret: str, kid: str, raw_body: bytes, ts: int | None = None) -> tuple[str, int]:
    timestamp = ts if ts is not None else int(time.time())
    signed_content = f"{timestamp}.".encode("utf-8") + raw_body
    digest = hmac.new(secret.encode("utf-8"), signed_content, hashlib.sha256).hexdigest()
    return f"t={timestamp},kid={kid},v1={digest}", timestamp


def parse_webhook_signature_header(header_val: str) -> tuple[int, str | None, str]:
    parts: dict[str, str] = {}
    for item in header_val.split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            parts[k.strip()] = v.strip()
    if "t" not in parts or "v1" not in parts:
        raise ValueError("Malformed X-Webhook-Signature header")
    return int(parts["t"]), parts.get("kid"), parts["v1"]


class SecurityStore:
    """Async Redis / FakeRedis store for JWT denylists, replay nonces, idempotency, and rate limits."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client: Any = None
        self.using_memory_fallback = False

    def _new_redis_client(self, *, connect_timeout: float = 2.0) -> Any:
        return aioredis.from_url(
            self.settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=connect_timeout,
            socket_timeout=2.0,
            health_check_interval=15,
            retry_on_timeout=True,
            max_connections=32,
        )

    async def startup(self) -> None:
        if not self.settings.redis_memory_fallback:
            client = self._new_redis_client(connect_timeout=2.0)
            try:
                await client.ping()
                self.client = client
                self.using_memory_fallback = False
                return
            except Exception:
                # Never switch silently to FakeRedis when redis_memory_fallback=false;
                # keep pool client attached so transient Redis restarts recover automatically.
                self.client = client
                self.using_memory_fallback = False
                return
        else:
            # Try real Redis first if running locally; fall back cleanly to FakeRedis if absent.
            try:
                client = self._new_redis_client(connect_timeout=0.4)
                await client.ping()
                self.client = client
                self.using_memory_fallback = False
                return
            except Exception:
                pass
        self.client = fakeredis_aio.FakeRedis(encoding="utf-8", decode_responses=True)
        self.using_memory_fallback = True

    async def shutdown(self) -> None:
        if self.client is not None:
            await self.client.aclose()
            self.client = None

    def _fail_closed_redis(self, op: str, exc: Exception) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error_code": "REDIS_SECURITY_BACKEND_UNAVAILABLE",
                "message": (
                    f"Redis security backend unavailable during '{op}' ({type(exc).__name__}); "
                    "failing closed rather than bypassing security controls."
                ),
            },
        )

    async def denylist_jti(self, jti: str, ttl_seconds: int) -> None:
        if self.client is None:
            await self.startup()
        try:
            await self.client.setex(f"aether:denylist:jti:{jti}", max(ttl_seconds, 60), "revoked")
        except Exception as exc:
            if not self.using_memory_fallback:
                raise self._fail_closed_redis("denylist_jti", exc) from exc
            raise

    async def is_jti_denylisted(self, jti: str) -> bool:
        if self.client is None:
            await self.startup()
        try:
            return bool(await self.client.exists(f"aether:denylist:jti:{jti}"))
        except Exception as exc:
            if not self.using_memory_fallback:
                raise self._fail_closed_redis("is_jti_denylisted", exc) from exc
            raise

    async def claim_replay_nonce(self, namespace: str, nonce: str, ttl_seconds: int = 300) -> bool:
        if self.client is None:
            await self.startup()
        key = f"aether:replay:{namespace}:{nonce}"
        try:
            return bool(await self.client.set(key, "1", ex=ttl_seconds, nx=True))
        except Exception as exc:
            if not self.using_memory_fallback:
                raise self._fail_closed_redis("claim_replay_nonce", exc) from exc
            raise

    async def check_rate_limit(self, bucket: str, limit_per_min: int) -> bool:
        if self.client is None:
            await self.startup()
        minute_bucket = int(time.time() // 60)
        key = f"aether:rl:{bucket}:{minute_bucket}"
        try:
            count = await self.client.incr(key)
            if count == 1:
                await self.client.expire(key, 90)
            return int(count) <= limit_per_min
        except Exception as exc:
            if not self.using_memory_fallback:
                raise self._fail_closed_redis("check_rate_limit", exc) from exc
            raise

    async def get_idempotency_record(self, scope: str, key: str) -> dict[str, Any] | None:
        if self.client is None:
            await self.startup()
        try:
            raw = await self.client.get(f"aether:idem:{scope}:{key}")
            if not raw:
                return None
            return json.loads(raw)
        except Exception as exc:
            if not self.using_memory_fallback:
                raise self._fail_closed_redis("get_idempotency_record", exc) from exc
            raise

    async def set_idempotency_record(
        self, scope: str, key: str, body_hash: str, status_code: int, response_body: dict[str, Any], ttl_seconds: int = 86400
    ) -> None:
        if self.client is None:
            await self.startup()
        payload = json.dumps(
            {
                "body_hash": body_hash,
                "status_code": status_code,
                "response_body": response_body,
            }
        )
        try:
            await self.client.setex(f"aether:idem:{scope}:{key}", ttl_seconds, payload)
        except Exception as exc:
            if not self.using_memory_fallback:
                raise self._fail_closed_redis("set_idempotency_record", exc) from exc
            raise

    async def set_worker_heartbeat(
        self,
        worker_id: str,
        ttl_seconds: int = 45,
        *,
        anchor_provider: str | None = None,
        status_note: str = "healthy",
    ) -> None:
        if self.client is None:
            return
        try:
            await self.client.setex(
                "aether:worker:outbox:heartbeat",
                ttl_seconds,
                json.dumps(
                    {
                        "worker_id": worker_id,
                        "ts": int(time.time()),
                        "anchor_provider": anchor_provider,
                        "status": status_note,
                    }
                ),
            )
        except Exception:
            pass

    async def get_worker_heartbeat(self) -> dict[str, Any] | None:
        if self.client is None:
            return None
        try:
            raw = await self.client.get("aether:worker:outbox:heartbeat")
            if not raw:
                return None
            data = json.loads(raw)
            if isinstance(data, dict) and "ts" in data:
                age = max(0, int(time.time()) - int(data["ts"]))
                data["age_seconds"] = age
                data["healthy"] = age <= 30
            return data
        except Exception:
            return None

    async def health_ok(self) -> tuple[bool, str]:
        if self.client is None and not self.settings.redis_memory_fallback:
            self.client = self._new_redis_client(connect_timeout=1.5)
            self.using_memory_fallback = False
        if self.client is None:
            return False, "uninitialized"
        try:
            await self.client.ping()
            return True, "memory-fallback (dev/test only)" if self.using_memory_fallback else "redis-7"
        except Exception:
            return False, "unreachable"
