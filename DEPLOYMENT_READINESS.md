# SYNTRA deployment readiness checklist

This is an operator runbook, not a deployment script. The v0.9.3-rc.1 review does not create hosting resources, configure DNS, issue certificates, or publish the service.

## Required environment

Configure these values in the hosting platform's server-side environment settings. Do not commit real values to Git or put them in the dashboard.

| Variable | Production requirement |
|---|---|
| `SYNTRA_API_TOKEN` | Unique secret, at least 32 characters; managed by an authorized adult |
| `SYNTRA_PUBLIC_BASE_URL` | Public `https://` URL |
| `SYNTRA_MEMORY_DB` | Absolute path on a persistent writable volume |
| `SYNTRA_BACKUP_INTERVAL_SECONDS` | At least `60`; `86400` is a daily interval after app startup |
| `SYNTRA_BACKUP_DIR` | Absolute directory outside the live database directory; preferably another failure domain |
| `SYNTRA_BACKUP_RETENTION_COUNT` | Integer from 1 to 365; default 7 |
| `SYNTRA_AI_MODE` | Keep `free_rules` unless an authorized adult has reviewed provider requirements and costs |

The checked-in `.env.example` contains placeholders only. Keep all real credentials in server-side secret configuration.

## Preflight

Run from the repository root after setting the environment:

```bash
PYTHONPATH=src python -m syntra_team.deployment_preflight
```

The command exits non-zero when a blocking configuration check fails. It does not make network requests, print secret values, verify a live certificate, or prove that a hosting volume is durable.

## Token rotation

The application loads `SYNTRA_API_TOKEN` at startup. To rotate it, an authorized operator must replace the server-side secret with a unique value of at least 32 characters, restart the application, then verify that the new token succeeds and the old token receives HTTP 401. Never put either value in Git, logs, browser storage, screenshots, or chat. There is one shared bearer token, not individual accounts. See [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md) for the supervised recovery and rotation procedure.

## TLS, proxy, and rate limits

1. Terminate TLS at the hosting platform or a trusted reverse proxy.
2. Redirect all HTTP requests to HTTPS.
3. Verify the certificate and redirect externally before enabling HSTS.
4. Set HSTS at the trusted TLS edge. Do not enable `includeSubDomains` or preload until every affected hostname is HTTPS-ready.
5. Configure trusted client-IP handling at the edge. The application intentionally ignores caller-supplied forwarding headers.
6. Keep edge rate limits enabled. The built-in limiter is per process, resets on restart, and does not coordinate across workers or instances.
7. Start with one application worker. Multiple workers can each run a backup scheduler and maintain separate rate-limit state.

## SQLite and backup operations

- Mount the persistent database volume before starting the service.
- Keep backup files outside the live database directory and preferably on a separate volume or off-device destination.
- The in-process scheduler waits one full interval after startup before its first scheduled backup. It does not run while the service is stopped.
- Check scheduler logs and backup file timestamps; a successful process start is not proof of a successful backup.
- Periodically run `verify_backup_recovery(path)` against a selected backup and conduct a supervised restore drill with the application stopped.
- Never restore over the live database while the application is running.
- Retention removes only regular files with the exact managed timestamp filename format. Keep unrelated files out of the managed backup directory anyway.
- SQLite online backup protects consistency; it does not protect against loss of the host or storage volume when the backup is on the same failure domain.

## Acceptance checks before public exposure

- [ ] Preflight reports ready.
- [ ] HTTPS certificate and HTTP redirect verified from outside the host.
- [ ] HSTS configured at the trusted TLS edge.
- [ ] API token is unique, at least 32 characters, and not present in Git, logs, browser storage, or screenshots.
- [ ] Persistent database volume survives a controlled restart.
- [ ] Scheduled backup is observed succeeding.
- [ ] Recovery check passes on a backup copy.
- [ ] Edge rate limiting and trusted proxy IP handling are verified.
- [ ] Adult operator reviews hosting terms, privacy, provider age requirements, and any possible charges.

No public deployment should be considered production-ready until these external acceptance checks have actually been completed.
