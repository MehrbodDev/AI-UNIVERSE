# Testing

## Backend

```bash
cd backend
python -m pytest
python -m pip check
```

Current local result: **616 passed, 1 skipped** (latest reported local run). The suite covers the original
provider, lifecycle, transport, network security, and orchestration tests plus
new coverage for:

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
- unregistered-provider and arbitrary-model rejection
- strict environment names, PostgreSQL requirement, trusted hosts, TLS SMTP,
  distinct cookie names, and the example bootstrap-password guard
- Redis outage readiness, pre-billing provider failure accounting, retention
  purging, and concurrent reply correlation
- history opt-out and usage accounting
- spend reservations, unknown-cost blocking, concurrent budget checks
- knowledge upload/search/ask, file validation, usage accounting
- agents CRUD/run, provider registration checks, ownership isolation
- account preferences, sessions, export, deletion
- admin authorization and self-demotion guard
- security headers, API CSP (with documentation-route exemption), request IDs,
  body-size limits, quotas
- release version consistency and provider implementation/configuration/mock
  testing/live-verification separation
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

A Playwright Chromium suite covers public navigation, login and registration
pages, not-found handling, private-route gating, a mobile viewport, browser
console/runtime errors, registration, email verification, dashboard loading,
unavailable-provider disabling, mock-provider labeling, conversation creation
and persistence after reload, logout/login, account deletion, knowledge
upload/ask, agent configuration/run, admin invitation onboarding, Arena usage,
preference persistence, and account session display.

The suite currently contains **9 journeys** and passed locally. The host is
memory-constrained and can intermittently stall Chromium requests; CI remains
the authoritative browser run for the final commit.

```bash
cd frontend
npx playwright install --with-deps chromium
E2E_BACKEND_PYTHON=python npm run test:e2e
```

Use `E2E_FRONTEND_PORT`/`E2E_BACKEND_PORT` if the defaults are occupied, and
start the servers yourself with `E2E_REUSE_SERVERS=true` when debugging locally.
CI uses the defaults and fresh servers.

The Playwright config starts the backend with a temporary SQLite database,
`EXPOSE_DEV_TOKENS=true` for the verification flow, and starts the Next.js
development server automatically. See the current commit's PR checks for the
authoritative result.

CI also builds both Docker images and starts the full Compose stack (backend,
frontend, Redis), then verifies health, readiness, and frontend availability.

Critical API journeys are also covered by `tests/test_api_v1/`, including a test
that creates a conversation in one application lifespan and reads it after a
fresh lifespan.
