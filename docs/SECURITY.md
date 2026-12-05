# Security

## Implemented controls

- Argon2id password hashing through `argon2-cffi`.
- Opaque session tokens: only SHA-256 hashes are stored.
- HttpOnly session cookie; configurable `Secure` and `SameSite=Lax`.
- Production uses `__Host-` session and CSRF cookie names with `Secure`,
  `Path=/`, and no Domain; development keeps local names.
- Readable CSRF cookie plus a per-session CSRF hash; all state-changing
  authenticated requests require `X-CSRF-Token`.
- Session expiry, revocation, and “revoke other sessions”.
- Registration does not create a session; login requires a verified email.
- Provider-independent SMTP email transport supports verification, reset, and
  invitation mail; development `console` mode never logs message bodies.
- Admin invitations are hashed, expiring, single-use, revocable, and the only
  onboarding path while public registration is disabled.
- Verification/reset tokens are hashed at rest, expire, are single-use, and
  resending invalidates older unused verification tokens.
- Redis-backed login, registration, invitation, verification, password-reset
  request/completion, and verification-resend throttling with IP and
  account/token keys. Production startup fails closed without `REDIS_URL`.
- Redis connect/read timeouts; Redis outages return a sanitized 503 instead of
  hanging, and readiness checks the shared throttle backend.
- Atomic Redis counters for login attempts and per-minute/daily request quotas,
  shared across workers.
- Audit events for login success/failure/throttle/unverified, logout, password
  reset/change, session revocation, account deletion, and admin invitation/user
  changes; tokens and passwords are never written to audit metadata.
- Adult eligibility enforced on the server during registration and bootstrap
  administrator creation, including future/invalid date rejection.
- Admin deactivation/demotion revokes active sessions; the last active
  administrator cannot be removed.
- Fail-closed production checks for a recognized environment, secure cookies,
  distinct cookie names, no dev tokens, no public registration, disabled debug,
  HTTPS app/CORS origins, non-empty non-wildcard trusted hosts, PostgreSQL,
  TLS-enabled SMTP, and migrations.
- Spend accounting uses explicit `cost_known` flags, conservative reservations,
  and blocks external requests when costs are unknown or pricing metadata is
  missing.
- Pydantic validation on all request bodies, with validation error responses
  sanitized so passwords are not echoed.
- Request body size limits, including chunked bodies.
- Security headers: `nosniff`, `DENY` framing, no-referrer, permissions policy,
  COOP/CORP, no-store.
- CORS restricted to configured origins with credentials.
- Central exception handling that never exposes internal exception text.
- Request correlation IDs in `X-Request-ID`.
- Provider credentials only on the backend.
- Conversation history is owner-scoped and provider-specific. Providers receive
  only the current user's stored turns plus their own prior successful replies,
  bounded by message/character limits.
- Existing secure transport is preserved: TLS verification, hostname checks,
  DNS/IP validation, SSRF protection, no redirects, `trust_env=False`.
- Provider API keys are never sent to the browser.
- Knowledge uploads accept only UTF-8 text formats, enforce a size limit, reject
  NUL bytes, sanitize filenames, and never execute files.
- Agents have no shell, filesystem, network, or tool access.

## Known limitations / required review

- **Age assurance is self-declared** (date of birth plus attestation). This is
  not government-ID-grade verification. Production startup rejects public
  registration until email delivery and approved age assurance exist.
- **Email delivery** supports SMTP but has not been validated against a real
  mail server. Configure `EMAIL_BACKEND=smtp` and verify staging delivery before
  enabling any public or invited production use.
- Redis throttling is implemented and required in production; a local in-memory
  backend is used only in development/testing.
- No MFA, WAF, or edge rate limiting is configured.
- Legal review of terms and privacy drafts is required.
- Spend reservations protect against concurrent budget oversubscription based on
  configured `reserve_usd` values; actual provider billing remains authoritative.
- Unknown or unpriced external costs block further external spending when a
  limit is configured, rather than being treated as zero.

## Reporting

Do not paste credentials, tokens, or personal data into issues. The repository
explicitly ignores `provider_security_review.txt`; it must never be committed.
