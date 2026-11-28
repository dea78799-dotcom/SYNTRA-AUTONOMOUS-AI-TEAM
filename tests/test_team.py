from fastapi.testclient import TestClient
from syntra_team.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_team_has_ten_workers_and_ceo():
    response = client.get("/api/team")
    assert response.status_code == 200
    body = response.json()
    assert body["total_agents"] == 11
    assert len(body["agents"]) == 10
