from datetime import datetime, timedelta, timezone

import pytest

from syntra_team.memory import SharedMemory, validate_summary


BASE = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_all_agents_read_the_same_shared_memory(tmp_path):
    memory = SharedMemory(tmp_path / "memory.sqlite3")
    note = memory.add_shared_note("Project uses free_rules mode.", created_by="human", now=BASE)
    memory.add_event("build", "Created task router.\nAdded dependency validation.",
                     created_by="developer", now=BASE)

    research = memory.context_for("research", now=BASE)
    security = memory.context_for("security", now=BASE)

    assert research["shared_notes"] == security["shared_notes"]
    assert research["recent_events"] == security["recent_events"]
    assert research["shared_notes"][0]["id"] == note["id"]
    assert research["memory_scope"] == "shared_by_all_10_roles"


def test_event_stays_in_working_memory_until_24_hours(tmp_path):
    memory = SharedMemory(tmp_path / "memory.sqlite3")
    memory.add_event("test", "Added a test.\nVerified the result.", now=BASE)

    before_expiry = memory.context_for("qa_reviewer", now=BASE + timedelta(hours=23, minutes=59))
    assert len(before_expiry["recent_events"]) == 1
    assert memory.status(now=BASE + timedelta(hours=23, minutes=59))["archived_events"] == 0


def test_event_moves_to_archive_at_24_hours_without_losing_summary(tmp_path):
    memory = SharedMemory(tmp_path / "memory.sqlite3")
    event = memory.add_event("implementation", "Built shared memory.\nAdded SQLite persistence.",
                             now=BASE)

    moved = memory.archive_expired(now=BASE + timedelta(hours=24))
    assert moved == 1
    assert memory.context_for("developer", now=BASE + timedelta(hours=24))["recent_events"] == []
    archive = memory.list_archive()
    assert len(archive) == 1
    assert archive[0]["id"] == event["id"]
    assert archive[0]["summary"] == "Built shared memory.\nAdded SQLite persistence."


def test_archive_is_idempotent(tmp_path):
    memory = SharedMemory(tmp_path / "memory.sqlite3")
    memory.add_event("test", "Ran unit tests.\nAll checks passed.", now=BASE)
    later = BASE + timedelta(hours=25)
    assert memory.archive_expired(now=later) == 1
    assert memory.archive_expired(now=later) == 0
    assert memory.status()["archived_events"] == 1


@pytest.mark.parametrize("summary", [
    "Only one line",
    "one\ntwo\nthree\nfour\nfive\nsix",
    "",
])
def test_invalid_summary_line_count_is_rejected(summary):
    with pytest.raises(ValueError):
        validate_summary(summary)


def test_two_to_five_nonempty_lines_are_accepted():
    assert validate_summary("first\n\nsecond") == "first\nsecond"
    assert len(validate_summary("1\n2\n3\n4\n5").splitlines()) == 5


def test_working_memory_and_archive_survive_new_store_instance(tmp_path):
    path = tmp_path / "persistent.sqlite3"
    first = SharedMemory(path)
    first.add_shared_note("Shared note", now=BASE)
    first.add_event("activity", "One action.\nOne result.", now=BASE)

    second = SharedMemory(path)
    assert second.status(now=BASE)["shared_notes"] == 1
    assert len(second.context_for("business", now=BASE)["recent_events"]) == 1


def test_shared_memory_is_injected_into_all_nine_specialist_tasks(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from syntra_team import main

    store = SharedMemory(tmp_path / "api-memory.sqlite3")
    store.add_shared_note("Use SQLite for durable project memory.", now=BASE)
    monkeypatch.setattr(main, "memory_store", store)

    with TestClient(main.app, headers={"Authorization": "Bearer test-token"}) as client:
        response = client.post("/api/plan", json={"goal": "Review this project carefully"})

    assert response.status_code == 200
    tasks = response.json()["plan"]["tasks"]
    assert len(tasks) == 9
    assert all("Use SQLite for durable project memory." in task["description"] for task in tasks)


def test_orchestrator_receives_shared_memory_context():
    from syntra_team.orchestrator import create_orchestration_plan

    plan = create_orchestration_plan(
        "Build a responsive website",
        shared_memory_context="Keep all changes review-only."
    )
    assert all("Keep all changes review-only." in task.description for task in plan.tasks)
