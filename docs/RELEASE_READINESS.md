# AI UNIVERSE Release Readiness

**Date:** 2026-12-01  
**Branch:** `agent/complete-ai-universe`  
**Local audit commits:** after `800cb42`; unpushed because the token lacks `workflow` scope  
**Remote HEAD:** `800cb42` (workflow commit rejected)  
**Base:** `main` at `72c3876`

## Classification

# INTERNAL TESTING ONLY

The product has working core internet-facing workflows, but it is **not** a
controlled beta candidate or production candidate. Real SMTP delivery and
independently verified adult eligibility remain unresolved, and CI/runtime
validation is incomplete. Internal developer testing is appropriate.

## Evidence reviewed

- Full backend suite: **543 passed**, 1 upstream Starlette deprecation warning
- Frontend: `npm ci`, TypeScript, ESLint, production build passed
- Browser E2E: **6 Playwright Chromium tests passed**
- Alembic: upgrade → downgrade → re-upgrade passed on SQLite; final revision
  `e426be15dfcc`
- Dependency audits: `pip-audit` no known vulnerabilities; `npm audit` 0
- Bandit and Ruff: no findings
- Docker/Compose: syntax validated; **not launched** (no Docker/Podman runtime)
- Redis: implemented and unit-tested with `fakeredis`; **real Redis not run**
- PostgreSQL: configured but **not run**

## Release blockers

| Blocker | Severity | Evidence | Required action |
| --- | --- | --- | --- |
| SMTP delivery unvalidated | High | SMTP code + fake-server tests only; no real mail server | Validate real delivery, bounces, SPF/DKIM/DMARC |
| Age assurance is self-declared | High | Date + attestation only | Approved assurance service or keep registration closed |
| CI workflow not on GitHub | High | PAT lacks `workflow` scope; remote branch lacks `.github/workflows/ci.yml` | Grant scope, push local commits, run workflow |
| No PR / no CI run | High | No Actions run exists; no PR created | After CI, open unmerged PR |
| PostgreSQL untested | Medium | SQLite only in tests | Staging run with Postgres and migrations |
| Real Redis untested | Medium | `fakeredis` only | Staging Redis validation and failover test |
| Docker images unbuilt | Medium | No runtime available | Build/run Compose, verify health/migrations |
| Spend cap is not absolute | Medium | Reserve can be below actual provider cost | Provider token/budget caps; document non-guarantee |
| Login/quota counter races | Medium | Check/record and count/settle are not atomic | Redis atomic counters or per-user serialization |

## Release criteria

| Criterion | Status |
| --- | --- |
| Backend tests pass | PASS (local) |
| Frontend typecheck/lint/build pass | PASS (local) |
| Browser E2E pass | PASS (local) |
| Migrations upgrade/downgrade/re-upgrade | PASS (SQLite) |
| Controlled invitation workflow | PASS (local) |
| Real Redis/PostgreSQL/Docker validated | NOT DONE |
| SMTP delivery validated to real mailboxes | BLOCKED |
| Independently verified adult eligibility | BLOCKED |
| CI workflow active with successful run | BLOCKED |
| PR created and reviewed | NOT DONE |
| Production secrets/TLS/edge controls configured | NOT DONE |
| Legal/privacy/provider reviews complete | NOT DONE |

## Why not “CONTROLLED BETA CANDIDATE”

An invitation workflow and SMTP interface now exist, so controlled access is
designed. However, real SMTP delivery has not been validated against a mail
server, and adult eligibility is still self-declared rather than independently
verified. CI is absent and the runtime stack has not been exercised with real
Redis/PostgreSQL/Docker. Those are mandatory for a controlled external beta.
The application is suitable for internal developer testing only.

## Security audit

See `docs/SECURITY_AUDIT.md`. Highest open items are unvalidated real SMTP
delivery, self-declared age assurance, unpushed CI workflow, non-atomic login
quota throttling, and the non-absolute spend cap. High finding F-01
(unauthenticated legacy chat endpoints) was fixed in this branch and disabled by
production validation.

## Exact path to move forward

1. Configure a real SMTP provider and validate verification/reset/invitation
   delivery end to end, including bounces.
2. Implement or contract approved age assurance; until then keep public
   registration disabled.
3. Grant the GitHub token `workflow` scope; push local `96bb562`; run CI:
   ```bash
   git push origin agent/complete-ai-universe
   gh workflow run ci.yml --ref agent/complete-ai-universe
   ```
4. Deploy staging with PostgreSQL, real Redis, TLS, secrets manager, and Docker
   images; verify health checks, migrations, quotas, spend reservations, and
   backups.
5. Fix login/quota atomicity and add provider-side budget caps.
6. Create the unmerged PR into `main` only after CI is green.
7. Complete legal, privacy, age, and provider-policy reviews.

## Final statement

AI UNIVERSE currently provides a functional, test-backed internal workspace with
verified-email policy, SMTP interface, invitation onboarding, Redis-backed
throttling, spend reservations, persistent private conversations,
knowledge/agent workflows, and fail-closed production configuration. It is
**INTERNAL TESTING ONLY** until the blockers above are closed.
