"""Provider-independent external WORM audit anchor abstraction, Local Simulator, and GCS WORM adapter."""
from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from google.api_core import exceptions as gcs_exceptions
from google.cloud import storage

from app.core.config import Settings
from app.core.security import canonical_json_bytes, sha256_hex
from app.db.base import utc_now
from app.modules.audit.merkle import assert_manifest_pii_free


AnchorDeliveryState = Literal[
    "SIMULATED_LOCAL",
    "EXTERNAL_WORM_PENDING",
    "EXTERNAL_WORM_CLAIMED",
    "EXTERNAL_WORM_VERIFIED",
    "ANCHOR_FAILED",
    "ANCHOR_VERIFICATION_FAILED",
]


class AuditAnchorError(Exception):
    """Base error for external WORM anchoring."""

    def __init__(self, error_code: str, message: str, *, http_status: int | None = None) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.http_status = http_status


class AuditAnchorConfigurationError(AuditAnchorError):
    """Raised fail-closed when preconfigured WORM bucket/credentials/retention policy are missing."""


class AuditAnchorTransientError(AuditAnchorError):
    """Raised on network timeouts or upstream 5xx/429 requiring bounded retry."""


class AuditAnchorVerificationError(AuditAnchorError):
    """Raised on object content mismatch, generation mismatch, equivocation, or insufficient WORM lock."""


@dataclass
class AnchorSubmissionResult:
    provider_name: str
    status: AnchorDeliveryState
    anchor_uri: str
    bucket_name: str | None
    object_key: str
    object_generation: str | None
    object_metageneration: str | None
    retention_mode: str
    retention_expires_at: datetime | None
    external_worm_verified: bool
    worm_retention_verified: bool
    provider_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AnchorVerificationResult:
    provider_name: str
    status: AnchorDeliveryState
    object_key: str
    object_generation: str | None
    object_metageneration: str | None
    content_verified: bool
    version_verified: bool
    worm_retention_verified: bool
    retention_mode: str
    retention_expires_at: datetime | None
    failure_reason: str | None = None
    provider_metadata: dict[str, Any] = field(default_factory=dict)


class AuditAnchorProvider(ABC):
    """Provider-independent interface for submitting, reading back, and verifying audit checkpoints."""

    provider_name: str

    @abstractmethod
    async def validate_config(self) -> dict[str, Any]:
        """Dry-run validation without creating, modifying, or locking external buckets."""

    @abstractmethod
    async def submit_and_verify(
        self,
        *,
        checkpoint_seq: int,
        checkpoint_id: str,
        payload_bytes: bytes,
        manifest: dict[str, Any],
    ) -> tuple[AnchorSubmissionResult, AnchorVerificationResult]:
        """Submit checkpoint conditionally, read back object, verify contents & WORM retention."""

    @abstractmethod
    async def read_checkpoint(self, object_key: str) -> tuple[bytes, dict[str, Any]]:
        """Read back checkpoint bytes and provider metadata."""

    @abstractmethod
    async def verify_checkpoint(
        self,
        *,
        object_key: str,
        expected_bytes: bytes,
        expected_generation: str | None = None,
    ) -> AnchorVerificationResult:
        """Verify stored bytes, object generation, and WORM retention configuration."""

    @abstractmethod
    async def inspect_retention(self, object_key: str | None = None) -> dict[str, Any]:
        """Inspect bucket/object WORM lock state read-only."""

    @abstractmethod
    async def health_check(self) -> dict[str, Any]:
        """Return safe non-secret health status."""

    @abstractmethod
    async def aclose(self) -> None:
        """Clean up client connections gracefully."""


def build_deterministic_object_key(
    *, prefix: str, environment: str, checkpoint_seq: int, checkpoint_id: str
) -> str:
    clean_prefix = prefix.strip().strip("/") or "aether-audit-anchors"
    clean_env = (environment.strip().lower() or "local").replace("/", "_")
    return f"{clean_prefix}/v1/{clean_env}/checkpoints/seq-{checkpoint_seq:012d}-{checkpoint_id}.json"


