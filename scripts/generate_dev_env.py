"""Generate a local .env file from .env.example with fresh cryptographic secrets (never commits to Git)."""
from __future__ import annotations

import base64
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    env_file = repo_root / ".env"
    if env_file.exists():
        print(f"SKIP: {env_file} already exists. Delete it first if you want to regenerate.")
        return 0

    priv = Ed25519PrivateKey.generate()
    priv_b64 = base64.b64encode(
        priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    ).decode("ascii")
    pub_b64 = base64.b64encode(
        priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode("ascii")

    owner_pw = secrets.token_urlsafe(18)
    app_pw = secrets.token_urlsafe(18)
    sim_pw = secrets.token_urlsafe(18)
    admin_pw = "Aether!" + secrets.token_urlsafe(12)

    lines = [
        "# Generated locally by scripts/generate_dev_env.py — NEVER commit .env",
        "APP_ENV=staging",
        "DEMO_MODE_ENABLED=true",
        "SYNTHETIC_DEMO_ONLY=true",
        "",
        f"POSTGRES_SUPERUSER_PASSWORD={owner_pw}",
        f"AETHER_APP_DB_PASSWORD={app_pw}",
        f"SIM_APP_DB_PASSWORD={sim_pw}",
        f"DATABASE_URL=postgresql+asyncpg://aether_app:{app_pw}@localhost:5432/aether_dpdp",
        f"DATABASE_OWNER_URL=postgresql+psycopg://postgres:{owner_pw}@localhost:5432/aether_dpdp",
        f"SIMULATOR_DATABASE_URL=postgresql+asyncpg://sim_app:{sim_pw}@localhost:5432/aether_dpdp",
        "",
        "REDIS_URL=redis://localhost:6379/0",
        "REDIS_MEMORY_FALLBACK=false",
        "",
        f"CITIZEN_JWT_SIGNING_SECRET={secrets.token_hex(32)}",
        f"ADMIN_JWT_SIGNING_SECRET={secrets.token_hex(32)}",
        "JWT_ISSUER=aether-api",
        "",
        f"PHONE_PEPPER_KEY_V1={secrets.token_hex(32)}",
        "ACTIVE_PHONE_PEPPER_VERSION=1",
        f"PAIRWISE_SUBJECT_KEY={secrets.token_hex(32)}",
        "",
        f'WEBHOOK_OUTBOUND_KEYS_RELIANCE={{"rel-out-2027-01":"{secrets.token_hex(24)}"}}',
        f'WEBHOOK_OUTBOUND_KEYS_BEST={{"best-out-2027-01":"{secrets.token_hex(24)}"}}',
        f'WEBHOOK_OUTBOUND_KEYS_TATA={{"tata-out-2027-01":"{secrets.token_hex(24)}"}}',
        f'WEBHOOK_INBOUND_KEYS_RELIANCE={{"rel-in-2027-01":"{secrets.token_hex(24)}"}}',
        f'WEBHOOK_INBOUND_KEYS_BEST={{"best-in-2027-01":"{secrets.token_hex(24)}"}}',
        f'WEBHOOK_INBOUND_KEYS_TATA={{"tata-in-2027-01":"{secrets.token_hex(24)}"}}',
        "",
        "RECEIPT_KEY_ID=rcpt-2027-01",
        f"RECEIPT_ED25519_PRIVATE_KEY={priv_b64}",
        f"RECEIPT_ED25519_PUBLIC_KEY={pub_b64}",
        "AUDIT_ANCHOR_WORM_URI=local://simulated-checkpoint/aether-27",
        "AUDIT_ANCHOR_PROVIDER=local_simulated",
        "AUDIT_ANCHOR_GCS_REGION=asia-south1",
        "AUDIT_ANCHOR_REQUIRE_LOCKED_RETENTION=true",
        "AUDIT_ANCHOR_MIN_RETENTION_DAYS=2555",
        "AUDIT_ANCHOR_BATCH_SIZE=1",
        "",
        "API_BASE_URL=http://localhost:8000",
        "CITIZEN_APP_URL=http://localhost:3000",
        "ADMIN_APP_URL=http://localhost:3001",
        "FIDUCIARY_SIMULATOR_BASE_URL=http://localhost:8001",
        "CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001",
        "NEXT_PUBLIC_API_BASE_URL=http://localhost:8000",
        "",
        "ADMIN_DEMO_USERNAME=dpo_admin",
        f"ADMIN_DEMO_PASSWORD={admin_pw}",
        "",
        "AI_PROVIDER=synthetic",
        "GEMINI_ENABLED=false",
        "GEMINI_CITIZEN_WORKFLOW_APPROVED=false",
        "GEMINI_API_KEY=",
        "GEMINI_MODEL_ID=gemini-3.8-flash",
        "GEMINI_TIER_MODE=hackathon_synthetic_demo",
        "AI_DPA_VERIFIED=false",
        "OCR_PII_MASKING_ENABLED=true",
        "AI_REQUEST_TIMEOUT_SECONDS=15.0",
        "AI_MAX_RETRIES=2",
        "AI_CONCURRENCY_LIMIT=4",
        "AI_CIRCUIT_BREAKER_THRESHOLD=3",
        "AI_CIRCUIT_BREAKER_COOLDOWN_SECONDS=60.0",
    ]
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated fresh .env at {env_file} (gitignored). Admin password: {admin_pw}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
