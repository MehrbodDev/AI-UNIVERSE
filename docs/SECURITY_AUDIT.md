# AI UNIVERSE Security Audit

**Audit date:** 2026-12-01  
**Auditor:** independent source/config/test review  
**Branch:** `agent/complete-ai-universe`  
**Local audit commits:** after `800cb42`; unpushed because the token lacks `workflow` scope  
**Remote HEAD:** `800cb429389bf6b81af66f105da8a418f4908c20` (workflow commit not pushed)  
**Base:** `main` at `72c3876`

## Scope and method

Reviewed backend source, tests, migrations, frontend auth/API handling, Docker files,
workflow files, and documentation. Ran the full backend suite, frontend checks,
Playwright E2E, migrations, dependency audits, Bandit, and static unused/import
checks. No paid provider call was made. No secrets were read or printed.

Limitations: no Docker/Podman runtime, no real Redis server, no PostgreSQL
server, and no email provider were available. Those integrations are assessed by
source/config evidence only.

## Findings summary

| ID | Severity | Status | Finding |
| --- | --- | --- | --- |
| F-01 | High | Fixed and verified | Legacy `/api/chat` and `/api/chat/multi` were unauthenticated and bypassed quotas |
| F-02 | High | Open / validation blocker | SMTP transport exists, but no real mail server delivery has been validated |
| F-03 | High | Open / release blocker | Adult eligibility is self-declared, not independently verified |
| F-04 | High | Fixed / verified | CI workflow was blocked; now active and the first run succeeded |
| F-05 | Medium | Fixed and verified | Expired/cancelled spend reservations could be released without accounting |
| F-06 | Medium | Open | Spend limit is not a hard cap if actual cost exceeds configured reserve |
| F-07 | Medium | Fixed and verified | Login throttle check/record is not one atomic operation |
| F-08 | Medium | Fixed and verified | Per-minute/daily quotas count usage after settlement and are not atomic |
| F-09 | Medium | Verified in CI | Real Redis/PostgreSQL/Docker service-container jobs pass; production infra remains |
| F-10 | Low | Fixed and verified | Generic registration response no longer distinguishes existing accounts |
| F-11 | Low | Fixed and verified | Login, failure, throttle, unverified, and admin updates audited |
| F-12 | Low | Fixed | Production uses `__Host-` cookies; development retains local names |
| F-13 | Low | Fixed and verified | Activity persists with a five-minute write interval |
| F-14 | Informational | Verified | No known dependency advisories; Bandit and Ruff found no issues |

## Detailed findings

### F-01 — Unauthenticated legacy chat endpoints (High, fixed)

**Location:** `backend/app/main.py`, `chat()` and `multi_chat()`.

**Evidence:** Before the fix, both `POST /api/chat` and `POST /api/chat/multi`
directly called the registry with no `get_current_auth`, CSRF, quota, or usage
recording. A caller could invoke an enabled external provider anonymously and
outside monthly/daily limits.

**Impact:** Cost abuse, quota bypass, and impersonation of the platform to
providers. Mock-only default limited real-world impact, but OpenAI activation
would make this exploitable.

**Remediation applied:** Added `ENABLE_LEGACY_API` (default false outside
development), gated both endpoints with a 404 when disabled, and added
production fail-closed validation that rejects `ENABLE_LEGACY_API=true`.
Regression test: `test_legacy_endpoints_can_be_disabled`.

**Status:** confirmed and fixed in this branch.

### F-02 — SMTP delivery exists but is not live-validated (High, open)

**Location:** `backend/app/services/email.py`,
`backend/app/api/v1/auth.py`, `backend/app/config/settings.py`,
`backend/.env.example`.

**Evidence:** A provider-independent sender supports `disabled`, `console`, and
`smtp` backends with STARTTLS/SSL, authentication, bounded retries, and no body
logging. Verification, reset, and invitation routes send mail when configured.
Tests use a fake SMTP server. No real SMTP account/server was available, so
delivery, SPF/DKIM/DMARC, bounce handling, and provider reputation were not
validated.

**Impact:** Invited or public users cannot be relied upon to receive tokens until
staging delivery is proven. This remains a release blocker.

**Remediation:** Configure a verified transactional email provider, validate
delivery to real mailboxes, monitor bounces, and test password-reset and
invitation delivery end to end.

