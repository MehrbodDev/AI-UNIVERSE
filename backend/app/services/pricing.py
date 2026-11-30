"""Configurable provider pricing helpers.

Costs are only reported when the owner configures explicit pricing for a
model. AI UNIVERSE never invents cost values for providers that do not
expose them.
"""

from __future__ import annotations

from app.config.settings import settings


def calculate_cost(
    model: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> float | None:
    if not model or input_tokens is None or output_tokens is None:
        return None

    pricing = settings.provider_pricing.get(model)

    if pricing is None:
        pricing = settings.provider_pricing.get(model.lower())

    if pricing is None:
        return None

    input_price = pricing.get("input_per_million", 0.0)
    output_price = pricing.get("output_per_million", 0.0)

    cost = (
        (input_tokens / 1_000_000) * input_price
        + (output_tokens / 1_000_000) * output_price
    )

    return round(cost, 8)
