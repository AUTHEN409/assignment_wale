"""Phase 11 unit tests: S3 storage adapter, ClamAV scanner & Redis distributed rate limiter."""

from __future__ import annotations

import io
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.auth_crypto import hash_password
from app.core.config import Settings, get_settings
from app.core.rate_limit import (
    RedisSlidingWindowRateLimiter,
    configure_rate_limiter_from_settings,
    rate_limiter,
)
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.auth import RoleName, User, UserRole
from app.models.chat import FileScanStatus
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
from app.services.malware_scanner import (
    ClamAVSocketScanner,
    ScanResult,
    UnconfiguredMalwareScanner,
)
from app.services.storage import S3StorageBackend, get_storage_backend


class _FakeRedisPipeline:
    def __init__(self, store: dict[str, dict[str, int]]) -> None:
        self._store = store
        self._ops: list[tuple[str, tuple]] = []

    def zremrangebyscore(self, key: str, _min: str, max_score: int) -> _FakeRedisPipeline:
        self._ops.append(("zremrangebyscore", (key, max_score)))
        return self

    def zcard(self, key: str) -> _FakeRedisPipeline:
        self._ops.append(("zcard", (key,)))
        return self

    def zadd(self, key: str, mapping: dict[str, int]) -> _FakeRedisPipeline:
        self._ops.append(("zadd", (key, mapping)))
        return self

    def expire(self, key: str, seconds: int) -> _FakeRedisPipeline:
        self._ops.append(("expire", (key, seconds)))
        return self

    def execute(self) -> list:
        out = []
        for op, args in self._ops:
            if op == "zremrangebyscore":
                key, max_score = args
                bucket = self._store.setdefault(key, {})
                for m, sc in list(bucket.items()):
                    if sc <= max_score:
                        del bucket[m]
                out.append(0)
            elif op == "zcard":
                out.append(len(self._store.get(args[0], {})))
            elif op == "zadd":
                key, mapping = args
                self._store.setdefault(key, {}).update(mapping)
                out.append(len(mapping))
            elif op == "expire":
                out.append(True)
        return out


class _FakeRedisClient:
    def __init__(self) -> None:
        self.store: dict[str, dict[str, int]] = {}

    def pipeline(self, transaction: bool = True) -> _FakeRedisPipeline:
        _ = transaction
        return _FakeRedisPipeline(self.store)

    def zrem(self, key: str, member: str) -> None:
        self.store.get(key, {}).pop(member, None)

    def scan_iter(self, match: str = "*"):
        prefix = match.rstrip("*")
        return [k for k in list(self.store.keys()) if k.startswith(prefix)]

    def delete(self, *keys: str) -> None:
        for k in keys:
            self.store.pop(k, None)


def test_s3_storage_adapter_kms_aes256_presigned_and_traversal() -> None:
    fake_client = MagicMock()
    fake_client.get_object.return_value = {"Body": io.BytesIO(b"hello-s3")}
    fake_client.generate_presigned_url.return_value = "https://example.invalid/presigned"

    s3_kms = S3StorageBackend(
        bucket="acadly-private",
        region="ap-south-1",
        kms_key_id="alias/acadly-key",
        client=fake_client,
    )
    s3_kms.save("orders/123/file.pdf", b"%PDF-1.4")
    fake_client.put_object.assert_called_with(
        Bucket="acadly-private",
        Key="orders/123/file.pdf",
        Body=b"%PDF-1.4",
        ServerSideEncryption="aws:kms",
        SSEKMSKeyId="alias/acadly-key",
    )

    s3_aes = S3StorageBackend(bucket="acadly-private", client=fake_client)
    s3_aes.save("orders/123/file2.pdf", b"%PDF-1.4")
    fake_client.put_object.assert_called_with(
        Bucket="acadly-private",
        Key="orders/123/file2.pdf",
        Body=b"%PDF-1.4",
        ServerSideEncryption="AES256",
    )

    assert s3_kms.read("orders/123/file.pdf") == b"hello-s3"
    url = s3_kms.generate_presigned_download_url("orders/123/file.pdf", filename="notes.pdf")
    assert url == "https://example.invalid/presigned"

    s3_kms.delete("orders/123/file.pdf")
    fake_client.delete_object.assert_called_with(
        Bucket="acadly-private", Key="orders/123/file.pdf"
    )

    # Path traversal rejected
    with pytest.raises(HTTPException) as exc:
        s3_kms.save("../escape/secret.txt", b"bad")
    assert exc.value.status_code == 400

    # Missing AWS_S3_BUCKET fails safely with 503
    settings = Settings(storage_backend="s3", aws_s3_bucket=None)
    with pytest.raises(HTTPException) as exc503:
        get_storage_backend(settings)
    assert exc503.value.status_code == 503


