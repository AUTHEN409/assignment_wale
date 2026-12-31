"""Public writer marketplace discovery, search, filtering, and public media endpoints."""

from __future__ import annotations

import math
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_client_ip
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.profile import (
    DEFAULT_PUBLIC_SECTIONS,
    MediaFile,
    SampleType,
    VendorEducation,
    VendorLanguage,
    VendorProfile,
    VendorProfileStatus,
    VendorSubject,
    VisibilityScope,
    WorkPreference,
)
from app.schemas.writers import (
    AvailabilityFilter,
    PublicAvailability,
    PublicEducationItem,
    PublicLanguageItem,
    PublicPortfolioPreview,
    PublicSamplePreview,
    PublicSubjectItem,
    PublicWriterCard,
    PublicWriterDetail,
    PublicWritersPage,
    SortOption,
    WriterFilterOptions,
)
from app.services.capacity import (
    MAX_ACTIVE_ORDERS,
    compute_availability_label,
    get_bulk_active_order_counts,
)
from app.services.reviews import get_bulk_writer_ratings
from app.services.storage import get_storage_backend

router = APIRouter(prefix="/writers", tags=["Writer Marketplace"])

CONFIGURED_SUBJECTS = [
    "Mathematics",
    "Physics",
    "Chemistry",
    "Biology",
    "Computer Science",
    "English",
    "Hindi",
    "Economics",
    "Business Studies",
]

CONFIGURED_LANGUAGES = ["English", "Hindi"]


def _check_discovery_rate_limit(request: Request, settings: Settings) -> None:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"writers_discovery:ip:{ip}",
        limit=settings.rate_limit_public_discovery_max,
        window_seconds=settings.rate_limit_public_discovery_window_seconds,
    )


def _public_media_url(
    *,
    media_id: uuid.UUID | None,
    public_media_ids: set[uuid.UUID],
    api_prefix: str,
) -> str | None:
    if media_id is None or media_id not in public_media_ids:
        return None
    return f"{api_prefix}/writers/media/{media_id}"


def _effective_sections(profile: VendorProfile) -> dict[str, bool]:
    merged = dict(DEFAULT_PUBLIC_SECTIONS)
    if isinstance(profile.public_sections, dict):
        for key in DEFAULT_PUBLIC_SECTIONS:
            if key in profile.public_sections:
                merged[key] = bool(profile.public_sections[key])
    return merged


def _collect_public_media_ids(db: Session, profiles: list[VendorProfile]) -> set[uuid.UUID]:
    candidate_ids: set[uuid.UUID] = set()
    for p in profiles:
        if p.photo_media_id:
            candidate_ids.add(p.photo_media_id)
        for item in p.portfolio_items:
            if item.visibility == VisibilityScope.PUBLIC.value and item.media_file_id:
                candidate_ids.add(item.media_file_id)
        for sample in p.samples:
            if sample.visibility == VisibilityScope.PUBLIC.value and sample.media_file_id:
                candidate_ids.add(sample.media_file_id)

    if not candidate_ids:
        return set()

    rows = db.scalars(
        select(MediaFile.id).where(
            MediaFile.id.in_(candidate_ids),
            MediaFile.visibility == VisibilityScope.PUBLIC.value,
            MediaFile.deleted_at.is_(None),
        )
    ).all()
    return set(rows)


def _verification_badge_status(profile: VendorProfile) -> tuple[bool, str]:
    is_verified = profile.status == VendorProfileStatus.VERIFIED.value
    return is_verified, ("VERIFIED" if is_verified else "UNVERIFIED")


def _education_summary(profile: VendorProfile) -> str | None:
    if not profile.educations:
        return None
    latest = sorted(profile.educations, key=lambda e: e.start_year, reverse=True)[0]
    return f"{latest.qualification} in {latest.degree_course}, {latest.institution}"


