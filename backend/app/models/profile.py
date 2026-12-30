"""Phase 3 Client Profile, Vendor Profile, Media Metadata, and Verification ORM models."""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(UTC)


class VendorProfileStatus(enum.StrEnum):
    """Lifecycle states for vendor profile verification."""

    DRAFT = "DRAFT"
    INCOMPLETE = "INCOMPLETE"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class MediaPurpose(enum.StrEnum):
    PROFILE_PHOTO = "PROFILE_PHOTO"
    PORTFOLIO = "PORTFOLIO"
    SAMPLE = "SAMPLE"


class VisibilityScope(enum.StrEnum):
    PRIVATE = "PRIVATE"
    PUBLIC = "PUBLIC"


class LanguageProficiency(enum.StrEnum):
    BASIC = "BASIC"
    CONVERSATIONAL = "CONVERSATIONAL"
    FLUENT = "FLUENT"
    NATIVE = "NATIVE"


class WorkPreference(enum.StrEnum):
    HANDWRITTEN_WORK = "HANDWRITTEN_WORK"
    DIGITAL_TYPING = "DIGITAL_TYPING"
    EDITING = "EDITING"
    FORMATTING = "FORMATTING"
    TUTORING = "TUTORING"
    TRANSCRIPTION = "TRANSCRIPTION"


class SampleType(enum.StrEnum):
    HANDWRITTEN = "HANDWRITTEN"
    DIGITAL = "DIGITAL"


class MediaFile(Base):
    """Metadata and storage reference for uploaded files (bytes stored externally)."""

    __tablename__ = "media_files"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    storage_backend: Mapped[str] = mapped_column(String(32), default="local", nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(16), default=VisibilityScope.PRIVATE.value, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ClientProfile(Base):
    """Private profile record for a CLIENT user (1:1 with users)."""

    __tablename__ = "client_profiles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    photo_media_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_files.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Private contact field — never exposed on public endpoints.
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preferred_communication_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)

    completion_percentage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


DEFAULT_PUBLIC_SECTIONS: dict[str, bool] = {
    "about": True,
    "education": True,
    "experience": True,
    "subjects": True,
    "languages": True,
    "work_preferences": True,
    "portfolio": True,
    "samples": True,
    "availability": True,
}


def default_public_sections() -> dict[str, bool]:
    return dict(DEFAULT_PUBLIC_SECTIONS)


class VendorProfile(Base):
    """Professional profile record for a VENDOR user (1:1 with users)."""

    __tablename__ = "vendor_profiles"
    __table_args__ = (
        Index("ix_vendor_profiles_status", "status"),
        Index(
            "ix_vendor_profiles_public_discovery",
            "is_publicly_visible",
            "status",
            "is_available",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )

    # Identity
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    photo_media_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_files.id", ondelete="SET NULL"),
        nullable=True,
    )
    headline: Mapped[str | None] = mapped_column(String(180), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Experience
    total_experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    experience_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    work_history: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Work preferences (JSON list of WorkPreference values)
    work_preferences: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    # Availability
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    weekly_availability: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    preferred_working_hours: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    max_workload_preference: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Phase 8 Writer service location (exact home address is never exposed publicly)
    service_city: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    service_areas: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    service_pin_codes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    service_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    service_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    accepts_in_person: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    accepts_remote: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Verification status (NEVER directly editable by vendor)
    status: Mapped[str] = mapped_column(
        String(32), default=VendorProfileStatus.DRAFT.value, nullable=False
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Marketplace visibility (controlled by owning vendor; NEVER controls verification status)
    is_publicly_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    public_sections: Mapped[dict[str, bool]] = mapped_column(
        JSON, default=default_public_sections, nullable=False
    )

    # Completion (calculated exclusively by backend)
    completion_percentage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    educations: Mapped[list[VendorEducation]] = relationship(
        back_populates="vendor_profile", cascade="all, delete-orphan"
    )
    subjects: Mapped[list[VendorSubject]] = relationship(
        back_populates="vendor_profile", cascade="all, delete-orphan"
    )
    languages: Mapped[list[VendorLanguage]] = relationship(
        back_populates="vendor_profile", cascade="all, delete-orphan"
    )
    portfolio_items: Mapped[list[VendorPortfolioItem]] = relationship(
        back_populates="vendor_profile", cascade="all, delete-orphan"
    )
    samples: Mapped[list[VendorSample]] = relationship(
        back_populates="vendor_profile", cascade="all, delete-orphan"
    )
    verification_logs: Mapped[list[VendorVerificationLog]] = relationship(
        back_populates="vendor_profile", cascade="all, delete-orphan"
    )


class VendorEducation(Base):
    __tablename__ = "vendor_educations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    qualification: Mapped[str] = mapped_column(String(120), nullable=False)
    degree_course: Mapped[str] = mapped_column(String(160), nullable=False)
    institution: Mapped[str] = mapped_column(String(200), nullable=False)
    field_of_study: Mapped[str] = mapped_column(String(160), nullable=False)
    start_year: Mapped[int] = mapped_column(Integer, nullable=False)
    completion_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currently_studying: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    vendor_profile: Mapped[VendorProfile] = relationship(back_populates="educations")


class VendorSubject(Base):
    __tablename__ = "vendor_subjects"
    __table_args__ = (
        UniqueConstraint("vendor_profile_id", "subject", name="uq_vendor_subjects_profile_subject"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subject: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    vendor_profile: Mapped[VendorProfile] = relationship(back_populates="subjects")


class VendorLanguage(Base):
    __tablename__ = "vendor_languages"
    __table_args__ = (
        UniqueConstraint(
            "vendor_profile_id", "language", name="uq_vendor_languages_profile_language"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    language: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    proficiency: Mapped[str] = mapped_column(
        String(32), default=LanguageProficiency.FLUENT.value, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    vendor_profile: Mapped[VendorProfile] = relationship(back_populates="languages")


class VendorPortfolioItem(Base):
    __tablename__ = "vendor_portfolio_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    media_file_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_files.id", ondelete="SET NULL"),
        nullable=True,
    )
    visibility: Mapped[str] = mapped_column(
        String(16), default=VisibilityScope.PRIVATE.value, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    vendor_profile: Mapped[VendorProfile] = relationship(back_populates="portfolio_items")


class VendorSample(Base):
    __tablename__ = "vendor_samples"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_type: Mapped[str] = mapped_column(String(32), nullable=False)
    language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subject: Mapped[str | None] = mapped_column(String(100), nullable=True)
    media_file_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_files.id", ondelete="SET NULL"),
        nullable=True,
    )
    visibility: Mapped[str] = mapped_column(
        String(16), default=VisibilityScope.PRIVATE.value, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    vendor_profile: Mapped[VendorProfile] = relationship(back_populates="samples")


class VendorVerificationLog(Base):
    """Immutable audit trail for vendor profile verification state transitions."""

    __tablename__ = "vendor_verification_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    vendor_profile: Mapped[VendorProfile] = relationship(back_populates="verification_logs")
