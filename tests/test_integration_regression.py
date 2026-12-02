"""End-to-end API regression tests for protected workflows."""
from fastapi.testclient import TestClient

from syntra_team import main
from syntra_team.memory import SharedMemory
from syntra_team.task_store import TaskStore


def _isolated_client(monkeypatch, tmp_path):
    path = tmp_path / "integration.sqlite3"
    monkeypatch.setattr(main, "memory_store", SharedMemory(path))
    monkeypatch.setattr(main, "task_store", TaskStore(path))
    return TestClient(
        main.app,
        headers={"Authorization": "Bearer test-token"},
    )


def _complete_task(client, task_id):
    response = client.get("/api/tasks")
    assert response.status_code == 200
    task = next(item for item in response.json()["items"] if item["id"] == task_id)
    if task["status"] == "completed":
        return
    for dependency_id in task["depends_on"]:
        _complete_task(client, dependency_id)
    if task["status"] == "pending":
        response = client.patch(
            f"/api/tasks/{task_id}",
            json={"status": "in_progress"},
        )
        assert response.status_code == 200
    response = client.patch(
        f"/api/tasks/{task_id}",
        json={"status": "completed"},
    )
    assert response.status_code == 200


def test_task_api_enforces_dependency_order_end_to_end(monkeypatch, tmp_path):
    with _isolated_client(monkeypatch, tmp_path) as client:
        created = client.post(
            "/api/tasks/plans",
            json={"goal": "Build and verify a secure project workflow"},
        )
        assert created.status_code == 200
        plan = created.json()["plan"]
        assert all(task["status"] == "pending" for task in plan["tasks"])

        dependent = next(task for task in plan["tasks"] if task["depends_on"])
        started = client.patch(
            f"/api/tasks/{dependent['id']}",
            json={"status": "in_progress"},
        )
        assert started.status_code == 200

        blocked = client.patch(
            f"/api/tasks/{dependent['id']}",
            json={"status": "completed"},
        )
        assert blocked.status_code == 400
        assert "dependencies" in blocked.json()["detail"]

        for dependency_id in dependent["depends_on"]:
            _complete_task(client, dependency_id)

        completed = client.patch(
            f"/api/tasks/{dependent['id']}",
            json={"status": "completed"},
        )
        assert completed.status_code == 200
        assert completed.json()["task"]["status"] == "completed"
        assert completed.json()["task"]["updated_by"] == "shared_bearer_token"


def test_knowledge_api_requires_approval_before_shared_visibility(monkeypatch, tmp_path):
    with _isolated_client(monkeypatch, tmp_path) as client:
        proposed = client.post(
            "/api/memory/proposals",
            json={"note": "Only verified facts enter shared memory.", "proposed_by": "research"},
        )
        assert proposed.status_code == 200
        proposal_id = proposed.json()["proposal"]["id"]
        assert proposed.json()["visible_to_agents"] is False
        assert client.get("/api/memory/context/ceo").json()["shared_notes"] == []

        approved = client.patch(
            f"/api/memory/proposals/{proposal_id}",
            json={"decision": "approved", "decision_note": "Verified"},
        )
        assert approved.status_code == 200
        assert approved.json()["visible_to_agents"] is True
        assert approved.json()["proposal"]["reviewed_by"] == "shared_bearer_token"
        notes = client.get("/api/memory/context/security").json()["shared_notes"]
        assert any(note["note"] == "Only verified facts enter shared memory." for note in notes)

        repeated = client.patch(
            f"/api/memory/proposals/{proposal_id}",
            json={"decision": "rejected"},
        )
        assert repeated.status_code == 400


def test_protected_api_fails_closed_when_server_token_is_unset(monkeypatch):
    monkeypatch.setattr(main.settings, "api_token", "")
    with TestClient(main.app) as client:
        response = client.get("/api/team")
    assert response.status_code == 503
    assert response.json()["detail"] == "API access is disabled until SYNTRA_API_TOKEN is configured."
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_invalid_bearer_token_is_rejected_with_security_headers(monkeypatch, tmp_path):
    with _isolated_client(monkeypatch, tmp_path) as client:
        response = client.get(
            "/api/team",
            headers={"Authorization": "Bearer incorrect-token"},
        )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
