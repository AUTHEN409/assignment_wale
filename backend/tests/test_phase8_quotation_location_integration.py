"""Phase 8 Integration Correction tests: Quotation Service Location -> Order snapshot."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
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
from app.models.location import ServiceArea
from app.models.order import Order
from app.models.pricing import (
    PlatformPricingPolicy,
    PolicyScope,
    PricingModel,
    Quotation,
    QuotationRequest,
    QuotationRequestStatus,
    QuotationStatus,
    ServiceCategory,
)
from app.models.profile import (
    LanguageProficiency,
    VendorLanguage,
    VendorProfile,
    VendorProfileStatus,
)


@pytest.fixture()
def qloc_env() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Quote Location Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        rate_limit_login_max=50,
        rate_limit_quotation_create_max=50,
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


def _seed_actors(session_local: sessionmaker[Session]) -> tuple[str, str]:
    with session_local() as db:
        c = User(
            email="c_ql@example.com",
            full_name="Indore Client",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        other = User(
            email="other_ql@example.com",
            full_name="Other Client",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v = User(
            email="v_ql@example.com",
            full_name="Indore Writer",
            password_hash=hash_password("WriterPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        admin = User(
            email="admin_ql@example.com",
            full_name="Admin User",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([c, other, v, admin])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=c.id, role=RoleName.CLIENT.value),
                UserRole(user_id=other.id, role=RoleName.CLIENT.value),
                UserRole(user_id=v.id, role=RoleName.VENDOR.value),
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value, admin_subrole="SUPER_ADMIN"),
            ]
        )
        vp = VendorProfile(
            user_id=v.id,
            display_name="Indore Writer",
            headline="Academic specialist",
            is_available=True,
            is_publicly_visible=True,
            status=VendorProfileStatus.VERIFIED.value,
            service_city="Indore",
        )
        cat = ServiceCategory(
            slug="ql-svc",
            name="Formatting",
            default_pricing_model=PricingModel.FIXED.value,
            allowed_pricing_models=[PricingModel.FIXED.value],
            pricing_unit="ORDER",
            is_active=True,
        )
        db.add_all([vp, cat])
        db.flush()
        db.add(
            VendorLanguage(
                vendor_profile_id=vp.id,
                language="English",
                proficiency=LanguageProficiency.FLUENT.value,
            )
        )
        db.add(
            PlatformPricingPolicy(
                policy_scope=PolicyScope.WRITER_QUOTATION.value,
                currency="INR",
                min_price=Decimal("50.00"),
                max_price=Decimal("100000.00"),
                commission_rate_pct=Decimal("10.00"),
                max_urgency_surcharge_pct=Decimal("50.00"),
                max_complexity_surcharge_pct=Decimal("50.00"),
                max_discount_pct=Decimal("20.00"),
                enabled_pricing_models=[PricingModel.FIXED.value],
                default_quote_validity_hours=48,
                is_active=True,
            )
        )
        db.commit()
        return str(vp.id), str(cat.id)


def test_quotation_location_validation_privacy_order_transfer_and_revalidation(
    qloc_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = qloc_env
    vendor_id, cat_id = _seed_actors(session_local)
    deadline = (datetime.now(UTC) + timedelta(days=4)).isoformat()

    _login(client, "c_ql@example.com", "ClientPass12345")

    base_payload = {
        "vendor_id": vendor_id,
        "service_category_id": cat_id,
        "title": "Dissertation Layout",
        "writing_language": "ENGLISH",
        "work_mode": "DIGITAL",
        "complexity_level": "BASIC",
        "deadline_at": deadline,
    }

    # 1. Missing address rejected (422)
    assert (
        client.post(
            "/api/v1/client/quotations", headers=_csrf(client), json=base_payload
        ).status_code
        == 422
    )

    # 2. Invalid PIN rejected (422)
    bad_pin = {
        **base_payload,
        "service_address": "12 Vijay Nagar Square",
        "service_city": "Indore",
        "service_state": "Madhya Pradesh",
        "service_pin_code": "45A01",
    }
    assert (
        client.post("/api/v1/client/quotations", headers=_csrf(client), json=bad_pin).status_code
        == 422
    )

    # 3. Single-sided coordinate pair rejected (422)
    bad_pair = {
        **base_payload,
        "service_address": "12 Vijay Nagar Square",
        "service_city": "Indore",
        "service_state": "Madhya Pradesh",
        "service_pin_code": "452010",
        "service_latitude": "22.7533",
    }
    assert (
        client.post("/api/v1/client/quotations", headers=_csrf(client), json=bad_pair).status_code
        == 422
    )

    # 4. Out-of-Indore service location rejected (422)
    out_of_area = {
        **base_payload,
        "service_address": "10 MP Nagar Zone 1",
        "service_city": "Bhopal",
        "service_state": "Madhya Pradesh",
        "service_pin_code": "462011",
    }
    assert (
        client.post(
            "/api/v1/client/quotations", headers=_csrf(client), json=out_of_area
        ).status_code
        == 422
    )

    # 5. Valid Indore address creates quotation request with persisted snapshot
    valid_payload = {
        **base_payload,
        "service_address": "12 Vijay Nagar Square, Scheme 54",
        "service_city": "Indore",
        "service_state": "Madhya Pradesh",
        "service_pin_code": "452010",
        "service_landmark": "Near C21 Mall",
        "service_latitude": "22.753300",
        "service_longitude": "75.893700",
    }
    created = client.post("/api/v1/client/quotations", headers=_csrf(client), json=valid_payload)
    assert created.status_code == 201, created.text
    req_data = created.json()
    req_id = req_data["id"]
    assert req_data["service_address"] == "12 Vijay Nagar Square, Scheme 54"
    assert req_data["service_city"] == "Indore"
    assert req_data["service_pin_code"] == "452010"
    assert req_data["service_landmark"] == "Near C21 Mall"
    assert req_data["service_area_id"] is not None

    # 6. Public writer marketplace never exposes client service addresses
    public_list = client.get("/api/v1/writers")
    assert "Vijay Nagar" not in public_list.text

    # 7. Unrelated client cannot access quotation location (404)
    client.cookies.clear()
    _login(client, "other_ql@example.com", "ClientPass12345")
    assert client.get(f"/api/v1/client/quotations/{req_id}").status_code == 404

    # 8. Assigned vendor CAN see the quotation location and submits a quote
    client.cookies.clear()
    _login(client, "v_ql@example.com", "WriterPass12345")
    v_req = client.get(f"/api/v1/vendor/quotations/{req_id}")
    assert v_req.status_code == 200
    assert v_req.json()["service_address"] == "12 Vijay Nagar Square, Scheme 54"
    q_res = client.post(
        f"/api/v1/vendor/quotations/{req_id}/quote",
        headers=_csrf(client),
        json={"pricing_model": "FIXED", "base_price": "400.00", "valid_hours": 48},
    )
    assert q_res.status_code == 200
    quote_id = q_res.json()["quotations"][0]["id"]

    # 9. Disabling Indore between quote creation & acceptance blocks order creation cleanly
    with session_local() as db:
        area = db.scalar(select(ServiceArea).where(ServiceArea.city == "Indore"))
        assert area is not None
        area.is_active = False
        db.commit()

    client.cookies.clear()
    _login(client, "c_ql@example.com", "ClientPass12345")
    blocked_accept = client.post(
        f"/api/v1/client/quotations/{req_id}/quotes/{quote_id}/accept",
        headers=_csrf(client),
    )
    assert blocked_accept.status_code == 422

    # Quotation & order state remain completely unchanged after blocked acceptance
    with session_local() as db:
        assert db.scalar(select(func.count(Order.id))) == 0
        qr_check = db.get(QuotationRequest, uuid.UUID(req_id))
        q_check = db.get(Quotation, uuid.UUID(quote_id))
        assert qr_check is not None and qr_check.status == QuotationRequestStatus.QUOTED.value
        assert q_check is not None and q_check.status == QuotationStatus.PENDING.value
        # Re-enable Indore and verify acceptance copies ALL 8 location fields to Order
        area = db.scalar(select(ServiceArea).where(ServiceArea.city == "Indore"))
        assert area is not None
        area.is_active = True
        db.commit()

    accepted = client.post(
        f"/api/v1/client/quotations/{req_id}/quotes/{quote_id}/accept",
        headers=_csrf(client),
    )
    assert accepted.status_code == 200, accepted.text
    with session_local() as db:
        ord_row = db.scalar(select(Order))
        assert ord_row is not None
        assert ord_row.service_address == "12 Vijay Nagar Square, Scheme 54"
        assert ord_row.service_city == "Indore"
        assert ord_row.service_state == "Madhya Pradesh"
        assert ord_row.service_pin_code == "452010"
        assert ord_row.service_landmark == "Near C21 Mall"
        assert ord_row.service_area_id is not None
        assert ord_row.service_latitude == Decimal("22.753300")
        assert ord_row.service_longitude == Decimal("75.893700")
