import pytest

from syntra_team.orchestrator import create_orchestration_plan
from syntra_team.task_store import TaskStore


def test_task_plan_persists_and_starts_pending(tmp_path):
    path = tmp_path / "team.sqlite3"
    saved = TaskStore(path).create_plan(create_orchestration_plan("Build a responsive website"))
    loaded = TaskStore(path).get_plan(saved["id"])
    assert loaded is not None
    assert loaded["tasks"]
    assert all(task["status"] == "pending" for task in loaded["tasks"])


def test_task_status_requires_reviewer_and_valid_transition(tmp_path):
    store = TaskStore(tmp_path / "team.sqlite3")
    plan = store.create_plan(create_orchestration_plan("Build a responsive website"))
    task = plan["tasks"][0]
    with pytest.raises(ValueError, match="reviewer"):
        store.update_status(task["id"], "in_progress", " ")
    assert store.update_status(task["id"], "in_progress", "human")["status"] == "in_progress"
    assert store.update_status(task["id"], "completed", "human")["status"] == "completed"
    with pytest.raises(ValueError, match="not allowed"):
        store.update_status(task["id"], "pending", "human")


def test_task_cannot_complete_before_dependencies(tmp_path):
    store = TaskStore(tmp_path / "team.sqlite3")
    tasks = store.create_plan(create_orchestration_plan("Build a responsive website"))["tasks"]
    dependent = next(task for task in tasks if task["depends_on"])
    store.update_status(dependent["id"], "in_progress", "human")
    with pytest.raises(ValueError, match="dependencies"):
        store.update_status(dependent["id"], "completed", "human")


def test_knowledge_is_hidden_until_human_approval(tmp_path):
    from syntra_team.memory import SharedMemory

    path = tmp_path / "team.sqlite3"
    store, memory = TaskStore(path), SharedMemory(path)
    proposal = store.propose_knowledge("Use Python 3.11.", "research")
    assert memory.context_for("developer")["shared_notes"] == []
    result = store.review_knowledge(proposal["id"], "approved", "human")
    assert result["status"] == "approved"
    assert memory.context_for("security")["shared_notes"][0]["note"] == "Use Python 3.11."


def test_rejected_knowledge_is_not_shared(tmp_path):
    from syntra_team.memory import SharedMemory

    path = tmp_path / "team.sqlite3"
    store, memory = TaskStore(path), SharedMemory(path)
    proposal = store.propose_knowledge("Unverified statement.", "agent")
    store.review_knowledge(proposal["id"], "rejected", "human")
    assert memory.context_for("ceo")["shared_notes"] == []


def test_knowledge_proposal_cannot_be_reviewed_twice(tmp_path):
    store = TaskStore(tmp_path / "team.sqlite3")
    proposal = store.propose_knowledge("A verified fact.", "human")
    store.review_knowledge(proposal["id"], "approved", "reviewer")
    with pytest.raises(ValueError, match="already been reviewed"):
        store.review_knowledge(proposal["id"], "rejected", "reviewer")


def test_task_and_knowledge_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from syntra_team import main
    from syntra_team.memory import SharedMemory

    path = tmp_path / "api.sqlite3"
    monkeypatch.setattr(main, "memory_store", SharedMemory(path))
    monkeypatch.setattr(main, "task_store", TaskStore(path))
    with TestClient(main.app, headers={"Authorization": "Bearer test-token"}) as client:
        response = client.post("/api/tasks/plans", json={"goal": "Build a responsive website"})
        assert response.status_code == 200
        plan = response.json()["plan"]
        task_id = plan["tasks"][0]["id"]
        task_update = client.patch(f"/api/tasks/{task_id}", json={
            "status": "in_progress", "approved_by": "spoofed-user"
        })
        assert task_update.status_code == 200
        assert task_update.json()["task"]["updated_by"] == "shared_bearer_token"
        assert task_update.json()["approval_basis"] == "valid_server_bearer_token"
        proposal = client.post("/api/memory/proposals", json={
            "note": "Use Python 3.11.", "proposed_by": "research"
        }).json()["proposal"]
        assert client.get("/api/memory/context/developer").json()["shared_notes"] == []
        reviewed = client.patch(f"/api/memory/proposals/{proposal['id']}", json={
            "decision": "approved", "reviewed_by": "human"
        })
        assert reviewed.status_code == 200
        assert reviewed.json()["visible_to_agents"] is True
        assert reviewed.json()["proposal"]["reviewed_by"] == "shared_bearer_token"
        assert client.get("/api/memory/context/developer").json()["shared_notes"][0]["note"] == "Use Python 3.11."
