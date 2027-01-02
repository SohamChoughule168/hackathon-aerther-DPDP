"""Phase 5B External Audit Anchoring, Merkle Proof, Key Rotation & WORM Verification Tests."""
from __future__ import annotations

import asyncio
import base64
import copy
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)
from google.api_core import exceptions as gcs_exceptions
from sqlalchemy import select, text
from sqlalchemy.exc import DatabaseError, IntegrityError, OperationalError

from app.core.config import Settings, get_settings
from app.core.security import sha256_hex
from app.db.models import AuditAnchorDelivery, AuditHashRoot, AuditSigningKey
from app.db.seed import AARAV_ID, PRIYA_ID
from app.modules.audit.anchor_provider import (
    GcsWormAnchorProvider,
    LocalSimulatedAnchorProvider,
)
from app.modules.audit.merkle import (
    AuditPiiLeakageError,
    assert_manifest_pii_free,
    build_merkle_tree,
    compute_empty_merkle_root,
    compute_manifest_sha256,
    compute_merkle_leaf_hash,
    generate_inclusion_proof,
    verify_inclusion_proof,
)
from app.modules.audit.service import (
    append_audit_event,
    process_single_anchor_delivery,
    run_audit_anchor_cycle,
    seal_global_merkle_checkpoint,
)
from app.modules.audit.signer import Ed25519SoftwareSigner

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify_audit_anchor  # noqa: E402


class _FakeGcsBlob:
    def __init__(self, bucket: _FakeGcsBucket, name: str) -> None:
        self._bucket = bucket
        self.name = name
        self.metadata: dict[str, str] | None = None
        self.generation: int | None = None
        self.metageneration: int = 1
        self.crc32c: str | None = "fakeCrc=="
        self.md5_hash: str | None = "fakeMd5=="
        self.time_created = datetime.now(timezone.utc)
        self.retention: Any | None = None
        self.retention_expiration_time: datetime | None = None

    def upload_from_string(
        self,
        data: bytes | str,
        content_type: str = "application/json",
        if_generation_match: int | None = None,
        timeout: float | None = None,
    ) -> None:
        self._bucket._handle_upload(self, data, if_generation_match)

    def reload(self, timeout: float | None = None) -> None:
        stored = self._bucket._objects.get(self.name)
        if stored is None:
            raise gcs_exceptions.NotFound("Object not found")
        self.generation = stored["generation"]
        self.metageneration = stored["metageneration"]
        self.time_created = stored["time_created"]
        self.retention = stored["retention"]
        self.retention_expiration_time = stored["retention_expiration_time"]
        self.metadata = stored["metadata"]

    def download_as_bytes(self, timeout: float | None = None) -> bytes:
        stored = self._bucket._objects.get(self.name)
        if stored is None:
            raise gcs_exceptions.NotFound("Object not found")
        if self._bucket.corrupt_on_readback:
            return b'{"corrupted":true}'
        return stored["data"]


class _FakeGcsBucket:
    def __init__(
        self,
        *,
        name: str = "aether-worm-test-mumbai",
        location: str = "asia-south1",
        retention_policy_locked: bool = True,
        retention_period: int | None = 2555 * 86400,
        object_retention_mode: str | None = None,
        blob_retention: Any | None = None,
        transient_failures_before_ok: int = 0,
        corrupt_on_readback: bool = False,
    ) -> None:
        self.name = name
        self.location = location
        self.retention_policy_locked = retention_policy_locked
        self.retention_period = retention_period
        self.object_retention_mode = object_retention_mode
        self.default_blob_retention = blob_retention
        self.transient_failures_before_ok = transient_failures_before_ok
        self.corrupt_on_readback = corrupt_on_readback
        self._objects: dict[str, dict[str, Any]] = {}
        self.upload_attempts = 0
        self.lock_policy_called = False
        self.patch_called = False

    def reload(self, timeout: float | None = None) -> None:
        return None

    def patch(self) -> None:
        self.patch_called = True
        raise AssertionError("Adapter must NEVER mutate bucket policy via patch()")

    def lock_retention_policy(self, if_metageneration_match: int | None = None) -> None:
        self.lock_policy_called = True
        raise AssertionError("Adapter must NEVER irreversibly lock a bucket policy")

    def blob(self, name: str) -> _FakeGcsBlob:
        return _FakeGcsBlob(self, name)

    def get_blob(self, name: str, timeout: float | None = None) -> _FakeGcsBlob | None:
        if name not in self._objects:
            return None
        b = _FakeGcsBlob(self, name)
        b.reload()
        return b

    def _handle_upload(
        self,
        blob: _FakeGcsBlob,
        data: bytes | str,
        if_generation_match: int | None,
    ) -> None:
        self.upload_attempts += 1
        if self.upload_attempts <= self.transient_failures_before_ok:
            raise gcs_exceptions.ServiceUnavailable("Simulated GCS 503 outage")
        raw = data.encode("utf-8") if isinstance(data, str) else data
        if if_generation_match == 0 and blob.name in self._objects:
            raise gcs_exceptions.PreconditionFailed("Object already exists")
        now = datetime.now(timezone.utc)
        exp = (
            getattr(self.default_blob_retention, "retain_until_time", None)
            if self.default_blob_retention
            else (now + timedelta(seconds=self.retention_period) if self.retention_period else None)
        )
        self._objects[blob.name] = {
            "data": raw,
            "generation": 173580000000 + len(self._objects) + 1,
            "metageneration": 1,
            "time_created": now,
            "retention": self.default_blob_retention,
            "retention_expiration_time": exp,
            "metadata": dict(blob.metadata or {}),
        }


