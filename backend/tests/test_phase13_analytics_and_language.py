"""Phase 13 tests: Role-based analytics, CSV/XLSX/PDF exports & Hindi/English writer matching."""

from __future__ import annotations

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
from app.models.accounting import (
    AccountType,
    JournalEntry,
    LedgerAccount,
    LedgerDirection,
    LedgerLine,
    ManualRefund,
    PayoutStatus,
    RefundStatus,
    VendorPayout,
)
from app.models.auth import RoleName, User, UserRole
from app.models.location import ServiceArea
from app.models.manual_payment import ManualPayment, ManualPaymentMethod, ManualPaymentStatus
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
from app.models.profile import (
    LanguageProficiency,
    VendorLanguage,
    VendorProfile,
    VendorProfileStatus,
)
from app.services.accounting import post_order_completed_entry, post_payment_verified_entry
from app.services.language_matching import (
    ensure_vendor_language_eligibility,
    is_vendor_eligible_for_language,
)


@pytest.fixture()
def p13_env(
    tmp_path: Path,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Phase 13 Test",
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


def _seed_p13(session_local: sessionmaker[Session]) -> dict[str, str]:
    with session_local() as db:
        admin = User(
            email="admin_p13@example.com",
            full_name="Admin P13",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        c1 = User(
            email="c1_p13@example.com",
            full_name="Client One",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        c2 = User(
            email="c2_p13@example.com",
            full_name="Client Two",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        vh = User(
            email="vh_p13@example.com",
            full_name="Hindi Writer",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        ve = User(
            email="ve_p13@example.com",
            full_name="English Writer",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        vb = User(
            email="vb_p13@example.com",
            full_name="Bilingual Writer",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        vn = User(
            email="vn_p13@example.com",
            full_name="NoLang Writer",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([admin, c1, c2, vh, ve, vb, vn])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value),
                UserRole(user_id=c1.id, role=RoleName.CLIENT.value),
                UserRole(user_id=c2.id, role=RoleName.CLIENT.value),
                UserRole(user_id=vh.id, role=RoleName.VENDOR.value),
                UserRole(user_id=ve.id, role=RoleName.VENDOR.value),
                UserRole(user_id=vb.id, role=RoleName.VENDOR.value),
                UserRole(user_id=vn.id, role=RoleName.VENDOR.value),
            ]
        )

        vp_h = VendorProfile(
            user_id=vh.id,
            display_name="Writer Hindi",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        vp_e = VendorProfile(
            user_id=ve.id,
            display_name="Writer English",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        vp_b = VendorProfile(
            user_id=vb.id,
            display_name="Writer Bilingual",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        vp_n = VendorProfile(
            user_id=vn.id,
            display_name="Writer Unconfigured",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        area = ServiceArea(
            name="Indore Central",
            city="Indore",
            state="Madhya Pradesh",
            pin_codes=["452001"],
            is_active=True,
        )
        cat = ServiceCategory(
            slug="typing-p13",
            name="Academic Typing",
            default_pricing_model=PricingModel.PER_PAGE.value,
            allowed_pricing_models=[PricingModel.PER_PAGE.value, PricingModel.FIXED.value],
            pricing_unit="PAGE",
            is_active=True,
        )
        policy = PlatformPricingPolicy(
            policy_scope=PolicyScope.WRITER_QUOTATION.value,
            currency="INR",
            min_price=Decimal("50.00"),
            max_price=Decimal("100000.00"),
            commission_rate_pct=Decimal("10.00"),
            max_urgency_surcharge_pct=Decimal("50.00"),
            max_complexity_surcharge_pct=Decimal("50.00"),
            max_discount_pct=Decimal("20.00"),
            enabled_pricing_models=[PricingModel.PER_PAGE.value, PricingModel.FIXED.value],
            default_quote_validity_hours=48,
            is_active=True,
        )
        db.add_all([vp_h, vp_e, vp_b, vp_n, area, cat, policy])
        db.flush()

        db.add_all(
            [
                VendorLanguage(
                    vendor_profile_id=vp_h.id,
                    language="Hindi",
                    proficiency=LanguageProficiency.NATIVE.value,
                ),
                VendorLanguage(
                    vendor_profile_id=vp_e.id,
                    language="English",
                    proficiency=LanguageProficiency.FLUENT.value,
                ),
                VendorLanguage(
                    vendor_profile_id=vp_b.id,
                    language="Hindi",
                    proficiency=LanguageProficiency.FLUENT.value,
                ),
                VendorLanguage(
                    vendor_profile_id=vp_b.id,
                    language="English",
                    proficiency=LanguageProficiency.FLUENT.value,
                ),
            ]
        )

        # Completed HINDI order for c1 + vp_h (GTV 1000, commission 100, writer net 900)
        qr = QuotationRequest(
            client_user_id=c1.id,
            vendor_profile_id=vp_h.id,
            service_category_id=cat.id,
            writing_language="HINDI",
            title="Hindi Essay",
            work_mode="DIGITAL",
            complexity_level="BASIC",
            deadline_at=datetime.now(UTC) + timedelta(days=5),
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
            vendor_profile_id=vp_h.id,
            version_number=1,
            pricing_model=PricingModel.FIXED.value,
            currency="INR",
            base_amount=Decimal("1000.00"),
            quantity_amount=Decimal("0.00"),
            complexity_charge=Decimal("0.00"),
            urgency_charge=Decimal("0.00"),
            additional_charge=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            subtotal_amount=Decimal("1000.00"),
            platform_commission_rate_pct=Decimal("10.00"),
            platform_commission_amount=Decimal("100.00"),
            writer_expected_earnings=Decimal("900.00"),
            client_total_payable=Decimal("1000.00"),
            pricing_snapshot={},
            valid_until=datetime.now(UTC) + timedelta(days=2),
            status=QuotationStatus.ACCEPTED.value,
        )
        db.add(q)
        db.flush()
        order = Order(
            order_number="AW-P13-0001",
            quotation_request_id=qr.id,
            accepted_quotation_id=q.id,
            client_user_id=c1.id,
            vendor_profile_id=vp_h.id,
            service_category_id=cat.id,
            writing_language="HINDI",
            title="Hindi Essay",
            work_mode="DIGITAL",
            requirements_snapshot={},
            pricing_snapshot={},
            currency="INR",
            agreed_amount=Decimal("1000.00"),
            platform_commission_amount=Decimal("100.00"),
            writer_expected_earnings=Decimal("900.00"),
            status=OrderStatus.COMPLETED.value,
            payment_status="SUCCEEDED",
            agreed_deadline_at=datetime.now(UTC) + timedelta(days=5),
        )
        db.add(order)
        db.flush()
        pay = ManualPayment(
            order_id=order.id,
            client_user_id=c1.id,
            payment_method=ManualPaymentMethod.UPI.value,
            amount=Decimal("1000.00"),
            currency="INR",
            transaction_reference="P13UTR00001",
            status=ManualPaymentStatus.SUCCEEDED.value,
            submitted_at=datetime.now(UTC),
        )
        db.add(pay)
        db.flush()
        post_payment_verified_entry(db, payment=pay, order=order, admin_user_id=admin.id)
        post_order_completed_entry(db, order=order, actor_user_id=admin.id)
        db.commit()
        return {
            "vp_h": str(vp_h.id),
            "vp_e": str(vp_e.id),
            "vp_b": str(vp_b.id),
            "vp_n": str(vp_n.id),
            "cat": str(cat.id),
        }


def test_language_matching_eligibility_matrix(
    p13_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p13_env
    ids = _seed_p13(session_local)

    with session_local() as db:
        vh = uuid.UUID(ids["vp_h"])
        ve = uuid.UUID(ids["vp_e"])
        vb = uuid.UUID(ids["vp_b"])
        vn = uuid.UUID(ids["vp_n"])

        # Hindi assignment
        assert is_vendor_eligible_for_language(db, vendor_profile_id=vh, writing_language="HINDI")
        assert not is_vendor_eligible_for_language(
            db, vendor_profile_id=ve, writing_language="HINDI"
        )
        assert is_vendor_eligible_for_language(db, vendor_profile_id=vb, writing_language="HINDI")
        assert not is_vendor_eligible_for_language(
            db, vendor_profile_id=vn, writing_language="HINDI"
        )

        # English assignment
        assert not is_vendor_eligible_for_language(
            db, vendor_profile_id=vh, writing_language="ENGLISH"
        )
        assert is_vendor_eligible_for_language(
            db, vendor_profile_id=ve, writing_language="ENGLISH"
        )
        assert is_vendor_eligible_for_language(
            db, vendor_profile_id=vb, writing_language="ENGLISH"
        )

        # Legacy NULL writing_language preserved
        assert is_vendor_eligible_for_language(db, vendor_profile_id=vn, writing_language=None)

        # ensure_vendor_language_eligibility rejects ineligible with 409
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            ensure_vendor_language_eligibility(
                db, vendor_profile_id=ve, writing_language="HINDI"
            )
        assert exc.value.status_code == 409

    # API enforcement on quotation request creation
    _login(client, "c1_p13@example.com", "ClientPass12345")
    base_payload = {
        "vendor_id": ids["vp_e"],
        "service_category_id": ids["cat"],
        "title": "Hindi Quote Request",
        "work_mode": "DIGITAL",
        "complexity_level": "BASIC",
        "deadline_at": (datetime.now(UTC) + timedelta(days=4)).isoformat(),
        "writing_language": "HINDI",
        "service_address": "10 MG Road",
        "service_city": "Indore",
        "service_state": "Madhya Pradesh",
        "service_pin_code": "452001",
    }
    # English writer rejected for Hindi request (409)
    res_eng = client.post(
        "/api/v1/client/quotations", json=base_payload, headers=_csrf(client)
    )
    assert res_eng.status_code == 409
    # Invalid language rejected (422)
    bad = {**base_payload, "writing_language": "KLINGON"}
    assert (
        client.post("/api/v1/client/quotations", json=bad, headers=_csrf(client)).status_code == 422
    )
    # Missing writing_language rejected (422)
    missing_lang = {k: v for k, v in base_payload.items() if k != "writing_language"}
    assert (
        client.post(
            "/api/v1/client/quotations", json=missing_lang, headers=_csrf(client)
        ).status_code
        == 422
    )
    # Null writing_language rejected (422)
    null_lang = {**base_payload, "writing_language": None}
    assert (
        client.post("/api/v1/client/quotations", json=null_lang, headers=_csrf(client)).status_code
        == 422
    )
    # Bilingual writer accepted (201) & writing_language persisted
    ok = {**base_payload, "vendor_id": ids["vp_b"]}
    res = client.post("/api/v1/client/quotations", json=ok, headers=_csrf(client))
    assert res.status_code == 201, res.text
    assert res.json()["writing_language"] == "HINDI"


def test_role_analytics_isolation_and_exports(
    p13_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p13_env
    _seed_p13(session_local)

    # Admin analytics distinguishes GTV (1000) vs commission revenue (100)
    _login(client, "admin_p13@example.com", "AdminPass12345")
    fin = client.get("/api/v1/analytics/admin/finance").json()
    assert Decimal(fin["gross_transaction_value"]) == Decimal("1000.00")
    assert Decimal(fin["platform_commission_earned"]) == Decimal("100.00")
    assert Decimal(fin["vendor_gross_earnings"]) == Decimal("900.00")

    lang = client.get("/api/v1/analytics/admin/languages").json()
    assert lang["assignments_by_language"][0] == {"language": "HINDI", "count": 1}

    # New admin sub-endpoints
    admin_clients = client.get("/api/v1/analytics/admin/clients")
    assert admin_clients.status_code == 200
    assert admin_clients.json()["total_clients"] == 2
    admin_vendors = client.get("/api/v1/analytics/admin/vendors")
    assert admin_vendors.status_code == 200
    assert admin_vendors.json()["total_vendors"] == 4

    # Admin exports: CSV, XLSX (PK zip), PDF (%PDF-1.4)
    csv_res = client.get("/api/v1/analytics/reports/export?report_type=orders&format=csv")
    assert csv_res.status_code == 200 and b"AW-P13-0001" in csv_res.content
    xlsx_res = client.get("/api/v1/analytics/reports/export?report_type=finance&format=xlsx")
    assert xlsx_res.status_code == 200 and xlsx_res.content.startswith(b"PK")
    pdf_res = client.get("/api/v1/analytics/reports/export?report_type=languages&format=pdf")
    assert pdf_res.status_code == 200 and pdf_res.content.startswith(b"%PDF-1.4")

    # Client isolation: c1 sees 1000 spending; c2 sees 0; both blocked from admin (403)
    _login(client, "c1_p13@example.com", "ClientPass12345")
    assert client.get("/api/v1/analytics/admin/overview").status_code == 403
    assert client.get("/api/v1/analytics/admin/clients").status_code == 403
    assert client.get("/api/v1/analytics/admin/vendors").status_code == 403
    assert client.get("/api/v1/analytics/vendor/orders").status_code == 403
    c1_spend = client.get("/api/v1/analytics/client/overview").json()["total_spending"]
    assert Decimal(c1_spend) == Decimal("1000.00")
    c1_orders_sub = client.get("/api/v1/analytics/client/orders")
    assert c1_orders_sub.status_code == 200
    assert "by_language" in c1_orders_sub.json()
    c1_spend_sub = client.get("/api/v1/analytics/client/spending")
    assert c1_spend_sub.status_code == 200
    assert Decimal(c1_spend_sub.json()["total_spending"]) == Decimal("1000.00")

    _login(client, "c2_p13@example.com", "ClientPass12345")
    c2_spend = client.get("/api/v1/analytics/client/overview").json()["total_spending"]
    assert Decimal(c2_spend) == Decimal("0.00")

    # Vendor isolation: vh sees 900 net earnings; ve sees 0; both blocked from admin (403)
    _login(client, "vh_p13@example.com", "VendorPass12345")
    assert client.get("/api/v1/analytics/admin/finance").status_code == 403
    assert client.get("/api/v1/analytics/client/spending").status_code == 403
    vh_net = client.get("/api/v1/analytics/vendor/overview").json()["net_earnings"]
    assert Decimal(vh_net) == Decimal("900.00")
    vh_orders_sub = client.get("/api/v1/analytics/vendor/orders")
    assert vh_orders_sub.status_code == 200
    assert "by_language_completed" in vh_orders_sub.json()
    vh_earnings_sub = client.get("/api/v1/analytics/vendor/earnings")
    assert vh_earnings_sub.status_code == 200
    assert Decimal(vh_earnings_sub.json()["net_earnings"]) == Decimal("900.00")
    vh_perf_sub = client.get("/api/v1/analytics/vendor/performance")
    assert vh_perf_sub.status_code == 200
    assert "completion_rate_pct" in vh_perf_sub.json()

    _login(client, "ve_p13@example.com", "VendorPass12345")
    ve_net = client.get("/api/v1/analytics/vendor/overview").json()["net_earnings"]
    assert Decimal(ve_net) == Decimal("0.00")


def test_financial_analytics_date_filtering_commission_and_payout_accuracy(
    p13_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Verify date-filtered commission, pending vs paid payouts, and consistent date ranges."""
    client, session_local = p13_env
    ids = _seed_p13(session_local)

    t_in_1 = datetime(2026, 5, 10, 12, 0, tzinfo=UTC)
    t_in_2 = datetime(2026, 5, 20, 12, 0, tzinfo=UTC)
    t_out_old = datetime(2026, 3, 15, 12, 0, tzinfo=UTC)
    win_start = "2026-05-01T00:00:00Z"
    win_end = "2026-05-31T23:59:59Z"

    with session_local() as db:
        from sqlalchemy import select as sa_select

        c1 = db.scalar(sa_select(User).where(User.email == "c1_p13@example.com"))
        order = db.scalar(sa_select(Order).where(Order.order_number == "AW-P13-0001"))
        pay_ok = db.scalar(
            sa_select(ManualPayment).where(ManualPayment.transaction_reference == "P13UTR00001")
        )
        comm_acct = db.scalar(
            sa_select(LedgerAccount).where(LedgerAccount.code == "PLATFORM_COMMISSION_REVENUE")
        )
        cash_acct = db.scalar(
            sa_select(LedgerAccount).where(LedgerAccount.code == "PLATFORM_CASH")
        )
        assert c1 and order and pay_ok and comm_acct and cash_acct

        # Two separate commission journal entries: one inside May 2026, one outside (March 2026).
        # Posted immutably with explicit created_at (never updated after posting).
        je_old = JournalEntry(
            entry_type="TEST_COMMISSION_OLD",
            idempotency_key="p13-fin-je-old",
            order_id=order.id,
            description="Commission in March 2026",
            created_at=t_out_old,
        )
        je_may = JournalEntry(
            entry_type="TEST_COMMISSION_MAY",
            idempotency_key="p13-fin-je-may",
            order_id=order.id,
            description="Commission in May 2026",
            created_at=t_in_1,
        )
        db.add_all([je_old, je_may])
        db.flush()
        db.add_all(
            [
                LedgerLine(
                    journal_entry_id=je_old.id,
                    account_id=cash_acct.id,
                    direction=LedgerDirection.DEBIT.value,
                    amount=Decimal("25.50"),
                    currency="INR",
                    created_at=t_out_old,
                ),
                LedgerLine(
                    journal_entry_id=je_old.id,
                    account_id=comm_acct.id,
                    direction=LedgerDirection.CREDIT.value,
                    amount=Decimal("25.50"),
                    currency="INR",
                    created_at=t_out_old,
                ),
                LedgerLine(
                    journal_entry_id=je_may.id,
                    account_id=cash_acct.id,
                    direction=LedgerDirection.DEBIT.value,
                    amount=Decimal("42.75"),
                    currency="INR",
                    created_at=t_in_1,
                ),
                LedgerLine(
                    journal_entry_id=je_may.id,
                    account_id=comm_acct.id,
                    direction=LedgerDirection.CREDIT.value,
                    amount=Decimal("42.75"),
                    currency="INR",
                    created_at=t_in_1,
                ),
            ]
        )

        # Ensure WRITER_PAYABLE exists and verify pending vs completed payouts are distinct.
        vp_h_id = uuid.UUID(ids["vp_h"])
        p_paid_may = VendorPayout(
            vendor_profile_id=vp_h_id,
            order_id=order.id,
            amount=Decimal("300.00"),
            currency="INR",
            payment_method="UPI",
            transaction_reference="PAYOUT-MAY-PAID-1",
            status=PayoutStatus.PAID.value,
            created_at=t_in_1,
            paid_at=t_in_1,
        )
        p_paid_old = VendorPayout(
            vendor_profile_id=vp_h_id,
            order_id=order.id,
            amount=Decimal("150.00"),
            currency="INR",
            payment_method="UPI",
            transaction_reference="PAYOUT-MAR-PAID-1",
            status=PayoutStatus.PAID.value,
            created_at=t_out_old,
            paid_at=t_out_old,
        )
        p_pending_may = VendorPayout(
            vendor_profile_id=vp_h_id,
            order_id=order.id,
            amount=Decimal("120.25"),
            currency="INR",
            payment_method="UPI",
            transaction_reference="PAYOUT-MAY-PROC-1",
            status=PayoutStatus.PROCESSING.value,
            created_at=t_in_2,
        )
        p_eligible_old = VendorPayout(
            vendor_profile_id=vp_h_id,
            order_id=order.id,
            amount=Decimal("80.00"),
            currency="INR",
            payment_method="UPI",
            transaction_reference="PAYOUT-MAR-ELIG-1",
            status=PayoutStatus.ELIGIBLE.value,
            created_at=t_out_old,
        )
        db.add_all([p_paid_may, p_paid_old, p_pending_may, p_eligible_old])

        # Client pending payments & paid refunds: one inside May, one outside (March).
        db.add_all(
            [
                ManualPayment(
                    order_id=order.id,
                    client_user_id=c1.id,
                    payment_method=ManualPaymentMethod.UPI.value,
                    amount=Decimal("50.00"),
                    currency="INR",
                    transaction_reference="P13-PEND-MAY",
                    status=ManualPaymentStatus.PENDING.value,
                    created_at=t_in_1,
                ),
                ManualPayment(
                    order_id=order.id,
                    client_user_id=c1.id,
                    payment_method=ManualPaymentMethod.UPI.value,
                    amount=Decimal("60.00"),
                    currency="INR",
                    transaction_reference="P13-PEND-MAR",
                    status=ManualPaymentStatus.SUBMITTED.value,
                    created_at=t_out_old,
                ),
                ManualRefund(
                    order_id=order.id,
                    payment_id=pay_ok.id,
                    requested_by_user_id=c1.id,
                    amount=Decimal("75.50"),
                    currency="INR",
                    reason="May partial refund",
                    status=RefundStatus.PAID.value,
                    created_at=t_in_2,
                    paid_at=t_in_2,
                ),
                ManualRefund(
                    order_id=order.id,
                    payment_id=pay_ok.id,
                    requested_by_user_id=c1.id,
                    amount=Decimal("30.00"),
                    currency="INR",
                    reason="March partial refund",
                    status=RefundStatus.PAID.value,
                    created_at=t_out_old,
                    paid_at=t_out_old,
                ),
            ]
        )
        # Ensure we use AccountType symbol cleanly (already imported)
        assert comm_acct.account_type == AccountType.REVENUE.value
        db.commit()

    # Admin: date-filtered May 2026 vs lifetime totals
    _login(client, "admin_p13@example.com", "AdminPass12345")
    fin_may = client.get(
        f"/api/v1/analytics/admin/finance?start_date={win_start}&end_date={win_end}"
    )
    assert fin_may.status_code == 200, fin_may.text
    d_may = fin_may.json()
    assert Decimal(d_may["platform_commission_earned"]) == Decimal("42.75")
    assert Decimal(d_may["payouts_completed"]) == Decimal("300.00")
    assert Decimal(d_may["pending_payouts"]) == Decimal("120.25")
    assert Decimal(d_may["vendor_net_payable"]) == Decimal("900.00")
    assert Decimal(d_may["refunds_paid"]) == Decimal("75.50")
    # Only the May pending payment appears in payment_status_counts
    assert d_may["payment_status_counts"] == {"PENDING": 1}

    # Lifetime (no date range): 100.00 (seed) + 25.50 (Mar) + 42.75 (May) = 168.25
    fin_all = client.get("/api/v1/analytics/admin/finance").json()
    assert Decimal(fin_all["platform_commission_earned"]) == Decimal("168.25")
    assert Decimal(fin_all["payouts_completed"]) == Decimal("450.00")
    assert Decimal(fin_all["pending_payouts"]) == Decimal("200.25")
    assert Decimal(fin_all["vendor_net_payable"]) == Decimal("900.00")
    assert Decimal(fin_all["refunds_paid"]) == Decimal("105.50")
    assert fin_all["payment_status_counts"]["PENDING"] == 1
    assert fin_all["payment_status_counts"]["SUBMITTED"] == 1
    assert fin_all["payment_status_counts"]["SUCCEEDED"] == 1

    # Client: pending payments & refunds strictly respect date range
    _login(client, "c1_p13@example.com", "ClientPass12345")
    c_may = client.get(
        f"/api/v1/analytics/client/spending?start_date={win_start}&end_date={win_end}"
    ).json()
    assert c_may["pending_payments"] == 1
    assert Decimal(c_may["refunds_paid"]) == Decimal("75.50")
    c_all = client.get("/api/v1/analytics/client/spending").json()
    assert c_all["pending_payments"] == 2
    assert Decimal(c_all["refunds_paid"]) == Decimal("105.50")

    # Vendor: completed payouts strictly respect date range
    _login(client, "vh_p13@example.com", "VendorPass12345")
    v_may = client.get(
        f"/api/v1/analytics/vendor/earnings?start_date={win_start}&end_date={win_end}"
    ).json()
    assert Decimal(v_may["payouts_completed"]) == Decimal("300.00")
    v_all = client.get("/api/v1/analytics/vendor/earnings").json()
    assert Decimal(v_all["payouts_completed"]) == Decimal("450.00")
