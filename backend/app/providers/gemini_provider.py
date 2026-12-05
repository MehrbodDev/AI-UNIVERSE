"""Gemini provider wrapper."""

from __future__ import annotations

from app.providers.adapters.base import BaseAdapter
from app.providers.adapters.gemini_adapter import GeminiAdapter
from app.providers.base import BaseProvider
from app.providers.models import ProviderRequest, ProviderResponse


class GeminiProvider(BaseProvider):
    provider_name = "gemini"
    model_name = "gemini-2.5-flash"

    def __init__(self, adapter: GeminiAdapter) -> None:
        if not isinstance(adapter, BaseAdapter):
            raise TypeError("Adapter must inherit from BaseAdapter.")

        if not isinstance(adapter, GeminiAdapter):
            raise TypeError("Adapter must be a GeminiAdapter.")

        self._adapter = adapter
        self.model_name = adapter.model_name

    async def chat(self, message: str) -> str:
        request = ProviderRequest(message=message)
        response = await self.generate(request)
        return response.content

    async def generate(
        self,
        request: ProviderRequest,
    ) -> ProviderResponse:
        if not isinstance(request, ProviderRequest):
            raise TypeError(
                "Request must be an instance of ProviderRequest."
            )

        return await self._adapter.generate(request)
