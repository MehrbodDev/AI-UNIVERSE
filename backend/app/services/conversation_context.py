"""Build bounded, provider-specific conversation history."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.config.settings import settings
from app.db.models import Message
from app.providers.models import ProviderMessage


REPLY_TO_USER_MESSAGE = "reply_to_user_message_id"
RETRY_OF_USER_MESSAGE = "retry_of_user_message_id"


@dataclass
class _Turn:
    user: Message
    assistants: dict[str, Message] = field(default_factory=dict)


def _ordered(messages: Sequence[Message]) -> list[Message]:
    """Return messages in stable conversation order."""

    return sorted(
        messages,
        key=lambda message: (message.created_at, message.id),
    )


def _limit_history(
    history: list[ProviderMessage],
    *,
    max_messages: int,
    max_chars: int,
) -> list[ProviderMessage]:
    """Keep the newest messages within message and character budgets."""

    if max_messages <= 0 or max_chars <= 0:
        return []

    selected: list[ProviderMessage] = []
    remaining = max_chars

    for item in reversed(history):
        if len(selected) >= max_messages:
            break

        cost = len(item.content) + 1

        if cost > remaining:
            break

        selected.append(item)
        remaining -= cost

    selected.reverse()

    while selected and selected[0].role == "assistant":
        selected.pop(0)

    return selected


def build_provider_history(
    messages: Sequence[Message],
    provider_id: str,
    *,
    max_messages: int | None = None,
    max_chars: int | None = None,
) -> list[ProviderMessage]:
    """
    Build history for one provider.

    User messages are shared across providers. Assistant messages are included
    only when they belong to the requested provider and succeeded. Retried
    assistant messages are associated with their original user turn when
    retry metadata is present, which prevents duplicate or out-of-order turns.
    """

    if not isinstance(provider_id, str) or not provider_id.strip():
        raise ValueError("Provider ID must be a non-empty string.")

    message_limit = (
        settings.max_context_messages
        if max_messages is None
        else max_messages
    )
    character_limit = (
        settings.max_context_chars
        if max_chars is None
        else max_chars
    )

    turns: list[_Turn] = []
    turns_by_user_id: dict[str, _Turn] = {}

    for message in _ordered(messages):
        if message.role == "user":
            content = (message.content or "").strip()

            if not content:
                continue

            turn = _Turn(user=message)
            turns.append(turn)
            turns_by_user_id[message.id] = turn
            continue

        if message.role != "assistant":
            continue

        if message.provider != provider_id:
            continue

        if message.status != "success":
            continue

        content = (message.content or "").strip()

        if not content:
            continue

        owner_id: str | None = None
        metadata = message.extra

        if isinstance(metadata, dict):
            for key in (
                REPLY_TO_USER_MESSAGE,
                RETRY_OF_USER_MESSAGE,
            ):
                candidate = metadata.get(key)

                if isinstance(candidate, str):
                    owner_id = candidate
                    break

        turn = turns_by_user_id.get(owner_id) if owner_id else None

        if turn is None and turns:
            turn = turns[-1]

        if turn is not None:
            # Keep the latest successful reply for this provider and turn.
            turn.assistants[provider_id] = message

    history: list[ProviderMessage] = []

    for turn in turns:
        history.append(
            ProviderMessage(
                role="user",
                content=turn.user.content,
            )
        )
        assistant = turn.assistants.get(provider_id)

        if assistant is not None:
            history.append(
                ProviderMessage(
                    role="assistant",
                    content=assistant.content,
                )
            )

    return _limit_history(
        history,
        max_messages=message_limit,
        max_chars=character_limit,
    )
