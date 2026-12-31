"""Phase 7 tests: Order-linked chat, channel isolation, moderation, file safety & audit."""

from __future__ import annotations

import io
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path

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


@pytest.fixture()
def chat_env(
    tmp_path: Path,
) -> Generator[tuple[TestClient, sessionmaker[Session], Settings], None, None]:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    settings = Settings(
        app_name="Acadly Chat Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
        malware_scan_enabled=False,
        file_allow_unscanned_downloads=False,
        rate_limit_register_max=50,
        rate_limit_login_max=50,
        rate_limit_chat_send_max=5,
        rate_limit_order_upload_max=20,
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


def _register(client: TestClient, email: str, role: str, name: str) -> None:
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


def _setup_order(client: TestClient) -> str:
    """Create vendor, client, pricing, quote, accept -> returns order_id."""
    _register(client, "writer@example.com", "VENDOR", "Writer One")
    vp = client.post(
        "/api/v1/vendor/profile",
        headers=_csrf(client),
        json={"display_name": "Writer One", "headline": "Academic Writer"},
    )
    assert vp.status_code in {200, 201}, vp.text
    vendor_id = vp.json()["id"]
    client.put(
        "/api/v1/vendor/profile/languages",
        json={"languages": [{"language": "English", "proficiency": "FLUENT"}]},
        headers=_csrf(client),
    )

    cats = client.get("/api/v1/pricing/services")
    cat_id = cats.json()[0]["id"]
    pricing = client.post(
        "/api/v1/vendor/pricing",
        headers=_csrf(client),
        json={
            "service_category_id": cat_id,
            "work_mode": "BOTH",
            "pricing_model": "FIXED",
            "base_price": "300.00",
            "rate_per_unit": "0.00",
            "minimum_order_amount": "100.00",
            "complexity_surcharges": {"BASIC": "0.00"},
            "urgency_surcharges": {"STANDARD": "0.00"},
            "is_active": True,
        },
    )
    assert pricing.status_code == 201, pricing.text

    client.cookies.clear()
    _register(client, "client@example.com", "CLIENT", "Client One")
    qreq = client.post(
        "/api/v1/client/quotations",
        headers=_csrf(client),
        json={
            "vendor_id": vendor_id,
            "service_category_id": cat_id,
            "title": "History Essay",
            "writing_language": "ENGLISH",
            "work_mode": "DIGITAL",
            "page_count": 3,
            "complexity_level": "BASIC",
            "deadline_at": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
            "service_address": "12 Vijay Nagar Square, Scheme 54",
            "service_city": "Indore",
            "service_state": "Madhya Pradesh",
            "service_pin_code": "452010",
        },
    )
    assert qreq.status_code == 201, qreq.text
    req_id = qreq.json()["id"]

    client.cookies.clear()
    _login(client, "writer@example.com", "StrongPassword123")
    quote_res = client.post(
        f"/api/v1/vendor/quotations/{req_id}/quote",
        headers=_csrf(client),
        json={"pricing_model": "FIXED", "base_price": "300.00", "valid_hours": 48},
    )
    assert quote_res.status_code == 200, quote_res.text
    quote_id = quote_res.json()["quotations"][0]["id"]

    client.cookies.clear()
    _login(client, "client@example.com", "StrongPassword123")
    acc = client.post(
        f"/api/v1/client/quotations/{req_id}/quotes/{quote_id}/accept",
        headers=_csrf(client),
    )
    assert acc.status_code == 200, acc.text

    orders = client.get("/api/v1/client/orders")
    return orders.json()["items"][0]["id"]


def test_channel_isolation_messaging_unread_and_moderation(
    chat_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, session_local, _ = chat_env
    _seed_admin(session_local)
    order_id = _setup_order(client)

    # Client sees ONLY group and ADMIN_CLIENT
    c_convs = client.get(f"/api/v1/orders/{order_id}/conversations")
    assert c_convs.status_code == 200
    c_channels = {c["channel"]: c["id"] for c in c_convs.json()}
    assert set(c_channels.keys()) == {"CLIENT_VENDOR_ADMIN_GROUP", "ADMIN_CLIENT"}

    # Blank message rejected (422)
    blank = client.post(
        f"/api/v1/conversations/{c_channels['CLIENT_VENDOR_ADMIN_GROUP']}/messages",
        headers=_csrf(client),
        json={"body": "   "},
    )
    assert blank.status_code == 422

    # Client sends valid message in group chat
    sent = client.post(
        f"/api/v1/conversations/{c_channels['CLIENT_VENDOR_ADMIN_GROUP']}/messages",
        headers=_csrf(client),
        json={"body": "Please double-check citations."},
    )
    assert sent.status_code == 201
    msg_id = sent.json()["id"]
    assert sent.json()["sender_role"] == "CLIENT"

    # Vendor sees ONLY group and ADMIN_VENDOR (cannot access ADMIN_CLIENT -> 404)
    client.cookies.clear()
    _login(client, "writer@example.com", "StrongPassword123")
    v_convs = client.get(f"/api/v1/orders/{order_id}/conversations")
    assert v_convs.status_code == 200
    v_channels = {c["channel"]: c["id"] for c in v_convs.json()}
    assert set(v_channels.keys()) == {"CLIENT_VENDOR_ADMIN_GROUP", "ADMIN_VENDOR"}
    group_conv_for_vendor = next(
        c for c in v_convs.json() if c["channel"] == "CLIENT_VENDOR_ADMIN_GROUP"
    )
    assert group_conv_for_vendor["unread_count"] == 1

    blocked = client.get(f"/api/v1/conversations/{c_channels['ADMIN_CLIENT']}/messages")
    assert blocked.status_code == 404

    # Vendor marks read -> unread count drops to 0
    read_res = client.post(
        f"/api/v1/conversations/{v_channels['CLIENT_VENDOR_ADMIN_GROUP']}/read",
        headers=_csrf(client),
        json={"last_read_message_id": msg_id},
    )
    assert read_res.status_code == 200
    assert read_res.json()["unread_count"] == 0

    # Another client cannot read conversations or messages (404)
    client.cookies.clear()
    _register(client, "outsider@example.com", "CLIENT", "Outsider")
    assert client.get(f"/api/v1/orders/{order_id}/conversations").status_code == 404
    assert (
        client.get(f"/api/v1/conversations/{c_channels['CLIENT_VENDOR_ADMIN_GROUP']}/messages").status_code
        == 404
    )

    # Admin sees all 3 channels, moderates message, and locks conversation
    client.cookies.clear()
    _login(client, "admin@example.com", "AdminPass12345")
    a_convs = client.get(f"/api/v1/orders/{order_id}/conversations")
    assert len(a_convs.json()) == 3

    mod = client.post(
        f"/api/v1/admin/messages/{msg_id}/moderate",
        headers=_csrf(client),
        json={"reason": "Contains external contact info."},
    )
    assert mod.status_code == 200
    assert mod.json()["is_moderated"] is True
    assert "removed by administrator" in mod.json()["body"].lower()

    lock = client.post(
        f"/api/v1/admin/conversations/{c_channels['CLIENT_VENDOR_ADMIN_GROUP']}/lock",
        headers=_csrf(client),
        json={"is_locked": True, "reason": "Under dispute review."},
    )
    assert lock.status_code == 200
    assert lock.json()["is_locked"] is True

    # Client cannot send while locked
    client.cookies.clear()
    _login(client, "client@example.com", "StrongPassword123")
    locked_send = client.post(
        f"/api/v1/conversations/{c_channels['CLIENT_VENDOR_ADMIN_GROUP']}/messages",
        headers=_csrf(client),
        json={"body": "Trying while locked"},
    )
    assert locked_send.status_code == 403

    # Admin audit trail records moderation & lock
    client.cookies.clear()
    _login(client, "admin@example.com", "AdminPass12345")
    audit = client.get(f"/api/v1/admin/orders/{order_id}/chat-audit")
    assert audit.status_code == 200
    actions = {ev["action"] for ev in audit.json()}
    assert {"MESSAGE_MODERATED", "CONVERSATION_LOCKED"} <= actions


def test_file_validation_versioning_scan_gate_and_rate_limit(
    chat_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, session_local, _ = chat_env
    _seed_admin(session_local)
    order_id = _setup_order(client)

    convs = client.get(f"/api/v1/orders/{order_id}/conversations").json()
    conv_id = next(c["id"] for c in convs if c["channel"] == "CLIENT_VENDOR_ADMIN_GROUP")

    # Reject MIME/signature mismatch (EXE bytes disguised as PDF)
    bad_file = io.BytesIO(b"MZ\x90\x00fake-executable")
    bad_res = client.post(
        f"/api/v1/conversations/{conv_id}/files",
        headers=_csrf(client),
        files={"file": ("malware.pdf", bad_file, "application/pdf")},
        data={"category": "REFERENCE_MATERIAL"},
    )
    assert bad_res.status_code == 400

    # Valid PDF upload v1 -> PENDING_SCAN (never fake CLEAN), storage_key hidden
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
    up1 = client.post(
        f"/api/v1/conversations/{conv_id}/files",
        headers=_csrf(client),
        files={"file": ("../../brief.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"category": "REFERENCE_MATERIAL"},
    )
    assert up1.status_code == 201, up1.text
    f1 = up1.json()
    assert f1["original_filename"] == "brief.pdf"
    assert f1["version_number"] == 1
    assert f1["scan_status"] == "PENDING_SCAN"
    assert f1["scan_engine"] == "unconfigured"
    assert f1["download_allowed"] is False
    assert "storage_key" not in f1
    assert len(f1["sha256_checksum"]) == 64

    # Duplicate filename increments version to v2
    up2 = client.post(
        f"/api/v1/conversations/{conv_id}/files",
        headers=_csrf(client),
        files={"file": ("brief.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"category": "REFERENCE_MATERIAL"},
    )
    assert up2.status_code == 201
    assert up2.json()["version_number"] == 2

    # Download blocked until scan passes (file_allow_unscanned_downloads=False)
    dl = client.get(f"/api/v1/order-files/{f1['id']}/download")
    assert dl.status_code == 403

    # Outsider cannot download or enumerate file (404)
    client.cookies.clear()
    _register(client, "attacker@example.com", "CLIENT", "Attacker")
    assert client.get(f"/api/v1/order-files/{f1['id']}/download").status_code == 404

    # Rate limit enforcement on chat send (max=5 in test fixture)
    client.cookies.clear()
    _login(client, "client@example.com", "StrongPassword123")
    statuses = [
        client.post(
            f"/api/v1/conversations/{conv_id}/messages",
            headers=_csrf(client),
            json={"body": f"Ping {i}"},
        ).status_code
        for i in range(6)
    ]
    assert 429 in statuses


def test_read_state_validation_and_storage_cleanup_on_db_failure(
    chat_env: tuple[TestClient, sessionmaker[Session], Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import uuid

    from sqlalchemy.exc import IntegrityError

    from app.api.v1.endpoints import chat as chat_endpoint
    from app.models.chat import OrderConversationReadState, OrderFileRecord

    client, session_local, _ = chat_env
    _seed_admin(session_local)
    order_id = _setup_order(client)

    convs = client.get(f"/api/v1/orders/{order_id}/conversations").json()
    group_id = next(c["id"] for c in convs if c["channel"] == "CLIENT_VENDOR_ADMIN_GROUP")
    admin_client_id = next(c["id"] for c in convs if c["channel"] == "ADMIN_CLIENT")

    # Create a message in ADMIN_CLIENT and one in GROUP
    m_private = client.post(
        f"/api/v1/conversations/{admin_client_id}/messages",
        headers=_csrf(client),
        json={"body": "Private message"},
    )
    assert m_private.status_code == 201
    private_msg_id = m_private.json()["id"]

    # Nonexistent message ID -> 400 and no read state row created
    bad_missing = client.post(
        f"/api/v1/conversations/{group_id}/read",
        headers=_csrf(client),
        json={"last_read_message_id": str(uuid.uuid4())},
    )
    assert bad_missing.status_code == 400

    # Cross-conversation message ID -> 400 and no read state row created
    bad_cross = client.post(
        f"/api/v1/conversations/{group_id}/read",
        headers=_csrf(client),
        json={"last_read_message_id": private_msg_id},
    )
    assert bad_cross.status_code == 400

    with session_local() as db:
        assert (
            db.scalar(
                select(OrderConversationReadState).where(
                    OrderConversationReadState.conversation_id == uuid.UUID(group_id)
                )
            )
            is None
        )

    # Null last_read_message_id still succeeds
    ok_null = client.post(
        f"/api/v1/conversations/{group_id}/read",
        headers=_csrf(client),
        json={"last_read_message_id": None},
    )
    assert ok_null.status_code == 200

    # Valid same-conversation message ID succeeds
    ok_same = client.post(
        f"/api/v1/conversations/{admin_client_id}/read",
        headers=_csrf(client),
        json={"last_read_message_id": private_msg_id},
    )
    assert ok_same.status_code == 200

    # Upload one valid file first so we can verify existing objects are never deleted on failure
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
    existing_up = client.post(
        f"/api/v1/conversations/{group_id}/files",
        headers=_csrf(client),
        files={"file": ("keepme.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"category": "REFERENCE_MATERIAL"},
    )
    assert existing_up.status_code == 201
    existing_file_id = existing_up.json()["id"]

    # Verify DB unique constraint rejects duplicate (order_id, category, filename, version_number)
    with session_local() as db:
        existing_rec = db.get(OrderFileRecord, uuid.UUID(existing_file_id))
        assert existing_rec is not None
        dup = OrderFileRecord(
            order_id=existing_rec.order_id,
            conversation_id=existing_rec.conversation_id,
            uploaded_by_user_id=existing_rec.uploaded_by_user_id,
            uploader_role="CLIENT",
            category=existing_rec.category,
            original_filename=existing_rec.original_filename,
            version_number=existing_rec.version_number,
            storage_backend="local",
            storage_key=f"orders/{existing_rec.order_id}/{uuid.uuid4().hex}.pdf",
            mime_type="application/pdf",
            size_bytes=len(pdf_bytes),
            sha256_checksum=existing_rec.sha256_checksum,
        )
        db.add(dup)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

    # Simulate DB IntegrityError after storage.save() -> orphaned upload deleted, 409 returned
    saved_keys: list[str] = []
    deleted_keys: list[str] = []

    class FakeStorage:
        backend_name = "local"

        def save(self, key: str, data: bytes) -> None:
            saved_keys.append(key)

        def read(self, key: str) -> bytes:
            return b""

        def delete(self, key: str) -> None:
            deleted_keys.append(key)

    def _boom_audit(*args, **kwargs):
        raise IntegrityError("INSERT", {}, Exception("simulated version conflict"))

    monkeypatch.setattr(chat_endpoint, "get_storage_backend", lambda _settings: FakeStorage())
    monkeypatch.setattr(chat_endpoint, "record_chat_audit", _boom_audit)

    fail_up = client.post(
        f"/api/v1/conversations/{group_id}/files",
        headers=_csrf(client),
        files={"file": ("keepme.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"category": "REFERENCE_MATERIAL"},
    )
    assert fail_up.status_code == 409
    assert len(saved_keys) == 1
    assert deleted_keys == saved_keys
    # Existing record remains untouched in DB
    with session_local() as db:
        assert db.get(OrderFileRecord, uuid.UUID(existing_file_id)) is not None
