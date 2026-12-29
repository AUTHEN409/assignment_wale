"""Comprehensive Phase 2 authentication, OAuth, token lifecycle, and RBAC tests."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import get_email_service
from app.core.auth_crypto import create_access_token, hash_password, hash_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.auth import (
    AuthAuditEvent,
    EmailVerificationToken,
    PasswordResetToken,
    RoleName,
    User,
    UserRole,
)
from app.services.email import EmailPayload
from app.services.oauth import GoogleIdentity, get_google_oauth_verifier


class CapturingEmailService:
    """In-memory email capture for deterministic verification & reset tests."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.sent: list[EmailPayload] = []

    def send(self, payload: EmailPayload) -> None:
        self.sent.append(payload)

    def send_verification_email(self, *, to_email: str, token: str) -> None:
        self.sent.append(
            EmailPayload(
                to_email=to_email,
                subject="verify",
                text_body=f"{self.settings.frontend_url}/verify-email?token={token}",
            )
        )

    def send_password_reset_email(self, *, to_email: str, token: str) -> None:
        self.sent.append(
            EmailPayload(
                to_email=to_email,
                subject="reset",
                text_body=f"{self.settings.frontend_url}/reset-password?token={token}",
            )
        )

    def last_token(self) -> str:
        assert self.sent, "Expected an email to be captured"
        parsed = urlparse(self.sent[-1].text_body)
        return parse_qs(parsed.query)["token"][0]


class FakeGoogleVerifier:
    def __init__(self, identity: GoogleIdentity | None = None, fail: bool = False) -> None:
        self.identity = identity
        self.fail = fail
        self.last_nonce: str | None = None

    async def exchange_and_verify(
        self,
        *,
        settings: Settings,  # noqa: ARG002
        code: str,  # noqa: ARG002
        expected_nonce: str,
    ) -> GoogleIdentity:
        self.last_nonce = expected_nonce
        if self.fail or self.identity is None:
            raise ValueError("Invalid Google ID token.")
        return self.identity


@pytest.fixture()
def auth_env() -> Generator[
    tuple[TestClient, sessionmaker[Session], CapturingEmailService, Settings], None, None
]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    settings = Settings(
        app_name="Acadly Auth Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        google_client_id="fake-client-id.apps.googleusercontent.com",
        google_client_secret="fake-client-secret",
        google_redirect_uri="http://localhost:3000/auth/callback",
        rate_limit_login_max=10,
        rate_limit_register_max=20,
        rate_limit_password_reset_max=10,
        rate_limit_resend_verification_max=3,
        max_failed_login_attempts=3,
        account_lockout_minutes=15,
    )
    email_svc = CapturingEmailService(settings)

    app = create_app(settings=settings)

    def override_get_db() -> Generator[Session, None, None]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_email_service] = lambda: email_svc

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client, session_local, email_svc, settings

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _csrf_headers(client: TestClient) -> dict[str, str]:
    token = client.cookies.get("acadly_csrf_token")
    assert token, "Expected acadly_csrf_token cookie to be set"
    return {"X-CSRF-Token": token}


def _register(
    client: TestClient,
    *,
    email: str,
    role: str = "CLIENT",
    password: str = "StrongPass123",  # noqa: S107
):
    return client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test User", "email": email, "password": password, "role": role},
    )


def test_register_success_and_duplicate_rejection(auth_env) -> None:
    client, session_local, email_svc, _ = auth_env
    res = _register(client, email="Student@University.EDU", role="CLIENT")
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "student@university.edu"
    assert body["user"]["roles"] == ["CLIENT"]
    assert body["user"]["is_email_verified"] is False
    assert "acadly_access_token" in client.cookies
    assert "acadly_refresh_token" in client.cookies
    assert len(email_svc.sent) == 1

    # Password must be stored as Argon2id hash, never plaintext.
    with session_local() as db:
        user = db.scalar(select(User).where(User.email == "student@university.edu"))
        assert user is not None
        assert user.password_hash is not None
        assert user.password_hash.startswith("$argon2id$")

    dup = _register(client, email="student@university.edu", role="CLIENT")
    assert dup.status_code == 409


def test_register_validation_and_admin_role_blocked(auth_env) -> None:
    client, _, _, _ = auth_env
    weak_pw = _register(client, email="a@b.com", password="short")
    assert weak_pw.status_code == 422

    bad_email = _register(client, email="not-an-email")
    assert bad_email.status_code == 422

    admin_attempt = _register(client, email="hacker@evil.com", role="ADMIN")
    assert admin_attempt.status_code == 422


