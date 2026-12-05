from __future__ import annotations

import asyncio
import os
import uuid

import pytest
from redis.asyncio import Redis

from app.config.settings import AppSettings
from app.core.throttle import RedisThrottle


@pytest.mark.asyncio
async def test_real_redis_atomic_login_and_quota():
    url = os.getenv("INTEGRATION_REDIS_URL")

    if not url:
        pytest.skip("INTEGRATION_REDIS_URL is not configured")

    client = Redis.from_url(url, decode_responses=True)
    await client.ping()

    config = AppSettings(
        environment="testing",
        login_max_failures=3,
        login_window_seconds=60,
    )
    throttle = RedisThrottle(client, config)
    suffix = uuid.uuid4().hex

    try:
        login_key = f"real-login:{suffix}"
        results = await asyncio.gather(
            *[throttle.begin_login(login_key) for _ in range(20)]
        )
        assert sum(results) == 3
        assert await throttle.begin_login(login_key) is False

        quota_key = f"real-quota:{suffix}"
        quota_results = await asyncio.gather(
            *[
                throttle.consume_amount(
                    quota_key,
                    limit=3,
                    window_seconds=60,
                    amount=1,
                )
                for _ in range(20)
            ]
        )
        assert sum(quota_results) == 3
    finally:
        async for key in client.scan_iter(
            match=f"aiu:throttle:*{suffix}*"
        ):
            await client.delete(key)

        await throttle.aclose()