def test_clamav_scanner_responses_and_unconfigured_fallback() -> None:
    unconf = UnconfiguredMalwareScanner().scan(b"data")
    assert unconf.status == FileScanStatus.PENDING_SCAN
    assert unconf.engine == "unconfigured"

    def _mock_sock(response_bytes: bytes):
        sock = MagicMock()
        sock.recv.return_value = response_bytes
        cm = MagicMock()
        cm.__enter__.return_value = sock
        cm.__exit__.return_value = False
        return cm

    scanner = ClamAVSocketScanner(host="clamd.local", port=3310, timeout_seconds=2.0)

    with patch("socket.create_connection", return_value=_mock_sock(b"stream: OK\0")):
        res = scanner.scan(b"clean")
        assert res.status == FileScanStatus.CLEAN

    with patch(
        "socket.create_connection",
        return_value=_mock_sock(b"stream: Eicar-Test-Signature FOUND\0"),
    ):
        res = scanner.scan(b"eicar")
        assert res.status == FileScanStatus.INFECTED

    with patch("socket.create_connection", side_effect=OSError("timed out")):
        res = scanner.scan(b"data")
        assert res.status == FileScanStatus.SCAN_FAILED


def test_redis_rate_limiter_enforces_429_and_handles_outages() -> None:
    fake_redis = _FakeRedisClient()
    rl = RedisSlidingWindowRateLimiter(
        key_prefix="test:rl", fail_closed=True, client=fake_redis
    )
    rl.check("user:1", limit=2, window_seconds=60)
    rl.check("user:1", limit=2, window_seconds=60)
    with pytest.raises(HTTPException) as exc429:
        rl.check("user:1", limit=2, window_seconds=60)
    assert exc429.value.status_code == 429

    rl.reset()
    rl.check("user:1", limit=2, window_seconds=60)

    # Broken Redis client: fail-closed -> 503
    broken = MagicMock()
    broken.pipeline.side_effect = ConnectionError("Redis unreachable")
    rl_closed = RedisSlidingWindowRateLimiter(
        key_prefix="test:rl", fail_closed=True, client=broken
    )
    with pytest.raises(HTTPException) as exc503:
        rl_closed.check("user:1", limit=2, window_seconds=60)
    assert exc503.value.status_code == 503

    # Broken Redis client: fail-open -> falls back to process-local memory limiter
    rl_open = RedisSlidingWindowRateLimiter(
        key_prefix="test:rl", fail_closed=False, client=broken
    )
    rl_open.check("user:2", limit=1, window_seconds=60)
    with pytest.raises(HTTPException) as exc_fallback_429:
        rl_open.check("user:2", limit=1, window_seconds=60)
    assert exc_fallback_429.value.status_code == 429

    # Ensure global proxy switches cleanly back to memory
    configure_rate_limiter_from_settings(Settings(rate_limit_backend="memory"))
    rate_limiter.reset()


