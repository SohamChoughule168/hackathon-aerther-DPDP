from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

TenantSlug = Literal["reliance", "best", "tata"]
Direction = Literal["OUTBOUND", "INBOUND"]

_DEFAULT_OUTBOUND = {
    "reliance": {"rel-out-2027-01": "dev-rel-outbound-secret-key-01"},
    "best": {"best-out-2027-01": "dev-best-outbound-secret-key-01"},
    "tata": {"tata-out-2027-01": "dev-tata-outbound-secret-key-01"},
}
_DEFAULT_INBOUND = {
    "reliance": {"rel-in-2027-01": "dev-rel-inbound-secret-key-01"},
    "best": {"best-in-2027-01": "dev-best-inbound-secret-key-01"},
    "tata": {"tata-in-2027-01": "dev-tata-inbound-secret-key-01"},
}


def _parse_keyring(raw: str | None, fallback: dict[str, str]) -> dict[str, str]:
    if not raw or raw.startswith("REPLACE_"):
        return dict(fallback)
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and parsed:
            cleaned = {str(k): str(v) for k, v in parsed.items() if not str(v).startswith("REPLACE_")}
            if cleaned:
                return cleaned
    except json.JSONDecodeError:
        pass
    return dict(fallback)


class SimulatorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "local"
    demo_mode_enabled: bool = True
    simulator_database_url: str = "sqlite+aiosqlite:///./aether_local.db"
    api_callback_url: str = "http://127.0.0.1:8000/api/webhooks/fiduciary-ack"
    webhook_timestamp_tolerance_seconds: int = 300
    nonce_ttl_seconds: int = 600

    webhook_outbound_keys_reliance: str = ""
    webhook_outbound_keys_best: str = ""
    webhook_outbound_keys_tata: str = ""

    webhook_inbound_keys_reliance: str = ""
    webhook_inbound_keys_best: str = ""
    webhook_inbound_keys_tata: str = ""

    def get_keyring(self, tenant: TenantSlug, direction: Direction) -> dict[str, str]:
        env_map = {
            ("reliance", "OUTBOUND"): self.webhook_outbound_keys_reliance or os.getenv("WEBHOOK_OUTBOUND_KEYS_RELIANCE", ""),
            ("best", "OUTBOUND"): self.webhook_outbound_keys_best or os.getenv("WEBHOOK_OUTBOUND_KEYS_BEST", ""),
            ("tata", "OUTBOUND"): self.webhook_outbound_keys_tata or os.getenv("WEBHOOK_OUTBOUND_KEYS_TATA", ""),
            ("reliance", "INBOUND"): self.webhook_inbound_keys_reliance or os.getenv("WEBHOOK_INBOUND_KEYS_RELIANCE", ""),
            ("best", "INBOUND"): self.webhook_inbound_keys_best or os.getenv("WEBHOOK_INBOUND_KEYS_BEST", ""),
            ("tata", "INBOUND"): self.webhook_inbound_keys_tata or os.getenv("WEBHOOK_INBOUND_KEYS_TATA", ""),
        }
        defaults = _DEFAULT_OUTBOUND if direction == "OUTBOUND" else _DEFAULT_INBOUND
        return _parse_keyring(env_map[(tenant, direction)], defaults[tenant])

    def get_active_inbound_kid(self, tenant: TenantSlug) -> tuple[str, str]:
        ring = self.get_keyring(tenant, "INBOUND")
        kid = sorted(ring.keys())[-1]
        return kid, ring[kid]


@lru_cache
def get_settings() -> SimulatorSettings:
    return SimulatorSettings()
