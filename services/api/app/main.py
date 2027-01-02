"""AETHER '27 Consent Manager FastAPI entrypoint with sanitized errors, CORS, and lifespan seeding."""
from __future__ import annotations

from contextlib import asynccontextmanager
import time
from typing import Any
import uuid

import httpx
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text

from app.core.config import get_settings
from app.core.deps import set_security_store
from app.core.logging import configure_logging, correlation_id_ctx, sanitize_log_text
from app.core.resilience import get_anchor_circuit, get_telemetry, get_webhook_circuits
from app.core.security import SecurityStore
from app.db.models import AuditAnchorDelivery, Base, WebhookDelivery
from app.db.seed import seed_demo_data
from app.db.session import get_db_manager, sync_sqlite_append_only_triggers
from app.modules.admin.router import router as admin_router
from app.modules.ai_scanner.providers import get_ai_registry
from app.modules.ai_scanner.router import router as ai_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.consents.router import router as consents_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.webhooks.router import router as webhooks_router
from app.schemas import HealthResponse, ReadinessResponse


logger = configure_logging()
settings = get_settings()
sec_store = SecurityStore(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    set_security_store(sec_store)
    await sec_store.startup()
    mgr = get_db_manager()
    if settings.is_sqlite:
        async with mgr.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(sync_sqlite_append_only_triggers)
    if settings.demo_mode_enabled:
        async with mgr.session_factory() as session:
            await seed_demo_data(session, settings)
    logger.info("Consent Manager API started env=%s sqlite=%s", settings.app_env, settings.is_sqlite)
    yield
    logger.info("Consent Manager API shutting down gracefully")
    await get_ai_registry().aclose()
    await sec_store.shutdown()
    await mgr.dispose()


app = FastAPI(
    title="AETHER '27 — Citizen-First DPDP Consent Manager API",
    version="2.1.0",
    description=(
        "Data-blind DPDP Consent Manager prototype (unregistered; Reliance/BEST/Tata simulators only)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Aether-CSRF"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    req_corr = (
        request.headers.get("x-correlation-id")
        or request.headers.get("x-request-id")
        or str(uuid.uuid4())
    )
    tok = correlation_id_ctx.set(req_corr)
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
        dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers["X-Correlation-ID"] = req_corr
        logger.info(
            "http_request method=%s path=%s status=%d duration_ms=%.2f",
            request.method,
            request.url.path,
            response.status_code,
            dur_ms,
        )
        return response
    finally:
        correlation_id_ctx.reset(tok)


@app.exception_handler(HTTPException)
async def sanitized_http_exception(_req: Request, exc: HTTPException):
    if isinstance(exc.detail, dict):
        code = str(exc.detail.get("error_code") or exc.detail.get("code") or "HTTP_ERROR")
        msg = sanitize_log_text(str(exc.detail.get("message") or "Request rejected."))
        corr_id = exc.detail.get("correlation_id")
        details = exc.detail.get("details")
    else:
        code = "HTTP_ERROR"
        msg = sanitize_log_text(str(exc.detail))
        corr_id = None
        details = None
    if exc.status_code >= 500:
        get_telemetry().record_api_error(
            path=_req.url.path, error_code=code, correlation_id=corr_id
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": code,
                "message": msg,
                "correlation_id": corr_id,
                "details": details,
            }
        },
    )


@app.exception_handler(RequestValidationError)
async def sanitized_validation_exception(_req: Request, exc: RequestValidationError):
    clean_locs = [
        {
            "loc": ".".join(str(p) for p in err.get("loc", [])),
            "msg": sanitize_log_text(str(err.get("msg", "Invalid field"))),
        }
        for err in exc.errors()[:5]
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Input failed schema validation.",
                "details": {"fields": clean_locs},
            }
        },
    )


@app.exception_handler(Exception)
async def sanitized_unhandled_exception(_req: Request, exc: Exception):
    logger.error("Unhandled API exception: %s", type(exc).__name__)
    get_telemetry().record_api_error(
        path=_req.url.path,
        error_code=type(exc).__name__,
        correlation_id=correlation_id_ctx.get(),
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred.",
            }
        },
    )


