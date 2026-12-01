import json

import pytest

from syntra_team import cli


class FakeReport:
    def to_markdown(self):
        return "# scan report"

    def to_dict(self):
        return {"repository": "example/project", "findings": []}


def test_cli_markdown_output_uses_read_only_scanner(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(cli, "scan_public_repository", lambda repo: calls.append(repo) or FakeReport())
    monkeypatch.setattr("sys.argv", ["syntra-scan", "example/project", "--format", "markdown"])
    assert cli.main() == 0
    assert calls == ["example/project"]
    assert capsys.readouterr().out.strip() == "# scan report"


def test_cli_json_output_is_valid_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "scan_public_repository", lambda _repo: FakeReport())
    monkeypatch.setattr("sys.argv", ["syntra-scan", "example/project", "--format", "json"])
    assert cli.main() == 0
    assert json.loads(capsys.readouterr().out) == {
        "repository": "example/project",
        "findings": [],
    }


def test_cli_rejects_unknown_output_format(monkeypatch):
    monkeypatch.setattr("sys.argv", ["syntra-scan", "example/project", "--format", "xml"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2

def test_scheduled_scan_workflow_uses_current_actions_and_cli():
    from pathlib import Path

    workflow = Path(".github/workflows/scheduled-scan.yml").read_text(encoding="utf-8")
    assert "actions/checkout@v6" in workflow
    assert "actions/setup-python@v6" in workflow
    assert "python -m syntra_team.cli" in workflow
    assert "--format markdown" in workflow
