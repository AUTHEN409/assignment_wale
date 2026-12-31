"""Repeatable local performance & query-count benchmark for Assignment Wale.

Uses an isolated temporary SQLite database (never touches .env or production DBs).
Separates local single-node SQLite measurements from staging PostgreSQL expectations.
"""

from __future__ import annotations

import secrets
import statistics
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import app.models  # noqa: E402, F401
from app.core.auth_crypto import hash_password  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.auth import RoleName, User, UserRole  # noqa: E402
from app.models.location import ServiceArea  # noqa: E402
from app.models.manual_payment import (  # noqa: E402
    ManualPayment,
    ManualPaymentMethod,
    ManualPaymentStatus,
)
from app.models.order import Order, OrderStatus  # noqa: E402
from app.models.pricing import (  # noqa: E402
    PlatformPricingPolicy,
    PolicyScope,
    PricingModel,
    Quotation,
    QuotationRequest,
    QuotationRequestStatus,
    QuotationStatus,
    ServiceCategory,
)
from app.models.profile import (  # noqa: E402
    LanguageProficiency,
    VendorLanguage,
    VendorProfile,
    VendorProfileStatus,
)
from app.models.review import OrderReview  # noqa: E402
from app.services.accounting import (  # noqa: E402
    post_order_completed_entry,
    post_payment_verified_entry,
)


def _pct(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(round((p / 100.0) * (len(sorted_vals) - 1))))
    return round(sorted_vals[idx], 2)


