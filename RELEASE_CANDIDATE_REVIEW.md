# SYNTRA v0.9.3-rc.1 — Release Candidate Review

## Review decision

**CI acceptance: PASS — compile, Ruff, pip-audit, and 107 tests passed. Production release: not approved.**

This review branch is based on v0.9.2 commit `712eab741ee439bbce514199309ca324583409b4`. It does not merge to `main`, publish a release, or deploy a service.

## Scope reviewed

- Python application version, dashboard version, and release integration tests.
- FastAPI route authentication coverage and public health/dashboard boundaries.
- Shared SQLite memory and persistent task/knowledge storage.
- SQLite backup, integrity verification, isolated recovery, scheduler retention, and restore protections.
- API token handling and dashboard token storage behavior.
- Runtime and development dependency separation.
- GitHub Actions CI and scheduled read-only repository scan workflow.
- Deployment and disaster-recovery documentation.

## Changes in this candidate

1. Runtime dependencies no longer include pytest. Development/CI dependencies are listed in `requirements-dev.txt`.
2. CI installs both dependency sets and runs pip-audit against the development requirements file, which includes runtime requirements.
3. Scheduled repository scan actions were updated to `actions/checkout@v6` and `actions/setup-python@v6`, matching the main CI workflow.
4. Added CLI tests for Markdown output, JSON output, invalid format handling, and the scheduled workflow's action/command contract.
5. Application, dashboard, README, and release integration tests identify the candidate as `0.9.3-rc.1`.

## Automated acceptance criteria

The candidate is accepted by CI only when all of the following pass on the final commit:

- Python source compiles.
- Ruff focused correctness checks pass.
- pip-audit reports no known vulnerabilities in runtime and development dependencies.
- The full pytest suite passes.
- Dashboard and application versions match.
- All registered API routes remain protected by the shared Bearer-token dependency, except the explicitly public health and static dashboard routes.

The scheduled scan workflow itself is not a production security audit. Its CLI behavior and workflow configuration are tested with mocked scanner results; the scheduled workflow was not manually dispatched during this review. No external Gemini request or repository write is performed by these tests.

## Known limitations and deployment gates

- The API uses one shared Bearer token. It does not provide individual accounts, per-user roles, or strong non-repudiation.
- Rate limiting is in-memory and per process. It resets on restart and is not shared across workers or instances; edge rate limits remain required.
- The backup scheduler is in-process, begins after one full interval, and does not run while the service is stopped. Multiple workers can create duplicate schedulers.
- Local SQLite backups do not protect against loss of the host or volume. A separate failure domain/off-device copy and a supervised restore drill are still required.
- The preflight cannot verify a live TLS certificate, HTTP redirect, HSTS policy, proxy trust configuration, or hosting-volume durability.
- The dashboard currently uses inline JavaScript/CSS, so a strict Content Security Policy has not been enabled. The dashboard uses text insertion rather than rendering API data as HTML; this is not a substitute for a full browser security review.
- Dependency ranges are bounded but not fully pinned by a lockfile. CI audits the versions resolved at run time; builds may resolve different compatible versions later.
- The repository scanner is heuristic and read-only, not a full source-code security audit.
- No real hosting environment, persistent volume, TLS endpoint, reverse proxy, off-device backup, or live external AI provider was tested.

## Final disposition

A green CI run supports the correctness of the automated checks in the GitHub Actions environment only. It does not establish production readiness. Keep this branch isolated until the candidate has been reviewed by an authorized maintainer and all external deployment gates have been verified.

No merge, tag, public release, or deployment is performed by this review.
