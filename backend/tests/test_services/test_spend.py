from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.config.settings import settings
from app.db.base import Base
from app.db.models import UsageBudget, UsageReservation, User
from app.db.session import SessionLocal, engine
from app.providers.base import BaseProvider
from app.providers.registry import registry
from app.services.usage import (
    release_spend,
    reserve_spend,
    usage_summary,
)


@pytest.fixture(autouse=True)
async def ensure_schema():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


class UnpricedProvider(BaseProvider):
    provider_name = "external-test"
    model_name = "external-test-model"

    async def chat(self, message: str) -> str:
        return "external answer"


def _register_provider() -> UnpricedProvider:
    provider = UnpricedProvider()
    registry.register(provider)
    return provider


@pytest.mark.asyncio
async def test_unknown_external_cost_blocks_spend_limit(monkeypatch):
    email = f"spend-{uuid.uuid4().hex}@example.com"
    provider = _register_provider()

    try:
        async with SessionLocal() as db:
            user = User(
                email=email,
                password_hash="test-only-hash",
                date_of_birth=date(2000, 1, 1),
                email_verified_at=datetime.now(timezone.utc),
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)

            monkeypatch.setattr(
                settings,
                "monthly_spend_limit_usd",
                1.0,
            )

            with pytest.raises(HTTPException) as error:
                await reserve_spend(db, user, [provider.provider_name])

            assert error.value.status_code == 503
            assert "pricing" in error.value.detail.lower() or (
                "spend" in error.value.detail.lower()
            )

            summary = await usage_summary(db, user)
            assert summary.unknown_cost_present is False
    finally:
        registry.unregister(provider.provider_name)


@pytest.mark.asyncio
async def test_expired_reservation_is_persisted_before_blocking(monkeypatch):
    """A crashed request's reservation must be charged once, not forever.

    Processing an expired reservation marks the month unaccounted and raises
    immediately. That accounting has to be committed before the exception is
    raised; otherwise the rollback restores the reservation to "reserved" and
    every later request repeats the same charge and fails closed forever.
    """

    email = f"expired-{uuid.uuid4().hex}@example.com"
    now = datetime.now(timezone.utc)
    period = now.strftime("%Y-%m")

    monkeypatch.setattr(settings, "monthly_spend_limit_usd", 1.0)
    monkeypatch.setattr(
        "app.services.usage.utcnow",
        lambda: now,
    )

    async with SessionLocal() as db:
        user = User(
            email=email,
            password_hash="test-only-hash",
            date_of_birth=date(2000, 1, 1),
            email_verified_at=now,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        db.add(
            UsageBudget(
                user_id=user.id,
                period=period,
                settled_usd=0.0,
                unknown_cost=False,
            )
        )
        reservation = UsageReservation(
            user_id=user.id,
            amount_usd=0.25,
            status="reserved",
            created_at=now - timedelta(minutes=10),
            expires_at=now - timedelta(minutes=1),
        )
        db.add(reservation)
        await db.commit()
        reservation_id = reservation.id
        user_id = user.id

        with pytest.raises(HTTPException) as error:
            await reserve_spend(db, user, ["mock"])

        assert error.value.status_code == 503

    # A later request must not charge the same expired reservation again.
    async with SessionLocal() as db:
        user = await db.get(User, user_id)
        assert user is not None

        with pytest.raises(HTTPException) as repeated:
            await reserve_spend(db, user, ["mock"])

        assert repeated.value.status_code == 503
        assert "costs are unknown" in repeated.value.detail.lower()

    async with SessionLocal() as db:
        stored = await db.get(UsageReservation, reservation_id)
        stored_budget = await db.scalar(
            select(UsageBudget).where(
                UsageBudget.user_id == user_id,
                UsageBudget.period == period,
            )
        )

        assert stored is not None
        assert stored.status == "expired"
        assert stored_budget is not None
        assert stored_budget.unknown_cost is True
        assert stored_budget.settled_usd == pytest.approx(0.25)


def test_unpriced_external_usage_is_marked_unknown_and_blocks_limit(
    client,
    account,
    monkeypatch,
):
    from app.config.settings import settings as config

    provider = _register_provider()

    try:
        created = client.post(
            "/api/v1/conversations",
            json={
                "module": "chat",
                "provider_ids": ["mock", provider.provider_name],
            },
            headers={"X-CSRF-Token": account.csrf},
        )
        conversation_id = created.json()["id"]

        sent = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={
                "message": "Unknown cost test",
                "provider_ids": ["mock", provider.provider_name],
            },
            headers={"X-CSRF-Token": account.csrf},
        )
        assert sent.status_code == 200

        summary = client.get("/api/v1/usage").json()
        assert summary["cost_available"] is False
        assert summary["unknown_cost_present"] is True

        monkeypatch.setattr(config, "monthly_spend_limit_usd", 1.0)

        blocked = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={
                "message": "Second unknown cost request",
                "provider_ids": ["mock", provider.provider_name],
            },
            headers={"X-CSRF-Token": account.csrf},
        )

        assert blocked.status_code == 503
        assert "costs are unknown" in blocked.json()["detail"]
    finally:
        registry.unregister(provider.provider_name)


