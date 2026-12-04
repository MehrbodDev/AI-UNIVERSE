# Architecture

AI UNIVERSE is a FastAPI backend plus a Next.js App Router frontend. Both are
stateless except for provider HTTP connections and the PostgreSQL/SQLite
database.

## Backend layers

- `app/main.py` — application factory, lifespan, legacy `/api` endpoints.
- `app/api/v1/` — versioned API routers for auth, account, conversations,
  providers, usage, knowledge, agents, admin, and system routes.
- `app/auth/` — Argon2 password hashing, opaque sessions, CSRF dependencies,
  and the adult eligibility policy.
- `app/services/` — orchestration, conversation persistence, usage accounting,
  provider status, knowledge retrieval, agents, and account lifecycle.
- `app/providers/` — provider abstraction, registry, factory, lifecycle,
  catalog, adapters, and structured errors.
- `app/services/email.py` — disabled/console/SMTP email transports.
- `app/core/` — shared secure HTTP client, network security, middleware,
  throttling, and error handling.
- `app/db/` — SQLAlchemy models and async session management.
- `migrations/` — Alembic migration environment and initial schema.

## Request flow for a chat message

1. The browser sends `POST /api/v1/conversations/{id}/messages` with cookies.
2. `get_current_auth` resolves the opaque session cookie and user.
3. `require_csrf` validates the double-submit token against the session.
4. Selected provider IDs and any model override are checked against the runtime
   registry; unavailable providers and arbitrary models are rejected.
5. `ensure_quota` checks per-minute and daily limits.
6. `reserve_spend` locks the monthly budget and reserves configured per-request
   amounts; it rejects missing pricing/unknown costs instead of bypassing limits.
7. The backend builds a bounded, provider-specific history from stored user
   turns and that provider's prior successful replies, then applies the module
   system prompt and calls `execute_providers`.
8. Each provider runs concurrently with independent history and failures are
   isolated.
9. `settle_spend` records usage and settles or conservatively consumes the
   reservation; definitive pre-billing failures are non-billable, while unknown
   external costs are flagged and never counted as zero.
10. User and assistant messages are written in the same commit when history is
    enabled. Every assistant row records the user turn it answers so concurrent
    sends remain correctly associated. Content is not stored or reused as
    context when history is disabled.

## Persistence model

| Table | Purpose |
| --- | --- |
| `users` | Account, Argon2 hash, role, date of birth, status |
| `user_preferences` | Theme, language, history, retention, motion |
| `auth_sessions` | Hashed opaque tokens, CSRF hash, expiry, revocation |
| `email_tokens` | Hashed verification/reset tokens |
| `invitations` | Hashed, expiring, single-use beta invitations |
| `conversations` | Owner, title, module, selected providers |
| `messages` | User/assistant messages, provider metadata, usage |
| `usage_records` | Per-provider request accounting and cost-known flags |
| `usage_budgets` | Monthly settled spend and unknown-cost state |
| `usage_reservations` | Atomic conservative spend reservations |
| `audit_events` | Security-relevant account events |
| `knowledge_documents` | Owner, metadata, extracted UTF-8 text |
| `agents` | Controlled agent configuration |

## Workspace modules

All text modules use the same persistent conversation engine with a different
server-side prompt: `chat`, `arena`, `research`, `classroom`, `code`,
`creative`, `agents`, and `knowledge`. Prompts are applied on the server and
cannot be bypassed by clients.

## Provider request contract

`ProviderRequest` carries the current message, optional model, system
instructions, bounded conversation history, and an output-token limit. Adapters
serialize those fields using each official API shape: Responses `instructions`
and `input`, chat-completions system/messages, Gemini `systemInstruction`, and
Anthropic top-level `system`. History is filtered by provider and owner before
it reaches an adapter. Only the current user's stored conversation is eligible,
and a provider never receives another provider's assistant replies.

`MAX_CONTEXT_MESSAGES`, `MAX_CONTEXT_CHARS`, and
`PROVIDER_MAX_OUTPUT_TOKENS` bound context and generation. History is disabled
for both storage and provider context when the user turns off `store_history`.

## Frontend

- `src/components/AuthProvider.tsx` — session state.
- `src/components/AppShell.tsx` — responsive navigation and auth gate.
- `src/components/ConversationWorkspace.tsx` — persistent conversation UI used
  by Chat, Arena, Research, Classroom, Code Studio, and Creative Studio.
- `src/lib/api.ts` — API base URL, CSRF-aware fetch, sanitized errors.
- Route-specific pages for Knowledge Base, Agents, Settings, Account, and auth.
