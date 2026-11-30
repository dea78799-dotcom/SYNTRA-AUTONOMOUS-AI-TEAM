import sqlite3

import pytest

from syntra_team.backup import create_backup, restore_backup, verify_database


def _make_database(path, value="original"):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE records (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("INSERT INTO records(value) VALUES(?)", (value,))


def test_backup_contains_consistent_snapshot_and_verifies(tmp_path):
    source, backup = tmp_path / "source.sqlite3", tmp_path / "backup.sqlite3"
    _make_database(source)
    result = create_backup(source, backup)
    assert result["valid"] is True
    assert verify_database(backup)["integrity"] == "ok"
    with sqlite3.connect(backup) as db:
        assert db.execute("SELECT value FROM records").fetchone()[0] == "original"


def test_restore_recreates_database_from_verified_backup(tmp_path):
    source, backup, restored = (tmp_path / name for name in
                                ("source.sqlite3", "backup.sqlite3", "restored.sqlite3"))
    _make_database(source, "saved state")
    create_backup(source, backup)
    result = restore_backup(backup, restored)
    assert result["valid"] is True
    with sqlite3.connect(restored) as db:
        assert db.execute("SELECT value FROM records").fetchone()[0] == "saved state"


def test_backup_refuses_overwrite_unless_explicit(tmp_path):
    source, backup = tmp_path / "source.sqlite3", tmp_path / "backup.sqlite3"
    _make_database(source)
    create_backup(source, backup)
    with pytest.raises(FileExistsError):
        create_backup(source, backup)
    create_backup(source, backup, overwrite=True)


def test_restore_refuses_to_replace_existing_database_by_default(tmp_path):
    source, backup, target = (tmp_path / name for name in
                              ("source.sqlite3", "backup.sqlite3", "target.sqlite3"))
    _make_database(source)
    _make_database(target, "keep me")
    create_backup(source, backup)
    with pytest.raises(FileExistsError):
        restore_backup(backup, target)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT value FROM records").fetchone()[0] == "keep me"


def test_restore_overwrite_replaces_existing_database(tmp_path):
    source, backup, target = (tmp_path / name for name in
                              ("source.sqlite3", "backup.sqlite3", "target.sqlite3"))
    _make_database(source, "restored")
    _make_database(target, "old")
    create_backup(source, backup)
    restore_backup(backup, target, overwrite=True)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT value FROM records").fetchone()[0] == "restored"


def test_corrupt_backup_is_rejected_without_changing_destination(tmp_path):
    backup, target = tmp_path / "bad.sqlite3", tmp_path / "target.sqlite3"
    backup.write_bytes(b"not a sqlite database")
    _make_database(target, "safe")
    with pytest.raises(ValueError, match="valid SQLite"):
        restore_backup(backup, target, overwrite=True)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT value FROM records").fetchone()[0] == "safe"


def test_missing_database_and_same_path_are_rejected(tmp_path):
    missing = tmp_path / "missing.sqlite3"
    with pytest.raises(FileNotFoundError):
        verify_database(missing)
    _make_database(missing)
    with pytest.raises(ValueError, match="differ"):
        create_backup(missing, missing)
    with pytest.raises(ValueError, match="differ"):
        restore_backup(missing, missing)


def test_backup_includes_multiple_tables_and_rows(tmp_path):
    source, backup = tmp_path / "source.sqlite3", tmp_path / "backup.sqlite3"
    with sqlite3.connect(source) as db:
        db.executescript("""
            CREATE TABLE notes(id INTEGER PRIMARY KEY, note TEXT);
            CREATE TABLE tasks(id INTEGER PRIMARY KEY, status TEXT);
            INSERT INTO notes(note) VALUES('shared memory');
            INSERT INTO tasks(status) VALUES('pending');
            INSERT INTO tasks(status) VALUES('completed');
        """)
    create_backup(source, backup)
    with sqlite3.connect(backup) as db:
        assert db.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 2
