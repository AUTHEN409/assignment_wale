"""Backend-driven profile completion calculators for Client and Vendor profiles."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.profile import ClientProfile, VendorProfile


@dataclass(frozen=True)
class CompletionSection:
    key: str
    label: str
    completed: bool
    href: str


@dataclass(frozen=True)
class CompletionResult:
    percentage: int
    is_complete: bool
    sections: list[CompletionSection]
    missing_sections: list[CompletionSection]


def compute_client_completion(profile: ClientProfile) -> CompletionResult:
    """Calculate client profile completion across 5 transparent criteria."""
    sections = [
        CompletionSection(
            key="basic_identity",
            label="Basic identity",
            completed=bool(profile.display_name and profile.display_name.strip()),
            href="/client/profile/edit",
        ),
        CompletionSection(
            key="profile_photo",
            label="Profile photo",
            completed=profile.photo_media_id is not None,
            href="/client/profile/edit",
        ),
        CompletionSection(
            key="location",
            label="Location",
            completed=bool(profile.country and profile.city),
            href="/client/profile/edit",
        ),
        CompletionSection(
            key="language",
            label="Preferred language",
            completed=bool(
                profile.preferred_language or profile.preferred_communication_language
            ),
            href="/client/profile/edit",
        ),
        CompletionSection(
            key="bio",
            label="Bio / About me",
            completed=bool(profile.bio and len(profile.bio.strip()) >= 10),
            href="/client/profile/edit",
        ),
    ]
    completed_count = sum(1 for s in sections if s.completed)
    percentage = round((completed_count / len(sections)) * 100)
    missing = [s for s in sections if not s.completed]
    return CompletionResult(
        percentage=percentage,
        is_complete=completed_count == len(sections),
        sections=sections,
        missing_sections=missing,
    )


def compute_vendor_completion(profile: VendorProfile) -> CompletionResult:
    """Calculate vendor profile completion across 10 transparent criteria.

    Completion NEVER automatically verifies a vendor profile.
    """
    has_availability = bool(
        profile.timezone
        and (profile.preferred_working_hours or profile.weekly_availability)
    )
    sections = [
        CompletionSection(
            key="basic_identity",
            label="Basic identity",
            completed=bool(profile.display_name and profile.country),
            href="/vendor/profile/edit",
        ),
        CompletionSection(
            key="profile_photo",
            label="Profile photo",
            completed=profile.photo_media_id is not None,
            href="/vendor/profile/edit",
        ),
        CompletionSection(
            key="headline",
            label="Professional headline",
            completed=bool(profile.headline and len(profile.headline.strip()) >= 8),
            href="/vendor/profile/edit",
        ),
        CompletionSection(
            key="bio",
            label="About me / Bio",
            completed=bool(profile.bio and len(profile.bio.strip()) >= 20),
            href="/vendor/profile/edit",
        ),
        CompletionSection(
            key="education",
            label="Education",
            completed=len(profile.educations) > 0,
            href="/vendor/profile/education",
        ),
        CompletionSection(
            key="subjects",
            label="Subject expertise",
            completed=len(profile.subjects) > 0,
            href="/vendor/profile/edit",
        ),
        CompletionSection(
            key="languages",
            label="Languages",
            completed=len(profile.languages) > 0,
            href="/vendor/profile/edit",
        ),
        CompletionSection(
            key="work_preferences",
            label="Work preferences",
            completed=len(profile.work_preferences or []) > 0,
            href="/vendor/profile/edit",
        ),
        CompletionSection(
            key="portfolio_or_sample",
            label="Portfolio or work sample",
            completed=(len(profile.portfolio_items) + len(profile.samples)) > 0,
            href="/vendor/profile/portfolio",
        ),
        CompletionSection(
            key="availability",
            label="Availability",
            completed=has_availability,
            href="/vendor/profile/availability",
        ),
    ]
    completed_count = sum(1 for s in sections if s.completed)
    percentage = round((completed_count / len(sections)) * 100)
    missing = [s for s in sections if not s.completed]
    return CompletionResult(
        percentage=percentage,
        is_complete=completed_count == len(sections),
        sections=sections,
        missing_sections=missing,
    )
