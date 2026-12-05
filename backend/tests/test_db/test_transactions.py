from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import Conversation, Message, User, UserPreference
from app.db.session import SessionLocal


def email() -> str:
    return f"tx-{uuid.uuid4().hex}@example.com"


@pytest.mark.asyncio
async def test_rollback_discards_uncommitted_rows():
    user_id = None

    async with SessionLocal() as db:
        user = User(
            email=email(),
            password_hash="test-only-hash",
            date_of_birth=date(2000, 1, 1),
        )
        db.add(user)
        await db.flush()
        user_id = user.id
        await db.rollback()

    async with SessionLocal() as db:
        assert await db.get(User, user_id) is None


@pytest.mark.asyncio
async def test_unique_email_constraint_rolls_back_cleanly():
    duplicate = email()

    async with SessionLocal() as db:
        db.add(
            User(
                email=duplicate,
                password_hash="test-only-hash",
                date_of_birth=date(2000, 1, 1),
            )
        )
        await db.commit()

    async with SessionLocal() as db:
        db.add(
            User(
                email=duplicate,
                password_hash="test-only-hash",
                date_of_birth=date(2000, 1, 1),
            )
        )

        with pytest.raises(IntegrityError):
            await db.commit()

        await db.rollback()

    async with SessionLocal() as db:
        from sqlalchemy import func, select

        count = await db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.email == duplicate)
        )

        assert count == 1


@pytest.mark.asyncio
async def test_deleting_user_cascades_to_conversations_and_messages():
    async with SessionLocal() as db:
        user = User(
            email=email(),
            password_hash="test-only-hash",
            date_of_birth=date(2000, 1, 1),
        )
        db.add(user)
        await db.flush()

        db.add(UserPreference(user_id=user.id))

        conversation = Conversation(
            user_id=user.id,
            title="Cascade test",
            module="chat",
            provider_ids=["mock"],
        )
        db.add(conversation)
        await db.flush()

        db.add(
            Message(
                conversation_id=conversation.id,
                role="user",
                content="cascade",
            )
        )
        await db.commit()

        user_id = user.id
        conversation_id = conversation.id

    async with SessionLocal() as db:
        user = await db.get(User, user_id)
        assert user is not None
        await db.delete(user)
        await db.commit()

    async with SessionLocal() as db:
        assert await db.get(User, user_id) is None
        assert await db.get(Conversation, conversation_id) is None
