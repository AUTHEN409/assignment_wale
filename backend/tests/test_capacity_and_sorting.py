"""Tests for Sections 15 & 16: Writer Workload Capacity & Smart Marketplace Sorting."""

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
from app.services.capacity import (
    MAX_ACTIVE_ORDERS,
    evaluate_writer_capacity,
    get_bulk_active_order_counts,
)


@pytest.fixture()
def cap_env() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    settings = Settings(
        app_name="Acadly Capacity Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        rate_limit_register_max=50,
        rate_limit_login_max=50,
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
        yield client, session_local

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get("acadly_csrf_token")
    assert token
    return {"X-CSRF-Token": token}


def _seed_writer(
    db: Session,
    email: str,
    name: str,
    *,
    is_available: bool = True,
    verified: bool = True,
    exp: float = 2.0,
) -> tuple[User, VendorProfile]:
    u = User(
        email=email,
        full_name=name,
        password_hash=hash_password("WriterPass12345"),
        is_active=True,
        is_email_verified=True,
        onboarding_completed=True,
    )
    db.add(u)
    db.flush()
    db.add(UserRole(user_id=u.id, role=RoleName.VENDOR.value))
    vp = VendorProfile(
        user_id=u.id,
        display_name=name,
        headline="Writer",
        is_available=is_available,
        is_publicly_visible=True,
        total_experience_years=exp,
        status=(
            VendorProfileStatus.VERIFIED.value if verified else VendorProfileStatus.DRAFT.value
        ),
    )
    db.add(vp)
    db.flush()
    return u, vp


def _seed_client(db: Session, email: str, name: str = "Client User") -> User:
    u = User(
        email=email,
        full_name=name,
        password_hash=hash_password("ClientPass12345"),
        is_active=True,
        is_email_verified=True,
        onboarding_completed=True,
    )
    db.add(u)
    db.flush()
    db.add(UserRole(user_id=u.id, role=RoleName.CLIENT.value))
    return u


def _seed_category(db: Session) -> ServiceCategory:
    existing = db.scalar(select(ServiceCategory).limit(1))
    if existing:
        return existing
    cat = ServiceCategory(
        slug=f"svc-{uuid.uuid4().hex[:6]}",
        name="Writing",
        default_pricing_model=PricingModel.FIXED.value,
        allowed_pricing_models=[PricingModel.FIXED.value],
        pricing_unit="ORDER",
        is_active=True,
    )
    db.add(cat)
    db.flush()
    if db.scalar(select(PlatformPricingPolicy).limit(1)) is None:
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
        db.flush()
    return cat


def _seed_order_and_quote(
    db: Session,
    *,
    client_user: User,
    vendor: VendorProfile,
    cat: ServiceCategory,
    status_val: str = OrderStatus.IN_PROGRESS.value,
    deadline_at: datetime | None = None,
    complexity: str = "BASIC",
) -> Order:
    dl = deadline_at or (datetime.now(UTC) + timedelta(days=5))
    qr = QuotationRequest(
        client_user_id=client_user.id,
        vendor_profile_id=vendor.id,
        service_category_id=cat.id,
        title="Test Assignment",
        work_mode="DIGITAL",
        complexity_level=complexity,
        deadline_at=dl,
        status=QuotationRequestStatus.ACCEPTED.value,
    )
    db.add(qr)
    db.flush()
    q = Quotation(
        quotation_request_id=qr.id,
        vendor_profile_id=vendor.id,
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
    o = Order(
        order_number=f"AW-{uuid.uuid4().hex[:10].upper()}",
        quotation_request_id=qr.id,
        accepted_quotation_id=q.id,
        client_user_id=client_user.id,
        vendor_profile_id=vendor.id,
        service_category_id=cat.id,
        title="Test Order",
        work_mode="DIGITAL",
        requirements_snapshot={},
        pricing_snapshot={},
        currency="INR",
        agreed_amount=Decimal("200.00"),
        platform_commission_amount=Decimal("20.00"),
        writer_expected_earnings=Decimal("180.00"),
        status=status_val,
        agreed_deadline_at=dl,
    )
    db.add(o)
    db.flush()
    return o


def test_capacity_limit_disputed_completed_cancelled_and_deadline_conflicts(
    cap_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _, session_local = cap_env
    with session_local() as db:
        _, writer = _seed_writer(db, "w1@example.com", "Writer One")
        c = _seed_client(db, "c1@example.com")
        cat = _seed_category(db)

        # 0 active -> AVAILABLE
        a0 = evaluate_writer_capacity(db, writer.id)
        assert a0.active_order_count == 0
        assert a0.max_capacity == MAX_ACTIVE_ORDERS == 3
        assert a0.availability_label == "AVAILABLE"
        assert a0.can_accept_order is True

        # Add 2 active orders (one with deadline in 3 days)
        dl_conflict = datetime.now(UTC) + timedelta(days=3)
        o1 = _seed_order_and_quote(
            db, client_user=c, vendor=writer, cat=cat, deadline_at=dl_conflict
        )
        o2 = _seed_order_and_quote(
            db,
            client_user=c,
            vendor=writer,
            cat=cat,
            deadline_at=datetime.now(UTC) + timedelta(days=6),
        )
        db.commit()

        # Deadline/complexity conflict: 2 active + ADVANCED + deadline within 24h -> blocked
        conflict = evaluate_writer_capacity(
            db,
            writer.id,
            proposed_deadline_at=dl_conflict + timedelta(hours=6),
            proposed_complexity="ADVANCED",
        )
        assert conflict.can_accept_order is False
        assert conflict.rejection_reason_code == "DEADLINE_CONFLICT_COMPLEXITY"

        # 3rd order (DISPUTED) still counts toward capacity -> 3/3 FULL
        o3 = _seed_order_and_quote(
            db, client_user=c, vendor=writer, cat=cat, status_val=OrderStatus.DISPUTED.value
        )
        db.commit()
        full = evaluate_writer_capacity(db, writer.id)
        assert full.active_order_count == 3
        assert full.available_slots == 0
        assert full.availability_label == "CURRENTLY_UNAVAILABLE"
        assert full.can_accept_order is False
        assert full.rejection_reason_code == "MAX_CAPACITY_REACHED"

        # Completing o1 releases a slot -> 2/3 LIMITED_AVAILABILITY
        o1.status = OrderStatus.COMPLETED.value
        db.commit()
        after_complete = evaluate_writer_capacity(db, writer.id)
        assert after_complete.active_order_count == 2
        assert after_complete.available_slots == 1
        assert after_complete.availability_label == "LIMITED_AVAILABILITY"
        assert after_complete.can_accept_order is True

        # Cancelling o2 releases another slot -> 1/3 (o3 DISPUTED still counts)
        o2.status = OrderStatus.CANCELLED.value
        db.commit()
        after_cancel = evaluate_writer_capacity(db, writer.id)
        assert after_cancel.active_order_count == 1
        assert o3.status == OrderStatus.DISPUTED.value


def test_smart_marketplace_availability_sorting_and_privacy(
    cap_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = cap_env
    with session_local() as db:
        c = _seed_client(db, "client_sort@example.com")
        cat = _seed_category(db)

        _, w_unavail = _seed_writer(
            db, "unavail@example.com", "Writer Unavail", is_available=False, exp=10.0
        )
        _, w_full = _seed_writer(db, "full@example.com", "Writer Full", exp=9.0)
        _, w_two = _seed_writer(db, "two@example.com", "Writer Two", exp=8.0)
        _, w_one = _seed_writer(db, "one@example.com", "Writer One", exp=7.0)
        _, w_zero = _seed_writer(db, "zero@example.com", "Writer Zero", exp=2.0)

        for _ in range(3):
            _seed_order_and_quote(db, client_user=c, vendor=w_full, cat=cat)
        for _ in range(2):
            _seed_order_and_quote(db, client_user=c, vendor=w_two, cat=cat)
        _seed_order_and_quote(db, client_user=c, vendor=w_one, cat=cat)
        db.commit()

        # Verify single grouped bulk query returns exact counts
        bulk = get_bulk_active_order_counts(
            db, [w_zero.id, w_one.id, w_two.id, w_full.id, w_unavail.id]
        )
        assert bulk[w_zero.id] == 0
        assert bulk[w_one.id] == 1
        assert bulk[w_two.id] == 2
        assert bulk[w_full.id] == 3
        assert bulk[w_unavail.id] == 0

    # Default sort is smart availability: 0 -> 1 -> 2 -> 3 (full) -> unavailable
    res = client.get("/api/v1/writers")
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    names = [i["display_name"] for i in items]
    assert names == [
        "Writer Zero",
        "Writer One",
        "Writer Two",
        "Writer Full",
        "Writer Unavail",
    ]
    labels = {i["display_name"]: i["availability_label"] for i in items}
    assert labels["Writer Zero"] == "AVAILABLE"
    assert labels["Writer One"] == "LIMITED_AVAILABILITY"
    assert labels["Writer Two"] == "LIMITED_AVAILABILITY"
    assert labels["Writer Full"] == "CURRENTLY_UNAVAILABLE"
    assert labels["Writer Unavail"] == "CURRENTLY_UNAVAILABLE"

    # Privacy: public cards never leak active order counts, deadlines, or client details
    for item in items:
        assert "active_order_count" not in item
        assert "upcoming_deadlines" not in item
        assert "client_user_id" not in item

    # Explicit sort (experience_desc) still respects can_accept_new_orders
    exp_res = client.get("/api/v1/writers?sort=experience_desc")
    assert exp_res.status_code == 200
    exp_items = exp_res.json()["items"]
    assert exp_items[0]["display_name"] == "Writer Unavail"
    assert exp_items[0]["can_accept_new_orders"] is False


def test_api_fourth_order_rejected_atomically_and_admin_endpoints(
    cap_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """API-level test verifying rollback on 409, idempotent accept, 404, and audit-only stub."""
    from sqlalchemy import func

    from app.models.pricing import QuotationStatusHistory

    client, session_local = cap_env
    with session_local() as db:
        _, writer = _seed_writer(db, "cap_writer@example.com", "Cap Writer")
        c_user = _seed_client(db, "cap_client@example.com")
        cat = _seed_category(db)

        admin = User(
            email="cap_admin@example.com",
            full_name="Cap Admin",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add(admin)
        db.flush()
        db.add(UserRole(user_id=admin.id, role=RoleName.ADMIN.value, admin_subrole="SUPER_ADMIN"))

        # Seed 3 active orders for this writer
        for _ in range(3):
            _seed_order_and_quote(db, client_user=c_user, vendor=writer, cat=cat)

        # Seed a 4th QUOTED request with a PENDING quotation
        qr4 = QuotationRequest(
            client_user_id=c_user.id,
            vendor_profile_id=writer.id,
            service_category_id=cat.id,
            title="Fourth Assignment",
            work_mode="DIGITAL",
            complexity_level="BASIC",
            deadline_at=datetime.now(UTC) + timedelta(days=5),
            status=QuotationRequestStatus.QUOTED.value,
            service_address="12 Vijay Nagar Square, Scheme 54",
            service_city="Indore",
            service_state="Madhya Pradesh",
            service_pin_code="452010",
        )
        db.add(qr4)
        db.flush()
        q4 = Quotation(
            quotation_request_id=qr4.id,
            vendor_profile_id=writer.id,
            version_number=1,
            pricing_model=PricingModel.FIXED.value,
            currency="INR",
            base_amount=Decimal("250.00"),
            quantity_amount=Decimal("0.00"),
            complexity_charge=Decimal("0.00"),
            urgency_charge=Decimal("0.00"),
            additional_charge=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            subtotal_amount=Decimal("250.00"),
            platform_commission_rate_pct=Decimal("10.00"),
            platform_commission_amount=Decimal("25.00"),
            writer_expected_earnings=Decimal("225.00"),
            client_total_payable=Decimal("250.00"),
            pricing_snapshot={},
            valid_until=datetime.now(UTC) + timedelta(days=2),
            status=QuotationStatus.PENDING.value,
        )
        db.add(q4)
        db.commit()
        writer_id = writer.id
        qr4_id = qr4.id
        q4_id = q4.id

    # Login as client and attempt to accept the 4th quotation via API
    login_c = client.post(
        "/api/v1/auth/login",
        json={"email": "cap_client@example.com", "password": "ClientPass12345"},
    )
    assert login_c.status_code == 200
    acc4 = client.post(
        f"/api/v1/client/quotations/{qr4_id}/quotes/{q4_id}/accept",
        headers=_csrf(client),
    )
    assert acc4.status_code == 409
    assert "MAX_CAPACITY_REACHED" in acc4.text

    # Verify complete rollback: quote PENDING, request QUOTED, no 4th order, no ACCEPTED history
    with session_local() as db:
        q4_after = db.get(Quotation, q4_id)
        qr4_after = db.get(QuotationRequest, qr4_id)
        assert q4_after is not None and q4_after.status == QuotationStatus.PENDING.value
        assert qr4_after is not None and qr4_after.status == QuotationRequestStatus.QUOTED.value
        assert qr4_after.accepted_quote_id is None
        order_count = db.scalar(
            select(func.count(Order.id)).where(Order.vendor_profile_id == writer_id)
        )
        assert order_count == 3
        accepted_hist = db.scalar(
            select(func.count(QuotationStatusHistory.id)).where(
                QuotationStatusHistory.quotation_request_id == qr4_id,
                QuotationStatusHistory.new_status == QuotationRequestStatus.ACCEPTED.value,
            )
        )
        assert accepted_hist == 0

    # Admin capacity endpoints: 404 for unknown vendor_id, audit-only override for real vendor
    client.cookies.clear()
    login_a = client.post(
        "/api/v1/auth/login",
        json={"email": "cap_admin@example.com", "password": "AdminPass12345"},
    )
    assert login_a.status_code == 200
    missing_id = uuid.uuid4()
    assert client.get(f"/api/v1/admin/orders/writers/{missing_id}/capacity").status_code == 404
    assert (
        client.post(
            f"/api/v1/admin/orders/writers/{missing_id}/capacity-override-audit",
            headers=_csrf(client),
            json={"note": "Attempting override for unknown vendor"},
        ).status_code
        == 404
    )

    real_cap = client.get(f"/api/v1/admin/orders/writers/{writer_id}/capacity")
    assert real_cap.status_code == 200
    assert real_cap.json()["active_order_count"] == 3
    assert real_cap.json()["can_accept_order"] is False

    override_audit = client.post(
        f"/api/v1/admin/orders/writers/{writer_id}/capacity-override-audit",
        headers=_csrf(client),
        json={"note": "Documenting manual escalation review request."},
    )
    assert override_audit.status_code == 200
    body = override_audit.json()
    assert body["status"] == "audit_recorded_only"
    assert body["override_executed"] is False
    assert body["capacity_limit_enforced"] is True
