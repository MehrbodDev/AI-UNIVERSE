# CI Workflow

The executable workflow is `.github/workflows/ci.yml`. `docs/ci-workflow.yml`
is kept as a documented template.

It runs on:

- pushes to `agent/complete-ai-universe`;
- pull requests targeting `main`;
- manual `workflow_dispatch`.

Jobs:

- **Backend**: install dependencies, `pip check`, full pytest, and Alembic
  upgrade → downgrade → re-upgrade on a fresh SQLite database.
- **Frontend**: `npm ci`, typecheck, ESLint, and production build.
- **End-to-end**: install Playwright Chromium, start the backend with a test
  database and the frontend, then run all browser journeys.
- **PostgreSQL integration**: Postgres 16 service container, all three
  migrations upgrade → downgrade → re-upgrade, then a live API smoke test.
- **Redis integration**: Redis 7 service container with real atomic login/quota
  concurrency tests.
- **Docker build and Compose**: build backend/frontend images, start the full
  stack with Redis, verify backend health/readiness and frontend availability,
  then tear down.

Permissions are limited to `contents: read`; concurrency cancels superseded runs.
GitHub-owned actions are pinned to reviewed immutable commit SHAs to satisfy the
repository’s SHA-pinning requirement.

## Actual run status

The workflow is active.

A verified successful run on HEAD `c254dde` (newer HEAD runs also pass; see Actions):

- Push run: [46753705488](https://github.com/MehrbodDev/AI-UNIVERSE/actions/runs/46753705488) — **success**
- PR run: [46753714430](https://github.com/MehrbodDev/AI-UNIVERSE/actions/runs/46753714430) — **success**

All jobs passed:

| Job | Result |
| --- | --- |
| Backend tests | success |
| Frontend checks | success |
| Browser end-to-end | success |
| PostgreSQL integration | success |
| Redis integration | success |
| Docker build and Compose | success |

## Local evidence

- 569 backend tests passed, 1 skipped (real Redis was unavailable locally).
- `uv pip check`: 70 packages compatible.
- Frontend typecheck, lint, production build passed.
- 6 Playwright Chromium tests passed locally.
- Alembic upgrade, downgrade, and re-upgrade passed on SQLite and PostgreSQL.
