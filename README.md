# AI UNIVERSE

**Multi-AI Command Center** — a provider-independent workspace for persistent
multi-model conversations, response comparison, grounded knowledge work, and
controlled agent tasks.

> **Status:** Internal testing only. Not production-ready and not a public
> beta. The release-readiness audit classifies the current branch as
> **INTERNAL TESTING ONLY**; see `docs/RELEASE_READINESS.md` and
> `docs/SECURITY_AUDIT.md`. Provider availability is reported honestly; only
> Mock is registered by default. OpenAI is registered only when explicitly
> configured with a real key.

## What is implemented

### Backend

- FastAPI application with legacy `/api` endpoints and a versioned `/api/v1`
  API.
- SQLAlchemy async persistence with Alembic migrations (SQLite for local/test,
  PostgreSQL for production).
- Account system: registration, login, logout, Argon2 password hashing, opaque
  server-side sessions, session expiry/revocation, single-use email verification
  tokens, password reset tokens, role-based access control. Login requires a
  verified email; registration does not create a session.
- Provider-independent email delivery with disabled, console, and SMTP
  transports; verification, reset, and invitation emails; fake-transport tests;
  production requires TLS-enabled SMTP.
- Controlled-beta invitations: admin-created, hashed, expiring, single-use,
  email-delivered, revocable; invite acceptance creates a verified account.
- Admin API and UI for invitations, users, and usage.
- CSRF protection, Redis-backed login/password-reset/verification/registration
  throttling, request-size limits, trusted-host checks, security headers,
  request correlation IDs, sanitized validation/error responses, and
  fail-closed production configuration checks.
- Server-enforced adult eligibility (18+) for both registration and bootstrap
  administrator creation.
- Persistent conversations and messages with ownership isolation, search,
  pagination, rename, delete, retry, bounded provider-specific context, and
  history opt-out.
- Concurrent 1–5 provider orchestration with independent failures, stable
  ordering, timeouts, duration, and token usage when reported.
- Per-minute and daily request quotas plus optional monthly spend limits with
  explicit cost-known flags, conservative reservations, and unknown-cost
  blocking. Unknown external cost is never treated as zero.
- Provider status API that separates catalog, lifecycle, registration, and
  availability.
- Knowledge Base: UTF-8 document upload (`.txt`, `.md`, `.markdown`, `.json`),
  size/type validation, search, deletion, keyword retrieval, and grounded
  answers with citations.
- Controlled agents: templates, configuration, enable/disable, execution
  history, and no tool/shell/network access.
- Account preferences, data export, session management, and account deletion.
- Admin APIs for users and global usage.
- Existing secure HTTP transport is preserved: TLS verification, hostname
  checks, DNS/IP validation, SSRF prevention, no redirects, `trust_env=False`.

### Frontend

- Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4.
- Routes: `/`, `/chat`, `/arena`, `/research`, `/classroom`, `/code-studio`,
  `/knowledge`, `/creative`, `/agents`, `/settings`, `/account`, `/login`,
  `/register`, `/forgot-password`, `/verify-email`, `/invite`, `/admin`.
- Responsive application shell, authentication state, sign-in gate, persisted
  conversations, provider selection, independent response cards, copy, retry,
  rename/delete, usage display, preferences, sessions, export, deletion, and
  document/agent workflows.
- `NEXT_PUBLIC_API_BASE_URL` is the single configurable API base URL.

## What is not implemented or is blocked

| Item | State | Reason |
| --- | --- | --- |
| Email delivery | Implemented interface | SMTP transport exists and is tested with a fake server; **real SMTP delivery is unvalidated** |
| Government-grade age assurance | Not implemented | Requires an approved vendor/legal review; registration is self-declared |
| Production public registration | Blocked | Startup validation rejects it until email delivery and approved age assurance exist |
| OpenAI live verification | Requires credentials | Adapter/factory/tests exist; live calls need an authorized key |
| Copilot | Planned | No supported official API integration implemented |
| Gemini, Claude, DeepSeek, Grok, Qwen, Kimi, Mistral, GLM, Perplexity | Adapters implemented | Mock-tested only; live verification and authorization pending |
| Browser E2E suite | Implemented | 6 Chromium journeys; deeper coverage remains |
| MFA, WAF, edge rate limits | Not implemented | Production hardening backlog |
| Localized UI | Preference stored only | No translations yet |
| Image/audio/video generation | Not exposed | No authorized provider configured |
| Code execution | Deliberately absent | Server execution is unsafe without a separate sandbox |

## Architecture

```text
AI-UNIVERSE/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # versioned routers
│   │   ├── auth/            # passwords, sessions, eligibility
│   │   ├── core/            # HTTP client, network security, middleware
│   │   ├── db/              # SQLAlchemy models and sessions
│   │   ├── providers/       # registry, factory, lifecycle, adapters
│   │   ├── schemas/         # Pydantic contracts
│   │   ├── services/        # orchestration, persistence, usage, knowledge
│   │   └── main.py
│   ├── migrations/          # Alembic
│   ├── tests/
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/app/             # all routes
│   ├── src/components/      # shell, workspace, provider selector
│   ├── src/lib/             # API client, types, hooks
│   └── package.json
├── docs/
├── .github/dependabot.yml
├── docs/ci-workflow.yml   # activation blocked by token workflow scope
└── docker-compose.yml
```

See `docs/ARCHITECTURE.md` for details.

## Quick start

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env       # edit for your environment
alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

For local development, `AUTO_CREATE_SCHEMA=true` is available as an alternative
to Alembic, but migrations remain the production path.

Health: `http://127.0.0.1:8010/api/health`
Readiness: `http://127.0.0.1:8010/api/v1/system/ready`
Docs: `http://127.0.0.1:8010/docs`

