# Reporting

Use concise, evidence-first reporting. Findings must be actionable and reproducible from the code references.

## Severity

- Critical: unauthenticated or low-privilege path to remote code execution, full tenant/account compromise, broad secret exposure, supply-chain compromise, or direct production infrastructure compromise.
- High: reliable unauthorized access or modification of sensitive data, privilege escalation, authentication bypass, exploitable SSRF to sensitive networks, significant payment/account abuse, or reachable injection with serious impact.
- Medium: constrained data exposure or modification, security control bypass with prerequisites, stored/reflected XSS with meaningful impact, path/file issue with limited target scope, or dependency issue with plausible reachability.
- Low: hardening gap, limited information disclosure, weak defense-in-depth, missing security header, low-impact dependency, or issue requiring strong attacker position.
- Info: observation without a clear vulnerability, useful coverage note, or recommended follow-up.

## Confidence

- High: exact reachable path and failed guard are proven from code or a local test.
- Medium: code evidence strongly supports exploitability but runtime/config details are missing.
- Low: plausible issue needing more context, dynamic verification, or environment details.

## Required Finding Format

Use this shape unless the user asks for a different format:

```markdown
## Findings

1. [Severity] Title
   - Confidence: High/Medium/Low
   - Location: path/to/file:line
   - Attack path: attacker input -> missing/incorrect guard -> sink/state change
   - Impact: concrete security consequence
   - Evidence: brief code-based explanation with relevant references
   - Fix: specific remediation
   - Verification: test, command, or reasoning used; note gaps
```

Keep each finding focused on one root cause. Merge duplicate instances when they share the same fix, but list affected locations.

## No-Finding Reports

If no exploitable issue is found:

- Say "No exploitable vulnerabilities found in the reviewed scope."
- Summarize reviewed surfaces and high-risk flows.
- List commands or tests run.
- State residual risk and unreviewed areas.

Do not imply the whole product is secure unless the review actually covered it.

## Scanner Triage

For scanner output:

- Confirm whether the vulnerable function, package, or configuration is reachable.
- Separate true positives, false positives, not exploitable in this context, and needs follow-up.
- Include upgrade or code-change guidance.
- Do not report scanner findings as vulnerabilities without project-specific reachability or exposure evidence, except for clearly exposed secrets or critical misconfigurations.

## Secret Handling

Never include raw secrets, tokens, private keys, passwords, session values, or sensitive personal data in the report.

Report secret issues as:

```markdown
- Location: path/to/file:line
- Secret type: provider or generic credential pattern
- Identifier: variable/key name or redacted prefix/suffix only
- Impact: where the credential appears usable
- Fix: revoke/rotate, remove from history if needed, move to secret manager, add detection
```

## Fix Guidance

Prefer fixes that remove the vulnerability class:

- Centralize authorization checks or enforce policy at the data-access layer.
- Parameterize queries and use safe APIs instead of escaping by hand.
- Enforce allowlists after canonicalization for URLs, paths, and protocols.
- Bind state-changing operations to server-side identity and tenant context.
- Add negative tests for unauthorized actors and malformed input.
- Rotate exposed secrets and audit downstream use.

Avoid vague advice such as "sanitize input" unless paired with the exact safe API or invariant.
