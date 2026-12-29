"""Core authentication, session lifecycle, OAuth, RBAC, and audit service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth_crypto import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.config import Settings
from app.core.logging import request_id_ctx
from app.models.auth import (
    AuthAuditEvent,
    AuthSession,
    EmailVerificationToken,
    OAuthAccount,
    PasswordResetToken,
    RefreshToken,
    RoleName,
    User,
    UserRole,
)
from app.schemas.auth import UserSummary
from app.services.email import EmailService
from app.services.oauth import GoogleIdentity


def utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def record_audit_event(
    db: Session,
    *,
    event_type: str,
    outcome: str,
    user_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Persist a sanitized authentication audit event (never store secrets/tokens)."""
    event = AuthAuditEvent(
        user_id=user_id,
        event_type=event_type,
        outcome=outcome,
        ip_address=ip_address[:64] if ip_address else None,
        user_agent=user_agent[:512] if user_agent else None,
        request_id=request_id_ctx.get(),
        metadata_json=metadata,
    )
    db.add(event)


def get_user_roles(db: Session, user_id: uuid.UUID) -> list[str]:
    rows = db.scalars(select(UserRole.role).where(UserRole.user_id == user_id)).all()
    return sorted(set(rows))


def build_user_summary(db: Session, user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=get_user_roles(db, user.id),
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
        onboarding_completed=user.onboarding_completed,
        created_at=_ensure_utc(user.created_at) or utc_now(),
    )


def _create_verification_token(db: Session, *, user: User, settings: Settings) -> str:
    now = utc_now()
    # Invalidate any previously issued unused verification tokens for this user.
    stale_tokens = db.scalars(
        select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at.is_(None),
        )
    ).all()
    for stale in stale_tokens:
        stale.used_at = now

    raw_token = generate_opaque_token(36)
    record = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(hours=settings.email_verification_expire_hours),
    )
    db.add(record)
    return raw_token


