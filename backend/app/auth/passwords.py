"""Password hashing and policy helpers."""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

from app.config.settings import settings


_hasher = PasswordHasher()

MIN_PASSWORD_LENGTH = settings.password_min_length
MAX_PASSWORD_LENGTH = 256


def validate_password_strength(password: str) -> str:
    """Validate a password without storing or logging it."""

    if not isinstance(password, str):
        raise ValueError("Password must be a string.")

    if password != password.strip():
        raise ValueError(
            "Password cannot start or end with whitespace."
        )

    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
        )

    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at most {MAX_PASSWORD_LENGTH} characters."
        )

    if password.lower() == password or password.upper() == password:
        raise ValueError(
            "Password must contain both uppercase and lowercase letters."
        )

    if not any(character.isdigit() for character in password):
        raise ValueError("Password must contain at least one number.")

    return password


def hash_password(password: str) -> str:
    validate_password_strength(password)
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a password against an Argon2 hash."""

    try:
        return _hasher.verify(password_hash, password)
    except (
        InvalidHashError,
        VerificationError,
        VerifyMismatchError,
    ):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True
