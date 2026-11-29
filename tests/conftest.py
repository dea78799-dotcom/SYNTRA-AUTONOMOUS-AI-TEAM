"""Shared test configuration."""
import os

# Test-only credential; never used by production deployments.
os.environ.setdefault("SYNTRA_API_TOKEN", "test-token")
