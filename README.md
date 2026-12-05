# AI UNIVERSE

**Multi-AI Command Center**

AI UNIVERSE is a centralized platform for working with multiple AI providers through a unified interface. It is designed to make AI services easier to access, manage, and compare.

> **Status: Internal Testing Only — v0.1.0-alpha**
>
> This project is an early developer preview. It is not production-ready and is not currently intended for public use.

## Overview

AI UNIVERSE aims to provide a unified environment for interacting with multiple AI services, managing provider configurations, and monitoring usage.

The project focuses on:

- A unified interface for multiple AI providers
- Provider configuration and connection management
- Centralized usage tracking
- Administrative controls
- Secure session and access management
- A modular architecture for future provider integrations

## Supported AI Providers

The project currently targets the following providers:

| Provider | Integration status |
|---|---|
| OpenAI / ChatGPT | Adapter available; live verification pending |
| Google Gemini | Planned / pending verification |
| Grok | Planned / pending verification |
| Microsoft Copilot | Planned; official inference API integration is not currently supported |
| DeepSeek | Planned / pending verification |
| Qwen | Planned / pending verification |
| Claude | Planned / pending verification |
| Z.ai | Planned / pending verification |
| Kimi / Moonshot | Planned / pending verification |
| Mistral | Planned / pending verification |
| Perplexity | Planned / pending verification |

**Important:** Provider availability in the project roadmap does not mean that live API integration has been completed or verified. Automated provider tests use mocked responses; no external provider is considered live-verified.

## Technology Stack

### Backend
- Python
- FastAPI
- SQLAlchemy
- Pydantic
- SQLite for development and testing

### Frontend
- Next.js
- React
- TypeScript
- Turbopack

## Core Features

### AI Provider Management
- Modular provider architecture
- Provider configuration structure
- Centralized provider management
- Mock-based integration testing

### Usage Management
- Usage tracking
- Spend reservation and accounting
- Usage-related administrative endpoints

### Administration
- User management
- Invitation management
- Administrative access controls
- Session revocation after administrator deactivation or demotion
- Protection against removing the last active administrator

Administrator access changes revoke existing sessions on deactivation or demotion. Last-active-admin protection uses database-specific locking. SQLite concurrency behavior has been tested; PostgreSQL has not been live-integration-tested.

## Project Structure

```text
AI-UNIVERSE/
├── backend/
│   ├── app/
│   └── tests/
├── frontend/
├── docs/
├── README.md
└── ...
```

## Development Status

The project is under active development.

| Area | Status |
|---|---|
| Backend foundation | Implemented |
| Frontend foundation | Implemented |
| Provider architecture | In development |
| Mock provider testing | Available |
| Administrator controls | Implemented and hardened |
| Usage and spend management | In development |
| Production infrastructure | Not completed |
| External provider verification | Pending |

## Testing

Latest recorded backend test results:

- **616 tests passed**
- **1 test skipped**
- Ruff checks passed
- Bandit security checks passed
- Frontend TypeScript checks passed
- Frontend lint checks passed

The skipped test concerns the unavailable real Redis integration environment.

These results describe the current development test environment. They do not constitute production certification, a penetration test, or verification of external provider connectivity.

## Security and Deployment Notes

AI UNIVERSE is not production-ready.

Before any public deployment, the following work remains necessary:

- Production PostgreSQL and Redis configuration
- TLS and secure secret management
- Independent security and penetration testing
- Authentication and authorization review
- Multi-factor authentication
- Rate limiting and abuse protection
- Monitoring, backups, and incident response procedures
- Email infrastructure configuration, including SPF, DKIM, and DMARC
- Independent age-verification controls for the intended 18+ audience
- Provider-side spending limits and billing safeguards
- Legal and license review

API credentials must be handled securely and must never be committed to the repository.

## Environment Configuration

Use local environment files for development configuration.

Never commit:

- API keys
- Access tokens
- Passwords
- Private credentials
- Local environment files
- Security review documents

## Running Locally

Backend and frontend setup instructions may evolve during development. Use the dependency manifests and configuration files in their respective directories as the source of truth.

Do not use production credentials or make paid external API calls during routine development tests.

## Intended Audience

The intended audience for the eventual product is adults aged 18 and above.

The current developer preview is for controlled internal testing only.

## License

This repository is distributed under the MIT License. See [LICENSE](LICENSE) for details.

---

**AI UNIVERSE — Multi-AI Command Center**

*Built by MeHrBoD.*
