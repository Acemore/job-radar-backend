import math
import time
from collections import deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response
from starlette.types import ASGIApp


def get_client_address(request: Request) -> str:
    x_forwarded_for = request.headers.get("x-forwarded-for")

    if x_forwarded_for:
        client_ip = x_forwarded_for.split(",", 1)[0].strip()

        if client_ip:
            return client_ip

    if request.client is None:
        return "unknown"

    return request.client.host


class SlidingWindow:
    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str], deque[float]] = {}

    def check(
        self, key: tuple[str, str], limit: int, window_seconds: int
    ) -> int | None:
        now = time.monotonic()
        queue = self._buckets.get(key, deque())

        while len(queue) != 0 and now - queue[0] >= window_seconds:
            queue.popleft()

        if len(queue) >= limit:
            retry_after = max(1, math.ceil(window_seconds - (now - queue[0])))
            return retry_after

        queue.append(now)
        self._buckets[key] = queue

        return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        limit: int,
        window_seconds: int,
        limiter: SlidingWindow | None = None,
    ) -> None:
        self._limit = limit
        self._window_seconds = window_seconds
        self._limiter = limiter or SlidingWindow()

        super().__init__(app)

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        path = request.url.path

        if not path.startswith("/api/"):
            return await call_next(request)

        if path == "/api/vacancies/export":
            bucket_name = "export"
            limit = max(1, self._limit // 12)
        else:
            bucket_name = "api"
            limit = self._limit

        client_ip = get_client_address(request)

        retry_after = self._limiter.check(
            (client_ip, bucket_name), limit, self._window_seconds
        )

        if retry_after is not None:
            return JSONResponse(
                content={"detail": "Too Many Requests"},
                status_code=429,
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
