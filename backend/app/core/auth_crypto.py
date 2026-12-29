"""Cryptographic primitives: Argon2id password hashing, JWTs, token hashing, and CSRF."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import Settings

_password_hasher = PasswordHasher()  # Argon2id defaults from argon2-cffi
_ephemeral_dev_secret = secrets.token_urlsafe(48)


def get_jwt_signing_key(settings: Settings) -> str:
    """Resolve JWT signing key from environment.

    In production, JWT_SECRET_KEY is mandatory and fails closed if missing.
    In local dev/test, a process-scoped random key is generated so no secret is hardcoded.
    """
    if settings.jwt_secret_key and len(settings.jwt_secret_key.strip()) >= 32:
        return settings.jwt_secret_key.strip()
    if settings.is_production:
        raise RuntimeError("JWT_SECRET_KEY (min 32 chars) must be configured in production.")
    return _ephemeral_dev_secret


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_opaque_token(nbytes: int = 48) -> str:
    """Generate a cryptographically secure URL-safe random token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Return SHA-256 hex digest for secure token storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    """Constant-time string comparison to mitigate timing attacks."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def create_access_token(
    *,
    settings: Settings,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    roles: list[str],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a short-lived signed JWT access token."""
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "roles": roles,
        "type": "access",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, get_jwt_signing_key(settings), algorithm=settings.jwt_algorithm)


def decode_access_token(*, settings: Settings, token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    payload = jwt.decode(
        token,
        get_jwt_signing_key(settings),
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["sub", "sid", "exp", "iat", "iss", "aud"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Unexpected token type.")
    return payload


def create_oauth_state_token(*, settings: Settings, state: str, nonce: str) -> str:
    """Sign a short-lived OAuth state + nonce cookie payload."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "state": state,
        "nonce": nonce,
        "type": "oauth_state",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_signing_key(settings), algorithm=settings.jwt_algorithm)


def decode_oauth_state_token(*, settings: Settings, token: str) -> dict[str, Any]:
    """Validate and decode a signed OAuth state + nonce cookie payload."""
    payload = jwt.decode(
        token,
        get_jwt_signing_key(settings),
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["state", "nonce", "exp", "iat", "iss", "aud"]},
    )
    if payload.get("type") != "oauth_state":
        raise jwt.InvalidTokenError("Unexpected OAuth state token type.")
    return payload
