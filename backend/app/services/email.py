"""Provider-independent email delivery with SMTP support."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Protocol

import anyio
from fastapi import Request

from app.config.settings import AppSettings, settings


logger = logging.getLogger("ai_universe.email")


class EmailDeliveryError(Exception):
    """Raised when email delivery fails; callers must not expose details."""


class EmailSender(Protocol):
    @property
    def configured(self) -> bool: ...

    async def send(self, to: str, subject: str, text: str) -> None: ...


class DisabledEmailSender:
    configured = False

    async def send(self, to: str, subject: str, text: str) -> None:
        raise EmailDeliveryError("Email delivery is not configured.")


class ConsoleEmailSender:
    configured = False

    async def send(self, to: str, subject: str, text: str) -> None:
        # Never log message bodies: they contain verification/reset tokens.
        logger.info(
            "Development email accepted",
            extra={"recipient_domain": to.rsplit("@", 1)[-1], "subject": subject},
        )


class SmtpEmailSender:
    configured = True

    def __init__(self, config: AppSettings) -> None:
        if config.email_backend != "smtp":
            raise ValueError("SMTP sender requires EMAIL_BACKEND=smtp.")

        if not config.smtp_host:
            raise ValueError("SMTP_HOST is required.")

        self.config = config
        self._ssl_context = ssl.create_default_context()

    def _send_sync(self, message: EmailMessage) -> None:
        if self.config.smtp_ssl:
            server: smtplib.SMTP = smtplib.SMTP_SSL(
                self.config.smtp_host,
                self.config.smtp_port,
                timeout=self.config.smtp_timeout,
                context=self._ssl_context,
            )
        else:
            server = smtplib.SMTP(
                self.config.smtp_host,
                self.config.smtp_port,
                timeout=self.config.smtp_timeout,
            )

        try:
            if self.config.smtp_starttls and not self.config.smtp_ssl:
                server.starttls(context=self._ssl_context)

            if self.config.smtp_username:
                password = (
                    self.config.smtp_password.get_secret_value()
                    if self.config.smtp_password
                    else ""
                )
                server.login(self.config.smtp_username, password)

            server.send_message(message)
        finally:
            try:
                server.quit()
            except Exception:
                server.close()

    async def send(self, to: str, subject: str, text: str) -> None:
        message = EmailMessage()
        message["From"] = self.config.email_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)

        last_error: Exception | None = None

        for attempt in range(self.config.email_max_retries):
            try:
                await anyio.to_thread.run_sync(self._send_sync, message)
                return
            except Exception as exc:
                last_error = exc
                if attempt + 1 < self.config.email_max_retries:
                    await anyio.sleep(0.5 * (2**attempt))

        logger.error(
            "SMTP delivery failed",
            extra={"recipient_domain": to.rsplit("@", 1)[-1]},
        )
        raise EmailDeliveryError("Email delivery failed.") from last_error


def create_email_sender(config: AppSettings | None = None) -> EmailSender:
    current = config or settings

    if current.email_backend == "smtp":
        return SmtpEmailSender(current)

    if current.email_backend == "console":
        return ConsoleEmailSender()

    return DisabledEmailSender()


def get_email_sender(request: Request) -> EmailSender:
    sender = getattr(request.app.state, "email_sender", None)

    if sender is None:
        raise RuntimeError("The email sender has not been initialized.")

    return sender
