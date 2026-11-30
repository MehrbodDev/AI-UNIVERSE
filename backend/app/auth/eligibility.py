"""Server-enforced adult eligibility policy."""

from __future__ import annotations

from datetime import date

MINIMUM_AGE = 18


def calculate_age(date_of_birth: date, today: date | None = None) -> int:
    """Return completed years of age for a date of birth."""

    if not isinstance(date_of_birth, date):
        raise ValueError("Date of birth must be a date.")

    reference = today or date.today()

    if date_of_birth > reference:
        raise ValueError("Date of birth cannot be in the future.")

    return (
        reference.year
        - date_of_birth.year
        - (
            (reference.month, reference.day)
            < (date_of_birth.month, date_of_birth.day)
        )
    )


def require_adult(
    date_of_birth: date,
    today: date | None = None,
) -> None:
    """Reject users who do not meet the minimum age requirement."""

    if calculate_age(date_of_birth, today) < MINIMUM_AGE:
        raise ValueError(
            "AI UNIVERSE is available only to users aged 18 or older."
        )
