import sqlite3

from fastapi.testclient import TestClient

from syntra_team.main import app, task_store
from syntra_team.abuse_protection import RateLimitTracker


def test_rate_limiter_allows_limit_then_blocks_until_window_resets():
    limiter = RateLimitTracker(limit=2, window_seconds=10)
    assert limiter.allow("client-a", now=100)[0] is True
    assert limiter.allow("client-a", now=101)[0] is True
    allowed, retry_after = limiter.allow("client-a", now=102)
    assert allowed is False
    assert retry_after == 8
    assert limiter.allow("client-a", now=110)[0] is True


def test_rate_limiter_bounds_unique_client_state():
    limiter = RateLimitTracker(limit=1, window_seconds=60, max_keys=2)
    assert limiter.allow("a", now=0)[0] is True
    assert limiter.allow("b", now=0)[0] is True
    assert limiter.allow("c", now=0)[0] is False
    assert len(limiter._buckets) == 2


def test_api_rejects_oversized_declared_body():
    with TestClient(app) as client:
        response = client.post(
            "/api/memory/shared",
            headers={"Authorization": "Bearer test-token"},
            content=b"x" * (1_048_577),
        )
    assert response.status_code == 413
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_api_rate_limit_returns_429_and_retry_after():
    from fastapi import FastAPI
    from starlette.testclient import TestClient
    from syntra_team.abuse_protection import AbuseProtectionMiddleware

    test_app = FastAPI()
    test_app.add_middleware(AbuseProtectionMiddleware, requests_per_minute=1)

    @test_app.get("/api/ping")
    async def ping():
        return {"ok": True}

    with TestClient(test_app) as client:
        assert client.get("/api/ping").status_code == 200
        response = client.get("/api/ping")

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0

def test_sqlite_errors_return_generic_service_unavailable(monkeypatch):
    def fail(*args, **kwargs):
        raise sqlite3.OperationalError("private database path or details")

    monkeypatch.setattr(task_store, "list_tasks", fail)
    with TestClient(app) as client:
        response = client.get("/api/tasks", headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 503
    assert response.json() == {"detail": "Storage temporarily unavailable."}
    assert "private database" not in response.text