@pytest.mark.asyncio
async def test_reservations_prevent_budget_oversubscription(monkeypatch):
    email = f"reserve-{uuid.uuid4().hex}@example.com"
    provider = _register_provider()

    try:
        monkeypatch.setattr(settings, "monthly_spend_limit_usd", 0.5)
        monkeypatch.setattr(
            settings,
            "provider_pricing",
            {
                provider.model_name: {
                    "input_per_million": 1.0,
                    "output_per_million": 1.0,
                    "reserve_usd": 0.4,
                }
            },
        )

        async with SessionLocal() as db:
            user = User(
                email=email,
                password_hash="test-only-hash",
                date_of_birth=date(2000, 1, 1),
                email_verified_at=datetime.now(timezone.utc),
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)

            first = await reserve_spend(
                db,
                user,
                [provider.provider_name],
            )
            assert first is not None

            with pytest.raises(HTTPException) as error:
                await reserve_spend(
                    db,
                    user,
                    [provider.provider_name],
                )

            assert error.value.status_code == 429

            await release_spend(db, user, first)

            with pytest.raises(HTTPException) as released_error:
                await reserve_spend(
                    db,
                    user,
                    [provider.provider_name],
                )

            assert released_error.value.status_code == 503
            assert "unknown" in released_error.value.detail.lower()
    finally:
        registry.unregister(provider.provider_name)


@pytest.mark.asyncio
async def test_configured_limit_requires_reserve_metadata(monkeypatch):
    email = f"reserve-meta-{uuid.uuid4().hex}@example.com"
    provider = _register_provider()

    try:
        monkeypatch.setattr(settings, "monthly_spend_limit_usd", 1.0)
        monkeypatch.setattr(
            settings,
            "provider_pricing",
            {
                provider.model_name: {
                    "input_per_million": 1.0,
                    "output_per_million": 1.0,
                }
            },
        )

        async with SessionLocal() as db:
            user = User(
                email=email,
                password_hash="test-only-hash",
                date_of_birth=date(2000, 1, 1),
                email_verified_at=datetime.now(timezone.utc),
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)

            with pytest.raises(HTTPException) as error:
                await reserve_spend(
                    db,
                    user,
                    [provider.provider_name],
                )

            assert error.value.status_code == 503
            assert "reserve_usd" in error.value.detail
    finally:
        registry.unregister(provider.provider_name)


def test_prebilling_provider_failures_are_not_unknown_costs():
    from app.schemas.conversation import ProviderResult, ResultError
    from app.services.usage import _result_cost

    for code in (
        "provider_not_registered",
        "provider_authentication_failed",
        "provider_rate_limit",
        "provider_connection_failed",
    ):
        result = ProviderResult(
            provider="external-test",
            status="error",
            error=ResultError(code=code, message="safe"),
        )

        assert _result_cost(result) == 0.0

    timeout = ProviderResult(
        provider="external-test",
        status="error",
        error=ResultError(code="provider_timeout", message="safe"),
    )

    assert _result_cost(timeout) is None
