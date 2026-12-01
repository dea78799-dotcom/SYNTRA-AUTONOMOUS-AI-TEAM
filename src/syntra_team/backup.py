"""Safe SQLite backup, verification, and restore helpers."""
from __future__ import annotations

import os
from pathlib import Path
import sqlite3
import tempfile


def verify_database(path: str | Path) -> dict:
    """Run SQLite integrity and foreign-key checks on an existing database."""
    database = Path(path)
    if not database.is_file():
        raise FileNotFoundError(f"Database does not exist: {database}")
    try:
        with database.open("rb") as stream:
            header = stream.read(100)
    except OSError:
        raise
    if len(header) < 100 or header[:16] != b"SQLite format 3" + bytes([0]):
        raise ValueError("Database cannot be read or is not a valid SQLite database.")
    uri = f"{database.resolve().as_uri()}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True, timeout=10) as db:
            integrity = [row[0] for row in db.execute("PRAGMA integrity_check")]
            foreign_key_errors = db.execute("PRAGMA foreign_key_check").fetchall()
    except sqlite3.DatabaseError as exc:
        raise ValueError("Database cannot be read or is not a valid SQLite database.") from exc
    if integrity != ["ok"] or foreign_key_errors:
        raise ValueError("Database integrity verification failed.")
    return {"valid": True, "integrity": "ok", "foreign_key_errors": 0}


def _copy_database(source: Path, destination: Path) -> None:
    with sqlite3.connect(source, timeout=10) as src:
        with sqlite3.connect(destination, timeout=10) as dst:
            src.backup(dst)


def create_backup(database_path: str | Path, backup_path: str | Path,
                  overwrite: bool = False) -> dict:
    """Create a consistent SQLite snapshot and atomically publish it."""
    source, target = Path(database_path), Path(backup_path)
    if not source.is_file():
        raise FileNotFoundError(f"Database does not exist: {source}")
    if source.resolve() == target.resolve():
        raise ValueError("Backup path must differ from database path.")
    verify_database(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not overwrite:
        raise FileExistsError(f"Backup already exists: {target}")
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        _copy_database(source, temporary)
        verify_database(temporary)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return {"backup_path": str(target), **verify_database(target)}


def restore_backup(backup_path: str | Path, database_path: str | Path,
                   overwrite: bool = False) -> dict:
    """Restore a verified backup through a temporary file and atomic replace."""
    source, target = Path(backup_path), Path(database_path)
    if not source.is_file():
        raise FileNotFoundError(f"Backup does not exist: {source}")
    if source.resolve() == target.resolve():
        raise ValueError("Backup path must differ from restore destination.")
    verify_database(source)
    if target.exists() and not overwrite:
        raise FileExistsError(f"Restore destination already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".restore", dir=target.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        _copy_database(source, temporary)
        verify_database(temporary)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return {"database_path": str(target), **verify_database(target)}
