# CI Workflow

The ready-to-use GitHub Actions workflow is stored at
[`docs/ci-workflow.yml`](./ci-workflow.yml).

It runs:

- backend dependency installation, `pip check`, `pytest`, and Alembic migration
  verification;
- frontend `npm ci`, typecheck, lint, and production build;
- Playwright Chromium end-to-end tests.

## Why it is not active yet

The access token available during the implementation session did not have the
GitHub `workflow` scope. GitHub rejected pushing
`.github/workflows/ci.yml` for that reason. The workflow content was not forced
through by any bypass.

To activate it, a maintainer with the `workflow` scope should run:

```bash
mkdir -p .github/workflows
cp docs/ci-workflow.yml .github/workflows/ci.yml
git add .github/workflows/ci.yml
git commit -m "chore(ci): enable GitHub Actions workflow"
git push origin agent/complete-ai-universe
```

All commands in the workflow were executed locally during implementation:
484 backend tests, migration verification, frontend typecheck/lint/build, and
3 Playwright tests passed.
