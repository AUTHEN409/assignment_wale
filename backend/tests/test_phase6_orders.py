"""Phase 6 tests: Order creation, idempotency, state machine, RBAC, logistics & disputes."""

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
from app.models.order import Order, OrderStatus
from app.models.pricing import Quotation, QuotationRequest
from app.services.orders import create_order_from_accepted_quotation


@pytest.fixture()
def order_env() -> Generator[tuple[TestClient, sessionmaker[Session], Settings], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    settings = Settings(
        app_name="Acadly Order Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        # Phase 6 lifecycle tests run independently of Phase 8 manual payment approval.
        payment_require_before_work=False,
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


def _register(client: TestClient, email: str, role: str, name: str = "Test User") -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "StrongPassword123",
            "role": role,
        },
    )
    assert res.status_code == 201, res.text


def _login(client: TestClient, email: str, password: str) -> None:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text


def _seed_admin(session_local: sessionmaker[Session]) -> None:
    with session_local() as db:
        if db.scalar(select(User).where(User.email == "admin@example.com")) is None:
            admin = User(
                email="admin@example.com",
                full_name="Platform Admin",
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


def _create_accepted_order(
    client: TestClient,
    *,
    work_mode: str = "DIGITAL",
    deadline_hours: int = 72,
    client_email: str = "client1@example.com",
    vendor_email: str = "vendor1@example.com",
) -> tuple[dict, str, str]:
    """Register vendor & client, create pricing, quote, and accept -> (order, req_id, q_id)."""
    # Vendor setup
    _register(client, vendor_email, "VENDOR", "Writer One")
    vp = client.post(
        "/api/v1/vendor/profile",
        headers=_csrf(client),
        json={"display_name": "Writer One", "headline": "Academic Writer"},
    )
    assert vp.status_code in {200, 201}, vp.text
    vendor_profile_id = vp.json()["id"]
    client.put(
        "/api/v1/vendor/profile/languages",
        json={"languages": [{"language": "English", "proficiency": "FLUENT"}]},
        headers=_csrf(client),
    )

    cats = client.get("/api/v1/pricing/services")
    assert cats.status_code == 200, cats.text
    cat_id = cats.json()[0]["id"]

    pricing = client.post(
        "/api/v1/vendor/pricing",
        headers=_csrf(client),
        json={
            "service_category_id": cat_id,
            "work_mode": "BOTH",
            "pricing_model": "FIXED",
            "base_price": "350.00",
            "rate_per_unit": "0.00",
            "minimum_order_amount": "150.00",
            "complexity_surcharges": {"BASIC": "0.00", "INTERMEDIATE": "10.00"},
            "urgency_surcharges": {"STANDARD": "0.00", "UNDER_48H": "15.00"},
            "is_active": True,
        },
    )
    assert pricing.status_code == 201, pricing.text

    # Client requests quote
    client.cookies.clear()
    _register(client, client_email, "CLIENT", "Client One")
    deadline_at = (datetime.now(UTC) + timedelta(hours=deadline_hours)).isoformat()
    qreq = client.post(
        "/api/v1/client/quotations",
        headers=_csrf(client),
        json={
            "vendor_id": vendor_profile_id,
            "service_category_id": cat_id,
            "title": "Physics Lab Report",
            "writing_language": "ENGLISH",
            "subject": "Physics",
            "work_mode": work_mode,
            "page_count": 5,
            "complexity_level": "BASIC",
            "deadline_at": deadline_at,
            "additional_instructions": "Include neat diagrams.",
            "service_address": "12 Vijay Nagar Square, Scheme 54",
            "service_city": "Indore",
            "service_state": "Madhya Pradesh",
            "service_pin_code": "452010",
        },
    )
    assert qreq.status_code == 201, qreq.text
    req_id = qreq.json()["id"]

    # Vendor issues quote
    client.cookies.clear()
    _login(client, vendor_email, "StrongPassword123")
    quote_res = client.post(
        f"/api/v1/vendor/quotations/{req_id}/quote",
        headers=_csrf(client),
        json={
            "pricing_model": "FIXED",
            "base_price": "350.00",
            "valid_hours": 48,
            "breakdown_notes": "Standard turnaround",
        },
    )
    assert quote_res.status_code == 200, quote_res.text
    quote_id = quote_res.json()["quotations"][0]["id"]

    # Client accepts quote -> auto-creates order
    client.cookies.clear()
    _login(client, client_email, "StrongPassword123")
    acc = client.post(
        f"/api/v1/client/quotations/{req_id}/quotes/{quote_id}/accept",
        headers=_csrf(client),
    )
    assert acc.status_code == 200, acc.text

    orders = client.get("/api/v1/client/orders")
    assert orders.status_code == 200, orders.text
    assert orders.json()["total"] == 1
    order_id = orders.json()["items"][0]["id"]
    detail = client.get(f"/api/v1/client/orders/{order_id}")
    assert detail.status_code == 200, detail.text
    return detail.json(), req_id, quote_id


def test_accept_quotation_creates_single_order_idempotently(
    order_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, session_local, _ = order_env
    order, req_id, quote_id = _create_accepted_order(client)

    assert order["order_number"].startswith("AW-")
    assert order["status"] == OrderStatus.CONFIRMED.value
    assert order["accepted_quotation_id"] == quote_id
    assert order["quotation_request_id"] == req_id
    assert order["conversation_reference_id"]
    assert "CLIENT_VENDOR_ADMIN_GROUP" in order["conversation_channels"]
    assert Decimal(order["agreed_amount"]) == Decimal("350.00")
    assert "internal_notes" not in order
    assert len(order["status_history"]) == 1
    assert order["status_history"][0]["previous_status"] == "NONE"

    # Second accept attempt must be rejected with 409 and create no duplicate order
    dup = client.post(
        f"/api/v1/client/quotations/{req_id}/quotes/{quote_id}/accept",
        headers=_csrf(client),
    )
    assert dup.status_code == 409

    # Calling the service helper directly again returns the exact same order
    with session_local() as db:
        q = db.get(Quotation, uuid.UUID(quote_id))
        r = db.get(QuotationRequest, uuid.UUID(req_id))
        assert q is not None and r is not None
        again = create_order_from_accepted_quotation(
            db, quote=q, req_obj=r, actor_user_id=r.client_user_id
        )
        assert str(again.id) == order["id"]
        count = db.scalar(select(func.count(Order.id)))
        assert count == 1


def test_full_order_lifecycle_and_invalid_transitions(
    order_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _, _ = order_env
    order, _, _ = _create_accepted_order(client)
    order_id = order["id"]

    # Client cannot complete directly from CONFIRMED
    bad = client.post(
        f"/api/v1/client/orders/{order_id}/confirm-completion",
        headers=_csrf(client),
        json={},
    )
    assert bad.status_code == 409

    # Vendor starts, updates progress, adds milestone, submits
    client.cookies.clear()
    _login(client, "vendor1@example.com", "StrongPassword123")
    started = client.post(
        f"/api/v1/vendor/orders/{order_id}/start",
        headers=_csrf(client),
        json={"reason": "Starting draft"},
    )
    assert started.status_code == 200
    assert started.json()["status"] == "IN_PROGRESS"
    assert started.json()["started_at"] is not None

    prog = client.post(
        f"/api/v1/vendor/orders/{order_id}/progress",
        headers=_csrf(client),
        json={"progress_percentage": 60},
    )
    assert prog.status_code == 200
    assert prog.json()["progress_percentage"] == 60

    ms = client.post(
        f"/api/v1/vendor/orders/{order_id}/milestones",
        headers=_csrf(client),
        json={"title": "Complete Draft", "sort_order": 1},
    )
    assert ms.status_code == 200
    ms_id = ms.json()["milestones"][0]["id"]
    toggled = client.patch(
        f"/api/v1/vendor/orders/{order_id}/milestones/{ms_id}",
        headers=_csrf(client),
        json={"is_completed": True},
    )
    assert toggled.status_code == 200
    assert toggled.json()["milestones"][0]["is_completed"] is True

    sub = client.post(
        f"/api/v1/vendor/orders/{order_id}/submit",
        headers=_csrf(client),
        json={},
    )
    assert sub.status_code == 200
    assert sub.json()["status"] == "SUBMITTED"
    assert sub.json()["progress_percentage"] == 100

    # Client requests revision, vendor resumes & resubmits, client confirms completion
    client.cookies.clear()
    _login(client, "client1@example.com", "StrongPassword123")
    rev = client.post(
        f"/api/v1/client/orders/{order_id}/request-revision",
        headers=_csrf(client),
        json={"reason": "Please clarify conclusion section."},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "REVISION_REQUESTED"

    client.cookies.clear()
    _login(client, "vendor1@example.com", "StrongPassword123")
    resumed = client.post(
        f"/api/v1/vendor/orders/{order_id}/respond-revision",
        headers=_csrf(client),
        json={"reason": "Revising conclusion."},
    )
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "IN_PROGRESS"

    resub = client.post(
        f"/api/v1/vendor/orders/{order_id}/submit",
        headers=_csrf(client),
        json={},
    )
    assert resub.status_code == 200

    client.cookies.clear()
    _login(client, "client1@example.com", "StrongPassword123")
    done = client.post(
        f"/api/v1/client/orders/{order_id}/confirm-completion",
        headers=_csrf(client),
        json={"reason": "Looks great!"},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "COMPLETED"
    assert done.json()["completed_at"] is not None


def test_ownership_idor_and_admin_rbac_isolation(
    order_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, session_local, _ = order_env
    _seed_admin(session_local)
    order, _, _ = _create_accepted_order(client)
    order_id = order["id"]

    # Another client cannot read this order (404)
    client.cookies.clear()
    _register(client, "otherclient@example.com", "CLIENT", "Other Client")
    r_other = client.get(f"/api/v1/client/orders/{order_id}")
    assert r_other.status_code == 404

    # Client cannot access admin endpoint (403)
    assert client.get("/api/v1/admin/orders").status_code == 403

    # Admin adds internal note and updates status with mandatory reason
    client.cookies.clear()
    _login(client, "admin@example.com", "AdminPass12345")
    note_res = client.post(
        f"/api/v1/admin/orders/{order_id}/internal-notes",
        headers=_csrf(client),
        json={"note": "VIP internal follow-up"},
    )
    assert note_res.status_code == 200
    assert len(note_res.json()["internal_notes"]) == 1

    # Short reason rejected (422)
    bad_status = client.post(
        f"/api/v1/admin/orders/{order_id}/status",
        headers=_csrf(client),
        json={"new_status": "IN_PROGRESS", "reason": "ok"},
    )
    assert bad_status.status_code == 422

    # Client still cannot see internal notes
    client.cookies.clear()
    _login(client, "client1@example.com", "StrongPassword123")
    cview = client.get(f"/api/v1/client/orders/{order_id}")
    assert cview.status_code == 200
    assert "internal_notes" not in cview.json()


def test_logistics_redaction_deadline_cancellation_and_dispute(
    order_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, session_local, _ = order_env
    _seed_admin(session_local)
    order, _, _ = _create_accepted_order(client, work_mode="HANDWRITTEN")
    order_id = order["id"]
    assert order["status"] == "AWAITING_MATERIAL"

    # Client submits pickup details -> REQUESTED
    log_res = client.put(
        f"/api/v1/client/orders/{order_id}/logistics",
        headers=_csrf(client),
        json={
            "request_pickup": True,
            "pickup_address": "123 College Road, Pune",
            "pickup_contact_name": "Aarav Sharma",
            "pickup_contact_phone": "+919876543210",
            "preferred_pickup_window": "10am - 1pm",
            "material_description": "Lab manual binder",
        },
    )
    assert log_res.status_code == 200
    assert log_res.json()["logistics"]["status"] == "REQUESTED"
    assert log_res.json()["logistics"]["pickup_address"] == "123 College Road, Pune"

    # Vendor cannot see client pickup address yet (only REQUESTED, not SCHEDULED)
    client.cookies.clear()
    _login(client, "vendor1@example.com", "StrongPassword123")
    v_before = client.get(f"/api/v1/vendor/orders/{order_id}")
    assert v_before.status_code == 200
    assert v_before.json()["logistics"]["pickup_address"] is None
    assert v_before.json()["logistics"]["pickup_contact_phone"] is None

    # Admin schedules pickup -> vendor can now see handling info and order syncs
    client.cookies.clear()
    _login(client, "admin@example.com", "AdminPass12345")
    sched = client.put(
        f"/api/v1/admin/orders/{order_id}/logistics",
        headers=_csrf(client),
        json={
            "status": "SCHEDULED",
            "assigned_handler_name": "Courier Hub",
            "notes": "Pickup booked for morning slot.",
        },
    )
    assert sched.status_code == 200
    assert sched.json()["status"] == "MATERIAL_PICKUP_SCHEDULED"

    # Deadline extension request preserves previous deadline
    client.cookies.clear()
    _login(client, "vendor1@example.com", "StrongPassword123")
    prev_deadline = order["agreed_deadline_at"]
    new_deadline = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    dl_req = client.post(
        f"/api/v1/vendor/orders/{order_id}/deadline-requests",
        headers=_csrf(client),
        json={"requested_deadline_at": new_deadline, "reason": "Need extra diagram time."},
    )
    assert dl_req.status_code == 200
    assert dl_req.json()["agreed_deadline_at"] == prev_deadline
    change_id = dl_req.json()["deadline_changes"][0]["id"]

    # Client approves deadline extension
    client.cookies.clear()
    _login(client, "client1@example.com", "StrongPassword123")
    dl_ok = client.post(
        f"/api/v1/client/orders/{order_id}/deadline-requests/{change_id}/review",
        headers=_csrf(client),
        json={"decision": "APPROVED", "review_reason": "Acceptable"},
    )
    assert dl_ok.status_code == 200
    assert dl_ok.json()["deadline_changes"][0]["status"] == "APPROVED"

    # Client opens dispute -> DISPUTED
    disp = client.post(
        f"/api/v1/client/orders/{order_id}/disputes",
        headers=_csrf(client),
        json={
            "reason": "Delayed pickup coordination",
            "description": "Pickup window missed and needs urgent review.",
        },
    )
    assert disp.status_code == 200
    assert disp.json()["status"] == "DISPUTED"
    dispute_id = disp.json()["disputes"][0]["id"]
    assert "admin_notes" not in disp.json()["disputes"][0]

    # Admin resolves dispute with private admin_notes
    client.cookies.clear()
    _login(client, "admin@example.com", "AdminPass12345")
    res_disp = client.post(
        f"/api/v1/admin/orders/{order_id}/disputes/{dispute_id}/resolve",
        headers=_csrf(client),
        json={
            "status": "RESOLVED",
            "resolution_summary": "Rescheduled pickup for tomorrow.",
            "admin_notes": "Internal warning issued to handler.",
            "restore_order_status": "IN_PROGRESS",
        },
    )
    assert res_disp.status_code == 200
    assert res_disp.json()["status"] == "IN_PROGRESS"
    assert res_disp.json()["disputes"][0]["admin_notes"] == "Internal warning issued to handler."

    # Client still cannot see dispute admin_notes
    client.cookies.clear()
    _login(client, "client1@example.com", "StrongPassword123")
    after_disp = client.get(f"/api/v1/client/orders/{order_id}")
    assert "admin_notes" not in after_disp.json()["disputes"][0]

    # Client requests cancellation -> Admin approves
    creq = client.post(
        f"/api/v1/client/orders/{order_id}/cancel-request",
        headers=_csrf(client),
        json={"reason": "No longer needed due to course drop."},
    )
    assert creq.status_code == 200
    assert creq.json()["status"] == "CANCEL_REQUESTED"
    creq_id = creq.json()["cancellation_requests"][0]["id"]

    client.cookies.clear()
    _login(client, "admin@example.com", "AdminPass12345")
    capp = client.post(
        f"/api/v1/admin/orders/{order_id}/cancellations/{creq_id}/review",
        headers=_csrf(client),
        json={"decision": "APPROVED", "review_reason": "Approved per policy."},
    )
    assert capp.status_code == 200
    assert capp.json()["status"] == "CANCELLED"
    assert capp.json()["cancelled_at"] is not None
