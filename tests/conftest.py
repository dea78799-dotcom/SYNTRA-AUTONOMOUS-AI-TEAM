"""Shared test configuration."""
import os

import pytest

# Test-only credential; never used by production deployments.
os.environ.setdefault("SYNTRA_API_TOKEN", "test-token")


@pytest.fixture(autouse=True)
def reset_application_rate_limiter():
    """Keep API rate-limit state isolated between independent test cases."""
    from syntra_team.abuse_protection import AbuseProtectionMiddleware
    from syntra_team.main import app

    layer = app.middleware_stack
    while layer is not None:
        if isinstance(layer, AbuseProtectionMiddleware):
            layer.limiter._buckets.clear()
            break
        layer = getattr(layer, "app", None)
    yield