def test_infected_upload_blocked_before_storage_save(tmp_path: Path) -> None:
    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="P11 Scan Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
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

    with session_local() as db:
        c = User(
            email="c_p11@example.com",
            full_name="Client P11",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v = User(
            email="v_p11@example.com",
            full_name="Vendor P11",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([c, v])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=c.id, role=RoleName.CLIENT.value),
                UserRole(user_id=v.id, role=RoleName.VENDOR.value),
            ]
        )
        vp = VendorProfile(
            user_id=v.id,
            display_name="Writer P11",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
        )
        cat = ServiceCategory(
            slug="p11-cat",
            name="Typing",
            default_pricing_model=PricingModel.FIXED.value,
            allowed_pricing_models=[PricingModel.FIXED.value],
            pricing_unit="ORDER",
            is_active=True,
        )
        db.add_all([vp, cat])
        db.flush()
        qr = QuotationRequest(
            client_user_id=c.id,
            vendor_profile_id=vp.id,
            service_category_id=cat.id,
            title="Scan Order",
            work_mode="DIGITAL",
            complexity_level="BASIC",
            deadline_at=datetime.now(UTC) + timedelta(days=3),
            status=QuotationRequestStatus.ACCEPTED.value,
            service_address="1 MG Road",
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
        order = Order(
            order_number=f"AW-P11-{uuid.uuid4().hex[:6].upper()}",
            quotation_request_id=qr.id,
            accepted_quotation_id=q.id,
            client_user_id=c.id,
            vendor_profile_id=vp.id,
            service_category_id=cat.id,
            title="Scan Order",
            work_mode="DIGITAL",
            requirements_snapshot={},
            pricing_snapshot={},
            currency="INR",
            agreed_amount=Decimal("200.00"),
            platform_commission_amount=Decimal("20.00"),
            writer_expected_earnings=Decimal("180.00"),
            status=OrderStatus.IN_PROGRESS.value,
            payment_status="SUCCEEDED",
            agreed_deadline_at=datetime.now(UTC) + timedelta(days=3),
        )
        db.add(order)
        db.commit()
        order_id = str(order.id)

    infected = ScanResult(
        status=FileScanStatus.INFECTED,
        engine="clamav",
        detail="Eicar FOUND",
        scanned_at=datetime.now(UTC),
    )
    mock_storage = MagicMock()
    with TestClient(app, raise_server_exceptions=False) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "c_p11@example.com", "password": "ClientPass12345"},
        )
        assert login.status_code == 200
        csrf = {"X-CSRF-Token": client.cookies["acadly_csrf_token"]}
        convs = client.get(f"/api/v1/orders/{order_id}/conversations").json()
        group_id = next(c for c in convs if c["channel"] == "CLIENT_VENDOR_ADMIN_GROUP")["id"]

        with (
            patch("app.api.v1.endpoints.chat.get_malware_scanner") as mock_get_scanner,
            patch("app.api.v1.endpoints.chat.get_storage_backend", return_value=mock_storage),
        ):
            mock_get_scanner.return_value.scan.return_value = infected
            res = client.post(
                f"/api/v1/conversations/{group_id}/files",
                data={"category": "ASSIGNMENT_BRIEF"},
                files={"file": ("evil.txt", b"safe-bytes-mocked-infected", "text/plain")},
                headers=csrf,
            )
            assert res.status_code == 422
            mock_storage.save.assert_not_called()

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_clamav_fragmented_malformed_and_interrupted_responses() -> None:
    def _mock_sock_chunks(chunks: list[bytes]):
        sock = MagicMock()
        sock.recv.side_effect = chunks
        cm = MagicMock()
        cm.__enter__.return_value = sock
        cm.__exit__.return_value = False
        return cm

    scanner = ClamAVSocketScanner(host="clamd.local", port=3310, timeout_seconds=2.0)

    # Fragmented CLEAN response across multiple recv() calls
    with patch("socket.create_connection", return_value=_mock_sock_chunks([b"stre", b"am: OK\0"])):
        assert scanner.scan(b"ok").status == FileScanStatus.CLEAN

    # Fragmented INFECTED response
    with patch(
        "socket.create_connection",
        return_value=_mock_sock_chunks([b"stream: Eicar-", b"Test-Signature FOUND\0"]),
    ):
        assert scanner.scan(b"bad").status == FileScanStatus.INFECTED

    # Interrupted response without terminator -> MUST be SCAN_FAILED (never CLEAN)
    with patch("socket.create_connection", return_value=_mock_sock_chunks([b"stream: OK", b""])):
        assert scanner.scan(b"trunc").status == FileScanStatus.SCAN_FAILED

    # Empty response -> SCAN_FAILED
    with patch("socket.create_connection", return_value=_mock_sock_chunks([b""])):
        assert scanner.scan(b"empty").status == FileScanStatus.SCAN_FAILED

    # Malformed unexpected response -> SCAN_FAILED
    with patch("socket.create_connection", return_value=_mock_sock_chunks([b"WEIRD: OK\0"])):
        assert scanner.scan(b"weird").status == FileScanStatus.SCAN_FAILED


