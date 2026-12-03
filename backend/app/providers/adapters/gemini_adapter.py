"""Google Gemini generateContent adapter."""

from __future__ import annotations

import httpx

from app.providers.adapters.base import BaseAdapter
from app.providers.errors import ProviderResponseError
from app.providers.models import (
    ProviderRequest,
    ProviderResponse,
    sequential_messages,
)


class GeminiAdapter(BaseAdapter):
    provider_name = "gemini"
    model_name = "gemini-2.5-flash"

    def __init__(
        self,
        *,
        api_key: str,
        timeout: float = 30.0,
        model_name: str | None = None,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(timeout=timeout, http_client=http_client)

        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Gemini API key must be a non-empty string.")

        if api_key != api_key.strip():
            raise ValueError(
                "Gemini API key cannot contain surrounding whitespace."
            )

        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("Gemini base URL must be non-empty.")

        if model_name is not None:
            if not isinstance(model_name, str) or not model_name.strip():
                raise ValueError("Gemini model name must be non-empty.")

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
            "contents": [
                {
                    "role": (
                        "model"
                        if item.role == "assistant"
                        else "user"
                    ),
                    "parts": [{"text": item.content}],
                }
                for item in sequence
            ],
        }

        if request.system:
            payload["systemInstruction"] = {
                "parts": [{"text": request.system}],
            }

        if request.max_output_tokens is not None:
            payload["generationConfig"] = {
                "maxOutputTokens": request.max_output_tokens,
            }

        response = await self._request(
            "POST",
            f"{self._base_url}/models/{model}:generateContent",
            headers={
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
            },
            json=payload,
        )

        try:
            payload = response.json()
        except (TypeError, ValueError):
            raise ProviderResponseError(
                "Gemini returned invalid JSON.",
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
                "Gemini returned an invalid response.",
                provider=self.provider_name,
            )

        candidates = payload.get("candidates")

        if not isinstance(candidates, list) or not candidates:
            raise ProviderResponseError(
                "Gemini response has no candidates.",
                provider=self.provider_name,
            )

        first = candidates[0]

        if not isinstance(first, dict):
            raise ProviderResponseError(
                "Gemini candidate is invalid.",
                provider=self.provider_name,
            )

        content = first.get("content")

        if not isinstance(content, dict):
            raise ProviderResponseError(
                "Gemini response content is invalid.",
                provider=self.provider_name,
            )

        parts = content.get("parts")

        if not isinstance(parts, list):
            raise ProviderResponseError(
                "Gemini response parts are invalid.",
                provider=self.provider_name,
            )

        text = "".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict)
            and isinstance(part.get("text"), str)
        ).strip()

        if not text:
            raise ProviderResponseError(
                "Gemini response contained no text.",
                provider=self.provider_name,
            )

        return text

    @staticmethod
    def _extract_usage(
        payload: object,
    ) -> tuple[int | None, int | None]:
        if not isinstance(payload, dict):
            return None, None

        usage = payload.get("usageMetadata")

        if not isinstance(usage, dict):
            return None, None

        input_tokens = usage.get("promptTokenCount")
        output_tokens = usage.get("candidatesTokenCount")

        if not isinstance(input_tokens, int) or isinstance(input_tokens, bool):
            input_tokens = None

        if not isinstance(output_tokens, int) or isinstance(output_tokens, bool):
            output_tokens = None

        return input_tokens, output_tokens
