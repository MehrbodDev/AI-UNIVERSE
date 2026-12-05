# AI UNIVERSE Security Audit

**Audit date:** 2026-12-03
**Auditor:** source, configuration, and automated-test review by the project
engineering agent
**Branch:** `agent/complete-ai-universe`
**Base:** `main`
**Pull request:** draft [#2](https://github.com/MehrbodDev/AI-UNIVERSE/pull/2)

## Scope and method

Reviewed backend source, tests, migrations, frontend auth/API handling, Docker
files, workflow files, and documentation. Ran the full backend suite, frontend
typecheck/lint/build, migrations, dependency audits, Bandit, and Ruff. CI runs
real Redis, PostgreSQL, browser E2E, and Docker Compose jobs.

No paid provider request was made. No secret, `.env` file, credential, or
personal data was read or printed. This was not an independent penetration test
and must not be described as one.

Local limitations: this host has no PostgreSQL, Redis, or Docker runtime, and its
Chromium runtime is unreliable. CI is the authoritative evidence for those
integrations.

## Findings summary

| ID | Severity | Status | Finding |
| --- | --- | --- | --- |
| F-01 | High | Fixed and verified | Legacy `/api/chat` and `/api/chat/multi` were unauthenticated and bypassed quotas |
| F-02 | High | Open / external blocker | SMTP transport exists, but no real mail-server delivery has been validated |
| F-03 | High | Open / release blocker | Adult eligibility is self-declared, not independently verified |
| F-04 | High | Fixed and verified | CI workflow is active; all integration jobs run on the branch |
| F-05 | Medium | Fixed and verified | Expired/cancelled spend reservations could be released without accounting |
| F-06 | Medium | Open / documented | Spend limit is not a hard cap if actual cost exceeds the configured reserve |
| F-07 | Medium | Fixed and verified | Login check/failure recording is atomic through Redis |
| F-08 | Medium | Fixed and verified | Per-minute/daily quotas use atomic Redis counters |
| F-09 | Medium | CI verified; production open | Real Redis/PostgreSQL/Docker Compose pass in CI; production infrastructure is not deployed |
| F-10 | Low | Fixed and verified | Registration returns a generic response for existing accounts |
| F-11 | Low | Fixed and verified | Login, failure, throttle, unverified, and admin changes are audited |
| F-12 | Low | Fixed and verified | Production uses `__Host-` session and CSRF cookies |
| F-13 | Low | Fixed and verified | Session activity is persisted with a five-minute write interval |
| F-14 | Informational | Verified | No known dependency advisories; Bandit and Ruff clean |
| F-15 | High | Fixed and verified | Provider context is owner-scoped, provider-specific, and bounded |
| F-16 | Critical | Fixed and verified | Unknown `APP_ENV` values bypassed production checks |
| F-17 | High | Fixed and verified | Production could use plaintext SMTP |
| F-18 | High | Fixed and verified | Redis failures returned 500 or hung and readiness stayed green |
| F-19 | High | Fixed and verified | Definitive pre-billing provider failures permanently locked monthly spend |
| F-20 | Medium | Fixed and verified | Retention delete was never committed |
| F-21 | Medium | Fixed and verified | Concurrent sends could misassociate provider replies |
| F-22 | Medium | Fixed and verified | Production accepted SQLite and failed-open host/cookie settings |
| F-23 | Medium | Fixed and verified | Registration exposed existing emails when registration was disabled |
| F-24 | Medium | Fixed and verified | Register/verify/invite endpoints lacked IP throttles |
| F-25 | Medium | Fixed and verified | Admin deactivation did not revoke sessions |
| F-26 | Medium | Fixed and verified | Docker image started without a migration gate |
| F-27 | Medium | Fixed and verified | CI did not run lint, static security, or dependency audits |
| F-28 | Medium | Fixed and verified | Provider readiness could be read as a live-verification claim |
| F-29 | Low | Fixed and verified | API and frontend responses lacked a restrictive content policy |
| F-30 | Low | Fixed and verified | Compose published services on all interfaces and shipped build dependencies |

## Findings

### F-01 — Unauthenticated legacy chat endpoints (High, fixed)

**Location:** `backend/app/main.py`.

**Previous issue:** `POST /api/chat` and `POST /api/chat/multi` called the
provider registry without authentication, CSRF, quota, or usage recording.

**Remediation:** `ENABLE_LEGACY_API` defaults to false outside development and
is rejected in production. Both endpoints are gated. Regression test:
`test_legacy_endpoints_can_be_disabled`.

### F-02 — SMTP delivery is not live-validated (High, open)

**Location:** `backend/app/services/email.py`, auth routes, settings.

**Evidence:** Disabled, console, and SMTP transports exist with bounded retries,
TLS verification, and no message-body logging. Verification, reset, and
invitation routes use the configured sender. Tests use a fake SMTP server. No
real SMTP account was available for this review.

**Impact:** Invited users cannot be relied upon to receive tokens until staging
delivery, bounces, and sender reputation are proven.

**Remediation:** Configure a verified transactional email provider; validate
delivery to real mailboxes and complete SPF/DKIM/DMARC review.

### F-03 — Adult eligibility is self-declared (High, open)

**Location:** `backend/app/auth/eligibility.py`, account services.

**Evidence:** Registration and bootstrap administrator creation validate date of
birth plus explicit attestation. There is no independent identity or age
assurance provider. Under-18, exactly-18, future, and invalid dates are tested.

**Impact:** A user can enter a false adult date. This is not government-grade age
assurance and does not satisfy provider-specific age requirements.

**Remediation:** Integrate an approved age-assurance boundary or keep public
registration disabled.

### F-04 — CI workflow activation (High, fixed)

**Location:** `.github/workflows/ci.yml`.

**Evidence:** The workflow is active on pushes and pull requests. Backend,
frontend, browser E2E, PostgreSQL, Redis, and Docker Compose jobs pass on the
branch. Current run links are visible in PR #2 checks.

**Remaining note:** A green run applies only to the commit that triggered it;
every new commit must re-run CI.

### F-05 — Expired/cancelled reservations were not charged (Medium, fixed)

**Evidence:** Expired reservations are marked expired, consumed against the
budget, and set `unknown_cost=true`; release charges the reserved amount instead
of refunding it silently. Settlement avoids double counting. Tests cover
oversubscription and unknown-cost blocking.

### F-06 — Spend limit is not a hard cap (Medium, open)

**Evidence:** Reservations use a configured per-request `reserve_usd`. If the
actual provider cost is higher, settlement can exceed the monthly limit before
the next request is blocked. Missing pricing or reserve metadata rejects the
request; unknown external costs block further external spending.

**Remediation:** Configure provider-side hard limits and ensure `reserve_usd` is
a verified upper bound.

### F-07 — Login throttle atomicity (Medium, fixed)

**Evidence:** Redis-backed login attempt checks and failure recording use an
atomic operation. In-memory development throttling remains available only
outside production. Real Redis concurrency is covered in CI.

### F-08 — Request quota atomicity (Medium, fixed)

**Evidence:** Per-minute and daily request quotas use shared atomic Redis
counters before provider execution. Concurrent quota tests run against real Redis
in CI.

### F-09 — Runtime integrations (Medium, CI verified; production open)

**Evidence:** CI starts PostgreSQL 16 and applies all migrations, starts Redis 7
and runs real atomic integration tests, builds both images, starts the Compose
stack, and verifies health/readiness/frontend availability.

**Remaining:** TLS reverse proxy, secrets management, backups, restore drills,
monitoring, and alerting have not been deployed or validated.

### F-10 — Registration enumeration (Low, fixed)

**Evidence:** Duplicate registration returns the same generic response as a new
registration. Tests cover duplicate and unknown-email behavior.

### F-11 — Audit logging (Low, fixed)

**Evidence:** Audit events cover login success/failure, throttled and unverified
login, logout, password reset/change, session revocation, account deletion,
admin invitation/user changes, and related account events. Passwords, tokens, and
message bodies are not written to audit metadata.

### F-12 — Cookie hardening (Low, fixed)

**Evidence:** Production defaults use `__Host-aiu_session` and `__Host-aiu_csrf`
with `Secure`, `Path=/`, no Domain, and HttpOnly for the session. Production
validation rejects insecure overrides.

### F-13 — Session activity persistence (Low, fixed)

**Evidence:** `get_current_auth` persists `last_seen_at` after the write interval.
Tests verify a stale timestamp is refreshed.

### F-14 — Dependencies and static analysis (Informational)

```text
pip-audit -r requirements.txt     -> No known vulnerabilities found
npm audit --omit=dev             -> 0 vulnerabilities
bandit -q -r app                 -> no findings
ruff check app tests --select F  -> All checks passed
```

### F-15 — Conversation context isolation (High, fixed)

**Location:** `backend/app/services/conversation_context.py`,
`backend/app/services/conversations.py`, provider adapters.

**Previous issue:** Stored messages were not supplied to providers at all, so
multi-turn context was absent.

**Remediation:** `ProviderRequest` now carries system instructions, bounded
history, and an output-token limit. History is built only from the authenticated
owner's conversation and only includes the requested provider's prior successful
replies. Retry uses context before the original user message and records retry
metadata so later context does not duplicate or reorder replies. History is not
stored or reused when `store_history` is disabled. Tests cover multi-turn
context, retry boundaries, history opt-out, provider isolation, retry ordering,
and size limits.

## Positive controls confirmed

- Argon2id password hashes; opaque session tokens stored only as SHA-256 hashes.
- HttpOnly session cookie, configurable Secure/SameSite, expiry/revocation.
- CSRF double-submit plus per-session hash for state-changing requests.
- Ownership filters for conversations, messages, documents, agents, usage,
  sessions, and exports.
- Admin authorization and self-demotion guard.
- Knowledge uploads are text-only, size-limited, NUL-rejected,
  filename-sanitized, and never executed.
- Agents have no shell, filesystem, network, or tool access; provider must be
  registered.
- Invitations are admin-created, hashed, expiring, single-use, revocable, and
  email-delivered when configured.
- Provider credentials stay backend-only; provider errors are sanitized.
- Secure provider transport preserves TLS verification, DNS/IP validation,
  SSRF prevention, disabled redirects, and `trust_env=False`.
- Production startup fails closed on missing Redis, insecure cookies, public
  registration, development tokens, debug mode, non-HTTPS origins, or schema
  auto-creation.

## Reporting

Do not paste credentials, tokens, or personal data into issues. The repository
ignores `provider_security_review.txt`; it must never be committed.

## Addendum — 2026-12-04 release-hardening pass

### F-16 — Environment typo bypassed production checks (Critical, fixed)

`APP_ENV` is now normalized and restricted to `development`, `testing`,
`staging`, or `production`. Any production-like value other than
development/testing receives the full fail-closed validation, Redis requirement,
HSTS, and secure-cookie defaults. Tests cover case, whitespace, and invalid
values.

### F-17 — Plaintext SMTP in production (High, fixed)

Production validation now requires `SMTP_SSL=true` or `SMTP_STARTTLS=true`.
Token-bearing verification, reset, and invitation mail cannot be sent over an
unencrypted SMTP connection.

### F-18 — Redis outage handling and readiness (High, fixed)

Redis clients use bounded connect/read timeouts. Redis errors map to a sanitized
503 with `Retry-After` rather than a generic 500 or an indefinite hang.
`/api/v1/system/ready` checks the throttle backend, and the Compose health check
uses readiness instead of liveness.

### F-19 — Pre-billing failures and spend lockout (High, fixed)

Authentication, rate-limit, connection, and unregistered-provider failures are
treated as definitive non-billable failures. Timeouts and malformed responses
remain unknown-cost events because the provider may still have billed. Tests
cover both cases.

### F-20 — Retention delete not committed (Medium, fixed)

Expired-conversation purging now commits and runs before owner-scoped
conversation reads and sends. A known conversation ID no longer bypasses the
configured retention period.

### F-21 — Concurrent reply/context association (Medium, fixed)

All assistant messages now store the user message they answer. Context building
uses this association first, so concurrent sends cannot attach a reply to the
wrong user turn or duplicate context. Retry metadata remains supported.

### F-22 — Production database and host/cookie validation (Medium, fixed)

Production requires `postgresql+asyncpg://`, rejects `TRUSTED_HOSTS=*`, rejects
identical session/CSRF cookie names, rejects the example bootstrap password, and
requires non-empty trusted hosts.

### F-23 — Disabled-registration enumeration (Medium, fixed)

When public registration is disabled, the register route rejects before any
email lookup or delivery. Existing and unknown addresses receive the same 403
response.

### F-24 — Registration and verification throttling (Medium, fixed)

Register, invitation acceptance, and email verification now consume a shared
per-IP throttle before processing. Limits are configurable and tests use a high
test-only limit.

### F-25 — Admin session revocation (Medium, fixed)

Demoting or deactivating an administrator revokes that user's active sessions
and a guard prevents removal of the last active administrator.

### F-26 — Docker migration and proxy gate (Medium, fixed)

The backend image entrypoint runs `alembic upgrade head` unless
`RUN_MIGRATIONS=false`, has a readiness health check, and configures Uvicorn
proxy-header trust through `FORWARDED_ALLOW_IPS`.

### F-27 — CI static and dependency checks (Medium, fixed)

Backend CI now runs Ruff, Bandit, and `pip-audit`; frontend CI runs a production
dependency audit. PostgreSQL, Redis, browser, and Docker Compose jobs remain.

### Frontend release fixes

- Registration and login display invite-only/disabled states truthfully.
- Generic registration response copy no longer claims a duplicate email was
  newly created.
- Logout only clears the client session after server confirmation.
- Knowledge and Agents expose only ready providers and show provider loading or
  error states.
- Stored unavailable providers are reconciled before send/retry.
- Dashboard conversation links open the exact conversation and readiness is
  shown separately from liveness.
- Knowledge selection is capped at 10; long text wraps; focus-visible outlines
  are restored; key placeholder-only controls have accessible names.
- Send success is no longer reported as failure when the follow-up refresh fails.
- Conversation deletion no longer reselects the deleted ID.

## Addendum — 2026-12-04 v0.1.0-alpha release engineering

### F-28 — Provider readiness could imply live verification (Medium, fixed)

**Location:** `backend/app/services/providers.py`,
`backend/app/schemas/providers.py`, `frontend/src/components/ProviderSelector.tsx`.

**Previous issue:** A configured external provider was reported as `available`
and lifecycle `ready`, while the UI text said "Registered and available." That
was technically true for request routing but could be misread as live service
verification.

**Remediation:** The provider API now exposes `implemented`, `configured`,
`registered`, `available`, `mock_tested`, `live_verified`, and
`verification_status` separately. `live_verified` is `false` for every external
provider because no live call has been made. The selector labels external
adapters "Mock-tested · live verification pending" and the mock provider
"Internal mock · not an external model." Regression tests cover OpenAI and
Copilot fields.

### F-29 — Missing content and cross-domain policy headers (Low, fixed)

**Location:** `backend/app/core/middleware.py`, `frontend/next.config.ts`.

**Remediation:** API responses now include
`Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri
'none'; form-action 'none'` and `X-Permitted-Cross-Domain-Policies: none`.
Swagger UI, ReDoc, and the OpenAPI document are exempt so documentation remains
usable. The frontend adds frame, MIME, referrer, permissions, cross-domain, and
limited CSP headers, disables `X-Powered-By`, and enables HSTS only when built
for production.

### F-30 — Compose exposure and frontend image contents (Low, fixed)

**Location:** `docker-compose.yml`, `frontend/Dockerfile`.

**Remediation:** Compose publishes the API and frontend only on `127.0.0.1`,
not on every host interface. The frontend runtime stage now installs production
dependencies only and has a health check. CI validates the resolved Compose
configuration before building.

### Remaining security limitations after this pass

- No independent penetration test has been performed.
- Real SMTP delivery, bounce handling, and sender authentication remain
  unvalidated.
- Adult eligibility remains self-declared.
- No external provider has been live-verified.
- Application spend reservations are not provider-enforced hard caps.
- `reserve_spend` commits the caller's whole session when it persists expired
  reservation accounting. Current callers invoke it before adding unrelated
  rows, but it is not a general-purpose nested transaction.
- SQLite ignores `SELECT ... FOR UPDATE`. Administrator updates take
  `BEGIN IMMEDIATE`, and spend reservations use a row-touch write lock, but
  SQLite deployments can still surface lock contention under multi-process
  load. Production should use PostgreSQL, or SQLite WAL/busy-timeout/retry
  tuning.
- On SQLite, `_lock_admin_membership` commits the request session once before
  `BEGIN IMMEDIATE`. `update_user` calls it before staging any writes, so the
  commit is currently a no-op; keep that ordering if the helper is reused.
- There is no request-level idempotency key. A client retry can create a second
  reservation and a second provider call.
- Reservation expiry is not period-filtered, and settlement returns early when
  the current month's budget row is absent. Cross-month requests can therefore
  be attributed to the newer budget.
- MFA, WAF, edge rate limiting, production secret management, backups,
  monitoring, and incident response remain outstanding.
