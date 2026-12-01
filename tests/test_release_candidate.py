"""Release-candidate integration contracts across the complete application."""
from fastapi.testclient import TestClient

from syntra_team import __version__, main
from syntra_team.agents import AGENTS
from syntra_team.memory import SharedMemory
from syntra_team.security import require_api_token
from syntra_team.task_store import TaskStore


def _client(monkeypatch, tmp_path):
    database = tmp_path / "release-candidate.sqlite3"
    monkeypatch.setattr(main, "memory_store", SharedMemory(database))
    monkeypatch.setattr(main, "task_store", TaskStore(database))
    return TestClient(main.app, headers={"Authorization": "Bearer test-token"})


def test_release_candidate_version_and_complete_ten_role_roster():
    assert __version__ == "0.9.3-rc.1"
    assert len(AGENTS) == 9
    assert {agent.key for agent in AGENTS} == {
        "research", "developer", "frontend", "backend", "database",
        "security", "qa_reviewer", "devops", "business",
    }


def test_every_api_route_requires_the_shared_bearer_dependency():
    api_routes = [
        route for route in main.app.routes
        if getattr(route, "path", "").startswith("/api/")
    ]
    assert api_routes
    for route in api_routes:
        assert any(
            dependency.call is require_api_token
            for dependency in route.dependant.dependencies
        ), f"Unprotected API route: {route.path}"


def test_health_and_dashboard_are_public_but_dashboard_has_current_version():
    with TestClient(main.app) as client:
        health = client.get("/health")
        dashboard = client.get("/dashboard")
        assert health.status_code == 200
        assert health.json()["version"] == __version__
        assert dashboard.status_code == 200
        assert "v0.9.3-rc.1" in dashboard.text


def test_plan_orchestration_memory_and_task_board_contracts(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        plan = client.post(
            "/api/plan",
            json={"goal": "Review the release candidate integration"},
        )
        assert plan.status_code == 200
        assert plan.json()["status"] == "planning_only"
        assert len(plan.json()["plan"]["tasks"]) == 9

        orchestration = client.post(
            "/api/orchestrate",
            json={"goal": "Review the release candidate integration"},
        )
        assert orchestration.status_code == 200
        assert orchestration.json()["status"] == "planned_not_executed"
        assert orchestration.json()["safety"]["tasks_executed"] is False
        assert orchestration.json()["safety"]["github_write"] is False

        saved = client.post(
            "/api/tasks/plans",
            json={"goal": "Track release candidate verification"},
        )
        assert saved.status_code == 200
        plan_id = saved.json()["plan"]["id"]
        assert client.get(f"/api/tasks/plans/{plan_id}").status_code == 200
        listed = client.get("/api/tasks?limit=50")
        assert listed.status_code == 200
        assert len(listed.json()["items"]) == len(saved.json()["plan"]["tasks"])

        note = client.post(
            "/api/memory/shared",
            json={"note": "Release candidate checks are review-only."},
        )
        assert note.status_code == 200
        event = client.post(
            "/api/memory/events",
            json={
                "category": "release_candidate",
                "summary": "Integration test recorded.\nNo external actions performed.",
            },
        )
        assert event.status_code == 200
        assert client.get("/api/memory/status").status_code == 200
        assert client.get("/api/memory/archive?limit=10").status_code == 200
        context = client.get("/api/memory/context/ceo")
        assert context.status_code == 200
        assert any(
            item["note"] == "Release candidate checks are review-only."
            for item in context.json()["shared_notes"]
        )
        assert client.get("/api/memory/context/not-a-role").status_code == 404


def test_ai_status_and_dashboard_read_contract_are_secret_safe(monkeypatch, tmp_path):
    with _client(monkeypatch, tmp_path) as client:
        status = client.get("/api/ai/status")
        assert status.status_code == 200
        body = status.json()
        assert body["mode"] == "free_rules"
        assert body["external_calls_enabled"] is False
        assert body["api_key_exposed"] is False
        assert "api_key" not in body
        assert "token" not in body
        assert client.get("/api/team").json()["total_agents"] == 10
