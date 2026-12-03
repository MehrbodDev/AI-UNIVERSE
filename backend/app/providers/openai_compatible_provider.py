"""Provider wrapper for OpenAI-compatible adapters."""

from __future__ import annotations

from app.providers.adapters.base import BaseAdapter
from app.providers.adapters.openai_compatible_adapter import (
    OpenAICompatibleAdapter,
)
from app.providers.base import BaseProvider
from app.providers.models import ProviderRequest, ProviderResponse


class OpenAICompatibleProvider(BaseProvider):
    """Provider backed by an OpenAI-compatible chat-completions adapter."""

    def __init__(
        self,
        adapter: OpenAICompatibleAdapter,
    ) -> None:
        if not isinstance(adapter, BaseAdapter):
            raise TypeError("Adapter must inherit from BaseAdapter.")

        if not isinstance(adapter, OpenAICompatibleAdapter):
            raise TypeError(
                "Adapter must be an OpenAICompatibleAdapter."
            )

        self._adapter = adapter
        self.provider_name = adapter.provider_name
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