class _FakeGcsClient:
    def __init__(self, buckets: dict[str, _FakeGcsBucket]) -> None:
        self._buckets = buckets

    def bucket(self, name: str) -> _FakeGcsBucket:
        if name not in self._buckets:
            raise gcs_exceptions.NotFound(f"Bucket {name} missing")
        return self._buckets[name]

    def close(self) -> None:
        return None


def _new_ed25519_pair() -> tuple[str, str]:
    priv = Ed25519PrivateKey.generate()
    return (
        base64.b64encode(priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())).decode("ascii"),
        base64.b64encode(priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode("ascii"),
    )


def test_deterministic_merkle_tree_odd_even_domain_and_proof_tamper():
    empty_r = compute_empty_merkle_root()
    assert len(empty_r) == 64

    leaves_3 = [
        compute_merkle_leaf_hash(
            user_id=AARAV_ID, user_chain_seq=i, global_seq=i, event_hash=sha256_hex(f"ev-{i}")
        )
        for i in (1, 2, 3)
    ]
    leaves_4_dup = [*leaves_3[:-1], leaves_3[-1], sha256_hex("ev-dup")]
    root3, _ = build_merkle_tree(leaves_3)
    root3_repeat, _ = build_merkle_tree(leaves_3)
    root4, _ = build_merkle_tree(leaves_4_dup)
    assert root3 == root3_repeat
    assert root3 != root4  # Odd trailing node promotion prevents CVE-2012-2459

    # Reject duplicate leaf hashes explicitly
    with pytest.raises(ValueError, match="Duplicate"):
        build_merkle_tree([leaves_3[0], leaves_3[0]])

    # Odd trailing leaf inclusion proof (index 2 in size 3) verifies & fails cleanly on tampering
    proof = generate_inclusion_proof(leaves_3, 2)
    assert verify_inclusion_proof(
        leaf_hash=leaves_3[2],
        leaf_index=2,
        total_leaves=3,
        proof_steps=proof,
        expected_root=root3,
    )
    # Cross-user substitution fails because leaf commits to user_id
    priya_leaf = compute_merkle_leaf_hash(
        user_id=PRIYA_ID, user_chain_seq=3, global_seq=3, event_hash=sha256_hex("ev-3")
    )
    assert not verify_inclusion_proof(
        leaf_hash=priya_leaf,
        leaf_index=2,
        total_leaves=3,
        proof_steps=proof,
        expected_root=root3,
    )
    # Tampered root, wrong index, or missing step rejected
    assert not verify_inclusion_proof(
        leaf_hash=leaves_3[2],
        leaf_index=1,
        total_leaves=3,
        proof_steps=proof,
        expected_root=root3,
    )
    assert not verify_inclusion_proof(
        leaf_hash=leaves_3[2],
        leaf_index=2,
        total_leaves=3,
        proof_steps=[],
        expected_root=root3,
    )


