"""Email delivery abstraction for verification and password reset workflows.

Never logs raw tokens or sensitive URLs in production.
"""

from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import Settings

logger = logging.getLogger("app.email")


@dataclass(frozen=True)
class EmailPayload:
    to_email: str
    subject: str
    text_body: str


class EmailService:
    """Send transactional auth emails via SMTP or safe console fallback in dev/test."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, payload: EmailPayload) -> None:
        if self.settings.email_provider == "smtp":
            self._send_smtp(payload)
            return

        if self.settings.is_production:
            raise RuntimeError("EMAIL_PROVIDER=console is not permitted in production.")

        # Safe metadata log only — never log raw tokens or plaintext passwords.
        logger.info(
            "email_queued_console",
            extra={"event": "email_queued_console"},
        )

    def _send_smtp(self, payload: EmailPayload) -> None:
        if not self.settings.smtp_host:
            raise RuntimeError("SMTP_HOST must be configured when EMAIL_PROVIDER=smtp.")

        msg = EmailMessage()
        msg["From"] = self.settings.email_from_address
        msg["To"] = payload.to_email
        msg["Subject"] = payload.subject
        msg.set_content(payload.text_body)

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as client:
            if self.settings.smtp_use_tls:
                client.starttls()
            if self.settings.smtp_username and self.settings.smtp_password:
                client.login(self.settings.smtp_username, self.settings.smtp_password)
            client.send_message(msg)

    def send_verification_email(self, *, to_email: str, token: str) -> None:
        verify_url = f"{self.settings.frontend_url.rstrip('/')}/verify-email?token={token}"
        self.send(
            EmailPayload(
                to_email=to_email,
                subject="Verify your Acadly email address",
                text_body=(
                    "Welcome to Acadly.\n\n"
                    f"Verify your email address using this single-use link:\n{verify_url}\n\n"
                    "If you did not create this account, you can safely ignore this message."
                ),
            )
        )

    def send_password_reset_email(self, *, to_email: str, token: str) -> None:
        reset_url = f"{self.settings.frontend_url.rstrip('/')}/reset-password?token={token}"
        self.send(
            EmailPayload(
                to_email=to_email,
                subject="Reset your Acadly password",
                text_body=(
                    "We received a request to reset your Acadly password.\n\n"
                    f"Use this single-use expiring link:\n{reset_url}\n\n"
                    "If you did not request a password reset, you can safely ignore this email."
                ),
            )
        )

    def send_notification_email(
        self,
        *,
        to_email: str,
        subject: str,
        body: str,
        link_url: str | None = None,
    ) -> None:
        """Send a safe, synchronous transactional notification email.

        Never pass passwords, tokens, raw bank numbers, UPI IDs, or IFSC codes.
        Note: Delivery is synchronous (no background queue/outbox in Phase 10).
        """
        full_body = body
        if link_url:
            abs_url = f"{self.settings.frontend_url.rstrip('/')}{link_url}"
            full_body = f"{body}\n\nOpen in Assignment Wale:\n{abs_url}"
        self.send(
            EmailPayload(
                to_email=to_email,
                subject=subject[:180],
                text_body=full_body,
            )
        )
