"""In-memory brute-force protection for authentication attempts.

This protects a single application process. Deployments with multiple
workers should also enforce authentication rate limits at the edge.
"""

from __future__ import annotations

import time

from fastapi import HTTPException, status


class LoginThrottle:
    def __init__(
        self,
        *,
        max_failures: int = 10,
        window_seconds: int = 900,
    ) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, list[float]] = {}

    def _prune(self, key: str) -> list[float]:
        cutoff = time.monotonic() - self.window_seconds
        attempts = [
            attempt
            for attempt in self._failures.get(key, [])
            if attempt >= cutoff
        ]

        if attempts:
            self._failures[key] = attempts
        else:
            self._failures.pop(key, None)

        return attempts

    def check(self, key: str) -> None:
        attempts = self._prune(key)

        if len(attempts) >= self.max_failures:
            retry_after = max(
                1,
                int(
                    self.window_seconds
                    - (time.monotonic() - attempts[0])
                ),
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed sign-in attempts. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )

    def record_failure(self, key: str) -> None:
        self._prune(key)
        self._failures.setdefault(key, []).append(time.monotonic())

    def clear(self, key: str) -> None:
        self._failures.pop(key, None)


login_throttle = LoginThrottle()


def login_throttle_key(ip_address: str, email: str) -> str:
    return f"{ip_address}:{email.strip().lower()}"
