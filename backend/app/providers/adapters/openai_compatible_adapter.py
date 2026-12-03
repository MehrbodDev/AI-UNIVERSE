"""OpenAI-compatible chat-completions adapter."""

from __future__ import annotations

import httpx

from app.providers.adapters.base import BaseAdapter
from app.providers.errors import ProviderResponseError
from app.providers.models import (
    ProviderRequest,
    ProviderResponse,
    sequential_messages,
)


class OpenAICompatibleAdapter(BaseAdapter):
    """Adapter for providers exposing an OpenAI-style chat completions API."""

    def __init__(
        self,
        *,
        provider_name: str,
        api_key: str,
        base_url: str,
        model_name: str,
        timeout: float = 30.0,
        http_client: httpx.AsyncClient | None = None,
        extra_headers: dict[str, str] | None = None,
        extra_payload: dict | None = None,
    ) -> None:
        super().__init__(timeout=timeout, http_client=http_client)

        if not isinstance(provider_name, str) or not provider_name.strip():
            raise ValueError("Provider name must be a non-empty string.")

        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Provider API key must be a non-empty string.")

        if api_key != api_key.strip():
            raise ValueError(
                "Provider API key cannot contain surrounding whitespace."
            )

        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("Provider base URL must be a non-empty string.")

        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError("Provider model name must be non-empty.")

        self.provider_name = provider_name.strip()
        self.model_name = model_name.strip()
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._extra_headers = dict(extra_headers or {})
        self._extra_payload = dict(extra_payload or {})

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
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            **self._extra_headers,
        }
        messages: list[dict[str, str]] = []

        if request.system:
            messages.append(
                {"role": "system", "content": request.system}
            )

        messages.extend(
            {
                "role": item.role,
                "content": item.content,
            }
            for item in sequential_messages(
                request.history,
                request.message,
            )
        )

        payload: dict[str, object] = {
            "model": model,
            "messages": messages,
            **self._extra_payload,
        }

        if request.max_output_tokens is not None:
            payload["max_tokens"] = request.max_output_tokens

        response = await self._request(
            "POST",
            f"{self._base_url}/chat/completions",
            headers=headers,
            json=payload,
        )

        try:
            data = response.json()
        except (TypeError, ValueError):
            raise ProviderResponseError(
                f"{self.provider_name} returned invalid JSON.",
                provider=self.provider_name,
            ) from None

        content = self._extract_content(data)
        input_tokens, output_tokens = self._extract_usage(data)

        return ProviderResponse(
            content=content,
            provider=self.provider_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    def _extract_content(self, payload: object) -> str:
        if not isinstance(payload, dict):
            raise ProviderResponseError(
                f"{self.provider_name} returned an invalid response.",
                provider=self.provider_name,
            )

        choices = payload.get("choices")

        if not isinstance(choices, list) or not choices:
            raise ProviderResponseError(
                f"{self.provider_name} response has no choices.",
                provider=self.provider_name,
            )

        first = choices[0]

        if not isinstance(first, dict):
            raise ProviderResponseError(
                f"{self.provider_name} response choice is invalid.",
                provider=self.provider_name,
            )

        message = first.get("message")

        if not isinstance(message, dict):
            raise ProviderResponseError(
                f"{self.provider_name} response message is invalid.",
                provider=self.provider_name,
            )

        content = message.get("content")

        if not isinstance(content, str) or not content.strip():
            raise ProviderResponseError(
                f"{self.provider_name} response has no text.",
                provider=self.provider_name,
            )

        return content.strip()

    @staticmethod
    def _extract_usage(
        payload: object,
    ) -> tuple[int | None, int | None]:
        if not isinstance(payload, dict):
            return None, None

        usage = payload.get("usage")

        if not isinstance(usage, dict):
            return None, None

        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")

        if not isinstance(input_tokens, int) or isinstance(input_tokens, bool):
            input_tokens = None

        if not isinstance(output_tokens, int) or isinstance(output_tokens, bool):
            output_tokens = None

        return input_tokens, output_tokens
