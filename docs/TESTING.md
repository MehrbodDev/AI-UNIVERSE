# Testing

## Backend

```bash
cd backend
python -m pytest
python -m pip check
```

The suite covers the original provider, lifecycle, transport, network security,
and orchestration tests plus new coverage for:

- registration, age policy (including bootstrap), password policy, login throttling
- registration email verification, login-before-verification rejection,
  expiring/reused/resend tokens, public resend
- password reset completion throttling
- SMTP email transport with fake server and retry/fail-closed tests
- admin invitation creation, revocation, expiration, single-use acceptance
- Redis and in-memory throttling, production fail-closed configuration
- session cookies, expiry/revocation, logout, CSRF, password reset
- persistent conversations, retries, ownership isolation
- multi-turn provider context, retry context boundaries, provider-specific
  history, bounded history windows, and history opt-out
- history opt-out and usage accounting
- spend reservations, unknown-cost blocking, concurrent budget checks
- knowledge upload/search/ask, file validation, usage accounting
- agents CRUD/run, provider registration checks, ownership isolation
- account preferences, sessions, export, deletion
- admin authorization and self-demotion guard
- security headers, request IDs, body-size limits, quotas
- transaction rollback, unique constraints, cascade deletion
- migrations applied in CI
- PostgreSQL migration + live API smoke in CI
- real Redis atomic login/quota integration in CI
- Docker image build and Compose startup in CI

All provider tests use mocks; no paid API call is required. Gemini, Anthropic, and
OpenAI-compatible chat-completions adapters are covered with mocked HTTP
transports; no live provider credentials are used.

## PostgreSQL

CI starts a PostgreSQL 16 service, applies all three migrations, downgrades to
base, re-upgrades, then runs `backend/scripts/postgres_smoke.py` through the
FastAPI TestClient. SQLite success alone is not treated as PostgreSQL proof.

## Frontend

```bash
cd frontend
npm run typecheck
npm run lint
npm run build
```

## Migrations

```bash
cd backend
DATABASE_URL=sqlite+aiosqlite:////tmp/test.db alembic upgrade head
DATABASE_URL=sqlite+aiosqlite:////tmp/test.db alembic downgrade base
DATABASE_URL=sqlite+aiosqlite:////tmp/test.db alembic upgrade head
```

## End-to-end

A Playwright Chromium suite covers registration, email verification, dashboard
loading, unavailable-provider disabling, conversation creation and persistence
after reload, logout/login, account deletion, knowledge upload/ask, agent
configuration/run, admin invitation onboarding, Arena usage, preference
persistence, and account session display.

The suite passed locally after installing the host Chromium dependencies and in
CI. A host that lacks Chromium shared libraries or fonts must install the
Playwright system dependencies before repeating the run.

```bash
cd frontend
npx playwright install --with-deps chromium
E2E_BACKEND_PYTHON=python npm run test:e2e
```

The Playwright config starts the backend with a temporary SQLite database,
`EXPOSE_DEV_TOKENS=true` for the verification flow, and starts the Next.js
development server automatically. Latest local result: **6 passed**; CI
has also passed the same suite.

CI also builds both Docker images and starts the full Compose stack (backend,
frontend, Redis), then verifies health, readiness, and frontend availability.

Critical API journeys are also covered by `tests/test_api_v1/`, including a test
that creates a conversation in one application lifespan and reads it after a
fresh lifespan.
