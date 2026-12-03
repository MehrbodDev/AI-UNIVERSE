"""Provider orchestration with independent results and usage metadata."""

from __future__ import annotations

import asyncio
import time

from app.config.settings import settings
from app.providers.errors import (
    ProviderAuthenticationError,
    ProviderConnectionError,
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.providers.models import (
    ProviderMessage,
    ProviderRequest,
    ProviderResponse,
)
from app.providers.registry import registry
from app.schemas.conversation import (
    ProviderResult,
    ProviderUsagePublic,
    ResultError,
)
from app.services.pricing import calculate_cost


def result_error(error: ProviderError) -> ResultError:
    if isinstance(error, ProviderAuthenticationError):
        code = "provider_authentication_failed"
        message = "Provider authentication failed."
    elif isinstance(error, ProviderRateLimitError):
        code = "provider_rate_limit"
        message = "Provider rate limit was reached."
    elif isinstance(error, ProviderTimeoutError):
        code = "provider_timeout"
        message = "Provider request timed out."
    elif isinstance(error, ProviderConnectionError):
        code = "provider_connection_failed"
        message = "Provider connection failed."
    elif isinstance(error, ProviderResponseError):
        code = "provider_invalid_response"
        message = "Provider returned an invalid response."
    else:
        code = "provider_error"
        message = "AI provider error."

    return ResultError(
        code=code,
        message=message,
        retryable=error.retryable,
        retry_after=error.retry_after,
    )


def usage_for_response(
    response: ProviderResponse,
) -> ProviderUsagePublic:
    cost = response.cost_usd

    if response.provider == "mock":
        cost = 0.0
    elif cost is None:
        cost = calculate_cost(
            response.model,
            response.input_tokens,
            response.output_tokens,
        )

    return ProviderUsagePublic(
        input_tokens=response.input_tokens,
        output_tokens=response.output_tokens,
        cost_usd=cost,
        cost_available=cost is not None,
    )


async def execute_provider(
    provider_name: str,
    message: str,
    *,
    model: str | None = None,
    system: str | None = None,
    history: list[ProviderMessage] | None = None,
) -> ProviderResult:
    """Run one provider and never raise provider failures to the caller."""

    started = time.perf_counter()

    try:
        provider = registry.get(provider_name)
    except ValueError:
        return ProviderResult(
            provider=provider_name,
            status="error",
            error=ResultError(
                code="provider_not_registered",
                message="Provider is not registered or available.",
            ),
            duration_ms=0,
        )

    try:
        async with asyncio.timeout(settings.api_timeout + 5):
            response = await provider.generate(
                ProviderRequest(
                    message=message,
                    model=model,
                    system=system,
                    history=history or [],
                    max_output_tokens=(
                        settings.provider_max_output_tokens
                    ),
                )
            )

        if not isinstance(response, ProviderResponse):
            raise ProviderResponseError(
                "Provider returned an invalid response type.",
                provider=provider_name,
            )

        if response.provider != provider.provider_name:
            raise ProviderResponseError(
                "Provider response identity does not match.",
                provider=provider_name,
            )

        content = response.content

        if len(content) > settings.max_response_chars:
            content = content[: settings.max_response_chars]

        duration_ms = int((time.perf_counter() - started) * 1000)

        return ProviderResult(
            provider=response.provider,
            model=response.model,
            status="success",
            reply=content,
            duration_ms=duration_ms,
            usage=usage_for_response(response),
        )

    except ProviderError as error:
        return ProviderResult(
            provider=provider_name,
            model=getattr(provider, "model_name", None),
            status="error",
            error=result_error(error),
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    except TimeoutError:
        return ProviderResult(
            provider=provider_name,
            model=getattr(provider, "model_name", None),
            status="error",
            error=ResultError(
                code="provider_timeout",
                message="Provider request timed out.",
                retryable=True,
            ),
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    except Exception:
        return ProviderResult(
            provider=provider_name,
            model=getattr(provider, "model_name", None),
            status="error",
            error=ResultError(
                code="provider_internal_error",
                message="An unexpected provider error occurred.",
            ),
            duration_ms=int((time.perf_counter() - started) * 1000),
        )


async def execute_providers(
    provider_names: list[str],
    message: str,
    *,
    model: str | None = None,
    system: str | None = None,
    history_by_provider: dict[str, list[ProviderMessage]] | None = None,
) -> list[ProviderResult]:
    """Run providers concurrently while preserving request order."""

    histories = history_by_provider or {}
    tasks = [
        execute_provider(
            name,
            message,
            model=model,
            system=system,
            history=histories.get(name, []),
        )
        for name in provider_names
    ]

    return list(await asyncio.gather(*tasks))
