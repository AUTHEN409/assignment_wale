"""Phase 8 (Revised) tests: Manual payments, Indore-only service area & nearby discovery."""

from __future__ import annotations

import io
import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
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
from app.models.order import Order, OrderStatus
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
from app.models.profile import VendorProfile, VendorProfileStatus
from app.services.location import haversine_km


@pytest.fixture()
def p8_env(
    tmp_path: Path,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Phase 8 Revised Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
        payment_require_before_work=True,
        rate_limit_login_max=50,
        rate_limit_payment_submit_max=20,
        rate_limit_nearby_search_max=50,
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


def _seed_core(session_local: sessionmaker[Session]) -> tuple[str, str]:
    with session_local() as db:
        c = User(
            email="c_p8@example.com",
            full_name="Client Indore",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        other = User(
            email="other_p8@example.com",
            full_name="Other Client",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v = User(
            email="v_p8@example.com",
            full_name="Indore Writer",
            password_hash=hash_password("WriterPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        admin = User(
            email="admin_p8@example.com",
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
            service_areas=["Vijay Nagar"],
            service_pin_codes=["452010"],
            service_latitude=22.7533,
            service_longitude=75.8937,
            accepts_in_person=True,
            accepts_remote=True,
        )
        cat = ServiceCategory(
            slug="p8-svc",
            name="Typing",
            default_pricing_model=PricingModel.FIXED.value,
            allowed_pricing_models=[PricingModel.FIXED.value],
            pricing_unit="ORDER",
            is_active=True,
        )
        db.add_all([vp, cat])
        db.flush()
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
        qr = QuotationRequest(
            client_user_id=c.id,
            vendor_profile_id=vp.id,
            service_category_id=cat.id,
            title="Manual Pay Order",
            work_mode="DIGITAL",
            complexity_level="BASIC",
            deadline_at=datetime.now(UTC) + timedelta(days=4),
            status=QuotationRequestStatus.ACCEPTED.value,
        )
        db.add(qr)
        db.flush()
        q = Quotation(
            quotation_request_id=qr.id,
            vendor_profile_id=vp.id,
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
        o = Order(
            order_number="AW-MAN-0001",
            quotation_request_id=qr.id,
            accepted_quotation_id=q.id,
            client_user_id=c.id,
            vendor_profile_id=vp.id,
            service_category_id=cat.id,
            title="Manual Pay Order",
            work_mode="DIGITAL",
            requirements_snapshot={},
            pricing_snapshot={},
            currency="INR",
            agreed_amount=Decimal("500.00"),
            platform_commission_amount=Decimal("50.00"),
            writer_expected_earnings=Decimal("450.00"),
            status=OrderStatus.CONFIRMED.value,
            payment_status="PENDING",
            agreed_deadline_at=datetime.now(UTC) + timedelta(days=4),
        )
        db.add(o)
        db.commit()
        return str(o.id), str(vp.id)


def test_manual_payment_workflow_admin_verification_and_proof_security(
    p8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p8_env
    order_id, _ = _seed_core(session_local)

    # 1. Submission blocked until admin configures manual payment instructions (503)
    _login(client, "c_p8@example.com", "ClientPass12345")
    inst0 = client.get("/api/v1/client/payment-instructions")
    assert inst0.status_code == 200 and inst0.json()["is_configured"] is False
    unconf = client.post(
        f"/api/v1/client/orders/{order_id}/payments",
        headers=_csrf(client),
        data={"payment_method": "UPI", "transaction_reference": "UTR12345678"},
    )
    assert unconf.status_code == 503

    # 2. Admin configures payment settings (non-admin blocked -> 403)
    assert client.get("/api/v1/admin/payment-settings").status_code == 403
    client.cookies.clear()
    _login(client, "admin_p8@example.com", "AdminPass12345")
    cfg = client.put(
        "/api/v1/admin/payment-settings",
        headers=_csrf(client),
        json={
            "is_enabled": True,
            "upi_id": "acadly-test@upi",
            "upi_display_name": "Acadly Test",
            "accepted_methods": ["UPI"],
            "instructions": "Include order number.",
        },
    )
    assert cfg.status_code == 200 and cfg.json()["is_configured"] is True

    # 3. Client submits manual payment with receipt proof -> SUBMITTED (NOT auto-approved)
    client.cookies.clear()
    _login(client, "c_p8@example.com", "ClientPass12345")
    pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
    sub1 = client.post(
        f"/api/v1/client/orders/{order_id}/payments",
        headers=_csrf(client),
        data={"payment_method": "UPI", "transaction_reference": "UTR000001"},
        files={"proof": ("receipt.pdf", io.BytesIO(pdf), "application/pdf")},
    )
    assert sub1.status_code == 201, sub1.text
    p1_id = sub1.json()["id"]
    assert sub1.json()["status"] == "SUBMITTED"
    assert sub1.json()["has_proof"] is True
    assert "proof_storage_key" not in sub1.json()

    # Duplicate active submission rejected (409)
    dup = client.post(
        f"/api/v1/client/orders/{order_id}/payments",
        headers=_csrf(client),
        data={"payment_method": "UPI", "transaction_reference": "UTR000002"},
    )
    assert dup.status_code == 409

    # Vendor cannot start work while SUBMITTED, and cannot download client proof (404)
    client.cookies.clear()
    _login(client, "v_p8@example.com", "WriterPass12345")
    assert (
        client.post(
            f"/api/v1/vendor/orders/{order_id}/start",
            headers=_csrf(client),
            json={},
        ).status_code
        == 409
    )
    assert client.get(f"/api/v1/payments/{p1_id}/proof").status_code == 404

    # Cross-user client cannot access payment or proof (404)
    client.cookies.clear()
    _login(client, "other_p8@example.com", "ClientPass12345")
    assert client.get(f"/api/v1/client/payments/{p1_id}").status_code == 404
    assert client.get(f"/api/v1/payments/{p1_id}/proof").status_code == 404

    # 4. Admin rejects with mandatory reason -> client resubmits new attempt -> admin approves
    client.cookies.clear()
    _login(client, "admin_p8@example.com", "AdminPass12345")
    assert client.get(f"/api/v1/payments/{p1_id}/proof").status_code == 200
    rej_bad = client.post(
        f"/api/v1/admin/payments/{p1_id}/reject",
        headers=_csrf(client),
        json={"reason": "no"},
    )
    assert rej_bad.status_code == 422
    rej_ok = client.post(
        f"/api/v1/admin/payments/{p1_id}/reject",
        headers=_csrf(client),
        json={"reason": "UTR not found in bank statement."},
    )
    assert rej_ok.status_code == 200 and rej_ok.json()["status"] == "REJECTED"

    # Client resubmits with new reference
    client.cookies.clear()
    _login(client, "c_p8@example.com", "ClientPass12345")
    sub2 = client.post(
        f"/api/v1/client/orders/{order_id}/payments",
        headers=_csrf(client),
        data={"payment_method": "UPI", "transaction_reference": "UTR000009"},
    )
    assert sub2.status_code == 201
    p2_id = sub2.json()["id"]

    # Admin marks under review, approves, and duplicate approve fails (409)
    client.cookies.clear()
    _login(client, "admin_p8@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/payments/{p2_id}/mark-under-review", headers=_csrf(client)
        ).status_code
        == 200
    )
    app_ok = client.post(
        f"/api/v1/admin/payments/{p2_id}/approve",
        headers=_csrf(client),
        json={"notes": "Confirmed INR 500 received."},
    )
    assert app_ok.status_code == 200 and app_ok.json()["status"] == "SUCCEEDED"
    assert (
        client.post(
            f"/api/v1/admin/payments/{p2_id}/approve",
            headers=_csrf(client),
            json={},
        ).status_code
        == 409
    )

    # Order now allows vendor to start work
    client.cookies.clear()
    _login(client, "v_p8@example.com", "WriterPass12345")
    st = client.post(
        f"/api/v1/vendor/orders/{order_id}/start",
        headers=_csrf(client),
        json={"reason": "Payment verified"},
    )
    assert st.status_code == 200 and st.json()["status"] == "IN_PROGRESS"


def test_indore_service_area_validation_and_nearby_discovery(
    p8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p8_env
    _seed_core(session_local)

    # Valid Indore address -> eligible
    ok = client.post(
        "/api/v1/service-areas/validate",
        json={"city": "Indore", "state": "Madhya Pradesh", "pin_code": "452010"},
    )
    assert ok.status_code == 200 and ok.json()["eligible"] is True

    # Out-of-area address (Bhopal) -> NOT eligible
    bad_city = client.post(
        "/api/v1/service-areas/validate",
        json={"city": "Bhopal", "state": "Madhya Pradesh", "pin_code": "462001"},
    )
    assert bad_city.status_code == 200 and bad_city.json()["eligible"] is False

    # Invalid PIN format -> NOT eligible
    bad_pin = client.post(
        "/api/v1/service-areas/validate",
        json={"city": "Indore", "state": "Madhya Pradesh", "pin_code": "45A01"},
    )
    assert bad_pin.status_code == 422

    # Add an outside-Indore writer (Bhopal) and verify NEVER returned in nearby search
    with session_local() as db:
        u_b = User(
            email="bhopal_w@example.com",
            full_name="Bhopal Writer",
            password_hash=hash_password("WriterPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add(u_b)
        db.flush()
        db.add(UserRole(user_id=u_b.id, role=RoleName.VENDOR.value))
        db.add(
            VendorProfile(
                user_id=u_b.id,
                display_name="Bhopal Writer",
                headline="Outside Indore",
                is_available=True,
                is_publicly_visible=True,
                status=VendorProfileStatus.VERIFIED.value,
                service_city="Bhopal",
                service_latitude=23.2599,
                service_longitude=77.4126,
            )
        )
        db.commit()

    # Nearby search from central Indore (22.7196, 75.8577) returns Indore writer with distance
    near = client.get("/api/v1/writers/nearby?lat=22.7196&lng=75.8577")
    assert near.status_code == 200, near.text
    items = near.json()["items"]
    names = [i["display_name"] for i in items]
    assert "Indore Writer" in names
    assert "Bhopal Writer" not in names
    assert items[0]["approx_distance_km"] == pytest.approx(
        haversine_km(22.7196, 75.8577, 22.7533, 75.8937), abs=0.1
    )
    # Precise coordinates NEVER exposed in public nearby response
    assert "service_latitude" not in items[0]
    assert "service_longitude" not in items[0]

    # Manual area fallback works without GPS coordinates
    manual = client.get("/api/v1/writers/nearby?area=Vijay%20Nagar&pin_code=452010")
    assert manual.status_code == 200
    assert len(manual.json()["items"]) == 1

    # Admin service-area audit check + unauthorized block
    assert client.get("/api/v1/admin/service-areas").status_code == 401
    _login(client, "admin_p8@example.com", "AdminPass12345")
    areas = client.get("/api/v1/admin/service-areas").json()
    assert len(areas) == 1 and areas[0]["city"] == "Indore"
    _ = uuid.uuid4()


def test_payment_method_validation_real_area_exception_and_gps_boundary(
    p8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p8_env
    order_id, _ = _seed_core(session_local)

    # 1. Method-specific payment settings validation
    _login(client, "admin_p8@example.com", "AdminPass12345")

    # Invalid UPI ID rejected
    bad_upi = client.put(
        "/api/v1/admin/payment-settings",
        headers=_csrf(client),
        json={
            "is_enabled": True,
            "upi_id": "not-a-valid-upi",
            "accepted_methods": ["UPI"],
        },
    )
    assert bad_upi.status_code == 422

    # Incomplete bank transfer details rejected
    bad_bank = client.put(
        "/api/v1/admin/payment-settings",
        headers=_csrf(client),
        json={
            "is_enabled": True,
            "bank_account_holder": "Acadly",
            "bank_name": "Test Bank",
            "accepted_methods": ["BANK_TRANSFER"],
        },
    )
    assert bad_bank.status_code == 422

    # CASH without explicit instructions rejected
    bad_cash = client.put(
        "/api/v1/admin/payment-settings",
        headers=_csrf(client),
        json={
            "is_enabled": True,
            "accepted_methods": ["CASH"],
            "instructions": "short",
        },
    )
    assert bad_cash.status_code == 422

    # 2. Actual persisted per-order service-area exception (not just audit log)
    before = client.post(
        "/api/v1/service-areas/validate",
        json={
            "order_id": order_id,
            "city": "Bhopal",
            "state": "Madhya Pradesh",
            "pin_code": "462001",
        },
    )
    assert before.status_code == 200 and before.json()["eligible"] is False

    # Non-admin blocked from creating exception
    client.cookies.clear()
    _login(client, "c_p8@example.com", "ClientPass12345")
    assert (
        client.post(
            f"/api/v1/admin/orders/{order_id}/service-area-exception",
            headers=_csrf(client),
            json={"reason": "Trying as non-admin"},
        ).status_code
        == 403
    )

    # Admin approves exception for this specific order
    client.cookies.clear()
    _login(client, "admin_p8@example.com", "AdminPass12345")
    exc = client.post(
        f"/api/v1/admin/orders/{order_id}/service-area-exception",
        headers=_csrf(client),
        json={"reason": "Approved special courier delivery outside Indore."},
    )
    assert exc.status_code == 200
    assert exc.json()["service_area_exception_approved"] is True

    # Order WITH exception now validates eligible=True, exception_applied=True
    after = client.post(
        "/api/v1/service-areas/validate",
        json={
            "order_id": order_id,
            "city": "Bhopal",
            "state": "Madhya Pradesh",
            "pin_code": "462001",
        },
    )
    assert after.status_code == 200
    assert after.json()["eligible"] is True
    assert after.json()["exception_applied"] is True

    # Global / other orders remain strictly restricted to Indore
    global_check = client.post(
        "/api/v1/service-areas/validate",
        json={"city": "Bhopal", "state": "Madhya Pradesh", "pin_code": "462001"},
    )
    assert global_check.status_code == 200 and global_check.json()["eligible"] is False

    # 3. GPS boundary enforcement & invalid ranges
    outside = client.get("/api/v1/writers/nearby?lat=23.2599&lng=77.4126")
    assert outside.status_code == 200
    assert outside.json()["within_service_area"] is False
    assert outside.json()["items"] == []

    invalid_lat = client.get("/api/v1/writers/nearby?lat=999&lng=75.8577")
    assert invalid_lat.status_code == 422

    single_coord = client.get("/api/v1/writers/nearby?lat=22.7196")
    assert single_coord.status_code == 422

    # Exception check via /service-areas/validate requires auth & ownership (no oracle leak)
    client.cookies.clear()
    unauth_exc = client.post(
        "/api/v1/service-areas/validate",
        json={
            "order_id": order_id,
            "city": "Bhopal",
            "state": "Madhya Pradesh",
            "pin_code": "462001",
        },
    )
    assert unauth_exc.status_code == 401

    _login(client, "other_p8@example.com", "ClientPass12345")
    cross_exc = client.post(
        "/api/v1/service-areas/validate",
        json={
            "order_id": order_id,
            "city": "Bhopal",
            "state": "Madhya Pradesh",
            "pin_code": "462001",
        },
    )
    assert cross_exc.status_code == 404

    client.cookies.clear()
    _login(client, "admin_p8@example.com", "AdminPass12345")

    # 4. Duplicate tx reference, non-admin approve block, and no downgrade after SUCCEEDED
    ok_cfg = client.put(
        "/api/v1/admin/payment-settings",
        headers=_csrf(client),
        json={
            "is_enabled": True,
            "upi_id": "acadly@okbank",
            "accepted_methods": ["UPI"],
        },
    )
    assert ok_cfg.status_code == 200

    client.cookies.clear()
    _login(client, "c_p8@example.com", "ClientPass12345")
    p1 = client.post(
        f"/api/v1/client/orders/{order_id}/payments",
        headers=_csrf(client),
        data={"payment_method": "UPI", "transaction_reference": "UTR_LOCK_001"},
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]

    # Client cannot approve own payment (403)
    assert (
        client.post(
            f"/api/v1/admin/payments/{p1_id}/approve",
            headers=_csrf(client),
            json={},
        ).status_code
        == 403
    )

    # Admin approves -> rejecting after SUCCEEDED must fail (409)
    client.cookies.clear()
    _login(client, "admin_p8@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/payments/{p1_id}/approve",
            headers=_csrf(client),
            json={"notes": "Verified"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/admin/payments/{p1_id}/reject",
            headers=_csrf(client),
            json={"reason": "Attempted downgrade after approval"},
        ).status_code
        == 409
    )
