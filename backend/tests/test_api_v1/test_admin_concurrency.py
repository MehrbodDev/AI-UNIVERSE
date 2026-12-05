"""Deterministic concurrency tests for administrator membership updates."""

from __future__ import annotations

import asyncio
import sqlite3
import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql

from app.api.v1.admin import _lock_admin_membership, update_user
from app.auth.dependencies import AuthContext
from app.db.models import User
from app.db.session import SessionLocal, engine
from app.schemas.admin import AdminUserUpdate


def _request() -> SimpleNamespace:
    return SimpleNamespace(
        client=SimpleNamespace(host="127.0.0.1"),
    )


def _new_admin(email: str) -> User:
    return User(
        email=email,
        password_hash="test-only-hash",
        display_name="Concurrency Admin",
        role="admin",
        is_active=True,
        date_of_birth=date(1990, 1, 1),
        email_verified_at=datetime.now(timezone.utc),
    )


@pytest.mark.usefixtures("client")
async def test_concurrent_admin_removals_keep_one_active_admin():
    """Two authenticated admins demoting each other cannot leave zero admins.

    Both requests authenticate before either commits. SQLite's ``BEGIN
    IMMEDIATE`` serializes the critical sections, so the second request must
    observe the first commit and reject the removal of the last active
    administrator.
    """

    suffix = uuid.uuid4().hex
    admin_a = _new_admin(f"concurrency-a-{suffix}@example.com")
    admin_b = _new_admin(f"concurrency-b-{suffix}@example.com")

    snapshot: dict[str, bool] = {}
    admin_a_id: str | None = None
    admin_b_id: str | None = None

    async with SessionLocal() as db:
        existing = (
            await db.execute(select(User).where(User.role == "admin"))
        ).scalars().all()
        snapshot = {user.id: user.is_active for user in existing}

        # Make the race unambiguous: exactly these two administrators are
        # active when both requests enter the critical section.
        for user in existing:
            user.is_active = False

        db.add_all([admin_a, admin_b])
        await db.commit()
        await db.refresh(admin_a)
        await db.refresh(admin_b)
        admin_a_id = admin_a.id
        admin_b_id = admin_b.id

    barrier = asyncio.Barrier(2)

    async def attempt(actor_id: str, target_id: str) -> int:
        async with SessionLocal() as db:
            actor = await db.get(User, actor_id)
            assert actor is not None
            await db.refresh(actor)
            assert actor.role == "admin"
            assert actor.is_active is True

            context = AuthContext(user=actor, session=None)

            # No sleeps: both requests wait here until both have
            # authenticated, then the database lock determines the order.
            await barrier.wait()

            try:
                await update_user(
                    target_id,
                    AdminUserUpdate(role="user"),
                    _request(),
                    auth=context,
                    db=db,
                )
            except HTTPException as error:
                return error.status_code

            return 200

    try:
        statuses = await asyncio.gather(
            attempt(admin_a_id, admin_b_id),
            attempt(admin_b_id, admin_a_id),
        )

        # Exactly one request may win. Any unexpected failure (lock error,
        # 500, both succeeding) propagates and fails the test rather than
        # being swallowed.
        assert sorted(statuses) == [200, 400]

        async with SessionLocal() as db:
            active_admins = await db.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "admin",
                    User.is_active.is_(True),
                )
            )
            assert active_admins == 1

            winner_id = (
                admin_a_id if statuses[0] == 200 else admin_b_id
            )
            loser_id = (
                admin_b_id if winner_id == admin_a_id else admin_a_id
            )

            winner = await db.get(User, winner_id)
            loser = await db.get(User, loser_id)

            assert winner is not None
            assert winner.role == "admin"
            assert winner.is_active is True

            assert loser is not None
            assert loser.role == "user"
            assert loser.is_active is True
    finally:
        async with SessionLocal() as db:
            for user_id, was_active in snapshot.items():
                user = await db.get(User, user_id)
                if user is not None:
                    user.is_active = was_active

            for user_id in (admin_a_id, admin_b_id):
                if user_id is None:
                    continue

                user = await db.get(User, user_id)
                if user is not None:
                    await db.delete(user)

            await db.commit()


class _FakeScalars:
    def all(self) -> list:
        return []


class _FakeResult:
    def scalars(self) -> _FakeScalars:
        return _FakeScalars()


class _FakeBind:
    class dialect:
        name = "postgresql"


class _CapturingSession:
    """Minimal AsyncSession stand-in for dialect-branch assertions."""

    def __init__(self) -> None:
        self.statements: list = []
        self.commit_calls = 0

    def get_bind(self) -> _FakeBind:
        return _FakeBind()

    async def execute(self, statement):
        self.statements.append(statement)
        return _FakeResult()

    async def commit(self) -> None:
        self.commit_calls += 1


async def test_postgresql_branch_uses_row_locking():
    """PostgreSQL must lock administrator rows with ``FOR UPDATE``."""

    db = _CapturingSession()

    members = await _lock_admin_membership(db)

    assert members == []
    assert db.commit_calls == 0
    assert len(db.statements) == 1

    sql = str(db.statements[0].compile(dialect=postgresql.dialect()))

    assert "FROM users" in sql
    assert "FOR UPDATE" in sql


@pytest.mark.usefixtures("client")
async def test_sqlite_branch_takes_immediate_write_lock():
    """SQLite must hold the database write lock before reading admins."""

    database = engine.url.database
    assert database

    async with SessionLocal() as db:
        await _lock_admin_membership(db)

        # timeout=0 keeps the contention check deterministic: the competing
        # writer fails immediately while the IMMEDIATE lock is held. No sleeps
        # and no busy-loop retries are involved.
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            other = sqlite3.connect(
                database,
                timeout=0,
                isolation_level=None,
            )
            try:
                other.execute("BEGIN IMMEDIATE")
            finally:
                other.close()
