"""Independent Ed25519 manifest signer interface, software signer, and public-key rotation store."""
from __future__ import annotations

import base64
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import canonical_json_bytes
from app.db.base import utc_now
from app.db.models import AuditSigningKey


MANIFEST_SIG_DOMAIN = b"AETHER:MANIFEST_SIG:v1:"


class AuditManifestSigner(ABC):
    """Abstraction separating checkpoint signing from storage and allowing future KMS/HSM backends."""

    key_id: str
    signer_type: str
    trust_level: str
    public_key_b64: str

    @abstractmethod
    def sign_manifest(self, manifest: dict[str, Any]) -> str:
        """Return Base64 Ed25519 signature over domain-separated canonical manifest bytes."""

    @staticmethod
    def verify_manifest(
        manifest: dict[str, Any], signature_b64: str, public_key_b64: str
    ) -> bool:
        try:
            pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
            sig = base64.b64decode(signature_b64)
            msg = MANIFEST_SIG_DOMAIN + canonical_json_bytes(manifest)
            pub.verify(sig, msg)
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False


class Ed25519SoftwareSigner(AuditManifestSigner):
    """Environment/software Ed25519 signer (honestly marked as non-HSM/non-KMS software key)."""

    signer_type = "LOCAL_ED25519_SOFTWARE"

    def __init__(
        self,
        *,
        key_id: str,
        private_key_b64: str,
        public_key_b64: str,
        trust_level: str = "ENV_MANAGED_ED25519",
    ) -> None:
        self.key_id = key_id
        self._private_key_b64 = private_key_b64
        self.public_key_b64 = public_key_b64
        self.trust_level = trust_level

    def sign_manifest(self, manifest: dict[str, Any]) -> str:
        priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(self._private_key_b64))
        sig = priv.sign(MANIFEST_SIG_DOMAIN + canonical_json_bytes(manifest))
        return base64.b64encode(sig).decode("ascii")


def build_default_signer(settings: Settings) -> AuditManifestSigner:
    is_dev_fallback = settings.app_env.lower() in {"local", "dev", "development", "test"}
    trust = "DEV_SOFTWARE_KEY" if is_dev_fallback else "ENV_MANAGED_ED25519"
    return Ed25519SoftwareSigner(
        key_id=settings.receipt_key_id,
        private_key_b64=settings.receipt_ed25519_private_key,
        public_key_b64=settings.receipt_ed25519_public_key,
        trust_level=trust,
    )


def load_configured_public_keys(settings: Settings) -> dict[str, dict[str, Any]]:
    """Load public key metadata map without ever handling private keys in DB exports."""
    keys: dict[str, dict[str, Any]] = {
        settings.receipt_key_id: {
            "kid": settings.receipt_key_id,
            "public_key_b64": settings.receipt_ed25519_public_key,
            "status": "ACTIVE",
            "signer_type": "LOCAL_ED25519_SOFTWARE",
            "trust_level": "DEV_SOFTWARE_KEY"
            if settings.app_env.lower() in {"local", "dev", "development", "test"}
            else "ENV_MANAGED_ED25519",
        }
    }
    raw = (settings.audit_anchor_signing_public_keys_json or "").strip()
    if raw:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            for kid, entry in parsed.items():
                if isinstance(entry, str):
                    keys[str(kid)] = {
                        "kid": str(kid),
                        "public_key_b64": entry,
                        "status": "RETIRED_VERIFY_ONLY",
                        "signer_type": "LOCAL_ED25519_SOFTWARE",
                        "trust_level": "HISTORICAL_PUBLIC_KEY",
                    }
                elif isinstance(entry, dict) and entry.get("public_key_b64"):
                    keys[str(kid)] = {
                        "kid": str(kid),
                        "public_key_b64": str(entry["public_key_b64"]),
                        "status": str(entry.get("status", "RETIRED_VERIFY_ONLY")),
                        "signer_type": str(entry.get("signer_type", "LOCAL_ED25519_SOFTWARE")),
                        "trust_level": str(entry.get("trust_level", "HISTORICAL_PUBLIC_KEY")),
                        "valid_until": entry.get("valid_until"),
                    }
    return keys


async def ensure_signing_keys_seeded(
    db: AsyncSession, settings: Settings, signer: AuditManifestSigner | None = None
) -> None:
    """Register public-only Ed25519 key records (never private keys!) preserving historical rotation."""
    active_signer = signer or build_default_signer(settings)
    configured = load_configured_public_keys(settings)
    configured[active_signer.key_id] = {
        "kid": active_signer.key_id,
        "public_key_b64": active_signer.public_key_b64,
        "status": "ACTIVE",
        "signer_type": active_signer.signer_type,
        "trust_level": active_signer.trust_level,
    }
    now = utc_now()
    for kid, meta in configured.items():
        if not meta.get("public_key_b64"):
            continue
        existing = await db.get(AuditSigningKey, kid)
        if existing is None:
            valid_until = None
            if meta.get("valid_until"):
                try:
                    valid_until = datetime.fromisoformat(str(meta["valid_until"])).astimezone(
                        timezone.utc
                    )
                except ValueError:
                    valid_until = None
            db.add(
                AuditSigningKey(
                    kid=kid,
                    algorithm="Ed25519",
                    public_key_b64=meta["public_key_b64"],
                    signer_type=meta.get("signer_type", "LOCAL_ED25519_SOFTWARE"),
                    trust_level=meta.get("trust_level", "ENV_MANAGED_ED25519"),
                    status=meta.get("status", "ACTIVE"),
                    activated_at=now,
                    valid_until=valid_until,
                )
            )
    await db.flush()


async def get_all_public_key_map(db: AsyncSession, settings: Settings) -> dict[str, str]:
    """Return {kid: public_key_b64} including retired keys so old receipts & manifests always verify."""
    result: dict[str, str] = {}
    for kid, meta in load_configured_public_keys(settings).items():
        if meta.get("public_key_b64"):
            result[kid] = meta["public_key_b64"]
    rows = (await db.execute(select(AuditSigningKey))).scalars().all()
    for row in rows:
        if row.public_key_b64:
            result[row.kid] = row.public_key_b64
    return result


async def get_signing_key_status_map(
    db: AsyncSession, settings: Settings
) -> dict[str, dict[str, Any]]:
    rows = (await db.execute(select(AuditSigningKey))).scalars().all()
    out: dict[str, dict[str, Any]] = {}
    for k, meta in load_configured_public_keys(settings).items():
        out[k] = dict(meta)
    for row in rows:
        out[row.kid] = {
            "kid": row.kid,
            "algorithm": row.algorithm,
            "public_key_b64": row.public_key_b64,
            "signer_type": row.signer_type,
            "trust_level": row.trust_level,
            "status": row.status,
            "activated_at": row.activated_at.isoformat() if row.activated_at else None,
            "valid_until": row.valid_until.isoformat() if row.valid_until else None,
            "retired_at": row.retired_at.isoformat() if row.retired_at else None,
            "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        }
    return out