def _to_public_card(
    profile: VendorProfile,
    *,
    public_media_ids: set[uuid.UUID],
    api_prefix: str,
    active_order_count: int = 0,
    average_rating: float | None = None,
    review_count: int = 0,
) -> PublicWriterCard:
    sections = _effective_sections(profile)
    is_verified, ver_status = _verification_badge_status(profile)
    avail_label = compute_availability_label(
        active_order_count=active_order_count,
        is_writer_available=profile.is_available,
    )
    can_accept = profile.is_available and active_order_count < MAX_ACTIVE_ORDERS

    bio_excerpt: str | None = None
    if sections["about"] and profile.bio:
        bio_excerpt = profile.bio[:180].strip() + ("…" if len(profile.bio) > 180 else "")

    public_portfolio = (
        [
            PublicPortfolioPreview(
                id=item.id,
                title=item.title,
                description=item.description,
                category=item.category,
                media_url=_public_media_url(
                    media_id=item.media_file_id,
                    public_media_ids=public_media_ids,
                    api_prefix=api_prefix,
                ),
            )
            for item in profile.portfolio_items
            if item.visibility == VisibilityScope.PUBLIC.value
        ][:2]
        if sections["portfolio"]
        else []
    )

    public_samples = (
        [
            PublicSamplePreview(
                id=s.id,
                title=s.title,
                description=s.description,
                sample_type=s.sample_type,
                language=s.language,
                subject=s.subject,
                media_url=_public_media_url(
                    media_id=s.media_file_id,
                    public_media_ids=public_media_ids,
                    api_prefix=api_prefix,
                ),
                created_at=s.created_at,
            )
            for s in profile.samples
            if s.visibility == VisibilityScope.PUBLIC.value
        ][:2]
        if sections["samples"]
        else []
    )

    return PublicWriterCard(
        vendor_id=profile.id,
        display_name=profile.display_name,
        photo_url=_public_media_url(
            media_id=profile.photo_media_id,
            public_media_ids=public_media_ids,
            api_prefix=api_prefix,
        ),
        headline=profile.headline,
        bio_excerpt=bio_excerpt,
        education_summary=_education_summary(profile) if sections["education"] else None,
        total_experience_years=profile.total_experience_years if sections["experience"] else None,
        subjects=(
            [PublicSubjectItem(subject=s.subject, category=s.category) for s in profile.subjects]
            if sections["subjects"]
            else []
        ),
        languages=(
            [
                PublicLanguageItem(language=lang.language, proficiency=lang.proficiency)
                for lang in profile.languages
            ]
            if sections["languages"]
            else []
        ),
        work_preferences=(
            list(profile.work_preferences or []) if sections["work_preferences"] else []
        ),
        is_available=profile.is_available,
        availability_label=avail_label,
        can_accept_new_orders=can_accept,
        is_verified=is_verified,
        verification_status=ver_status,
        average_rating=average_rating,
        review_count=review_count,
        portfolio_previews=public_portfolio,
        sample_previews=public_samples,
        joined_at=profile.created_at,
    )


def _discoverable_conditions() -> list:
    return [
        VendorProfile.is_publicly_visible.is_(True),
        VendorProfile.status != VendorProfileStatus.SUSPENDED.value,
    ]


@router.get("/filters", response_model=WriterFilterOptions, summary="List public filter options")
def get_writer_filter_options(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> WriterFilterOptions:
    _check_discovery_rate_limit(request, settings)

    visible_ids_subq = select(VendorProfile.id).where(*_discoverable_conditions())
    subjects_db = db.scalars(
        select(VendorSubject.subject)
        .where(VendorSubject.vendor_profile_id.in_(visible_ids_subq))
        .distinct()
    ).all()
    languages_db = db.scalars(
        select(VendorLanguage.language)
        .where(VendorLanguage.vendor_profile_id.in_(visible_ids_subq))
        .distinct()
    ).all()
    qualifications_db = db.scalars(
        select(VendorEducation.qualification)
        .where(VendorEducation.vendor_profile_id.in_(visible_ids_subq))
        .distinct()
    ).all()
    degrees_db = db.scalars(
        select(VendorEducation.degree_course)
        .where(VendorEducation.vendor_profile_id.in_(visible_ids_subq))
        .distinct()
    ).all()

    return WriterFilterOptions(
        subjects=sorted(set(CONFIGURED_SUBJECTS).union(subjects_db)),
        languages=sorted(set(CONFIGURED_LANGUAGES).union(languages_db)),
        work_types=[pref.value for pref in WorkPreference],
        qualifications=sorted(set(qualifications_db)),
        degrees=sorted(set(degrees_db)),
    )


@router.get(
    "/media/{media_id}",
    summary="Serve publicly visible media attached to a discoverable vendor profile",
)
def get_public_writer_media(
    media_id: uuid.UUID,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    _check_discovery_rate_limit(request, settings)
    media = db.get(MediaFile, media_id)
    if (
        media is None
        or media.deleted_at is not None
        or media.visibility != VisibilityScope.PUBLIC.value
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Public media not found.",
        )

    # Confirm owning vendor profile is publicly visible and not suspended.
    owner_profile = db.scalar(
        select(VendorProfile).where(
            VendorProfile.user_id == media.owner_user_id,
            *_discoverable_conditions(),
        )
    )
    if owner_profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Public media not found.",
        )

    storage = get_storage_backend(settings)
    content = storage.read(media.storage_key)
    return Response(
        content=content,
        media_type=media.mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="{media.original_filename}"',
            "Cache-Control": "public, max-age=300",
        },
    )


