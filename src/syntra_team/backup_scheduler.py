"""Scheduled SQLite backups, bounded retention, and isolated recovery checks."""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
import tempfile

from .backup import create_backup, restore_backup, verify_database


BACKUP_PREFIX = "syntra-"
_MANAGED_BACKUP_NAME = re.compile(r"^syntra-\d{8}T\d{12}Z\.sqlite3$")


def run_backup_cycle(database_path: str | Path, backup_dir: str | Path,
                     retention_count: int = 7) -> dict:
    """Create and verify one backup, then prune only managed timestamped files."""
    if retention_count < 1 or retention_count > 365:
        raise ValueError("Retention count must be between 1 and 365.")
    source, directory = Path(database_path), Path(backup_dir)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = directory / f"{BACKUP_PREFIX}{stamp}.sqlite3"
    result = create_backup(source, destination)
    candidates = sorted(
        (
            path for path in directory.glob(f"{BACKUP_PREFIX}*.sqlite3")
            if path.is_file()
            and not path.is_symlink()
            and _MANAGED_BACKUP_NAME.fullmatch(path.name)
        ),
        key=lambda path: (path.stat().st_mtime_ns, path.name),
        reverse=True,
    )
    removed = []
    for old in candidates[retention_count:]:
        old.unlink()
        removed.append(old.name)
    return {
        **result,
        "retained": min(len(candidates), retention_count),
        "removed": removed,
    }


def verify_backup_recovery(backup_path: str | Path) -> dict:
    """Restore into an isolated temporary directory; never touch live storage."""
    source = Path(backup_path)
    verify_database(source)
    with tempfile.TemporaryDirectory(prefix="syntra-recovery-") as temporary:
        restored = Path(temporary) / "recovery-test.sqlite3"
        result = restore_backup(source, restored)
        return {
            "valid": result["valid"],
            "integrity": result["integrity"],
            "foreign_key_errors": result["foreign_key_errors"],
            "isolated_restore": True,
        }


async def backup_loop(database_path: str | Path, backup_dir: str | Path,
                      interval_seconds: int, retention_count: int):
    """Run backups on a single application process; disabled by default."""
    if interval_seconds < 60:
        raise ValueError("Backup interval must be at least 60 seconds.")
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await asyncio.to_thread(
                run_backup_cycle, database_path, backup_dir, retention_count
            )
        except Exception:
            logging.getLogger(__name__).exception("Scheduled SQLite backup failed.")
