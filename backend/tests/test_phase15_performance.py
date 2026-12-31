"""Phase 15 Task 6 repeatable query-count & pagination performance regression tests.

Avoids brittle wall-clock thresholds; verifies bounded O(1) SQL query counts and pagination caps.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.auth_crypto import hash_password
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.auth import RoleName, User, UserRole
from app.models.manual_payment import ManualPayment, ManualPaymentMethod, ManualPaymentStatus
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
from app.services.accounting import post_order_completed_entry, post_payment_verified_entry


def test_admin_finance_and_writers_have_bounded_o1_query_counts() -> None:
    """Confirm neither /writers nor /analytics/admin/finance scales queries with N writers."""
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    q_count = 0

    @event.listens_for(engine, "before_cursor_execute")
    def _count(*_args, **_kwargs) -> None:
        nonlocal q_count
        q_count += 1

    with session_local() as db:
        admin = User(
            email="perf_reg_admin@example.com",
            full_name="Admin",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        client_user = User(
            email="perf_reg_client@example.com",
            full_name="Client",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        cat = ServiceCategory(
            slug="perf-reg",
            name="Perf Reg",
            default_pricing_model=PricingModel.FIXED.value,
            allowed_pricing_models=[PricingModel.FIXED.value],
            pricing_unit="ORDER",
            is_active=True,
        )
        db.add_all([admin, client_user, cat])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value),
                UserRole(user_id=client_user.id, role=RoleName.CLIENT.value),
            ]
        )

        # Create 15 writers, each with its own WRITER_PAYABLE ledger account & completed order
        for i in range(15):
            vu = User(
                email=f"perf_reg_v{i}@example.com",
                full_name=f"Writer {i}",
                password_hash=hash_password("VendorPass12345"),
                is_active=True,
                is_email_verified=True,
                onboarding_completed=True,
            )
            db.add(vu)
            db.flush()
            db.add(UserRole(user_id=vu.id, role=RoleName.VENDOR.value))
            vp = VendorProfile(
                user_id=vu.id,
                display_name=f"Writer {i}",
                status=VendorProfileStatus.VERIFIED.value,
                is_publicly_visible=True,
                is_available=True,
            )
            db.add(vp)
            db.flush()
            qr = QuotationRequest(
                client_user_id=client_user.id,
                vendor_profile_id=vp.id,
                service_category_id=cat.id,
                writing_language="ENGLISH",
                title=f"O{i}",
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
                vendor_profile_id=vp.id,
                version_number=1,
                pricing_model=PricingModel.FIXED.value,
                currency="INR",
                base_amount=Decimal("200.00"),
                quantity_amount=Decimal("0.00"),
                complexity_charge=Decimal("0.00"),
                urgency_charge=Decimal("0.00"),
                additional_charge=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                subtotal_amount=Decimal("200.00"),
                platform_commission_rate_pct=Decimal("10.00"),
                platform_commission_amount=Decimal("20.00"),
                writer_expected_earnings=Decimal("180.00"),
                client_total_payable=Decimal("200.00"),
                pricing_snapshot={},
                valid_until=datetime.now(UTC) + timedelta(days=2),
                status=QuotationStatus.ACCEPTED.value,
            )
            db.add(q)
            db.flush()
            ord_row = Order(
                order_number=f"AW-PR-{i:04d}",
                quotation_request_id=qr.id,
                accepted_quotation_id=q.id,
                client_user_id=client_user.id,
                vendor_profile_id=vp.id,
                service_category_id=cat.id,
                writing_language="ENGLISH",
                title=f"O{i}",
                work_mode="DIGITAL",
                requirements_snapshot={},
                pricing_snapshot={},
                currency="INR",
                agreed_amount=Decimal("200.00"),
                platform_commission_amount=Decimal("20.00"),
                writer_expected_earnings=Decimal("180.00"),
                status=OrderStatus.COMPLETED.value,
                payment_status="SUCCEEDED",
                agreed_deadline_at=datetime.now(UTC) + timedelta(days=3),
            )
            db.add(ord_row)
            db.flush()
            pay = ManualPayment(
                order_id=ord_row.id,
                client_user_id=client_user.id,
                payment_method=ManualPaymentMethod.UPI.value,
                amount=Decimal("200.00"),
                currency="INR",
                transaction_reference=f"PRUTR{i:05d}",
                status=ManualPaymentStatus.SUCCEEDED.value,
                submitted_at=datetime.now(UTC),
            )
            db.add(pay)
            db.flush()
            post_payment_verified_entry(db, payment=pay, order=ord_row, admin_user_id=admin.id)
            post_order_completed_entry(db, order=ord_row, actor_user_id=admin.id)
        db.commit()

    settings = Settings(
        app_env="test",
        log_level="WARNING",
        jwt_secret_key=secrets.token_urlsafe(32),
        cookie_secure=False,
    )
    app = create_app(settings=settings)

    def _db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = _db

    with TestClient(app) as client:
        # /writers: bounded O(1) queries and strict page_size cap
        q_count = 0
        w_res = client.get("/api/v1/writers?page=1&page_size=20")
        assert w_res.status_code == 200
        assert q_count <= 12, f"Expected <=12 queries for /writers, got {q_count}"
        assert client.get("/api/v1/writers?page=1&page_size=200").status_code == 422

        # /analytics/admin/finance: bounded O(1) queries (previously 2*N + 14 = 44 for 15 writers!)
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "perf_reg_admin@example.com", "password": "AdminPass12345"},
            ).status_code
            == 200
        )
        q_count = 0
        fin_res = client.get("/api/v1/analytics/admin/finance")
        assert fin_res.status_code == 200
        assert Decimal(fin_res.json()["vendor_net_payable"]) == Decimal("2700.00")
        assert q_count <= 20, f"Expected <=20 queries for admin finance, got {q_count}"

    engine.dispose()
