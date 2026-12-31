"""FastAPI dependencies for authentication, CSRF verification, and RBAC authorization."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.auth_crypto import constant_time_equals, decode_access_token
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.auth import AuthSession, User
from app.services.auth import get_user_roles
from app.services.email import EmailService


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: AuthSession
    roles: list[str]


def get_email_service(settings: Annotated[Settings, Depends(get_settings)]) -> EmailService:
    return EmailService(settings)


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else None


def get_user_agent(request: Request) -> str | None:
    ua = request.headers.get("User-Agent")
    return ua[:512] if ua else None


def set_auth_cookies(
    *,
    response: Response,
    settings: Settings,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    secure = settings.resolved_cookie_secure
    domain = settings.cookie_domain or None
    response.set_cookie(
        key=settings.access_cookie_name,
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
        domain=domain,
    )
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path=f"{settings.api_v1_prefix}/auth",
        domain=domain,
    )
    # Double-submit CSRF cookie (readable by same-origin frontend JS to echo in X-CSRF-Token).
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/",
        domain=domain,
    )


def clear_auth_cookies(*, response: Response, settings: Settings) -> None:
    domain = settings.cookie_domain or None
    secure = settings.resolved_cookie_secure
    samesite = settings.cookie_samesite
    response.delete_cookie(
        key=settings.access_cookie_name,
        path="/",
        domain=domain,
        secure=secure,
        samesite=samesite,
        httponly=True,
    )
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=f"{settings.api_v1_prefix}/auth",
        domain=domain,
        secure=secure,
        samesite=samesite,
        httponly=True,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        domain=domain,
        secure=secure,
        samesite=samesite,
        httponly=False,
    )


def clear_oauth_state_cookie(*, response: Response, settings: Settings) -> None:
    domain = settings.cookie_domain or None
    response.delete_cookie(
        key=settings.oauth_state_cookie_name,
        path=f"{settings.api_v1_prefix}/auth/oauth",
        domain=domain,
        secure=settings.resolved_cookie_secure,
        samesite="lax",
        httponly=True,
    )


def verify_csrf_token(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Enforce double-submit CSRF protection on cookie-authenticated state-changing endpoints."""
    cookie_csrf = request.cookies.get(settings.csrf_cookie_name)
    header_csrf = request.headers.get("X-CSRF-Token")
    if not cookie_csrf or not header_csrf or not constant_time_equals(cookie_csrf, header_csrf):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid CSRF token.",
        )


def get_current_auth_context(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Authenticate request strictly from HttpOnly access cookie (or Bearer header for API)."""
    token = request.cookies.get(settings.access_cookie_name)
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        payload = decode_access_token(settings=settings, token=token)
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        ) from exc

    auth_session = db.get(AuthSession, session_id)
    now = datetime.now(UTC)
    if auth_session is None or auth_session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked.",
        )

    sess_exp = auth_session.expires_at
    if sess_exp.tzinfo is None:
        sess_exp = sess_exp.replace(tzinfo=UTC)
    if sess_exp <= now or auth_session.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired.",
        )

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or unavailable.",
        )

    # Backend database roles are always the source of truth.
    roles = get_user_roles(db, user.id)
    return AuthContext(user=user, session=auth_session, roles=roles)


def get_optional_auth_context(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext | None:
    """Return AuthContext when a valid session/token is present, otherwise None."""
    try:
        return get_current_auth_context(request=request, db=db, settings=settings)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            return None
        raise


def require_roles(*allowed_roles: str) -> Callable[..., AuthContext]:
    """Dependency factory enforcing RBAC against authoritative backend roles."""
    allowed = set(allowed_roles)

    def _checker(
        ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    ) -> AuthContext:
        if not allowed.intersection(ctx.roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return ctx

    return _checker
