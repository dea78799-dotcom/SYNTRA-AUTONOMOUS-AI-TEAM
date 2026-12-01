# SYNTRA v0.9.2 — Disaster recovery and security runbook

This runbook describes a supervised recovery procedure. It does not automate production restores and does not authorize overwriting a live database.

## What the application verifies

- SQLite backups use the online backup API and are checked with `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.
- Backup and restore operations stage into a temporary file in the destination directory, verify the staged database, then atomically replace the destination.
- Existing targets are protected unless the caller explicitly passes `overwrite=True`.
- The scheduled retention routine removes only regular files whose names match the exact SYNTRA timestamp format. Symlinks and unrelated files are excluded.
- Scheduled backup failures are logged and the loop continues at the next interval. The scheduler is in-process and does not run while the service is stopped.

## Recovery drill

1. Stop the application cleanly. Do not restore over a database that the application is actively using.
2. Identify the latest backup from a trusted backup location. Prefer a separate volume or off-device copy.
3. Run an isolated recovery verification against a copy of the selected backup:
   `PYTHONPATH=src python -c "from syntra_team.backup_scheduler import verify_backup_recovery; print(verify_backup_recovery('/absolute/path/to/backup.sqlite3'))"`
4. Confirm the result reports `valid: True`, `integrity: ok`, and `isolated_restore: True`.
5. Preserve the current database before replacing anything. Copy it to a separate, dated location and verify that copy.
6. Restore only after an authorized operator has selected the correct backup and confirmed the destination path. The application must remain stopped.
7. Start the application and verify `/health`, authenticated task and memory reads, and recent database activity.
8. Keep the pre-restore database copy until the restored service has been reviewed and accepted.

Do not run a destructive restore drill against the only copy of production data. Use a disposable test directory and a duplicate database.

## Token rotation

The API token is read from `SYNTRA_API_TOKEN` at application startup/configuration load.

1. An authorized operator generates a new unique secret of at least 32 characters using the hosting provider's secret manager.
2. Update the server-side `SYNTRA_API_TOKEN` value. Never put it in Git, source code, browser storage, screenshots, logs, or chat.
3. Restart/redeploy the application through the approved hosting process so the process loads the new value.
4. Verify a protected API accepts the new token and rejects the old token.
5. Update any authorized dashboard operator through the approved secure channel. The dashboard keeps the entered token in page memory only.
6. If verification fails, restore the previous secret in the secret manager and restart. Treat any exposed token as compromised and rotate it; do not paste it into an issue.

There is one shared bearer token, not individual user identities or role-based accounts. Rotation does not provide per-user attribution. Token administration and hosting access must be handled by an authorized adult.

## Failure handling and operational limits

- A failed backup must not be treated as a successful backup merely because the service is healthy. Inspect logs and confirm a new verified file exists.
- If storage is full, read-only, locked, or unavailable, do not delete arbitrary files to make room. Resolve storage capacity/permissions through the storage operator, then run a fresh backup and verification.
- Keep the database and backup directory on persistent storage. A backup on the same host or volume may be lost with that failure domain.
- The scheduler is per process. Run one application worker unless scheduling is moved to a dedicated external scheduler with coordination.
- The in-memory rate limiter is per process and resets on restart. Keep edge rate limits enabled.
- The health endpoint confirms process responsiveness only. It does not prove backup freshness, restore readiness, TLS configuration, persistent storage, or proxy security.

## Validation coverage

v0.9.2 adds regression tests for empty/corrupt/truncated backups, failed staged backup/restore cleanup, preservation of live data, missing database and invalid backup storage paths, scheduler continuation after a backup error, token rotation, fail-closed authentication, and non-cacheable public dashboard responses.

CI tests validate application behavior in an isolated test environment. They do not prove that a real hosting provider's disk, TLS, proxy, secret manager, or off-device backup is configured correctly.
