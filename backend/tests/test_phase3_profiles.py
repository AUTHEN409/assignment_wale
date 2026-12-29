"""Phase 3 tests: client/vendor profiles, media security, completion, and verification."""

from __future__ import annotations

from collections.abc import Generator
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
from app.models.profile import VendorVerificationLog

VALID_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00"
    b"\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)
VALID_PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture()
def profile_env(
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
        app_name="Acadly Profile Test",
        app_env="test",
        log_level="WARNING",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long!",
        cookie_secure=False,
        storage_backend="local",
        storage_local_root=str(tmp_path / "uploads"),
        max_profile_photo_bytes=1024 * 1024,
        max_document_file_bytes=2 * 1024 * 1024,
        rate_limit_register_max=50,
        rate_limit_login_max=50,
        rate_limit_media_upload_max=50,
        rate_limit_verification_submit_max=10,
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


def _register(client: TestClient, email: str, role: str) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Person",
            "email": email,
            "password": "StrongPassword123",
            "role": role,
        },
    )
    assert res.status_code == 201, res.text


def _seed_and_login_admin(client: TestClient, session_local: sessionmaker[Session]) -> None:
    with session_local() as db:
        admin = User(
            email="admin@example.com",
            full_name="Platform Admin",
            password_hash=hash_password("AdminStrongPass99"),
            is_active=True,
            is_email_verified=True,
            onboarding_completed=True,
        )
        db.add(admin)
        db.flush()
        db.add(UserRole(user_id=admin.id, role=RoleName.ADMIN.value, admin_subrole="SUPER_ADMIN"))
        db.commit()
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminStrongPass99"},
    )
    assert res.status_code == 200


def test_client_profile_crud_completion_and_photo(profile_env) -> None:
    client, _, _ = profile_env
    _register(client, "client1@example.com", "CLIENT")

    # Cannot access vendor profile endpoints
    assert client.get("/api/v1/vendor/profile").status_code == 403

    created = client.post(
        "/api/v1/client/profile",
        json={"display_name": "Aarav Sharma"},
        headers=_csrf(client),
    )
    assert created.status_code == 201
    assert created.json()["completion_percentage"] == 20
    assert created.json()["is_complete"] is False

    # Duplicate creation blocked
    dup = client.post(
        "/api/v1/client/profile",
        json={"display_name": "Duplicate"},
        headers=_csrf(client),
    )
    assert dup.status_code == 409

    # Update remaining text fields
    patched = client.patch(
        "/api/v1/client/profile",
        json={
            "phone_number": "+91-9999999999",
            "country": "India",
            "city": "Pune",
            "preferred_language": "English",
            "bio": "Undergraduate student preparing research notes.",
        },
        headers=_csrf(client),
    )
    assert patched.status_code == 200
    assert patched.json()["completion_percentage"] == 80

    # Upload valid PNG photo -> 100% complete
    upload = client.post(
        "/api/v1/client/profile/photo",
        files={"file": ("avatar.png", VALID_PNG, "image/png")},
        headers=_csrf(client),
    )
    assert upload.status_code == 200
    assert upload.json()["completion_percentage"] == 100
    assert upload.json()["is_complete"] is True
    photo_id = upload.json()["photo_media_id"]
    assert photo_id

    # Owner can fetch private photo
    fetched = client.get(f"/api/v1/media/{photo_id}/content")
    assert fetched.status_code == 200
    assert fetched.headers["x-content-type-options"] == "nosniff"

    # Remove photo drops completion back to 80%
    removed = client.delete("/api/v1/client/profile/photo", headers=_csrf(client))
    assert removed.status_code == 200
    assert removed.json()["photo_media_id"] is None
    assert removed.json()["completion_percentage"] == 80