@router.get("", response_model=PublicWritersPage, summary="Search and filter public writers")
def list_public_writers(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    search: str | None = Query(default=None, max_length=120),
    subject: str | None = Query(default=None, max_length=100),
    language: str | None = Query(default=None, max_length=64),
    work_type: WorkPreference | None = Query(default=None),  # noqa: B008
    min_experience: float | None = Query(default=None, ge=0, le=70),
    max_experience: float | None = Query(default=None, ge=0, le=70),
    availability: AvailabilityFilter | None = Query(default=None),  # noqa: B008
    verified: bool | None = Query(default=None),
    qualification: str | None = Query(default=None, max_length=120),
    degree_course: str | None = Query(default=None, max_length=160),
    sort: SortOption = Query(default="availability"),  # noqa: B008
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=12, ge=1, le=48),
) -> PublicWritersPage:
    _check_discovery_rate_limit(request, settings)

    if (
        min_experience is not None
        and max_experience is not None
        and min_experience > max_experience
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="min_experience cannot exceed max_experience.",
        )

    conditions = _discoverable_conditions()

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                VendorProfile.display_name.ilike(pattern),
                VendorProfile.headline.ilike(pattern),
                VendorProfile.bio.ilike(pattern),
                VendorProfile.experience_description.ilike(pattern),
                exists(
                    select(1).where(
                        and_(
                            VendorSubject.vendor_profile_id == VendorProfile.id,
                            VendorSubject.subject.ilike(pattern),
                        )
                    )
                ),
                exists(
                    select(1).where(
                        and_(
                            VendorLanguage.vendor_profile_id == VendorProfile.id,
                            VendorLanguage.language.ilike(pattern),
                        )
                    )
                ),
                exists(
                    select(1).where(
                        and_(
                            VendorEducation.vendor_profile_id == VendorProfile.id,
                            or_(
                                VendorEducation.qualification.ilike(pattern),
                                VendorEducation.degree_course.ilike(pattern),
                                VendorEducation.field_of_study.ilike(pattern),
                            ),
                        )
                    )
                ),
            )
        )

    if subject and subject.strip():
        conditions.append(
            exists(
                select(1).where(
                    and_(
                        VendorSubject.vendor_profile_id == VendorProfile.id,
                        func.lower(VendorSubject.subject) == subject.strip().lower(),
                    )
                )
            )
        )

    if language and language.strip():
        conditions.append(
            exists(
                select(1).where(
                    and_(
                        VendorLanguage.vendor_profile_id == VendorProfile.id,
                        func.lower(VendorLanguage.language) == language.strip().lower(),
                    )
                )
            )
        )

    if min_experience is not None:
        conditions.append(VendorProfile.total_experience_years >= min_experience)

    if max_experience is not None:
        conditions.append(VendorProfile.total_experience_years <= max_experience)

    if availability == "AVAILABLE":
        conditions.append(VendorProfile.is_available.is_(True))
    elif availability == "UNAVAILABLE":
        conditions.append(VendorProfile.is_available.is_(False))

    if verified is True:
        conditions.append(VendorProfile.status == VendorProfileStatus.VERIFIED.value)

    if qualification and qualification.strip():
        conditions.append(
            exists(
                select(1).where(
                    and_(
                        VendorEducation.vendor_profile_id == VendorProfile.id,
                        VendorEducation.qualification.ilike(f"%{qualification.strip()}%"),
                    )
                )
            )
        )

    if degree_course and degree_course.strip():
        conditions.append(
            exists(
                select(1).where(
                    and_(
                        VendorEducation.vendor_profile_id == VendorProfile.id,
                        VendorEducation.degree_course.ilike(f"%{degree_course.strip()}%"),
                    )
                )
            )
        )

    query = (
        select(VendorProfile)
        .options(
            selectinload(VendorProfile.educations),
            selectinload(VendorProfile.subjects),
            selectinload(VendorProfile.languages),
            selectinload(VendorProfile.portfolio_items),
            selectinload(VendorProfile.samples),
        )
        .where(*conditions)
    )

    # Deterministic secondary ordering on VendorProfile.id.asc()
    if sort == "experience_desc":
        query = query.order_by(
            VendorProfile.total_experience_years.desc().nullslast(),
            VendorProfile.id.asc(),
        )
    elif sort == "experience_asc":
        query = query.order_by(
            VendorProfile.total_experience_years.asc().nullslast(),
            VendorProfile.id.asc(),
        )
    elif sort == "name_asc":
        query = query.order_by(func.lower(VendorProfile.display_name).asc(), VendorProfile.id.asc())
    elif sort == "name_desc":
        query = query.order_by(
            func.lower(VendorProfile.display_name).desc(),
            VendorProfile.id.asc(),
        )
    else:
        query = query.order_by(VendorProfile.created_at.desc(), VendorProfile.id.asc())

    # Cross-dialect safe filtering & smart availability sorting (single bulk count query).
    if sort == "availability" or work_type is not None:
        all_rows = list(db.scalars(query).all())
        if work_type is not None:
            all_rows = [p for p in all_rows if work_type.value in (p.work_preferences or [])]
        active_counts = get_bulk_active_order_counts(db, [p.id for p in all_rows])
        if sort == "availability":
            # Priority:
            # 1) Available with 0 active orders
            # 2) Available with 1 active order
            # 3) Available with 2 active orders
            # 4) Full capacity (3 active orders)
            # 5) Unavailable writers
            # Secondary tie-breaker: verified first, higher experience, deterministic id asc.
            def _availability_rank(p: VendorProfile) -> tuple[int, int, float, str]:
                cnt = active_counts.get(p.id, 0)
                if not p.is_available:
                    bucket = 5
                elif cnt >= MAX_ACTIVE_ORDERS:
                    bucket = 4
                else:
                    bucket = cnt  # 0, 1, 2
                verified_rank = 0 if p.status == VendorProfileStatus.VERIFIED.value else 1
                exp_rank = -(p.total_experience_years or 0.0)
                return (bucket, verified_rank, exp_rank, str(p.id))

            all_rows.sort(key=_availability_rank)
        total = len(all_rows)
        start = (page - 1) * page_size
        page_rows = all_rows[start : start + page_size]
    else:
        total = int(db.scalar(select(func.count(VendorProfile.id)).where(*conditions)) or 0)
        page_rows = list(db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all())
        active_counts = get_bulk_active_order_counts(db, [p.id for p in page_rows])

    public_media_ids = _collect_public_media_ids(db, page_rows)
    ratings_map = get_bulk_writer_ratings(db, [p.id for p in page_rows])
    items = [
        _to_public_card(
            profile,
            public_media_ids=public_media_ids,
            api_prefix=settings.api_v1_prefix,
            active_order_count=active_counts.get(profile.id, 0),
            average_rating=ratings_map.get(profile.id, (None, 0))[0],
            review_count=ratings_map.get(profile.id, (None, 0))[1],
        )
        for profile in page_rows
    ]
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return PublicWritersPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{vendor_id}",
    response_model=PublicWriterDetail,
    summary="Get detailed public writer profile respecting visibility settings",
)
def get_public_writer_detail(
    vendor_id: uuid.UUID,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> PublicWriterDetail:
    _check_discovery_rate_limit(request, settings)

    profile = db.scalar(
        select(VendorProfile)
        .options(
            selectinload(VendorProfile.educations),
            selectinload(VendorProfile.subjects),
            selectinload(VendorProfile.languages),
            selectinload(VendorProfile.portfolio_items),
            selectinload(VendorProfile.samples),
        )
        .where(
            VendorProfile.id == vendor_id,
            *_discoverable_conditions(),
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Writer profile not found.",
        )

    sections = _effective_sections(profile)
    is_verified, ver_status = _verification_badge_status(profile)
    public_media_ids = _collect_public_media_ids(db, [profile])

    public_portfolio = (
        [
            PublicPortfolioPreview(
                id=item.id,
                title=item.title,
                description=item.description,
                category=item.category,
                media_url=_public_media_url(
                    media_id=item.media_file_id,
                    public_media_ids=public_media_ids,
                    api_prefix=settings.api_v1_prefix,
                ),
            )
            for item in profile.portfolio_items
            if item.visibility == VisibilityScope.PUBLIC.value
        ]
        if sections["portfolio"]
        else []
    )

    public_samples = (
        [
            PublicSamplePreview(
                id=s.id,
                title=s.title,
                description=s.description,
                sample_type=s.sample_type,
                language=s.language,
                subject=s.subject,
                media_url=_public_media_url(
                    media_id=s.media_file_id,
                    public_media_ids=public_media_ids,
                    api_prefix=settings.api_v1_prefix,
                ),
                created_at=s.created_at,
            )
            for s in profile.samples
            if s.visibility == VisibilityScope.PUBLIC.value
        ]
        if sections["samples"]
        else []
    )

    detail_counts = get_bulk_active_order_counts(db, [profile.id])
    detail_active = detail_counts.get(profile.id, 0)
    detail_ratings = get_bulk_writer_ratings(db, [profile.id]).get(profile.id, (None, 0))
    detail_avail_label = compute_availability_label(
        active_order_count=detail_active,
        is_writer_available=profile.is_available,
    )
    detail_can_accept = profile.is_available and detail_active < MAX_ACTIVE_ORDERS

    return PublicWriterDetail(
        vendor_id=profile.id,
        display_name=profile.display_name,
        photo_url=_public_media_url(
            media_id=profile.photo_media_id,
            public_media_ids=public_media_ids,
            api_prefix=settings.api_v1_prefix,
        ),
        headline=profile.headline,
        bio=profile.bio if sections["about"] else None,
        country=profile.country,
        state=profile.state,
        city=profile.city,
        average_rating=detail_ratings[0],
        review_count=detail_ratings[1],
        total_experience_years=profile.total_experience_years if sections["experience"] else None,
        experience_description=profile.experience_description if sections["experience"] else None,
        work_history=profile.work_history if sections["experience"] else None,
        is_verified=is_verified,
        verification_status=ver_status,
        availability_label=detail_avail_label,
        can_accept_new_orders=detail_can_accept,
        visible_sections=sections,
        educations=(
            [
                PublicEducationItem(
                    qualification=e.qualification,
                    degree_course=e.degree_course,
                    institution=e.institution,
                    field_of_study=e.field_of_study,
                    start_year=e.start_year,
                    completion_year=e.completion_year,
                    currently_studying=e.currently_studying,
                )
                for e in profile.educations
            ]
            if sections["education"]
            else []
        ),
        subjects=(
            [PublicSubjectItem(subject=s.subject, category=s.category) for s in profile.subjects]
            if sections["subjects"]
            else []
        ),
        languages=(
            [
                PublicLanguageItem(language=lang.language, proficiency=lang.proficiency)
                for lang in profile.languages
            ]
            if sections["languages"]
            else []
        ),
        work_preferences=(
            list(profile.work_preferences or []) if sections["work_preferences"] else []
        ),
        portfolio_items=public_portfolio,
        handwriting_samples=[
            s for s in public_samples if s.sample_type == SampleType.HANDWRITTEN.value
        ],
        digital_samples=[s for s in public_samples if s.sample_type == SampleType.DIGITAL.value],
        availability=(
            PublicAvailability(
                is_available=profile.is_available,
                weekly_availability=profile.weekly_availability or {},
                preferred_working_hours=profile.preferred_working_hours,
                timezone=profile.timezone,
                max_workload_preference=profile.max_workload_preference,
            )
            if sections["availability"]
            else None
        ),
        joined_at=profile.created_at,
    )
