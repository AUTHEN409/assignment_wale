"""Phase 13 Language Support & Backend Writer Eligibility Matching.

Supported active writing languages: HINDI, ENGLISH.
Extensible by updating SUPPORTED_WRITING_LANGUAGES without schema changes.
Historical records with writing_language=None are preserved cleanly without assumptions.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import VendorLanguage

SUPPORTED_WRITING_LANGUAGES: tuple[str, ...] = ("HINDI", "ENGLISH")
_SUPPORTED_SET: frozenset[str] = frozenset(SUPPORTED_WRITING_LANGUAGES)


def normalize_writing_language(raw: str | None) -> str | None:
    if raw is None:
        return None
    val = raw.strip().upper()
    if not val:
        return None
    if val not in _SUPPORTED_SET:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Unsupported writing_language '{raw}'. "
                f"Allowed values: {list(SUPPORTED_WRITING_LANGUAGES)}."
            ),
        )
    return val


def get_vendor_supported_languages(db: Session, vendor_profile_id: uuid.UUID) -> set[str]:
    rows = db.scalars(
        select(VendorLanguage.language).where(
            VendorLanguage.vendor_profile_id == vendor_profile_id
        )
    )
    return {lang.strip().upper() for lang in rows if lang and lang.strip()}


def is_vendor_eligible_for_language(
    db: Session,
    *,
    vendor_profile_id: uuid.UUID,
    writing_language: str | None,
) -> bool:
    """Return True if writer supports the requested language (or legacy NULL language)."""
    req_lang = normalize_writing_language(writing_language)
    if req_lang is None:
        # Preserve legacy pre-Phase-13 records where writing_language is NULL.
        return True
    supported = get_vendor_supported_languages(db, vendor_profile_id)
    return req_lang in supported


def ensure_vendor_language_eligibility(
    db: Session,
    *,
    vendor_profile_id: uuid.UUID,
    writing_language: str | None,
) -> None:
    """Raise HTTP 409/422 server-side if the writer does not support the assignment language."""
    req_lang = normalize_writing_language(writing_language)
    if req_lang is None:
        return
    supported = get_vendor_supported_languages(db, vendor_profile_id)
    if not supported:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "LANGUAGE_NOT_CONFIGURED: This writer has not configured supported writing "
                "languages (HINDI / ENGLISH) and is ineligible for this assignment."
            ),
        )
    if req_lang not in supported:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"LANGUAGE_MISMATCH: This assignment requires {req_lang}, which is not "
                f"supported by the selected writer ({sorted(supported)})."
            ),
        )
