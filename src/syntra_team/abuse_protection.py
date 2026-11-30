"""Per-process API abuse controls with bounded in-memory state."""
from time import monotonic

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


class AbuseProtectionMiddleware:
    """Apply API rate limits and enforce the actual streamed request-body size."""

    def __init__(self, app, requests_per_minute: int = 60, max_body_bytes: int = 1_048_576):
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.limiter = RateLimitTracker(limit=requests_per_minute)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope.get("path", "").startswith("/api/"):
            await self.app(scope, receive, send)
            return

        if scope["method"] in {"POST", "PUT", "PATCH"}:
            length_values = [
                value for name, value in scope.get("headers", [])
                if name.lower() == b"content-length"
            ]
            if not length_values:
                await JSONResponse(
                    status_code=411,
                    content={"detail": "Content-Length is required for API request bodies."},
                )(scope, receive, send)
                return
            if len(length_values) != 1 or not length_values[0].isdigit():
                await JSONResponse(
                    status_code=400,
                    content={"detail": "Invalid Content-Length."},
                )(scope, receive, send)
                return
            if int(length_values[0]) > self.max_body_bytes:
                await JSONResponse(
                    status_code=413,
                    content={"detail": "Request body exceeds the 1 MiB limit."},
                )(scope, receive, send)
                return

        client = scope.get("client")
        client_ip = client[0] if client else "unknown"
        allowed, retry_after = self.limiter.allow(client_ip)
        if not allowed:
            await JSONResponse(
                status_code=429,
                content={"detail": "API request rate limit exceeded. Try again later."},
                headers={"Retry-After": str(retry_after)},
            )(scope, receive, send)
            return

        if scope["method"] not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            chunk = message.get("body", b"")
            if len(chunk) > self.max_body_bytes - len(body):
                await JSONResponse(
                    status_code=413,
                    content={"detail": "Request body exceeds the 1 MiB limit."},
                )(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        replayed = False

        async def replay_body():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return {"type": "http.disconnect"}

        await self.app(scope, replay_body, send)
