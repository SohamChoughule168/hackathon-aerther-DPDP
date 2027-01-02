"""Runtime configuration, security boundaries, and local/Docker service settings."""
from __future__ import annotations

import base64
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _is_placeholder(value: str | None) -> bool:
    if not value:
        return True
    upper = value.strip().upper()
    return upper.startswith("REPLACE_WITH") or upper.startswith("REPLACE_")


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "local"
    demo_mode_enabled: bool = True
    synthetic_demo_only: bool = True

    database_url: str = "sqlite+aiosqlite:///./aether_local.db"
    database_owner_url: str = ""
    redis_url: str = "redis://localhost:6379/0"
    redis_memory_fallback: bool = True

    citizen_jwt_signing_secret: str = ""
    admin_jwt_signing_secret: str = ""
    jwt_issuer: str = "aether-api"
    citizen_jwt_ttl_seconds: int = 7200
    admin_jwt_ttl_seconds: int = 3600

    phone_pepper_key_v1: str = ""
    active_phone_pepper_version: int = 1
    pairwise_subject_key: str = ""

    webhook_outbound_keys_reliance: str = (
        '{"rel-out-2027-01":"dev-rel-outbound-secret-key-01"}'
    )
    webhook_outbound_keys_best: str = (
        '{"best-out-2027-01":"dev-best-outbound-secret-key-01"}'
    )
    webhook_outbound_keys_tata: str = (
        '{"tata-out-2027-01":"dev-tata-outbound-secret-key-01"}'
    )

    webhook_inbound_keys_reliance: str = (
        '{"rel-in-2027-01":"dev-rel-inbound-secret-key-01"}'
    )
    webhook_inbound_keys_best: str = (
        '{"best-in-2027-01":"dev-best-inbound-secret-key-01"}'
    )
    webhook_inbound_keys_tata: str = (
        '{"tata-in-2027-01":"dev-tata-inbound-secret-key-01"}'
    )

    receipt_key_id: str = "rcpt-2027-01"
    receipt_ed25519_private_key: str = ""
    receipt_ed25519_public_key: str = ""
    audit_anchor_worm_uri: str = "local://simulated-checkpoint/aether-27"
    audit_anchor_provider: Literal["local_simulated", "gcs_worm"] = "local_simulated"
    audit_anchor_gcs_bucket: str = ""
    audit_anchor_gcs_prefix: str = "aether-audit-anchors"
    audit_anchor_gcs_region: str = "asia-south1"
    audit_anchor_gcs_project: str = ""
    audit_anchor_require_locked_retention: bool = True
    audit_anchor_min_retention_days: int = 2555
    audit_anchor_timeout_seconds: float = 15.0
    audit_anchor_max_retries: int = 5
    audit_anchor_batch_size: int = 1
    audit_anchor_cadence_seconds: int = 60
    audit_anchor_local_dir: str = ""
    audit_anchor_signing_public_keys_json: str = ""

    api_base_url: str = "http://localhost:8000"
    citizen_app_url: str = "http://localhost:3000"
    admin_app_url: str = "http://localhost:3001"
    fiduciary_simulator_base_url: str = "http://localhost:8001"
    cors_allowed_origins: str = (
        "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001"
    )

    admin_demo_username: str = "dpo_admin"
    admin_demo_password: str = "AetherDemoAdmin!2027"
    admin_auditor_username: str = "dpo_auditor"
    admin_auditor_password: str = "AetherDemoAuditor!2027"
    admin_viewer_username: str = "dpo_viewer"
    admin_viewer_password: str = "AetherDemoViewer!2027"

    # --- AI Document Intelligence & Provider Policy Gate (Backend Only) ---
    ai_provider: Literal["synthetic", "gemini"] = "synthetic"
    gemini_enabled: bool = False
    gemini_citizen_workflow_approved: bool = False
    gemini_api_key: str = ""
    gemini_model_id: str = "gemini-3.8-flash"
    gemini_tier_mode: str = "hackathon_synthetic_demo"
    ai_dpa_verified: bool = False
    ocr_pii_masking_enabled: bool = False
    ai_request_timeout_seconds: float = 15.0
    ai_max_retries: int = 2
    ai_concurrency_limit: int = 4
    ai_circuit_breaker_threshold: int = 3
    ai_circuit_breaker_cooldown_seconds: float = 60.0

    inline_outbox_dispatch: bool = True
    webhook_timestamp_tolerance_seconds: int = 300
    rate_limit_rpm_citizen: int = 120
    rate_limit_rpm_ai: int = 20

    # --- Phase 5C Resilience: DB Pools, Timeouts, Leases & Circuit Breakers ---
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_timeout_seconds: float = 5.0
    db_pool_recycle_seconds: int = 900
    db_statement_timeout_ms: int = 8000

    webhook_connect_timeout_seconds: float = 2.0
    webhook_read_timeout_seconds: float = 8.0
    webhook_dispatch_lease_seconds: int = 30
    webhook_concurrency_per_fiduciary: int = 4
    webhook_circuit_threshold: int = 3
    webhook_circuit_cooldown_seconds: float = 30.0

    audit_anchor_lease_seconds: int = 45
    audit_anchor_circuit_threshold: int = 3
    audit_anchor_circuit_cooldown_seconds: float = 60.0

    @field_validator("ai_provider", mode="before")
    @classmethod
    def _normalize_ai_provider(cls, value: Any) -> str:
        raw = str(value or "synthetic").strip().lower()
        if raw not in {"synthetic", "gemini"}:
            raise ValueError(
                f"Unsupported AI_PROVIDER '{raw}'; allowed values: 'synthetic', 'gemini'."
            )
        return raw

    @field_validator("audit_anchor_provider", mode="before")
    @classmethod
    def _normalize_anchor_provider(cls, value: Any) -> str:
        raw = str(value or "local_simulated").strip().lower()
        if raw not in {"local_simulated", "gcs_worm"}:
            raise ValueError(
                f"Unsupported AUDIT_ANCHOR_PROVIDER '{raw}'; allowed values: 'local_simulated', 'gcs_worm'."
            )
        return raw

    @field_validator("database_url", mode="before")
    @classmethod
    def _fallback_db_url(cls, value: Any) -> str:
        raw = str(value or "").strip()
        if not raw or "REPLACE_WITH" in raw:
            return "sqlite+aiosqlite:///./aether_local.db"
        return raw

    def model_post_init(self, __context: Any) -> None:
        is_nonprod = self.app_env.lower() in {"local", "dev", "development", "test"}
        if not is_nonprod:
            for field_name in (
                "citizen_jwt_signing_secret",
                "admin_jwt_signing_secret",
                "phone_pepper_key_v1",
                "pairwise_subject_key",
                "receipt_ed25519_private_key",
            ):
                if _is_placeholder(getattr(self, field_name)):
                    raise RuntimeError(
                        f"Missing required production security secret: {field_name}"
                    )
            if self.citizen_jwt_signing_secret == self.admin_jwt_signing_secret:
                raise RuntimeError("Citizen and Admin JWT secrets must be distinct.")
            if self.redis_memory_fallback:
                raise RuntimeError("REDIS_MEMORY_FALLBACK must be false in production.")
        else:
            if _is_placeholder(self.citizen_jwt_signing_secret):
                self.citizen_jwt_signing_secret = (
                    "dev-only-citizen-jwt-secret-aether-27-32bytes"
                )
            if _is_placeholder(self.admin_jwt_signing_secret):
                self.admin_jwt_signing_secret = (
                    "dev-only-admin-jwt-secret-aether-27-distinct"
                )
            if _is_placeholder(self.phone_pepper_key_v1):
                self.phone_pepper_key_v1 = "dev-only-phone-pepper-key-v1-aether27"
            if _is_placeholder(self.pairwise_subject_key):
                self.pairwise_subject_key = "dev-only-pairwise-subject-hmac-key-aether27"
            self._ensure_dev_ed25519_keys()

    def _ensure_dev_ed25519_keys(self) -> None:
        if not _is_placeholder(self.receipt_ed25519_private_key) and not _is_placeholder(
            self.receipt_ed25519_public_key
        ):
            return
        local_key_file = Path(".local_dev_ed25519.json")
        if self.app_env.lower() != "test" and local_key_file.exists():
            try:
                data = json.loads(local_key_file.read_text(encoding="utf-8"))
                self.receipt_ed25519_private_key = data["private_b64"]
                self.receipt_ed25519_public_key = data["public_b64"]
                return
            except Exception:
                pass
        priv = Ed25519PrivateKey.generate()
        priv_raw = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.receipt_ed25519_private_key = base64.b64encode(priv_raw).decode("ascii")
        self.receipt_ed25519_public_key = base64.b64encode(pub_raw).decode("ascii")
        if self.app_env.lower() != "test":
            try:
                local_key_file.write_text(
                    json.dumps(
                        {
                            "kid": self.receipt_key_id,
                            "private_b64": self.receipt_ed25519_private_key,
                            "public_b64": self.receipt_ed25519_public_key,
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            except OSError:
                pass

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    def get_keyring(self, slug: str, direction: str) -> dict[str, str]:
        slug_l = slug.lower().strip()
        dir_l = direction.upper().strip()
        attr_map = {
            ("reliance", "OUTBOUND"): self.webhook_outbound_keys_reliance,
            ("best", "OUTBOUND"): self.webhook_outbound_keys_best,
            ("tata", "OUTBOUND"): self.webhook_outbound_keys_tata,
            ("reliance", "INBOUND"): self.webhook_inbound_keys_reliance,
            ("best", "INBOUND"): self.webhook_inbound_keys_best,
            ("tata", "INBOUND"): self.webhook_inbound_keys_tata,
        }
        raw = attr_map.get((slug_l, dir_l), "{}")
        if _is_placeholder(raw) or "REPLACE_" in raw:
            return {
                f"{slug_l[:3]}-{'out' if dir_l == 'OUTBOUND' else 'in'}-2027-01": (
                    f"dev-{slug_l[:3]}-{'outbound' if dir_l == 'OUTBOUND' else 'inbound'}-secret-key-01"
                )
            }
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return {}
        return {str(k): str(v) for k, v in parsed.items()}

    def all_default_webhook_keys(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for slug in ("reliance", "best", "tata"):
            for direction in ("OUTBOUND", "INBOUND"):
                ring = self.get_keyring(slug, direction)
                for idx, (kid, _secret) in enumerate(ring.items()):
                    rows.append(
                        {
                            "fiduciary_slug": slug,
                            "direction": direction,
                            "kid": kid,
                            "status": "ACTIVE" if idx == 0 else "RETIRED_GRACE",
                        }
                    )
        return rows


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
