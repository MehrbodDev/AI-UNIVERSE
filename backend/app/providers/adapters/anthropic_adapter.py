"""Anthropic Messages API adapter."""

from __future__ import annotations

import httpx

from app.providers.adapters.base import BaseAdapter
from app.providers.errors import ProviderResponseError
from app.providers.models import (
    ProviderRequest,
    ProviderResponse,
    sequential_messages,
)


class AnthropicAdapter(BaseAdapter):
    provider_name = "claude"
    model_name = "claude-sonnet-4-5"

    def __init__(
        self,
        *,
        api_key: str,
        timeout: float = 30.0,
        model_name: str | None = None,
        base_url: str = "https://api.anthropic.com/v1",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(timeout=timeout, http_client=http_client)

        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Anthropic API key must be a non-empty string.")

        if api_key != api_key.strip():
            raise ValueError(
                "Anthropic API key cannot contain surrounding whitespace."
            )

        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("Anthropic base URL must be non-empty.")

        if model_name is not None:
            if not isinstance(model_name, str) or not model_name.strip():
                raise ValueError("Anthropic model name must be non-empty.")

            self.model_name = model_name.strip()

        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    async def generate(
        self,
        request: ProviderRequest,
    ) -> ProviderResponse:
        if not isinstance(request, ProviderRequest):
            raise TypeError(
                "Request must be an instance of ProviderRequest."
            )

        return await self._execute(lambda: self._generate(request))

    async def _generate(
        self,
        request: ProviderRequest,
    ) -> ProviderResponse:
        model = request.model or self.model_name
        sequence = sequential_messages(request.history, request.message)
        payload: dict[str, object] = {
            "model": model,
            "max_tokens": request.max_output_tokens or 1024,
            "messages": [
                {
                    "role": item.role,
                    "content": item.content,
                }
                for item in sequence
            ],
        }

        if request.system:
            payload["system"] = request.system

        response = await self._request(
            "POST",
            f"{self._base_url}/messages",
            headers={
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json=payload,
        )

        try:
            payload = response.json()
        except (TypeError, ValueError):
            raise ProviderResponseError(
                "Anthropic returned invalid JSON.",
                provider=self.provider_name,
            ) from None

        content = self._extract_text(payload)
        input_tokens, output_tokens = self._extract_usage(payload)

        return ProviderResponse(
            content=content,
            provider=self.provider_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    def _extract_text(self, payload: object) -> str:
        if not isinstance(payload, dict):
            raise ProviderResponseError(
                "Anthropic returned an invalid response.",
                provider=self.provider_name,
            )

        content = payload.get("content")

        if not isinstance(content, list):
            raise ProviderResponseError(
                "Anthropic response content is invalid.",
                provider=self.provider_name,
            )

        text = "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ).strip()

        if not text:
            raise ProviderResponseError(
                "Anthropic response contained no text.",
                provider=self.provider_name,
            )

        return text

    @staticmethod
    def _extract_usage(
        payload: object,
    ) -> tuple[int | None, int | None]:
        if not isinstance(payload, dict):
            return None, None

        usage = payload.get("usage")

        if not isinstance(usage, dict):
            return None, None

        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")

        if not isinstance(input_tokens, int) or isinstance(input_tokens, bool):
            input_tokens = None

        if not isinstance(output_tokens, int) or isinstance(output_tokens, bool):
            output_tokens = None

        return input_tokens, output_tokens
