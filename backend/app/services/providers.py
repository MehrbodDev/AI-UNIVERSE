"""Provider status aggregation for the versioned API."""

from __future__ import annotations

from app.providers.catalog import list_provider_catalog
from app.providers.factory import ProviderFactory
from app.providers.lifecycle import ProviderLifecycleManager
from app.providers.registry import registry
from app.schemas.providers import ProviderListResponse, ProviderStatus


lifecycle_manager = ProviderLifecycleManager(registry)


def list_provider_statuses() -> ProviderListResponse:
    catalog = {
        entry["id"]: entry
        for entry in list_provider_catalog()
    }
    registered = {
        provider["name"]: provider
        for provider in registry.list_providers()
    }
    providers: list[ProviderStatus] = []

    for provider_id, entry in catalog.items():
        lifecycle = lifecycle_manager.get_status(provider_id)
        registered_provider = registered.get(provider_id)
        available = registered_provider is not None
        lifecycle_status = lifecycle.status.value
        reason = lifecycle.reason
        implemented = ProviderFactory.supports_provider(provider_id)
        configured = bool(lifecycle.enabled and lifecycle.has_api_key)

        if registered_provider is not None:
            lifecycle_status = "ready"
            reason = (
                "Provider is registered with runtime configuration and can "
                "receive requests. External calls are mock-tested only and "
                "have not been live-verified."
            )

        providers.append(
            ProviderStatus(
                id=provider_id,
                name=entry["name"],
                company=entry["company"],
                catalog_status=entry["status"],
                lifecycle_status=lifecycle_status,
                implemented=implemented,
                configured=configured,
                registered=registered_provider is not None,
                available=available,
                enabled=lifecycle.enabled,
                has_api_key=lifecycle.has_api_key,
                mock_tested=implemented,
                live_verified=False,
                verification_status=(
                    "mock_tested" if implemented else "not_implemented"
                ),
                model=(
                    registered_provider["model"]
                    if registered_provider
                    else None
                ),
                reason=reason,
            )
        )

    if "mock" in registered and "mock" not in catalog:
        registered_provider = registered["mock"]

        providers.insert(
            0,
            ProviderStatus(
                id="mock",
                name="Mock Provider",
                company="AI UNIVERSE",
                catalog_status="internal",
                lifecycle_status="ready",
                implemented=True,
                configured=True,
                registered=True,
                available=True,
                enabled=True,
                has_api_key=False,
                mock_tested=True,
                live_verified=False,
                verification_status="internal_mock",
                model=registered_provider["model"],
                reason=(
                    "Internal mock provider is registered and ready for "
                    "deterministic testing. It is not an external AI model."
                ),
            ),
        )

    return ProviderListResponse(
        providers=providers,
        total=len(providers),
        registered=sum(item.registered for item in providers),
        available=sum(item.available for item in providers),
    )


def get_provider_status(provider_id: str) -> ProviderStatus:
    response = list_provider_statuses()

    for provider in response.providers:
        if provider.id == provider_id:
            return provider

    raise ValueError(f"Provider '{provider_id}' was not found.")
