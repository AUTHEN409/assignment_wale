"""Phase 10 tests: Notifications, email failure safety, writer-balances RBAC & rate limits."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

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
from app.models.notification import Notification, NotificationType
from app.models.profile import VendorProfile, VendorProfileStatus
from app.services.notifications import (
    create_notification,
    send_notification_email_safe,
)


@pytest.fixture()
def p10_env(
    tmp_path: Path,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="Acadly Phase 10 Test",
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


def _seed_users(session_local: sessionmaker[Session]) -> dict[str, str]:
    with session_local() as db:
        u1 = User(
            email="c1_p10@example.com",
            full_name="Client One",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        u2 = User(
            email="c2_p10@example.com",
            full_name="Client Two",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v = User(
            email="v_p10@example.com",
            full_name="Writer P10",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        a = User(
            email="a_p10@example.com",
            full_name="Admin P10",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([u1, u2, v, a])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=u1.id, role=RoleName.CLIENT.value),
                UserRole(user_id=u2.id, role=RoleName.CLIENT.value),
                UserRole(user_id=v.id, role=RoleName.VENDOR.value),
                UserRole(user_id=a.id, role=RoleName.ADMIN.value),
            ]
        )
        vp = VendorProfile(
            user_id=v.id,
            display_name="Writer Alpha P10",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        db.add(vp)
        db.commit()
        return {
            "u1": str(u1.id),
            "u2": str(u2.id),
            "v": str(v.id),
            "vp": str(vp.id),
            "a": str(a.id),
        }


def test_notifications_isolation_dedupe_rollback_and_mark_read(
    p10_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p10_env
    ids = _seed_users(session_local)

    # Deduplication & rollback safety
    with session_local() as db:
        n1 = create_notification(
            db,
            user_id=uuid.UUID(ids["u1"]),
            notification_type=NotificationType.ORDER_CONFIRMED,
            title="Order confirmed",
            body="Your order is ready.",
            link_url="/client/orders",
            dedupe_key="dedupe:test:1",
        )
        n2 = create_notification(
            db,
            user_id=uuid.UUID(ids["u1"]),
            notification_type=NotificationType.ORDER_CONFIRMED,
            title="Order confirmed",
            body="Duplicate should be ignored.",
            dedupe_key="dedupe:test:1",
        )
        assert n1.id == n2.id
        create_notification(
            db,
            user_id=uuid.UUID(ids["u1"]),
            notification_type=NotificationType.ORDER_STATUS_CHANGED,
            title="Second update",
            body="Status updated.",
        )
        db.commit()

        # Rolled-back notification MUST NOT persist
        create_notification(
            db,
            user_id=uuid.UUID(ids["u1"]),
            notification_type=NotificationType.ORDER_DISPUTED,
            title="Should roll back",
            body="Never committed.",
        )
        db.rollback()
        count = db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == uuid.UUID(ids["u1"])
            )
        )
        assert count == 2

    # Unread count & listing for owner
    _login(client, "c1_p10@example.com", "ClientPass12345")
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 2
    listing = client.get("/api/v1/notifications").json()
    assert listing["total"] == 2
    first_id = listing["items"][0]["id"]

    # Cross-user access returns 404 & sees 0 notifications
    _login(client, "c2_p10@example.com", "ClientPass12345")
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 0
    assert (
        client.post(f"/api/v1/notifications/{first_id}/read", headers=_csrf(client)).status_code
        == 404
    )

    # Mark read (idempotent) + read-all
    _login(client, "c1_p10@example.com", "ClientPass12345")
    r1 = client.post(f"/api/v1/notifications/{first_id}/read", headers=_csrf(client))
    r2 = client.post(f"/api/v1/notifications/{first_id}/read", headers=_csrf(client))
    assert r1.status_code == 200 and r1.json()["is_read"] is True
    assert r2.status_code == 200 and r2.json()["is_read"] is True
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 1

    ra = client.post("/api/v1/notifications/read-all", headers=_csrf(client))
    assert ra.status_code == 200
    assert ra.json()["marked_count"] == 1
    assert ra.json()["unread_count"] == 0


def test_email_failure_does_not_raise_or_break_transaction(
    p10_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _client, session_local = p10_env
    ids = _seed_users(session_local)
    with session_local() as db:
        with patch("app.services.notifications.EmailService.send_notification_email") as mock_send:
            mock_send.side_effect = RuntimeError("SMTP down")
            ok = send_notification_email_safe(
                db,
                user_id=uuid.UUID(ids["u1"]),
                subject="Test",
                body="Should not crash",
            )
            assert ok is False


def test_writer_balances_rbac_and_financial_rate_limits(
    p10_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p10_env
    ids = _seed_users(session_local)

    # Client & vendor blocked from writer-balances (403)
    _login(client, "c1_p10@example.com", "ClientPass12345")
    assert client.get("/api/v1/admin/finance/writer-balances").status_code == 403

    _login(client, "v_p10@example.com", "VendorPass12345")
    assert client.get("/api/v1/admin/finance/writer-balances").status_code == 403

    # Rate limit on upsert_vendor_payout_account (10 / 300s)
    rate_limiter.reset()
    statuses = []
    for _ in range(11):
        res = client.put(
            "/api/v1/vendor/payout-account",
            json={"preferred_method": "UPI", "upi_id": "writer@upi"},
            headers=_csrf(client),
        )
        statuses.append(res.status_code)
    assert statuses[-1] == 429

    # Admin sees writer balances WITHOUT private payout account details
    _login(client, "a_p10@example.com", "AdminPass12345")
    wb = client.get("/api/v1/admin/finance/writer-balances?search=Alpha")
    assert wb.status_code == 200, wb.text
    rows = wb.json()
    assert len(rows) == 1
    assert rows[0]["vendor_profile_id"] == ids["vp"]
    assert Decimal(rows[0]["available_payable_balance"]) == Decimal("0.00")
    assert "upi_id" not in rows[0]
    assert "account_number" not in rows[0]


def _seed_order_for_p10(
    session_local: sessionmaker[Session],
    ids: dict[str, str],
) -> tuple[str, str]:
    from datetime import UTC, datetime, timedelta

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

    with session_local() as db:
        cat = ServiceCategory(
            slug=f"cat-p10-{uuid.uuid4().hex[:6]}",
            name="Typing P10",
            default_pricing_model=PricingModel.FIXED.value,
            allowed_pricing_models=[PricingModel.FIXED.value],
            pricing_unit="ORDER",
            is_active=True,
        )
        db.add(cat)
        db.flush()
        qr = QuotationRequest(
            client_user_id=uuid.UUID(ids["u1"]),
            vendor_profile_id=uuid.UUID(ids["vp"]),
            service_category_id=cat.id,
            title="P10 Order",
            work_mode="DIGITAL",
            complexity_level="BASIC",
            deadline_at=datetime.now(UTC) + timedelta(days=3),
            status=QuotationRequestStatus.ACCEPTED.value,
            service_address="12 MG Road",
            service_city="Indore",
            service_state="Madhya Pradesh",
            service_pin_code="452001",
        )
        db.add(qr)
        db.flush()
        q = Quotation(
            quotation_request_id=qr.id,
            vendor_profile_id=uuid.UUID(ids["vp"]),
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
            pricing_snapshot={"commission_rate_pct": "10.00"},
            valid_until=datetime.now(UTC) + timedelta(days=2),
            status=QuotationStatus.ACCEPTED.value,
        )
        db.add(q)
        db.flush()
        order = Order(
            order_number=f"AW-P10-{uuid.uuid4().hex[:6].upper()}",
            quotation_request_id=qr.id,
            accepted_quotation_id=q.id,
            client_user_id=uuid.UUID(ids["u1"]),
            vendor_profile_id=uuid.UUID(ids["vp"]),
            service_category_id=cat.id,
            title="P10 Order",
            work_mode="DIGITAL",
            requirements_snapshot={"notes": "p10"},
            pricing_snapshot={"commission_rate_pct": "10.00"},
            currency="INR",
            agreed_amount=Decimal("500.00"),
            platform_commission_amount=Decimal("50.00"),
            writer_expected_earnings=Decimal("450.00"),
            status=OrderStatus.IN_PROGRESS.value,
            payment_status="SUCCEEDED",
            agreed_deadline_at=datetime.now(UTC) + timedelta(days=3),
            service_address="12 MG Road",
            service_city="Indore",
            service_state="Madhya Pradesh",
            service_pin_code="452001",
        )
        db.add(order)
        db.flush()
        payment = ManualPayment(
            order_id=order.id,
            client_user_id=uuid.UUID(ids["u1"]),
            payment_method=ManualPaymentMethod.UPI.value,
            amount=Decimal("500.00"),
            currency="INR",
            transaction_reference=f"P10UTR{uuid.uuid4().hex[:8].upper()}",
            status=ManualPaymentStatus.SUCCEEDED.value,
            submitted_at=datetime.now(UTC),
        )
        db.add(payment)
        db.commit()
        return str(order.id), str(payment.id)


def test_chat_notification_excludes_sender_and_hides_message_body(
    p10_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p10_env
    ids = _seed_users(session_local)
    order_id, _ = _seed_order_for_p10(session_local, ids)

    # Ensure group conversation exists
    _login(client, "c1_p10@example.com", "ClientPass12345")
    convs = client.get(f"/api/v1/orders/{order_id}/conversations").json()
    group_conv = next(c for c in convs if c["channel"] == "CLIENT_VENDOR_ADMIN_GROUP")

    secret_text = "SUPER_SECRET_PRIVATE_CHAT_CONTENT_9988"
    send_res = client.post(
        f"/api/v1/conversations/{group_conv['id']}/messages",
        json={"body": secret_text},
        headers=_csrf(client),
    )
    assert send_res.status_code == 201, send_res.text

    with session_local() as db:
        sender_notifs = list(
            db.scalars(
                select(Notification).where(
                    Notification.user_id == uuid.UUID(ids["u1"]),
                    Notification.type == NotificationType.CHAT_MESSAGE.value,
                )
            )
        )
        assert sender_notifs == []

        vendor_notifs = list(
            db.scalars(
                select(Notification).where(
                    Notification.user_id == uuid.UUID(ids["v"]),
                    Notification.type == NotificationType.CHAT_MESSAGE.value,
                )
            )
        )
        assert len(vendor_notifs) == 1
        assert secret_text not in vendor_notifs[0].body
        assert secret_text not in vendor_notifs[0].title


def test_refund_and_admin_payout_rate_limits(
    p10_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = p10_env
    ids = _seed_users(session_local)
    order_id, payment_id = _seed_order_for_p10(session_local, ids)

    # Client refund request rate limit (10 / 300s)
    rate_limiter.reset()
    _login(client, "c1_p10@example.com", "ClientPass12345")
    refund_statuses = []
    for _ in range(11):
        res = client.post(
            f"/api/v1/client/orders/{order_id}/refunds",
            json={
                "order_id": order_id,
                "payment_id": payment_id,
                "amount": "10.00",
                "payment_method": "UPI",
                "reason": "Rate limit check",
                "destination_type": "ORIGINAL_SOURCE",
                "destination_ownership_confirmed": False,
            },
            headers=_csrf(client),
        )
        refund_statuses.append(res.status_code)
    assert refund_statuses[-1] == 429

    # Admin payout rate limit (20 / 60s)
    rate_limiter.reset()
    _login(client, "a_p10@example.com", "AdminPass12345")
    payout_statuses = []
    for i in range(21):
        res = client.post(
            "/api/v1/admin/finance/payouts",
            json={
                "vendor_profile_id": ids["vp"],
                "amount": "10.00",
                "payment_method": "UPI",
                "transaction_reference": f"RLPOUTR{i:06d}",
            },
            headers=_csrf(client),
        )
        payout_statuses.append(res.status_code)
    assert payout_statuses[-1] == 429


def test_repeated_submission_dedupe_and_post_commit_email_safety(
    p10_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    from app.models.order import Order, OrderStatus
    from app.services.orders import transition_order_status

    client, session_local = p10_env
    ids = _seed_users(session_local)
    order_id, _ = _seed_order_for_p10(session_local, ids)

    # 1. Calling transition_order_status() MUST NOT send email before db.commit()
    with session_local() as db:
        order = db.get(Order, uuid.UUID(order_id))
        assert order is not None
        with patch("app.services.orders.send_notification_email_safe") as mock_email:
            transition_order_status(
                db,
                order=order,
                new_status=OrderStatus.SUBMITTED.value,
                actor_user_id=uuid.UUID(ids["v"]),
                actor_role="VENDOR",
                reason="First draft",
            )
            mock_email.assert_not_called()
            db.rollback()

    # Rollback left zero ORDER_SUBMITTED notifications
    with session_local() as db:
        cnt = db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == uuid.UUID(ids["u1"]),
                Notification.type == NotificationType.ORDER_SUBMITTED.value,
            )
        )
        assert cnt == 0

    # 2. First real submission via API with SMTP failure still commits order & notification!
    _login(client, "v_p10@example.com", "VendorPass12345")
    with patch("app.services.notifications.EmailService.send_notification_email") as mock_smtp:
        mock_smtp.side_effect = RuntimeError("SMTP temporarily down")
        res1 = client.post(
            f"/api/v1/vendor/orders/{order_id}/submit",
            json={"reason": "Submission 1"},
            headers=_csrf(client),
        )
    assert res1.status_code == 200, res1.text
    assert res1.json()["status"] == "SUBMITTED"

    # Client requests revision -> vendor resumes -> vendor submits a SECOND time
    _login(client, "c1_p10@example.com", "ClientPass12345")
    rev = client.post(
        f"/api/v1/client/orders/{order_id}/request-revision",
        json={"reason": "Please polish conclusion"},
        headers=_csrf(client),
    )
    assert rev.status_code == 200, rev.text

    _login(client, "v_p10@example.com", "VendorPass12345")
    resume = client.post(
        f"/api/v1/vendor/orders/{order_id}/respond-revision",
        json={"reason": "Working on updates"},
        headers=_csrf(client),
    )
    assert resume.status_code == 200, resume.text

    res2 = client.post(
        f"/api/v1/vendor/orders/{order_id}/submit",
        json={"reason": "Submission 2 after revision"},
        headers=_csrf(client),
    )
    assert res2.status_code == 200, res2.text

    # Both genuine submission cycles MUST have produced distinct notifications for the client!
    with session_local() as db:
        sub_notifs = list(
            db.scalars(
                select(Notification).where(
                    Notification.user_id == uuid.UUID(ids["u1"]),
                    Notification.type == NotificationType.ORDER_SUBMITTED.value,
                )
            )
        )
        assert len(sub_notifs) == 2
        assert sub_notifs[0].dedupe_key != sub_notifs[1].dedupe_key


def test_refund_cumulative_balance_rejected_exclusion_and_multi_payment_isolation(
    p10_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    from datetime import UTC, datetime

    from sqlalchemy.dialects import postgresql

    from app.models.manual_payment import ManualPayment, ManualPaymentMethod, ManualPaymentStatus

    client, session_local = p10_env
    ids = _seed_users(session_local)
    order_id, payment1_id = _seed_order_for_p10(session_local, ids)

    # Seed a second SUCCEEDED payment on the same order to verify per-payment balance isolation
    with session_local() as db:
        payment2 = ManualPayment(
            order_id=uuid.UUID(order_id),
            client_user_id=uuid.UUID(ids["u1"]),
            payment_method=ManualPaymentMethod.UPI.value,
            amount=Decimal("200.00"),
            currency="INR",
            transaction_reference=f"P10PAY2{uuid.uuid4().hex[:6].upper()}",
            status=ManualPaymentStatus.SUCCEEDED.value,
            submitted_at=datetime.now(UTC),
        )
        db.add(payment2)
        db.commit()
        payment2_id = str(payment2.id)

        # Verify SELECT ... FOR UPDATE SQL compiles properly under PostgreSQL dialect
        stmt = (
            select(ManualPayment)
            .where(ManualPayment.id == payment2.id)
            .with_for_update()
        )
        compiled = str(stmt.compile(dialect=postgresql.dialect()))
        assert "FOR UPDATE" in compiled

    rate_limiter.reset()
    _login(client, "c1_p10@example.com", "ClientPass12345")

    # 1. Refund > payment1 amount (500.00) -> 422
    assert (
        client.post(
            f"/api/v1/client/orders/{order_id}/refunds",
            json={
                "order_id": order_id,
                "payment_id": payment1_id,
                "amount": "500.01",
                "payment_method": "UPI",
                "reason": "Too large",
                "destination_type": "ORIGINAL_SOURCE",
                "destination_ownership_confirmed": True,
            },
            headers=_csrf(client),
        ).status_code
        == 422
    )

    # 2. Missing ownership confirmation -> 422
    assert (
        client.post(
            f"/api/v1/client/orders/{order_id}/refunds",
            json={
                "order_id": order_id,
                "payment_id": payment1_id,
                "amount": "100.00",
                "payment_method": "UPI",
                "reason": "Unconfirmed destination",
                "destination_type": "ORIGINAL_SOURCE",
                "destination_ownership_confirmed": False,
            },
            headers=_csrf(client),
        ).status_code
        == 422
    )

    # 3. Partial refund 300.00 on payment1 -> 201
    r1 = client.post(
        f"/api/v1/client/orders/{order_id}/refunds",
        json={
            "order_id": order_id,
            "payment_id": payment1_id,
            "amount": "300.00",
            "payment_method": "UPI",
            "reason": "First partial",
            "destination_type": "ORIGINAL_SOURCE",
            "destination_ownership_confirmed": True,
        },
        headers=_csrf(client),
    )
    assert r1.status_code == 201, r1.text

    # 4. Second partial refund 200.00 on payment1 -> 201 (cumulative = 500.00)
    r2 = client.post(
        f"/api/v1/client/orders/{order_id}/refunds",
        json={
            "order_id": order_id,
            "payment_id": payment1_id,
            "amount": "200.00",
            "payment_method": "UPI",
            "reason": "Second partial",
            "destination_type": "ORIGINAL_SOURCE",
            "destination_ownership_confirmed": True,
        },
        headers=_csrf(client),
    )
    assert r2.status_code == 201, r2.text
    r2_id = r2.json()["id"]

    # 5. Another 1.00 on payment1 exceeds 500.00 -> 422
    assert (
        client.post(
            f"/api/v1/client/orders/{order_id}/refunds",
            json={
                "order_id": order_id,
                "payment_id": payment1_id,
                "amount": "1.00",
                "payment_method": "UPI",
                "reason": "Over balance",
                "destination_type": "ORIGINAL_SOURCE",
                "destination_ownership_confirmed": True,
            },
            headers=_csrf(client),
        ).status_code
        == 422
    )

    # 6. Admin rejects r2 (200.00) -> balance freed back up!
    _login(client, "a_p10@example.com", "AdminPass12345")
    assert (
        client.post(
            f"/api/v1/admin/finance/refunds/{r2_id}/reject",
            json={"review_reason": "Duplicate request rejected"},
            headers=_csrf(client),
        ).status_code
        == 200
    )

    # 7. Client can re-request 200.00 on payment1 AND separately request 200.00 on payment2
    _login(client, "c1_p10@example.com", "ClientPass12345")
    assert (
        client.post(
            f"/api/v1/client/orders/{order_id}/refunds",
            json={
                "order_id": order_id,
                "payment_id": payment1_id,
                "amount": "200.00",
                "payment_method": "UPI",
                "reason": "Re-request after rejection",
                "destination_type": "ORIGINAL_SOURCE",
                "destination_ownership_confirmed": True,
            },
            headers=_csrf(client),
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/client/orders/{order_id}/refunds",
            json={
                "order_id": order_id,
                "payment_id": payment2_id,
                "amount": "200.00",
                "payment_method": "UPI",
                "reason": "Refund second payment",
                "destination_type": "ORIGINAL_SOURCE",
                "destination_ownership_confirmed": True,
            },
            headers=_csrf(client),
        ).status_code
        == 201
    )

    # 8. Cross-client ownership mismatch -> 404
    _login(client, "c2_p10@example.com", "ClientPass12345")
    assert (
        client.post(
            f"/api/v1/client/orders/{order_id}/refunds",
            json={
                "order_id": order_id,
                "payment_id": payment1_id,
                "amount": "10.00",
                "payment_method": "UPI",
                "reason": "Unauthorized attempt",
                "destination_type": "ORIGINAL_SOURCE",
                "destination_ownership_confirmed": True,
            },
            headers=_csrf(client),
        ).status_code
        == 404
    )
