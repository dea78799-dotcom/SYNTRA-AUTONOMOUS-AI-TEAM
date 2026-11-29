from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from syntra_team.main import app
from syntra_team.security import require_api_token


def test_every_api_route_declares_bearer_authentication():
    api_routes = [
        route for route in app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api/")
    ]
    assert api_routes
    for route in api_routes:
        dependencies = {dependency.call for dependency in route.dependant.dependencies}
        assert require_api_token in dependencies, route.path


def test_invalid_bearer_token_is_rejected():
    with TestClient(app, headers={"Authorization": "Bearer invalid-token"}) as client:
        response = client.get("/api/team")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_security_headers_are_present_on_health_dashboard_and_api():
    with TestClient(app) as client:
        responses = [
            client.get("/health"),
            client.get("/dashboard"),
            client.get("/api/team"),
        ]
    for response in responses:
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "camera=()" in response.headers["permissions-policy"]
    assert responses[1].headers["cache-control"] == "no-store"
    assert responses[2].headers["cache-control"] == "no-store"


def test_missing_server_token_fails_closed(monkeypatch):
    from syntra_team.config import settings

    monkeypatch.setattr(settings, "api_token", "")
    with TestClient(app) as client:
        response = client.get("/api/team")
    assert response.status_code == 503
