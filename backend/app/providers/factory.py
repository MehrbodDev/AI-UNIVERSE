"""Create providers using validated provider configuration."""

from __future__ import annotations

import httpx

from app.config.settings import ProviderSettings
from app.providers.adapters.anthropic_adapter import AnthropicAdapter
from app.providers.adapters.gemini_adapter import GeminiAdapter
from app.providers.adapters.mock_adapter import MockAdapter
from app.providers.adapters.openai_adapter import OpenAIAdapter
from app.providers.adapters.openai_compatible_adapter import (
    OpenAICompatibleAdapter,
)
from app.providers.anthropic_provider import AnthropicProvider
from app.providers.base import BaseProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.mock_provider import MockProvider
from app.providers.openai_compatible_provider import (
    OpenAICompatibleProvider,
)
from app.providers.openai_provider import OpenAIProvider


OPENAI_COMPATIBLE_DEFAULTS: dict[str, tuple[str, str]] = {
    "deepseek": ("https://api.deepseek.com/v1", "deepseek-chat"),
    "grok": ("https://api.x.ai/v1", "grok-4"),
    "qwen": (
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "qwen-plus",
    ),
    "kimi": ("https://api.moonshot.ai/v1", "kimi-k2"),
    "mistral": ("https://api.mistral.ai/v1", "mistral-large-latest"),
    "glm": ("https://api.z.ai/api/paas/v4", "glm-4.5"),
    "perplexity": ("https://api.perplexity.ai", "sonar-pro"),
}

SUPPORTED_PROVIDERS = {
    "mock",
    "openai",
    "gemini",
    "claude",
    *OPENAI_COMPATIBLE_DEFAULTS.keys(),
}


