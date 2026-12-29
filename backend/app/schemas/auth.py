"""Pydantic v2 request and response schemas for authentication and RBAC."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

PublicRole = Literal["CLIENT", "VENDOR"]
AllRoles = Literal["CLIENT", "VENDOR", "ADMIN"]


def _validate_strong_password(value: str) -> str:
    if len(value) < 10:
        raise ValueError("Password must be at least 10 characters long.")
    if len(value) > 128:
        raise ValueError("Password must be at most 128 characters long.")
    if not any(ch.islower() for ch in value):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isupper() for ch in value):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.isdigit() for ch in value):
        raise ValueError("Password must include at least one digit.")
    return value


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str
    # Public registration NEVER permits ADMIN.
    role: PublicRole

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=256)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class GoogleCallbackRequest(BaseModel):
    code: str = Field(..., min_length=5, max_length=2048)
    state: str = Field(..., min_length=10, max_length=256)


class OAuthOnboardingRequest(BaseModel):
    # Google OAuth users can ONLY select CLIENT or VENDOR.
    role: PublicRole


class AdminUpdateRoleRequest(BaseModel):
    role: AllRoles
    admin_subrole: str | None = Field(default=None, max_length=64)


class UserSummary(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    roles: list[str]
    is_active: bool
    is_email_verified: bool
    onboarding_completed: bool
    created_at: datetime


class AuthMessageResponse(BaseModel):
    message: str


class AuthSuccessResponse(BaseModel):
    message: str
    user: UserSummary
    requires_onboarding: bool = False


class SessionSummary(BaseModel):
    id: uuid.UUID
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    is_current: bool


class RolePortalResponse(BaseModel):
    portal: str
    message: str
    user: UserSummary
