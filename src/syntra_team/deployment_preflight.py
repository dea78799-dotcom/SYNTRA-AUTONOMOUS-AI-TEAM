"""Deployment preflight checks; no network calls or secret disclosure."""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from .config import settings


def run_preflight(config=settings) -> dict:
    """Return blocking deployment checks and manual edge/storage checks."""
    checks: list[dict[str, str]] = []

    token = str(config.api_token).strip()
    token_ok = len(token) >= 32 and len(set(token)) >= 12
    checks.append({
        "name": "api_token",
        "status": "pass" if token_ok else "fail",
        "detail": (
            "Server token meets the minimum length and character-diversity checks."
            if token_ok
            else "Set SYNTRA_API_TOKEN to a unique secret with at least 32 characters and sufficient character diversity."
        ),
    })

    public_url = str(config.public_base_url).strip()
    parsed = urlsplit(public_url) if public_url else None
    https_ok = bool(
        parsed
        and parsed.scheme == "https"
        and parsed.hostname
        and not parsed.username
        and not parsed.password
    )
    checks.append({
        "name": "public_base_url",
        "status": "pass" if https_ok else "fail",
        "detail": (
            "A public HTTPS URL is configured; certificate and redirect still need external verification."
            if https_ok
            else "Set SYNTRA_PUBLIC_BASE_URL to the public https:// URL; HTTP and missing URLs are not deployment-ready."
        ),
    })

    database = Path(str(config.memory_db)).expanduser()
    db_absolute = database.is_absolute()
    checks.append({
        "name": "persistent_database_path",
        "status": "pass" if db_absolute else "fail",
        "detail": (
            "SQLite path is absolute; confirm it is mounted on persistent storage."
            if db_absolute
            else "Set SYNTRA_MEMORY_DB to an absolute path on a persistent writable volume."
        ),
    })

    backup_dir = Path(str(config.backup_dir)).expanduser()
    backup_absolute = backup_dir.is_absolute()
    separate_backup_path = False
    if db_absolute and backup_absolute:
        db_parent = database.resolve().parent
        backup_resolved = backup_dir.resolve()
        separate_backup_path = (
            backup_resolved != db_parent
            and not backup_resolved.is_relative_to(db_parent)
            and not db_parent.is_relative_to(backup_resolved)
        )
    checks.append({
        "name": "backup_location",
        "status": "pass" if backup_absolute and separate_backup_path else "fail",
        "detail": (
            "Backup directory is absolute and outside the live database directory; use a separate failure domain where possible."
            if backup_absolute and separate_backup_path
            else "Set SYNTRA_BACKUP_DIR to an absolute directory outside the live database directory."
        ),
    })

    interval = int(config.backup_interval_seconds)
    retention = int(config.backup_retention_count)
    backup_ok = interval >= 60 and 1 <= retention <= 365
    checks.append({
        "name": "scheduled_backups",
        "status": "pass" if backup_ok else "fail",
        "detail": (
            "Scheduled backups and bounded retention are configured."
            if backup_ok
            else "Enable backups with SYNTRA_BACKUP_INTERVAL_SECONDS >= 60 and retention between 1 and 365."
        ),
    })

    writable = False
    if db_absolute:
        parent = database.resolve().parent
        while not parent.exists() and parent != parent.parent:
            parent = parent.parent
        writable = parent.is_dir() and os.access(parent, os.W_OK)
    checks.append({
        "name": "database_storage_writable",
        "status": "pass" if writable else "fail",
        "detail": (
            "The nearest existing database parent directory is writable."
            if writable
            else "Ensure the mounted database volume exists and is writable by the application user."
        ),
    })

    backup_writable = False
    if backup_absolute:
        parent = backup_dir.resolve()
        while not parent.exists() and parent != parent.parent:
            parent = parent.parent
        backup_writable = parent.is_dir() and os.access(parent, os.W_OK)
    checks.append({
        "name": "backup_storage_writable",
        "status": "pass" if backup_writable else "fail",
        "detail": (
            "The nearest existing backup parent directory is writable."
            if backup_writable
            else "Ensure the backup volume exists and is writable by the application user."
        ),
    })

    mode = str(config.ai_mode).strip().lower()
    checks.append({
        "name": "ai_provider_mode",
        "status": "pass" if mode == "free_rules" else "warning",
        "detail": (
            "Free rules mode is active; no external AI provider is called by default."
            if mode == "free_rules"
            else "An external AI provider is enabled; review provider age requirements, privacy, quotas, and possible charges."
        ),
    })

    blocking = [item for item in checks if item["status"] == "fail"]
    return {
        "ready": not blocking,
        "checks": checks,
        "manual_checks": [
            "Verify the HTTPS certificate and HTTP-to-HTTPS redirect from outside the hosting network.",
            "Configure HSTS at the trusted TLS-terminating proxy; do not rely on the application to infer TLS.",
            "Configure trusted proxy client-IP handling and edge rate limits; do not trust arbitrary X-Forwarded-For headers.",
            "Use a separate failure domain or off-device copy for backups, then perform a supervised restore drill.",
            "Use one application worker unless shared rate limiting and single-scheduler behavior are configured.",
        ],
    }


def main() -> int:
    report = run_preflight()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
