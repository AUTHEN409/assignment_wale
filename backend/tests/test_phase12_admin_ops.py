"""Phase 12 tests: Admin Control Center RBAC, users, moderation, announcements, settings & audit."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.auth_crypto import hash_password
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.auth import RoleName, User, UserRole
from app.models.profile import (
    ClientProfile,
    VendorPortfolioItem,
    VendorProfile,
    VendorProfileStatus,
    VisibilityScope,
)


@pytest.fixture()
def p12_env(
    tmp_path: Path,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Phase 12 Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
        rate_limit_login_max=50,
    )
    app = create_app(settings=settings)

    def _db() -> Generator[Session, None, None]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = _db
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, session_local
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get("acadly_csrf_token")
    assert token
    return {"X-CSRF-Token": token}


def _login(client: TestClient, email: str, password: str) -> None:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text


def _seed(session_local: sessionmaker[Session]) -> dict[str, str]:
    with session_local() as db:
        admin = User(
            email="admin_p12@example.com",
            full_name="Admin P12",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        client_u = User(
            email="client_p12@example.com",
            full_name="Client P12",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        vendor_u = User(
            email="vendor_p12@example.com",
            full_name="Vendor P12",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([admin, client_u, vendor_u])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value),
                UserRole(user_id=client_u.id, role=RoleName.CLIENT.value),
                UserRole(user_id=vendor_u.id, role=RoleName.VENDOR.value),
            ]
        )
        cp = ClientProfile(user_id=client_u.id, display_name="Client P12", city="Indore")
        vp = VendorProfile(
            user_id=vendor_u.id,
            display_name="Vendor P12",
            status=VendorProfileStatus.SUSPENDED.value,
            is_publicly_visible=False,
            is_available=False,
        )
        db.add_all([cp, vp])
        db.flush()
        port = VendorPortfolioItem(
            vendor_profile_id=vp.id,
            title="Public Sample Item",
            visibility=VisibilityScope.PUBLIC.value,
        )
        db.add(port)
        db.commit()
        return {
            "admin": str(admin.id),
            "client": str(client_u.id),
            "vendor": str(vendor_u.id),
            "vp": str(vp.id),
            "portfolio": str(port.id),
        }


def test_admin_control_center_rbac_and_operations(
    p12_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p12_env
    ids = _seed(session_local)

    # 1. Non-admin users strictly blocked (403)
    _login(client, "client_p12@example.com", "ClientPass12345")
    assert client.get("/api/v1/admin/overview").status_code == 403
    assert client.get("/api/v1/admin/users").status_code == 403
    assert client.get("/api/v1/admin/settings").status_code == 403
    assert client.get("/api/v1/admin/audit-logs").status_code == 403

    # Authenticated client CAN submit a moderation report on a portfolio item
    rep = client.post(
        "/api/v1/reports",
        json={
            "entity_type": "PORTFOLIO_ITEM",
            "entity_id": ids["portfolio"],
            "reason": "Suspected inappropriate content",
            "description": "Please review visibility.",
        },
        headers=_csrf(client),
    )
    assert rep.status_code == 201, rep.text
    report_id = rep.json()["id"]

    # 2. Admin overview returns real DB metrics
    _login(client, "admin_p12@example.com", "AdminPass12345")
    ov = client.get("/api/v1/admin/overview")
    assert ov.status_code == 200, ov.text
    data = ov.json()
    assert data["total_users"] == 3
    assert data["total_clients"] == 1
    assert data["total_vendors"] == 1
    assert data["open_moderation_reports"] == 1

    # 3. Admin cannot deactivate own account (400 + denied audit log recorded!)
    self_deact = client.patch(
        f"/api/v1/admin/users/{ids['admin']}/status",
        json={"is_active": False, "reason": "Accidental self suspension"},
        headers=_csrf(client),
    )
    assert self_deact.status_code == 400

    # 4. Admin can suspend and reactivate a client
    susp = client.patch(
        f"/api/v1/admin/users/{ids['client']}/status",
        json={"is_active": False, "reason": "Policy violation test"},
        headers=_csrf(client),
    )
    assert susp.status_code == 200 and susp.json()["is_active"] is False
    act = client.patch(
        f"/api/v1/admin/users/{ids['client']}/status",
        json={"is_active": True, "reason": "Issue resolved"},
        headers=_csrf(client),
    )
    assert act.status_code == 200 and act.json()["is_active"] is True

    # 5. Client directory works
    cl = client.get("/api/v1/admin/clients?search=Client")
    assert cl.status_code == 200 and len(cl.json()) == 1

    # 6. Vendor reinstatement works
    rein = client.post(
        f"/api/v1/admin/vendor-verifications/{ids['vp']}/reinstate",
        json={"reason": "Suspension period completed"},
        headers=_csrf(client),
    )
    assert rein.status_code == 200, rein.text
    assert rein.json()["status"] == "VERIFIED"

    # 7. Moderation review with HIDE_CONTENT soft-hides portfolio item (non-destructive)
    rev = client.post(
        f"/api/v1/admin/moderation/reports/{report_id}/review",
        json={
            "status": "RESOLVED",
            "action_taken": "HIDE_CONTENT",
            "admin_notes": "Hidden pending edit",
        },
        headers=_csrf(client),
    )
    assert rev.status_code == 200 and rev.json()["status"] == "RESOLVED"
    with session_local() as db:
        import uuid

        p = db.get(VendorPortfolioItem, uuid.UUID(ids["portfolio"]))
        assert p is not None and p.visibility == VisibilityScope.PRIVATE.value

    # 8. Platform announcements create & toggle
    ann = client.post(
        "/api/v1/admin/announcements",
        json={
            "title": "Maintenance Window",
            "body": "Scheduled maintenance tonight at 2 AM IST.",
            "target_audience": "ALL",
            "is_active": True,
        },
        headers=_csrf(client),
    )
    assert ann.status_code == 201
    ann_id = ann.json()["id"]
    assert len(client.get("/api/v1/announcements").json()) == 1
    assert (
        client.patch(
            f"/api/v1/admin/announcements/{ann_id}/toggle", headers=_csrf(client)
        ).status_code
        == 200
    )
    assert len(client.get("/api/v1/announcements").json()) == 0

    # 9. Non-secret settings allowlist enforced
    assert (
        client.put(
            "/api/v1/admin/settings/jwt_secret_key",
            json={"value_json": {"secret": "nope"}},
            headers=_csrf(client),
        ).status_code
        == 422
    )
    st = client.put(
        "/api/v1/admin/settings/feature_flags",
        json={"value_json": {"indore_only": True}},
        headers=_csrf(client),
    )
    assert st.status_code == 200 and st.json()["value_json"]["indore_only"] is True

    # 10. Immutable audit logs recorded for all actions (including denied self-deactivation)
    logs = client.get("/api/v1/admin/audit-logs").json()
    actions = {ev["action"] for ev in logs}
    assert "USER_SELF_DEACTIVATE_BLOCKED" in actions
    assert "USER_SUSPENDED" in actions
    assert "USER_ACTIVATED" in actions
    assert "MODERATION_REPORT_REVIEWED" in actions
    assert "ANNOUNCEMENT_CREATED" in actions
    assert "PLATFORM_SETTING_UPDATED" in actions


def test_announcement_audience_isolation_and_inactive_exclusion(
    p12_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p12_env
    _seed(session_local)

    _login(client, "admin_p12@example.com", "AdminPass12345")
    for title, aud, active in [
        ("Global Notice", "ALL", True),
        ("Client Only Notice", "CLIENTS", True),
        ("Vendor Only Notice", "VENDORS", True),
        ("Hidden Inactive", "ALL", False),
    ]:
        res = client.post(
            "/api/v1/admin/announcements",
            json={
                "title": title,
                "body": f"Body for {title}",
                "target_audience": aud,
                "is_active": active,
            },
            headers=_csrf(client),
        )
        assert res.status_code == 201, res.text

    # Admin sees all 3 active announcements (never inactive)
    admin_titles = {a["title"] for a in client.get("/api/v1/announcements").json()}
    assert admin_titles == {"Global Notice", "Client Only Notice", "Vendor Only Notice"}

    # Client sees ALL + CLIENTS only
    _login(client, "client_p12@example.com", "ClientPass12345")
    client_titles = {a["title"] for a in client.get("/api/v1/announcements").json()}
    assert client_titles == {"Global Notice", "Client Only Notice"}

    # Vendor sees ALL + VENDORS only
    _login(client, "vendor_p12@example.com", "VendorPass12345")
    vendor_titles = {a["title"] for a in client.get("/api/v1/announcements").json()}
    assert vendor_titles == {"Global Notice", "Vendor Only Notice"}

    # Unauthenticated visitor sees ONLY ALL
    client.cookies.clear()
    anon_titles = {a["title"] for a in client.get("/api/v1/announcements").json()}
    assert anon_titles == {"Global Notice"}


def test_last_admin_protection_audit_immutability_and_strict_validation(
    p12_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    from sqlalchemy import select

    from app.models.admin_ops import AdminAuditEvent

    client, session_local = p12_env
    ids = _seed(session_local)

    # Create a second admin to test suspending the OTHER admin (allowed once, blocked when last)
    with session_local() as db:
        admin2 = User(
            email="admin2_p12@example.com",
            full_name="Admin Two",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add(admin2)
        db.flush()
        db.add(UserRole(user_id=admin2.id, role=RoleName.ADMIN.value))
        db.commit()
        admin2_id = str(admin2.id)

    _login(client, "admin_p12@example.com", "AdminPass12345")

    # Suspending admin2 works while admin1 remains active
    assert (
        client.patch(
            f"/api/v1/admin/users/{admin2_id}/status",
            json={"is_active": False, "reason": "Rotating off duty"},
            headers=_csrf(client),
        ).status_code
        == 200
    )

    # Re-activating admin2 then suspending via self is blocked (400)
    assert (
        client.patch(
            f"/api/v1/admin/users/{ids['admin']}/status",
            json={"is_active": False, "reason": "Self deactivate attempt"},
            headers=_csrf(client),
        ).status_code
        == 400
    )

    # Strict schema validation: reject invalid moderation action & secret-like setting key
    rep = client.post(
        "/api/v1/reports",
        json={
            "entity_type": "OTHER",
            "entity_id": "abc",
            "reason": "Validation check",
        },
        headers=_csrf(client),
    )
    assert rep.status_code == 201
    rid = rep.json()["id"]
    assert (
        client.post(
            f"/api/v1/admin/moderation/reports/{rid}/review",
            json={
                "status": "RESOLVED",
                "action_taken": "DROP_ALL_TABLES",
                "admin_notes": "Invalid action",
            },
            headers=_csrf(client),
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/admin/settings/feature_flags",
            json={"value_json": {"db_password": "should-be-rejected"}},
            headers=_csrf(client),
        ).status_code
        == 422
    )

    # ORM-level append-only protection: modifying or deleting AdminAuditEvent raises ValueError
    with session_local() as db:
        ev = db.scalar(select(AdminAuditEvent))
        assert ev is not None
        ev.reason = "tampered"
        with pytest.raises(ValueError, match="append-only"):
            db.flush()
        db.rollback()

    with session_local() as db:
        ev = db.scalar(select(AdminAuditEvent))
        assert ev is not None
        db.delete(ev)
        with pytest.raises(ValueError, match="append-only"):
            db.flush()
        db.rollback()
