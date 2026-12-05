from __future__ import annotations

import smtplib

import pytest

from app.config.settings import AppSettings
from app.services.email import (
    DisabledEmailSender,
    EmailDeliveryError,
    SmtpEmailSender,
    create_email_sender,
)


class FakeSMTP:
    instances: list["FakeSMTP"] = []

    def __init__(self, host, port, timeout=None, context=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.context = context
        self.started_tls = False
        self.login_args = None
        self.message = None
        FakeSMTP.instances.append(self)

    def starttls(self, context=None):
        self.started_tls = True
        self.context = context

    def login(self, username, password):
        self.login_args = (username, password)

    def send_message(self, message):
        self.message = message

    def quit(self):
        return None

    def close(self):
        return None


def smtp_config(**overrides) -> AppSettings:
    values = {
        "email_backend": "smtp",
        "email_from": "no-reply@example.com",
        "smtp_host": "smtp.example.com",
        "smtp_port": 2525,
        "smtp_username": "smtp-user",
        "smtp_password": "smtp-pass",
        "smtp_starttls": True,
        "smtp_ssl": False,
        "email_max_retries": 1,
    }
    values.update(overrides)

    return AppSettings(**values)


@pytest.mark.asyncio
async def test_smtp_sender_sends_expected_message(monkeypatch):
    FakeSMTP.instances.clear()
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    sender = SmtpEmailSender(smtp_config())

    await sender.send(
        "recipient@example.com",
        "Test subject",
        "Test body",
    )

    server = FakeSMTP.instances[0]
    assert server.host == "smtp.example.com"
    assert server.port == 2525
    assert server.started_tls is True
    assert server.login_args == ("smtp-user", "smtp-pass")
    assert server.message["To"] == "recipient@example.com"
    assert server.message["Subject"] == "Test subject"
    assert "Test body" in server.message.get_content()


@pytest.mark.asyncio
async def test_smtp_sender_fails_closed_without_leaking_details(monkeypatch):
    class BrokenSMTP(FakeSMTP):
        def send_message(self, message):
            raise RuntimeError("smtp internals that must not leak")

    monkeypatch.setattr(smtplib, "SMTP", BrokenSMTP)
    sender = SmtpEmailSender(smtp_config(email_max_retries=1))

    with pytest.raises(EmailDeliveryError) as error:
        await sender.send(
            "recipient@example.com",
            "Test subject",
            "Test body",
        )

    assert "smtp internals" not in str(error.value)


def test_disabled_email_sender_is_not_configured():
    sender = create_email_sender(
        AppSettings(email_backend="disabled")
    )

    assert isinstance(sender, DisabledEmailSender)
    assert sender.configured is False
