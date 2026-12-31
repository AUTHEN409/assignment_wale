"""Phase 5 tests: Decimal pricing engine, vendor pricing, quotations, expiry, RBAC & audit."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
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
from app.models.pricing import (
    PlatformPricingPolicy,
    PolicyScope,
    PricingAuditLog,
    PricingModel,
    Quotation,
)
from app.services.pricing_engine import calculate_price_breakdown


@pytest.fixture()
def pricing_env() -> Generator[tuple[TestClient, sessionmaker[Session], Settings], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    settings = Settings(
        app_name="Acadly Pricing Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        rate_limit_register_max=50,
        rate_limit_login_max=50,
        rate_limit_pricing_estimate_max=50,
        rate_limit_quotation_create_max=50,
    )
    app = create_app(settings=settings)

    def override_get_db() -> Generator[Session, None, None]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, session_local, settings

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get("acadly_csrf_token")
    assert token
    return {"X-CSRF-Token": token}


def _register(client: TestClient, email: str, role: str) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
            "email": email,
            "password": "StrongPassword123",
            "role": role,
        },
    )
    assert res.status_code == 201, res.text


def _login_admin(client: TestClient, session_local: sessionmaker[Session]) -> None:
    with session_local() as db:
        if db.scalar(select(User).where(User.email == "admin@example.com")) is None:
            admin = User(
                email="admin@example.com",
                full_name="Admin",
                password_hash=hash_password("AdminPass12345"),
                is_active=True,
                is_email_verified=True,
                onboarding_completed=True,
            )
            db.add(admin)
            db.flush()
            db.add(
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value, admin_subrole="SUPER_ADMIN")
            )
            db.commit()
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass12345"},
    )
    assert res.status_code == 200


def test_decimal_pricing_engine_models_and_rounding() -> None:
    policy = PlatformPricingPolicy(
        policy_scope=PolicyScope.WRITER_QUOTATION.value,
        currency="INR",
        min_price=Decimal("50.00"),
        max_price=Decimal("100000.00"),
        commission_rate_pct=Decimal("12.50"),
        max_urgency_surcharge_pct=Decimal("50.00"),
        max_complexity_surcharge_pct=Decimal("100.00"),
        max_discount_pct=Decimal("30.00"),
        enabled_pricing_models=[m.value for m in PricingModel],
        default_quote_validity_hours=72,
        is_active=True,
    )
    # PER_PAGE with Decimal precision (no float drift)
    res = calculate_price_breakdown(
        policy=policy,
        pricing_model=PricingModel.PER_PAGE.value,
        base_price=Decimal("100.10"),
        rate_per_unit=Decimal("33.33"),
        page_count=3,
        complexity_level="ADVANCED",
        complexity_surcharges={"ADVANCED": "10.00"},
        deadline_at=datetime.now(UTC) + timedelta(hours=12),
        urgency_surcharges={"UNDER_24H": "20.00"},
    )
    assert res.base_amount == Decimal("100.10")
    assert res.quantity_amount == Decimal("99.99")
    assert res.complexity_charge == Decimal("20.01")
    assert res.urgency_charge == Decimal("40.02")
    assert res.subtotal_amount == Decimal("260.12")
    assert res.platform_commission_amount == Decimal("32.52")
    assert res.writer_expected_earnings == Decimal("227.60")
    assert res.client_total_payable == res.subtotal_amount

    # CUSTOM_QUOTE without base returns estimate_available=False
    custom = calculate_price_breakdown(
        policy=policy,
        pricing_model=PricingModel.CUSTOM_QUOTE.value,
        base_price=Decimal("0.00"),
        rate_per_unit=Decimal("0.00"),
        enforce_policy_bounds=False,
    )
    assert custom.estimate_available is False

    # PER_WORD and PER_HOUR exact checks
    words = calculate_price_breakdown(
        policy=policy,
        pricing_model=PricingModel.PER_WORD.value,
        base_price=Decimal("0.00"),
        rate_per_unit=Decimal("0.50"),
        word_count=1000,
    )
    assert words.quantity_amount == Decimal("500.00")

    hours = calculate_price_breakdown(
        policy=policy,
        pricing_model=PricingModel.PER_HOUR.value,
        base_price=Decimal("0.00"),
        rate_per_unit=Decimal("250.00"),
        estimated_hours=Decimal("2.50"),
    )
    assert hours.quantity_amount == Decimal("625.00")


def test_full_quotation_lifecycle_snapshots_expiry_rbac_and_admin_policies(pricing_env) -> None:
    client, session_local, _ = pricing_env

    # Seed services
    svcs = client.get("/api/v1/pricing/services")
    assert svcs.status_code == 200
    formatting_id = next(s["id"] for s in svcs.json() if s["slug"] == "formatting")

    # Vendor registers, creates profile, configures pricing
    _register(client, "writer@example.com", "VENDOR")
    vp = client.post(
        "/api/v1/vendor/profile",
        json={"display_name": "Meera Joshi", "headline": "Formatting Specialist"},
        headers=_csrf(client),
    )
    assert vp.status_code == 201
    vendor_id = vp.json()["id"]
    client.put(
        "/api/v1/vendor/profile/languages",
        json={"languages": [{"language": "English", "proficiency": "FLUENT"}]},
        headers=_csrf(client),
    )

    # Negative price rejected
    neg = client.post(
        "/api/v1/vendor/pricing",
        json={
            "service_category_id": formatting_id,
            "work_mode": "DIGITAL",
            "pricing_model": "PER_PAGE",
            "base_price": "-10.00",
            "rate_per_unit": "40.00",
        },
        headers=_csrf(client),
    )
    assert neg.status_code == 422

    pr = client.post(
        "/api/v1/vendor/pricing",
        json={
            "service_category_id": formatting_id,
            "work_mode": "DIGITAL",
            "pricing_model": "PER_PAGE",
            "base_price": "100.00",
            "rate_per_unit": "40.00",
            "minimum_order_amount": "200.00",
            "complexity_surcharges": {"ADVANCED": "20.00"},
            "urgency_surcharges": {"UNDER_24H": "25.00"},
        },
        headers=_csrf(client),
    )
    assert pr.status_code == 201
    pricing_id = pr.json()["id"]

    # Non-admin blocked from admin policy endpoints
    assert client.get("/api/v1/admin/pricing/policies/WRITER_QUOTATION").status_code == 403
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Client requests estimate (server-side) and submits idempotent quotation request
    _register(client, "student@example.com", "CLIENT")
    deadline = (datetime.now(UTC) + timedelta(days=4)).isoformat()
    est = client.post(
        "/api/v1/pricing/estimate",
        json={
            "vendor_id": vendor_id,
            "service_category_id": formatting_id,
            "work_mode": "DIGITAL",
            "page_count": 5,
            "complexity_level": "ADVANCED",
            "deadline_at": deadline,
        },
    )
    assert est.status_code == 200
    assert Decimal(est.json()["client_total_payable"]) == Decimal("360.00")

    req_payload = {
        "vendor_id": vendor_id,
        "service_category_id": formatting_id,
        "title": "Thesis Citation Formatting",
        "work_mode": "DIGITAL",
        "page_count": 5,
        "complexity_level": "ADVANCED",
        "deadline_at": deadline,
        "writing_language": "ENGLISH",
        "idempotency_key": "idem-key-unique-001",
        "service_address": "12 Vijay Nagar Square, Scheme 54",
        "service_city": "Indore",
        "service_state": "Madhya Pradesh",
        "service_pin_code": "452010",
    }
    qreq1 = client.post("/api/v1/client/quotations", json=req_payload, headers=_csrf(client))
    assert qreq1.status_code == 201
    qreq2 = client.post("/api/v1/client/quotations", json=req_payload, headers=_csrf(client))
    assert qreq2.status_code == 201
    assert qreq1.json()["id"] == qreq2.json()["id"]
    req_id = qreq1.json()["id"]
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Another client cannot inspect this quotation request
    _register(client, "otherclient@example.com", "CLIENT")
    assert client.get(f"/api/v1/client/quotations/{req_id}").status_code == 404
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Vendor issues quote v1, then revises to v2 (v1 superseded)
    client.post(
        "/api/v1/auth/login",
        json={"email": "writer@example.com", "password": "StrongPassword123"},
    )
    q1 = client.post(
        f"/api/v1/vendor/quotations/{req_id}/quote",
        json={
            "pricing_model": "FIXED",
            "base_price": "400.00",
            "valid_hours": 48,
            "breakdown_notes": "Initial quote.",
        },
        headers=_csrf(client),
    )
    assert q1.status_code == 200
    v1_id = q1.json()["quotations"][0]["id"]

    q2 = client.post(
        f"/api/v1/vendor/quotations/{req_id}/quote",
        json={
            "pricing_model": "FIXED",
            "base_price": "500.00",
            "valid_hours": 48,
            "breakdown_notes": "Revised with bibliography check.",
        },
        headers=_csrf(client),
    )
    assert q2.status_code == 200
    statuses = {q["version_number"]: q["status"] for q in q2.json()["quotations"]}
    assert statuses == {1: "SUPERSEDED", 2: "PENDING"}
    v2_id = next(q["id"] for q in q2.json()["quotations"] if q["version_number"] == 2)

    # Updating vendor pricing later does NOT change issued quote v2 snapshot
    assert (
        client.patch(
            f"/api/v1/vendor/pricing/{pricing_id}",
            json={"base_price": "999.00"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Client cannot accept superseded v1; can accept v2
    client.post(
        "/api/v1/auth/login",
        json={"email": "student@example.com", "password": "StrongPassword123"},
    )
    assert (
        client.post(
            f"/api/v1/client/quotations/{req_id}/quotes/{v1_id}/accept",
            headers=_csrf(client),
        ).status_code
        == 409
    )
    accepted = client.post(
        f"/api/v1/client/quotations/{req_id}/quotes/{v2_id}/accept",
        headers=_csrf(client),
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"
    v2_snap = next(q for q in accepted.json()["quotations"] if q["id"] == v2_id)
    assert Decimal(v2_snap["client_total_payable"]) == Decimal("500.00")
    assert Decimal(v2_snap["platform_commission_amount"]) == Decimal("50.00")
    assert Decimal(v2_snap["writer_expected_earnings"]) == Decimal("450.00")
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Admin updates policy & checks stats + audit logs + separate NOTES_MARKETPLACE scope
    _login_admin(client, session_local)
    pol_update = client.put(
        "/api/v1/admin/pricing/policies/WRITER_QUOTATION",
        json={
            "currency": "INR",
            "min_price": "50.00",
            "max_price": "500000.00",
            "commission_rate_pct": "15.00",
            "max_urgency_surcharge_pct": "50.00",
            "max_complexity_surcharge_pct": "100.00",
            "max_discount_pct": "25.00",
            "enabled_pricing_models": ["FIXED", "PER_PAGE", "PER_WORD", "PER_HOUR", "CUSTOM_QUOTE"],
            "default_quote_validity_hours": 48,
            "is_active": True,
            "reason": "Annual commission adjustment",
        },
        headers=_csrf(client),
    )
    assert pol_update.status_code == 200

    # Notes Marketplace scope exists independently
    notes_pol = client.get("/api/v1/admin/pricing/policies/NOTES_MARKETPLACE")
    assert notes_pol.status_code == 200
    assert Decimal(notes_pol.json()["commission_rate_pct"]) == Decimal("10.00")

    admin_q = client.get("/api/v1/admin/quotations")
    assert admin_q.status_code == 200
    assert admin_q.json()["stats"]["accepted_count"] == 1
    assert Decimal(admin_q.json()["stats"]["total_expected_commission"]) == Decimal("50.00")

    with session_local() as db:
        logs = db.scalars(select(PricingAuditLog)).all()
        assert len(logs) >= 1
        # Historical accepted quote commission stays 50.00 despite policy changing to 15%
        q_row = db.get(Quotation, __import__("uuid").UUID(v2_id))
        assert q_row is not None
        assert q_row.platform_commission_amount == Decimal("50.00")


def test_expired_quotation_cannot_be_accepted(pricing_env) -> None:
    client, session_local, _ = pricing_env
    svcs = client.get("/api/v1/pricing/services").json()
    svc_id = svcs[0]["id"]

    _register(client, "vexp@example.com", "VENDOR")
    vp = client.post(
        "/api/v1/vendor/profile",
        json={"display_name": "Expiry Writer"},
        headers=_csrf(client),
    )
    vendor_id = vp.json()["id"]
    client.put(
        "/api/v1/vendor/profile/languages",
        json={"languages": [{"language": "English", "proficiency": "FLUENT"}]},
        headers=_csrf(client),
    )
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    _register(client, "cexp@example.com", "CLIENT")
    req = client.post(
        "/api/v1/client/quotations",
        json={
            "vendor_id": vendor_id,
            "service_category_id": svc_id,
            "title": "Expiry Test Request",
            "writing_language": "ENGLISH",
            "deadline_at": (datetime.now(UTC) + timedelta(days=5)).isoformat(),
            "service_address": "12 Vijay Nagar Square, Scheme 54",
            "service_city": "Indore",
            "service_state": "Madhya Pradesh",
            "service_pin_code": "452010",
        },
        headers=_csrf(client),
    )
    req_id = req.json()["id"]
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    client.post(
        "/api/v1/auth/login",
        json={"email": "vexp@example.com", "password": "StrongPassword123"},
    )
    quoted = client.post(
        f"/api/v1/vendor/quotations/{req_id}/quote",
        json={"pricing_model": "FIXED", "base_price": "300.00", "valid_hours": 1},
        headers=_csrf(client),
    )
    quote_id = quoted.json()["quotations"][0]["id"]
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Force valid_until into the past
    with session_local() as db:
        q_row = db.get(Quotation, __import__("uuid").UUID(quote_id))
        assert q_row is not None
        q_row.valid_until = datetime.now(UTC) - timedelta(minutes=5)
        db.commit()

    client.post(
        "/api/v1/auth/login",
        json={"email": "cexp@example.com", "password": "StrongPassword123"},
    )
    accept_expired = client.post(
        f"/api/v1/client/quotations/{req_id}/quotes/{quote_id}/accept",
        headers=_csrf(client),
    )
    assert accept_expired.status_code == 409
