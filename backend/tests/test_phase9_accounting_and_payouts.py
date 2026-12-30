"""Phase 9 tests: Double-entry accounting, vendor payouts, manual refunds & RBAC."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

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
from app.models.accounting import (
    FinancialAuditEvent,
    JournalEntry,
    LedgerAccount,
    LedgerDirection,
    LedgerLine,
)
from app.models.auth import RoleName, User, UserRole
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
from app.models.profile import VendorProfile, VendorProfileStatus
from app.services.accounting import (
    get_account_balance,
    post_payment_verified_entry,
    recover_writer_receivable,
    writer_payable_code,
    writer_receivable_code,
)
from app.services.orders import transition_order_status


@pytest.fixture()
def p9_env(
    tmp_path: Path,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Phase 9 Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
        payment_require_before_work=True,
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


def _seed_order_and_users(
    session_local: sessionmaker[Session],
    *,
    agreed_amount: Decimal = Decimal("1000.00"),
    commission_amount: Decimal = Decimal("100.00"),
    writer_earnings: Decimal = Decimal("900.00"),
) -> dict[str, str]:
    with session_local() as db:
        c = User(
            email="client_p9@example.com",
            full_name="Client P9",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        c2 = User(
            email="client2_p9@example.com",
            full_name="Other Client P9",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v = User(
            email="vendor_p9@example.com",
            full_name="Vendor P9",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v2 = User(
            email="vendor2_p9@example.com",
            full_name="Other Vendor P9",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        a = User(
            email="admin_p9@example.com",
            full_name="Admin P9",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([c, c2, v, v2, a])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=c.id, role=RoleName.CLIENT.value),
                UserRole(user_id=c2.id, role=RoleName.CLIENT.value),
                UserRole(user_id=v.id, role=RoleName.VENDOR.value),
                UserRole(user_id=v2.id, role=RoleName.VENDOR.value),
                UserRole(user_id=a.id, role=RoleName.ADMIN.value),
            ]
        )
        vp = VendorProfile(
            user_id=v.id,
            display_name="Writer Alpha",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        vp2 = VendorProfile(
            user_id=v2.id,
            display_name="Writer Beta",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        db.add_all([vp, vp2])
        db.flush()

        cat = ServiceCategory(
            slug="typing-p9",
            name="Digital Typing P9",
            default_pricing_model=PricingModel.PER_PAGE.value,
            allowed_pricing_models=[PricingModel.PER_PAGE.value],
            pricing_unit="PAGE",
            is_active=True,
        )
        db.add(cat)
        db.flush()

        policy = PlatformPricingPolicy(
            policy_scope=PolicyScope.WRITER_QUOTATION.value,
            currency="INR",
            min_price=Decimal("50.00"),
            max_price=Decimal("100000.00"),
            commission_rate_pct=Decimal("10.00"),
            max_urgency_surcharge_pct=Decimal("50.00"),
            max_complexity_surcharge_pct=Decimal("50.00"),
            max_discount_pct=Decimal("20.00"),
            enabled_pricing_models=[PricingModel.PER_PAGE.value],
            default_quote_validity_hours=48,
            is_active=True,
        )
        db.add(policy)
        db.flush()

        qr = QuotationRequest(
            client_user_id=c.id,
            vendor_profile_id=vp.id,
            service_category_id=cat.id,
            title="Finance Test Assignment",
            work_mode="DIGITAL",
            complexity_level="BASIC",
            deadline_at=datetime.now(UTC) + timedelta(days=5),
            status=QuotationRequestStatus.ACCEPTED.value,
            service_address="123 MG Road",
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
            pricing_model=PricingModel.PER_PAGE.value,
            currency="INR",
            base_amount=agreed_amount,
            quantity_amount=Decimal("0.00"),
            complexity_charge=Decimal("0.00"),
            urgency_charge=Decimal("0.00"),
            additional_charge=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            subtotal_amount=agreed_amount,
            platform_commission_rate_pct=Decimal("10.00"),
            platform_commission_amount=commission_amount,
            writer_expected_earnings=writer_earnings,
            client_total_payable=agreed_amount,
            pricing_snapshot={"commission_rate_pct": "10.00"},
            valid_until=datetime.now(UTC) + timedelta(days=2),
            status=QuotationStatus.ACCEPTED.value,
        )
        db.add(q)
        db.flush()

        order = Order(
            order_number=f"AW-P9-{uuid.uuid4().hex[:6].upper()}",
            quotation_request_id=qr.id,
            accepted_quotation_id=q.id,
            client_user_id=c.id,
            vendor_profile_id=vp.id,
            service_category_id=cat.id,
            title="Finance Test Assignment",
            work_mode="DIGITAL",
            requirements_snapshot={"notes": "test"},
            pricing_snapshot={"commission_rate_pct": "10.00"},
            currency="INR",
            agreed_amount=agreed_amount,
            platform_commission_amount=commission_amount,
            writer_expected_earnings=writer_earnings,
            status=OrderStatus.CONFIRMED.value,
            payment_status="PENDING",
            agreed_deadline_at=datetime.now(UTC) + timedelta(days=5),
            service_address="123 MG Road",
            service_city="Indore",
            service_state="Madhya Pradesh",
            service_pin_code="452001",
        )
        db.add(order)
        db.flush()

        payment = ManualPayment(
            order_id=order.id,
            client_user_id=c.id,
            payment_method=ManualPaymentMethod.UPI.value,
            amount=agreed_amount,
            currency="INR",
            transaction_reference="CLIENTUTR900001",
            status=ManualPaymentStatus.SUBMITTED.value,
            submitted_at=datetime.now(UTC),
        )
        db.add(payment)
        db.commit()
        return {
            "client_id": str(c.id),
            "vendor_profile_id": str(vp.id),
            "vendor2_profile_id": str(vp2.id),
            "admin_id": str(a.id),
            "order_id": str(order.id),
            "payment_id": str(payment.id),
        }


def _assert_global_ledger_balanced(session_local: sessionmaker[Session]) -> None:
    with session_local() as db:
        dr = db.scalar(
            select(func.coalesce(func.sum(LedgerLine.amount), 0)).where(
                LedgerLine.direction == LedgerDirection.DEBIT.value
            )
        )
        cr = db.scalar(
            select(func.coalesce(func.sum(LedgerLine.amount), 0)).where(
                LedgerLine.direction == LedgerDirection.CREDIT.value
            )
        )
        assert Decimal(str(dr)) == Decimal(str(cr))


def test_full_accounting_lifecycle_payout_and_refund(
    p9_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p9_env
    ids = _seed_order_and_users(session_local)

    # 1. Admin verifies manual payment -> posts DR PLATFORM_CASH / CR CLIENT_FUNDS_HELD
    _login(client, "admin_p9@example.com", "AdminPass12345")
    res = client.post(
        f"/api/v1/admin/payments/{ids['payment_id']}/approve",
        json={"note": "Confirmed in bank statement"},
        headers=_csrf(client),
    )
    assert res.status_code == 200, res.text

    # Re-posting payment verified entry must be idempotent
    with session_local() as db:
        order = db.get(Order, uuid.UUID(ids["order_id"]))
        payment = db.get(ManualPayment, uuid.UUID(ids["payment_id"]))
        admin_id = uuid.UUID(ids["admin_id"])
        assert order is not None and payment is not None
        e1 = post_payment_verified_entry(db, payment=payment, order=order, admin_user_id=admin_id)
        e2 = post_payment_verified_entry(db, payment=payment, order=order, admin_user_id=admin_id)
        assert e1.id == e2.id
        db.commit()

    # 2. Policy rate changes to 25% later -> order completion MUST still use 10% snapshot!
    with session_local() as db:
        pol = db.scalar(select(PlatformPricingPolicy))
        assert pol is not None
        pol.commission_rate_pct = Decimal("25.00")
        order = db.get(Order, uuid.UUID(ids["order_id"]))
        assert order is not None
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.IN_PROGRESS.value,
            actor_user_id=uuid.UUID(ids["admin_id"]),
            actor_role="ADMIN",
            reason="Start work",
        )
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.SUBMITTED.value,
            actor_user_id=uuid.UUID(ids["admin_id"]),
            actor_role="ADMIN",
            reason="Work submitted",
        )
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.COMPLETED.value,
            actor_user_id=uuid.UUID(ids["admin_id"]),
            actor_role="ADMIN",
            reason="Delivery confirmed",
        )
        db.commit()

    # Admin finance summary confirms 100.00 commission & 900.00 writer payable
    s_res = client.get("/api/v1/admin/finance/summary")
    assert s_res.status_code == 200, s_res.text
    summary = s_res.json()
    assert summary["ledger_balanced"] is True
    assert Decimal(summary["total_verified_revenue"]) == Decimal("1000.00")
    assert Decimal(summary["platform_commission_revenue"]) == Decimal("100.00")
    assert Decimal(summary["writer_payable_balance"]) == Decimal("900.00")
    assert Decimal(summary["client_funds_held"]) == Decimal("0.00")

    # 3. Admin records manual payout of 600.00 -> remaining available 300.00
    po_res = client.post(
        "/api/v1/admin/finance/payouts",
        json={
            "vendor_profile_id": ids["vendor_profile_id"],
            "order_id": ids["order_id"],
            "amount": "600.00",
            "payment_method": "UPI",
            "transaction_reference": "PAYOUTUTR0001",
            "notes": "First partial payout",
        },
        headers=_csrf(client),
    )
    assert po_res.status_code == 201, po_res.text

    # Duplicate UTR rejected (409)
    dup_res = client.post(
        "/api/v1/admin/finance/payouts",
        json={
            "vendor_profile_id": ids["vendor_profile_id"],
            "amount": "100.00",
            "payment_method": "UPI",
            "transaction_reference": "PAYOUTUTR0001",
        },
        headers=_csrf(client),
    )
    assert dup_res.status_code == 409

    # Over-payout > 300.00 rejected (409)
    over_res = client.post(
        "/api/v1/admin/finance/payouts",
        json={
            "vendor_profile_id": ids["vendor_profile_id"],
            "amount": "350.00",
            "payment_method": "UPI",
            "transaction_reference": "PAYOUTUTR0002",
        },
        headers=_csrf(client),
    )
    assert over_res.status_code == 409

    # 4. Client requests partial refund of 200.00 & excess refund rejected (422)
    _login(client, "client_p9@example.com", "ClientPass12345")
    excess_ref = client.post(
        f"/api/v1/client/orders/{ids['order_id']}/refunds",
        json={
            "order_id": ids["order_id"],
            "payment_id": ids["payment_id"],
            "amount": "1000.01",
            "payment_method": "UPI",
            "reason": "Exceeds payment amount",
        },
        headers=_csrf(client),
    )
    assert excess_ref.status_code == 422

    ref_res = client.post(
        f"/api/v1/client/orders/{ids['order_id']}/refunds",
        json={
            "order_id": ids["order_id"],
            "payment_id": ids["payment_id"],
            "amount": "200.00",
            "payment_method": "UPI",
            "reason": "Partial scope reduction",
            "destination_type": "UPI",
            "destination_upi_id": "clientname@okaxis",
            "destination_ownership_confirmed": True,
        },
        headers=_csrf(client),
    )
    assert ref_res.status_code == 201, ref_res.text
    ref_body = ref_res.json()
    refund_id = ref_body["id"]
    # Response MUST mask sensitive UPI ID and never return raw value
    assert ref_body["destination_upi_masked"] == "cl***@okaxis"
    assert "clientname@okaxis" not in ref_res.text

    # Admin must verify destination before approval; direct approve/mark-paid rejected (409)
    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{refund_id}/approve",
            json={"review_reason": "Trying before verification"},
            headers=_csrf(client),
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{refund_id}/mark-paid",
            json={"transaction_reference": "EARLYUTR0001"},
            headers=_csrf(client),
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{refund_id}/verify-destination",
            json={"verification_note": "Confirmed against client payment source"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    # Direct mark-paid still rejected BEFORE approval (409)
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{refund_id}/mark-paid",
            json={"transaction_reference": "PREAPPROVEUTR01"},
            headers=_csrf(client),
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{refund_id}/approve",
            json={"review_reason": "Valid partial reduction"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    paid_ref = client.post(
        f"/api/v1/admin/finance/refunds/{refund_id}/mark-paid",
        json={"transaction_reference": "REFUNDUTR0001", "review_reason": "Transferred manually"},
        headers=_csrf(client),
    )
    assert paid_ref.status_code == 200, paid_ref.text
    assert paid_ref.json()["status"] == "PAID"

    # Commission reversed by 20.00 (10% of 200.00) -> 80.00 remaining
    # Writer payable reversed by 180.00 (90% of 200.00) -> 300.00 - 180.00 = 120.00
    s2 = client.get("/api/v1/admin/finance/summary").json()
    assert s2["ledger_balanced"] is True
    assert Decimal(s2["platform_commission_revenue"]) == Decimal("80.00")
    assert Decimal(s2["writer_payable_balance"]) == Decimal("120.00")
    assert Decimal(s2["total_refunds_paid"]) == Decimal("200.00")
    assert Decimal(s2["total_writer_payouts"]) == Decimal("600.00")

    # Audit events & ledger entries exist
    with session_local() as db:
        assert db.scalar(select(func.count(JournalEntry.id))) == 4
        assert db.scalar(select(func.count(FinancialAuditEvent.id))) >= 4

    _assert_global_ledger_balanced(session_local)


def test_phase9_rbac_and_isolation(
    p9_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p9_env
    ids = _seed_order_and_users(session_local)

    # Client blocked from admin finance & vendor earnings
    _login(client, "client_p9@example.com", "ClientPass12345")
    assert client.get("/api/v1/admin/finance/summary").status_code == 403
    assert client.get("/api/v1/admin/finance/ledger").status_code == 403
    assert client.get("/api/v1/vendor/earnings").status_code == 403

    # Other client cannot view client1's refund history (404)
    _login(client, "client2_p9@example.com", "ClientPass12345")
    assert client.get(f"/api/v1/client/orders/{ids['order_id']}/refunds").status_code == 404

    # Vendor can view own earnings & update own payout account, blocked from admin finance
    _login(client, "vendor_p9@example.com", "VendorPass12345")
    assert client.get("/api/v1/admin/finance/summary").status_code == 403
    assert (
        client.post(
            "/api/v1/admin/finance/payouts",
            json={
                "vendor_profile_id": ids["vendor_profile_id"],
                "amount": "10.00",
                "payment_method": "UPI",
                "transaction_reference": "HACKUTR0001",
            },
            headers=_csrf(client),
        ).status_code
        == 403
    )
    up_res = client.put(
        "/api/v1/vendor/payout-account",
        json={"preferred_method": "UPI", "upi_id": "alpha@upi"},
        headers=_csrf(client),
    )
    assert up_res.status_code == 200, up_res.text
    earn = client.get("/api/v1/vendor/earnings").json()
    assert earn["payout_account"]["upi_id"] == "alpha@upi"

    # Other vendor sees zero / no payout account from vendor1
    _login(client, "vendor2_p9@example.com", "VendorPass12345")
    earn2 = client.get("/api/v1/vendor/earnings").json()
    assert earn2["payout_account"] is None
    assert earn2["payouts"] == []


def _create_paid_completed_order(
    session_local: sessionmaker[Session],
    *,
    client_id: str,
    vendor_profile_id: str,
    admin_id: str,
    amount: Decimal = Decimal("1000.00"),
    commission: Decimal = Decimal("100.00"),
    writer_net: Decimal = Decimal("900.00"),
) -> tuple[str, str]:
    with session_local() as db:
        cat = db.scalar(select(ServiceCategory))
        assert cat is not None
        qr = QuotationRequest(
            client_user_id=uuid.UUID(client_id),
            vendor_profile_id=uuid.UUID(vendor_profile_id),
            service_category_id=cat.id,
            title="Follow-up Order",
            work_mode="DIGITAL",
            complexity_level="BASIC",
            deadline_at=datetime.now(UTC) + timedelta(days=5),
            status=QuotationRequestStatus.ACCEPTED.value,
            service_address="123 MG Road",
            service_city="Indore",
            service_state="Madhya Pradesh",
            service_pin_code="452001",
        )
        db.add(qr)
        db.flush()
        q = Quotation(
            quotation_request_id=qr.id,
            vendor_profile_id=uuid.UUID(vendor_profile_id),
            version_number=1,
            pricing_model=PricingModel.PER_PAGE.value,
            currency="INR",
            base_amount=amount,
            quantity_amount=Decimal("0.00"),
            complexity_charge=Decimal("0.00"),
            urgency_charge=Decimal("0.00"),
            additional_charge=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            subtotal_amount=amount,
            platform_commission_rate_pct=Decimal("10.00"),
            platform_commission_amount=commission,
            writer_expected_earnings=writer_net,
            client_total_payable=amount,
            pricing_snapshot={"commission_rate_pct": "10.00"},
            valid_until=datetime.now(UTC) + timedelta(days=2),
            status=QuotationStatus.ACCEPTED.value,
        )
        db.add(q)
        db.flush()
        order = Order(
            order_number=f"AW-P9-{uuid.uuid4().hex[:6].upper()}",
            quotation_request_id=qr.id,
            accepted_quotation_id=q.id,
            client_user_id=uuid.UUID(client_id),
            vendor_profile_id=uuid.UUID(vendor_profile_id),
            service_category_id=cat.id,
            title="Follow-up Order",
            work_mode="DIGITAL",
            requirements_snapshot={"notes": "recovery test"},
            pricing_snapshot={"commission_rate_pct": "10.00"},
            currency="INR",
            agreed_amount=amount,
            platform_commission_amount=commission,
            writer_expected_earnings=writer_net,
            status=OrderStatus.CONFIRMED.value,
            payment_status="SUCCEEDED",
            agreed_deadline_at=datetime.now(UTC) + timedelta(days=5),
            service_address="123 MG Road",
            service_city="Indore",
            service_state="Madhya Pradesh",
            service_pin_code="452001",
        )
        db.add(order)
        db.flush()
        payment = ManualPayment(
            order_id=order.id,
            client_user_id=uuid.UUID(client_id),
            payment_method=ManualPaymentMethod.UPI.value,
            amount=amount,
            currency="INR",
            transaction_reference=f"FUTUTR{uuid.uuid4().hex[:8].upper()}",
            status=ManualPaymentStatus.SUCCEEDED.value,
            submitted_at=datetime.now(UTC),
        )
        db.add(payment)
        db.flush()
        post_payment_verified_entry(
            db, payment=payment, order=order, admin_user_id=uuid.UUID(admin_id)
        )
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.IN_PROGRESS.value,
            actor_user_id=uuid.UUID(admin_id),
            actor_role="ADMIN",
            reason="Start",
        )
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.SUBMITTED.value,
            actor_user_id=uuid.UUID(admin_id),
            actor_role="ADMIN",
            reason="Submit",
        )
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.COMPLETED.value,
            actor_user_id=uuid.UUID(admin_id),
            actor_role="ADMIN",
            reason="Complete",
        )
        db.commit()
        return str(order.id), str(payment.id)


def _issue_verified_paid_refund(
    client: TestClient,
    *,
    order_id: str,
    payment_id: str,
    amount: str,
    utr: str,
    destination_type: str = "UPI",
    upi_id: str = "refunduser@okhdfcbank",
) -> str:
    _login(client, "client_p9@example.com", "ClientPass12345")
    body = {
        "order_id": order_id,
        "payment_id": payment_id,
        "amount": amount,
        "payment_method": "UPI",
        "reason": "Post-payout refund test",
        "destination_type": destination_type,
        "destination_upi_id": upi_id if destination_type == "UPI" else None,
        "destination_ownership_confirmed": True,
    }
    res = client.post(
        f"/api/v1/client/orders/{order_id}/refunds", json=body, headers=_csrf(client)
    )
    assert res.status_code == 201, res.text
    rid = res.json()["id"]
    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid}/verify-destination",
            json={"verification_note": "Verified destination ownership"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid}/approve",
            json={"review_reason": "Approved"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    paid = client.post(
        f"/api/v1/admin/finance/refunds/{rid}/mark-paid",
        json={"transaction_reference": utr},
        headers=_csrf(client),
    )
    assert paid.status_code == 200, paid.text
    return rid


def test_writer_receivable_recovery_after_full_payout(
    p9_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p9_env
    ids = _seed_order_and_users(session_local)

    # Approve payment & complete Order 1 -> writer payable = 900.00
    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/payments/{ids['payment_id']}/approve",
            json={"note": "Verified"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    with session_local() as db:
        order = db.get(Order, uuid.UUID(ids["order_id"]))
        assert order is not None
        for st in [
            OrderStatus.IN_PROGRESS.value,
            OrderStatus.SUBMITTED.value,
            OrderStatus.COMPLETED.value,
        ]:
            transition_order_status(
                db,
                order=order,
                new_status=st,
                actor_user_id=uuid.UUID(ids["admin_id"]),
                actor_role="ADMIN",
                reason="Lifecycle",
            )
        db.commit()

    # Fully pay writer 900.00
    assert (
        client.post(
            "/api/v1/admin/finance/payouts",
            json={
                "vendor_profile_id": ids["vendor_profile_id"],
                "order_id": ids["order_id"],
                "amount": "900.00",
                "payment_method": "UPI",
                "transaction_reference": "FULLPAYUTR0001",
            },
            headers=_csrf(client),
        ).status_code
        == 201
    )

    # Partial refund of 200.00 after full payout -> WRITER_PAYABLE stays 0, RECEIVABLE = 180.00
    _issue_verified_paid_refund(
        client,
        order_id=ids["order_id"],
        payment_id=ids["payment_id"],
        amount="200.00",
        utr="RECUTR00001",
    )

    with session_local() as db:
        pay_acct = db.scalar(
            select(LedgerAccount).where(
                LedgerAccount.code == writer_payable_code(uuid.UUID(ids["vendor_profile_id"]))
            )
        )
        rec_acct = db.scalar(
            select(LedgerAccount).where(
                LedgerAccount.code == writer_receivable_code(uuid.UUID(ids["vendor_profile_id"]))
            )
        )
        assert pay_acct is not None and rec_acct is not None
        assert get_account_balance(db, pay_acct) == Decimal("0.00")
        assert get_account_balance(db, rec_acct) == Decimal("180.00")

    # Writer earnings API transparently reports recoverable balance (no hidden negative!)
    _login(client, "vendor_p9@example.com", "VendorPass12345")
    earn = client.get("/api/v1/vendor/earnings").json()
    assert Decimal(earn["available_payout_balance"]) == Decimal("0.00")
    assert Decimal(earn["outstanding_recoverable_balance"]) == Decimal("180.00")
    assert Decimal(earn["total_earnings"]) == Decimal("720.00")
    assert len(earn["recovery_history"]) == 1

    # Duplicate refund UTR must be rejected (409)
    _login(client, "client_p9@example.com", "ClientPass12345")
    dup_ref_req = client.post(
        f"/api/v1/client/orders/{ids['order_id']}/refunds",
        json={
            "order_id": ids["order_id"],
            "payment_id": ids["payment_id"],
            "amount": "100.00",
            "payment_method": "UPI",
            "reason": "Second partial refund",
            "destination_type": "ORIGINAL_SOURCE",
            "destination_ownership_confirmed": True,
        },
        headers=_csrf(client),
    )
    assert dup_ref_req.status_code == 201
    rid2 = dup_ref_req.json()["id"]
    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid2}/verify-destination",
            json={"verification_note": "Verified"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid2}/approve",
            json={"review_reason": "Approved"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid2}/mark-paid",
            json={"transaction_reference": "RECUTR00001"},
            headers=_csrf(client),
        ).status_code
        == 409
    )

    # Complete Order 2 (900.00 writer earnings) -> auto-recovers 180.00 -> 720.00 available!
    o2_id, _ = _create_paid_completed_order(
        session_local,
        client_id=ids["client_id"],
        vendor_profile_id=ids["vendor_profile_id"],
        admin_id=ids["admin_id"],
    )

    # Calling recovery twice with same order_id is strictly idempotent
    with session_local() as db:
        e1 = recover_writer_receivable(
            db,
            vendor_profile_id=uuid.UUID(ids["vendor_profile_id"]),
            order_id=uuid.UUID(o2_id),
        )
        e2 = recover_writer_receivable(
            db,
            vendor_profile_id=uuid.UUID(ids["vendor_profile_id"]),
            order_id=uuid.UUID(o2_id),
        )
        assert e1 is not None and e2 is not None and e1.id == e2.id

    _login(client, "vendor_p9@example.com", "VendorPass12345")
    earn_after = client.get("/api/v1/vendor/earnings").json()
    assert Decimal(earn_after["outstanding_recoverable_balance"]) == Decimal("0.00")
    assert Decimal(earn_after["recovered_from_future_earnings"]) == Decimal("180.00")
    assert Decimal(earn_after["available_payout_balance"]) == Decimal("720.00")
    assert len(earn_after["recovery_history"]) == 2

    # Payout cannot exceed genuinely available 720.00 (409)
    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            "/api/v1/admin/finance/payouts",
            json={
                "vendor_profile_id": ids["vendor_profile_id"],
                "amount": "750.00",
                "payment_method": "UPI",
                "transaction_reference": "OVERAFTERREC01",
            },
            headers=_csrf(client),
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/admin/finance/payouts",
            json={
                "vendor_profile_id": ids["vendor_profile_id"],
                "amount": "720.00",
                "payment_method": "UPI",
                "transaction_reference": "EXACTAFTERREC1",
            },
            headers=_csrf(client),
        ).status_code
        == 201
    )

    _assert_global_ledger_balanced(session_local)


def test_refund_destination_ownership_privacy_and_full_refund_recovery(
    p9_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p9_env
    ids = _seed_order_and_users(session_local)

    # Approve, complete, fully pay writer 900.00
    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/payments/{ids['payment_id']}/approve",
            json={"note": "Verified"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    with session_local() as db:
        order = db.get(Order, uuid.UUID(ids["order_id"]))
        assert order is not None
        for st in [
            OrderStatus.IN_PROGRESS.value,
            OrderStatus.SUBMITTED.value,
            OrderStatus.COMPLETED.value,
        ]:
            transition_order_status(
                db,
                order=order,
                new_status=st,
                actor_user_id=uuid.UUID(ids["admin_id"]),
                actor_role="ADMIN",
                reason="Lifecycle",
            )
        db.commit()
    assert (
        client.post(
            "/api/v1/admin/finance/payouts",
            json={
                "vendor_profile_id": ids["vendor_profile_id"],
                "amount": "900.00",
                "payment_method": "UPI",
                "transaction_reference": "FULLPAYFORFULL",
            },
            headers=_csrf(client),
        ).status_code
        == 201
    )

    # Client MUST confirm ownership (422 if False)
    _login(client, "client_p9@example.com", "ClientPass12345")
    no_confirm = client.post(
        f"/api/v1/client/orders/{ids['order_id']}/refunds",
        json={
            "order_id": ids["order_id"],
            "payment_id": ids["payment_id"],
            "amount": "1000.00",
            "payment_method": "BANK_TRANSFER",
            "reason": "Full refund request",
            "destination_type": "BANK_TRANSFER",
            "destination_account_holder": "Client P9",
            "destination_bank_name": "HDFC Bank",
            "destination_account_number": "123456789012",
            "destination_ifsc_code": "HDFC0001234",
            "destination_ownership_confirmed": False,
        },
        headers=_csrf(client),
    )
    assert no_confirm.status_code == 422

    # Valid bank destination returns masked account number & IFSC
    ok_res = client.post(
        f"/api/v1/client/orders/{ids['order_id']}/refunds",
        json={
            "order_id": ids["order_id"],
            "payment_id": ids["payment_id"],
            "amount": "1000.00",
            "payment_method": "BANK_TRANSFER",
            "reason": "Full refund request",
            "destination_type": "BANK_TRANSFER",
            "destination_account_holder": "Client P9",
            "destination_bank_name": "HDFC Bank",
            "destination_account_number": "123456789012",
            "destination_ifsc_code": "HDFC0001234",
            "destination_ownership_confirmed": True,
        },
        headers=_csrf(client),
    )
    assert ok_res.status_code == 201, ok_res.text
    assert ok_res.json()["destination_account_number_masked"] == "********9012"
    assert ok_res.json()["destination_ifsc_masked"] == "HDFC*******"
    assert "123456789012" not in ok_res.text
    rid = ok_res.json()["id"]

    # Writer cannot access client refund destination or admin refunds (403)
    _login(client, "vendor_p9@example.com", "VendorPass12345")
    assert client.get(f"/api/v1/client/orders/{ids['order_id']}/refunds").status_code == 403
    assert client.get("/api/v1/admin/finance/refunds").status_code == 403

    # Verify, approve & mark full refund PAID -> WRITER_PAYABLE=0, WRITER_RECEIVABLE=900.00
    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid}/verify-destination",
            json={"verification_note": "Verified bank account belongs to client"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid}/approve",
            json={"review_reason": "Approved full refund"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{rid}/mark-paid",
            json={"transaction_reference": "FULLREFUTR0001"},
            headers=_csrf(client),
        ).status_code
        == 200
    )

    summary = client.get("/api/v1/admin/finance/summary").json()
    assert summary["ledger_balanced"] is True
    assert Decimal(summary["writer_payable_balance"]) == Decimal("0.00")
    assert Decimal(summary["writer_receivable_balance"]) == Decimal("900.00")
    assert Decimal(summary["platform_commission_revenue"]) == Decimal("0.00")
    _assert_global_ledger_balanced(session_local)


def test_partial_unpaid_earnings_split_between_payable_and_receivable(
    p9_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p9_env
    ids = _seed_order_and_users(session_local)

    _login(client, "admin_p9@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/payments/{ids['payment_id']}/approve",
            json={"note": "Verified"},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    with session_local() as db:
        order = db.get(Order, uuid.UUID(ids["order_id"]))
        assert order is not None
        for st in [
            OrderStatus.IN_PROGRESS.value,
            OrderStatus.SUBMITTED.value,
            OrderStatus.COMPLETED.value,
        ]:
            transition_order_status(
                db,
                order=order,
                new_status=st,
                actor_user_id=uuid.UUID(ids["admin_id"]),
                actor_role="ADMIN",
                reason="Lifecycle",
            )
        db.commit()

    # Partially pay writer 600.00 (300.00 remains unpaid in WRITER_PAYABLE)
    assert (
        client.post(
            "/api/v1/admin/finance/payouts",
            json={
                "vendor_profile_id": ids["vendor_profile_id"],
                "amount": "600.00",
                "payment_method": "UPI",
                "transaction_reference": "PARTIALPAYSPLIT",
            },
            headers=_csrf(client),
        ).status_code
        == 201
    )

    # Refund 500.00 -> commission reversal 50.00, writer share 450.00
    # Splits cleanly: DR WRITER_PAYABLE 300.00 (to 0.00) + DR WRITER_RECEIVABLE 150.00
    _issue_verified_paid_refund(
        client,
        order_id=ids["order_id"],
        payment_id=ids["payment_id"],
        amount="500.00",
        utr="SPLITREFUTR001",
    )

    summary = client.get("/api/v1/admin/finance/summary").json()
    assert summary["ledger_balanced"] is True
    assert Decimal(summary["writer_payable_balance"]) == Decimal("0.00")
    assert Decimal(summary["writer_receivable_balance"]) == Decimal("150.00")
    assert Decimal(summary["platform_commission_revenue"]) == Decimal("50.00")
    assert len(summary["writer_receivables"]) == 1
    assert Decimal(summary["writer_receivables"][0]["recoverable_balance"]) == Decimal("150.00")
    _assert_global_ledger_balanced(session_local)
