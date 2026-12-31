"""FastAPI reusable dependencies for dual auth, CSRF, rate limiting, and RBAC."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import SecurityStore, decode_admin_jwt, decode_citizen_jwt
from app.db.models import AdminOperator, User
from app.db.session import get_db_session


@dataclass
class CitizenPrincipal:
    user: User
    jti: str
    auth_via_cookie: bool


@dataclass
class AdminPrincipal:
    operator: AdminOperator
    jti: str
    auth_via_cookie: bool


_security_store: SecurityStore | None = None


def get_security_store(settings: Settings = Depends(get_settings)) -> SecurityStore:
    global _security_store
    if _security_store is None:
        _security_store = SecurityStore(settings)
    return _security_store


def set_security_store(store: SecurityStore | None) -> None:
    global _security_store
    _security_store = store


def _verify_origin_header(request: Request, settings: Settings) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origins_list:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error_code": "ORIGIN_NOT_ALLOWED",
                "message": "Request Origin header is outside the allowed frontend origins.",
            },
        )


def verify_csrf_if_cookie(request: Request, auth_via_cookie: bool, settings: Settings) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    _verify_origin_header(request, settings)
    if auth_via_cookie:
        csrf_cookie = request.cookies.get("aether_csrf")
        csrf_header = request.headers.get("x-aether-csrf")
        if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "CSRF_VALIDATION_FAILED",
                    "message": "Missing or mismatched X-Aether-CSRF token.",
                },
            )


async def get_current_citizen(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    sec_store: Annotated[SecurityStore, Depends(get_security_store)],
) -> CitizenPrincipal:
    auth_header = request.headers.get("authorization", "")
    cookie_token = request.cookies.get("aether_citizen_session")
    token: str | None = None
    via_cookie = False
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif cookie_token:
        token = cookie_token
        via_cookie = True

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "UNAUTHENTICATED",
                "message": "Citizen authentication required.",
            },
        )
    try:
        claims = decode_citizen_jwt(token, settings)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "INVALID_CITIZEN_TOKEN",
                "message": f"Invalid or expired citizen session: {type(exc).__name__}",
            },
        ) from exc

    jti = str(claims.get("jti", ""))
    if await sec_store.is_jti_denylisted(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "TOKEN_REVOKED",
                "message": "Session has been signed out.",
            },
        )
    verify_csrf_if_cookie(request, via_cookie, settings)
    allowed = await sec_store.check_rate_limit(
        f"citizen:{claims['sub']}", settings.rate_limit_rpm_citizen
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error_code": "RATE_LIMIT_EXCEEDED",
                "message": "Citizen request rate limit exceeded; retry shortly.",
            },
        )

    user = await db.get(User, str(claims["sub"]))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "USER_NOT_FOUND",
                "message": "Citizen account unavailable.",
            },
        )
    return CitizenPrincipal(user=user, jti=jti, auth_via_cookie=via_cookie)


def enforce_citizen_ownership(principal: CitizenPrincipal, path_user_id: str) -> None:
    if str(principal.user.id) != str(path_user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error_code": "FORBIDDEN_USER_ACCESS",
                "message": "Access denied: resource belongs to another citizen.",
            },
        )


async def get_current_admin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    sec_store: Annotated[SecurityStore, Depends(get_security_store)],
) -> AdminPrincipal:
    auth_header = request.headers.get("authorization", "")
    cookie_token = request.cookies.get("aether_admin_session")
    token: str | None = None
    via_cookie = False
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif cookie_token:
        token = cookie_token
        via_cookie = True

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "ADMIN_UNAUTHENTICATED",
                "message": "Admin/DPO operator authentication required.",
            },
        )
    try:
        claims = decode_admin_jwt(token, settings)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "INVALID_ADMIN_TOKEN",
                "message": f"Invalid or expired admin token: {type(exc).__name__}",
            },
        ) from exc

    jti = str(claims.get("jti", ""))
    if await sec_store.is_jti_denylisted(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "ADMIN_TOKEN_REVOKED",
                "message": "Admin session signed out.",
            },
        )
    verify_csrf_if_cookie(request, via_cookie, settings)

    stmt = select(AdminOperator).where(AdminOperator.id == str(claims["sub"]))
    operator = (await db.execute(stmt)).scalar_one_or_none()
    if not operator or not operator.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "ADMIN_INACTIVE",
                "message": "Operator account missing or disabled.",
            },
        )
    return AdminPrincipal(operator=operator, jti=jti, auth_via_cookie=via_cookie)


def require_admin_roles(*allowed_roles: str):
    async def _role_checker(
        principal: Annotated[AdminPrincipal, Depends(get_current_admin)],
    ) -> AdminPrincipal:
        if principal.operator.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "INSUFFICIENT_ADMIN_ROLE",
                    "message": f"Role '{principal.operator.role}' lacks permission for this action.",
                },
            )
        return principal

    return _role_checker


SettingsDep = Annotated[Settings, Depends(get_settings)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db_session)]
SecurityStoreDep = Annotated[SecurityStore, Depends(get_security_store)]
CurrentCitizenDep = Annotated[CitizenPrincipal, Depends(get_current_citizen)]
CurrentAdminDep = Annotated[AdminPrincipal, Depends(get_current_admin)]