class LocalSimulatedAnchorProvider(AuditAnchorProvider):
    """Offline/CI simulated anchor provider; NEVER reports external WORM verification."""

    provider_name = "local_simulated"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._memory_store: dict[str, tuple[bytes, dict[str, Any]]] = {}

    def _local_dir_path(self) -> Path | None:
        raw = (self.settings.audit_anchor_local_dir or "").strip()
        return Path(raw) if raw else None

    async def validate_config(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "configured": True,
            "external_worm_capable": False,
            "environment": self.settings.app_env,
            "note": "Local simulated anchoring active; does NOT provide external third-party WORM immutability.",
        }

    async def submit_and_verify(
        self,
        *,
        checkpoint_seq: int,
        checkpoint_id: str,
        payload_bytes: bytes,
        manifest: dict[str, Any],
    ) -> tuple[AnchorSubmissionResult, AnchorVerificationResult]:
        object_key = build_deterministic_object_key(
            prefix=self.settings.audit_anchor_gcs_prefix,
            environment=self.settings.app_env,
            checkpoint_seq=checkpoint_seq,
            checkpoint_id=checkpoint_id,
        )
        assert_manifest_pii_free(manifest, object_key=object_key)
        digest = sha256_hex(payload_bytes)
        meta = {
            "mode": "SIMULATED_LOCAL",
            "sha256": digest,
            "checkpoint_seq": checkpoint_seq,
        }
        self._memory_store[object_key] = (payload_bytes, meta)

        base_dir = self._local_dir_path()
        if base_dir is not None:
            target = base_dir / object_key
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(payload_bytes)

        uri = f"local://simulated-checkpoint/{object_key}"
        sub = AnchorSubmissionResult(
            provider_name=self.provider_name,
            status="SIMULATED_LOCAL",
            anchor_uri=uri,
            bucket_name=None,
            object_key=object_key,
            object_generation="local-1",
            object_metageneration="1",
            retention_mode="SIMULATED_NONE",
            retention_expires_at=None,
            external_worm_verified=False,
            worm_retention_verified=False,
            provider_metadata=meta,
        )
        ver = AnchorVerificationResult(
            provider_name=self.provider_name,
            status="SIMULATED_LOCAL",
            object_key=object_key,
            object_generation="local-1",
            object_metageneration="1",
            content_verified=True,
            version_verified=True,
            worm_retention_verified=False,
            retention_mode="SIMULATED_NONE",
            retention_expires_at=None,
            failure_reason=None,
            provider_metadata=meta,
        )
        return sub, ver

    async def read_checkpoint(self, object_key: str) -> tuple[bytes, dict[str, Any]]:
        if object_key in self._memory_store:
            return self._memory_store[object_key]
        base_dir = self._local_dir_path()
        if base_dir is not None:
            target = base_dir / object_key
            if target.exists():
                data = target.read_bytes()
                return data, {"mode": "SIMULATED_LOCAL", "sha256": sha256_hex(data)}
        raise AuditAnchorVerificationError(
            "LOCAL_ANCHOR_OBJECT_NOT_FOUND",
            f"Simulated checkpoint '{object_key}' not present in local store.",
        )

    async def verify_checkpoint(
        self,
        *,
        object_key: str,
        expected_bytes: bytes,
        expected_generation: str | None = None,
    ) -> AnchorVerificationResult:
        try:
            data, meta = await self.read_checkpoint(object_key)
            match = sha256_hex(data) == sha256_hex(expected_bytes)
            return AnchorVerificationResult(
                provider_name=self.provider_name,
                status="SIMULATED_LOCAL" if match else "ANCHOR_VERIFICATION_FAILED",
                object_key=object_key,
                object_generation="local-1",
                object_metageneration="1",
                content_verified=match,
                version_verified=True,
                worm_retention_verified=False,
                retention_mode="SIMULATED_NONE",
                retention_expires_at=None,
                failure_reason=None if match else "Local simulated bytes mismatch",
                provider_metadata=meta,
            )
        except AuditAnchorError as exc:
            return AnchorVerificationResult(
                provider_name=self.provider_name,
                status="SIMULATED_LOCAL",
                object_key=object_key,
                object_generation=None,
                object_metageneration=None,
                content_verified=False,
                version_verified=False,
                worm_retention_verified=False,
                retention_mode="SIMULATED_NONE",
                retention_expires_at=None,
                failure_reason=exc.message,
            )

    async def inspect_retention(self, object_key: str | None = None) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "retention_mode": "SIMULATED_NONE",
            "worm_retention_verified": False,
        }

    async def health_check(self) -> dict[str, Any]:
        return await self.validate_config()

    async def aclose(self) -> None:
        return None


