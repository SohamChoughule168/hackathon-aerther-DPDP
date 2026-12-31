"""Citizen authentication (HMAC phone lookup), logout jti revocation, and preferences."""
from __future__ import annotations

import secrets
import time
from typing import Any

import jwt
from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select

from app.core.deps import (
    CurrentCitizenDep,
    DbSessionDep,
    SecurityStoreDep,
    SettingsDep,
    enforce_citizen_ownership,
)
from app.core.security import compute_phone_hmac, create_citizen_jwt, decode_citizen_jwt
from app.db.models import User
from app.schemas import CitizenSession, DemoLoginRequest, PreferencesPatchRequest


router = APIRouter(prefix="/api", tags=["Auth"])

DEMO_PROFILE_PHONES = {
    "aarav_demo": "+919000000001",
    "priya_demo": "+919000000002",
}


@router.post("/auth/demo-login", response_model=CitizenSession)
async def demo_login(
    payload: DemoLoginRequest,
    response: Response,
    db: DbSessionDep,
    settings: SettingsDep,
) -> CitizenSession:
    if not settings.demo_mode_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error_code": "DEMO_LOGIN_DISABLED",
                "message": "Demo login is disabled outside demonstration mode.",
            },
        )
    synth_phone = DEMO_PROFILE_PHONES[payload.demo_profile]
    phone_hmac = compute_phone_hmac(synth_phone, settings.phone_pepper_key_v1)
    user = (
        await db.execute(select(User).where(User.phone_hash == phone_hmac))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "DEMO_PROFILE_NOT_SEEDED",
                "message": "Synthetic demo profile not found; run seed utility.",
            },
        )

    if payload.preferred_lang and user.preferred_lang != payload.preferred_lang:
        user.preferred_lang = payload.preferred_lang
        await db.commit()
        await db.refresh(user)

    token, _jti = create_citizen_jwt(
        user_id=user.id,
        display_alias=user.display_alias,
        is_demo_user=user.is_demo_user,
        settings=settings,
    )
    csrf_token = secrets.token_urlsafe(24)
    is_prod = settings.app_env.lower() == "production"
    response.set_cookie(
        key="aether_citizen_session",
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        max_age=settings.citizen_jwt_ttl_seconds,
        path="/",
    )
    response.set_cookie(
        key="aether_csrf",
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=is_prod,
        max_age=settings.citizen_jwt_ttl_seconds,
        path="/",
    )
    # Expose bearer header on response for non-cookie test/CLI callers without storing secrets in code
    response.headers["X-Aether-Session-Token"] = token
    return CitizenSession(
        user_id=user.id,
        display_alias=user.display_alias,
        preferred_lang=user.preferred_lang,  # type: ignore[arg-type]
        is_demo_user=user.is_demo_user,
        csrf_token=csrf_token,
    )


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def citizen_logout(
    request: Request,
    response: Response,
    principal: CurrentCitizenDep,
    settings: SettingsDep,
    sec_store: SecurityStoreDep,
) -> Response:
    raw_token = request.cookies.get("aether_citizen_session")
    if not raw_token:
        auth_h = request.headers.get("authorization", "")
        if auth_h.lower().startswith("bearer "):
            raw_token = auth_h[7:].strip()
    ttl = settings.citizen_jwt_ttl_seconds
    if raw_token:
        try:
            claims: dict[str, Any] = decode_citizen_jwt(raw_token, settings)
            exp = int(claims.get("exp", int(time.time()) + ttl))
            ttl = max(60, exp - int(time.time()))
        except jwt.PyJWTError:
            pass
    await sec_store.denylist_jti(principal.jti, ttl)
    response.delete_cookie("aether_citizen_session", path="/")
    response.delete_cookie("aether_csrf", path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/auth/me", response_model=CitizenSession)
async def citizen_me(
    request: Request,
    principal: CurrentCitizenDep,
) -> CitizenSession:
    return CitizenSession(
        user_id=principal.user.id,
        display_alias=principal.user.display_alias,
        preferred_lang=principal.user.preferred_lang,  # type: ignore[arg-type]
        is_demo_user=principal.user.is_demo_user,
        csrf_token=request.cookies.get("aether_csrf"),
    )


@router.patch("/users/{user_id}/preferences", response_model=CitizenSession)
async def update_preferences(
    user_id: str,
    payload: PreferencesPatchRequest,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
) -> CitizenSession:
    enforce_citizen_ownership(principal, user_id)
    principal.user.preferred_lang = payload.preferred_lang
    await db.commit()
    await db.refresh(principal.user)
    return CitizenSession(
        user_id=principal.user.id,
        display_alias=principal.user.display_alias,
        preferred_lang=principal.user.preferred_lang,  # type: ignore[arg-type]
        is_demo_user=principal.user.is_demo_user,
    )
