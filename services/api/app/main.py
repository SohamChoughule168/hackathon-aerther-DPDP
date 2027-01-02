"""AETHER '27 Consent Manager FastAPI entrypoint with sanitized errors, CORS, and lifespan seeding."""
from __future__ import annotations

from contextlib import asynccontextmanager
import time
import uuid

import httpx
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.deps import set_security_store
from app.core.logging import configure_logging, correlation_id_ctx, sanitize_log_text
from app.core.security import SecurityStore
from app.db.models import Base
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
    mgr = get_db_manager()
    try:
        async with mgr.session_factory() as session:
            await session.execute(text("SELECT 1"))
            db_ok = "sqlite" if settings.is_sqlite else "postgresql"
    except Exception:
        db_ok = "unreachable"
    redis_ok, redis_mode = await sec_store.health_ok()
    return HealthResponse(
        status="ok" if db_ok not in ("error", "unreachable") and redis_ok else "degraded",
        database=db_ok,
        redis=redis_mode,
        prototype_disclaimer=(
            "Hackathon prototype (NOT a registered DPDP Consent Manager). Fiduciary endpoints are simulators only."
        ),
    )


@app.get("/api/ready", response_model=ReadinessResponse, tags=["Auth"])
async def readiness_check():
    db_ok = "error"
    mgr = get_db_manager()
    try:
        async with mgr.session_factory() as session:
            await session.execute(text("SELECT 1"))
            db_ok = "sqlite" if settings.is_sqlite else "postgresql"
    except Exception:
        db_ok = "unreachable"

    redis_ok, redis_mode = await sec_store.health_ok()
    heartbeat = await sec_store.get_worker_heartbeat()

    sim_status = "unknown"
    try:
        sim_health_url = f"{settings.fiduciary_simulator_base_url.rstrip('/')}/health"
        async with httpx.AsyncClient(timeout=1.5) as client:
            r = await client.get(sim_health_url)
            sim_status = "ok" if r.status_code == 200 else f"http_{r.status_code}"
    except Exception:
        sim_status = "unreachable"

    is_ready = db_ok not in ("error", "unreachable") and redis_ok
    payload = ReadinessResponse(
        ready=is_ready,
        database=db_ok,
        redis=redis_mode,
        worker_heartbeat=heartbeat,
        simulator=sim_status,
        ocr_masking_enabled=settings.ocr_pii_masking_enabled,
        ai_dpa_verified=settings.ai_dpa_verified,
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
