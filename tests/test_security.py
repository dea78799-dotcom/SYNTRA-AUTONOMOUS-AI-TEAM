from fastapi.testclient import TestClient

from syntra_team.main import app


def test_every_api_route_rejects_requests_without_bearer_token():
    cases = [
        ("GET", "/api/team", None),
        ("POST", "/api/plan", {"goal": "test"}),
        ("POST", "/api/run", {"goal": "test"}),
        ("GET", "/api/ai/status", None),
        ("POST", "/api/orchestrate", {"goal": "test"}),
        ("POST", "/api/tasks/plans", {"goal": "test"}),
        ("GET", "/api/tasks", None),
        ("GET", "/api/tasks/plans/not-real", None),
        ("PATCH", "/api/tasks/not-real", {"status": "in_progress"}),
        ("POST", "/api/memory/proposals", {"note": "test"}),
        ("GET", "/api/memory/proposals", None),
        ("PATCH", "/api/memory/proposals/not-real", {"decision": "approved"}),
        ("GET", "/api/memory/context/ceo", None),
        ("GET", "/api/memory/status", None),
        ("GET", "/api/memory/archive", None),
        ("POST", "/api/memory/shared", {"note": "test"}),
        ("POST", "/api/memory/events", {
            "category": "test", "summary": "First line.\\nSecond line."
        }),
        ("GET", "/api/scan/example/repo", None),
        ("POST", "/api/proposals/example/repo", None),
    ]
    with TestClient(app) as client:
        for method, path, payload in cases:
            response = client.request(method, path, json=payload)
            assert response.status_code == 401, (method, path, response.text)


def test_public_health_and_dashboard_do_not_return_private_data():
    with TestClient(app) as client:
        health = client.get("/health")
        dashboard = client.get("/dashboard")
    assert health.status_code == 200
    assert set(health.json()) == {"status", "version", "mode"}
    assert dashboard.status_code == 200
    assert "localStorage" not in dashboard.text
    assert "sessionStorage" not in dashboard.text
    assert "window.prompt" in dashboard.text


def test_task_and_knowledge_audit_actor_comes_from_server(tmp_path, monkeypatch):
    from syntra_team import main
    from syntra_team.memory import SharedMemory
    from syntra_team.task_store import TaskStore

    path = tmp_path / "security.sqlite3"
    monkeypatch.setattr(main, "memory_store", SharedMemory(path))
    monkeypatch.setattr(main, "task_store", TaskStore(path))
    client = TestClient(app, headers={"Authorization": "Bearer test-token"})

    plan_response = client.post("/api/tasks/plans", json={"goal": "Review security"})
    assert plan_response.status_code == 200
    task_id = plan_response.json()["plan"]["tasks"][0]["id"]
    task_response = client.patch(
        f"/api/tasks/{task_id}",
        json={"status": "in_progress", "approved_by": "forged-user"},
    )
    assert task_response.status_code == 200
    assert task_response.json()["task"]["updated_by"] == "shared_bearer_token"

    proposal = client.post(
        "/api/memory/proposals",
        json={"note": "Verified security rule", "proposed_by": "research"},
    ).json()["proposal"]
    review = client.patch(
        f"/api/memory/proposals/{proposal['id']}",
        json={"decision": "approved", "reviewed_by": "forged-user"},
    )
    assert review.status_code == 200
    assert review.json()["proposal"]["reviewed_by"] == "shared_bearer_token"
