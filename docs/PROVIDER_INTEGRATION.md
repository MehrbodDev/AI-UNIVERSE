# Provider Integration

## Status

| Provider | Code | Runtime |
| --- | --- | --- |
| Mock | Implemented | Registered in all environments |
| OpenAI | Adapter + factory implemented | Registered only when enabled and configured |
| Other 10 catalog providers | Planned | Not implemented |

The catalog is metadata, not a claim of availability. The API reports
`catalog_status`, `lifecycle_status`, `registered`, and `available` separately.

## OpenAI configuration

```dotenv
AI_UNIVERSE_OPENAI_ENABLED=true
AI_UNIVERSE_OPENAI_API_KEY=...
AI_UNIVERSE_OPENAI_MODEL=gpt-4.1-mini
AI_UNIVERSE_OPENAI_TIMEOUT=30
AI_UNIVERSE_OPENAI_BASE_URL=https://api.openai.com/v1
```

At startup the backend registers OpenAI only when the configuration is enabled,
an API key exists, and the shared secure HTTP client is available. Registration
failures are logged and the provider remains unavailable. The frontend never
receives the key.

The adapter uses the official Responses API with `store: false`, validates the
response structure, extracts token usage when reported, and maps HTTP errors to
structured provider errors. If a monthly spend limit is configured, the model
must have a `reserve_usd` entry in `PROVIDER_PRICING_JSON`; otherwise the request
is rejected instead of bypassing the budget.

## Adding a provider

1. Verify official API availability, licensing, age, and regional requirements.
2. Add an adapter under `backend/app/providers/adapters/`.
3. Add a provider wrapper if needed under `backend/app/providers/`.
4. Extend `ProviderFactory.supports_provider` and `create_provider`.
5. Add configuration environment variables and tests using `httpx.MockTransport`.
6. Keep the catalog status accurate; do not mark a provider available before
   verification.
7. Never scrape consumer websites or reverse engineer private APIs.
