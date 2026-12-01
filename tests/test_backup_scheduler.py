import sqlite3

import pytest

from syntra_team.backup import create_backup
from syntra_team.backup_scheduler import run_backup_cycle, verify_backup_recovery


def _database(path, value):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE entries (value TEXT NOT NULL)")
        db.execute("INSERT INTO entries VALUES (?)", (value,))


def test_backup_cycle_creates_verified_backup_and_retains_limit(tmp_path):
    source, folder = tmp_path / "live.sqlite3", tmp_path / "backups"
    _database(source, "first")
    first = run_backup_cycle(source, folder, retention_count=2)
    assert first["valid"] is True
    assert first["retained"] == 1

    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO entries VALUES ('second')")
    second = run_backup_cycle(source, folder, retention_count=2)
    third = run_backup_cycle(source, folder, retention_count=2)
    backups = list(folder.glob("syntra-*.sqlite3"))
    assert len(backups) == 2
    assert second["valid"] and third["valid"]
    assert len(third["removed"]) == 1


def test_retention_never_deletes_unmanaged_files(tmp_path):
    source, folder = tmp_path / "live.sqlite3", tmp_path / "backups"
    _database(source, "safe")
    unrelated = folder / "keep-this.txt"
    misleading = folder / "syntra-not-a-backup.sqlite3"
    folder.mkdir()
    unrelated.write_text("preserve", encoding="utf-8")
    misleading.write_text("preserve too", encoding="utf-8")
    run_backup_cycle(source, folder, retention_count=1)
    run_backup_cycle(source, folder, retention_count=1)
    assert unrelated.read_text(encoding="utf-8") == "preserve"
    assert misleading.read_text(encoding="utf-8") == "preserve too"


def test_retention_count_is_bounded(tmp_path):
    source, folder = tmp_path / "live.sqlite3", tmp_path / "backups"
    _database(source, "safe")
    with pytest.raises(ValueError):
        run_backup_cycle(source, folder, retention_count=0)
    with pytest.raises(ValueError):
        run_backup_cycle(source, folder, retention_count=366)


def test_recovery_check_restores_in_isolated_temporary_location(tmp_path):
    source, backup = tmp_path / "live.sqlite3", tmp_path / "backup.sqlite3"
    _database(source, "recoverable")
    create_backup(source, backup)
    result = verify_backup_recovery(backup)
    assert result == {
        "valid": True,
        "integrity": "ok",
        "foreign_key_errors": 0,
        "isolated_restore": True,
    }
    with sqlite3.connect(source) as db:
        assert db.execute("SELECT value FROM entries").fetchone()[0] == "recoverable"


def test_recovery_rejects_corrupt_backup(tmp_path):
    bad = tmp_path / "bad.sqlite3"
    bad.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        verify_backup_recovery(bad)


def test_cycle_does_not_overwrite_live_database(tmp_path):
    source, folder = tmp_path / "live.sqlite3", tmp_path / "backups"
    _database(source, "unchanged")
    run_backup_cycle(source, folder, retention_count=3)
    with sqlite3.connect(source) as db:
        assert db.execute("SELECT value FROM entries").fetchone()[0] == "unchanged"


def test_retention_preserves_symlinks_even_with_managed_backup_name(tmp_path):
    source, folder = tmp_path / "live.sqlite3", tmp_path / "backups"
    _database(source, "safe")
    folder.mkdir()
    target = folder / "unmanaged-target.txt"
    target.write_text("keep", encoding="utf-8")
    link = folder / "syntra-20260101T010203123456Z.sqlite3"
    link.symlink_to(target)
    run_backup_cycle(source, folder, retention_count=1)
    run_backup_cycle(source, folder, retention_count=1)
    assert link.is_symlink()
    assert target.read_text(encoding="utf-8") == "keep"