def test_pii_free_manifest_guard_rejects_identifiers_and_allows_hex_digests():
    valid_manifest = {
        "schema_version": "1.0.0",
        "checkpoint_id": str(uuid.uuid4()),
        "checkpoint_seq": 1,
        "merkle_root": "f11d62a5efaa177a6c8199554c0622695af08984c505f3e8109926128bbdc772",
        "hash_algorithm": "SHA-256",
        "merkle_construction_version": "aether-merkle-v1",
        "covered_event_count": 3,
        "sequence_range": {"from_global_seq": 1, "to_global_seq": 3},
        "previous_checkpoint_hash": "GENESIS:AETHER:CHECKPOINT:v1",
        "created_at": "2027-01-02T11:20:00+00:00",
        "key_id": "rcpt-2027-01",
        "environment": "staging",
        "provider_metadata": {"provider_name": "gcs_worm"},
    }
    assert_manifest_pii_free(
        valid_manifest,
        object_key="company-audit-anchors/v1/staging/checkpoints/seq-000000000001-uuid.json",
        metadata={"schema_version": "1.0.0", "checkpoint_seq": "1"},
    )

    # Disallowed user_id / phone / Aadhaar / PAN rejected fail-closed
    bad_key_manifest = {**valid_manifest, "user_id": AARAV_ID}
    with pytest.raises(AuditPiiLeakageError):
        assert_manifest_pii_free(bad_key_manifest)

    bad_aadhaar = {**valid_manifest, "provider_metadata": {"note": "4123 5678 9012"}}
    with pytest.raises(AuditPiiLeakageError):
        assert_manifest_pii_free(bad_aadhaar)

    bad_phone_meta = {"contact": "+91 9876543210"}
    with pytest.raises(AuditPiiLeakageError):
        assert_manifest_pii_free(valid_manifest, metadata=bad_phone_meta)

    with pytest.raises(AuditPiiLeakageError):
        assert_manifest_pii_free(
            valid_manifest, object_key=f"anchors/user/{AARAV_ID}/seq-1.json"
        )


