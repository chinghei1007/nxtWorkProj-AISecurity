# Initial security review — 15 December 2026

## Scope and limitations

Reviewed the tracked application code and configuration in `master` at `49747d2077f80e39f0ec79d380c93a0a3d96ec71` and `origin/codex/cloudflare-d1-24h` at `24dbf1881ef2bd5e3b51ae51d5a3da0269e90f6d`. These are locally available refs, not a claim about the commit currently deployed. The Cloudflare ref was inspected in a temporary archive. No production system, live endpoint, real credential, cloud account, historical Git commits, or database was accessed. This is a broad initial source review, not a penetration test or proof that every line and configuration is secure. Local untracked skill archives and third-party dependencies were not individually audited.

Assets include user accounts and privileges, submitted source and scan results, model API credentials and paid inference capacity. On master the main boundaries are anonymous-to-authenticated and user-to-admin; on the Worker branch they are anonymous-to-rate-limited inference and access-code holder-to-report/management-token holder.

## Findings

### 1. High — PostgreSQL is published on host interfaces with a known password

- **Branch:** both contain the same Compose file; it is used by the documented master local setup and described as unused on the Cloudflare branch.
- **Confidence:** high for repository configuration; actual network reachability and use require verification.
- **Evidence:** [docker-compose.yml](../docker-compose.yml#L5) configures a publicly known PostgreSQL superuser password and [publishes port 5432 without a host IP](../docker-compose.yml#L9). [Docker's port publishing documentation](https://docs.docker.com/engine/network/port-publishing/) states that publishing without a loopback address makes a port available on host interfaces, subject to network controls.
- **Attack path:** if this Compose service is running with the defaults and an attacker can reach the host port, the attacker can authenticate directly to PostgreSQL and bypass all application authorization. Depending on stored data, they can read or modify account data, scan results, and encrypted credentials; the database role is highly privileged.
- **Fix:** bind the development port to `127.0.0.1:5432:5432` or remove the published port when unneeded, require a unique password through an environment variable, and use a least-privileged application role. Verify host firewall and network reachability; change credentials on any existing database, since changing Compose environment variables alone does not rotate credentials in an initialized volume. Inspect for unexpected access if the defaults were exposed.
- **Verification:** static review of both commits and Docker's published-port behavior; no network connection to any running database was attempted.

### 2. High — predictable bootstrap administrator credentials

- **Branch:** master.
- **Confidence:** high for the code path; deployment use of the defaults is unknown.
- **Evidence:** [`apps/api/prisma/seed.ts` lines 19–36](../apps/api/prisma/seed.ts#L19) supplies a fixed username and password if seed environment variables are absent; `.env.example` also supplies those defaults. The seed creates an administrator requiring a password change; login verifies the password before enforcing that step, and the password-change route accepts the current password. An attacker who logs in first can therefore replace the password and acquire a ready administrator session.
- **Attack path:** a public deployment seeded with the defaults and not yet secured is reachable at the login endpoint → attacker supplies the known bootstrap credentials → sets a new password → accesses admin routes. Additionally, rerunning the seed promotes an existing matching username to admin and reactivates it ([seed.ts](../apps/api/prisma/seed.ts#L40)).
- **Fix:** require an explicitly provided, high-entropy bootstrap secret or generate a one-time credential outside source control, fail closed when missing, and avoid silently promoting existing users. Check existing installations for the default account and rotate/disable it and revoke sessions if it was used. Do not assume changing the source changes existing database credentials.
- **Verification:** traced seeding, login, password-change, and admin guards. No real credentials or deployment were tested.

### 3. Medium — source-retention message does not describe stored excerpts

- **Branch:** Cloudflare; master also stores previews and evidence, though its README documents these.
- **Confidence:** high.
- **Evidence:** the Cloudflare [scan page at the audited commit](https://github.com/chinghei1007/nxtWorkProj-AISecurity/blob/24dbf1881ef2bd5e3b51ae51d5a3da0269e90f6d/apps/web/src/pages/ScanPage.tsx#L89) says source is discarded after inference. The [scan endpoint](https://github.com/chinghei1007/nxtWorkProj-AISecurity/blob/24dbf1881ef2bd5e3b51ae51d5a3da0269e90f6d/apps/api/src/app.ts#L147) saves a 160-character source preview and finding evidence containing source excerpts, and the [evidence builder](https://github.com/chinghei1007/nxtWorkProj-AISecurity/blob/24dbf1881ef2bd5e3b51ae51d5a3da0269e90f6d/apps/api/src/lib/findings.ts#L64) extracts those excerpts. Short input or enough overlapping snippets can retain substantial or even all submitted source. Source is also sent to the selected external model provider; its retention is outside this review.
- **Impact:** users may submit secrets or proprietary code believing no source remains on the server. Access-code holders, database operators and any relevant backups may see stored excerpts. The documented app access window is 24 hours; D1 backup retention and provider policies are separate.
- **Fix:** explicitly disclose previews, evidence snippets, provider transmission, browser-local copies, expiry and backup retention before submission. If discard is the actual intended privacy guarantee, remove source-derived previews/snippets from all persisted fields and exports, and add tests covering small source files and snippet reconstruction. Consider secret detection/redaction before outbound transmission and persistence.
- **Verification:** traced source from request to provider and database. No live data inspected.

### 4. Medium — expiry does not terminate already-issued sessions (documented policy)

- **Branch:** master.
- **Confidence:** high for behavior; security impact depends on the intended expiry policy.
- **Evidence:** [login checks account expiry](../apps/api/src/routes/auth.ts#L31), but [`authenticate`](../apps/api/src/plugins/auth.ts#L14) checks session expiration and account status without checking the user's `expiresAt`. The [existing test](../apps/api/src/routes/auth.expiry.test.ts#L51) explicitly verifies that an unexpired session continues after account expiry, and [README](../README.md#L119) documents this policy. Session TTL defaults to seven days.
- **Impact:** a user who logs in before the account deadline can continue using protected scans and, if an admin, admin functions until session expiration or manual disable. This is a security gap if operators interpret expiry as an immediate access cutoff; it is not a contradiction of the current documented behavior.
- **Fix:** decide whether expiry is a login deadline or a hard access deadline. For a hard deadline, enforce `user.expiresAt` on every authenticated request and invalidate sessions when expiry is set or crossed. Add tests for expiry while logged in, immediate admin updates, and both ordinary and admin routes. If preserving the current policy, clearly display the continued-access window to administrators.
- **Verification:** existing focused expiry test passed; traced `requireReady` and `requireAdmin` through the same authentication function.

## Investigation items (not confirmed vulnerabilities)

- **Cloudflare request body exhaustion:** the Worker parses JSON before schema length checks and, for scans and model tests, before application rate limiting ([app.ts](https://github.com/chinghei1007/nxtWorkProj-AISecurity/blob/24dbf1881ef2bd5e3b51ae51d5a3da0269e90f6d/apps/api/src/app.ts#L46)). Field limits do not themselves limit the number of bytes read. Assess Cloudflare's effective request limits, memory/CPU behavior and any WAF protections in the deployed plan; enforce a byte limit and rate limit before parsing if needed. Exploitability and availability impact were not measured.
- **Anonymous shared quota:** a verified visitor can consume the shared daily pool; the code uses per-IP limits, Turnstile and a D1 atomic daily cap. Review whether this provides enough availability and spending protection for the expected threat model, and set provider-side budget alerts/limits. A malicious but valid user may still consume the allowed pool.
- **Turnstile binding:** hostname checking is optional and action checking permits an absent action. Verify the production secret, sitekey domain restrictions and `TURNSTILE_EXPECTED_HOSTNAME`; tighten checks if separate sitekeys or actions are used. No cross-site bypass was demonstrated.
- **Browser storage:** Cloudflare keeps report capabilities in IndexedDB and a personal Gemini key in sessionStorage. Same-origin scripts and people with access to that browser profile may access them. Treat as a threat-model and shared-device consideration; no XSS was demonstrated.

## Controls observed

Master uses random hashed session tokens, HttpOnly/SameSite cookies, Argon2id passwords, role-gated admin routes, ownership-scoped scan and credential reads, and AES-256-GCM for stored API keys. The Worker uses hashed random access and management capabilities, parameterized D1 statements, report expiration checks, Turnstile validation, per-IP limits, and an atomic shared quota. Both branches validate provider output, and the Markdown renderer skips HTML and suppresses images. These observations are not a guarantee that the controls cover every attack path.

## Checks performed

- Inventory and code review of both branch entrypoints, routes, authorization, scan storage, provider calls, frontend rendering, database configuration, and deployment configuration.
- `npm audit` on master and `npm audit --package-lock-only` on the isolated Cloudflare archive: **0 known vulnerabilities** in each registry response at review time. This does not establish absence of vulnerable or malicious code, or prove the live deployment uses either lockfile.
- Master focused expiry test: 2 passed. Full `npm test`: 74 passed and 4 failed; two failing admin batch cases were each run twice because generated `dist` tests were also discovered. The web suite did not run after the API failure. The checkout currently has an unresolved Prisma generated-client/build issue from earlier dependency work; no conclusion about the cause of the admin failures was established here.
- Cloudflare: installed dependencies in the temporary archive with lifecycle scripts disabled, built contracts, and ran tests. API: 46 passed, 1 live-provider test skipped. Web: 8 passed with `NODE_OPTIONS=--no-experimental-webstorage`; without that Node 25 setting, three tests failed on the test environment's `localStorage` implementation. No live provider call was made.

## Suggested order

1. Confirm whether the Compose database or default seeded administrator are actually deployed/exposed. Restrict access and rotate credentials where applicable.
2. Correct the source-retention disclosure or change storage behavior, and confirm provider and backup retention.
3. Decide the intended account-expiry policy and enforce it consistently if expiry must end access immediately.
4. Verify Worker request-size, rate limits, hostname binding, WAF, quotas and deployed revision; then conduct focused negative authorization and abuse tests.
