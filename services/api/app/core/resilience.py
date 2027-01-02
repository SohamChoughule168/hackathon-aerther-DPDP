"""Shared Phase 5C circuit breakers, bulkheads, and PII-redacted operational telemetry."""
from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import time
from typing import Any, Literal

from app.core.logging import sanitize_log_text


class CircuitBreaker:
    """Thread/async-safe circuit breaker isolating external failures across subsystems."""

    def __init__(self, *, threshold: int = 3, cooldown_seconds: float = 60.0) -> None:
        self.threshold = max(1, int(threshold))
        self.cooldown_seconds = max(1.0, float(cooldown_seconds))
        self._failure_count = 0
        self._opened_at: float | None = None
        self._half_open_probe_active = False

    @property
    def failure_count(self) -> int:
        return self._failure_count

    def current_state(self) -> Literal["CLOSED", "OPEN", "HALF_OPEN"]:
        if self._opened_at is None:
            return "CLOSED"
        if (time.monotonic() - self._opened_at) >= self.cooldown_seconds:
            return "HALF_OPEN"
        return "OPEN"

    def cooldown_remaining_seconds(self) -> float:
        if self._opened_at is None:
            return 0.0
        rem = self.cooldown_seconds - (time.monotonic() - self._opened_at)
        return round(max(0.0, rem), 2)

    def allow_request(self) -> bool:
        state = self.current_state()
        if state == "CLOSED":
            return True
        if state == "HALF_OPEN":
            if self._half_open_probe_active:
                return False
            self._half_open_probe_active = True
            return True
        return False

    def record_success(self) -> None:
        self._failure_count = 0
        self._opened_at = None
        self._half_open_probe_active = False

    def record_failure(self) -> None:
        state = self.current_state()
        self._half_open_probe_active = False
        if state == "HALF_OPEN":
            self._opened_at = time.monotonic()
            self._failure_count = self.threshold
            return
        self._failure_count += 1
        if self._failure_count >= self.threshold:
            self._opened_at = time.monotonic()

    def reset(self) -> None:
        self._failure_count = 0
        self._opened_at = None
        self._half_open_probe_active = False


