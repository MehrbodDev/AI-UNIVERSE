from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import HTTPException

from app.config.settings import settings
from app.core.throttle import (
    MemoryThrottle,
    RedisThrottle,
    create_throttle,
)
from app.services.usage import ensure_quota


@pytest.mark.asyncio
async def test_memory_consume_amount_is_atomic():
    throttle = MemoryThrottle(settings)

    results = await asyncio.gather(
        *[
            throttle.consume_amount(
                "quota:user",
                limit=3,
                window_seconds=60,
                amount=1,
            )
            for _ in range(10)
        ]
    )

    assert sum(results) == 3


@pytest.mark.asyncio
async def test_redis_consume_amount_is_atomic():
    client = FakeRedis(decode_responses=True)
    throttle = RedisThrottle(client, settings)

    results = await asyncio.gather(
        *[
            throttle.consume_amount(
                "quota:user",
                limit=3,
                window_seconds=60,
                amount=1,
            )
            for _ in range(10)
        ]
    )

    assert sum(results) == 3
    await throttle.aclose()


@pytest.mark.asyncio
async def test_quota_uses_atomic_throttle(monkeypatch):
    throttle = MemoryThrottle(settings)
    user = SimpleNamespace(id="quota-user")

    monkeypatch.setattr(settings, "rate_limit_per_minute", 2)
    monkeypatch.setattr(settings, "daily_request_quota", 100)

    await ensure_quota(
        None,  # type: ignore[arg-type]
        user,  # type: ignore[arg-type]
        requested=2,
        throttle=throttle,
    )

    with pytest.raises(HTTPException) as error:
        await ensure_quota(
            None,  # type: ignore[arg-type]
            user,  # type: ignore[arg-type]
            requested=1,
            throttle=throttle,
        )

    assert error.value.status_code == 429


@pytest.mark.asyncio
async def test_memory_begin_login_is_atomic():
    throttle = MemoryThrottle(settings)

    results = await asyncio.gather(
        *[throttle.begin_login("ip:user") for _ in range(25)]
    )

    assert sum(results) == settings.login_max_failures
    assert await throttle.begin_login("ip:user") is False

    await throttle.clear_login("ip:user")
    assert await throttle.begin_login("ip:user") is True


@pytest.mark.asyncio
async def test_memory_throttle_limits_login_failures():
    throttle = MemoryThrottle(settings)

    for _ in range(settings.login_max_failures):
        await throttle.record_login_failure("ip:user")

    with pytest.raises(Exception) as error:
        await throttle.check_login("ip:user")

    assert getattr(error.value, "status_code", None) == 429

    await throttle.clear_login("ip:user")
    await throttle.check_login("ip:user")


@pytest.mark.asyncio
async def test_redis_begin_login_is_atomic():
    client = FakeRedis(decode_responses=True)
    throttle = RedisThrottle(client, settings)

    results = await asyncio.gather(
        *[throttle.begin_login("ip:user") for _ in range(25)]
    )

    assert sum(results) == settings.login_max_failures
    assert await throttle.begin_login("ip:user") is False

    await throttle.clear_login("ip:user")
    assert await throttle.begin_login("ip:user") is True
    await throttle.aclose()


@pytest.mark.asyncio
async def test_redis_throttle_limits_login_failures():
    client = FakeRedis(decode_responses=True)
    throttle = RedisThrottle(client, settings)

    for _ in range(settings.login_max_failures):
        await throttle.record_login_failure("ip:user")

    with pytest.raises(Exception) as error:
        await throttle.check_login("ip:user")

    assert getattr(error.value, "status_code", None) == 429

    await throttle.clear_login("ip:user")
    await throttle.check_login("ip:user")
    await throttle.aclose()


@pytest.mark.asyncio
async def test_redis_throttle_consume_is_atomic():
    client = FakeRedis(decode_responses=True)
    throttle = RedisThrottle(client, settings)

    results = [
        await throttle.consume(
            "reset:ip:user",
            limit=2,
            window_seconds=60,
        )
        for _ in range(3)
    ]

    assert results == [True, True, False]
    await throttle.aclose()


@pytest.mark.asyncio
async def test_production_requires_shared_throttle(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "redis_url", None)

    with pytest.raises(RuntimeError, match="REDIS_URL"):
        await create_throttle()


@pytest.mark.asyncio
async def test_development_uses_memory_throttle(monkeypatch):
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "redis_url", None)

    throttle = await create_throttle()

    assert isinstance(throttle, MemoryThrottle)
    await throttle.aclose()
