# Platform Owner and college onboarding setup

This guide configures the separate EDU_ONE Platform Owner account and the institution authorization flow. It does not create a College Administrator until an institution has been approved and the invitation is accepted.

## Identity

Initial owner identity:
- Name: Bharath
- Email: k.bharath6474@gmail.com
- Display title: Authorizer
- System identity: Platform Owner

The platform owner is not an institution user. The owner signs in without an institution code. Platform APIs cannot use the institutional `User` token as a platform credential.

## Required API environment

Keep these values in the API host's encrypted environment-variable settings. Do not commit actual secrets.

| Variable | Required | Purpose |
|---|---:|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `JWT_SECRET_KEY` | Yes | At least 32 bytes; signs access tokens and supports keyed rate-limit hashing |
| `COOKIE_SECURE` | Yes in production | Must be `true` for HTTPS |
| `COOKIE_SAMESITE` | Yes | `none` when frontend and API are cross-site; requires secure cookies |
| `AUTH_ALLOWED_ORIGINS` | Yes | Comma-separated exact trusted browser origins, including the production frontend |
| `CORS_ORIGINS` | Yes | Exact allowed browser origins; credentials are enabled |
| `PLATFORM_AUTH_RATE_LIMIT_SECRET` | Recommended | Dedicated random 32+ byte secret for platform login and application rate-limit hashing |
| `EDUONE_PUBLIC_URL` | Required for admin invitations | Canonical public frontend origin, e.g. `https://edu-one-eta.vercel.app` |
| `EDUONE_SMTP_HOST` | Required for admin invitations | SMTP server hostname |
| `EDUONE_SMTP_PORT` | Required for admin invitations | SMTP port, normally 587 with STARTTLS |
| `EDUONE_SMTP_USERNAME` | Provider-dependent | SMTP authentication username |
| `EDUONE_SMTP_PASSWORD` | Provider-dependent | SMTP authentication password / app password |
| `EDUONE_SMTP_FROM` | Required for admin invitations | Verified sender address |
| `EDUONE_SMTP_STARTTLS` | Recommended | Defaults to `true` for SMTP submission such as port 587; set `false` only when using implicit TLS instead |\n| `EDUONE_SMTP_SSL` | Optional | Set `true` for implicit TLS, commonly port 465; leave `false` for STARTTLS |

Do not set `EDUONE_DEMO_MODE=true` in production. Email invitation endpoints return HTTP 503 when mail delivery settings are missing or delivery fails. No invitation token is returned in the API response.

## Migrations

The platform owner and onboarding schema is migration `0020_platform_owner_onboarding`. Apply migrations to the configured database before starting the new API build:

```bash
cd apps/api
alembic upgrade head
```

Existing institutions receive `onboarding_status=active` so the current ABC College setup is preserved. A newly approved institution is created inactive with `onboarding_status=awaiting_admin`. Public institutional signup and login remain unavailable until the first College Administrator has accepted the invitation.

## Password policy

Every newly set EDU_ONE password must contain at least 8 characters, including at least one uppercase letter, one lowercase letter, one number and one special character. Whitespace alone does not count as a special character. The backend enforces this rule for institutional signup, first College Admin invitation acceptance and owner bootstrap; the frontend shows the same requirements. Existing passwords can still be used to sign in until they are changed.

## One-time owner bootstrap

Set the following values only in a secure deployment shell or local secret manager. Do not paste the password into source control or a chat transcript.

```text
PLATFORM_BOOTSTRAP_CONFIRM=YES
PLATFORM_OWNER_EMAIL=k.bharath6474@gmail.com
PLATFORM_OWNER_NAME=Bharath
PLATFORM_OWNER_TITLE=Authorizer
PLATFORM_OWNER_PASSWORD=<choose-a-unique-password-meeting-the-8-character-complexity-policy>
```

Then run:

```bash
cd apps/api
python bootstrap_platform_owner.py
```

The script refuses to run without the explicit confirmation flag and refuses to create a second bootstrap owner. It hashes the password and never prints it. Remove the bootstrap environment variables immediately afterwards. Account recovery, email verification and MFA remain separate release gates; the initial bootstrap must be performed only by the trusted operator.

## College authorization lifecycle

1. A representative submits `POST /v1/platform/applications`.
2. The Platform Owner reviews applications in the owner console.
3. Approval requires an institution code and creates an inactive institution in `awaiting_admin`.
4. The Platform Owner invites the first administrator. EDU_ONE sends a single-use, 48-hour invitation email. The token is placed in the URL fragment, removed from the address bar after the page reads it, and sent to the API in a POST body rather than a URL query string.
5. The invitee creates a password through the invitation page.
6. EDU_ONE creates the institution-scoped `College Admin` user, activates the institution and records the onboarding event.
7. The College Administrator signs in through the ordinary institutional sign-in page using the generated institution code.

Every review, activation and invitation action is written to platform audit history. The Platform Owner does not automatically receive access to the institution's private student, staff, academic, financial, file or message records.

## API endpoints

- `POST /v1/platform/auth/login`
- `POST /v1/platform/auth/refresh`
- `POST /v1/platform/auth/logout`
- `GET /v1/platform/auth/me`
- `POST /v1/platform/applications` (public application form)
- `GET /v1/platform/applications` (Platform Owner only)
- `POST /v1/platform/applications/{id}/decision` (Platform Owner only)
- `GET /v1/platform/institutions` (Platform Owner only)
- `POST /v1/platform/institutions/{id}/status` (Platform Owner only)
- `POST /v1/platform/institutions/{id}/admin-invitations` (Platform Owner only)
- `POST /v1/platform/invitations/verify` with `{ "token": "..." }` in the request body
- `POST /v1/platform/invitations/accept`
- `GET /v1/platform/audit` (Platform Owner only)

## Important launch limitations

This foundation does not yet include MFA, verified college-document upload, automated official-domain verification, public application status tracking, subscription billing, legal agreements, formal support impersonation, email password reset or independent security testing. Do not represent the platform as ready for open public college onboarding until those controls and operational recovery procedures are completed.