def test_scan_upload_or_reject_policy_all_outcomes() -> None:
    from app.services.malware_scanner import scan_upload_or_reject

    dev_settings = Settings(app_env="development", malware_scan_enabled=False)
    enabled_settings = Settings(app_env="development", malware_scan_enabled=True)
    prod_settings = Settings(app_env="production", malware_scan_enabled=False)

    clean = ScanResult(FileScanStatus.CLEAN, "clamav", "ok", datetime.now(UTC))
    infected = ScanResult(FileScanStatus.INFECTED, "clamav", "FOUND", datetime.now(UTC))
    failed = ScanResult(FileScanStatus.SCAN_FAILED, "clamav", "down", datetime.now(UTC))
    pending = ScanResult(FileScanStatus.PENDING_SCAN, "unconfigured", "none", None)

    mock_scanner = MagicMock()
    mock_scanner.scan.return_value = clean
    assert scan_upload_or_reject(b"x", settings=enabled_settings, scanner=mock_scanner) == clean

    mock_scanner.scan.return_value = infected
    with pytest.raises(HTTPException) as exc422:
        scan_upload_or_reject(b"x", settings=enabled_settings, scanner=mock_scanner)
    assert exc422.value.status_code == 422

    mock_scanner.scan.return_value = failed
    with pytest.raises(HTTPException) as exc503:
        scan_upload_or_reject(b"x", settings=enabled_settings, scanner=mock_scanner)
    assert exc503.value.status_code == 503

    mock_scanner.scan.side_effect = RuntimeError("boom")
    with pytest.raises(HTTPException) as exc_boom:
        scan_upload_or_reject(b"x", settings=enabled_settings, scanner=mock_scanner)
    assert exc_boom.value.status_code == 503

    mock_scanner.scan.side_effect = None
    mock_scanner.scan.return_value = pending
    assert scan_upload_or_reject(b"x", settings=dev_settings, scanner=mock_scanner) == pending
    with pytest.raises(HTTPException) as exc_enabled:
        scan_upload_or_reject(b"x", settings=enabled_settings, scanner=mock_scanner)
    assert exc_enabled.value.status_code == 503
    with pytest.raises(HTTPException) as exc_prod:
        scan_upload_or_reject(b"x", settings=prod_settings, scanner=mock_scanner)
    assert exc_prod.value.status_code == 503


def test_media_upload_blocks_infected_and_scan_failed_without_saving(tmp_path: Path) -> None:
    from sqlalchemy import func, select

    from app.models.profile import MediaFile

    rate_limiter.reset()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    settings = Settings(
        app_name="P11 Media Scan Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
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

    with session_local() as db:
        u = User(
            email="u_media_p11@example.com",
            full_name="Media User",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add(u)
        db.flush()
        db.add(UserRole(user_id=u.id, role=RoleName.CLIENT.value))
        db.commit()

    mock_storage = MagicMock()
    infected = ScanResult(FileScanStatus.INFECTED, "clamav", "FOUND", datetime.now(UTC))
    failed = ScanResult(FileScanStatus.SCAN_FAILED, "clamav", "down", datetime.now(UTC))

    with TestClient(app, raise_server_exceptions=False) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "u_media_p11@example.com", "password": "ClientPass12345"},
        )
        assert login.status_code == 200
        csrf = {"X-CSRF-Token": client.cookies["acadly_csrf_token"]}

        with (
            patch(
                "app.api.v1.endpoints.media.scan_upload_or_reject",
                side_effect=HTTPException(422, "infected"),
            ),
            patch("app.api.v1.endpoints.media.get_storage_backend", return_value=mock_storage),
        ):
            r_inf = client.post(
                "/api/v1/media/upload",
                data={"purpose": "PORTFOLIO", "visibility": "PRIVATE"},
                files={"file": ("doc.txt", b"hello world", "text/plain")},
                headers=csrf,
            )
            assert r_inf.status_code == 422

        with (
            patch("app.services.malware_scanner.get_malware_scanner") as mock_get,
            patch("app.api.v1.endpoints.media.get_storage_backend", return_value=mock_storage),
        ):
            mock_get.return_value.scan.return_value = infected
            r_inf2 = client.post(
                "/api/v1/media/upload",
                data={"purpose": "PORTFOLIO", "visibility": "PRIVATE"},
                files={"file": ("doc.txt", b"hello world", "text/plain")},
                headers=csrf,
            )
            assert r_inf2.status_code == 422

            mock_get.return_value.scan.return_value = failed
            r_fail = client.post(
                "/api/v1/media/upload",
                data={"purpose": "PORTFOLIO", "visibility": "PRIVATE"},
                files={"file": ("doc.txt", b"hello world", "text/plain")},
                headers=csrf,
            )
            assert r_fail.status_code == 503

        mock_storage.save.assert_not_called()

    with session_local() as db:
        assert db.scalar(select(func.count(MediaFile.id))) == 0

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
