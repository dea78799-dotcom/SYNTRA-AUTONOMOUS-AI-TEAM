from syntra_team.scanner import scan_public_repository


def fake_github(url):
    if url.endswith("/repos/example/project"):
        return {"private": False, "default_branch": "main"}
    if "/git/trees/" in url:
        return {"truncated": False, "tree": [
            {"path": "README.md", "type": "blob"},
            {"path": ".gitignore", "type": "blob"},
            {"path": "LICENSE", "type": "blob"},
            {"path": ".github/workflows/tests.yml", "type": "blob"},
            {"path": "tests/test_app.py", "type": "blob"},
            {"path": "src/app.py", "type": "blob"},
            {"path": ".env.example", "type": "blob"},
        ]}
    raise AssertionError(url)


def test_scanner_reports_clean_repository_structure():
    report = scan_public_repository("example/project", get_json=fake_github)
    assert report.repository == "example/project"
    assert report.file_count == 7
    assert report.findings == []
    assert "No findings" in report.to_markdown()


def test_scanner_flags_tracked_env_file_without_reading_contents():
    def fake(url):
        if url.endswith("/repos/example/project"):
            return {"private": False, "default_branch": "main"}
        return {"truncated": False, "tree": [
            {"path": "README.md", "type": "blob"},
            {"path": ".gitignore", "type": "blob"},
            {"path": "LICENSE", "type": "blob"},
            {"path": ".env", "type": "blob"},
        ]}
    report = scan_public_repository("example/project", get_json=fake)
    assert any(item.code == "ENV_FILE_TRACKED" and item.severity == "critical" for item in report.findings)


def test_scanner_rejects_private_repository():
    def fake(url):
        return {"private": True}
    try:
        scan_public_repository("example/project", get_json=fake)
    except ValueError as exc:
        assert "Private repositories" in str(exc)
    else:
        raise AssertionError("Private repositories must be rejected")


def test_scanner_validates_repository_name():
    try:
        scan_public_repository("https://example.com", get_json=fake_github)
    except ValueError as exc:
        assert "owner/name" in str(exc)
    else:
        raise AssertionError("Invalid repository identifier must be rejected")
