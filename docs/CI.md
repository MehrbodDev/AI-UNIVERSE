# CI Workflow

The executable workflow is `.github/workflows/ci.yml`. `docs/ci-workflow.yml`
is kept as a documented template.

It runs on:

- pushes to `agent/complete-ai-universe`;
- pull requests targeting `main`;
- manual `workflow_dispatch`.

Jobs:

- **Backend**: install dependencies, `pip check`, Ruff, Bandit, `pip-audit`,
  full pytest, and Alembic upgrade → downgrade → re-upgrade on a fresh SQLite
  database.
- **Frontend**: `npm ci`, typecheck, ESLint, production build, and production
  dependency audit.
- **End-to-end**: install Playwright Chromium, start the backend with a test
  database and the frontend, then run all browser journeys.
- **PostgreSQL integration**: Postgres 16 service container, all three
  migrations upgrade → downgrade → re-upgrade, then a live API smoke test.
- **Redis integration**: Redis 7 service container with real atomic login/quota
  concurrency tests.
- **Docker build and Compose**: validate the resolved Compose configuration,
  build backend/frontend images, start the full stack with Redis, verify backend
  health/readiness and frontend availability, then tear down.

Permissions are limited to `contents: read`; concurrency cancels superseded runs.
GitHub-owned actions are pinned to reviewed immutable commit SHAs to satisfy the
repository’s SHA-pinning requirement.

## Actual run status

The workflow is active. Current results are visible on the draft pull request:

- Actions: https://github.com/MehrbodDev/AI-UNIVERSE/actions
- PR checks: https://github.com/MehrbodDev/AI-UNIVERSE/pull/2/checks

A full validation run on 2026-12-04 completed all six jobs successfully:
Backend tests, Frontend checks, Browser end-to-end, PostgreSQL integration,
Redis integration, and Docker build and Compose. Every new commit must trigger
and pass a fresh run; use the PR checks link for the current HEAD.

## Local evidence

- 604 backend tests passed, 1 skipped (real Redis was unavailable locally).
- `pip check`: no broken requirements.
- Ruff, Bandit, and `pip-audit`: clean.
- Frontend typecheck, lint, production build passed.
- 9 Playwright Chromium journeys pass locally.
- Alembic upgrade, downgrade, and re-upgrade passed on SQLite and PostgreSQL.

Local evidence is not a substitute for the CI run on the final commit. A green
run applies only to the SHA that triggered it.

## Recommended branch protection

These settings are repository administration, not files in this repository.
Configure them in GitHub before relying on CI as a merge gate:

- Require a pull request before merging `main`.
- Require the six CI checks: Backend tests, Frontend checks, Browser end-to-end,
  PostgreSQL integration, Redis integration, and Docker build and Compose.
- Require branches to be up to date before merging.
- Dismiss stale approvals when new commits are pushed.
- Block force pushes and branch deletion on `main`.
- Keep the workflow token permission at `contents: read` unless a future job
  explicitly needs more.
- Do not merge the current draft PR until external release blockers are
  accepted or closed.