@pytest.mark.asyncio
async def test_gcs_worm_adapter_upload_readback_idempotency_and_faults(tmp_path: Path):
    bucket_ok = _FakeGcsBucket(name="aether-worm-test", location="asia-south1")
    fake_client = _FakeGcsClient({"aether-worm-test": bucket_ok})
    settings = Settings(
        app_env="staging",
        audit_anchor_provider="gcs_worm",
        audit_anchor_gcs_bucket="aether-worm-test",
        audit_anchor_gcs_region="asia-south1",
        audit_anchor_require_locked_retention=True,
        audit_anchor_min_retention_days=2555,
        citizen_jwt_signing_secret="test-citizen-secret-0123456789abcdef",
        admin_jwt_signing_secret="test-admin-secret-0123456789abcdef",
        phone_pepper_key_v1="test-pepper-secret-0123456789abcdef",
        pairwise_subject_key="test-pairwise-secret-0123456789abcd",
        receipt_ed25519_private_key=_new_ed25519_pair()[0],
        receipt_ed25519_public_key=_new_ed25519_pair()[1],
        redis_memory_fallback=False,
    )
    provider = GcsWormAnchorProvider(settings, client=fake_client)

    cfg = await provider.validate_config()
    assert cfg["configured"] is True
    assert cfg["worm_locked"] is True
    assert cfg["region_matches"] is True

    manifest = {
        "schema_version": "1.0.0",
        "checkpoint_id": str(uuid.uuid4()),
        "checkpoint_seq": 1,
        "merkle_root": sha256_hex("root-1"),
        "hash_algorithm": "SHA-256",
        "merkle_construction_version": "aether-merkle-v1",
        "covered_event_count": 5,
        "sequence_range": {"from_global_seq": 1, "to_global_seq": 5},
        "previous_checkpoint_hash": "GENESIS:AETHER:CHECKPOINT:v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "key_id": "rcpt-2027-01",
        "environment": "staging",
        "provider_metadata": {"provider_name": "gcs_worm"},
    }
    envelope = json.dumps({**manifest, "manifest_sha256": compute_manifest_sha256(manifest)}).encode()

    sub, ver = await provider.submit_and_verify(
        checkpoint_seq=1,
        checkpoint_id=manifest["checkpoint_id"],
        payload_bytes=envelope,
        manifest=manifest,
    )
    assert sub.status == "EXTERNAL_WORM_VERIFIED"
    assert sub.external_worm_verified is True
    assert sub.worm_retention_verified is True
    assert sub.retention_mode == "BUCKET_LOCKED"
    assert sub.object_generation is not None
    assert ver.content_verified is True
    assert bucket_ok.lock_policy_called is False
    assert bucket_ok.patch_called is False

    # Idempotent retry of exact same manifest recovers cleanly
    sub2, _ = await provider.submit_and_verify(
        checkpoint_seq=1,
        checkpoint_id=manifest["checkpoint_id"],
        payload_bytes=envelope,
        manifest=manifest,
    )
    assert sub2.object_generation == sub.object_generation

    # Conflicting equivocation bytes at same checkpoint key fail closed
    tampered = json.dumps({**manifest, "merkle_root": sha256_hex("evil-root")}).encode()
    with pytest.raises(Exception, match="different digest"):
        await provider.submit_and_verify(
            checkpoint_seq=1,
            checkpoint_id=manifest["checkpoint_id"],
            payload_bytes=tampered,
            manifest={**manifest, "merkle_root": sha256_hex("evil-root")},
        )

    # Corruption on read-back fails verification
    bucket_ok.corrupt_on_readback = True
    corrupt_res = await provider.verify_checkpoint(
        object_key=sub.object_key,
        expected_bytes=envelope,
        expected_generation=sub.object_generation,
    )
    assert corrupt_res.status == "ANCHOR_VERIFICATION_FAILED"
    assert corrupt_res.content_verified is False

    # Wrong generation fails verification
    bucket_ok.corrupt_on_readback = False
    gen_res = await provider.verify_checkpoint(
        object_key=sub.object_key,
        expected_bytes=envelope,
        expected_generation="999999999999",
    )
    assert gen_res.status == "ANCHOR_VERIFICATION_FAILED"
    assert gen_res.version_verified is False

    # Unlocked or short retention rejected fail closed
    bucket_unlocked = _FakeGcsBucket(
        name="unlocked-bucket", retention_policy_locked=False, retention_period=2555 * 86400
    )
    p_unlocked = GcsWormAnchorProvider(
        Settings(
            app_env="staging",
            audit_anchor_provider="gcs_worm",
            audit_anchor_gcs_bucket="unlocked-bucket",
            audit_anchor_gcs_region="asia-south1",
            audit_anchor_require_locked_retention=True,
            citizen_jwt_signing_secret="test-citizen-secret-0123456789abcdef",
            admin_jwt_signing_secret="test-admin-secret-0123456789abcdef",
            phone_pepper_key_v1="test-pepper-secret-0123456789abcdef",
            pairwise_subject_key="test-pairwise-secret-0123456789abcd",
            receipt_ed25519_private_key=_new_ed25519_pair()[0],
            receipt_ed25519_public_key=_new_ed25519_pair()[1],
            redis_memory_fallback=False,
        ),
        client=_FakeGcsClient({"unlocked-bucket": bucket_unlocked}),
    )
    cfg_u = await p_unlocked.validate_config()
    assert cfg_u["configured"] is False
    assert "UNLOCKED_RETENTION" in cfg_u["retention_mode"]
    with pytest.raises(Exception, match="UNLOCKED"):
        await p_unlocked.submit_and_verify(
            checkpoint_seq=2,
            checkpoint_id=str(uuid.uuid4()),
            payload_bytes=envelope,
            manifest=manifest,
        )

    # Short locked retention (< min_retention_days) rejected fail closed
    bucket_short = _FakeGcsBucket(
        name="short-bucket", retention_policy_locked=True, retention_period=30 * 86400
    )
    p_short = GcsWormAnchorProvider(
        Settings(
            app_env="staging",
            audit_anchor_provider="gcs_worm",
            audit_anchor_gcs_bucket="short-bucket",
            audit_anchor_gcs_region="asia-south1",
            audit_anchor_require_locked_retention=True,
            audit_anchor_min_retention_days=2555,
            citizen_jwt_signing_secret="test-citizen-secret-0123456789abcdef",
            admin_jwt_signing_secret="test-admin-secret-0123456789abcdef",
            phone_pepper_key_v1="test-pepper-secret-0123456789abcdef",
            pairwise_subject_key="test-pairwise-secret-0123456789abcd",
            receipt_ed25519_private_key=_new_ed25519_pair()[0],
            receipt_ed25519_public_key=_new_ed25519_pair()[1],
            redis_memory_fallback=False,
        ),
        client=_FakeGcsClient({"short-bucket": bucket_short}),
    )
    cfg_s = await p_short.validate_config()
    assert cfg_s["configured"] is False

    # Per-object Locked retention mode succeeds without bucket lock when valid expire date set
    lock_obj = SimpleNamespace(
        mode="Locked",
        retain_until_time=datetime.now(timezone.utc) + timedelta(days=2600),
    )
    bucket_obj_lock = _FakeGcsBucket(
        name="obj-lock-bucket",
        retention_policy_locked=False,
        retention_period=None,
        object_retention_mode="Enabled",
        blob_retention=lock_obj,
    )
    p_obj = GcsWormAnchorProvider(
        Settings(
            app_env="staging",
            audit_anchor_provider="gcs_worm",
            audit_anchor_gcs_bucket="obj-lock-bucket",
            audit_anchor_gcs_region="asia-south1",
            audit_anchor_require_locked_retention=True,
            audit_anchor_min_retention_days=2555,
            citizen_jwt_signing_secret="test-citizen-secret-0123456789abcdef",
            admin_jwt_signing_secret="test-admin-secret-0123456789abcdef",
            phone_pepper_key_v1="test-pepper-secret-0123456789abcdef",
            pairwise_subject_key="test-pairwise-secret-0123456789abcd",
            receipt_ed25519_private_key=_new_ed25519_pair()[0],
            receipt_ed25519_public_key=_new_ed25519_pair()[1],
            redis_memory_fallback=False,
        ),
        client=_FakeGcsClient({"obj-lock-bucket": bucket_obj_lock}),
    )
    sub_obj, _ = await p_obj.submit_and_verify(
        checkpoint_seq=3,
        checkpoint_id=manifest["checkpoint_id"],
        payload_bytes=envelope,
        manifest=manifest,
    )
    assert sub_obj.status == "EXTERNAL_WORM_VERIFIED"
    assert sub_obj.retention_mode == "OBJECT_LOCKED"


