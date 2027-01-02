"""Screen 3 AI Privacy Notice & Screenshot Scanner API routes (RAM-bounded streaming)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy import select

from app.core.deps import (
    CurrentCitizenDep,
    DbSessionDep,
    SecurityStoreDep,
    SettingsDep,
    enforce_citizen_ownership,
)
from app.core.pii_guard import MAX_UPLOAD_BYTES
from app.db.models import NoticeAnalysis
from app.modules.ai_scanner.providers import get_ai_registry
from app.modules.ai_scanner.service import run_notice_analysis
from app.schemas import AIProviderHealthResponse, NoticeAnalysisResponse, NoticeJsonAnalyzeRequest


router = APIRouter(prefix="/api/notice", tags=["AI Notice Scanner"])


@router.get("/provider-status", response_model=AIProviderHealthResponse)
async def get_ai_provider_status(
    _principal: CurrentCitizenDep,
    settings: SettingsDep,
) -> AIProviderHealthResponse:
    """Return redacted backend AI provider eligibility, policy gate, and circuit state."""
    return get_ai_registry().get_health(settings)


@router.post("/analyze", response_model=NoticeAnalysisResponse)
async def analyze_notice(
    request: Request,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
    sec_store: SecurityStoreDep,
) -> NoticeAnalysisResponse:
    allowed = await sec_store.check_rate_limit(
        f"ai:{principal.user.id}", settings.rate_limit_rpm_ai
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error_code": "AI_RATE_LIMIT_EXCEEDED",
                "message": "AI scanner rate limit exceeded (max 20/min); retry shortly.",
            },
        )

    content_type = request.headers.get("content-type", "").lower()
    # Early Content-Length guard before buffering
    cl_header = request.headers.get("content-length")
    if cl_header and cl_header.isdigit() and int(cl_header) > MAX_UPLOAD_BYTES + 65536:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "error_code": "UPLOAD_TOO_LARGE",
                "message": "Request payload exceeds 5 MiB RAM ceiling.",
            },
        )

    if "multipart/form-data" in content_type:
        # Read bounded chunks in RAM and parse form safely
        form = await request.form(max_files=1, max_fields=5)
        raw_text_val = form.get("notice_text")
        raw_text = str(raw_text_val) if isinstance(raw_text_val, str) else None
        out_lang_val = str(form.get("output_lang") or principal.user.preferred_lang)
        sample_preset_val = form.get("sample_preset")
        sample_preset = str(sample_preset_val) if isinstance(sample_preset_val, str) and sample_preset_val else None

        upload = form.get("file")
        raw_bytes: bytes | None = None
        declared_mime: str | None = None
        if upload is not None and hasattr(upload, "read"):
            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = await upload.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail={
                            "error_code": "UPLOAD_TOO_LARGE",
                            "message": "Uploaded file exceeds 5 MiB RAM upload cap.",
                        },
                    )
                chunks.append(chunk)
            raw_bytes = b"".join(chunks)
            declared_mime = getattr(upload, "content_type", None) or "application/octet-stream"

        if out_lang_val not in ("en", "hi", "mr"):
            out_lang_val = "en"

        return await run_notice_analysis(
            db=db,
            settings=settings,
            user_id=principal.user.id,
            output_lang=out_lang_val,  # type: ignore[arg-type]
            sample_preset=sample_preset,
            raw_text=raw_text,
            raw_file_bytes=raw_bytes,
            declared_mime=declared_mime,
        )

    # JSON mode
    raw_body_chunks: list[bytes] = []
    body_len = 0
    async for chunk in request.stream():
        body_len += len(chunk)
        if body_len > 262144:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail={"error_code": "JSON_TOO_LARGE", "message": "Notice JSON body too large."},
            )
        raw_body_chunks.append(chunk)
    try:
        parsed = NoticeJsonAnalyzeRequest.model_validate_json(b"".join(raw_body_chunks))
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "VALIDATION_ERROR",
                "message": "Input failed notice schema validation.",
                "details": {"fields": [err.get("loc", ["body"])[0] for err in exc.errors()[:5]]},
            },
        ) from exc
    return await run_notice_analysis(
        db=db,
        settings=settings,
        user_id=principal.user.id,
        output_lang=parsed.output_lang,
        sample_preset=parsed.sample_preset,
        raw_text=parsed.notice_text,
    )


@router.get("/analyses/{user_id}")
async def list_notice_analyses(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
) -> dict[str, list[dict[str, Any]]]:
    enforce_citizen_ownership(principal, user_id)
    rows = (
        await db.execute(
            select(NoticeAnalysis)
            .where(NoticeAnalysis.user_id == user_id)
            .order_by(NoticeAnalysis.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    items = []
    for r in rows:
        f = r.extracted_findings or {}
        items.append(
            {
                "analysis_id": r.id,
                "source_type": r.source_type,
                "provider_mode": r.provider_mode,
                "model_id": r.model_id,
                "provider_status_note": f.get("provider_status_note"),
                "output_lang": r.output_lang,
                "pii_redacted": r.pii_redaction_count > 0,
                "redacted_entity_count": r.pii_redaction_count,
                "prompt_injection_flagged": r.prompt_injection_flagged,
                "extracted_data_categories": f.get("extracted_data_categories", []),
                "declared_purposes": f.get("declared_purposes", []),
                "preselected_consent_detected": bool(f.get("preselected_consent_detected", False)),
                "bundled_consent_detected": bool(f.get("bundled_consent_detected", False)),
                "excessive_collection_detected": bool(f.get("excessive_collection_detected", False)),
                "detected_issues": f.get("detected_issues", []),
                "overall_risk_score": f.get("overall_risk_score", 0),
                "requires_human_review": f.get("requires_human_review", True),
                "human_review_reason": f.get("human_review_reason"),
                "confidence_limitations": f.get("confidence_limitations", ""),
                "localized_plain_summary": f.get("localized_plain_summary", ""),
                "analysis_latency_ms": f.get("analysis_latency_ms"),
                "token_usage": f.get("token_usage"),
                "reviewable_draft_card": {
                    "status": "DRAFT_REVIEW_ONLY",
                    "suggested_actions": f.get("suggested_actions", []),
                },
                "mutated_consents": False,
                "disclaimer": "Screening aid only — AI never modifies live consents.",
                "created_at": r.created_at.isoformat(),
            }
        )
    return {"items": items}
