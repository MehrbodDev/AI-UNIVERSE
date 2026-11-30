# Testing

## Backend

```bash
cd backend
python -m pytest
python -m pip check
```

The suite covers the original provider, lifecycle, transport, network security,
and orchestration tests plus new coverage for:

- registration, age policy, password policy, login throttling
- session cookies, logout, CSRF, password reset
- persistent conversations, retries, ownership isolation
- history opt-out and usage accounting
- knowledge upload/search/ask and file validation
- agents CRUD/run and ownership isolation
- account preferences, sessions, export, deletion
- admin authorization and self-demotion guard
- security headers, request IDs, body-size limits, quotas
- migrations applied in CI

All provider tests use mocks; no paid API call is required.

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
```

## End-to-end

A Playwright Chromium suite covers registration, dashboard loading, provider
loading, a multi-provider conversation, persistence after reload, logout/login,
Arena comparison, preference persistence, and account session display.

```bash
cd frontend
npx playwright install --with-deps chromium
E2E_BACKEND_PYTHON=python npm run test:e2e
```

The Playwright config starts the backend with a temporary SQLite database and
starts the Next.js development server automatically. Latest local result:
**3 passed**.

Critical API journeys are also covered by `tests/test_api_v1/`, including a test
that creates a conversation in one application lifespan and reads it after a
fresh lifespan.
