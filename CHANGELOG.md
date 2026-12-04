# Changelog

All notable repository changes are recorded here. This project does not yet
claim production stability. Versions before `0.1.0-alpha` were internal
development snapshots and are not published as supported releases.

## [0.1.0-alpha] — 2026-12-04

**Release type:** Public Developer Preview preparation. Not tagged and not
published as a GitHub Release because release blockers remain open.

### Added

- Single application version source (`backend/app/version.py`) and a root
  `VERSION` file, both set to `0.1.0-alpha`.
- Provider status now reports `implemented`, `configured`, `registered`,
  `available`, `mock_tested`, `live_verified`, and `verification_status`
  separately. No external provider is represented as live-verified.
- Restrictive Content-Security-Policy and
  `X-Permitted-Cross-Domain-Policies` headers for API responses, while leaving
  Swagger UI and ReDoc functional.
- Frontend security headers in `next.config.ts` and `poweredByHeader: false`.
- Compose loopback-only port bindings, a frontend health check, and a
  production-dependency-only frontend runtime stage.
- CI validation of the resolved Docker Compose configuration before building.
- Browser coverage for public navigation, private-route gating, not-found
  handling, console/runtime errors, and a mobile viewport.
- `CHANGELOG.md`, `VERSION`, and `docs/RELEASE_NOTES.md`.

### Changed

- Backend and frontend version identifiers are now consistent at
  `0.1.0-alpha`.
- Provider selector and knowledge/agent provider labels distinguish internal
  mock, mock-tested adapters, and missing implementations from live
  verification.
- Documentation now separates local, CI, mocked, and live evidence and records
  the release-artifact status honestly.

### Security

- API responses carry a deny-by-default CSP for non-documentation routes.
- Frontend responses carry frame, MIME, referrer, permissions, and
  cross-domain policy headers.
- Docker Compose no longer publishes backend or frontend ports on all host
  interfaces.
- Frontend runtime images exclude development dependencies.

### Fixed

- Provider readiness could be read as a live-verification claim. The API and UI
  now state that external adapters are mock-tested only.
- The application reported a stale `0.5.0` version in several endpoints while
  the frontend package reported `0.1.0`.
- The Compose frontend had no health check and its runtime image included
  build-only dependencies.

### Known limitations

- No live external provider request has been verified.
- SMTP delivery has been tested with a fake server only, not a real mailbox.
- Adult eligibility is self-declared, not independently verified.
- Application spend limits are not provider-enforced hard caps.
- Production TLS, secrets management, backups, monitoring, and alerting are not
  deployed.
- Terms and privacy documents remain drafts; no software license has been
  selected.
- No public release or tag has been created.