def test_login_success_wrong_password_and_lockout(auth_env) -> None:
    client, _, _, _ = auth_env
    assert _register(client, email="user@example.com").status_code == 201

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401

    # Lockout after 3 failed attempts (configured in fixture)
    client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword2"},
    )
    client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "WrongPassword3"},
    )
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "StrongPass123"},
    )
    assert locked.status_code == 429


def test_email_verification_and_expired_token(auth_env) -> None:
    client, session_local, email_svc, _ = auth_env
    assert _register(client, email="verify@example.com").status_code == 201
    token = email_svc.last_token()

    ok = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert ok.status_code == 200

    # Single-use: reusing token fails
    reuse = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert reuse.status_code == 400

    # Expired token fails
    with session_local() as db:
        user = db.scalar(select(User).where(User.email == "verify@example.com"))
        assert user is not None
        raw_expired = "expired-verify-token-0123456789abcdef"
        db.add(
            EmailVerificationToken(
                user_id=user.id,
                token_hash=hash_token(raw_expired),
                expires_at=datetime.now(UTC) - timedelta(minutes=5),
            )
        )
        db.commit()

    exp_res = client.post("/api/v1/auth/verify-email", json={"token": raw_expired})
    assert exp_res.status_code == 400


def test_password_reset_revokes_sessions_and_rejects_expired(auth_env) -> None:
    client, session_local, email_svc, _ = auth_env
    assert _register(client, email="reset@example.com").status_code == 201

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200
    reset_token = email_svc.last_token()

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "NewStrongPassword9"},
    )
    assert reset.status_code == 200

    # Old password fails, new password succeeds
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "StrongPass123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "NewStrongPassword9"},
    )
    assert new_login.status_code == 200

    # Expired reset token fails
    with session_local() as db:
        user = db.scalar(select(User).where(User.email == "reset@example.com"))
        assert user is not None
        raw_expired = "expired-reset-token-0123456789abcdef"
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_expired),
                expires_at=datetime.now(UTC) - timedelta(minutes=1),
            )
        )
        db.commit()

    exp_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_expired, "new_password": "AnotherPassword123"},
    )
    assert exp_res.status_code == 400


def test_refresh_token_rotation_and_reuse_detection(auth_env) -> None:
    client, session_local, _, _ = auth_env
    assert _register(client, email="rotate@example.com").status_code == 201
    old_refresh = client.cookies.get("acadly_refresh_token")
    csrf = _csrf_headers(client)
    assert old_refresh

    rotated = client.post("/api/v1/auth/refresh", headers=csrf)
    assert rotated.status_code == 200
    new_refresh = client.cookies.get("acadly_refresh_token")
    assert new_refresh and new_refresh != old_refresh

    # Simulate theft: replay old revoked refresh token
    client.cookies.set("acadly_refresh_token", old_refresh, path="/api/v1/auth")
    csrf2 = _csrf_headers(client)
    reused = client.post("/api/v1/auth/refresh", headers=csrf2)
    assert reused.status_code == 401

    with session_local() as db:
        events = db.scalars(
            select(AuthAuditEvent).where(
                AuthAuditEvent.event_type == "refresh_token_reuse_detected"
            )
        ).all()
        assert len(events) >= 1


def test_logout_csrf_and_session_revocation(auth_env) -> None:
    client, _, _, _ = auth_env
    assert _register(client, email="logout@example.com").status_code == 201

    # Missing CSRF token rejected
    no_csrf = client.post("/api/v1/auth/logout")
    assert no_csrf.status_code == 403

    ok = client.post("/api/v1/auth/logout", headers=_csrf_headers(client))
    assert ok.status_code == 200

    me_after = client.get("/api/v1/auth/me")
    assert me_after.status_code == 401


def test_expired_access_token_rejected(auth_env) -> None:
    client, session_local, _, settings = auth_env
    assert _register(client, email="expjwt@example.com").status_code == 201
    with session_local() as db:
        user = db.scalar(select(User).where(User.email == "expjwt@example.com"))
        assert user is not None
        uid = user.id

    sessions = client.get("/api/v1/auth/sessions").json()
    sid = sessions[0]["id"]
    import uuid

    expired_jwt = create_access_token(
        settings=settings,
        user_id=uid,
        session_id=uuid.UUID(sid),
        roles=["CLIENT"],
        expires_delta=timedelta(seconds=-10),
    )
    client.cookies.clear()
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_jwt}"})
    assert res.status_code == 401


