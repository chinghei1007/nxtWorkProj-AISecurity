# Sentinel AI Security Scanner

Sentinel is a private, multi-user code-security scanner. It validates that a submission resembles source code, sends accepted source to the selected AI provider for static analysis, and stores structured findings without retaining the full source.

## Stack

- Vite, React, TypeScript, Tailwind CSS, Zustand, and TanStack Query
- Fastify with HTTP-only database-backed sessions
- PostgreSQL and Prisma migrations
- Shared Zod contracts for frontend and API validation
- Groq/OpenAI-compatible shared model profiles and encrypted user-owned Gemini keys

## Local setup

Prerequisites: Node.js 22+, npm, and Docker.

1. Install dependencies:

   ~~~powershell
   npm install
   ~~~

2. Merge the values from .env.example into .env. Keep existing provider keys. Set a unique `POSTGRES_PASSWORD` and put the same URL-encoded password in `DATABASE_URL`. Set `SEED_ADMIN_USERNAME` and a unique `SEED_ADMIN_PASSWORD` of at least 12 characters. Generate a credential-encryption key with:

   ~~~powershell
   node -e "console.log(require('crypto').randomBytes(32).toString('base64'))"
   ~~~

3. Start PostgreSQL, apply the committed migration, and seed the administrator:

   ~~~powershell
   docker compose up -d postgres
   npm run db:migrate
   npm run db:seed
   ~~~

4. Start the API and web app:

   ~~~powershell
   npm run dev
   ~~~

Open [http://localhost:5173](http://localhost:5173). Sign in with the administrator credentials you configured. Sentinel requires a new 12-character password immediately after the first login. Seeding does not promote or reactivate an existing account.

The `.env` file is ignored by Git. PostgreSQL is published only on localhost. For an existing database volume, changing `POSTGRES_PASSWORD` does not change the database password; rotate the database role password separately and update `DATABASE_URL`.

## Model configuration

For one shared OpenAI-compatible model, set `SHARED_MODEL_ID`, `SHARED_MODEL_NAME`, and `SHARED_MODEL_BASE_URL` in `.env`, and set `SHARED_MODEL_API_KEY` there or in the server's secret environment. Restart the API after changing these values. If none is set, the legacy `GROQ_API_KEY` defaults continue to work. A newly configured model requires `SHARED_MODEL_API_KEY` so that a legacy Groq key is never sent to another provider. Never commit the key. See `.env.example` for a Cohere example.

For multiple shared profiles, use `MODEL_PROFILES_JSON`; it takes precedence over the single-model settings. Keys remain separate environment variables:

~~~json
[
  {
    "id": "groq-default",
    "label": "Groq · GPT OSS 120B",
    "provider": "groq",
    "model": "openai/gpt-oss-120b",
    "baseUrl": "https://api.groq.com/openai/v1",
    "apiKeyEnv": "GROQ_API_KEY",
    "requiredAccessTier": "LIMITED"
  }
]
~~~

Supported shared provider values are groq and openai-compatible. Profiles marked `FULL_DEMO` are locked for limited accounts; the default profile must remain available to `LIMITED` accounts. Personal Gemini keys always remain usable by their owner regardless of tier. Only administrators can change shared server configuration.

## API surface

All application endpoints use /api and return errors as:

~~~json
{
  "error": {
    "code": "NOT_CODE",
    "message": "Does not seem like code."
  }
}
~~~

- Authentication/account: /api/auth/login, /api/auth/logout, /api/auth/me, /api/account, /api/account/change-password
- Scans: /api/scans, /api/scans/:id, /api/scans/:id/export
- Models and credentials: /api/models, /api/model-preference, /api/credentials, /api/credentials/:id/models
- Administration: /api/admin/users, /api/admin/users/batch, /api/admin/users/batch-actions, /api/admin/users/:id, /api/admin/users/:id/reset-password

State-changing requests from browsers are origin-checked. The frontend authenticates through a secure HTTP-only cookie; no database or shared provider key is exposed to client code.

## Verification

~~~powershell
npm run typecheck
npm test
npm run build
~~~

Runtime verification uses the isolated security_scanner_verify database:

~~~powershell
$env:DATABASE_URL="postgresql://postgres:postgres@localhost:5432/security_scanner_verify?schema=public"
npm run verify:runtime
~~~

An optional real-provider smoke test uses the configured default shared profile and consumes one provider request:

~~~powershell
npm run verify:provider
~~~

## Security and data behavior

- Submitted source is capped at 50,000 characters, never executed, and excluded from request logs.
- Obvious prose is rejected before a provider request.
- Successful history records include a SHA-256 hash, a 160-character preview, model metadata, summary, rich remediation findings, and bounded affected snippets—not the full source.
- Findings include fixed-scale story-point estimates, safe Markdown instructions, and optional read-only replacement code. Legacy findings are normalized when read.
- The report viewer supports severity and effort filters, deterministic sorting, history expansion, and versioned JSON copy/download. Exports always contain the complete canonical fix queue, independent of UI filters.
- User queries are ownership-scoped. Administrator routes enforce roles and preserve at least one active administrator.
- Security roles (`ADMIN`/`USER`) are separate from model access (`FULL_DEMO`/`LIMITED`). New accounts default to limited access while migrated accounts retain full access.
- Optional account expiry blocks new logins but does not terminate an existing session. Manual disable revokes sessions immediately; re-enable does not clear expiry.
- Batch registration accepts up to 200 CSV rows, reports row-level failures, and returns generated temporary passwords only in the initial response.
- Session tokens are random, stored only as SHA-256 hashes, and rotated after password changes.
- Provider responses are schema-validated and receive at most one repair attempt.
