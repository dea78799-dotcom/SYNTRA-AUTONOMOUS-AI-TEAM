"""Per-process API abuse controls with bounded in-memory state."""
from time import monotonic

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class RateLimitTracker:
    """Fixed-window limiter; state is bounded to avoid unbounded key growth."""

    def __init__(self, limit: int = 60, window_seconds: int = 60, max_keys: int = 10000):
        self.limit = limit
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._buckets: dict[str, tuple[float, int]] = {}

    def allow(self, key: str, now: float | None = None) -> tuple[bool, int]:
        current = monotonic() if now is None else now
        bucket = self._buckets.get(key)
        if bucket is None or current - bucket[0] >= self.window_seconds:
            if bucket is None and len(self._buckets) >= self.max_keys:
                cutoff = current - self.window_seconds
                self._buckets = {
                    item: value for item, value in self._buckets.items()
                    if current - value[0] < self.window_seconds
                }
                if len(self._buckets) >= self.max_keys:
                    return False, self.window_seconds
            self._buckets[key] = (current, 1)
            return True, self.window_seconds
        started, count = bucket
        if count >= self.limit:
            return False, max(1, int(self.window_seconds - (current - started)))
        self._buckets[key] = (started, count + 1)
        return True, max(1, int(self.window_seconds - (current - started)))


class AbuseProtectionMiddleware(BaseHTTPMiddleware):
    """Limit API request rate and declared body size before route processing."""

    def __init__(self, app, requests_per_minute: int = 60, max_body_bytes: int = 1_048_576):
        super().__init__(app)
        self.max_body_bytes = max_body_bytes
        self.limiter = RateLimitTracker(limit=requests_per_minute)

    async def dispatch(self, request, call_next):
        if request.url.path.startswith("/api/"):
            if request.method in {"POST", "PUT", "PATCH"}:
                raw_length = request.headers.get("content-length")
                if raw_length is None:
                    return JSONResponse(
                        status_code=411,
                        content={"detail": "Content-Length is required for API request bodies."},
                    )
                try:
                    body_length = int(raw_length)
                except ValueError:
                    return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length."})
                if body_length < 0:
                    return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length."})
                if body_length > self.max_body_bytes:
                    return JSONResponse(status_code=413, content={"detail": "Request body exceeds the 1 MiB limit."})

            client = request.client.host if request.client else "unknown"
            allowed, retry_after = self.limiter.allow(client)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "API request rate limit exceeded. Try again later."},
                    headers={"Retry-After": str(retry_after)},
                )
        return await call_next(request)