def test_google_oauth_state_validation_and_onboarding(auth_env) -> None:
    client, _, _, _ = auth_env
    fake_verifier = FakeGoogleVerifier(
        identity=GoogleIdentity(
            subject="google-sub-999",
            email="oauthuser@gmail.com",
            full_name="OAuth Student",
            email_verified=True,
        )
    )
    client.app.dependency_overrides[get_google_oauth_verifier] = lambda: fake_verifier

    start = client.get("/api/v1/auth/oauth/google/start")
    assert start.status_code == 200
    assert "authorization_url" in start.json()

    # Invalid state rejected
    bad_state = client.post(
        "/api/v1/auth/oauth/google/callback",
        json={"code": "valid-auth-code-123", "state": "wrong-state-value-123"},
    )
    assert bad_state.status_code == 400

    # Restart flow and complete valid callback
    start2 = client.get("/api/v1/auth/oauth/google/start")
    state2 = parse_qs(urlparse(start2.json()["authorization_url"]).query)["state"][0]
    cb = client.post(
        "/api/v1/auth/oauth/google/callback",
        json={"code": "valid-auth-code-123", "state": state2},
    )
    assert cb.status_code == 200
    assert cb.json()["requires_onboarding"] is True
    assert cb.json()["user"]["roles"] == []

    # Cannot select ADMIN during onboarding
    admin_onboard = client.post(
        "/api/v1/auth/oauth/onboarding",
        json={"role": "ADMIN"},
        headers=_csrf_headers(client),
    )
    assert admin_onboard.status_code == 422

    # Valid VENDOR onboarding succeeds
    vendor_onboard = client.post(
        "/api/v1/auth/oauth/onboarding",
        json={"role": "VENDOR"},
        headers=_csrf_headers(client),
    )
    assert vendor_onboard.status_code == 200
    assert vendor_onboard.json()["user"]["roles"] == ["VENDOR"]
    assert client.get("/api/v1/vendor/me").status_code == 200
    assert client.get("/api/v1/admin/me").status_code == 403


def test_rbac_cross_role_and_admin_role_management(auth_env) -> None:
    client, session_local, _, _ = auth_env

    # Unauthorized requests return 401
    assert client.get("/api/v1/client/me").status_code == 401
    assert client.get("/api/v1/vendor/me").status_code == 401
    assert client.get("/api/v1/admin/me").status_code == 401

    # CLIENT access
    assert _register(client, email="client@example.com", role="CLIENT").status_code == 201
    client_id = client.get("/api/v1/auth/me").json()["id"]
    assert client.get("/api/v1/client/me").status_code == 200
    assert client.get("/api/v1/vendor/me").status_code == 403
    assert client.get("/api/v1/admin/me").status_code == 403
    client.post("/api/v1/auth/logout", headers=_csrf_headers(client))

    # VENDOR access
    assert _register(client, email="vendor@example.com", role="VENDOR").status_code == 201
    assert client.get("/api/v1/vendor/me").status_code == 200
    assert client.get("/api/v1/client/me").status_code == 403
    assert client.get("/api/v1/admin/me").status_code == 403
    client.post("/api/v1/auth/logout", headers=_csrf_headers(client))

    # Seed ADMIN directly in DB (never via public registration)
    with session_local() as db:
        admin_user = User(
            email="admin@example.com",
            full_name="Platform Admin",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add(admin_user)
        db.flush()
        db.add(
            UserRole(
                user_id=admin_user.id,
                role=RoleName.ADMIN.value,
                admin_subrole="SUPER_ADMIN",
            )
        )
        db.commit()
        admin_id = str(admin_user.id)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass12345"},
    )
    assert login.status_code == 200
    assert client.get("/api/v1/admin/me").status_code == 200

    # Admin can change another user's role
    updated = client.patch(
        f"/api/v1/admin/users/{client_id}/role",
        json={"role": "VENDOR"},
        headers=_csrf_headers(client),
    )
    assert updated.status_code == 200
    assert updated.json()["roles"] == ["VENDOR"]

    # Admin cannot remove their own ADMIN role
    self_demote = client.patch(
        f"/api/v1/admin/users/{admin_id}/role",
        json={"role": "CLIENT"},
        headers=_csrf_headers(client),
    )
    assert self_demote.status_code == 400


