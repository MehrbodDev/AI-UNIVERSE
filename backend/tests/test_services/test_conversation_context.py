from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.db.models import Message
from app.services.conversation_context import (
    RETRY_OF_USER_MESSAGE,
    build_provider_history,
)


BASE_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


def message(
    *,
    identifier: str,
    role: str,
    content: str,
    offset: int,
    provider: str | None = None,
    status: str = "success",
    request_group: str | None = None,
    retry_of: str | None = None,
) -> Message:
    return Message(
        id=identifier,
        conversation_id="conversation",
        role=role,
        content=content,
        provider=provider,
        status=status,
        request_group=request_group,
        extra=(
            {RETRY_OF_USER_MESSAGE: retry_of}
            if retry_of is not None
            else {}
        ),
        created_at=BASE_TIME + timedelta(seconds=offset),
    )


def test_history_contains_only_successful_replies_for_one_provider():
    messages = [
        message(
            identifier="u1",
            role="user",
            content="First question",
            offset=0,
            request_group="turn-1",
        ),
        message(
            identifier="m1",
            role="assistant",
            content="Mock answer",
            offset=1,
            provider="mock",
            request_group="turn-1",
        ),
        message(
            identifier="o1",
            role="assistant",
            content="OpenAI answer",
            offset=2,
            provider="openai",
            request_group="turn-1",
        ),
        message(
            identifier="o2",
            role="assistant",
            content="Failed OpenAI answer",
            offset=3,
            provider="openai",
            status="error",
            request_group="turn-1",
        ),
        message(
            identifier="u2",
            role="user",
            content="Second question",
            offset=4,
            request_group="turn-2",
        ),
    ]

    history = build_provider_history(messages, "mock")

    assert [(item.role, item.content) for item in history] == [
        ("user", "First question"),
        ("assistant", "Mock answer"),
        ("user", "Second question"),
    ]


def test_retry_metadata_replaces_duplicate_reply_without_reordering_turns():
    messages = [
        message(
            identifier="u1",
            role="user",
            content="Original question",
            offset=0,
            request_group="turn-1",
        ),
        message(
            identifier="a1",
            role="assistant",
            content="Original answer",
            offset=1,
            provider="mock",
            request_group="turn-1",
        ),
        message(
            identifier="u2",
            role="user",
            content="Later question",
            offset=2,
            request_group="turn-2",
        ),
        message(
            identifier="a2",
            role="assistant",
            content="Later answer",
            offset=3,
            provider="mock",
            request_group="turn-2",
        ),
        message(
            identifier="retry-a1",
            role="assistant",
            content="Retried original answer",
            offset=4,
            provider="mock",
            request_group="retry-turn",
            retry_of="u1",
        ),
    ]

    history = build_provider_history(messages, "mock")

    assert [(item.role, item.content) for item in history] == [
        ("user", "Original question"),
        ("assistant", "Retried original answer"),
        ("user", "Later question"),
        ("assistant", "Later answer"),
    ]


def test_history_is_bounded_by_message_and_character_limits():
    messages = [
        message(
            identifier=f"u{index}",
            role="user",
            content=f"Question {index} " + ("x" * 20),
            offset=index,
            request_group=f"turn-{index}",
        )
        for index in range(10)
    ]

    by_messages = build_provider_history(
        messages,
        "mock",
        max_messages=3,
        max_chars=10_000,
    )
    assert len(by_messages) == 3
    assert by_messages[-1].content.startswith("Question 9")

    by_chars = build_provider_history(
        messages,
        "mock",
        max_messages=100,
        max_chars=80,
    )
    assert sum(len(item.content) + 1 for item in by_chars) <= 80
    assert by_chars[-1].content.startswith("Question 9")
