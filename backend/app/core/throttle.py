"""Shared authentication throttling.

Production deployments must configure Redis. Development and tests may use the
in-process backend. A production process refuses to start without a shared
backend instead of silently falling back to process-local state.
"""

from __future__ import annotations

import asyncio
import time
from typing import Protocol

from fastapi import HTTPException, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config.settings import AppSettings, settings


class Throttle(Protocol):
    async def begin_login(self, key: str) -> bool: ...

    async def check_login(self, key: str) -> None: ...

    async def record_login_failure(self, key: str) -> int: ...

    async def clear_login(self, key: str) -> None: ...

    async def consume(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> bool: ...

    async def consume_amount(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: int,
        amount: int,
    ) -> bool: ...

    async def ping(self) -> bool: ...

    async def aclose(self) -> None: ...


def _throttle_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Shared throttling is temporarily unavailable.",
        headers={"Retry-After": "5"},
    )


def _rate_limited(retry_after: int, detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": str(max(1, retry_after))},
    )


class MemoryThrottle:
    """Single-process fallback for development and tests only."""

    def __init__(self, config: AppSettings) -> None:
        self.config = config
        self._buckets: dict[str, tuple[float, int]] = {}
        self._lock = asyncio.Lock()

    async def _snapshot(self, key: str) -> tuple[float, int]:
        now = time.monotonic()
        reset_at, count = self._buckets.get(key, (now, 0))

        if now >= reset_at:
            return now + self.config.login_window_seconds, 0

        return reset_at, count

    async def check_login(self, key: str) -> None:
        async with self._lock:
            reset_at, count = await self._snapshot(key)

        if count >= self.config.login_max_failures:
            raise _rate_limited(
                int(max(1, reset_at - time.monotonic())),
                "Too many failed sign-in attempts. Try again later.",
            )

    async def begin_login(self, key: str) -> bool:
        async with self._lock:
            now = time.monotonic()
            reset_at, count = self._buckets.get(key, (now, 0))

            if now >= reset_at:
                reset_at, count = (
                    now + self.config.login_window_seconds,
                    0,
                )

            count += 1
            self._buckets[key] = (reset_at, count)

            return count <= self.config.login_max_failures

    async def record_login_failure(self, key: str) -> int:
        async with self._lock:
            reset_at, count = await self._snapshot(key)
            count += 1
            self._buckets[key] = (
                reset_at
                if reset_at > time.monotonic()
                else time.monotonic() + self.config.login_window_seconds,
                count,
            )
            return count

    async def clear_login(self, key: str) -> None:
        async with self._lock:
            self._buckets.pop(key, None)

    async def consume(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> bool:
        return await self.consume_amount(
            key,
            limit=limit,
            window_seconds=window_seconds,
            amount=1,
        )

    async def consume_amount(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: int,
        amount: int,
    ) -> bool:
        if amount <= 0:
            return False

        async with self._lock:
            now = time.monotonic()
            reset_at, count = self._buckets.get(key, (now, 0))

            if now >= reset_at:
                reset_at, count = now + window_seconds, 0

            if count + amount > limit:
                return False

            self._buckets[key] = (reset_at, count + amount)
            return True

    async def ping(self) -> bool:
        return True

    async def aclose(self) -> None:
        return None


class RedisThrottle:
    """Shared throttle backend for multi-worker deployments."""

    _consume_script = """
    local current = redis.call('INCR', KEYS[1])
    if current == 1 then
      redis.call('EXPIRE', KEYS[1], ARGV[1])
    end
    return current
    """

    _amount_script = """
    local amount = tonumber(ARGV[2])
    local current = redis.call('INCRBY', KEYS[1], amount)
    if current == amount then
      redis.call('EXPIRE', KEYS[1], ARGV[1])
    end
    return current
    """

    def __init__(self, client: Redis, config: AppSettings) -> None:
        self.client = client
        self.config = config
        self._consume = client.register_script(self._consume_script)
        self._consume_amount = client.register_script(self._amount_script)

    @staticmethod
    def _key(key: str) -> str:
        return f"aiu:throttle:{key}"

    async def ping(self) -> bool:
        try:
            await self.client.ping()
        except RedisError:
            raise _throttle_unavailable() from None

        return True

    async def check_login(self, key: str) -> None:
        try:
            redis_key = self._key(f"login:{key}")
            count = int(await self.client.get(redis_key) or 0)

            if count >= self.config.login_max_failures:
                ttl = int(await self.client.ttl(redis_key) or 1)
                raise _rate_limited(
                    max(1, ttl),
                    "Too many failed sign-in attempts. Try again later.",
                )
        except RedisError:
            raise _throttle_unavailable() from None

    async def begin_login(self, key: str) -> bool:
        try:
            current = int(
                await self._consume_amount(
                    keys=[self._key(f"login:{key}")],
                    args=[self.config.login_window_seconds, 1],
                )
            )
        except RedisError:
            raise _throttle_unavailable() from None

        return current <= self.config.login_max_failures

    async def record_login_failure(self, key: str) -> int:
        try:
            redis_key = self._key(f"login:{key}")
            count = int(await self.client.incr(redis_key))

            if count == 1:
                await self.client.expire(
                    redis_key,
                    self.config.login_window_seconds,
                )
        except RedisError:
            raise _throttle_unavailable() from None

        return count

    async def clear_login(self, key: str) -> None:
        try:
            await self.client.delete(self._key(f"login:{key}"))
        except RedisError:
            raise _throttle_unavailable() from None

    async def consume(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> bool:
        return await self.consume_amount(
            key,
            limit=limit,
            window_seconds=window_seconds,
            amount=1,
        )

    async def consume_amount(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: int,
        amount: int,
    ) -> bool:
        if amount <= 0:
            return False

        try:
            current = int(
                await self._consume_amount(
                    keys=[self._key(f"request:{key}")],
                    args=[window_seconds, amount],
                )
            )
        except RedisError:
            raise _throttle_unavailable() from None

        return current <= limit

    async def aclose(self) -> None:
        try:
            await self.client.aclose()
        except RedisError:
            pass


async def create_throttle() -> Throttle:
    """Create the throttle backend, failing closed in production."""

    if settings.redis_url:
        client = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
            retry_on_timeout=False,
            health_check_interval=30,
        )

        try:
            await client.ping()
        except Exception as exc:
            await client.aclose()
            raise RuntimeError(
                "Redis throttling is configured but unreachable."
            ) from exc

        return RedisThrottle(client, settings)

    if settings.environment not in {"development", "testing"}:
        raise RuntimeError(
            "REDIS_URL is required outside development/testing for shared "
            "authentication throttling. Process-local throttling is not safe "
            "across workers."
        )

    return MemoryThrottle(settings)


def get_throttle(request: Request) -> Throttle:
    throttle = getattr(request.app.state, "throttle", None)

    if throttle is None:
        raise RuntimeError("The throttle backend has not been initialized.")

    return throttle
