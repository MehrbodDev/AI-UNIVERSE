# AI UNIVERSE Threat Model

**Date:** 2026-12-03
**Scope:** `agent/complete-ai-universe`; draft PR [#2](https://github.com/MehrbodDev/AI-UNIVERSE/pull/2)
**Method:** STRIDE, source review, configuration review, dependency audit, automated tests

## Assets

- Account credentials, Argon2 password hashes, and opaque session tokens
- Email verification and password-reset tokens
- Conversation content, knowledge documents, agent instructions, and usage records
- Provider API keys and outbound provider credentials
- Monthly spend budget and quota state
- Admin capabilities and audit events
- Database and Redis availability/integrity

## Actors

- Anonymous internet user
- Unverified registrant
- Authenticated standard user
- Administrator
- External AI provider
- Operator/maintainer
- Attacker with stolen credentials or a compromised browser session

## Trust boundaries

1. Browser ↔ Next.js frontend
2. Browser ↔ FastAPI API (cookies, CSRF, CORS)
3. FastAPI ↔ SQL database
4. FastAPI ↔ Redis throttle backend
5. FastAPI ↔ external provider APIs (TLS, DNS/IP validation)
6. FastAPI ↔ SMTP provider (token delivery)
7. FastAPI ↔ uploaded knowledge documents (text-only ingestion)
8. Container/host ↔ reverse proxy and secrets manager
9. CI/CD ↔ GitHub repository and workflow permissions

## Data flows

- Registration writes a user and hashed verification token; it must not create a session.
- Verification consumes a single-use token; login then creates an opaque session.
- API requests authenticate by hashed session token and validate CSRF for state changes.
- Chat requests reserve spend, call providers concurrently, settle usage, and persist messages.
- Knowledge uploads are decoded as UTF-8 text; retrieval uses user-scoped documents.
- Agent runs receive only task text and configured instructions; no shell/filesystem/network tools.
- Admin routes require an authenticated admin and CSRF for mutations.

## STRIDE analysis

| Threat | Example | Current mitigation | Status |
| --- | --- | --- | --- |
| Spoofing | Stolen session or forged login | Argon2, random opaque tokens, secure cookies, login throttling | Mostly mitigated; no MFA |
| Tampering | Cross-site state change | CSRF double-submit + per-session hash; origin checks on login/register/reset | Mitigated |
| Repudiation | Missing security audit trail | Audit events cover login success/failure/throttle/unverified and admin actions; tokens/bodies excluded | Mitigated |
| Information disclosure | Cross-user conversation/document access | Ownership filters on all services; tests | Mitigated |
| Information disclosure | Secret leakage to browser/logs | Secrets backend-only; sanitized errors; no body logging | Mitigated |
| Denial of service | Unlimited login/reset/provider abuse | Redis-backed atomic login/quota counters, registration and email throttles, bounded Redis timeouts | Mitigated in production configuration |
| Denial of service | Oversized upload/request | 2 MB body limit, 1 MB document limit | Mitigated |
| Elevation of privilege | User reaches admin routes | `require_admin`; self-demotion, last-admin, and session-revocation guards | Mitigated |
| Elevation of privilege | Unauthenticated legacy chat use | Legacy endpoints disabled outside development and rejected in production config | Fixed in branch |
| SSRF | Provider URL points to internal network | HTTPS validation, DNS/IP validation, global-address enforcement, no redirects | Mitigated |
| Supply chain | Malicious dependency | Pinned dependencies; `pip-audit`; `npm audit` | No known advisories at audit time |

## Abuse cases reviewed

- Registering an under-18 account or bypassing age checks via bootstrap admin
- Logging in before email verification
- Reusing or forcing verification/reset tokens
- Resending tokens to enumerate accounts
- Brute-forcing login, reset, or resend flows
- Using legacy unauthenticated endpoints to spend provider money
- Causing concurrent requests to exceed daily quotas or monthly budget
- Creating conversations/documents/agents under another user
- Uploading executable or oversized content
- Calling external providers with unknown pricing under a spend limit
- Using an agent as an unrestricted shell/tool executor
- SSRF through provider base URLs or redirects
- Leaking provider keys in API responses, logs, or frontend bundles
- Running production with insecure cookies, missing Redis, public registration,
  plaintext SMTP, SQLite, wildcard trusted hosts, or an unrecognized `APP_ENV`

## Assumptions and limits

- Production is expected behind a TLS reverse proxy with rate limiting at the edge.
- Redis is required in production for shared throttling. Real Redis
  concurrency tests run in CI; local unit tests use an in-memory/fake backend.
- PostgreSQL is the intended production database; SQLite is used for local/test.
  PostgreSQL migrations and API smoke run in CI.
- SMTP delivery is implemented but has not been validated against a real mail
  server; government-grade age assurance is **not implemented**.
- Docker image builds and Compose startup run in CI. This host has no
  container runtime for local repetition.
- The threat model does not cover physical security, cloud account compromise, or provider-side breaches.