class GcsWormAnchorProvider(AuditAnchorProvider):
    """Google Cloud Storage WORM adapter verifying Bucket Lock / Object Retention Lock without ever mutating policies."""

    provider_name = "gcs_worm"

    def __init__(
        self,
        settings: Settings,
        *,
        client: Any | None = None,
    ) -> None:
        self.settings = settings
        self._injected_client = client
        self._client: Any | None = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            proj = (self.settings.audit_anchor_gcs_project or "").strip() or None
            self._client = storage.Client(project=proj)
            return self._client
        except Exception as exc:
            raise AuditAnchorConfigurationError(
                "GCS_CREDENTIALS_UNAVAILABLE",
                f"Google Cloud Storage ADC/credentials unavailable ({type(exc).__name__}).",
            ) from exc

    def _require_bucket_name(self) -> str:
        bucket_name = (self.settings.audit_anchor_gcs_bucket or "").strip()
        if not bucket_name:
            raise AuditAnchorConfigurationError(
                "GCS_BUCKET_UNCONFIGURED",
                "AUDIT_ANCHOR_GCS_BUCKET is not set for external WORM anchoring.",
            )
        return bucket_name

    @staticmethod
    def _classify_gcs_exception(exc: Exception) -> AuditAnchorError:
        if isinstance(exc, AuditAnchorError):
            return exc
        if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
            return AuditAnchorTransientError(
                "GCS_TIMEOUT", "GCS external WORM operation timed out cleanly.", http_status=504
            )
        if isinstance(exc, gcs_exceptions.TooManyRequests):
            return AuditAnchorTransientError("GCS_RATE_LIMITED", "GCS HTTP 429 rate limited.", http_status=429)
        if isinstance(
            exc,
            (
                gcs_exceptions.ServiceUnavailable,
                gcs_exceptions.InternalServerError,
                gcs_exceptions.BadGateway,
                gcs_exceptions.GatewayTimeout,
            ),
        ):
            return AuditAnchorTransientError(
                "GCS_UPSTREAM_UNAVAILABLE",
                f"GCS transient error ({type(exc).__name__}).",
                http_status=getattr(exc, "code", 503),
            )
        if isinstance(exc, gcs_exceptions.PreconditionFailed):
            return AuditAnchorVerificationError(
                "GCS_PRECONDITION_FAILED",
                "Conditional create precondition (if_generation_match=0) failed.",
                http_status=412,
            )
        if isinstance(exc, (gcs_exceptions.Forbidden, gcs_exceptions.Unauthorized)):
            return AuditAnchorConfigurationError(
                "GCS_ACCESS_DENIED",
                f"GCS permission/IAM check denied ({type(exc).__name__}).",
                http_status=getattr(exc, "code", 403),
            )
        if isinstance(exc, gcs_exceptions.NotFound):
            return AuditAnchorConfigurationError(
                "GCS_BUCKET_OR_OBJECT_NOT_FOUND",
                "Configured GCS WORM bucket or object was not found.",
                http_status=404,
            )
        return AuditAnchorTransientError(
            "GCS_ERROR",
            f"GCS operation failed ({type(exc).__name__}).",
            http_status=getattr(exc, "code", None),
        )

    def _evaluate_retention(
        self, bucket: Any, blob: Any | None = None
    ) -> tuple[bool, str, datetime | None, str | None]:
        """Inspect Bucket Lock & Object Retention strictly read-only; NEVER modifies bucket or lock."""
        now = utc_now()
        min_days = max(1, int(self.settings.audit_anchor_min_retention_days))
        min_seconds = min_days * 86400

        bucket_locked = bool(getattr(bucket, "retention_policy_locked", False))
        bucket_period = getattr(bucket, "retention_period", None)
        bucket_obj_ret_mode = str(getattr(bucket, "object_retention_mode", "") or "")

        blob_ret = getattr(blob, "retention", None) if blob is not None else None
        blob_ret_mode = str(getattr(blob_ret, "mode", "") or "") if blob_ret else ""
        blob_retain_until = getattr(blob_ret, "retain_until_time", None) if blob_ret else None
        blob_exp = getattr(blob, "retention_expiration_time", None) if blob is not None else None
        if blob_exp is None:
            blob_exp = blob_retain_until

        effective_exp = blob_exp
        if effective_exp is None and bucket_period and blob is not None:
            base_ts = getattr(blob, "time_created", None) or now
            if base_ts.tzinfo is None:
                base_ts = base_ts.replace(tzinfo=timezone.utc)
            effective_exp = base_ts + timedelta(seconds=int(bucket_period))
        if effective_exp is not None and effective_exp.tzinfo is None:
            effective_exp = effective_exp.replace(tzinfo=timezone.utc)

        if bucket_locked and bucket_period and int(bucket_period) >= min_seconds:
            return True, "BUCKET_LOCKED", effective_exp, None

        if bucket_locked and bucket_period and int(bucket_period) < min_seconds:
            return (
                False,
                "BUCKET_LOCKED_INSUFFICIENT_DURATION",
                effective_exp,
                f"Bucket retention_period={bucket_period}s is below required minimum {min_seconds}s.",
            )

        if blob_ret_mode.lower() == "locked" and effective_exp is not None:
            remaining_s = (effective_exp - now).total_seconds()
            if remaining_s >= (min_seconds - 120):
                return True, "OBJECT_LOCKED", effective_exp, None
            return (
                False,
                "OBJECT_LOCKED_INSUFFICIENT_DURATION",
                effective_exp,
                "Object retention expiration falls short of required minimum retention window.",
            )

        if blob_ret_mode.lower() == "unlocked" or (bucket_period and not bucket_locked):
            return (
                False,
                "UNLOCKED_RETENTION",
                effective_exp,
                "WORM retention exists in UNLOCKED mode; locked Bucket Lock or Locked Object Retention is required.",
            )

        if bucket_obj_ret_mode.lower() == "enabled" and blob is None:
            return False, "OBJECT_RETENTION_ENABLED_UNCHECKED", None, "Bucket supports Object Retention; verified per object."

        return (
            False,
            "MISSING_RETENTION_POLICY",
            effective_exp,
            "Target GCS bucket has neither a locked Bucket Retention Policy nor Locked Object Retention.",
        )

    def _sync_validate_config(self) -> dict[str, Any]:
        bucket_name = self._require_bucket_name()
        client = self._get_client()
        bucket = client.bucket(bucket_name)
        bucket.reload(timeout=float(self.settings.audit_anchor_timeout_seconds))

        location = str(getattr(bucket, "location", "") or "").lower()
        expected_region = self.settings.audit_anchor_gcs_region.strip().lower()
        region_matches = (not expected_region) or (location == expected_region)

        ret_ok, ret_mode, _exp, ret_err = self._evaluate_retention(bucket, None)
        if not region_matches:
            reason = (
                f"Bucket region '{location}' does not match configured AUDIT_ANCHOR_GCS_REGION '{expected_region}'."
            )
            return {
                "provider": self.provider_name,
                "configured": False,
                "bucket": bucket_name,
                "location": location,
                "region_matches": False,
                "retention_mode": ret_mode,
                "worm_locked": ret_ok,
                "error": reason,
            }

        return {
            "provider": self.provider_name,
            "configured": bool(ret_ok or not self.settings.audit_anchor_require_locked_retention),
            "bucket": bucket_name,
            "location": location,
            "region_matches": True,
            "retention_mode": ret_mode,
            "worm_locked": ret_ok,
            "error": ret_err if self.settings.audit_anchor_require_locked_retention and not ret_ok else None,
        }

    async def validate_config(self) -> dict[str, Any]:
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._sync_validate_config),
                timeout=float(self.settings.audit_anchor_timeout_seconds),
            )
        except Exception as exc:
            err = self._classify_gcs_exception(exc)
            return {
                "provider": self.provider_name,
                "configured": False,
                "bucket": self.settings.audit_anchor_gcs_bucket or None,
                "region_matches": False,
                "worm_locked": False,
                "error_code": err.error_code,
                "error": err.message,
            }

    def _sync_submit_and_verify(
        self,
        *,
        checkpoint_seq: int,
        checkpoint_id: str,
        payload_bytes: bytes,
        manifest: dict[str, Any],
    ) -> tuple[AnchorSubmissionResult, AnchorVerificationResult]:
        bucket_name = self._require_bucket_name()
        object_key = build_deterministic_object_key(
            prefix=self.settings.audit_anchor_gcs_prefix,
            environment=self.settings.app_env,
            checkpoint_seq=checkpoint_seq,
            checkpoint_id=checkpoint_id,
        )
        safe_meta = {
            "schema_version": str(manifest.get("schema_version", "1.0.0")),
            "checkpoint_seq": str(checkpoint_seq),
            "merkle_construction_version": str(manifest.get("merkle_construction_version", "aether-merkle-v1")),
            "key_id": str(manifest.get("key_id", "")),
        }
        assert_manifest_pii_free(manifest, object_key=object_key, metadata=safe_meta)

        client = self._get_client()
        bucket = client.bucket(bucket_name)
        timeout_s = float(self.settings.audit_anchor_timeout_seconds)
        bucket.reload(timeout=timeout_s)

        location = str(getattr(bucket, "location", "") or "").lower()
        expected_region = self.settings.audit_anchor_gcs_region.strip().lower()
        if expected_region and location != expected_region:
            raise AuditAnchorConfigurationError(
                "GCS_REGION_MISMATCH",
                f"Configured bucket region '{location}' != AUDIT_ANCHOR_GCS_REGION '{expected_region}'.",
            )

        bucket_ret_ok, bucket_ret_mode, _, bucket_ret_err = self._evaluate_retention(bucket, None)
        # Fail closed BEFORE write if locked retention is required and bucket isn't BucketLocked
        # (unless object retention is explicitly enabled and verified post-write).
        obj_ret_enabled = str(getattr(bucket, "object_retention_mode", "") or "").lower() == "enabled"
        if self.settings.audit_anchor_require_locked_retention and not (bucket_ret_ok or obj_ret_enabled):
            raise AuditAnchorConfigurationError(
                "GCS_WORM_RETENTION_NOT_CONFIGURED",
                bucket_ret_err
                or "Bucket must have a pre-locked Bucket Retention Policy or Object Retention enabled.",
            )

        blob = bucket.blob(object_key)
        blob.metadata = safe_meta
        expected_hash = sha256_hex(payload_bytes)

        try:
            blob.upload_from_string(
                payload_bytes,
                content_type="application/json",
                if_generation_match=0,
                timeout=timeout_s,
            )
        except gcs_exceptions.PreconditionFailed as pre_exc:
            # Idempotent retry recovery: if exact same bytes exist at same key, continue to read-back verification;
            # if different bytes exist, fail closed as equivocation.
            existing = bucket.get_blob(object_key, timeout=timeout_s)
            if existing is None:
                raise AuditAnchorVerificationError(
                    "GCS_PRECONDITION_CONFLICT",
                    "Conditional create failed and object not readable.",
                    http_status=412,
                ) from pre_exc
            existing_bytes = existing.download_as_bytes(timeout=timeout_s)
            if sha256_hex(existing_bytes) != expected_hash:
                raise AuditAnchorVerificationError(
                    "ANCHOR_EQUIVOCATION_DETECTED",
                    f"Existing object at '{object_key}' has different digest than proposed checkpoint!",
                    http_status=412,
                ) from pre_exc

        # Mandatory read-back verification from independent storage
        verify_res = self._sync_verify_checkpoint(
            object_key=object_key,
            expected_bytes=payload_bytes,
            expected_generation=None,
            loaded_bucket=bucket,
        )
        uri = f"gs://{bucket_name}/{object_key}"
        final_state: AnchorDeliveryState = (
            "EXTERNAL_WORM_VERIFIED"
            if (verify_res.content_verified and verify_res.worm_retention_verified)
            else "ANCHOR_VERIFICATION_FAILED"
        )
        if not self.settings.audit_anchor_require_locked_retention and verify_res.content_verified:
            final_state = "EXTERNAL_WORM_VERIFIED"

        sub = AnchorSubmissionResult(
            provider_name=self.provider_name,
            status=final_state,
            anchor_uri=uri,
            bucket_name=bucket_name,
            object_key=object_key,
            object_generation=verify_res.object_generation,
            object_metageneration=verify_res.object_metageneration,
            retention_mode=verify_res.retention_mode,
            retention_expires_at=verify_res.retention_expires_at,
            external_worm_verified=(final_state == "EXTERNAL_WORM_VERIFIED" and verify_res.worm_retention_verified),
            worm_retention_verified=verify_res.worm_retention_verified,
            provider_metadata=verify_res.provider_metadata,
        )
        if final_state != "EXTERNAL_WORM_VERIFIED":
            raise AuditAnchorVerificationError(
                "ANCHOR_VERIFICATION_FAILED",
                verify_res.failure_reason or "GCS read-back or WORM retention verification failed.",
            )
        return sub, verify_res

    def _sync_verify_checkpoint(
        self,
        *,
        object_key: str,
        expected_bytes: bytes,
        expected_generation: str | None = None,
        loaded_bucket: Any | None = None,
    ) -> AnchorVerificationResult:
        bucket_name = self._require_bucket_name()
        timeout_s = float(self.settings.audit_anchor_timeout_seconds)
        client = self._get_client()
        bucket = loaded_bucket or client.bucket(bucket_name)
        if loaded_bucket is None:
            bucket.reload(timeout=timeout_s)

        blob = bucket.get_blob(object_key, timeout=timeout_s)
        if blob is None:
            return AnchorVerificationResult(
                provider_name=self.provider_name,
                status="ANCHOR_VERIFICATION_FAILED",
                object_key=object_key,
                object_generation=None,
                object_metageneration=None,
                content_verified=False,
                version_verified=False,
                worm_retention_verified=False,
                retention_mode="OBJECT_MISSING",
                retention_expires_at=None,
                failure_reason=f"Object '{object_key}' missing during GCS read-back.",
            )
        blob.reload(timeout=timeout_s)
        downloaded = blob.download_as_bytes(timeout=timeout_s)
        actual_hash = sha256_hex(downloaded)
        expected_hash = sha256_hex(expected_bytes)
        content_ok = actual_hash == expected_hash

        gen = str(getattr(blob, "generation", "") or "")
        metagen = str(getattr(blob, "metageneration", "") or "")
        version_ok = True if not expected_generation else (gen == str(expected_generation))

        ret_ok, ret_mode, ret_exp, ret_err = self._evaluate_retention(bucket, blob)
        failure_parts: list[str] = []
        if not content_ok:
            failure_parts.append("Downloaded manifest SHA-256 mismatch")
        if not version_ok:
            failure_parts.append(f"Generation mismatch (expected={expected_generation}, actual={gen})")
        if self.settings.audit_anchor_require_locked_retention and not ret_ok:
            failure_parts.append(ret_err or f"Retention verification failed ({ret_mode})")

        ok = content_ok and version_ok and (ret_ok or not self.settings.audit_anchor_require_locked_retention)
        return AnchorVerificationResult(
            provider_name=self.provider_name,
            status="EXTERNAL_WORM_VERIFIED" if ok else "ANCHOR_VERIFICATION_FAILED",
            object_key=object_key,
            object_generation=gen or None,
            object_metageneration=metagen or None,
            content_verified=content_ok,
            version_verified=version_ok,
            worm_retention_verified=ret_ok,
            retention_mode=ret_mode,
            retention_expires_at=ret_exp,
            failure_reason="; ".join(failure_parts) if failure_parts else None,
            provider_metadata={
                "bucket": bucket_name,
                "location": str(getattr(bucket, "location", "") or "").lower(),
                "crc32c": getattr(blob, "crc32c", None),
                "md5_hash": getattr(blob, "md5_hash", None),
                "sha256": actual_hash,
            },
        )

    async def submit_and_verify(
        self,
        *,
        checkpoint_seq: int,
        checkpoint_id: str,
        payload_bytes: bytes,
        manifest: dict[str, Any],
    ) -> tuple[AnchorSubmissionResult, AnchorVerificationResult]:
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(
                    self._sync_submit_and_verify,
                    checkpoint_seq=checkpoint_seq,
                    checkpoint_id=checkpoint_id,
                    payload_bytes=payload_bytes,
                    manifest=manifest,
                ),
                timeout=float(self.settings.audit_anchor_timeout_seconds) + 2.0,
            )
        except Exception as exc:
            raise self._classify_gcs_exception(exc) from exc

    async def read_checkpoint(self, object_key: str) -> tuple[bytes, dict[str, Any]]:
        def _read() -> tuple[bytes, dict[str, Any]]:
            bucket_name = self._require_bucket_name()
            timeout_s = float(self.settings.audit_anchor_timeout_seconds)
            bucket = self._get_client().bucket(bucket_name)
            blob = bucket.get_blob(object_key, timeout=timeout_s)
            if blob is None:
                raise AuditAnchorConfigurationError(
                    "GCS_OBJECT_NOT_FOUND", f"Object '{object_key}' not found in '{bucket_name}'."
                )
            blob.reload(timeout=timeout_s)
            data = blob.download_as_bytes(timeout=timeout_s)
            return data, {
                "generation": str(getattr(blob, "generation", "") or ""),
                "metageneration": str(getattr(blob, "metageneration", "") or ""),
                "crc32c": getattr(blob, "crc32c", None),
            }

        try:
            return await asyncio.wait_for(
                asyncio.to_thread(_read),
                timeout=float(self.settings.audit_anchor_timeout_seconds),
            )
        except Exception as exc:
            raise self._classify_gcs_exception(exc) from exc

    async def verify_checkpoint(
        self,
        *,
        object_key: str,
        expected_bytes: bytes,
        expected_generation: str | None = None,
    ) -> AnchorVerificationResult:
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(
                    self._sync_verify_checkpoint,
                    object_key=object_key,
                    expected_bytes=expected_bytes,
                    expected_generation=expected_generation,
                ),
                timeout=float(self.settings.audit_anchor_timeout_seconds) + 2.0,
            )
        except Exception as exc:
            err = self._classify_gcs_exception(exc)
            return AnchorVerificationResult(
                provider_name=self.provider_name,
                status="ANCHOR_VERIFICATION_FAILED",
                object_key=object_key,
                object_generation=expected_generation,
                object_metageneration=None,
                content_verified=False,
                version_verified=False,
                worm_retention_verified=False,
                retention_mode="UNVERIFIED",
                retention_expires_at=None,
                failure_reason=err.message,
            )

    async def inspect_retention(self, object_key: str | None = None) -> dict[str, Any]:
        return await self.validate_config()

    async def health_check(self) -> dict[str, Any]:
        return await self.validate_config()

    async def aclose(self) -> None:
        if self._client is not None and self._injected_client is None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None


def build_anchor_provider(
    settings: Settings, *, gcs_client: Any | None = None
) -> AuditAnchorProvider:
    if settings.audit_anchor_provider == "gcs_worm":
        return GcsWormAnchorProvider(settings, client=gcs_client)
    return LocalSimulatedAnchorProvider(settings)


def canonical_external_envelope_bytes(
    *,
    manifest: dict[str, Any],
    manifest_sha256: str,
    signature_b64: str,
) -> bytes:
    """Deterministic canonical bytes uploaded as external checkpoint object."""
    return canonical_json_bytes(
        {
            **manifest,
            "manifest_sha256": manifest_sha256,
            "signature_alg": "Ed25519",
            "signature_b64": signature_b64,
        }
    )