@pytest.mark.asyncio
async def test_export_standalone_cli_verification_key_rotation_and_tamper_detection(aarav_client, tmp_path: Path):
    client = aarav_client["client"]
    uid = aarav_client["user_id"]
    headers = aarav_client["headers"]
    settings = get_settings()

    # Create fresh event via consent toggle and confirm Merkle proof & export include Phase 5B proofs
    rel = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
    loyalty = next(p for p in rel["purposes"] if p["purpose_code"] == "RELIANCE_RETAIL_LOYALTY")
    await client.post(
        "/api/consents/toggle",
        json={"purpose_id": loyalty["purpose_id"], "action": "WITHDRAW", "reason_code": "PRIVACY_CONCERN"},
        headers={**headers, "Idempotency-Key": "idem-anchor-exp-001"},
    )
    await asyncio.sleep(0.1)

    cp_list = (await client.get("/api/audit/checkpoints", headers=headers)).json()
    assert len(cp_list["checkpoints"]) >= 1
    first_cp = cp_list["checkpoints"][0]
    assert first_cp["status"] == "SIMULATED_LOCAL"
    assert first_cp["external_worm_verified"] is False

    # Verify citizen endpoint + health endpoint
    h_resp = (await client.get("/api/audit/anchor/health", headers=headers)).json()
    assert h_resp["provider_name"] == "local_simulated"
    assert h_resp["external_worm_configured"] is False

    ver_cp = (await client.post(f"/api/audit/checkpoints/{first_cp['root_id']}/verify", headers=headers)).json()
    assert ver_cp["signature_valid"] is True
    assert ver_cp["external_object_verified"] is False
    assert ver_cp["overall_verification_status"] == "VALID_SIMULATED_LOCAL_ONLY"

    # Cross-user IDOR denied cleanly on proof endpoint
    hist = (await client.get(f"/api/audit/history/{uid}", headers=headers)).json()
    ev_id = hist["items"][0]["audit_event_id"]
    proof_resp = await client.get(f"/api/audit/events/{ev_id}/proof", headers=headers)
    assert proof_resp.status_code == 200
    assert proof_resp.json()["merkle_proof_valid"] is True
    assert proof_resp.json()["external_worm_verified"] is False

    # Sign in Priya via demo-login and confirm Priya gets 403 on Aarav's event proof
    async with __import__("httpx").AsyncClient(
        transport=__import__("httpx").ASGITransport(app=aarav_client["app"]), base_url="http://testserver"
    ) as priya_c:
        priya_login = await priya_c.post("/api/auth/demo-login", json={"demo_profile": "priya_demo"})
        priya_headers = {"Authorization": f"Bearer {priya_login.headers['x-aether-session-token']}"}
        idor_proof = await priya_c.get(f"/api/audit/events/{ev_id}/proof", headers=priya_headers)
        assert idor_proof.status_code == 403

    # Export full AuditExportJson and verify independently using standalone CLI script (zero app imports!)
    exp_resp = await client.get(f"/api/audit/export/{uid}?format=json", headers=headers)
    assert exp_resp.status_code == 200
    bundle = exp_resp.json()
    assert len(bundle["merkle_proofs"]) >= 1
    assert len(bundle["checkpoint_manifests"]) >= 1
    assert any("SIMULATED_LOCAL" in txt or "NOT verified" in txt for txt in bundle["what_this_does_not_prove"])

    bundle_path = tmp_path / "export_bundle.json"
    bundle_path.write_text(json.dumps(bundle), encoding="utf-8")

    # Run scripts/verify_audit_anchor.py in an isolated subprocess cleanly without setting PYTHONPATH=services/api
    cli_res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "verify_audit_anchor.py"), "--bundle", str(bundle_path)],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
    )
    assert cli_res.returncode == 0, cli_res.stderr
    cli_json = json.loads(cli_res.stdout)
    assert cli_json["signature_valid"] is True
    assert cli_json["merkle_proof_valid"] is True
    assert cli_json["chain_valid"] is True
    assert cli_json["checkpoint_link_valid"] is True
    assert cli_json["external_object_verified"] is False
    assert cli_json["worm_retention_verified"] is False
    assert cli_json["overall_verification_status"] == "CRYPTOGRAPHICALLY_VALID_LOCAL_ONLY"
    assert len(cli_json["checks_not_performed_offline"]) >= 1

    # Tamper detection via standalone verifier:
    # 1. Tamper manifest field -> signature & manifest check fail
    tampered_m = copy.deepcopy(bundle)
    tampered_m["checkpoint_manifests"][0]["covered_event_count"] = 999
    m_res = verify_audit_anchor.verify_export_bundle(tampered_m)
    assert m_res["signature_valid"] is False
    assert m_res["overall_verification_status"] == "FAILED"

    # 2. Tamper signature -> fails
    tampered_sig = copy.deepcopy(bundle)
    tampered_sig["checkpoint_manifests"][0]["signature_b64"] = base64.b64encode(b"x" * 64).decode("ascii")
    assert verify_audit_anchor.verify_export_bundle(tampered_sig)["signature_valid"] is False

    # 3. Wrong public key -> fails
    _, wrong_pub = _new_ed25519_pair()
    wrong_res = verify_audit_anchor.verify_export_bundle(
        bundle, override_public_keys={settings.receipt_key_id: wrong_pub}
    )
    assert wrong_res["signature_valid"] is False
    assert wrong_res["overall_verification_status"] == "FAILED"

    # 4. Unknown key_id -> fails
    unknown_kid_bundle = copy.deepcopy(bundle)
    unknown_kid_bundle["receipt_public_keys"] = {}
    assert verify_audit_anchor.verify_export_bundle(unknown_kid_bundle)["signature_valid"] is False

    # 5. Stale / previous_checkpoint_hash mismatch between seq 1 and seq 2 -> checkpoint_link_valid=False
    two_cp_bundle = copy.deepcopy(bundle)
    if len(two_cp_bundle["checkpoint_manifests"]) >= 2:
        two_cp_bundle["checkpoint_manifests"][1]["previous_checkpoint_hash"] = sha256_hex("stale")
        assert verify_audit_anchor.verify_export_bundle(two_cp_bundle)["checkpoint_link_valid"] is False

    # 6. Missing event sequence -> chain_valid=False
    gap_bundle = copy.deepcopy(bundle)
    gap_bundle["audit_events"] = [gap_bundle["audit_events"][0], gap_bundle["audit_events"][-1]]
    assert verify_audit_anchor.verify_export_bundle(gap_bundle)["chain_valid"] is False

    # 7. Signing-key rotation: seal second checkpoint with rotated key -> old & new BOTH verify!
    rot_priv, rot_pub = _new_ed25519_pair()
    rotated_signer = Ed25519SoftwareSigner(
        key_id="rcpt-2027-02",
        private_key_b64=rot_priv,
        public_key_b64=rot_pub,
        trust_level="ENV_MANAGED_ED25519",
    )
    mgr = aarav_client["db_manager"]
    async with mgr.session_factory() as db:
        await append_audit_event(
            db,
            settings=settings,
            user_id=uid,
            fiduciary_id=None,
            consent_id=None,
            correlation_id=str(uuid.uuid4()),
            actor_type="CITIZEN",
            actor_id=uid,
            action="ROTATED_KEY_EVENT",
            prior_state=None,
            new_state={"rotated": True},
            notice_version_id=None,
            notice_snapshot_hash=None,
        )
        old_key = await db.get(AuditSigningKey, settings.receipt_key_id)
        if old_key:
            old_key.status = "RETIRED_VERIFY_ONLY"
        await seal_global_merkle_checkpoint(db, settings=settings, signer=rotated_signer)
        await db.commit()

    exp2 = (await client.get(f"/api/audit/export/{uid}?format=json", headers=headers)).json()
    assert settings.receipt_key_id in exp2["receipt_public_keys"]
    assert "rcpt-2027-02" in exp2["receipt_public_keys"]
    rot_ver = verify_audit_anchor.verify_export_bundle(exp2)
    assert rot_ver["signature_valid"] is True
    assert rot_ver["checkpoint_link_valid"] is True
    assert rot_ver["merkle_proof_valid"] is True


