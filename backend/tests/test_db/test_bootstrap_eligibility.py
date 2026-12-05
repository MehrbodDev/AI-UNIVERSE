from datetime import date, timedelta

import pytest

from app.services.accounts import ensure_bootstrap_admin, parse_bootstrap_date


def test_bootstrap_date_accepts_adult():
    today = date.today()
    exactly_18 = today.replace(year=today.year - 18)

    assert parse_bootstrap_date(exactly_18.isoformat()) == exactly_18


def test_bootstrap_date_rejects_underage():
    today = date.today()
    underage = today.replace(year=today.year - 17)

    with pytest.raises(ValueError, match="18 or older"):
        parse_bootstrap_date(underage.isoformat())


def test_bootstrap_date_rejects_future_date():
    future = date.today() + timedelta(days=1)

    with pytest.raises(ValueError, match="future"):
        parse_bootstrap_date(future.isoformat())


@pytest.mark.parametrize("value", ["", "not-a-date", "2020-13-40"])
def test_bootstrap_date_rejects_invalid_values(value):
    with pytest.raises(ValueError, match="valid ISO date"):
        parse_bootstrap_date(value)


@pytest.mark.asyncio
async def test_bootstrap_admin_rejects_ineligible_date(monkeypatch):
    today = date.today()
    underage = today.replace(year=today.year - 17)

    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", "bootstrap-test@example.com")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "AdminPassword123")
    monkeypatch.setenv(
        "BOOTSTRAP_ADMIN_DATE_OF_BIRTH",
        underage.isoformat(),
    )

    with pytest.raises(ValueError, match="18 or older"):
        await ensure_bootstrap_admin()
