# Deep Review Method

Use this method for whole-repo audits, PR security reviews, and investigations where a scanner cannot prove the issue.

## 1. Repository Reconnaissance

Create a map before forming conclusions.

- List languages, frameworks, package managers, build systems, deployment targets, generated-code directories, and test directories.
- Identify entrypoints: web routes, API handlers, controllers, RPC methods, GraphQL resolvers, CLI commands, scheduled jobs, queue consumers, webhooks, browser extension handlers, desktop/mobile IPC, plugins, and file parsers.
- Identify security-critical modules: authentication, authorization, session/token handling, identity federation, tenant selection, rate limits, audit logging, secrets, cryptography, payments, admin operations, permissions, and account recovery.
- Identify state stores and external systems: relational databases, NoSQL stores, caches, queues, object storage, search indexes, SaaS APIs, cloud metadata, mail/SMS providers, and payment processors.
- Identify configuration surfaces: environment variables, feature flags, deployment manifests, Dockerfiles, Kubernetes, Terraform, CI workflows, reverse proxy config, CORS/CSP, auth middleware registration, and debug flags.

Useful starting commands:

```bash
rg --files
rg -n "auth|session|token|tenant|org|role|permission|admin|owner|csrf|cors|redirect|upload|webhook|callback|secret|password|encrypt|decrypt|sign|verify|eval|exec|spawn|deserialize|pickle|yaml|template|query|where|raw|fetch|request|http|url|path|file" .
```

Prefer narrower searches once the framework is known.

## 2. Threat Model

Write a compact model in working notes.

- Assets: secrets, user data, tenant data, money movement, admin capability, code execution, infrastructure access, model/data integrity, audit trail integrity, availability.
- Actors: anonymous users, authenticated users, users in another tenant/org, low-privilege staff, admins, service accounts, webhook senders, compromised dependencies, malicious files, malicious network endpoints.
- Trust boundaries: internet to server, browser to API, tenant to tenant, user to admin, worker to database, webhook provider to app, app to cloud metadata, CI to production, plugin to host app.
- Sensitive operations: create/update/delete, exports, imports, impersonation, billing, invite/role changes, token creation, password reset, API key management, deployment, file read/write, network egress, shell execution.

Use the model to prioritize review paths, not as a substitute for code reading.

## 3. Source-To-Sink Tracing

For each high-risk flow, record:

1. Source: where untrusted data enters.
2. Transformation: parsing, decoding, normalization, canonicalization, object mapping, defaulting, or merging.
3. Guard: authentication, authorization, schema validation, allowlist, escaping, parameterization, rate limit, CSRF check, signature check, tenant constraint, or state invariant.
4. Sink: database, shell, template, file path, network request, redirect, deserializer, crypto operation, log, cache, queue, model prompt/tool call, or privileged state change.
5. Impact: what the attacker can read, modify, execute, forge, deny, or bypass.

Trace both directions:

- Forward from untrusted sources to sinks.
- Backward from sensitive sinks to all callers.
- Backward from privileged actions to the identity and authorization checks that gate them.

Do not trust naming. Inspect wrappers such as `sanitize`, `authorize`, `safeQuery`, `trustedUrl`, `escape`, `verify`, `isAdmin`, `tenantScope`, and middleware registration.

## 4. Pull Request Review Method

For PRs and patches:

- Review changed files first, then inspect nearby unchanged code that supplies identity, validation, persistence, and sinks.
- Check whether a changed API is reachable from existing routes, jobs, CLI commands, or external callbacks.
- Check whether new fields, migrations, defaults, or indexes weaken previous invariants.
- Check whether new config is applied in every environment.
- Check tests for security-relevant negative cases; missing negative tests are evidence of residual risk but not a vulnerability by themselves.
- Compare old and new behavior when the patch changes auth, parsing, serialization, networking, or dependency versions.

## 5. Business Logic And Invariants

Security bugs often hide outside obvious sinks. Identify invariants and all mutation paths.

- Ownership: a user can only access objects they own or are explicitly granted.
- Tenant isolation: every query and cache key includes tenant scope, including async jobs and exports.
- Role hierarchy: lower roles cannot grant themselves or peers higher privilege.
- State machine: invalid transitions are rejected, including retries and replayed webhooks.
- Monetary logic: prices, credits, refunds, coupon use, and invoice IDs are server-controlled.
- Quotas and rate limits: enforcement is server-side and cannot be bypassed through alternate endpoints.
- Idempotency: repeated requests, retries, and concurrent requests cannot double-spend, double-delete, or reuse one-time tokens.

## 6. Verification Strategy

Use the cheapest reliable proof.

- Static proof: show exact code path and missing/incorrect guard.
- Unit or integration proof: add or run a focused test that demonstrates unauthorized access or unsafe behavior.
- Local manual proof: run the app locally against a fixture or test database only when safe.
- Tool proof: use scanner output as corroboration only after reading the relevant code.

If verification is unsafe, unavailable, or too expensive, report the issue with lower confidence and explain the missing step.

## 7. Final Coverage Check

Before finalizing, revisit:

- Generated or convention-based routes not found by plain text search.
- Middleware order and route exclusions.
- Environment-specific config and debug behavior.
- Background jobs and webhooks that bypass interactive checks.
- Cache keys, object storage keys, and search indexes that may omit tenant or authorization context.
- Logging, telemetry, and error messages that may leak secrets or PII.
- Test-only or development endpoints compiled into production.
