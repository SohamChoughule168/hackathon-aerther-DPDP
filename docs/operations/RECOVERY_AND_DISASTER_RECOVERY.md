# Recovery & Disaster Recovery Runbook — AETHER '27 (Phase 5C)

**Last Updated:** 2027-01-02  
**Scope:** PostgreSQL 16 backup/restore, Redis AOF persistence, Ed25519 / HMAC signing key recovery, and external audit anchor reconciliation.

---

## 1. PostgreSQL 16 Backup Procedure

### Logical Plain-SQL Backup (`pg_dump`)
Run against the container network or approved maintenance host (never store plaintext dumps containing secrets in Git):

```bash
# Example inside maintenance shell / Docker Compose:
docker compose exec -T postgres pg_dump -U postgres -d aether_dpdp \
  --format=plain --no-owner --no-privileges > aether_dpdp_backup_$(date -u +%Y%m%dT%H%M%SZ).sql
```

Important notes:
- Database contains **zero raw phone numbers, Aadhaar, PAN, or bank details** (data-blind schema).
- Ed25519 private signing keys and HMAC webhook/pepper keys are **never stored in PostgreSQL tables**; back up secret configuration separately from database dumps.

---

## 2. Isolated Restore & Integrity Verification (`scripts/verify_pg_backup_restore.py`)

Never test a restore over a live database. Always restore into an isolated scratch database and verify:
1. Row counts match across `users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events`, `audit_hash_roots`, `audit_checkpoint_leaves`.
2. Append-only triggers (`BEFORE UPDATE OR DELETE`) remain active after restore.
3. Restored signed checkpoint manifests pass Ed25519 verification against historical public keys (`audit_signing_keys`) and match external checkpoints via [verify_audit_anchor.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/scripts/verify_audit_anchor.py).

Automated verification script:
```powershell
# Executed live against PostgreSQL 16 in GitHub Actions `postgres-redis-ocr-integration`:
python scripts/verify_pg_backup_restore.py --owner-url "$env:POSTGRES_INTEGRATION_URL"
```

---

## 3. Redis 7 Persistence & Outage Recovery

- Configured in [docker-compose.yml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docker-compose.yml) with `redis-server --appendonly yes --appendfsync everysec` on persistent volume `redis_data`.
- `REDIS_MEMORY_FALLBACK=false` is mandatory in staging/production Compose runs: if Redis restarts or loses connectivity, security checks fail closed (`503 REDIS_SECURITY_BACKEND_UNAVAILABLE`) and auto-recover via `redis-py` connection pooling + `health_check_interval=15` without restarting `api` or `outbox-worker`.

---

## 4. Signing & Secret Key Backup / Recovery Procedures

1. **Ed25519 Receipt & Checkpoint Manifest Keys:**
   - Store `RECEIPT_ED25519_PRIVATE_KEY` in a secret manager / offline vault, separate from PostgreSQL backups.
   - Retain all superseded public keys in `AUDIT_ANCHOR_SIGNING_PUBLIC_KEYS_JSON` and DB `audit_signing_keys` (`status = 'RETIRED_VERIFY_ONLY'`) so historical `AuditExportJson` bundles remain verifiable across rotations.
   - On compromise: mark compromised `kid` as `REVOKED` (`revoked_at`, `revocation_reason`), deploy new keypair, and seal a fresh checkpoint linking the last known good `manifest_sha256`.
2. **Webhook Directional Keys & Phone Peppers:**
   - Rotate compromised fiduciary `OUTBOUND`/`INBOUND` keys immediately via `POST /api/admin/webhooks/keys/{kid}/revoke` + `POST /api/admin/webhooks/keys/rotate` + updated environment keyrings.
   - Never reuse revoked key IDs; quarantined deliveries remain safe in `FAILED_DLQ` until explicitly re-signed and retried.

---

## 5. Worker Crash & Backlog Recovery Checklist

1. **Inspect `GET /api/ready` and Admin Console `System Resilience & Dependency Health` (`apps/admin-web`):**
   - Verify `worker_heartbeat.healthy == true` (heartbeat TTL `45s`, healthy age threshold `<= 30s`).
   - If `worker` restarted cleanly or crashed, restart `outbox-worker` (`docker compose restart outbox-worker`); stale `DISPATCHED` webhook leases (`> 30s`) and `EXTERNAL_WORM_CLAIMED` anchor leases (`> 45s`) auto-recover on the next cycle.
2. **Clear Upstream Faults & Retry DLQ:**
   - Verify simulator `/health` and `/ready` (`:8001`).
   - Use Admin Console (or `POST /api/admin/webhooks/{delivery_id}/retry` / `POST /api/admin/audit/anchors/{delivery_id}/retry`) as `AUDITOR` or `ADMIN`.
3. **Verify Audit Chain vs External Checkpoints:**
   - Run `python scripts/verify_audit_anchor.py --bundle <export.json> [--fetch-external]` to confirm restored/live chains match signed manifests and preconfigured WORM objects.