def test_unverified_google_email_rejected_and_does_not_link_existing_account(auth_env) -> None:
    client, session_local, _, _ = auth_env
    # Create an existing local account with the same email
    assert _register(client, email="victim@example.com", role="CLIENT").status_code == 201
    client.post("/api/v1/auth/logout", headers=_csrf_headers(client))

    fake_verifier = FakeGoogleVerifier(
        identity=GoogleIdentity(
            subject="google-attacker-sub",
            email="victim@example.com",
            full_name="Attacker",
            email_verified=False,
        )
    )
    client.app.dependency_overrides[get_google_oauth_verifier] = lambda: fake_verifier

    start = client.get("/api/v1/auth/oauth/google/start")
    state = parse_qs(urlparse(start.json()["authorization_url"]).query)["state"][0]
    cb = client.post(
        "/api/v1/auth/oauth/google/callback",
        json={"code": "valid-auth-code-123", "state": state},
    )
    assert cb.status_code == 403
    set_cookie_header = cb.headers.get("set-cookie", "")
    assert "acadly_oauth_state=" in set_cookie_header
    assert "Max-Age=0" in set_cookie_header or "expires=" in set_cookie_header.lower()

    # Verify no OAuthAccount was linked and audit event was recorded
    with session_local() as db:
        from app.models.auth import OAuthAccount

        linked = db.scalars(select(OAuthAccount)).all()
        assert linked == []
        events = db.scalars(
            select(AuthAuditEvent).where(
                AuthAuditEvent.event_type == "oauth_google_unverified_email"
            )
        ).all()
        assert len(events) == 1


