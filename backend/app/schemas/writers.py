"""Strictly separated public schemas for writer marketplace discovery and visibility settings."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SortOption = Literal[
    "availability", "recent", "experience_desc", "experience_asc", "name_asc", "name_desc"
]
AvailabilityFilter = Literal["AVAILABLE", "UNAVAILABLE"]
AvailabilityLabel = Literal["AVAILABLE", "LIMITED_AVAILABILITY", "CURRENTLY_UNAVAILABLE"]


class PublicEducationItem(BaseModel):
    qualification: str
    degree_course: str
    institution: str
    field_of_study: str
    start_year: int
    completion_year: int | None
    currently_studying: bool


class PublicSubjectItem(BaseModel):
    subject: str
    category: str | None


class PublicLanguageItem(BaseModel):
    language: str
    proficiency: str


class PublicPortfolioPreview(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    category: str | None
    media_url: str | None


class PublicSamplePreview(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    sample_type: str
    language: str | None
    subject: str | None
    media_url: str | None
    created_at: datetime


class PublicAvailability(BaseModel):
    is_available: bool
    weekly_availability: dict[str, Any] = Field(default_factory=dict)
    preferred_working_hours: str | None = None
    timezone: str | None = None
    max_workload_preference: int | None = None


class PublicWriterCard(BaseModel):
    """Public card schema — strictly omits user_id, email, phone, and internal notes."""

    vendor_id: uuid.UUID
    display_name: str
    photo_url: str | None = None
    headline: str | None = None
    bio_excerpt: str | None = None
    education_summary: str | None = None
    total_experience_years: float | None = None
    subjects: list[PublicSubjectItem] = Field(default_factory=list)
    languages: list[PublicLanguageItem] = Field(default_factory=list)
    work_preferences: list[str] = Field(default_factory=list)
    is_available: bool
    availability_label: AvailabilityLabel = "AVAILABLE"
    can_accept_new_orders: bool = True
    is_verified: bool
    verification_status: str
    average_rating: float | None = None
    review_count: int = 0
    portfolio_previews: list[PublicPortfolioPreview] = Field(default_factory=list)
    sample_previews: list[PublicSamplePreview] = Field(default_factory=list)
    joined_at: datetime


class PublicWriterDetail(BaseModel):
    """Public detail schema respecting vendor section and item visibility settings."""

    vendor_id: uuid.UUID
    display_name: str
    photo_url: str | None = None
    headline: str | None = None
    bio: str | None = None
    country: str | None = None
    state: str | None = None
    city: str | None = None
    total_experience_years: float | None = None
    experience_description: str | None = None
    work_history: str | None = None
    is_verified: bool
    verification_status: str
    availability_label: AvailabilityLabel = "AVAILABLE"
    can_accept_new_orders: bool = True
    average_rating: float | None = None
    review_count: int = 0
    visible_sections: dict[str, bool] = Field(default_factory=dict)
    educations: list[PublicEducationItem] = Field(default_factory=list)
    subjects: list[PublicSubjectItem] = Field(default_factory=list)
    languages: list[PublicLanguageItem] = Field(default_factory=list)
    work_preferences: list[str] = Field(default_factory=list)
    portfolio_items: list[PublicPortfolioPreview] = Field(default_factory=list)
    handwriting_samples: list[PublicSamplePreview] = Field(default_factory=list)
    digital_samples: list[PublicSamplePreview] = Field(default_factory=list)
    availability: PublicAvailability | None = None
    joined_at: datetime


class PublicWritersPage(BaseModel):
    items: list[PublicWriterCard]
    total: int
    page: int
    page_size: int
    total_pages: int


class WriterFilterOptions(BaseModel):
    subjects: list[str]
    languages: list[str]
    work_types: list[str]
    qualifications: list[str]
    degrees: list[str]


class VendorVisibilityItemOverride(BaseModel):
    id: uuid.UUID
    visibility: Literal["PRIVATE", "PUBLIC"]


class VendorVisibilityResponse(BaseModel):
    is_publicly_visible: bool
    public_sections: dict[str, bool]
    portfolio_items: list[dict[str, Any]]
    samples: list[dict[str, Any]]


class VendorVisibilityUpdate(BaseModel):
    is_publicly_visible: bool | None = None
    public_sections: dict[str, bool] | None = None
    portfolio_visibility: list[VendorVisibilityItemOverride] = Field(default_factory=list)
    sample_visibility: list[VendorVisibilityItemOverride] = Field(default_factory=list)
