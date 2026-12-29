"""Phase 4 tests: public writer discovery, search, filters, sorting, visibility & security."""

from __future__ import annotations

from collections.abc import Generator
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
from app.models.auth import User
from app.models.profile import (
    MediaFile,
    MediaPurpose,
    VendorEducation,
    VendorLanguage,
    VendorPortfolioItem,
    VendorProfile,
    VendorProfileStatus,
    VendorSample,
    VendorSubject,
    VisibilityScope,
)

VALID_PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture()
def market_env(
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
        app_name="Acadly Market Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
        rate_limit_public_discovery_max=60,
        rate_limit_public_discovery_window_seconds=60,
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
        yield client, session_local, settings

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get("acadly_csrf_token")
    assert token
    return {"X-CSRF-Token": token}


def _seed_vendor(
    db: Session,
    *,
    email: str,
    name: str,
    headline: str,
    bio: str,
    exp: float,
    available: bool,
    status: VendorProfileStatus,
    visible: bool,
    subjects: list[str],
    languages: list[tuple[str, str]],
    work_prefs: list[str],
    qualification: str = "M.Sc.",
    degree: str = "Physics",
    storage_root: Path | None = None,
) -> dict[str, str]:
    user = User(
        email=email,
        full_name=name,
        password_hash=hash_password("StrongPass123"),
        is_active=True,
        is_email_verified=True,
        onboarding_completed=True,
    )
    db.add(user)
    db.flush()

    profile = VendorProfile(
        user_id=user.id,
        display_name=name,
        headline=headline,
        bio=bio,
        country="India",
        city="Pune",
        total_experience_years=exp,
        experience_description=f"{exp} years in academic writing.",
        work_preferences=work_prefs,
        is_available=available,
        status=status.value,
        rejection_reason="INTERNAL_SECRET_NOTE" if status == VendorProfileStatus.REJECTED else None,
        is_publicly_visible=visible,
        timezone="Asia/Kolkata",
        preferred_working_hours="18:00-22:00",
    )
    db.add(profile)
    db.flush()

    db.add(
        VendorEducation(
            vendor_profile_id=profile.id,
            qualification=qualification,
            degree_course=degree,
            institution="State University",
            field_of_study=degree,
            start_year=2019,
            completion_year=2022,
        )
    )
    for subj in subjects:
        db.add(VendorSubject(vendor_profile_id=profile.id, subject=subj))
    for lang, prof in languages:
        db.add(VendorLanguage(vendor_profile_id=profile.id, language=lang, proficiency=prof))

    pub_media_id = ""
    priv_media_id = ""
    if storage_root:
        storage_root.mkdir(parents=True, exist_ok=True)
        pub_key = f"sample/{user.id}/public.pdf"
        priv_key = f"sample/{user.id}/private.pdf"
        (storage_root / pub_key).parent.mkdir(parents=True, exist_ok=True)
        (storage_root / pub_key).write_bytes(VALID_PDF)
        (storage_root / priv_key).write_bytes(VALID_PDF)

        pub_m = MediaFile(
            owner_user_id=user.id,
            storage_backend="local",
            storage_key=pub_key,
            original_filename="public.pdf",
            mime_type="application/pdf",
            file_size_bytes=len(VALID_PDF),
            sha256_checksum="a" * 64,
            purpose=MediaPurpose.SAMPLE.value,
            visibility=VisibilityScope.PUBLIC.value,
        )
        priv_m = MediaFile(
            owner_user_id=user.id,
            storage_backend="local",
            storage_key=priv_key,
            original_filename="private.pdf",
            mime_type="application/pdf",
            file_size_bytes=len(VALID_PDF),
            sha256_checksum="b" * 64,
            purpose=MediaPurpose.SAMPLE.value,
            visibility=VisibilityScope.PRIVATE.value,
        )
        db.add_all([pub_m, priv_m])
        db.flush()
        pub_media_id = str(pub_m.id)
        priv_media_id = str(priv_m.id)

        db.add(
            VendorPortfolioItem(
                vendor_profile_id=profile.id,
                title="Public Portfolio Work",
                category="Research",
                media_file_id=pub_m.id,
                visibility=VisibilityScope.PUBLIC.value,
            )
        )
        db.add(
            VendorPortfolioItem(
                vendor_profile_id=profile.id,
                title="Private Portfolio Work",
                category="Draft",
                media_file_id=priv_m.id,
                visibility=VisibilityScope.PRIVATE.value,
            )
        )
        db.add(
            VendorSample(
                vendor_profile_id=profile.id,
                title="Public Handwriting Sample",
                sample_type="HANDWRITTEN",
                language="English",
                subject=subjects[0] if subjects else None,
                media_file_id=pub_m.id,
                visibility=VisibilityScope.PUBLIC.value,
            )
        )
        db.add(
            VendorSample(
                vendor_profile_id=profile.id,
                title="Private Digital Sample",
                sample_type="DIGITAL",
                language="English",
                subject=subjects[0] if subjects else None,
                media_file_id=priv_m.id,
                visibility=VisibilityScope.PRIVATE.value,
            )
        )

    db.commit()
    return {
        "user_id": str(user.id),
        "vendor_id": str(profile.id),
        "pub_media_id": pub_media_id,
        "priv_media_id": priv_media_id,
    }


def test_discovery_search_filters_sorting_pagination_and_privacy(market_env) -> None:
    client, session_local, settings = market_env
    root = Path(settings.storage_local_root)
    with session_local() as db:
        v1 = _seed_vendor(
            db,
            email="alpha@example.com",
            name="Aanya Verma",
            headline="Physics & Calculus Tutor",
            bio="Detailed academic notes specialist.",
            exp=5.0,
            available=True,
            status=VendorProfileStatus.VERIFIED,
            visible=True,
            subjects=["Physics", "Mathematics"],
            languages=[("English", "FLUENT"), ("Hindi", "NATIVE")],
            work_prefs=["HANDWRITTEN_WORK", "TUTORING"],
            qualification="M.Sc.",
            degree="Physics",
            storage_root=root,
        )
        _seed_vendor(
            db,
            email="beta@example.com",
            name="Rohan Kapoor",
            headline="Economics Editor",
            bio="Structured formatting and editing.",
            exp=2.0,
            available=False,
            status=VendorProfileStatus.DRAFT,
            visible=True,
            subjects=["Economics"],
            languages=[("English", "CONVERSATIONAL")],
            work_prefs=["EDITING", "FORMATTING"],
            qualification="B.A.",
            degree="Economics",
        )
        v_hidden = _seed_vendor(
            db,
            email="hidden@example.com",
            name="Hidden Writer",
            headline="Secret",
            bio="Should never appear.",
            exp=10.0,
            available=True,
            status=VendorProfileStatus.VERIFIED,
            visible=False,
            subjects=["Physics"],
            languages=[("English", "NATIVE")],
            work_prefs=["HANDWRITTEN_WORK"],
        )
        v_suspended = _seed_vendor(
            db,
            email="suspended@example.com",
            name="Suspended Writer",
            headline="Blocked",
            bio="Should never appear.",
            exp=8.0,
            available=True,
            status=VendorProfileStatus.SUSPENDED,
            visible=True,
            subjects=["Physics"],
            languages=[("English", "NATIVE")],
            work_prefs=["HANDWRITTEN_WORK"],
        )

    # Listing excludes hidden and suspended
    res = client.get("/api/v1/writers")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 2
    names = [item["display_name"] for item in body["items"]]
    assert "Aanya Verma" in names and "Rohan Kapoor" in names
    assert "Hidden Writer" not in names and "Suspended Writer" not in names

    # Private fields never leaked in public response
    raw = res.text
    assert "alpha@example.com" not in raw
    assert v1["user_id"] not in raw
    assert "INTERNAL_SECRET_NOTE" not in raw

    # Search by name, subject, language, education
    assert client.get("/api/v1/writers?search=aanya").json()["total"] == 1
    assert client.get("/api/v1/writers?search=physics").json()["total"] == 1
    assert client.get("/api/v1/writers?search=hindi").json()["total"] == 1
    assert client.get("/api/v1/writers?search=economics").json()["total"] == 1

    # Combined filters
    combo = client.get(
        "/api/v1/writers?subject=Physics&language=English&work_type=HANDWRITTEN_WORK"
        "&availability=AVAILABLE&verified=true&min_experience=3&qualification=M.Sc."
    )
    assert combo.status_code == 200
    assert combo.json()["total"] == 1
    assert combo.json()["items"][0]["is_verified"] is True

    # Sorting & pagination
    asc = client.get("/api/v1/writers?sort=experience_asc&page=1&page_size=1").json()
    assert asc["items"][0]["display_name"] == "Rohan Kapoor"
    assert asc["total_pages"] == 2

    desc = client.get("/api/v1/writers?sort=name_desc").json()
    assert desc["items"][0]["display_name"] == "Rohan Kapoor"

    # Invalid query params rejected
    assert client.get("/api/v1/writers?min_experience=5&max_experience=2").status_code == 422
    assert client.get("/api/v1/writers?page_size=999").status_code == 422

    # Hidden & suspended return 404 on detail endpoint
    assert client.get(f"/api/v1/writers/{v_hidden['vendor_id']}").status_code == 404
    assert client.get(f"/api/v1/writers/{v_suspended['vendor_id']}").status_code == 404

    # Detail respects portfolio & sample visibility
    detail = client.get(f"/api/v1/writers/{v1['vendor_id']}")
    assert detail.status_code == 200
    d_body = detail.json()
    assert len(d_body["portfolio_items"]) == 1
    assert d_body["portfolio_items"][0]["title"] == "Public Portfolio Work"
    assert len(d_body["handwriting_samples"]) == 1
    assert d_body["digital_samples"] == []

    # Public media endpoint allows PUBLIC and blocks PRIVATE
    pub_media = client.get(f"/api/v1/writers/media/{v1['pub_media_id']}")
    assert pub_media.status_code == 200
    assert pub_media.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/api/v1/writers/media/{v1['priv_media_id']}").status_code == 404

    # Filter options endpoint works
    opts = client.get("/api/v1/writers/filters")
    assert opts.status_code == 200
    assert "Physics" in opts.json()["subjects"]


def test_vendor_visibility_settings_auth_idor_and_immediate_hide(market_env) -> None:
    client, _, _ = market_env

    # Unauthenticated blocked
    assert client.get("/api/v1/vendor/profile/visibility").status_code == 401

    # Register vendor 1 and create profile
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Vis Vendor",
                "email": "visvendor@example.com",
                "password": "StrongPassword123",
                "role": "VENDOR",
            },
        ).status_code
        == 201
    )
    vp = client.post(
        "/api/v1/vendor/profile",
        json={"display_name": "Visible Writer"},
        headers=_csrf(client),
    )
    assert vp.status_code == 201
    vendor_id = vp.json()["id"]
    assert client.get("/api/v1/writers").json()["total"] == 1

    # Disable public visibility -> immediately removed from discovery & detail returns 404
    hide = client.put(
        "/api/v1/vendor/profile/visibility",
        json={
            "is_publicly_visible": False,
            "public_sections": {"education": False},
        },
        headers=_csrf(client),
    )
    assert hide.status_code == 200
    assert client.get("/api/v1/writers").json()["total"] == 0
    assert client.get(f"/api/v1/writers/{vendor_id}").status_code == 404

    # Logout and confirm CLIENT cannot access vendor visibility endpoint
    client.post("/api/v1/auth/logout", headers=_csrf(client))
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Some Client",
                "email": "someclient@example.com",
                "password": "StrongPassword123",
                "role": "CLIENT",
            },
        ).status_code
        == 201
    )
    assert client.get("/api/v1/vendor/profile/visibility").status_code == 403


def test_public_discovery_rate_limiting(market_env) -> None:
    client, _, settings = market_env
    rate_limiter.reset()
    for _ in range(settings.rate_limit_public_discovery_max):
        assert client.get("/api/v1/writers").status_code == 200
    assert client.get("/api/v1/writers").status_code == 429