class ProviderFactory:
    """Create providers using validated provider configuration."""

    @staticmethod
    def supports_provider(provider_id: str) -> bool:
        """Return whether a provider implementation is available."""

        if not isinstance(provider_id, str) or not provider_id.strip():
            return False

        return provider_id in SUPPORTED_PROVIDERS

    @staticmethod
    def create_provider(
        provider_id: str,
        settings: ProviderSettings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> BaseProvider:
        """Create a supported provider from its configuration."""

        if not isinstance(provider_id, str) or not provider_id.strip():
            raise ValueError("Provider ID must be a non-empty string.")

        if provider_id != provider_id.strip():
            raise ValueError(
                "Provider ID cannot contain surrounding whitespace."
            )

        if not ProviderFactory.supports_provider(provider_id):
            raise ValueError(
                f"No provider implementation is available for '{provider_id}'."
            )

        if settings is not None and not isinstance(
            settings,
            ProviderSettings,
        ):
            raise TypeError(
                "Settings must be an instance of ProviderSettings."
            )

        if settings is None:
            settings = ProviderSettings()

        if provider_id == "mock":
            return ProviderFactory.create_mock_provider(settings)

        if provider_id == "openai":
            return ProviderFactory.create_openai_provider(
                settings,
                http_client=http_client,
            )

        if provider_id == "gemini":
            return ProviderFactory.create_gemini_provider(
                settings,
                http_client=http_client,
            )

        if provider_id == "claude":
            return ProviderFactory.create_anthropic_provider(
                settings,
                http_client=http_client,
            )

        if provider_id in OPENAI_COMPATIBLE_DEFAULTS:
            return ProviderFactory.create_openai_compatible_provider(
                provider_id,
                settings,
                http_client=http_client,
            )

        raise ValueError(
            f"No provider implementation is available for '{provider_id}'."
        )

    @staticmethod
    def _require_external_settings(
        provider_id: str,
        settings: ProviderSettings,
        http_client: httpx.AsyncClient | None,
    ) -> None:
        if not isinstance(settings, ProviderSettings):
            raise TypeError(
                "Settings must be an instance of ProviderSettings."
            )

        if not settings.enabled:
            raise ValueError(
                f"Provider '{provider_id}' is disabled in its configuration."
            )

        if not settings.has_api_key:
            raise ValueError(
                f"Provider '{provider_id}' API key is missing."
            )

        if http_client is None:
            raise ValueError(
                "A shared HTTP client must be injected for "
                f"provider '{provider_id}'."
            )

    @staticmethod
    def create_mock_provider(
        settings: ProviderSettings | None = None,
    ) -> MockProvider:
        """
        Create the internal mock provider.

        The mock provider is independent of external provider activation
        and does not require an API key or enabled configuration.
        """

        if settings is None:
            settings = ProviderSettings()

        if not isinstance(settings, ProviderSettings):
            raise TypeError(
                "Settings must be an instance of ProviderSettings."
            )

        adapter = MockAdapter(
            timeout=settings.timeout,
            model_name=settings.default_model,
        )

        return MockProvider(adapter=adapter)

    @staticmethod
    def create_openai_provider(
        settings: ProviderSettings,
        http_client: httpx.AsyncClient | None = None,
    ) -> OpenAIProvider:
        """Create an OpenAI provider using the shared HTTP client."""

        ProviderFactory._require_external_settings(
            "openai",
            settings,
            http_client,
        )
        if settings.api_key is None:
            raise ValueError("Provider API key is required.")

        if http_client is None:
            raise ValueError("Shared HTTP client is required.")

        adapter = OpenAIAdapter(
            api_key=settings.api_key.get_secret_value(),
            timeout=settings.timeout,
            model_name=settings.default_model or "gpt-4.1-mini",
            base_url=settings.base_url or "https://api.openai.com/v1",
            http_client=http_client,
        )

        return OpenAIProvider(adapter=adapter)

    @staticmethod
    def create_gemini_provider(
        settings: ProviderSettings,
        http_client: httpx.AsyncClient | None = None,
    ) -> GeminiProvider:
        ProviderFactory._require_external_settings(
            "gemini",
            settings,
            http_client,
        )
        if settings.api_key is None:
            raise ValueError("Provider API key is required.")

        if http_client is None:
            raise ValueError("Shared HTTP client is required.")

        adapter = GeminiAdapter(
            api_key=settings.api_key.get_secret_value(),
            timeout=settings.timeout,
            model_name=settings.default_model or "gemini-2.5-flash",
            base_url=(
                settings.base_url
                or "https://generativelanguage.googleapis.com/v1beta"
            ),
            http_client=http_client,
        )

        return GeminiProvider(adapter=adapter)

    @staticmethod
    def create_anthropic_provider(
        settings: ProviderSettings,
        http_client: httpx.AsyncClient | None = None,
    ) -> AnthropicProvider:
        ProviderFactory._require_external_settings(
            "claude",
            settings,
            http_client,
        )
        if settings.api_key is None:
            raise ValueError("Provider API key is required.")

        if http_client is None:
            raise ValueError("Shared HTTP client is required.")

        adapter = AnthropicAdapter(
            api_key=settings.api_key.get_secret_value(),
            timeout=settings.timeout,
            model_name=settings.default_model or "claude-sonnet-4-5",
            base_url=settings.base_url or "https://api.anthropic.com/v1",
            http_client=http_client,
        )

        return AnthropicProvider(adapter=adapter)

    @staticmethod
    def create_openai_compatible_provider(
        provider_id: str,
        settings: ProviderSettings,
        http_client: httpx.AsyncClient | None = None,
    ) -> OpenAICompatibleProvider:
        if provider_id not in OPENAI_COMPATIBLE_DEFAULTS:
            raise ValueError(
                f"No OpenAI-compatible implementation for '{provider_id}'."
            )

        ProviderFactory._require_external_settings(
            provider_id,
            settings,
            http_client,
        )
        if settings.api_key is None:
            raise ValueError("Provider API key is required.")

        if http_client is None:
            raise ValueError("Shared HTTP client is required.")

        default_base_url, default_model = OPENAI_COMPATIBLE_DEFAULTS[
            provider_id
        ]
        adapter = OpenAICompatibleAdapter(
            provider_name=provider_id,
            api_key=settings.api_key.get_secret_value(),
            timeout=settings.timeout,
            model_name=settings.default_model or default_model,
            base_url=settings.base_url or default_base_url,
            http_client=http_client,
        )

        return OpenAICompatibleProvider(adapter=adapter)