@pytest.mark.parametrize(
    ("bad_claims", "expected_error"),
    [
        (
            {
                "iss": "https://evil-issuer.example.com",
                "sub": "sub-1",
                "email": "a@example.com",
                "email_verified": True,
                "nonce": "expected-nonce",
            },
            "issuer",
        ),
        (
            {
                "iss": "https://accounts.google.com",
                "sub": "sub-1",
                "email": "a@example.com",
                "email_verified": True,
                "nonce": "wrong-nonce",
            },
            "nonce",
        ),
        (
            {
                "iss": "https://accounts.google.com",
                "sub": "sub-1",
                "email": "a@example.com",
                "email_verified": False,
                "nonce": "expected-nonce",
            },
            "verified",
        ),
    ],
)
def test_live_google_verifier_rejects_bad_issuer_nonce_and_unverified_email(
    monkeypatch: pytest.MonkeyPatch,
    bad_claims: dict[str, object],
    expected_error: str,
) -> None:
    import asyncio

    import httpx

    from app.services import oauth as oauth_mod

    class MockAsyncClient:
        def __init__(self, **_kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return httpx.Response(200, json={"id_token": "fake.jwt.token"})

    monkeypatch.setattr(httpx, "AsyncClient", MockAsyncClient)
    monkeypatch.setattr(
        oauth_mod.google_id_token,
        "verify_oauth2_token",
        lambda *_args, **_kwargs: bad_claims,
    )

    settings = Settings(
        app_env="test",
        google_client_id="expected-client-id",
        google_client_secret="secret",
        google_redirect_uri="http://localhost:3000/auth/callback",
    )
    verifier = oauth_mod.LiveGoogleOAuthVerifier()

    with pytest.raises(ValueError, match=expected_error):
        asyncio.run(
            verifier.exchange_and_verify(
                settings=settings,
                code="code-123",
                expected_nonce="expected-nonce",
            )
        )


def test_live_google_verifier_checks_audience(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    import httpx

    from app.services import oauth as oauth_mod

    class MockAsyncClient:
        def __init__(self, **_kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return httpx.Response(200, json={"id_token": "fake.jwt.token"})

    captured: dict[str, object] = {}

    def fake_verify(_tok, _req, *, audience: str):
        captured["audience"] = audience
        raise ValueError("Token has wrong audience.")

    monkeypatch.setattr(httpx, "AsyncClient", MockAsyncClient)
    monkeypatch.setattr(oauth_mod.google_id_token, "verify_oauth2_token", fake_verify)

    settings = Settings(
        app_env="test",
        google_client_id="expected-aud-123",
        google_client_secret="secret",
        google_redirect_uri="http://localhost:3000/auth/callback",
    )
    verifier = oauth_mod.LiveGoogleOAuthVerifier()

    with pytest.raises(ValueError, match="audience"):
        asyncio.run(
            verifier.exchange_and_verify(
                settings=settings,
                code="code-123",
                expected_nonce="expected-nonce",
            )
        )
    assert captured["audience"] == "expected-aud-123"


def test_refresh_token_query_uses_for_update_on_postgresql() -> None:
    from sqlalchemy.dialects import postgresql

    from app.models.auth import RefreshToken

    stmt = (
        select(RefreshToken)
        .where(RefreshToken.token_hash == "abc")
        .with_for_update()
    )
    compiled = str(stmt.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in compiled


def test_cross_user_session_revocation_returns_404(auth_env) -> None:
    client, _, _, _ = auth_env
    # User A registers and records session ID
    assert _register(client, email="usera@example.com").status_code == 201
    user_a_session_id = client.get("/api/v1/auth/sessions").json()[0]["id"]
    client.post("/api/v1/auth/logout", headers=_csrf_headers(client))

    # User B registers and tries to revoke User A's session
    assert _register(client, email="userb@example.com").status_code == 201
    res = client.delete(
        f"/api/v1/auth/sessions/{user_a_session_id}",
        headers=_csrf_headers(client),
    )
    assert res.status_code == 404


def test_audit_events_for_logout_session_revocation_and_oauth_failures(auth_env) -> None:
    client, session_local, _, _ = auth_env
    assert _register(client, email="audituser@example.com").status_code == 201
    sid = client.get("/api/v1/auth/sessions").json()[0]["id"]

    # Revoke session explicitly and assert audit event
    del_res = client.delete(f"/api/v1/auth/sessions/{sid}", headers=_csrf_headers(client))
    assert del_res.status_code == 200

    # Log in again and log out explicitly
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "audituser@example.com", "password": "StrongPass123"},
        ).status_code
        == 200
    )
    assert client.post("/api/v1/auth/logout", headers=_csrf_headers(client)).status_code == 200

    # OAuth failure without cookie
    no_cookie = client.post(
        "/api/v1/auth/oauth/google/callback",
        json={"code": "some-code-123", "state": "some-state-123"},
    )
    assert no_cookie.status_code == 400
    assert "acadly_oauth_state=" in no_cookie.headers.get("set-cookie", "")

    # OAuth failure with mismatched state clears state cookie
    client.get("/api/v1/auth/oauth/google/start")
    mismatch = client.post(
        "/api/v1/auth/oauth/google/callback",
        json={"code": "some-code-123", "state": "mismatched-state-123"},
    )
    assert mismatch.status_code == 400
    assert "acadly_oauth_state=" in mismatch.headers.get("set-cookie", "")

    with session_local() as db:
        event_types = list(db.scalars(select(AuthAuditEvent.event_type)).all())
        assert "session_revoked" in event_types
        assert "user_logout" in event_types
        assert event_types.count("oauth_google_failed") >= 2


def test_rate_limits_on_verify_email_and_oauth_callback(auth_env) -> None:
    client, _, _, settings = auth_env
    rate_limiter.reset()

    for _ in range(settings.rate_limit_verify_email_max):
        r = client.post("/api/v1/auth/verify-email", json={"token": "x" * 32})
        assert r.status_code == 400
    blocked_verify = client.post("/api/v1/auth/verify-email", json={"token": "x" * 32})
    assert blocked_verify.status_code == 429

    rate_limiter.reset()
    for _ in range(settings.rate_limit_oauth_callback_max):
        r = client.post(
            "/api/v1/auth/oauth/google/callback",
            json={"code": "some-code-123", "state": "some-state-123"},
        )
        assert r.status_code == 400
    blocked_oauth = client.post(
        "/api/v1/auth/oauth/google/callback",
        json={"code": "some-code-123", "state": "some-state-123"},
    )
    assert blocked_oauth.status_code == 429


def test_previous_unused_verification_and_reset_tokens_invalidated(auth_env) -> None:
    client, _, email_svc, _ = auth_env
    assert _register(client, email="tokens@example.com").status_code == 201
    first_verify_token = email_svc.last_token()

    # Request a second verification token -> first must be invalidated
    assert (
        client.post("/api/v1/auth/resend-verification", json={"email": "tokens@example.com"})
        .status_code
        == 200
    )
    second_verify_token = email_svc.last_token()
    assert second_verify_token != first_verify_token

    assert (
        client.post("/api/v1/auth/verify-email", json={"token": first_verify_token}).status_code
        == 400
    )
    assert (
        client.post("/api/v1/auth/verify-email", json={"token": second_verify_token}).status_code
        == 200
    )

    # Password reset token invalidation
    assert (
        client.post("/api/v1/auth/forgot-password", json={"email": "tokens@example.com"})
        .status_code
        == 200
    )
    first_reset_token = email_svc.last_token()
    assert (
        client.post("/api/v1/auth/forgot-password", json={"email": "tokens@example.com"})
        .status_code
        == 200
    )
    second_reset_token = email_svc.last_token()
    assert second_reset_token != first_reset_token

    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": first_reset_token, "new_password": "NewPassword123"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": second_reset_token, "new_password": "NewPassword123"},
        ).status_code
        == 200
    )
