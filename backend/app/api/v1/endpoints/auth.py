"""Authentication, session management, email verification, password reset, and OAuth routes."""

from __future__ import annotations

import uuid
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    clear_auth_cookies,
    clear_oauth_state_cookie,
    get_client_ip,
    get_current_auth_context,
    get_email_service,
    get_user_agent,
    set_auth_cookies,
    verify_csrf_token,
)
from app.core.auth_crypto import (
    constant_time_equals,
    create_oauth_state_token,
    decode_oauth_state_token,
    generate_opaque_token,
    hash_token,
)
from app.core.config import Settings, get_settings
from app.core.logging import request_id_ctx
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.auth import AuthSession
from app.schemas.auth import (
    AuthMessageResponse,
    AuthSuccessResponse,
    ForgotPasswordRequest,
    GoogleCallbackRequest,
    LoginRequest,
    OAuthOnboardingRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionSummary,
    UserSummary,
    VerifyEmailRequest,
)
from app.schemas.common import ErrorResponse
from app.services.auth import (
    authenticate_user,
    build_user_summary,
    complete_oauth_onboarding,
    issue_session_and_tokens,
    record_audit_event,
    register_user,
    request_password_reset,
    resend_verification_email,
    reset_password_with_token,
    revoke_session_and_family,
    rotate_refresh_token,
    upsert_google_oauth_user,
    verify_email_with_token,
)
from app.services.email import EmailService
from app.services.oauth import (
    GoogleOAuthVerifier,
    build_google_authorization_url,
    get_google_oauth_verifier,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new CLIENT or VENDOR account",
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    email_service: Annotated[EmailService, Depends(get_email_service)],
) -> AuthSuccessResponse:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"register:ip:{ip}",
        limit=settings.rate_limit_register_max,
        window_seconds=settings.rate_limit_register_window_seconds,
    )
    user = register_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        role=payload.role,
        settings=settings,
        email_service=email_service,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    _, access_jwt, raw_refresh, csrf_token = issue_session_and_tokens(
        db,
        user=user,
        settings=settings,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    db.commit()
    set_auth_cookies(
        response=response,
        settings=settings,
        access_token=access_jwt,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
    )
    return AuthSuccessResponse(
        message="Account created. Please check your email to verify your address.",
        user=build_user_summary(db, user),
        requires_onboarding=False,
    )


@router.post("/login", response_model=AuthSuccessResponse, summary="Sign in with email & password")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthSuccessResponse:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"login:ip:{ip}",
        limit=settings.rate_limit_login_max,
        window_seconds=settings.rate_limit_login_window_seconds,
    )
    rate_limiter.check(
        f"login:email:{hash_token(payload.email)}",
        limit=settings.rate_limit_login_max,
        window_seconds=settings.rate_limit_login_window_seconds,
    )
    user = authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        settings=settings,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    _, access_jwt, raw_refresh, csrf_token = issue_session_and_tokens(
        db,
        user=user,
        settings=settings,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    db.commit()
    set_auth_cookies(
        response=response,
        settings=settings,
        access_token=access_jwt,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
    )
    summary = build_user_summary(db, user)
    return AuthSuccessResponse(
        message="Signed in successfully.",
        user=summary,
        requires_onboarding=not summary.onboarding_completed or len(summary.roles) == 0,
    )


@router.post(
    "/refresh",
    response_model=AuthSuccessResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Rotate refresh token and issue a fresh access token",
)
def refresh_tokens(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthSuccessResponse:
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token.",
        )
    try:
        user, _, new_access_jwt, new_raw_refresh, new_csrf = rotate_refresh_token(
            db,
            raw_refresh_token=raw_refresh,
            settings=settings,
            ip_address=get_client_ip(request),
            user_agent=get_user_agent(request),
        )
    except HTTPException:
        clear_auth_cookies(response=response, settings=settings)
        raise

    set_auth_cookies(
        response=response,
        settings=settings,
        access_token=new_access_jwt,
        refresh_token=new_raw_refresh,
        csrf_token=new_csrf,
    )
    summary = build_user_summary(db, user)
    return AuthSuccessResponse(
        message="Session refreshed.",
        user=summary,
        requires_onboarding=not summary.onboarding_completed or len(summary.roles) == 0,
    )


@router.post(
    "/logout",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Revoke current session and clear auth cookies",
)
def logout(
    request: Request,
    response: Response,
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthMessageResponse:
    revoke_session_and_family(db, session_id=ctx.session.id, reason="user_logout")
    record_audit_event(
        db,
        event_type="user_logout",
        outcome="success",
        user_id=ctx.user.id,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        metadata={"session_id": str(ctx.session.id)},
    )
    db.commit()
    clear_auth_cookies(response=response, settings=settings)
    return AuthMessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserSummary, summary="Return authenticated user profile & roles")
def get_me(
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> UserSummary:
    return build_user_summary(db, ctx.user)


@router.get("/sessions", response_model=list[SessionSummary], summary="List active user sessions")
def list_sessions(
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SessionSummary]:
    rows = db.scalars(
        select(AuthSession)
        .where(AuthSession.user_id == ctx.user.id, AuthSession.revoked_at.is_(None))
        .order_by(AuthSession.last_seen_at.desc())
    ).all()
    return [
        SessionSummary(
            id=row.id,
            ip_address=row.ip_address,
            user_agent=row.user_agent,
            created_at=row.created_at,
            last_seen_at=row.last_seen_at,
            expires_at=row.expires_at,
            is_current=row.id == ctx.session.id,
        )
        for row in rows
    ]


@router.delete(
    "/sessions/{session_id}",
    response_model=AuthMessageResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Revoke a specific user session",
)
def revoke_session(
    session_id: uuid.UUID,
    request: Request,
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthMessageResponse:
    target = db.get(AuthSession, session_id)
    if target is None or target.user_id != ctx.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    revoke_session_and_family(db, session_id=target.id, reason="user_revoked_session")
    record_audit_event(
        db,
        event_type="session_revoked",
        outcome="success",
        user_id=ctx.user.id,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        metadata={"revoked_session_id": str(target.id)},
    )
    db.commit()
    return AuthMessageResponse(message="Session revoked.")


@router.post("/verify-email", response_model=AuthMessageResponse, summary="Verify email token")
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthMessageResponse:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"verify_email:ip:{ip}",
        limit=settings.rate_limit_verify_email_max,
        window_seconds=settings.rate_limit_verify_email_window_seconds,
    )
    verify_email_with_token(
        db,
        raw_token=payload.token,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    return AuthMessageResponse(message="Email verified successfully.")


@router.post(
    "/resend-verification",
    response_model=AuthMessageResponse,
    summary="Resend email verification link (rate-limited, enumeration-safe)",
)
def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    email_service: Annotated[EmailService, Depends(get_email_service)],
) -> AuthMessageResponse:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"resend_verify:ip:{ip}",
        limit=settings.rate_limit_resend_verification_max,
        window_seconds=settings.rate_limit_resend_verification_window_seconds,
    )
    rate_limiter.check(
        f"resend_verify:email:{hash_token(payload.email)}",
        limit=settings.rate_limit_resend_verification_max,
        window_seconds=settings.rate_limit_resend_verification_window_seconds,
    )
    resend_verification_email(
        db,
        email=payload.email,
        settings=settings,
        email_service=email_service,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    return AuthMessageResponse(
        message="If an unverified account exists for that email, a verification link has been sent."
    )


@router.post(
    "/forgot-password",
    response_model=AuthMessageResponse,
    summary="Request password reset token (rate-limited, enumeration-safe)",
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    email_service: Annotated[EmailService, Depends(get_email_service)],
) -> AuthMessageResponse:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"forgot_pw:ip:{ip}",
        limit=settings.rate_limit_password_reset_max,
        window_seconds=settings.rate_limit_password_reset_window_seconds,
    )
    rate_limiter.check(
        f"forgot_pw:email:{hash_token(payload.email)}",
        limit=settings.rate_limit_password_reset_max,
        window_seconds=settings.rate_limit_password_reset_window_seconds,
    )
    request_password_reset(
        db,
        email=payload.email,
        settings=settings,
        email_service=email_service,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    return AuthMessageResponse(
        message="If an active account exists for that email, a password reset link has been sent."
    )


@router.post(
    "/reset-password",
    response_model=AuthMessageResponse,
    summary="Reset password with single-use expiring token",
)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthMessageResponse:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"reset_pw:ip:{ip}",
        limit=settings.rate_limit_password_reset_max,
        window_seconds=settings.rate_limit_password_reset_window_seconds,
    )
    reset_password_with_token(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    clear_auth_cookies(response=response, settings=settings)
    return AuthMessageResponse(message="Password has been reset. Please sign in again.")


@router.get("/oauth/google/start", summary="Initialize Google OAuth 2.0 flow with state & nonce")
def google_oauth_start(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, str]:
    if not settings.google_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on this environment.",
        )
    state = generate_opaque_token(24)
    nonce = generate_opaque_token(24)
    signed_state = create_oauth_state_token(settings=settings, state=state, nonce=nonce)
    response.set_cookie(
        key=settings.oauth_state_cookie_name,
        value=signed_state,
        httponly=True,
        secure=settings.resolved_cookie_secure,
        samesite="lax",
        max_age=600,
        path=f"{settings.api_v1_prefix}/auth/oauth",
    )
    url = build_google_authorization_url(settings=settings, state=state, nonce=nonce)
    return {"authorization_url": url}


def _oauth_error_response(
    *,
    settings: Settings,
    status_code: int,
    message: str,
) -> JSONResponse:
    payload = ErrorResponse(
        error_code=f"HTTP_{status_code}",
        message=message,
        request_id=request_id_ctx.get(),
        details=[],
    )
    error_response = JSONResponse(status_code=status_code, content=payload.model_dump())
    clear_oauth_state_cookie(response=error_response, settings=settings)
    return error_response


@router.post(
    "/oauth/google/callback",
    response_model=AuthSuccessResponse,
    summary="Complete Google OAuth callback with state, nonce, and ID token validation",
)
async def google_oauth_callback(
    payload: GoogleCallbackRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    verifier: Annotated[GoogleOAuthVerifier, Depends(get_google_oauth_verifier)],
) -> AuthSuccessResponse | JSONResponse:
    ip = get_client_ip(request)
    ua = get_user_agent(request)
    rate_limiter.check(
        f"oauth_callback:ip:{ip}",
        limit=settings.rate_limit_oauth_callback_max,
        window_seconds=settings.rate_limit_oauth_callback_window_seconds,
    )

    signed_state_cookie = request.cookies.get(settings.oauth_state_cookie_name)
    clear_oauth_state_cookie(response=response, settings=settings)

    if not signed_state_cookie:
        record_audit_event(
            db,
            event_type="oauth_google_failed",
            outcome="failure",
            ip_address=ip,
            user_agent=ua,
            metadata={"reason": "missing_state_cookie"},
        )
        db.commit()
        return _oauth_error_response(
            settings=settings,
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Missing OAuth state cookie.",
        )
    try:
        state_claims = decode_oauth_state_token(settings=settings, token=signed_state_cookie)
    except jwt.PyJWTError:
        record_audit_event(
            db,
            event_type="oauth_google_failed",
            outcome="failure",
            ip_address=ip,
            user_agent=ua,
            metadata={"reason": "invalid_state_cookie"},
        )
        db.commit()
        return _oauth_error_response(
            settings=settings,
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Invalid or expired OAuth state.",
        )

    if not constant_time_equals(str(state_claims["state"]), payload.state):
        record_audit_event(
            db,
            event_type="oauth_google_failed",
            outcome="failure",
            ip_address=ip,
            user_agent=ua,
            metadata={"reason": "state_mismatch"},
        )
        db.commit()
        return _oauth_error_response(
            settings=settings,
            status_code=status.HTTP_400_BAD_REQUEST,
            message="OAuth state validation failed.",
        )

    try:
        identity = await verifier.exchange_and_verify(
            settings=settings,
            code=payload.code,
            expected_nonce=str(state_claims["nonce"]),
        )
    except ValueError:
        record_audit_event(
            db,
            event_type="oauth_google_failed",
            outcome="failure",
            ip_address=ip,
            user_agent=ua,
            metadata={"reason": "token_verification_failed"},
        )
        db.commit()
        return _oauth_error_response(
            settings=settings,
            status_code=status.HTTP_401_UNAUTHORIZED,
            message="Google OAuth token validation failed.",
        )
    except RuntimeError:
        record_audit_event(
            db,
            event_type="oauth_google_failed",
            outcome="failure",
            ip_address=ip,
            user_agent=ua,
            metadata={"reason": "oauth_not_configured"},
        )
        db.commit()
        return _oauth_error_response(
            settings=settings,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            message="Google OAuth is not configured on this environment.",
        )

    try:
        user = upsert_google_oauth_user(
            db,
            identity=identity,
            ip_address=ip,
            user_agent=ua,
        )
    except HTTPException as exc:
        return _oauth_error_response(
            settings=settings,
            status_code=exc.status_code,
            message=exc.detail if isinstance(exc.detail, str) else "Google sign-in rejected.",
        )
    _, access_jwt, raw_refresh, csrf_token = issue_session_and_tokens(
        db,
        user=user,
        settings=settings,
        ip_address=ip,
        user_agent=get_user_agent(request),
    )
    db.commit()
    set_auth_cookies(
        response=response,
        settings=settings,
        access_token=access_jwt,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
    )
    summary = build_user_summary(db, user)
    needs_onboarding = not summary.onboarding_completed or len(summary.roles) == 0
    return AuthSuccessResponse(
        message="Google sign-in successful.",
        user=summary,
        requires_onboarding=needs_onboarding,
    )


@router.post(
    "/oauth/onboarding",
    response_model=AuthSuccessResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Complete role selection (CLIENT or VENDOR) for new Google OAuth users",
)
def oauth_onboarding(
    payload: OAuthOnboardingRequest,
    request: Request,
    response: Response,
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthSuccessResponse:
    user = complete_oauth_onboarding(
        db,
        user=ctx.user,
        role=payload.role,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    # Rotate access token so updated role claim is reflected cleanly.
    _, access_jwt, raw_refresh, csrf_token = issue_session_and_tokens(
        db,
        user=user,
        settings=settings,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    revoke_session_and_family(db, session_id=ctx.session.id, reason="onboarding_role_issued")
    db.commit()
    set_auth_cookies(
        response=response,
        settings=settings,
        access_token=access_jwt,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
    )
    return AuthSuccessResponse(
        message="Role onboarding completed.",
        user=build_user_summary(db, user),
        requires_onboarding=False,
    )