def run_benchmark() -> None:
    tmp_dir = tempfile.mkdtemp(prefix="acadly_perf_")
    db_path = Path(tmp_dir) / "perf.db"
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    query_count = 0
    query_lock = threading.Lock()

    @event.listens_for(engine, "before_cursor_execute")
    def _count_query(*_args, **_kwargs) -> None:
        nonlocal query_count
        with query_lock:
            query_count += 1

    # Seed representative dataset: 20 writers, 10 clients, 40 completed orders + payments + reviews
    with session_local() as db:
        admin = User(
            email="perf-admin@example.com",
            full_name="Perf Admin",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add(admin)
        db.flush()
        db.add(UserRole(user_id=admin.id, role=RoleName.ADMIN.value))

        area = ServiceArea(
            name="Indore Central",
            city="Indore",
            state="Madhya Pradesh",
            pin_codes=["452001", "452010"],
            is_active=True,
        )
        cat = ServiceCategory(
            slug="perf-svc",
            name="Formatting",
            default_pricing_model=PricingModel.FIXED.value,
            allowed_pricing_models=[PricingModel.FIXED.value],
            pricing_unit="ORDER",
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
            enabled_pricing_models=[PricingModel.FIXED.value],
            default_quote_validity_hours=48,
            is_active=True,
        )
        db.add_all([area, cat, policy])
        db.flush()

        clients = []
        for i in range(10):
            u = User(
                email=f"perf-c{i}@example.com",
                full_name=f"Client {i}",
                password_hash=hash_password("ClientPass12345"),
                is_active=True,
                is_email_verified=True,
                onboarding_completed=True,
            )
            db.add(u)
            db.flush()
            db.add(UserRole(user_id=u.id, role=RoleName.CLIENT.value))
            clients.append(u)

        writers = []
        for i in range(20):
            u = User(
                email=f"perf-v{i}@example.com",
                full_name=f"Writer {i}",
                password_hash=hash_password("VendorPass12345"),
                is_active=True,
                is_email_verified=True,
                onboarding_completed=True,
            )
            db.add(u)
            db.flush()
            db.add(UserRole(user_id=u.id, role=RoleName.VENDOR.value))
            vp = VendorProfile(
                user_id=u.id,
                display_name=f"Writer {i}",
                headline="Academic specialist",
                status=VendorProfileStatus.VERIFIED.value,
                is_publicly_visible=True,
                is_available=True,
                service_city="Indore",
            )
            db.add(vp)
            db.flush()
            db.add(
                VendorLanguage(
                    vendor_profile_id=vp.id,
                    language="English" if i % 2 == 0 else "Hindi",
                    proficiency=LanguageProficiency.FLUENT.value,
                )
            )
            writers.append(vp)

        for i in range(40):
            c = clients[i % len(clients)]
            vp = writers[i % len(writers)]
            qr = QuotationRequest(
                client_user_id=c.id,
                vendor_profile_id=vp.id,
                service_category_id=cat.id,
                writing_language="ENGLISH" if i % 2 == 0 else "HINDI",
                title=f"Perf Order {i}",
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
            order = Order(
                order_number=f"AW-PERF-{i:04d}",
                quotation_request_id=qr.id,
                accepted_quotation_id=q.id,
                client_user_id=c.id,
                vendor_profile_id=vp.id,
                service_category_id=cat.id,
                writing_language="ENGLISH" if i % 2 == 0 else "HINDI",
                title=f"Perf Order {i}",
                work_mode="DIGITAL",
                requirements_snapshot={},
                pricing_snapshot={},
                currency="INR",
                agreed_amount=Decimal("500.00"),
                platform_commission_amount=Decimal("50.00"),
                writer_expected_earnings=Decimal("450.00"),
                status=OrderStatus.COMPLETED.value,
                payment_status="SUCCEEDED",
                agreed_deadline_at=datetime.now(UTC) + timedelta(days=5),
            )
            db.add(order)
            db.flush()
            pay = ManualPayment(
                order_id=order.id,
                client_user_id=c.id,
                payment_method=ManualPaymentMethod.UPI.value,
                amount=Decimal("500.00"),
                currency="INR",
                transaction_reference=f"PERFUTR{i:06d}",
                status=ManualPaymentStatus.SUCCEEDED.value,
                submitted_at=datetime.now(UTC),
            )
            db.add(pay)
            db.flush()
            post_payment_verified_entry(db, payment=pay, order=order, admin_user_id=admin.id)
            post_order_completed_entry(db, order=order, actor_user_id=admin.id)
            if i < 20:
                db.add(
                    OrderReview(
                        order_id=order.id,
                        client_user_id=c.id,
                        vendor_profile_id=vp.id,
                        rating=4 + (i % 2),
                        comment="Solid work",
                    )
                )
        db.commit()
        first_writer_id = str(writers[0].id)

    settings = Settings(
        app_name="Acadly Perf",
        app_env="test",
        log_level="ERROR",
        jwt_secret_key=secrets.token_urlsafe(32),
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=tmp_dir,
        rate_limit_login_max=1000,
        rate_limit_public_discovery_max=10000,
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
        # 1. Single-request query counts & baseline latency
        rate_limiter.reset()
        login_admin = client.post(
            "/api/v1/auth/login",
            json={"email": "perf-admin@example.com", "password": "AdminPass12345"},
        )
        assert login_admin.status_code == 200
        admin_cookies = dict(client.cookies)

        client.cookies.clear()
        login_c = client.post(
            "/api/v1/auth/login",
            json={"email": "perf-c0@example.com", "password": "ClientPass12345"},
        )
        assert login_c.status_code == 200
        client_cookies = dict(client.cookies)

        print("ENDPOINT | QUERIES | P50_MS | P95_MS | P99_MS | AVG_MS | ERR")
        endpoints = [
            ("GET /api/v1/health", "/api/v1/health", {}),
            ("GET /api/v1/writers", "/api/v1/writers?page=1&page_size=20", {}),
            ("GET /api/v1/writers/{id}", f"/api/v1/writers/{first_writer_id}", {}),
            ("GET /api/v1/writers/{id}/reviews", f"/api/v1/writers/{first_writer_id}/reviews", {}),
            ("GET /api/v1/client/orders", "/api/v1/client/orders", client_cookies),
            ("GET /api/v1/admin/overview", "/api/v1/admin/overview", admin_cookies),
            (
                "GET /api/v1/analytics/admin/finance",
                "/api/v1/analytics/admin/finance",
                admin_cookies,
            ),
        ]
        for label, path, ck in endpoints:
            client.cookies.clear()
            client.cookies.update(ck)
            # Warmup + measure query count once
            with query_lock:
                query_count = 0
            r0 = client.get(path)
            qc = query_count
            errs = 0 if r0.status_code == 200 else 1
            times = []
            for _ in range(15):
                t0 = time.perf_counter()
                r = client.get(path)
                times.append((time.perf_counter() - t0) * 1000)
                if r.status_code != 200:
                    errs += 1
            times.sort()
            print(
                f"{label:38s} | {qc:7d} | {_pct(times, 50):6.2f} | {_pct(times, 95):6.2f} "
                f"| {_pct(times, 99):6.2f} | {statistics.mean(times):6.2f} | {errs}"
            )

        # 2. Controlled concurrency sweep on public writer discovery
        print("\nCONCURRENCY | TOTAL_REQ | RPS | P50_MS | P95_MS | P99_MS | ERR")
        for workers, total_req in ((1, 20), (5, 30), (10, 40), (25, 50)):
            rate_limiter.reset()
            latencies: list[float] = []
            errors = 0
            lat_lock = threading.Lock()

            def _hit(
                _i: int,
                _lock: threading.Lock = lat_lock,
                _lats: list[float] = latencies,
            ) -> None:
                nonlocal errors
                t0 = time.perf_counter()
                with TestClient(app) as tc:
                    resp = tc.get("/api/v1/writers?page=1&page_size=20")
                dt = (time.perf_counter() - t0) * 1000
                with _lock:
                    _lats.append(dt)
                    if resp.status_code != 200:
                        errors += 1

            t_start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(_hit, range(total_req)))
            elapsed = time.perf_counter() - t_start
            latencies.sort()
            rps = round(total_req / max(elapsed, 0.001), 1)
            print(
                f"{workers:11d} | {total_req:9d} | {rps:5.1f} | {_pct(latencies, 50):6.2f} "
                f"| {_pct(latencies, 95):6.2f} | {_pct(latencies, 99):6.2f} | {errors}"
            )

    engine.dispose()


if __name__ == "__main__":
    run_benchmark()
