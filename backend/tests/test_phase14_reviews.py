"""Phase 14 tests: Verified order reviews, 7-day edit window, moderation & bulk ratings."""

from __future__ import annotations

import uuid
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
from app.models.admin_ops import AdminAuditEvent
from app.models.auth import RoleName, User, UserRole
from app.models.order import Order, OrderStatus
from app.models.pricing import (
    PricingModel,
    Quotation,
    QuotationRequest,
    QuotationRequestStatus,
    QuotationStatus,
    ServiceCategory,
)
from app.models.profile import VendorProfile, VendorProfileStatus
from app.models.review import OrderReview


@pytest.fixture()
def p14_env() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Phase 14 Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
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


def _seed_p14(session_local: sessionmaker[Session]) -> dict[str, str]:
    with session_local() as db:
        admin = User(
            email="admin_p14@example.com",
            full_name="Admin User",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        c1 = User(
            email="c1_p14@example.com",
            full_name="Riya Sharma",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        c2 = User(
            email="c2_p14@example.com",
            full_name="Other Student",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v1 = User(
            email="v1_p14@example.com",
            full_name="Writer One",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v2 = User(
            email="v2_p14@example.com",
            full_name="Writer Two",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([admin, c1, c2, v1, v2])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value),
                UserRole(user_id=c1.id, role=RoleName.CLIENT.value),
                UserRole(user_id=c2.id, role=RoleName.CLIENT.value),
                UserRole(user_id=v1.id, role=RoleName.VENDOR.value),
                UserRole(user_id=v2.id, role=RoleName.VENDOR.value),
            ]
        )
        vp1 = VendorProfile(
            user_id=v1.id,
            display_name="Writer One",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        vp2 = VendorProfile(
            user_id=v2.id,
            display_name="Writer Two",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        cat = ServiceCategory(
            slug="essay-p14",
            name="Academic Essay",
            default_pricing_model=PricingModel.FIXED.value,
            allowed_pricing_models=[PricingModel.FIXED.value],
            pricing_unit="ORDER",
            is_active=True,
        )
        db.add_all([vp1, vp2, cat])
        db.flush()

        def _make_order(num: str, status_val: str) -> Order:
            qr = QuotationRequest(
                client_user_id=c1.id,
                vendor_profile_id=vp1.id,
                service_category_id=cat.id,
                writing_language="ENGLISH",
                title=f"Order {num}",
                work_mode="DIGITAL",
                complexity_level="BASIC",
                deadline_at=datetime.now(UTC) + timedelta(days=3),
                status=QuotationRequestStatus.ACCEPTED.value,
                service_address="10 MG Road",
                service_city="Indore",
                service_state="Madhya Pradesh",
                service_pin_code="452001",
            )
            db.add(qr)
            db.flush()
            q = Quotation(
                quotation_request_id=qr.id,
                vendor_profile_id=vp1.id,
                version_number=1,
                pricing_model=PricingModel.FIXED.value,
                currency="INR",
                base_amount=Decimal("500.00"),
                quantity_amount=Decimal("0.00"),
                complexity_charge=Decimal("0.00"),
                urgency_charge=Decimal("0.00"),
                additional_charge=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                subtotal_amount=Decimal("500.00"),
                platform_commission_rate_pct=Decimal("10.00"),
                platform_commission_amount=Decimal("50.00"),
                writer_expected_earnings=Decimal("450.00"),
                client_total_payable=Decimal("500.00"),
                pricing_snapshot={},
                valid_until=datetime.now(UTC) + timedelta(days=2),
                status=QuotationStatus.ACCEPTED.value,
            )
            db.add(q)
            db.flush()
            ord_row = Order(
                order_number=num,
                quotation_request_id=qr.id,
                accepted_quotation_id=q.id,
                client_user_id=c1.id,
                vendor_profile_id=vp1.id,
                service_category_id=cat.id,
                writing_language="ENGLISH",
                title=f"Order {num}",
                work_mode="DIGITAL",
                requirements_snapshot={},
                pricing_snapshot={},
                currency="INR",
                agreed_amount=Decimal("500.00"),
                platform_commission_amount=Decimal("50.00"),
                writer_expected_earnings=Decimal("450.00"),
                status=status_val,
                payment_status="SUCCEEDED",
                agreed_deadline_at=datetime.now(UTC) + timedelta(days=3),
            )
            db.add(ord_row)
            db.flush()
            return ord_row

        ord_completed = _make_order("AW-P14-0001", OrderStatus.COMPLETED.value)
        ord_in_prog = _make_order("AW-P14-0002", OrderStatus.IN_PROGRESS.value)
        db.commit()
        return {
            "vp1": str(vp1.id),
            "vp2": str(vp2.id),
            "ord_completed": str(ord_completed.id),
            "ord_in_prog": str(ord_in_prog.id),
        }


def test_review_lifecycle_edit_window_reply_moderation_and_ratings(
    p14_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p14_env
    ids = _seed_p14(session_local)
    ord_ok = ids["ord_completed"]
    ord_ip = ids["ord_in_prog"]
    vp1 = ids["vp1"]
    vp2 = ids["vp2"]

    # Non-completed order cannot be reviewed (409)
    _login(client, "c1_p14@example.com", "ClientPass12345")
    assert (
        client.post(
            f"/api/v1/orders/{ord_ip}/review",
            json={"rating": 5, "comment": "Too early"},
            headers=_csrf(client),
        ).status_code
        == 409
    )

    # Create review on completed order (201)
    created = client.post(
        f"/api/v1/orders/{ord_ok}/review",
        json={"rating": 4, "comment": "Clear formatting and timely delivery."},
        headers=_csrf(client),
    )
    assert created.status_code == 201, created.text
    rev_id = created.json()["id"]
    assert created.json()["can_edit"] is True

    # Duplicate review rejected (409)
    assert (
        client.post(
            f"/api/v1/orders/{ord_ok}/review",
            json={"rating": 5},
            headers=_csrf(client),
        ).status_code
        == 409
    )

    # Edit within 7-day window succeeds (200)
    edited = client.patch(
        f"/api/v1/orders/{ord_ok}/review",
        json={"rating": 5, "comment": "Updated after full read — excellent work."},
        headers=_csrf(client),
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["rating"] == 5

    # Another client cannot edit or view order review (404)
    _login(client, "c2_p14@example.com", "ClientPass12345")
    assert (
        client.patch(
            f"/api/v1/orders/{ord_ok}/review",
            json={"rating": 1},
            headers=_csrf(client),
        ).status_code
        == 404
    )

    # Wrong vendor cannot reply (404)
    _login(client, "v2_p14@example.com", "VendorPass12345")
    assert (
        client.post(
            f"/api/v1/vendor/reviews/{rev_id}/reply",
            json={"reply": "Not my order"},
            headers=_csrf(client),
        ).status_code
        == 404
    )

    # Reviewed vendor posts single reply (200); duplicate reply rejected (409)
    _login(client, "v1_p14@example.com", "VendorPass12345")
    rep = client.post(
        f"/api/v1/vendor/reviews/{rev_id}/reply",
        json={"reply": "Thank you for your feedback!"},
        headers=_csrf(client),
    )
    assert rep.status_code == 200, rep.text
    assert (
        client.post(
            f"/api/v1/vendor/reviews/{rev_id}/reply",
            json={"reply": "Second reply"},
            headers=_csrf(client),
        ).status_code
        == 409
    )

    # Public writer card & review list show anonymized reviewer and real average (no PII)
    pub_reviews = client.get(f"/api/v1/writers/{vp1}/reviews")
    assert pub_reviews.status_code == 200
    data = pub_reviews.json()
    assert data["average_rating"] == 5.0
    assert data["review_count"] == 1
    assert data["items"][0]["reviewer_label"] == "Riya S."
    assert "c1_p14@example.com" not in pub_reviews.text

    pub_list = client.get("/api/v1/writers")
    assert pub_list.status_code == 200
    by_id = {w["vendor_id"]: w for w in pub_list.json()["items"]}
    assert by_id[vp1]["average_rating"] == 5.0
    assert by_id[vp1]["review_count"] == 1
    assert by_id[vp2]["average_rating"] is None
    assert by_id[vp2]["review_count"] == 0

    # Admin hides review with mandatory reason -> excluded from public ratings + audit event
    _login(client, "admin_p14@example.com", "AdminPass12345")
    mod = client.post(
        f"/api/v1/admin/reviews/{rev_id}/moderate",
        json={"is_hidden": True, "reason": "Contains inappropriate language."},
        headers=_csrf(client),
    )
    assert mod.status_code == 200
    assert mod.json()["is_hidden"] is True

    after_hide = client.get(f"/api/v1/writers/{vp1}/reviews").json()
    assert after_hide["review_count"] == 0
    assert after_hide["average_rating"] is None

    # Restore via admin moderation
    res_restore = client.post(
        f"/api/v1/admin/reviews/{rev_id}/moderate",
        json={"is_hidden": False, "reason": "Reviewed and cleared by admin."},
        headers=_csrf(client),
    )
    assert res_restore.status_code == 200
    assert res_restore.json()["is_hidden"] is False

    # Phase 12 moderation report integration: HIDE_CONTENT hides ORDER_REVIEW
    _login(client, "c2_p14@example.com", "ClientPass12345")
    report = client.post(
        "/api/v1/reports",
        json={
            "entity_type": "ORDER_REVIEW",
            "entity_id": rev_id,
            "reason": "Suspected spam review",
        },
        headers=_csrf(client),
    )
    assert report.status_code == 201, report.text
    report_id = report.json()["id"]

    _login(client, "admin_p14@example.com", "AdminPass12345")
    reviewed_rep = client.post(
        f"/api/v1/admin/moderation/reports/{report_id}/review",
        json={
            "status": "RESOLVED",
            "action_taken": "HIDE_CONTENT",
            "admin_notes": "Hidden after complaint review.",
        },
        headers=_csrf(client),
    )
    assert reviewed_rep.status_code == 200, reviewed_rep.text
    assert client.get(f"/api/v1/writers/{vp1}/reviews").json()["review_count"] == 0

    with session_local() as db:
        audits = list(
            db.scalars(
                select(AdminAuditEvent).where(AdminAuditEvent.entity_id == rev_id)
            )
        )
        assert any(a.action == "REVIEW_HIDDEN" for a in audits)
        assert any(a.action == "REVIEW_RESTORED" for a in audits)

    # Expired 7-day editing window rejects PATCH (409)
    with session_local() as db:
        rev_row = db.get(OrderReview, uuid.UUID(rev_id))
        assert rev_row is not None
        rev_row.created_at = datetime.now(UTC) - timedelta(days=8)
        db.commit()

    _login(client, "c1_p14@example.com", "ClientPass12345")
    expired = client.patch(
        f"/api/v1/orders/{ord_ok}/review",
        json={"rating": 2},
        headers=_csrf(client),
    )
    assert expired.status_code == 409