def test_media_upload_validation_and_private_access_security(profile_env) -> None:
    client, _, _ = profile_env
    _register(client, "owner@example.com", "VENDOR")

    # Executable rejected
    bad_exe = client.post(
        "/api/v1/media/upload",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        data={"purpose": "SAMPLE", "visibility": "PRIVATE"},
        headers=_csrf(client),
    )
    assert bad_exe.status_code == 400

    # Spoofed PNG magic bytes rejected
    spoofed = client.post(
        "/api/v1/media/upload",
        files={"file": ("fake.png", b"NOT A PNG FILE", "image/png")},
        data={"purpose": "PROFILE_PHOTO", "visibility": "PRIVATE"},
        headers=_csrf(client),
    )
    assert spoofed.status_code == 400

    # Valid private PDF sample upload succeeds
    ok = client.post(
        "/api/v1/media/upload",
        files={"file": ("sample.pdf", VALID_PDF, "application/pdf")},
        data={"purpose": "SAMPLE", "visibility": "PRIVATE"},
        headers=_csrf(client),
    )
    assert ok.status_code == 201
    media_id = ok.json()["id"]

    # Another user cannot read or delete private file (IDOR protection)
    client.post("/api/v1/auth/logout", headers=_csrf(client))
    _register(client, "stranger@example.com", "CLIENT")
    assert client.get(f"/api/v1/media/{media_id}/content").status_code == 403
    assert client.delete(f"/api/v1/media/{media_id}", headers=_csrf(client)).status_code == 403