The first administrator is created from `BOOTSTRAP_ADMIN_EMAIL`,
`BOOTSTRAP_ADMIN_PASSWORD`, and `BOOTSTRAP_ADMIN_DATE_OF_BIRTH` when
`AUTO_CREATE_SCHEMA=true`. Rotate the password after first login.

### 2. Frontend

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

Open `http://127.0.0.1:3000`.

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8010/api/v1
```

### 3. Tests and checks

```bash
cd backend
python -m pytest
python -m pip check

cd ../frontend
npm run typecheck
npm run lint
npm run build
```

## Provider catalog status

| Provider | Code | Runtime |
| --- | --- | --- |
| Mock | Implemented | Registered |
| OpenAI | Adapter + factory implemented | Registered only with valid config |
| Gemini | Adapter + factory implemented | Registered only with valid config; live verification pending |
| Claude | Adapter + factory implemented | Registered only with valid config; live verification pending |
| DeepSeek, Grok, Qwen, Kimi, Mistral, GLM, Perplexity | OpenAI-compatible adapters + factory implemented | Registered only with valid config; live verification pending |
| Copilot | Planned | No supported official integration implemented |

Adapters are covered by mocked HTTP tests. No live external provider call was
made. A provider appearing in the catalog is not evidence that it is connected.

## Configuration

All provider credentials are backend environment variables. The full template is
`backend/.env.example`. Key production values:

```dotenv
APP_ENV=production
AUTO_CREATE_SCHEMA=false
DATABASE_URL=postgresql+asyncpg://...
ALLOW_PUBLIC_REGISTRATION=false
SESSION_COOKIE_SECURE=true
EXPOSE_DEV_TOKENS=false
REDIS_URL=redis://your-redis:6379/0
CORS_ORIGINS=https://your-frontend.example
APP_BASE_URL=https://your-frontend.example
EMAIL_BACKEND=smtp
EMAIL_FROM=no-reply@your-domain.example
SMTP_HOST=smtp.your-provider.example
SMTP_PORT=587
SMTP_USERNAME=...
SMTP_PASSWORD=...
SMTP_STARTTLS=true
SMTP_SSL=false
```

Production startup fails closed unless cookies are secure, development tokens
are disabled, public registration is disabled, Redis is configured, the app and
CORS origins use HTTPS, debug is off, and Alembic (not auto-create) manages the
schema.

OpenAI:

```dotenv
AI_UNIVERSE_OPENAI_ENABLED=true
AI_UNIVERSE_OPENAI_API_KEY=...
AI_UNIVERSE_OPENAI_MODEL=gpt-4.1-mini
AI_UNIVERSE_OPENAI_TIMEOUT=30
```

If `MONTHLY_SPEND_LIMIT_USD` is set, every external model must have a
`reserve_usd` entry in `PROVIDER_PRICING_JSON`; otherwise external requests are
rejected rather than bypassing the limit. Unknown costs are flagged and block
further external spending until reviewed.

Never commit `.env`, tokens, keys, or local databases. The root `.gitignore`
explicitly excludes `provider_security_review.txt`; it must never be published.

## Security and privacy

See `docs/SECURITY.md` and `docs/PRIVACY_DRAFT.md`. Highlights:

- Passwords use Argon2id; only session-token hashes are stored.
- Email verification is required before login; verification/reset tokens are
  hashed, expire, are single-use, and resending invalidates older tokens.
- State-changing requests require CSRF validation.
- Authentication throttling uses Redis in production; startup fails without it.
- Users can only access their own conversations, documents, agents, and usage.
- Knowledge uploads are type/size validated and never executed.
- Provider API keys never reach the browser.
- Provider errors and validation errors are sanitized.
- External providers receive prompts only when the user selects them.
- Unknown provider costs are never treated as zero.

## Adult-only eligibility

AI UNIVERSE is intended for adults aged 18 and older. Registration requires a
server-validated date of birth and an explicit attestation; bootstrap
administrator creation applies the same date/age checks. This is self-declared,
not government-ID-grade assurance. Production startup rejects public
registration until email delivery and approved age assurance are configured.

## Testing status

Latest verified in this repository:

- Backend: **602 tests passed, 1 skipped** (`python -m pytest -q`), dependency check clean.
- Migrations: all three upgrade, downgrade, and re-upgrade on SQLite and PostgreSQL.
- Frontend: `npm run typecheck`, `npm run lint`, and `npm run build` pass.
- End-to-end: **6 Playwright Chromium tests passed**.
- CI: Backend, Frontend, Browser E2E, PostgreSQL, Redis, and Docker Compose jobs pass.
- API persistence: covered across a fresh application lifespan.

Exact commands are in `docs/TESTING.md`.

## Deployment readiness

Not production-ready. Dockerfiles and `docker-compose.yml` are provided for
local evaluation but were not built here because Docker is unavailable. Before
public use: configure PostgreSQL, HTTPS, secret management, email delivery,
approved age assurance, edge rate limiting, backups, monitoring, and legal
review.

## Documentation

- `docs/ARCHITECTURE.md`
- `docs/API.md`
- `docs/SECURITY.md`
- `docs/SECURITY_AUDIT.md`
- `docs/THREAT_MODEL.md`
- `docs/RELEASE_READINESS.md`
- `docs/DATABASE.md`
- `docs/DEPLOYMENT.md`
- `docs/PROVIDER_INTEGRATION.md`
- `docs/TESTING.md`
- `docs/TROUBLESHOOTING.md`
- `docs/PRIVACY_DRAFT.md`
- `docs/TERMS_DRAFT.md`
- `docs/CONTRIBUTING.md`
- `docs/CI.md` — workflow details, blocker, and activation instructions

## License

No software license has been selected. The repository owner must make that
decision before external distribution.
