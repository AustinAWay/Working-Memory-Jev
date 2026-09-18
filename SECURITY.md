# Security and privacy

Passage is a **single-user localhost application**. The supported launcher listens on `127.0.0.1:8765`. It is not a public multi-user service and has no user authentication, tenant isolation, or production access-control layer. Keep it bound to loopback; host-header checks are not a substitute for a network boundary or authentication.

## Credentials

- Use your own Jev/TypeSafe key in a private server-side env file or the server process environment.
- `.env.example` is a placeholder only. `.env` files, `*.env` files, private-key files, environments, and build artifacts are ignored by Git. Ignoring files does not protect secrets pasted into other files or files force-added to Git.
- Never put a key in frontend source, a `VITE_` variable, screenshots, issues, fixtures, logs, exports, or documentation. Vite variables can be included in browser assets.
- The server sends the key only to the fixed Jev endpoint in `backend/jev.py`. Redirects and environment proxy inheritance are disabled. The local API returns readiness and sanitized analysis data, not the credential.
- Do not dump the environment, request headers, or raw provider exceptions while debugging. If a key is exposed, revoke or rotate it with the provider; deleting it from a later commit does not remove earlier public copies.

## Data sent and stored

When Check runs, the server sends the passage, teaching goal, prior-knowledge notes, reading grade, presentation assumptions, and derived analysis context to TypeSafe for Jev inference. One analysis can involve many requests. Provider retention and processing are governed by the operator's agreement with TypeSafe; this repository makes no provider retention promise.

The application keeps passage and analysis state in memory and does not automatically write student records to a database. The normal launcher disables access logs; the application does not intentionally log request bodies or raw provider errors. Hosting wrappers, system diagnostics, and operator-added logging are outside that claim.

User-triggered downloads contain passage text, learner context, decisions, and review history. Treat exports as potentially sensitive and keep them outside the repository. Browser extensions, other local processes, crash dumps, clipboard tools, and filesystem backups may have their own access to local data. Do not submit identifiable student information when a synthetic or de-identified example will serve the task.

## Boundaries and safeguards

Only the built index and assets are served; the repository, docs, and private configuration are not static routes. Host/origin checks, response headers, input bounds, validated provider answers, concurrency limits, deadlines, and disconnect cancellation reduce accidental exposure and resource use. They do not guarantee protection from a compromised local machine or all malicious text inputs.

The app does not execute instructions found in passages as shell commands or grant the model tools. Nevertheless, hostile or misleading passage content can influence semantic choices. Validate the output as a teaching aid. Provider-reported confidence and a source-exact highlight do not establish that the semantic conclusion is correct.

## Reporting a vulnerability

Do not disclose keys, private passages, or an exploitable sensitive report in a public issue. Use GitHub's **Report a vulnerability** option on this repository's Security page if it is available. Otherwise, contact the owner through an available private contact on their GitHub profile. If no private channel is available, open a minimal issue requesting one without describing the vulnerability or including sensitive data.

Include affected versions, a synthetic reproduction, impact, and a proposed mitigation when possible. Response is best effort; no response-time or support guarantee is offered. The current main branch is the maintenance target; historical snapshots have no separate security-support commitment.

See [setup](docs/setup.md) for configuration precedence and [third-party notices](THIRD_PARTY_NOTICES.md) for dependency ownership.