def test_vendor_full_lifecycle_idor_and_admin_verification_workflow(profile_env) -> None:
    client, session_local, _ = profile_env
    _register(client, "vendor1@example.com", "VENDOR")

    # Cannot access client profile endpoints
    assert client.get("/api/v1/client/profile").status_code == 403

    # Create vendor profile; attempt mass-assignment of status=VERIFIED (must be ignored)
    created = client.post(
        "/api/v1/vendor/profile",
        json={
            "display_name": "Priya Nair",
            "headline": "Physics & Calculus Specialist",
            "bio": "Experienced postgraduate tutor specializing in STEM problem solving.",
            "country": "India",
            "city": "Bengaluru",
            "work_preferences": ["DIGITAL_TYPING", "TUTORING"],
            "status": "VERIFIED",
        },
        headers=_csrf(client),
    )
    assert created.status_code == 201
    vendor_profile_id = created.json()["id"]
    assert created.json()["status"] == "INCOMPLETE"

    # Submitting incomplete profile fails
    early_submit = client.post(
        "/api/v1/vendor/profile/submit-verification", headers=_csrf(client)
    )
    assert early_submit.status_code == 400

    # Upload profile photo
    assert (
        client.post(
            "/api/v1/vendor/profile/photo",
            files={"file": ("me.png", VALID_PNG, "image/png")},
            headers=_csrf(client),
        ).status_code
        == 200
    )

    # Invalid education year range rejected
    bad_edu = client.post(
        "/api/v1/vendor/profile/education",
        json={
            "qualification": "M.Sc.",
            "degree_course": "Physics",
            "institution": "IISc",
            "field_of_study": "Physics",
            "start_year": 2024,
            "completion_year": 2020,
            "currently_studying": False,
        },
        headers=_csrf(client),
    )
    assert bad_edu.status_code == 422

    # Valid education record
    edu = client.post(
        "/api/v1/vendor/profile/education",
        json={
            "qualification": "M.Sc.",
            "degree_course": "Physics",
            "institution": "IISc",
            "field_of_study": "Applied Physics",
            "start_year": 2022,
            "completion_year": 2024,
            "currently_studying": False,
        },
        headers=_csrf(client),
    )
    assert edu.status_code == 201
    edu_id = edu.json()["id"]

    # Subjects & Languages
    assert (
        client.put(
            "/api/v1/vendor/profile/subjects",
            json={"subjects": [{"subject": "Physics"}, {"subject": "Mathematics"}]},
            headers=_csrf(client),
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/api/v1/vendor/profile/languages",
            json={"languages": [{"language": "English", "proficiency": "FLUENT"}]},
            headers=_csrf(client),
        ).status_code
        == 200
    )

    # Portfolio & Sample
    sample_media = client.post(
        "/api/v1/media/upload",
        files={"file": ("notes.pdf", VALID_PDF, "application/pdf")},
        data={"purpose": "SAMPLE", "visibility": "PRIVATE"},
        headers=_csrf(client),
    )
    assert sample_media.status_code == 201
    sample_res = client.post(
        "/api/v1/vendor/profile/samples",
        json={
            "title": "Mechanics Notes",
            "sample_type": "DIGITAL",
            "language": "English",
            "subject": "Physics",
            "media_file_id": sample_media.json()["id"],
            "visibility": "PRIVATE",
        },
        headers=_csrf(client),
    )
    assert sample_res.status_code == 201

    # Availability -> completion should now be 100%, status still DRAFT (never auto-verified!)
    avail = client.put(
        "/api/v1/vendor/profile/availability",
        json={
            "is_available": True,
            "timezone": "Asia/Kolkata",
            "preferred_working_hours": "18:00-22:00",
            "max_workload_preference": 4,
            "weekly_availability": {"monday": "18:00-22:00"},
        },
        headers=_csrf(client),
    )
    assert avail.status_code == 200

    comp = client.get("/api/v1/vendor/profile/completion")
    assert comp.status_code == 200
    assert comp.json()["percentage"] == 100
    assert comp.json()["is_complete"] is True
    assert client.get("/api/v1/vendor/profile").json()["status"] == "DRAFT"

    # Submit for verification
    sub = client.post("/api/v1/vendor/profile/submit-verification", headers=_csrf(client))
    assert sub.status_code == 200
    assert sub.json()["status"] == "SUBMITTED"

    # Non-admin blocked from admin verification endpoints
    assert client.get("/api/v1/admin/vendor-verifications").status_code == 403

    # IDOR: Vendor 2 cannot modify Vendor 1's education
    client.post("/api/v1/auth/logout", headers=_csrf(client))
    _register(client, "vendor2@example.com", "VENDOR")
    assert (
        client.post(
            "/api/v1/vendor/profile",
            json={"display_name": "Vendor Two"},
            headers=_csrf(client),
        ).status_code
        == 201
    )
    assert (
        client.delete(
            f"/api/v1/vendor/profile/education/{edu_id}", headers=_csrf(client)
        ).status_code
        == 404
    )
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Admin reviews: reject (mandatory reason) -> approve -> suspend
    _seed_and_login_admin(client, session_local)
    listing = client.get("/api/v1/admin/vendor-verifications?status=SUBMITTED")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    rej = client.post(
        f"/api/v1/admin/vendor-verifications/{vendor_profile_id}/reject",
        json={"reason": "Sample document needs clearer formatting."},
        headers=_csrf(client),
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    app_res = client.post(
        f"/api/v1/admin/vendor-verifications/{vendor_profile_id}/approve",
        json={"reason": "All qualifications verified."},
        headers=_csrf(client),
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "VERIFIED"

    sus = client.post(
        f"/api/v1/admin/vendor-verifications/{vendor_profile_id}/suspend",
        json={"reason": "Policy review pending."},
        headers=_csrf(client),
    )
    assert sus.status_code == 200
    assert sus.json()["status"] == "SUSPENDED"

    with session_local() as db:
        logs = db.scalars(select(VendorVerificationLog)).all()
        assert [entry.action for entry in logs] == [
            "SUBMITTED_FOR_VERIFICATION",
            "REJECTED",
            "APPROVED",
            "SUSPENDED",
        ]

    # Suspended vendor cannot update profile or resubmit verification
    client.post("/api/v1/auth/logout", headers=_csrf(client))
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "vendor1@example.com", "password": "StrongPassword123"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            "/api/v1/vendor/profile",
            json={"headline": "Trying to edit while suspended"},
            headers=_csrf(client),
        ).status_code
        == 403
    )
    assert (
        client.post("/api/v1/vendor/profile/submit-verification", headers=_csrf(client)).status_code
        == 403
    )