class WebhookCircuitRegistry:
    """Per-fiduciary circuit breakers and concurrency bulkheads for webhook delivery."""

    def __init__(self) -> None:
        self._breakers: dict[str, CircuitBreaker] = {}
        self._semaphores: dict[str, asyncio.Semaphore] = {}
        self._concurrency_limit = 4

    def sync_limits(
        self,
        *,
        threshold: int,
        cooldown_seconds: float,
        concurrency_limit: int,
    ) -> None:
        limit = max(1, int(concurrency_limit))
        recreate_sem = limit != self._concurrency_limit
        self._concurrency_limit = limit
        for slug, br in self._breakers.items():
            br.threshold = max(1, int(threshold))
            br.cooldown_seconds = max(1.0, float(cooldown_seconds))
            if recreate_sem:
                self._semaphores[slug] = asyncio.Semaphore(limit)

    def get_breaker(
        self,
        fiduciary_slug: str,
        *,
        threshold: int = 3,
        cooldown_seconds: float = 30.0,
    ) -> CircuitBreaker:
        key = fiduciary_slug.lower().strip()
        if key not in self._breakers:
            self._breakers[key] = CircuitBreaker(
                threshold=threshold, cooldown_seconds=cooldown_seconds
            )
        return self._breakers[key]

    def get_semaphore(self, fiduciary_slug: str, concurrency_limit: int = 4) -> asyncio.Semaphore:
        key = fiduciary_slug.lower().strip()
        limit = max(1, int(concurrency_limit))
        if key not in self._semaphores or limit != self._concurrency_limit:
            self._concurrency_limit = limit
            self._semaphores[key] = asyncio.Semaphore(limit)
        return self._semaphores[key]

    def snapshot(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for slug in ("reliance", "best", "tata"):
            br = self._breakers.get(slug)
            if br is None:
                out[slug] = {"state": "CLOSED", "failures": 0, "cooldown_remaining_s": 0.0}
            else:
                out[slug] = {
                    "state": br.current_state(),
                    "failures": br.failure_count,
                    "cooldown_remaining_s": br.cooldown_remaining_seconds(),
                }
        return out

    def reset_all(self) -> None:
        for br in self._breakers.values():
            br.reset()


@dataclass
class RuntimeTelemetry:
    """In-memory PII-redacted counters & failure log for operational diagnostics."""

    api_errors_total: int = 0
    webhook_deliveries_succeeded: int = 0
    webhook_deliveries_retried: int = 0
    webhook_deliveries_dlq: int = 0
    webhook_lease_recoveries: int = 0
    anchor_verifications_succeeded: int = 0
    anchor_failures: int = 0
    anchor_lease_recoveries: int = 0
    ai_requests_total: int = 0
    ai_failures: int = 0
    _webhook_latencies_ms: deque[float] = field(default_factory=lambda: deque(maxlen=100))
    _ai_latencies_ms: deque[float] = field(default_factory=lambda: deque(maxlen=100))
    _recent_failures: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=25))

    def record_api_error(self, *, path: str, error_code: str, correlation_id: str | None = None) -> None:
        self.api_errors_total += 1
        self.record_failure(
            subsystem="api",
            target=path,
            error_code=error_code,
            message=f"API failure at {path}",
            correlation_id=correlation_id,
        )

    def record_webhook_result(
        self,
        *,
        outcome: Literal["ACK", "RETRY", "DLQ", "LEASE_RECOVERED"],
        fiduciary_slug: str,
        latency_ms: float | None = None,
        error_code: str | None = None,
        correlation_id: str | None = None,
    ) -> None:
        if latency_ms is not None:
            self._webhook_latencies_ms.append(round(latency_ms, 2))
        if outcome == "ACK":
            self.webhook_deliveries_succeeded += 1
        elif outcome == "RETRY":
            self.webhook_deliveries_retried += 1
            self.record_failure(
                subsystem="webhook_outbox",
                target=fiduciary_slug,
                error_code=error_code or "WEBHOOK_RETRY",
                message="Transient webhook delivery failure scheduled for retry.",
                correlation_id=correlation_id,
            )
        elif outcome == "DLQ":
            self.webhook_deliveries_dlq += 1
            self.record_failure(
                subsystem="webhook_outbox",
                target=fiduciary_slug,
                error_code=error_code or "WEBHOOK_DLQ",
                message="Webhook delivery moved to dead-letter queue.",
                correlation_id=correlation_id,
            )
        elif outcome == "LEASE_RECOVERED":
            self.webhook_lease_recoveries += 1
            self.record_failure(
                subsystem="webhook_outbox",
                target=fiduciary_slug,
                error_code=error_code or "STALE_DISPATCH_LEASE_RECOVERED",
                message="Recovered stale webhook dispatch lease cleanly.",
                correlation_id=correlation_id,
            )

    def record_anchor_result(
        self,
        *,
        outcome: Literal["VERIFIED", "FAILED", "RETRY", "LEASE_RECOVERED"],
        checkpoint_seq: int | None = None,
        error_code: str | None = None,
    ) -> None:
        if outcome == "VERIFIED":
            self.anchor_verifications_succeeded += 1
        elif outcome == "LEASE_RECOVERED":
            self.anchor_lease_recoveries += 1
        else:
            self.anchor_failures += 1
            self.record_failure(
                subsystem="audit_anchor",
                target=f"seq-{checkpoint_seq or 0}",
                error_code=error_code or "ANCHOR_ERROR",
                message="External audit anchoring reported transient or verification error.",
            )

    def record_ai_result(
        self,
        *,
        success: bool,
        latency_ms: float | None = None,
        error_code: str | None = None,
        correlation_id: str | None = None,
    ) -> None:
        self.ai_requests_total += 1
        if latency_ms is not None:
            self._ai_latencies_ms.append(round(latency_ms, 2))
        if not success:
            self.ai_failures += 1
            self.record_failure(
                subsystem="ai_scanner",
                target="provider",
                error_code=error_code or "AI_ERROR",
                message="AI scanner invocation failed safely without affecting consent state.",
                correlation_id=correlation_id,
            )

    def record_failure(
        self,
        *,
        subsystem: str,
        target: str,
        error_code: str,
        message: str,
        correlation_id: str | None = None,
    ) -> None:
        self._recent_failures.appendleft(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "subsystem": sanitize_log_text(subsystem)[:32],
                "target": sanitize_log_text(target)[:64],
                "error_code": sanitize_log_text(error_code)[:64],
                "message": sanitize_log_text(message)[:200],
                "correlation_id": sanitize_log_text(correlation_id)[:64] if correlation_id else None,
            }
        )

    def snapshot(self) -> dict[str, Any]:
        wh_avg = (
            round(sum(self._webhook_latencies_ms) / len(self._webhook_latencies_ms), 2)
            if self._webhook_latencies_ms
            else 0.0
        )
        ai_avg = (
            round(sum(self._ai_latencies_ms) / len(self._ai_latencies_ms), 2)
            if self._ai_latencies_ms
            else 0.0
        )
        return {
            "api_errors_total": self.api_errors_total,
            "webhook_deliveries_succeeded": self.webhook_deliveries_succeeded,
            "webhook_deliveries_retried": self.webhook_deliveries_retried,
            "webhook_deliveries_dlq": self.webhook_deliveries_dlq,
            "webhook_lease_recoveries": self.webhook_lease_recoveries,
            "webhook_latency_avg_ms": wh_avg,
            "anchor_verifications_succeeded": self.anchor_verifications_succeeded,
            "anchor_failures": self.anchor_failures,
            "anchor_lease_recoveries": self.anchor_lease_recoveries,
            "ai_requests_total": self.ai_requests_total,
            "ai_failures": self.ai_failures,
            "ai_latency_avg_ms": ai_avg,
            "recent_failures": list(self._recent_failures)[:15],
        }

    def reset(self) -> None:
        self.api_errors_total = 0
        self.webhook_deliveries_succeeded = 0
        self.webhook_deliveries_retried = 0
        self.webhook_deliveries_dlq = 0
        self.webhook_lease_recoveries = 0
        self.anchor_verifications_succeeded = 0
        self.anchor_failures = 0
        self.anchor_lease_recoveries = 0
        self.ai_requests_total = 0
        self.ai_failures = 0
        self._webhook_latencies_ms.clear()
        self._ai_latencies_ms.clear()
        self._recent_failures.clear()


_webhook_circuits = WebhookCircuitRegistry()
_anchor_circuit = CircuitBreaker(threshold=3, cooldown_seconds=60.0)
_runtime_telemetry = RuntimeTelemetry()


def get_webhook_circuits() -> WebhookCircuitRegistry:
    return _webhook_circuits


def get_anchor_circuit() -> CircuitBreaker:
    return _anchor_circuit


def get_telemetry() -> RuntimeTelemetry:
    return _runtime_telemetry