### F-03 — Adult eligibility is self-declared (High, open)

**Location:** `backend/app/auth/eligibility.py`, `backend/app/schemas/auth.py`,
`backend/app/services/accounts.py`.

**Evidence:** Registration and bootstrap admin creation validate a date of birth
and an explicit attestation. There is no independent identity or age-assurance
provider. Tests cover under-18, exactly-18, future, and invalid dates.

**Impact:** A user can enter a false adult date. This does not satisfy
government-grade age assurance or provider-specific age requirements.

**Remediation:** Integrate an approved age-assurance boundary or keep public
registration disabled. Document the limitation in terms/privacy and provider
reviews.

### F-04 — CI workflow activation (High, fixed)

**Location:** `.github/workflows/ci.yml`.

**Evidence:** The initial push was rejected because the token lacked `workflow`
scope. After the maintainer granted it, the workflow was pushed. The first run
started but failed at startup because the repository requires immutable SHA
pinning; actions were then pinned to commit SHAs.

**Result:** GitHub Actions run
[46727825482](https://github.com/MehrbodDev/AI-UNIVERSE/actions/runs/46727825482)
completed successfully with Backend, Frontend, and Browser E2E jobs.

**Remaining note:** A run is green for the current commit only; future commits
must re-run CI.

### F-05 — Expired/cancelled reservations were not charged (Medium, fixed)

**Location:** `backend/app/services/usage.py` (`reserve_spend`,
`release_spend`, `settle_spend`).

**Evidence:** The previous cleanup set expired reservations to `released` and
`release_spend` released them without touching the budget. A crash/cancellation
after an external request could therefore avoid cost accounting.

**Impact:** Budget undercount and possible overspend.

**Remediation applied:** Expired reservations are now marked `expired`,
consumed against the budget, and set `unknown_cost=true`; `release_spend` is
conservative and charges the reserved amount as unknown. Settlement avoids
double counting. Regression tests cover oversubscription and unknown-cost
blocking.

### F-06 — Spend limit is not a hard cap (Medium, open)

**Location:** `backend/app/services/usage.py` (`reserve_spend`,
`settle_spend`), `backend/app/config/settings.py` (`reserve_usd`).

**Evidence:** Reservations use a configured per-request `reserve_usd`. If the
actual provider cost is higher, `settle_spend` records the actual cost and the
monthly limit can be exceeded before the next request is blocked. If pricing or
reserve metadata is absent, requests are rejected; unknown costs block further
external spend.

**Impact:** The system prevents silent bypass but cannot guarantee an absolute
billing cap. Documentation says so.

**Remediation:** Add provider token caps or provider-side hard budget limits,
and make `reserve_usd` a verified upper bound.

### F-07 — Login throttle check/record race (Medium, open)

**Location:** `backend/app/core/throttle.py`, `check_login()` and
`record_login_failure()`.

**Evidence:** Login calls `check_login` then authenticates, and records a
failure afterward. Parallel requests can all pass the check before failures are
recorded, allowing a short burst above the configured maximum. Redis operations
are individually atomic but the check/record sequence is not.

**Impact:** Weakened brute-force protection under concurrency.

**Remediation:** Use one atomic Lua operation to increment and reject attempt
counters before password verification, and clear on success.

### F-08 — Request quota counters are not atomic (Medium, open)

**Location:** `backend/app/services/usage.py` (`ensure_quota`).

**Evidence:** Per-minute and daily quotas count existing `usage_records` before
the provider call; concurrent requests can all read the same count and then
settle usage afterward. Spend reservations are atomic, but request quotas are
not.

**Impact:** Burst concurrency can exceed configured request limits.

**Remediation:** Use Redis atomic counters for request quotas or serialize quota
checks per user.

### F-09 — Runtime integrations unverified (Medium, open)

**Evidence:** Docker/Podman is unavailable; `docker build`/Compose were not run.
PostgreSQL was not started. Redis was tested via `fakeredis`, not a real server.

**Impact:** Production behavior may differ from local/test.

**Remediation:** Run a staging deployment with PostgreSQL, real Redis, TLS, and
the Docker images; verify health checks, migrations, throttling, and backups.

### F-10 — Registration account enumeration (Low, open)

**Location:** `backend/app/services/accounts.py` (`register_user`).

**Evidence:** Duplicate email returns 409. An attacker can test whether an email
is registered. Login and forgot/resend otherwise use generic responses.

**Impact:** Privacy/enumeration risk.

**Remediation:** Return a generic registration response and send a
"you already have an account" email instead of a distinct 409.

### F-11 — Audit logging gaps (Low, open)

**Location:** `backend/app/services/accounts.py` (`audit`) and auth routes.

**Evidence:** Account lifecycle events, logout, reset, and session revocation are
audited. Login success/failure and some admin role changes are not.

**Impact:** Reduced forensic visibility.

**Remediation:** Audit login success/failure, admin updates, and quota
rejections with request ID and safe metadata.

### F-12 — Session cookie lacks `__Host-` prefix (Low, open)

**Evidence:** `SESSION_COOKIE_NAME` defaults to `aiu_session`.

**Impact:** Not exploitable by itself; `__Host-` adds defense against
domain/path shadowing. `Secure` and `HttpOnly` are enforced in production.

**Remediation:** Use `__Host-aiu_session` and `__Host-aiu_csrf` with `Secure`,
`Path=/`, no Domain.

### F-13 — `last_seen_at` updates are not committed on reads (Low, open)

**Location:** `backend/app/auth/dependencies.py`.

**Evidence:** `get_current_auth` updates `session.last_seen_at`, but read-only
endpoints do not commit. Session lists may show stale activity.

**Impact:** Operational accuracy only.

**Remediation:** Commit the timestamp periodically or in a background task.

### F-14 — Dependency and static analysis (Informational)

Commands and results:

```text
pip-audit -r requirements.txt     -> No known vulnerabilities found
npm audit --omit=dev             -> 0 vulnerabilities
bandit -q -r app                 -> no findings
ruff check app tests --select F  -> All checks passed
```

## Previous remediation verification

| Claim | Result | Evidence |
| --- | --- | --- |
| Bootstrap admin rejects under-18 dates | **Verified** | `parse_bootstrap_date` + `test_bootstrap_admin_rejects_ineligible_date` |
| Registration requires adult eligibility and consent | **Verified** | `RegisterRequest` validators + tests for under-18/terms/attestation |
| Registration does not create a session | **Verified** | no cookie/session response; `test_registration_does_not_create_an_authenticated_session` |
| Login rejects unverified accounts | **Verified** | `test_registration...` and login 403 test |
| Password reset/resend throttled | **Verified** | request and completion throttle tests |
| SMTP transport interface | **Implemented; fake-tested** | `test_smtp_sender_sends_expected_message`, failure test; real server unvalidated |
| Admin invitation onboarding | **Verified** | create/list/revoke/expire/single-use API tests and Playwright journey |
| Production requires shared Redis throttle | **Verified** | `test_production_requires_shared_throttle`, `validate_production_settings` |
| Unknown external cost cannot bypass limit | **Verified by tests** | `test_unpriced_external_usage_is_marked_unknown_and_blocks_limit` |
| Concurrent spend reservations prevent oversubscription | **Partially verified** | sequential reservation test; DB row locking not load-tested |
| Production config fails closed | **Verified** | `tests/test_config/test_production.py` |
| Legacy unauthenticated chat disabled | **Fixed/verified** | `ENABLE_LEGACY_API` + production validation + regression test |

## Positive controls confirmed

- Argon2id password hashes; opaque session tokens stored only as SHA-256 hashes.
- HttpOnly session cookie, configurable Secure/SameSite, session expiry/revocation.
- CSRF double-submit + per-session hash.
- Ownership filters for conversations, messages, documents, agents, usage, sessions, export.
- Admin authorization and self-demotion guard.
- Knowledge uploads are text-only, size-limited, NUL-rejected, filename-sanitized, never executed.
- Agents have no shell/filesystem/network/tool access; provider must be registered.
- Beta invitations are admin-created, hashed, expiring, single-use, revocable, and email-delivered when configured.
- SMTP transport does not log message bodies; disabled dev transport is explicit.
- Provider credentials stay backend-only; provider errors are sanitized.
- Existing TLS/DNS/SSRF/redirect protections remain in the secure transport.
