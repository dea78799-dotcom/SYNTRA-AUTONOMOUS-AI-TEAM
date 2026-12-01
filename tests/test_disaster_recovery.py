import asyncio
import logging
import sqlite3

import pytest
from fastapi.testclient import TestClient

from syntra_team import main
from syntra_team.backup import create_backup, restore_backup
from syntra_team.backup_scheduler import backup_loop, run_backup_cycle
from syntra_team.config import settings


def _database(path, value="safe"):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE records (value TEXT NOT NULL)")
        db.execute("INSERT INTO records VALUES (?)", (value,))


@pytest.mark.parametrize("payload", [b"", b"not sqlite", b"SQLite format 3\x00" + b"x" * 64])
def test_empty_corrupt_and_truncated_backups_never_replace_live_database(tmp_path, payload):
    backup, live = tmp_path / "bad.sqlite3", tmp_path / "live.sqlite3"
    backup.write_bytes(payload)
    _database(live, "must survive")
    with pytest.raises(ValueError):
        restore_backup(backup, live, overwrite=True)
    with sqlite3.connect(live) as db:
        assert db.execute("SELECT value FROM records").fetchone()[0] == "must survive"
    assert not list(tmp_path.glob(".live.sqlite3.*.restore"))


def test_backup_failure_removes_temporary_file_and_preserves_existing_target(tmp_path, monkeypatch):
    import syntra_team.backup as backup_module

    source, target = tmp_path / "source.sqlite3", tmp_path / "backup.sqlite3"
    _database(source)
    target.write_bytes(b"previous backup")

    def fail_copy(_source, destination):
        destination.write_bytes(b"partial")
        raise OSError("simulated storage failure")

    monkeypatch.setattr(backup_module, "_copy_database", fail_copy)
    with pytest.raises(OSError, match="simulated storage failure"):
        create_backup(source, target, overwrite=True)
    assert target.read_bytes() == b"previous backup"
    assert not list(tmp_path.glob(".backup.sqlite3.*.tmp"))


def test_restore_copy_failure_preserves_live_database_and_cleans_temp(tmp_path, monkeypatch):
    import syntra_team.backup as backup_module

    source, backup, live = (tmp_path / name for name in
                            ("source.sqlite3", "backup.sqlite3", "live.sqlite3"))
    _database(source, "from backup")
    _database(live, "live data")
    create_backup(source, backup)

    def fail_copy(_source, destination):
        destination.write_bytes(b"partial")
        raise OSError("simulated restore failure")

    monkeypatch.setattr(backup_module, "_copy_database", fail_copy)
    with pytest.raises(OSError, match="simulated restore failure"):
        restore_backup(backup, live, overwrite=True)
    with sqlite3.connect(live) as db:
        assert db.execute("SELECT value FROM records").fetchone()[0] == "live data"
    assert not list(tmp_path.glob(".live.sqlite3.*.restore"))


def test_backup_cycle_with_missing_database_does_not_prune_existing_backups(tmp_path):
    folder = tmp_path / "backups"
    folder.mkdir()
    existing = folder / "syntra-20260101T010203123456Z.sqlite3"
    existing.write_bytes(b"preserve")
    with pytest.raises(FileNotFoundError):
        run_backup_cycle(tmp_path / "missing.sqlite3", folder, retention_count=1)
    assert existing.read_bytes() == b"preserve"


def test_backup_cycle_fails_safely_when_backup_path_is_a_file(tmp_path):
    source, backup_dir = tmp_path / "live.sqlite3", tmp_path / "backups"
    _database(source)
    backup_dir.write_text("not a directory", encoding="utf-8")
    with pytest.raises(OSError):
        run_backup_cycle(source, backup_dir, retention_count=1)


def test_backup_loop_logs_failure_and_continues_to_next_interval(monkeypatch, caplog, tmp_path):
    calls = []
    sleeps = 0

    async def fake_sleep(_seconds):
        nonlocal sleeps
        sleeps += 1
        if sleeps == 2:
            raise asyncio.CancelledError

    def failing_cycle(*_args):
        calls.append("attempt")
        raise OSError("disk unavailable")

    monkeypatch.setattr("syntra_team.backup_scheduler.asyncio.sleep", fake_sleep)
    monkeypatch.setattr("syntra_team.backup_scheduler.run_backup_cycle", failing_cycle)
    with caplog.at_level(logging.ERROR):
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(backup_loop(tmp_path / "db.sqlite3", tmp_path / "backups", 60, 2))
    assert calls == ["attempt"]
    assert "Scheduled SQLite backup failed." in caplog.text
    assert "disk unavailable" in caplog.text


def test_api_token_rotation_accepts_only_new_token_and_never_echoes_credentials(monkeypatch, caplog):
    old_token, new_token = "old-secret-token-123", "new-secret-token-456"
    monkeypatch.setattr(settings, "api_token", old_token)
    with TestClient(main.app) as client:
        assert client.get("/api/team", headers={"Authorization": f"Bearer {old_token}"}).status_code == 200
        monkeypatch.setattr(settings, "api_token", new_token)
        old_response = client.get("/api/team", headers={"Authorization": f"Bearer {old_token}"})
        new_response = client.get("/api/team", headers={"Authorization": f"Bearer {new_token}"})
    assert old_response.status_code == 401
    assert new_response.status_code == 200
    assert old_token not in old_response.text
    assert new_token not in old_response.text
    assert old_token not in caplog.text
    assert new_token not in caplog.text


def test_missing_api_token_fails_closed_without_echoing_secret(monkeypatch):
    monkeypatch.setattr(settings, "api_token", "")
    with TestClient(main.app) as client:
        response = client.get("/api/team", headers={"Authorization": "Bearer any-secret"})
    assert response.status_code == 503
    assert "any-secret" not in response.text


def test_health_and_dashboard_are_not_cacheable_and_do_not_expose_storage_paths():
    with TestClient(main.app) as client:
        health = client.get("/health")
        dashboard = client.get("/dashboard")
    assert health.status_code == 200
    assert dashboard.status_code == 200
    assert dashboard.headers["cache-control"] == "no-store"
    assert dashboard.headers["x-content-type-options"] == "nosniff"
    assert dashboard.headers["x-frame-options"] == "DENY"
    assert "syntra_memory.sqlite3" not in dashboard.text
    assert "data/backups" not in dashboard.text
