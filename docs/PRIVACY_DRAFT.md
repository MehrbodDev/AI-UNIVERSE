# Privacy Notice (Draft)

> This is an unreviewed draft prepared for the repository owner. It is not
> legal advice and must be reviewed by qualified counsel before publication.

## Data stored

- Account email, display name, Argon2 password hash, role, date of birth, and
  account timestamps.
- Verification/reset/invitation token hashes with expiry and single-use status.
- Email address and delivery status for verification, reset, and invitations.
- Conversations, prompts, provider replies, selected providers, and model names
  when conversation storage is enabled.
- Provider usage metadata: request counts, status, token counts when reported,
  cost only when explicit pricing exists, and explicit cost-known/unknown flags.
- Knowledge Base documents and extracted text.
- Agent configurations and execution history.
- Session metadata: hashed token, expiry, IP address, and user agent.
- Security audit events.

## External providers

Prompts and conversation context are sent to the providers selected by the
user. Provider retention and training policies are controlled by those
providers and are not guaranteed by AI UNIVERSE. Users should review each
provider's policy before sending sensitive information.

## User controls

- Disable conversation content storage in Settings.
- Set a conversation retention period.
- Delete conversations, documents, and agents.
- Export account data as JSON.
- Delete the account permanently.

## Logging

Application errors are logged without request bodies or credentials. Provider
API keys and passwords are never logged by the application.

## Retention

The default conversation retention is 365 days and is user-configurable.
Usage records are retained for quota accounting. Backups may retain deleted
data until the backup retention period expires.

## Contact

The repository owner must add a privacy contact, legal entity, jurisdiction,
and data-processing details before publishing this notice.
