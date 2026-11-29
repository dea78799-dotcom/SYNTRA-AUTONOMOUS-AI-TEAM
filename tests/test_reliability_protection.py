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


def test_api_requires_content_length_for_body():
    from starlette.testclient import TestClient as StarletteTestClient

    class ChunkedBodyClient(StarletteTestClient):
        pass

    # The middleware's no-length branch is covered directly through ASGI scope.
    from syntra_team.abuse_protection import AbuseProtectionMiddleware
    from starlette.responses import Response

    async def endpoint(scope, receive, send):
        await Response("ok")(scope, receive, send)

    middleware = AbuseProtectionMiddleware(endpoint)
    scope = {
        "type": "http", "method": "POST", "path": "/api/memory/shared",
        "headers": [], "query_string": b"", "server": ("test", 80),
        "client": ("test-client", 1234), "scheme": "http",
    }
    messages = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    import asyncio
    asyncio.run(middleware(scope, receive, send))
    assert messages[0]["status"] == 411


def test_sqlite_errors_return_generic_service_unavailable(monkeypatch):
    def fail(*args, **kwargs):
        raise sqlite3.OperationalError("private database path or details")

    monkeypatch.setattr(task_store, "list_tasks", fail)
    with TestClient(app) as client:
        response = client.get("/api/tasks", headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 503
    assert response.json() == {"detail": "Storage temporarily unavailable."}
    assert "private database" not in response.text
