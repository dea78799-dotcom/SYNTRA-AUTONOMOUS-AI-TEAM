# SYNTRA AUTONOMOUS AI TEAM

**Version:** 0.9.3-rc.2 (final security and compatibility verification; free rules default; optional Gemini adapter)  
**Provider mode:** Deterministic free rules; no AI API key required  
**Language:** Python 3.11–3.13 (CI compatibility matrix)

SYNTRA Autonomous AI Team is a supervised workflow prototype with one CEO coordinator and nine specialist roles: Research, Developer, Frontend, Backend, Database, Security, QA & Code Review, DevOps, and Business.

## Free mode and actual limitations

The default \`free_rules\` mode does not call ChatGPT, OpenAI, Gemini, or any paid AI service. The roles are software-defined rule/checklist modules, not nine independent AI models. The v0.4.0 orchestrator uses explicit keyword rules to route work and construct a dependency-ordered plan. It does not autonomously understand arbitrary requests as a language model would.

No bank account, payment card, VPS, or API key is required.

## v0.5.0 shared memory

All ten roles (CEO + nine specialists) use one SQLite-backed memory store. There are not ten separate memory databases.

- **Shared notes:** durable project facts that every role can read.
- **24-hour working memory:** activity summaries stay in the active window for 24 hours.
- **Long-term archive:** expired activity summaries move into a separate archive table; their original concise summary and timestamp are retained.
- **Summary size:** each activity is stored as 2–5 non-empty lines, with a 2,000-character maximum.
- **Automatic archiving:** a background maintenance task checks every 60 seconds; memory reads also archive expired items. An event may therefore move up to about one minute after its exact expiry.
- **Automatic activity capture:** successful planning, team-run, orchestration, public repository scan, and patch-proposal requests are recorded.
- **Storage:** SQLite file at \`data/syntra_memory.sqlite3\` by default. Set \`SYNTRA_MEMORY_DB\` to choose another path.
- **Privacy:** do not store passwords, API keys, authentication tokens, payment details, or sensitive personal information in shared notes or activity summaries.

The memory is local to the running application. A deployment platform must provide persistent disk/storage to preserve it across redeployments or instance replacement. GitHub Actions does not upload this database. This feature does not automatically import the user's entire ChatGPT conversation history; it records application activities and notes submitted to this service.

### Memory API

- \`GET /api/memory/context/{agent}\` — shared notes and recent 24-hour activity for \`ceo\` or a specialist role.
- \`GET /api/memory/status\` — counts and retention configuration.
- \`GET /api/memory/archive?limit=100\` — archived activity summaries.
- \`POST /api/memory/shared\` — add a durable shared project note.
- \`POST /api/memory/events\` — add an activity summary; exactly 2–5 non-empty lines are required.

Example shared note:

\`\`\`json
{
  "note": "Project uses Python and FastAPI.\\nKeep the prototype free and review-only.",
  "created_by": "human"
}
\`\`\`

Example activity event:

\`\`\`json
{
  "category": "development",
  "summary": "Added shared memory storage.\\nVerified 24-hour archive behavior.",
  "created_by": "developer"
}
\`\`\`

## v0.4.0 task orchestration

- \`POST /api/orchestrate\` accepts a goal and optional repository label.
- Task Router selects relevant specialist roles using documented keyword rules.
- Dependency Manager orders tasks and validates that each dependency appears earlier in the plan.
- Each task starts as \`pending\` and is marked \`requires_human_approval: true\`.
- The response includes a safety summary and risk notes.
- The endpoint does not read GitHub, execute tasks, write files, or persist task progress. Task status is a plan snapshot, not a live tracker.

## v0.3.0 patch proposal workflow

- \`POST /api/proposals/{owner}/{repository}\` scans a public repository and returns allowlisted patch previews.
- The first supported proposal is a generic \`.gitignore\` when one is missing.
- Proposals are unified diffs with \`proposed_not_applied\` status.
- Patches are not applied and no branches or pull requests are created.

## v0.2.0 repository scanner

- Read-only scan of public GitHub repository metadata and tree.
- Detects missing README, .gitignore, LICENSE, CI workflow, and conventional tests.
- Flags potentially sensitive filenames without opening or printing their contents.
- Does not support private repositories or inspect file contents.
- GitHub API rate limits may apply.

## API endpoints

- \`GET /health\` — service health and version.
- \`GET /api/team\` — list specialist roles.
- \`POST /api/plan\` — create the original nine-role template plan.
- \`POST /api/run\` — generate role-specific checklists.
- \`POST /api/orchestrate\` — create a routed, dependency-ordered plan only.
- \`GET /api/memory/context/{agent}\` — read the shared memory.
- \`GET /api/memory/status\` — memory counts.
- \`GET /api/memory/archive\` — archived activity.
- \`POST /api/memory/shared\` — add a durable shared note.
- \`POST /api/memory/events\` — add a concise 24-hour activity.
- \`GET /api/scan/{owner}/{repository}\` — read-only public repository scan.
- \`POST /api/proposals/{owner}/{repository}\` — review-only patch previews.

## Run locally

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install dependencies:

   \`\`\`bash
   pip install -r requirements.txt
   \`\`\`

4. Start the API:

   \`\`\`bash
   uvicorn syntra_team.main:app --app-dir src --reload
   \`\`\`

5. Open \`http://127.0.0.1:8000/docs\`.

## Run tests

\`\`\`bash
PYTHONPATH=src pytest -q
\`\`\`

## Safety boundaries

The system does not automatically edit target repositories, create pull requests, merge code, execute generated code, deploy services, make purchases, or move money. GitHub Actions uses \`contents: read\`. Human review is required before any repository or external action.

The scanner is not a full security audit and cannot guarantee that a repository is safe. No revenue or fully autonomous operation is guaranteed. Any future business activity must be lawful, transparent, and supervised by a parent or guardian.

## Roadmap

- v0.1.0 — free role-based workflow prototype.
- v0.2.0 — read-only public GitHub scanner.
- v0.3.0 — allowlisted patch previews.
- v0.4.0 — deterministic task routing and dependency ordering.
- v0.5.0 — shared SQLite memory and 24-hour activity archive.


## v0.6.0 persistent task tracking and controlled knowledge

- **Persistent task board:** `POST /api/tasks/plans` creates a dependency-ordered plan and stores it in the same SQLite database. `GET /api/tasks` lists tasks; `GET /api/tasks/plans/{plan_id}` reads a plan; `PATCH /api/tasks/{task_id}` updates a task status.
- **Authenticated status changes:** every status update requires a valid server-side Bearer token; the audit actor is assigned by the server as `shared_bearer_token` because this release uses one shared credential, not individual user identities. Allowed states are `pending`, `in_progress`, `blocked`, `completed`, and `cancelled`. Terminal tasks cannot be reopened, and a task cannot be completed until all dependencies are completed.
- **Controlled shared knowledge:** `POST /api/memory/proposals` submits a knowledge proposal. It remains invisible to agents until a human approves it with `PATCH /api/memory/proposals/{proposal_id}`. Rejected proposals never enter shared memory.
- **Review queue:** `GET /api/memory/proposals` lists pending or reviewed proposals. The approval decision and authenticated token-holder audit label are retained.
- **Persistence:** task plans, task states, status history, knowledge proposals, and approved notes share the configured SQLite database. Use persistent disk when deploying.
- **Safety:** creating a plan does not execute tasks, change GitHub repositories, run generated code, create PRs, or deploy anything. API mutations require a valid server-side Bearer token. Reviewer identity is derived from the authenticated token holder rather than accepted from request JSON.

New endpoints:
- `POST /api/tasks/plans`
- `GET /api/tasks/plans/{plan_id}`
- `GET /api/tasks?status=pending&limit=100`
- `PATCH /api/tasks/{task_id}` with `{"status":"in_progress"}`
- `POST /api/memory/proposals`
- `GET /api/memory/proposals?status=pending`
- `PATCH /api/memory/proposals/{proposal_id}` with `{"decision":"approved","decision_note":"Reviewed"}`

Roadmap update:
- v0.6.0 — persistent task board, dependency-aware status transitions, and human-reviewed shared knowledge.


## v0.7.0 optional Gemini provider adapter

- **Default remains free:** `SYNTRA_AI_MODE=free_rules` makes no external AI calls and needs no API key.
- **Optional Gemini adapter:** uses Google's documented OpenAI-compatible chat completions endpoint. The provider URL is fixed in code; callers cannot submit a custom URL.
- **Nine specialist calls:** one sequential request per specialist, maximum nine calls per team run. There are no automatic retries, tools, function calls, repository writes, code execution, or deployment actions.
- **Output cap:** default maximum 512 output tokens per specialist. Timeout is 20 seconds by default and is bounded to 1–60 seconds.
- **Secret handling:** configure `SYNTRA_GEMINI_API_KEY` only as a server-side environment secret. The API never returns the key or provider response body in error messages. Never commit keys or paste them into chat.
- **Explicit opt-in:** set `SYNTRA_AI_MODE=gemini` only after an authorized adult has reviewed the provider's age requirements, terms, privacy, quotas, and any possible charges. This repository does not enable or test a live paid account.
- **No live key used for CI:** provider tests use mocked HTTP responses only.

Environment variables:
- `SYNTRA_AI_MODE=free_rules` (default) or `gemini`.
- `SYNTRA_GEMINI_API_KEY` (optional secret; never store in Git).
- `SYNTRA_GEMINI_MODEL=gemini-3.8-flash` (model availability can change).
- `SYNTRA_GEMINI_TIMEOUT_SECONDS=20`.
- `SYNTRA_GEMINI_MAX_OUTPUT_TOKENS=512`.

New endpoint:
- `GET /api/ai/status` — reports provider mode and whether it is configured, without exposing secrets.

Google's official compatibility documentation: https://ai.google.dev/gemini-api/docs/openai

**Important:** A configured API key can consume provider quota and may incur charges depending on account and current terms. The code does not claim that all Gemini usage is free. For this project, keep `free_rules` enabled unless a parent/guardian approves any provider account and cost implications.


## v0.8.0 read-only Agent Dashboard

- Open `/dashboard` in the running application for a responsive, phone-friendly overview of the CEO coordinator and nine specialist roles.
- The dashboard reads the existing team, AI status, persistent task board, shared memory status, and recent activity APIs.
- The dashboard does not expose task status mutation, knowledge approval, repository write, code execution, or deployment controls.
- Specialist reports are returned by `POST /api/run` but are not yet stored as a separate report history; the dashboard labels this limitation rather than inventing report records.
- The default `free_rules` mode remains unchanged. The dashboard does not enable Gemini or configure API keys.
- Dashboard data endpoints are read-only. Dashboard API requests require the server-side Bearer token; the token is held only in page memory and is not written to browser storage.


## v0.8.1 API security hardening

- Sensitive planning, task-board, shared-memory, scan, and proposal APIs require an HTTP Bearer token.
- Configure `SYNTRA_API_TOKEN` as a server-side environment secret. If it is missing, protected APIs fail closed with HTTP 503; missing or invalid credentials receive HTTP 401.
- The dashboard asks for the token when opened and sends it in the Authorization header. Do not save the token in source code, browser storage, Git, screenshots, or chat.
- `GET /health` remains public and reports only basic service health. `GET /api/team`, `GET /api/ai/status`, and all task/memory/scan/proposal APIs require the server-side Bearer token.
- Task status and knowledge-review audit identities are derived server-side as `shared_bearer_token`; caller-supplied `approved_by` or `reviewed_by` values are ignored. A valid token authorizes operator actions but does not provide individual user accounts or non-repudiation.
- Use HTTPS in any hosted deployment. Token authentication is a basic shared-secret gate, not user accounts, role-based access control, or protection against a compromised device.
- For a minor's project, an adult should configure and manage the server secret and review hosting/provider terms before public deployment.


## v0.8.2 security and reliability audit

- Added baseline response headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and a restrictive `Permissions-Policy`.
- API and dashboard responses use `Cache-Control: no-store` to reduce unintended browser/proxy caching of sensitive responses and dashboard sessions.
- Automated tests inspect every registered `/api/*` route and require the bearer-token dependency, reject invalid bearer tokens, and verify security headers.
- `/health` remains intentionally public and returns only basic status, version, and mode. `/dashboard` serves static UI only; data requests still require authentication.
- Content Security Policy is not enabled yet because the current dashboard uses inline JavaScript and CSS. Add a nonce/hash-based policy as part of a dashboard asset refactor rather than breaking the UI with an unsafe policy.
- Rate limiting, per-user accounts/roles, request-body size limits, deployment-level HTTPS/HSTS, and automated dependency vulnerability scanning are not implemented by this audit. Do not expose a public production deployment until these operational controls are addressed.
- No production deployment or live provider calls were performed.


## v0.8.3 reliability and abuse protection

- API endpoints are rate-limited to 60 requests per minute per observed client IP, with HTTP 429 and `Retry-After` when exceeded. The in-process limiter has bounded key storage; it is not a distributed limiter and resets when the process restarts.
- API `POST`, `PUT`, and `PATCH` requests must include `Content-Length`; bodies larger than 1 MiB are rejected with HTTP 413, and missing lengths receive HTTP 411. Configure an additional request-body limit at the reverse proxy/hosting layer.
- SQLite connections explicitly set a 10-second busy timeout to handle short concurrent write contention more predictably.
- SQLite operational failures return a generic HTTP 503 response and a short `Retry-After`; internal database details are not returned to clients.
- Rate limiting uses the direct ASGI client address and deliberately ignores caller-supplied forwarding headers. When deployed behind a reverse proxy, configure trusted client-IP handling and edge rate limits at the proxy/platform; otherwise multiple users may share the proxy's address.
- The in-memory limiter is per application process. Multi-worker or multi-instance deployments need a shared rate-limit backend or gateway-level enforcement.
- No database migration, live provider request, repository write, or deployment was performed.


## v0.8.4 dependency audit and code quality

- GitHub Actions compiles the Python source with `compileall` before tests.
- Ruff runs focused correctness checks (`E4,E9,F`) against `src` and `tests`; this avoids broad formatting changes.
- `pip-audit` checks the resolved dependencies from `requirements.txt` against its vulnerability database. A finding fails CI and must be reviewed before release.
- The dependency manifest retains bounded compatible version ranges; CI audits the actual resolved versions on each run. This is not a lockfile or a guarantee against every supply-chain risk.
- The workflow uses read-only repository permissions and does not deploy, publish packages, or call an AI provider.
- A clean audit applies only to the dependency versions resolved at the time of that CI run. Re-run the workflow as dependencies and vulnerability data change.


## v0.8.5 integration and security regression tests

- Adds end-to-end API coverage for task-plan creation, dependency-gated completion, and authenticated task audit attribution.
- Verifies knowledge proposals remain hidden from shared agent context until approval, and cannot be reviewed twice.
- Verifies protected API routes fail closed when the server token is unset and reject invalid bearer tokens.
- Verifies security headers and no-store behavior are present on authentication failures.
- These are automated regression tests; they do not constitute a penetration test or prove production deployment security.


## v0.8.6 production readiness and compatibility

- Replaces the deprecated Starlette TestClient dependency on plain `httpx` with `httpx2`; the Gemini adapter and mocked provider tests use the same maintained client interface.
- Updates GitHub Actions checkout and Python setup actions to Node.js 24-compatible major versions.
- Reworks API abuse protection as pure ASGI middleware. It validates a single decimal `Content-Length`, rejects missing or malformed values, and counts the actual streamed body bytes before the route is allowed to process a request.
- A request that exceeds 1 MiB is rejected with HTTP 413 even if its declared length is smaller. The middleware checks each incoming chunk against the remaining capacity before appending it, so its accumulated body buffer never exceeds 1 MiB.
- Rate limiting remains 60 requests per minute per directly observed client IP. Forwarded headers are not trusted by the application. Multi-worker deployments still require gateway-level or shared rate limiting.
- **Deployment checklist:** terminate TLS at the hosting platform or reverse proxy; redirect HTTP to HTTPS; configure HSTS at that trusted TLS edge after HTTPS is verified; configure trusted proxy/client-IP handling and edge rate limits; set `SYNTRA_API_TOKEN` as a server-side secret; and use persistent storage for SQLite.
- The application deliberately does not emit HSTS itself because local development may run over plain HTTP and TLS termination belongs to the deployment edge. No public deployment, HTTPS endpoint, proxy configuration, or production HSTS policy was tested by this CI run.
- This release improves request-size enforcement and deployment guidance; it is not a penetration test or a production security certification.


## v0.8.7 deployment configuration and operational testing

- Adds a bounded-buffer regression test for a single oversized ASGI body chunk. The middleware checks the incoming chunk size against remaining capacity before appending, so it never stores more than 1 MiB in its accumulated request buffer.
- Confirms that .env.example contains placeholders and safe defaults only: deterministic free_rules, blank API token and Gemini key, and the default SQLite path. Never commit a populated .env.
- SYNTRA_API_TOKEN must be configured as a server-side secret before protected APIs can be used. The application intentionally fails closed with HTTP 503 when it is unset.
- SYNTRA_MEMORY_DB selects the SQLite file path. The parent directory is created automatically. Hosted deployments must mount a persistent writable volume at that path; ephemeral container storage does not survive replacement or redeployment.
- SQLite persistence is covered by tests that reopen the database through a new store instance. This verifies file-backed persistence in CI, not the durability or backup policy of any hosting provider.
- Operational deployment checklist: configure the server secret, mount persistent storage, terminate TLS at the trusted platform/proxy, redirect HTTP to HTTPS, enable HSTS only at the verified TLS edge, and configure trusted proxy IP handling plus edge rate limits.
- The in-process rate limiter remains per worker and resets on restart. Do not treat it as distributed protection; use hosting gateway controls for multi-worker or multi-instance deployments.
- No production host, public endpoint, TLS certificate, reverse proxy, backup/restore procedure, or HSTS policy is configured or tested by this release. These remain manual deployment acceptance checks.

## v0.8.8 SQLite backup, restore, and data integrity

- Adds reusable SQLite backup and restore helpers using SQLite's online backup API, so a backup is a consistent database snapshot rather than a raw file copy.
- Verifies each source and generated database with `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.
- Publishes backups and restores through a temporary file in the destination directory followed by an atomic replace.
- Existing backup and restore destinations are never overwritten unless the caller explicitly passes `overwrite=True`.
- Invalid or unreadable backups are rejected before the destination database is changed.
- The backup includes all tables in the configured SQLite database, including shared memory, task tracking, task status history, and knowledge proposals.
- These are library helpers; this release does not add an automatic schedule, upload backups to a cloud service, or retain off-device copies. Operators must store backups separately from the live database and test recovery procedures.
- Restore must be performed while the application is stopped and no process is actively using the destination database. Keep an independent copy of the current database before an intentional overwrite.
- CI tests validate snapshots, multi-table contents, restore, overwrite protection, and corrupted-backup rejection. They do not prove recovery from a failed physical disk or hosting-provider outage.

## v0.8.9 scheduled backups and recovery checks

- Optional in-process scheduler uses the same SQLite file configured by `SYNTRA_MEMORY_DB`, so the shared memory and task/knowledge tables are included in each snapshot.
- The scheduler is **disabled by default**. Enable it with `SYNTRA_BACKUP_INTERVAL_SECONDS` set to at least `60`. Example: `86400` runs once per day after application startup.
- `SYNTRA_BACKUP_DIR` selects the backup directory (default: `data/backups`). `SYNTRA_BACKUP_RETENTION_COUNT` controls how many managed snapshots are retained (default: `7`, valid range: 1–365).
- Backups use SQLite's online backup API, are integrity-checked before publication, and are written atomically. Retention deletes only files matching the managed `syntra-*.sqlite3` naming pattern.
- A failed scheduled backup is logged and the scheduler continues trying at the next interval. This is a best-effort in-process schedule, not a durable external scheduler; backups do not run while the application is stopped and multiple application workers may each run their own scheduler.
- `verify_backup_recovery(path)` restores a selected backup into an isolated temporary directory, checks the restored database, and removes the temporary copy when complete. It never overwrites the live database.
- Keep the backup directory on persistent storage and preferably a separate failure domain from the live database. This feature does not upload backups off-device or guarantee recovery from disk/provider loss.
- Restore of the live database remains a manual maintenance operation: stop the application, preserve the current database separately, then use the verified restore helper.
- CI tests cover retention limits, preservation of unrelated files, isolated restore, corrupted backup rejection, and unchanged live data. CI does not test host power loss, storage failure, or a multi-worker production deployment.

Environment variables:
- `SYNTRA_BACKUP_INTERVAL_SECONDS=0` (default; disabled) or an integer of at least 60.
- `SYNTRA_BACKUP_DIR=data/backups`.
- `SYNTRA_BACKUP_RETENTION_COUNT=7` (1–365).


## v0.9.0-rc.1 integration release candidate

- Adds a release-candidate integration suite covering the ten-role roster, API authentication coverage, public health/dashboard boundaries, task orchestration, persistent task board, shared memory, and AI status secret-safety contract.
- Adds a route-level regression guard: every registered `/api/*` route must declare the shared Bearer-token dependency. The public `/health` endpoint and static `/dashboard` page remain intentionally unauthenticated; dashboard data requests still require authentication.
- Aligns the dashboard footer with the application version and corrects its loading label to Vietnamese.
- The default remains `free_rules`; CI does not call Gemini or require an API key.
- Release candidate identifier: `0.9.0-rc.1`. This is a test candidate, not a production certification or public deployment.
- CI checks remain compileall, Ruff, pip-audit, and the complete pytest suite. No merge, tag, release publication, or deployment is performed by this branch.


## v0.9.1 deployment readiness audit

- Adds `PYTHONPATH=src python -m syntra_team.deployment_preflight`, a local configuration audit that does not make network requests or print secrets.
- The preflight blocks missing/short or low-diversity API tokens, non-HTTPS public URLs, relative database paths, backup paths nested with the live database directory, disabled/invalid scheduled backups, and non-writable database or backup storage parents.
- External AI mode is reported as a warning unless `free_rules` is active. Free rules remains the default.
- Adds `SYNTRA_PUBLIC_BASE_URL` and explicitly wires `SYNTRA_MEMORY_DB` from Pydantic environment settings into the SQLite store. Hosted deployments must use an absolute path on persistent storage.
- Tightens backup retention to remove only regular files with the exact managed timestamp filename format; similarly named unrelated files and symlinks are preserved.
- Adds `DEPLOYMENT_READINESS.md` with TLS/HSTS, reverse-proxy, trusted client-IP, persistent SQLite, scheduled backup, recovery drill, and public-exposure acceptance checks.
- HSTS remains a TLS-edge responsibility. The preflight cannot prove a live certificate, HTTP redirect, HSTS response, durable hosting volume, proxy configuration, or off-device recovery.
- No hosting resources were created, no public service was deployed, and no merge or release publication was performed.


## v0.9.2 disaster recovery and security audit

- Verifies the SQLite file signature and minimum header length before running integrity checks; empty, truncated, and malformed files are rejected.
- Adds regression tests for failed staged backup/restore operations, temporary-file cleanup, preservation of live data, backup scheduler continuation, token rotation, fail-closed authentication, and dashboard cache/security headers.
- Adds [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md) with a supervised recovery drill and API token rotation procedure.
- The API token is loaded at startup. Rotating it requires updating the server-side secret and restarting the application; the application has one shared bearer token, not individual accounts.
- CI does not prove real hosting storage durability, live TLS/proxy configuration, or off-device backup recovery. No deployment is performed by this audit.


## v0.9.3-rc.1 release-candidate review

- Separates development/test dependencies from runtime dependencies; CI installs and audits both sets.
- Updates the scheduled read-only repository scan to GitHub Actions checkout v6 and setup-python v6.
- Adds CLI regression tests for Markdown output, JSON output, and invalid format handling.
- Keeps the application in supervised, review-only mode. The default `free_rules` mode does not call an external AI provider.
- This is a release candidate, not a production approval. See [RELEASE_CANDIDATE_REVIEW.md](RELEASE_CANDIDATE_REVIEW.md) for acceptance results and remaining deployment gates.


## v0.9.3-rc.2 final verification

- CI tests Python 3.11, 3.12, and 3.13 independently.
- CI installs the development dependency set once; it includes runtime dependencies.
- Task and knowledge-review audit entries use the explicit `shared_bearer_token` actor label. This is an authenticated shared credential, not an individual account identity.
- See [RELEASE_CANDIDATE_RC2.md](RELEASE_CANDIDATE_RC2.md) for final verification scope and remaining deployment gates.
