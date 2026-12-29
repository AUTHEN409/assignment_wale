"""Pydantic v2 schemas for Phase 3 Client & Vendor Profiles, Media, and Verification."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

ProficiencyLiteral = Literal["BASIC", "CONVERSATIONAL", "FLUENT", "NATIVE"]
VisibilityLiteral = Literal["PRIVATE", "PUBLIC"]
SampleTypeLiteral = Literal["HANDWRITTEN", "DIGITAL"]
WorkPreferenceLiteral = Literal[
    "HANDWRITTEN_WORK",
    "DIGITAL_TYPING",
    "EDITING",
    "FORMATTING",
    "TUTORING",
    "TRANSCRIPTION",
]


class CompletionSectionSchema(BaseModel):
    key: str
    label: str
    completed: bool
    href: str


class ProfileCompletionResponse(BaseModel):
    percentage: int
    is_complete: bool
    sections: list[CompletionSectionSchema]
    missing_sections: list[CompletionSectionSchema]


class MediaFileResponse(BaseModel):
    id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    purpose: str
    visibility: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Client Profile
# ---------------------------------------------------------------------------
class ClientProfileCreate(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, max_length=32)
    preferred_language: str | None = Field(default=None, max_length=64)
    preferred_communication_language: str | None = Field(default=None, max_length=64)
    country: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=2000)


class ClientProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, max_length=32)
    preferred_language: str | None = Field(default=None, max_length=64)
    preferred_communication_language: str | None = Field(default=None, max_length=64)
    country: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=2000)


class ClientProfileResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    photo_media_id: uuid.UUID | None
    phone_number: str | None
    preferred_language: str | None
    preferred_communication_language: str | None
    country: str | None
    state: str | None
    city: str | None
    timezone: str | None
    bio: str | None
    completion_percentage: int
    is_complete: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Vendor Profile & Sub-resources
# ---------------------------------------------------------------------------
class VendorEducationCreate(BaseModel):
    qualification: str = Field(..., min_length=2, max_length=120)
    degree_course: str = Field(..., min_length=2, max_length=160)
    institution: str = Field(..., min_length=2, max_length=200)
    field_of_study: str = Field(..., min_length=2, max_length=160)
    start_year: int = Field(..., ge=1950, le=2100)
    completion_year: int | None = Field(default=None, ge=1950, le=2110)
    currently_studying: bool = False

    @model_validator(mode="after")
    def validate_years(self) -> VendorEducationCreate:
        if self.completion_year is not None and self.completion_year < self.start_year:
            raise ValueError("Completion year cannot be before start year.")
        if self.currently_studying:
            self.completion_year = None
        return self


class VendorEducationUpdate(BaseModel):
    qualification: str | None = Field(default=None, min_length=2, max_length=120)
    degree_course: str | None = Field(default=None, min_length=2, max_length=160)
    institution: str | None = Field(default=None, min_length=2, max_length=200)
    field_of_study: str | None = Field(default=None, min_length=2, max_length=160)
    start_year: int | None = Field(default=None, ge=1950, le=2100)
    completion_year: int | None = Field(default=None, ge=1950, le=2110)
    currently_studying: bool | None = None


class VendorEducationResponse(BaseModel):
    id: uuid.UUID
    vendor_profile_id: uuid.UUID
    qualification: str
    degree_course: str
    institution: str
    field_of_study: str
    start_year: int
    completion_year: int | None
    currently_studying: bool
    created_at: datetime
    updated_at: datetime


class VendorSubjectInput(BaseModel):
    subject: str = Field(..., min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=100)


class VendorSubjectResponse(BaseModel):
    id: uuid.UUID
    subject: str
    category: str | None


class VendorSubjectsUpdate(BaseModel):
    subjects: list[VendorSubjectInput] = Field(default_factory=list, max_length=40)


class VendorLanguageInput(BaseModel):
    language: str = Field(..., min_length=1, max_length=64)
    proficiency: ProficiencyLiteral = "FLUENT"


class VendorLanguageResponse(BaseModel):
    id: uuid.UUID
    language: str
    proficiency: str


class VendorLanguagesUpdate(BaseModel):
    languages: list[VendorLanguageInput] = Field(default_factory=list, max_length=25)


class VendorPortfolioCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=100)
    media_file_id: uuid.UUID | None = None
    visibility: VisibilityLiteral = "PRIVATE"


class VendorPortfolioUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=100)
    media_file_id: uuid.UUID | None = None
    visibility: VisibilityLiteral | None = None


class VendorPortfolioResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    category: str | None
    media_file_id: uuid.UUID | None
    visibility: str
    created_at: datetime
    updated_at: datetime


class VendorSampleCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    sample_type: SampleTypeLiteral
    language: str | None = Field(default=None, max_length=64)
    subject: str | None = Field(default=None, max_length=100)
    media_file_id: uuid.UUID | None = None
    visibility: VisibilityLiteral = "PRIVATE"


class VendorSampleResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    sample_type: str
    language: str | None
    subject: str | None
    media_file_id: uuid.UUID | None
    visibility: str
    created_at: datetime


class VendorAvailabilityUpdate(BaseModel):
    is_available: bool = True
    weekly_availability: dict[str, Any] = Field(default_factory=dict)
    preferred_working_hours: str | None = Field(default=None, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)
    max_workload_preference: int | None = Field(default=None, ge=1, le=50)


class VendorAvailabilityResponse(BaseModel):
    is_available: bool
    weekly_availability: dict[str, Any]
    preferred_working_hours: str | None
    timezone: str | None
    max_workload_preference: int | None


class VendorProfileCreate(BaseModel):
    # Note: status, verified_at, completion_percentage are strictly forbidden from client input.
    display_name: str = Field(..., min_length=2, max_length=120)
    headline: str | None = Field(default=None, max_length=180)
    bio: str | None = Field(default=None, max_length=4000)
    country: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    preferred_language: str | None = Field(default=None, max_length=64)
    total_experience_years: float | None = Field(default=None, ge=0, le=70)
    experience_description: str | None = Field(default=None, max_length=3000)
    work_history: str | None = Field(default=None, max_length=4000)
    work_preferences: list[WorkPreferenceLiteral] = Field(default_factory=list, max_length=10)


class VendorProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    headline: str | None = Field(default=None, max_length=180)
    bio: str | None = Field(default=None, max_length=4000)
    country: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    preferred_language: str | None = Field(default=None, max_length=64)
    total_experience_years: float | None = Field(default=None, ge=0, le=70)
    experience_description: str | None = Field(default=None, max_length=3000)
    work_history: str | None = Field(default=None, max_length=4000)
    work_preferences: list[WorkPreferenceLiteral] | None = Field(default=None, max_length=10)


class VendorVerificationLogResponse(BaseModel):
    id: uuid.UUID
    reviewer_user_id: uuid.UUID | None
    action: str
    previous_status: str
    new_status: str
    reason: str | None
    created_at: datetime


class VendorProfileResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    photo_media_id: uuid.UUID | None
    headline: str | None
    bio: str | None
    country: str | None
    state: str | None
    city: str | None
    preferred_language: str | None
    total_experience_years: float | None
    experience_description: str | None
    work_history: str | None
    work_preferences: list[str]
    is_available: bool
    weekly_availability: dict[str, Any]
    preferred_working_hours: str | None
    timezone: str | None
    max_workload_preference: int | None
    status: str
    rejection_reason: str | None
    submitted_at: datetime | None
    verified_at: datetime | None
    suspended_at: datetime | None
    completion_percentage: int
    is_complete: bool
    educations: list[VendorEducationResponse] = Field(default_factory=list)
    subjects: list[VendorSubjectResponse] = Field(default_factory=list)
    languages: list[VendorLanguageResponse] = Field(default_factory=list)
    portfolio_items: list[VendorPortfolioResponse] = Field(default_factory=list)
    samples: list[VendorSampleResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class VendorVerificationStatusResponse(BaseModel):
    status: str
    rejection_reason: str | None
    submitted_at: datetime | None
    verified_at: datetime | None
    suspended_at: datetime | None
    completion_percentage: int
    is_complete: bool
    logs: list[VendorVerificationLogResponse] = Field(default_factory=list)


class AdminVerificationReasonRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1500)


class AdminVerificationApproveRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1500)


class AdminVendorVerificationListItem(BaseModel):
    vendor_profile_id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    headline: str | None
    status: str
    completion_percentage: int
    submitted_at: datetime | None
    updated_at: datetime


class PaginatedVendorVerificationsResponse(BaseModel):
    items: list[AdminVendorVerificationListItem]
    total: int
    page: int
    page_size: int
