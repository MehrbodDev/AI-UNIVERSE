# Provider Integration

## Status

| Provider | Code | Runtime |
| --- | --- | --- |
| Mock | Implemented | Registered in all environments |
| OpenAI | Responses API adapter + factory | Registered only when enabled and configured |
| Gemini | `generateContent` adapter + factory | Registered only when enabled and configured |
| Claude | Messages API adapter + factory | Registered only when enabled and configured |
| DeepSeek, Grok, Qwen, Kimi, Mistral, GLM, Perplexity | OpenAI-compatible chat-completions adapters + factory | Registered only when enabled and configured |
| Copilot | Planned | No supported official API integration implemented |

All external adapters are tested with mocked HTTP transports. **No live external
provider request has been validated.** The catalog is metadata, not a claim of
availability. The API reports `catalog_status`, `lifecycle_status`, `registered`,
and `available` separately. The frontend enables only providers that are
registered, available, and lifecycle `ready`; unavailable or planned providers
remain visible but disabled with their reason.

## Context and output limits

Conversation history is built per provider from the current user's stored
conversation only. Each provider receives prior user turns plus its own prior
successful replies, never another provider's replies. Retry requests rebuild
history before the original user message, and retry metadata prevents duplicate
assistant turns. History is omitted entirely when the user disables
`store_history`.

System instructions are sent separately from user messages using the official
field for each API. `MAX_CONTEXT_MESSAGES`, `MAX_CONTEXT_CHARS`, and
`PROVIDER_MAX_OUTPUT_TOKENS` bound the request. Adapters use mocked tests for
system, history, and limit serialization.

## Default endpoints/models

These defaults are configurable with the per-provider environment variables and
must be checked against official documentation before activation.

| Provider ID | Default base URL | Default model |
| --- | --- | --- |
| `openai` | `https://api.openai.com/v1` | `gpt-4.1-mini` |
| `gemini` | `https://generativelanguage.googleapis.com/v1beta` | `gemini-2.5-flash` |
| `claude` | `https://api.anthropic.com/v1` | `claude-sonnet-4-5` |
| `deepseek` | `https://api.deepseek.com/v1` | `deepseek-chat` |
| `grok` | `https://api.x.ai/v1` | `grok-4` |
| `qwen` | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| `kimi` | `https://api.moonshot.ai/v1` | `kimi-k2` |
| `mistral` | `https://api.mistral.ai/v1` | `mistral-large-latest` |
| `glm` | `https://api.z.ai/api/paas/v4` | `glm-4.5` |
| `perplexity` | `https://api.perplexity.ai` | `sonar-pro` |

## OpenAI configuration

```dotenv
AI_UNIVERSE_OPENAI_ENABLED=true
AI_UNIVERSE_OPENAI_API_KEY=...
AI_UNIVERSE_OPENAI_MODEL=gpt-4.1-mini
AI_UNIVERSE_OPENAI_TIMEOUT=30
AI_UNIVERSE_OPENAI_BASE_URL=https://api.openai.com/v1
```

At startup the backend registers every enabled provider with an API key and the
shared secure HTTP client available. Registration failures are logged and the
provider remains unavailable. The frontend never receives keys.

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
