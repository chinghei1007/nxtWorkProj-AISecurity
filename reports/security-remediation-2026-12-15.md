# Security remediation and behavior comparison

Scope: local `master` checkout and the existing `codex/cloudflare-d1-24h` branch in the adjacent `nxtWorkProj-AISecurity-cloudflare-security` worktree. Changes are uncommitted and have not been deployed.

| Area | Before | After |
| --- | --- | --- |
| Master development database | Known password in Compose, port published on host interfaces. | Password must be provided through `POSTGRES_PASSWORD`; port binds to loopback. Existing PostgreSQL volumes do not automatically rotate their password. |
| Master administrator seed | Default credentials are supplied; an existing matching account is promoted/reactivated. | An explicit administrator username and non-default password of at least 12 characters are required; an existing non-admin is not promoted, and an existing admin is left unchanged. New admins must still change their temporary password. |
| Master account expiry | Existing valid sessions continue after account expiry, as documented. | Preserved: expiry remains a login deadline and manual disable revokes sessions. |
| Cloudflare scan retention | Page states source is discarded after inference, while previews and finding excerpts are stored and source is sent to a provider. | Page and README disclose provider transmission and retained excerpts. Storage, capabilities, report format, and 24-hour application access remain unchanged. |
| Cloudflare request size | Request JSON is read before validation and scan rate limiting. | API bodies over 512 KiB are rejected with HTTP 413 before JSON parsing; ordinary requests retain existing validation and rate limits. |

## Verification

- Inspected the current deployed scan page in Ego Lite. It displayed the earlier retention text. The real deployment showed a human-verification challenge; it was not bypassed and no deployed scan or change was made.
- Ran the modified Cloudflare application locally with a local D1 database and Cloudflare's documented test widget/test secret, using the supplied OpenAI-compatible model endpoint and a non-sensitive SQL injection example. After omitting the optional hostname expectation only in temporary local test configuration, the test scan completed and displayed a finding. The model reported a line number beyond the one-line sample, so model output still needs human verification.
- Cloudflare automated checks: 47 API tests passed, one live test skipped in the normal suite, and 8 web tests passed (`NODE_OPTIONS=--no-experimental-webstorage` for Node 25); workspace typecheck and Worker dry-run build passed. The added oversized-body test covers a request without a Content-Length header. The standalone live-provider test failed once on schema-invalid model output and passed on a second run; model response quality is variable.
- Master account-expiry tests passed (2). `npm audit --package-lock-only` reported zero vulnerabilities on both branches. Master build remains blocked by its previously observed ungenerated/mismatched Prisma client; Docker is not installed, so the Compose service and seed could not be exercised against a running PostgreSQL instance.
- The local test configuration and credentials were temporary; no production configuration or live deployment was changed.

## Remaining deployment actions

Check whether existing PostgreSQL or bootstrap credentials were ever exposed; restrict/rotate them as appropriate. A database role's existing password must be changed in PostgreSQL, not just in Compose or `.env`. Configure a unique admin seed password for new installations. Verify the intended Cloudflare deployment branch/commit and production Turnstile hostname, request limits, WAF, model-provider retention and budget controls before deploying. No code changes here revoke already issued credentials, rotate a database password, or modify a live deployment.