@pytest.mark.asyncio
async def test_async_worker_retry_exhaustion_admin_dlq_recovery_and_consent_isolation(api_env):
    mgr = api_env["db_manager"]
    settings = get_settings()

    # Configure failing fake bucket (1 transient outage) -> worker retries cleanly -> Admin retries when recovered
    flaky_bucket = _FakeGcsBucket(
        name="aether-async-worm",
        location="asia-south1",
        transient_failures_before_ok=5,
    )
    fake_client = _FakeGcsClient({"aether-async-worm": flaky_bucket})
    ext_settings = settings.model_copy(
        update={
            "audit_anchor_provider": "gcs_worm",
            "audit_anchor_gcs_bucket": "aether-async-worm",
            "audit_anchor_gcs_region": "asia-south1",
            "audit_anchor_max_retries": 2,
        }
    )
    gcs_provider = GcsWormAnchorProvider(ext_settings, client=fake_client)

    async with mgr.session_factory() as db:
        await append_audit_event(
            db,
            settings=ext_settings,
            user_id=AARAV_ID,
            fiduciary_id=None,
            consent_id=None,
            correlation_id=str(uuid.uuid4()),
            actor_type="CITIZEN",
            actor_id=AARAV_ID,
            action="WITHDRAWAL_ISOLATION_TEST",
            prior_state=None,
            new_state={"processing_status": "STOPPED"},
            notice_version_id=None,
            notice_snapshot_hash=None,
        )
        res = await seal_global_merkle_checkpoint(db, settings=ext_settings, provider=gcs_provider)
        assert res is not None
        root, delivery = res
        assert root.anchor_mode == "EXTERNAL_WORM_PENDING"
        assert delivery.status == "EXTERNAL_WORM_PENDING"
        did = delivery.id
        await db.commit()

    # Consent / verify-chain MUST NOT claim anchored while EXTERNAL_WORM_PENDING!
    async with mgr.session_factory() as db:
        from app.modules.audit.service import verify_user_audit_chain_detailed

        det = await verify_user_audit_chain_detailed(db, settings=ext_settings, user_id=AARAV_ID)
        assert det["anchor_verified"] is False
        assert det["anchor_status"] == "EXTERNAL_WORM_PENDING"
        assert det["external_worm_verified"] is False

    # Attempt 1 -> transient failure -> stays EXTERNAL_WORM_PENDING with backoff
    d1 = await process_single_anchor_delivery(
        mgr.session_factory, delivery_id=did, settings=ext_settings, provider=gcs_provider
    )
    assert d1 is not None and d1.status == "EXTERNAL_WORM_PENDING"
    assert d1.attempt_count == 1

    # Attempt 2 -> exhausts max_attempts=2 -> ANCHOR_FAILED
    d2 = await process_single_anchor_delivery(
        mgr.session_factory, delivery_id=did, settings=ext_settings, provider=gcs_provider
    )
    assert d2 is not None and d2.status == "ANCHOR_FAILED"
    assert d2.attempt_count == 2

    # Concurrent worker safety: second concurrent claim returns same non-reprocessed record without duplicate upload
    d3 = await process_single_anchor_delivery(
        mgr.session_factory, delivery_id=did, settings=ext_settings, provider=gcs_provider
    )
    assert d3 is not None and d3.attempt_count == 2

    # Clear upstream outage and test manual retry recovery -> EXTERNAL_WORM_VERIFIED + standalone verifier passes!
    flaky_bucket.transient_failures_before_ok = 0
    async with mgr.session_factory() as db:
        row = await db.get(AuditAnchorDelivery, did)
        assert row is not None
        row.status = "EXTERNAL_WORM_PENDING"
        row.max_attempts = 5
        row.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        await db.commit()

    processed_cnt = await run_audit_anchor_cycle(
        mgr.session_factory, settings=ext_settings, provider=gcs_provider
    )
    assert processed_cnt == 1

    async with mgr.session_factory() as db:
        done = await db.get(AuditAnchorDelivery, did)
        assert done is not None
        assert done.status == "EXTERNAL_WORM_VERIFIED"
        assert done.object_generation is not None
        assert done.retention_mode == "BUCKET_LOCKED"

        det2 = await verify_user_audit_chain_detailed(db, settings=ext_settings, user_id=AARAV_ID)
        assert det2["anchor_verified"] is True
        assert det2["external_worm_verified"] is True
        assert det2["worm_retention_verified"] is True

        # Admin endpoint RBAC & zero-PII audit summary
        leaves_cnt = (
            await db.execute(select(AuditHashRoot).where(AuditHashRoot.id == root.id))
        ).scalar_one()
        assert leaves_cnt.manifest_json is not None

        # Append-only trigger blocks UPDATE/DELETE on audit_checkpoint_leaves
        with pytest.raises((DatabaseError, OperationalError, IntegrityError)):
            await db.execute(text("UPDATE audit_checkpoint_leaves SET leaf_index = 99"))
            await db.commit()
        await db.rollback()

    # Verify standalone verifier with mocked GCS client validates external WORM read-back cleanly
    app = api_env["app"]
    async with __import__("httpx").AsyncClient(
        transport=__import__("httpx").ASGITransport(app=app), base_url="http://testserver"
    ) as http_c:
        login = await http_c.post("/api/auth/demo-login", json={"demo_profile": "aarav_demo"})
        tok = login.headers["x-aether-session-token"]
        export_bundle = (
            await http_c.get(
                f"/api/audit/export/{AARAV_ID}?format=json",
                headers={"Authorization": f"Bearer {tok}"},
            )
        ).json()

        # Citizen token cannot cross JWT domain into /api/admin/audit/anchors (401), and DPO_VIEWER gets 403 on retry
        assert (
            await http_c.get("/api/admin/audit/anchors", headers={"Authorization": f"Bearer {tok}"})
        ).status_code == 401
        viewer_login = await http_c.post(
            "/api/admin/auth/login",
            json={"username": settings.admin_auditor_username.replace("auditor", "viewer"), "password": settings.admin_viewer_password},
        )
        viewer_tok = viewer_login.headers["x-aether-admin-token"]
        assert (
            await http_c.post(
                f"/api/admin/audit/anchors/{did}/retry",
                headers={"Authorization": f"Bearer {viewer_tok}"},
            )
        ).status_code == 403

        adm_login = await http_c.post(
            "/api/admin/auth/login",
            json={"username": settings.admin_demo_username, "password": settings.admin_demo_password},
        )
        adm_tok = adm_login.headers["x-aether-admin-token"]
        anchors_view = await http_c.get(
            "/api/admin/audit/anchors", headers={"Authorization": f"Bearer {adm_tok}"}
        )
        assert anchors_view.status_code == 200
        anchors_json = anchors_view.json()
        assert anchors_json["summary"]["latest_checkpoint_seq"] >= 1
        assert "user_id" not in json.dumps(anchors_json["deliveries"]).lower()

    ext_ver = verify_audit_anchor.verify_export_bundle(
        export_bundle,
        fetch_external=True,
        min_retention_days=2555,
        gcs_client=fake_client,
    )
    # Note: seed checkpoint #1 was SIMULATED_LOCAL while checkpoint #2 used gcs_worm, both verified cleanly
    assert ext_ver["signature_valid"] is True
    assert ext_ver["merkle_proof_valid"] is True
    assert ext_ver["external_object_verified"] is True
    assert ext_ver["worm_retention_verified"] is True
    assert ext_ver["overall_verification_status"] == "EXTERNALLY_WORM_VERIFIED"

    # Also verify LocalSimulatedAnchorProvider never claims external WORM
    local_p = LocalSimulatedAnchorProvider(settings)
    lsub, _ = await local_p.submit_and_verify(
        checkpoint_seq=99,
        checkpoint_id=str(uuid.uuid4()),
        payload_bytes=b"{}",
        manifest={"checkpoint_id": str(uuid.uuid4())},
    )
    assert lsub.status == "SIMULATED_LOCAL"
    assert lsub.external_worm_verified is False
    assert lsub.worm_retention_verified is False


@pytest.mark.skipif(
    not (
        os.environ.get("AETHER_RUN_LIVE_GCS_ANCHOR_TEST") == "1"
        and os.environ.get("AUDIT_ANCHOR_PROVIDER") == "gcs_worm"
        and os.environ.get("AUDIT_ANCHOR_GCS_BUCKET")
    ),
    reason="Opt-in live GCS WORM integration test disabled (requires preconfigured locked bucket & ADC).",
)
@pytest.mark.asyncio
async def test_optional_live_gcs_worm_config_validation():
    settings = get_settings()
    provider = GcsWormAnchorProvider(settings)
    try:
        cfg = await provider.validate_config()
        assert cfg["configured"] is True
        assert cfg["worm_locked"] is True
    finally:
        await provider.aclose()
