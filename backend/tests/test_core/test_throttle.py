import pytest
from fakeredis.aioredis import FakeRedis

from app.config.settings import settings
from app.core.throttle import (
    MemoryThrottle,
    RedisThrottle,
    create_throttle,
)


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
