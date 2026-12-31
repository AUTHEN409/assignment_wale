"""Deterministic isolated SQLite server for Phase 14 Playwright Browser E2E tests.

Runs ONLY against a fresh temporary SQLite database in memory/tempdir.
Never touches .env, production databases, or external services.
"""

from __future__ import annotations

import os
import secrets
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import app.models  # noqa: E402, F401
from app.core.auth_crypto import hash_password  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.admin_ops import PlatformAnnouncement  # noqa: E402
from app.models.auth import RoleName, User, UserRole  # noqa: E402
from app.models.location import ServiceArea  # noqa: E402
from app.models.manual_payment import ManualPaymentSettings  # noqa: E402
from app.models.pricing import (  # noqa: E402
    PlatformPricingPolicy,
    PolicyScope,
    PricingModel,
    ServiceCategory,
    VendorServicePricing,
    WorkMode,
)
from app.models.profile import (  # noqa: E402
    LanguageProficiency,
    VendorLanguage,
    VendorProfile,
    VendorProfileStatus,
)


def build_e2e_app():
    tmp_dir = tempfile.mkdtemp(prefix="acadly_e2e_")
    db_path = Path(tmp_dir) / "e2e.db"
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=engine)
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with session_local() as db:
        admin = User(
            email="e2e-admin@example.com",
            full_name="E2E Admin",
            password_hash=hash_password("AdminPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        client = User(
            email="e2e-client@example.com",
            full_name="Aarav Verma",
            password_hash=hash_password("ClientPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v_hi = User(
            email="e2e-hindi-writer@example.com",
            full_name="Ananya Hindi",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        v_en = User(
            email="e2e-english-writer@example.com",
            full_name="Rohan English",
            password_hash=hash_password("VendorPass12345"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add_all([admin, client, v_hi, v_en])
        db.flush()
        db.add_all(
            [
                UserRole(user_id=admin.id, role=RoleName.ADMIN.value, admin_subrole="SUPER_ADMIN"),
                UserRole(user_id=client.id, role=RoleName.CLIENT.value),
                UserRole(user_id=v_hi.id, role=RoleName.VENDOR.value),
                UserRole(user_id=v_en.id, role=RoleName.VENDOR.value),
            ]
        )

        vp_hi = VendorProfile(
            user_id=v_hi.id,
            display_name="Ananya Hindi Specialist",
            headline="Hindi Academic Support",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
            service_city="Indore",
        )
        vp_en = VendorProfile(
            user_id=v_en.id,
            display_name="Rohan English Specialist",
            headline="English Academic Support",
            status=VendorProfileStatus.VERIFIED.value,
            is_publicly_visible=True,
            is_available=True,
            service_city="Indore",
        )
        area = ServiceArea(
            name="Indore Central",
            city="Indore",
            state="Madhya Pradesh",
            pin_codes=["452001", "452010"],
            is_active=True,
        )
        cat = ServiceCategory(
            slug="formatting",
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
        pay_settings = ManualPaymentSettings(
            is_enabled=True,
            accepted_methods=["UPI"],
            upi_id="acadly.e2e@upi",
            upi_display_name="Assignment Wale E2E",
            instructions="Send manual UPI payment for E2E verification.",
        )
        ann = PlatformAnnouncement(
            title="E2E Indore Service Notice",
            body="Operations are active across Indore with manual payment verification.",
            target_audience="ALL",
            is_active=True,
            created_by_user_id=admin.id,
        )
        db.add_all([vp_hi, vp_en, area, cat, policy, pay_settings, ann])
        db.flush()

        db.add_all(
            [
                VendorLanguage(
                    vendor_profile_id=vp_hi.id,
                    language="Hindi",
                    proficiency=LanguageProficiency.NATIVE.value,
                ),
                VendorLanguage(
                    vendor_profile_id=vp_en.id,
                    language="English",
                    proficiency=LanguageProficiency.FLUENT.value,
                ),
                VendorServicePricing(
                    vendor_profile_id=vp_hi.id,
                    service_category_id=cat.id,
                    work_mode=WorkMode.BOTH.value,
                    pricing_model=PricingModel.FIXED.value,
                    base_price=Decimal("500.00"),
                    rate_per_unit=Decimal("0.00"),
                    minimum_order_amount=Decimal("100.00"),
                    complexity_surcharges={"BASIC": "0.00"},
                    urgency_surcharges={"STANDARD": "0.00"},
                    is_active=True,
                ),
                VendorServicePricing(
                    vendor_profile_id=vp_en.id,
                    service_category_id=cat.id,
                    work_mode=WorkMode.BOTH.value,
                    pricing_model=PricingModel.FIXED.value,
                    base_price=Decimal("500.00"),
                    rate_per_unit=Decimal("0.00"),
                    minimum_order_amount=Decimal("100.00"),
                    complexity_surcharges={"BASIC": "0.00"},
                    urgency_surcharges={"STANDARD": "0.00"},
                    is_active=True,
                ),
            ]
        )
        db.commit()

    settings = Settings(
        app_name="Acadly E2E API",
        app_env="development",
        log_level="WARNING",
        jwt_secret_key=secrets.token_urlsafe(32),
        cookie_secure=False,
        cors_allowed_origins="http://127.0.0.1:3014,http://localhost:3014",
        storage_backend="local",
        storage_local_root=tmp_dir,
        rate_limit_login_max=100,
    )
    fastapi_app = create_app(settings=settings)

    def _get_db():
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_settings] = lambda: settings
    fastapi_app.dependency_overrides[get_db] = _get_db
    return fastapi_app


if __name__ == "__main__":
    port = int(os.environ.get("E2E_BACKEND_PORT", "8014"))
    uvicorn.run(build_e2e_app(), host="127.0.0.1", port=port, log_level="warning")
