"""Opaque token generation and hashing helpers."""

from __future__ import annotations

import hashlib
import hmac
import secrets


def generate_token() -> str:
    """Return a high-entropy URL-safe opaque token."""

    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Hash a bearer token before it is stored in the database."""

    if not isinstance(token, str) or not token:
        raise ValueError("Token must be a non-empty string.")

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_equal(left: str, right: str) -> bool:
    """Compare two tokens in constant time."""

    if not isinstance(left, str) or not isinstance(right, str):
        return False

    return hmac.compare_digest(left, right)