def issue_session_and_tokens(
    db: Session,
    *,
    user: User,
    settings: Settings,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[AuthSession, str, str, str]:
    """Create a new server-side session, access JWT, opaque refresh token, and CSRF token."""
    now = utc_now()
    session_expires = now + timedelta(days=settings.refresh_token_expire_days)
    auth_session = AuthSession(
        user_id=user.id,
        ip_address=ip_address[:64] if ip_address else None,
        user_agent=user_agent[:512] if user_agent else None,
        created_at=now,
        last_seen_at=now,
        expires_at=session_expires,
    )
    db.add(auth_session)
    db.flush()

    raw_refresh = generate_opaque_token(48)
    refresh_record = RefreshToken(
        session_id=auth_session.id,
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        family_id=uuid.uuid4(),
        expires_at=session_expires,
    )
    db.add(refresh_record)
    db.flush()

    roles = get_user_roles(db, user.id)
    access_jwt = create_access_token(
        settings=settings,
        user_id=user.id,
        session_id=auth_session.id,
        roles=roles,
    )
    csrf_token = generate_opaque_token(32)
    return auth_session, access_jwt, raw_refresh, csrf_token


def register_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    role: str,
    settings: Settings,
    email_service: EmailService,
    ip_address: str | None,
    user_agent: str | None,
) -> User:
    """Register a new CLIENT or VENDOR user with Argon2id hashing and verification token."""
    if role not in {RoleName.CLIENT.value, RoleName.VENDOR.value}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only CLIENT or VENDOR roles are allowed for public registration.",
        )

    normalized_email = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        record_audit_event(
            db,
            event_type="register_duplicate_email",
            outcome="failure",
            user_id=existing.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=full_name,
        password_hash=hash_password(password),
        is_active=True,
        is_email_verified=False,
        onboarding_completed=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role=role))
    raw_verify_token = _create_verification_token(db, user=user, settings=settings)

    record_audit_event(
        db,
        event_type="user_registered",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"role": role},
    )
    db.commit()
    db.refresh(user)

    email_service.send_verification_email(to_email=user.email, token=raw_verify_token)
    return user


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    settings: Settings,
    ip_address: str | None,
    user_agent: str | None,
) -> User:
    """Authenticate email/password with brute-force lockout and safe generic errors."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    now = utc_now()

    if user is None or not user.password_hash:
        record_audit_event(
            db,
            event_type="login_failed",
            outcome="failure",
            user_id=user.id if user else None,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"reason": "invalid_credentials"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    locked_until = _ensure_utc(user.locked_until)
    if locked_until and locked_until > now:
        record_audit_event(
            db,
            event_type="login_blocked_lockout",
            outcome="failure",
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Account is temporarily locked due to repeated failed attempts.",
        )

    if not user.is_active:
        record_audit_event(
            db,
            event_type="login_failed_inactive",
            outcome="failure",
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        )

    if not verify_password(user.password_hash, password):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.max_failed_login_attempts:
            user.locked_until = now + timedelta(minutes=settings.account_lockout_minutes)
        record_audit_event(
            db,
            event_type="login_failed",
            outcome="failure",
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"failed_attempts": user.failed_login_attempts},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    record_audit_event(
        db,
        event_type="login_succeeded",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return user


def revoke_session_and_family(
    db: Session,
    *,
    session_id: uuid.UUID,
    reason: str,
    family_id: uuid.UUID | None = None,
) -> None:
    now = utc_now()
    auth_session = db.get(AuthSession, session_id)
    if auth_session and auth_session.revoked_at is None:
        auth_session.revoked_at = now
        auth_session.revoke_reason = reason[:128]

    query = select(RefreshToken).where(RefreshToken.revoked_at.is_(None))
    if family_id is not None:
        query = query.where(RefreshToken.family_id == family_id)
    else:
        query = query.where(RefreshToken.session_id == session_id)

    for token_row in db.scalars(query).all():
        token_row.revoked_at = now


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    settings: Settings,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, AuthSession, str, str, str]:
    """Rotate refresh token; revoke entire family/session on reuse attempt."""
    now = utc_now()
    digest = hash_token(raw_refresh_token)
    # Row-level lock on PostgreSQL (SELECT ... FOR UPDATE) prevents concurrent rotation races.
    token_row = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == digest).with_for_update()
    )

    if token_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    if token_row.revoked_at is not None:
        # Reuse of an already-revoked token indicates potential theft: revoke family & session!
        revoke_session_and_family(
            db,
            session_id=token_row.session_id,
            family_id=token_row.family_id,
            reason="refresh_token_reuse_detected",
        )
        record_audit_event(
            db,
            event_type="refresh_token_reuse_detected",
            outcome="failure",
            user_id=token_row.user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session revoked due to refresh token reuse. Please sign in again.",
        )

    expires_at = _ensure_utc(token_row.expires_at)
    auth_session = db.get(AuthSession, token_row.session_id)
    session_expires = _ensure_utc(auth_session.expires_at) if auth_session else None
    if (
        auth_session is None
        or auth_session.revoked_at is not None
        or (expires_at and expires_at <= now)
        or (session_expires and session_expires <= now)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or been revoked.",
        )

    user = db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        revoke_session_and_family(db, session_id=auth_session.id, reason="user_inactive")
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive.",
        )

    # Rotate: issue new token in same family and mark previous as revoked/replaced.
    new_raw_refresh = generate_opaque_token(48)
    new_token_row = RefreshToken(
        session_id=auth_session.id,
        user_id=user.id,
        token_hash=hash_token(new_raw_refresh),
        family_id=token_row.family_id,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(new_token_row)
    db.flush()

    token_row.revoked_at = now
    token_row.replaced_by_token_id = new_token_row.id
    auth_session.last_seen_at = now
    auth_session.expires_at = new_token_row.expires_at

    roles = get_user_roles(db, user.id)
    new_access_jwt = create_access_token(
        settings=settings,
        user_id=user.id,
        session_id=auth_session.id,
        roles=roles,
    )
    new_csrf = generate_opaque_token(32)
    record_audit_event(
        db,
        event_type="token_refreshed",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return user, auth_session, new_access_jwt, new_raw_refresh, new_csrf


def verify_email_with_token(
    db: Session,
    *,
    raw_token: str,
    ip_address: str | None,
    user_agent: str | None,
) -> User:
    now = utc_now()
    record = db.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_token(raw_token)
        )
    )
    expires_at = _ensure_utc(record.expires_at) if record else None
    if record is None or record.used_at is not None or (expires_at and expires_at <= now):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired email verification token.",
        )

    user = db.get(User, record.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email verification token.",
        )

    record.used_at = now
    user.is_email_verified = True
    user.email_verified_at = now
    record_audit_event(
        db,
        event_type="email_verified",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return user


def resend_verification_email(
    db: Session,
    *,
    email: str,
    settings: Settings,
    email_service: EmailService,
    ip_address: str | None,
    user_agent: str | None,
) -> None:
    """Enumeration-safe resend verification email workflow."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not user.is_active or user.is_email_verified:
        return

    raw_token = _create_verification_token(db, user=user, settings=settings)
    record_audit_event(
        db,
        event_type="verification_email_resent",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    email_service.send_verification_email(to_email=user.email, token=raw_token)


def request_password_reset(
    db: Session,
    *,
    email: str,
    settings: Settings,
    email_service: EmailService,
    ip_address: str | None,
    user_agent: str | None,
) -> None:
    """Enumeration-safe forgot-password workflow creating a single-use expiring token."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not user.is_active:
        return

    now = utc_now()
    # Invalidate any previously issued unused password reset tokens for this user.
    stale_tokens = db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
    ).all()
    for stale in stale_tokens:
        stale.used_at = now

    raw_token = generate_opaque_token(36)
    reset_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=settings.password_reset_expire_minutes),
    )
    db.add(reset_record)
    record_audit_event(
        db,
        event_type="password_reset_requested",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    email_service.send_password_reset_email(to_email=user.email, token=raw_token)


def reset_password_with_token(
    db: Session,
    *,
    raw_token: str,
    new_password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> None:
    """Consume single-use password reset token, update Argon2id hash, revoke all sessions."""
    now = utc_now()
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(raw_token))
    )
    expires_at = _ensure_utc(record.expires_at) if record else None
    if record is None or record.used_at is not None or (expires_at and expires_at <= now):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid password reset token.",
        )

    record.used_at = now
    user.password_hash = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None

    # Revoke all active sessions and refresh tokens for the user.
    sessions = db.scalars(
        select(AuthSession).where(
            AuthSession.user_id == user.id,
            AuthSession.revoked_at.is_(None),
        )
    ).all()
    for s in sessions:
        revoke_session_and_family(db, session_id=s.id, reason="password_reset")

    record_audit_event(
        db,
        event_type="password_reset_completed",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


def upsert_google_oauth_user(
    db: Session,
    *,
    identity: GoogleIdentity,
    ip_address: str | None,
    user_agent: str | None,
) -> User:
    """Find or create a user from a verified Google OAuth identity.

    Rejects unverified Google emails to prevent pre-account-takeover linking.
    New Google users must complete role selection onboarding (CLIENT or VENDOR).
    """
    if identity.email_verified is not True:
        record_audit_event(
            db,
            event_type="oauth_google_unverified_email",
            outcome="failure",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google account email must be verified before signing in.",
        )

    oauth_account = db.scalar(
        select(OAuthAccount).where(
            OAuthAccount.provider == "google",
            OAuthAccount.provider_subject == identity.subject,
        )
    )
    if oauth_account is not None:
        user = db.get(User, oauth_account.user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is inactive.",
            )
        record_audit_event(
            db,
            event_type="oauth_google_login",
            outcome="success",
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        return user

    user = db.scalar(select(User).where(User.email == identity.email))
    if user is None:
        user = User(
            email=identity.email,
            full_name=identity.full_name,
            password_hash=None,
            is_active=True,
            is_email_verified=identity.email_verified,
            email_verified_at=utc_now() if identity.email_verified else None,
            onboarding_completed=False,
        )
        db.add(user)
        db.flush()
    elif not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        )

    db.add(
        OAuthAccount(
            user_id=user.id,
            provider="google",
            provider_subject=identity.subject,
            provider_email=identity.email,
        )
    )
    record_audit_event(
        db,
        event_type="oauth_google_linked",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(user)
    return user


def complete_oauth_onboarding(
    db: Session,
    *,
    user: User,
    role: str,
    ip_address: str | None,
    user_agent: str | None,
) -> User:
    """Allow an OAuth user without roles to pick strictly CLIENT or VENDOR once."""
    if role not in {RoleName.CLIENT.value, RoleName.VENDOR.value}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only CLIENT or VENDOR roles may be selected during onboarding.",
        )

    existing_roles = get_user_roles(db, user.id)
    if user.onboarding_completed and existing_roles:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Onboarding role selection has already been completed.",
        )

    if role not in existing_roles:
        db.add(UserRole(user_id=user.id, role=role))
    user.onboarding_completed = True

    record_audit_event(
        db,
        event_type="oauth_onboarding_completed",
        outcome="success",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"role": role},
    )
    db.commit()
    db.refresh(user)
    return user
