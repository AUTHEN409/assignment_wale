"""Google OAuth 2.0 authorization URL, code exchange, and ID token validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode

import httpx
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.core.auth_crypto import constant_time_equals
from app.core.config import Settings

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"  # noqa: S105
ALLOWED_GOOGLE_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str
    full_name: str
    email_verified: bool


class GoogleOAuthVerifier(Protocol):
    """Protocol allowing clean dependency injection for automated tests."""

    async def exchange_and_verify(
        self,
        *,
        settings: Settings,
        code: str,
        expected_nonce: str,
    ) -> GoogleIdentity: ...


def build_google_authorization_url(*, settings: Settings, state: str, nonce: str) -> str:
    """Build the Google OAuth 2.0 authorization URL with state and nonce."""
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"


class LiveGoogleOAuthVerifier:
    """Production Google OAuth 2.0 verifier using httpx + google-auth."""

    async def exchange_and_verify(
        self,
        *,
        settings: Settings,
        code: str,
        expected_nonce: str,
    ) -> GoogleIdentity:
        if not settings.google_oauth_configured:
            raise RuntimeError("Google OAuth is not configured.")

        async with httpx.AsyncClient(timeout=10.0) as client:
            token_resp = await client.post(
                GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
        if token_resp.status_code != 200:
            raise ValueError("Google authorization code exchange failed.")

        token_data = token_resp.json()
        raw_id_token = token_data.get("id_token")
        if not raw_id_token or not isinstance(raw_id_token, str):
            raise ValueError("Google token response did not include an ID token.")

        claims = google_id_token.verify_oauth2_token(
            raw_id_token,
            google_requests.Request(),
            audience=settings.google_client_id,
        )

        issuer = claims.get("iss")
        if issuer not in ALLOWED_GOOGLE_ISSUERS:
            raise ValueError("Invalid Google ID token issuer.")

        nonce = claims.get("nonce")
        if not isinstance(nonce, str) or not constant_time_equals(nonce, expected_nonce):
            raise ValueError("Invalid Google ID token nonce.")

        sub = claims.get("sub")
        email = claims.get("email")
        if not sub or not email:
            raise ValueError("Google ID token missing required subject or email claim.")

        if claims.get("email_verified") is not True:
            raise ValueError("Google account email is not verified.")

        return GoogleIdentity(
            subject=str(sub),
            email=str(email).strip().lower(),
            full_name=str(claims.get("name") or email.split("@")[0])[:120],
            email_verified=True,
        )


def get_google_oauth_verifier() -> GoogleOAuthVerifier:
    """FastAPI dependency returning the Google OAuth verifier implementation."""
    return LiveGoogleOAuthVerifier()
