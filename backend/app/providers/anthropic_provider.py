"""Anthropic Claude provider wrapper."""

from __future__ import annotations

from app.providers.adapters.anthropic_adapter import AnthropicAdapter
from app.providers.adapters.base import BaseAdapter
from app.providers.base import BaseProvider
from app.providers.models import ProviderRequest, ProviderResponse


class AnthropicProvider(BaseProvider):
    provider_name = "claude"
    model_name = "claude-sonnet-4-5"

    def __init__(self, adapter: AnthropicAdapter) -> None:
        if not isinstance(adapter, BaseAdapter):
            raise TypeError("Adapter must inherit from BaseAdapter.")

        if not isinstance(adapter, AnthropicAdapter):
            raise TypeError("Adapter must be an AnthropicAdapter.")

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
