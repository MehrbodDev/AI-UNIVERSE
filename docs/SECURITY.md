# Security

## Implemented controls

- Argon2id password hashing through `argon2-cffi`.
- Opaque session tokens: only SHA-256 hashes are stored.
- HttpOnly session cookie; configurable `Secure` and `SameSite=Lax`.
- Readable CSRF cookie plus a per-session CSRF hash; all state-changing
  authenticated requests require `X-CSRF-Token`.
- Session expiry, revocation, and “revoke other sessions”.
- Login brute-force throttling per IP + email (in-memory per process).
- Adult eligibility enforced on the server during registration.
- Pydantic validation on all request bodies, with validation error responses
  sanitized so passwords are not echoed.
- Request body size limits, including chunked bodies.
- Security headers: `nosniff`, `DENY` framing, no-referrer, permissions policy,
  COOP/CORP, no-store.
- CORS restricted to configured origins with credentials.
- Central exception handling that never exposes internal exception text.
- Request correlation IDs in `X-Request-ID`.
- Provider credentials only on the backend.
- Existing secure transport is preserved: TLS verification, hostname checks,
  DNS/IP validation, SSRF protection, no redirects, `trust_env=False`.
- Provider API keys are never sent to the browser.
- Knowledge uploads accept only UTF-8 text formats, enforce a size limit, reject
  NUL bytes, sanitize filenames, and never execute files.
- Agents have no shell, filesystem, network, or tool access.

## Known limitations / required review

- **Age assurance is self-declared** (date of birth plus attestation). This is
  not government-ID-grade verification. Public registration defaults to enabled
  only in `development`; set `ALLOW_PUBLIC_REGISTRATION=false` in production
  until a compliant assurance boundary is approved.
- **Email delivery is not implemented.** Verification and password-reset tokens
  are generated and can be exposed only with `EXPOSE_DEV_TOKENS=true`. A real
  email provider must be integrated before public use.
- The login throttle is in-memory and does not coordinate across workers.
- No MFA, WAF, or edge rate limiting is configured.
- Legal review of terms and privacy drafts is required.
- Multi-worker deployments need shared rate limiting and a shared session store
  is already provided by the database, but login throttling is not.

## Reporting

Do not paste credentials, tokens, or personal data into issues. The repository
explicitly ignores `provider_security_review.txt`; it must never be committed.
