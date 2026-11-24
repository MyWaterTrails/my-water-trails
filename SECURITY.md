# Security

## Protect secrets

Never commit:

- API keys, access tokens, passwords, or authentication cookies
- Private keys, certificates, or service-account credentials
- Real `.env` files
- Personal user data
- Precise private or sensitive location data
- Production database exports

Use local environment files such as `.env.local`. These are ignored by Git. When configuration becomes necessary, add an `.env.example` containing variable names and non-sensitive placeholders only.

## If a secret is exposed

Deleting the file from the repository is not sufficient because it may remain in Git history.

1. Revoke or rotate the exposed credential immediately.
2. Remove it from the repository and history where appropriate.
3. Review access and service logs for unexpected activity.
4. Replace it with a secure environment variable or managed secret.

## Reporting a concern

Do not open a public issue containing credentials, personal data, sensitive locations, or exploit details. Report the concern privately to the repository owner.

Framework-specific security checks and automated secret scanning will be evaluated when the technical stack is selected.
