from types import SimpleNamespace

from syntra_team.deployment_preflight import run_preflight


def _config(tmp_path, **overrides):
    database_dir = tmp_path / "persistent" / "app"
    backup_dir = tmp_path / "persistent" / "backups"
    database_dir.mkdir(parents=True, exist_ok=True)
    backup_dir.mkdir(parents=True, exist_ok=True)
    values = {
        "api_token": "Aa9!Bb8@Cc7#Dd6$Ee5%Ff4^Gg3&Hh2*Jj1(",
        "public_base_url": "https://syntra.example",
        "memory_db": str(database_dir / "memory.sqlite3"),
        "backup_dir": str(backup_dir),
        "backup_interval_seconds": 86400,
        "backup_retention_count": 7,
        "ai_mode": "free_rules",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_preflight_accepts_complete_deployment_configuration(tmp_path):
    result = run_preflight(_config(tmp_path))
    assert result["ready"] is True
    assert all(item["status"] != "fail" for item in result["checks"])
    assert len(result["manual_checks"]) >= 4


def test_preflight_blocks_weak_or_missing_server_token(tmp_path):
    for token in ("too-short", "a" * 48):
        result = run_preflight(_config(tmp_path, api_token=token))
        assert result["ready"] is False
        assert next(x for x in result["checks"] if x["name"] == "api_token")["status"] == "fail"
        assert token not in str(result)


def test_preflight_blocks_http_and_missing_public_url(tmp_path):
    for url in ("http://syntra.example", ""):
        result = run_preflight(_config(tmp_path, public_base_url=url))
        assert result["ready"] is False
        assert next(x for x in result["checks"] if x["name"] == "public_base_url")["status"] == "fail"


def test_preflight_blocks_relative_storage_paths(tmp_path):
    result = run_preflight(_config(
        tmp_path, memory_db="data/memory.sqlite3", backup_dir="data/backups"
    ))
    assert result["ready"] is False
    names = {x["name"]: x["status"] for x in result["checks"]}
    assert names["persistent_database_path"] == "fail"
    assert names["backup_location"] == "fail"


def test_preflight_blocks_disabled_or_invalid_backup_schedule(tmp_path):
    result = run_preflight(_config(tmp_path, backup_interval_seconds=0))
    assert result["ready"] is False
    assert next(x for x in result["checks"] if x["name"] == "scheduled_backups")["status"] == "fail"


def test_preflight_warns_when_external_ai_provider_is_enabled(tmp_path):
    result = run_preflight(_config(tmp_path, ai_mode="gemini"))
    assert result["ready"] is True
    assert next(x for x in result["checks"] if x["name"] == "ai_provider_mode")["status"] == "warning"


def test_preflight_rejects_backup_directory_inside_live_database_directory(tmp_path):
    config = _config(tmp_path)
    config.backup_dir = str((tmp_path / "persistent" / "app" / "backups"))
    result = run_preflight(config)
    assert result["ready"] is False
    assert next(x for x in result["checks"] if x["name"] == "backup_location")["status"] == "fail"


def test_preflight_rejects_backup_directory_that_contains_database_directory(tmp_path):
    config = _config(tmp_path)
    config.backup_dir = str(tmp_path / "persistent")
    result = run_preflight(config)
    assert result["ready"] is False
    assert next(x for x in result["checks"] if x["name"] == "backup_location")["status"] == "fail"