@app.get("/api/health", response_model=HealthResponse, tags=["Auth"])
async def health_check() -> HealthResponse:
    db_ok = "error"
    degraded: list[str] = []
    mgr = get_db_manager()
    try:
        async with mgr.session_factory() as session:
            await session.execute(text("SELECT 1"))
            db_ok = "sqlite" if settings.is_sqlite else "postgresql"
    except Exception:
        db_ok = "unreachable"
        degraded.append("database_unreachable")
    redis_ok, redis_mode = await sec_store.health_ok()
    if not redis_ok:
        degraded.append("redis_unreachable")
    ai_circuit = get_ai_registry().get_health(settings).circuit_state
    if ai_circuit == "OPEN":
        degraded.append("ai_circuit_open")
    if get_anchor_circuit().current_state() == "OPEN":
        degraded.append("anchor_circuit_open")
    return HealthResponse(
        status="ok" if db_ok not in ("error", "unreachable") and redis_ok and not degraded else "degraded",
        database=db_ok,
        redis=redis_mode,
        degraded_reasons=degraded,
        prototype_disclaimer=(
            "Hackathon prototype (NOT a registered DPDP Consent Manager). Fiduciary endpoints are simulators only."
        ),
    )


@app.get("/api/ready", response_model=ReadinessResponse, tags=["Auth"])
async def readiness_check():
    db_ok = "error"
    dlq_count = 0
    anchor_pending = 0
    anchor_failed = 0
    degraded: list[str] = []
    mgr = get_db_manager()
    try:
        async with mgr.session_factory() as session:
            await session.execute(text("SELECT 1"))
            db_ok = "sqlite" if settings.is_sqlite else "postgresql"
            dlq_count = int(
                (
                    await session.execute(
                        select(func.count(WebhookDelivery.id)).where(
                            WebhookDelivery.status == "FAILED_DLQ"
                        )
                    )
                ).scalar_one()
                or 0
            )
            anchor_pending = int(
                (
                    await session.execute(
                        select(func.count(AuditAnchorDelivery.id)).where(
                            AuditAnchorDelivery.status.in_(
                                ["EXTERNAL_WORM_PENDING", "EXTERNAL_WORM_CLAIMED"]
                            )
                        )
                    )
                ).scalar_one()
                or 0
            )
            anchor_failed = int(
                (
                    await session.execute(
                        select(func.count(AuditAnchorDelivery.id)).where(
                            AuditAnchorDelivery.status.in_(
                                ["ANCHOR_FAILED", "ANCHOR_VERIFICATION_FAILED"]
                            )
                        )
                    )
                ).scalar_one()
                or 0
            )
    except Exception:
        db_ok = "unreachable"
        degraded.append("database_unreachable")

    redis_ok, redis_mode = await sec_store.health_ok()
    if not redis_ok:
        degraded.append("redis_unreachable")
    heartbeat = await sec_store.get_worker_heartbeat()
    if heartbeat is not None and not heartbeat.get("healthy", True):
        degraded.append("worker_heartbeat_stale")

    sim_status = "unknown"
    try:
        base_sim = settings.fiduciary_simulator_base_url.rstrip("/").replace("://localhost:", "://127.0.0.1:")
        sim_health_url = f"{base_sim}/health"
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(connect=0.5, read=1.0, write=0.5, pool=0.5)
        ) as client:
            r = await client.get(sim_health_url)
            sim_status = "ok" if r.status_code == 200 else f"http_{r.status_code}"
    except Exception:
        sim_status = "unreachable"
    if sim_status != "ok":
        degraded.append("simulator_unreachable")

    ai_circuit = get_ai_registry().get_health(settings).circuit_state
    if ai_circuit == "OPEN":
        degraded.append("ai_circuit_open")
    if dlq_count > 0:
        degraded.append("webhook_dlq_backlog")
    if anchor_failed > 0:
        degraded.append("anchor_failed_backlog")
    for slug, cinfo in get_webhook_circuits().snapshot().items():
        if cinfo["state"] == "OPEN":
            degraded.append(f"webhook_circuit_open:{slug}")

    is_ready = db_ok not in ("error", "unreachable") and redis_ok
    overall_status: Any = "not_ready" if not is_ready else ("degraded" if degraded else "ready")
    payload = ReadinessResponse(
        ready=is_ready,
        status=overall_status,
        database=db_ok,
        redis=redis_mode,
        worker_heartbeat=heartbeat,
        simulator=sim_status,
        ocr_masking_enabled=settings.ocr_pii_masking_enabled,
        ai_dpa_verified=settings.ai_dpa_verified,
        ai_circuit_state=ai_circuit,
        webhook_dlq_count=dlq_count,
        anchor_pending_count=anchor_pending,
        anchor_failed_count=anchor_failed,
        degraded_reasons=degraded,
        environment=settings.app_env,
    )
    if not is_ready:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=payload.model_dump())
    return payload


app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(consents_router)
app.include_router(audit_router)
app.include_router(ai_router)
app.include_router(webhooks_router)
app.include_router(admin_router)
