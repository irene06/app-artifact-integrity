from __future__ import annotations

import json
import time
from collections import OrderedDict, deque
from math import ceil
from threading import Lock

from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_REQUEST_BODY_BYTES = 1_048_576
RATE_LIMIT_REQUESTS = 60
RATE_LIMIT_WINDOW_SECONDS = 60
_MAX_TRACKED_CLIENTS = 10_000


class SlidingWindowRateLimiter:
    def __init__(
        self,
        max_requests: int = RATE_LIMIT_REQUESTS,
        window_seconds: int = RATE_LIMIT_WINDOW_SECONDS,
    ) -> None:
        if max_requests <= 0 or window_seconds <= 0:
            raise ValueError("Los límites de frecuencia deben ser positivos.")

        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._requests: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = Lock()

    def retry_after(self, client_key: str) -> int | None:
        now = time.monotonic()
        window_start = now - self._window_seconds

        with self._lock:
            requests = self._requests.get(client_key)
            if requests is None:
                if len(self._requests) >= _MAX_TRACKED_CLIENTS:
                    self._requests.popitem(last=False)
                requests = deque()
                self._requests[client_key] = requests
            else:
                self._requests.move_to_end(client_key)

            while requests and requests[0] <= window_start:
                requests.popleft()

            if len(requests) >= self._max_requests:
                return max(
                    1,
                    ceil(requests[0] + self._window_seconds - now),
                )

            requests.append(now)
            return None


class RequestProtectionMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        max_request_body_bytes: int = MAX_REQUEST_BODY_BYTES,
        rate_limit_requests: int = RATE_LIMIT_REQUESTS,
        rate_limit_window_seconds: int = RATE_LIMIT_WINDOW_SECONDS,
    ) -> None:
        if max_request_body_bytes <= 0:
            raise ValueError("El límite del cuerpo de solicitud debe ser positivo.")

        self.app = app
        self.max_request_body_bytes = max_request_body_bytes
        self._body_too_large_detail = (
            "El cuerpo de la solicitud supera el límite de "
            f"{max_request_body_bytes} bytes."
        )
        self.rate_limiter = SlidingWindowRateLimiter(
            max_requests=rate_limit_requests,
            window_seconds=rate_limit_window_seconds,
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        retry_after = self._check_rate_limit(scope)
        if retry_after is not None:
            await self._send_error(
                send,
                429,
                "Límite de solicitudes alcanzado. Inténtalo más tarde.",
                retry_after=retry_after,
            )
            return

        content_length = self._content_length(scope)
        if content_length == -1:
            await self._send_error(send, 400, "Content-Length no válido.")
            return
        if content_length is not None and content_length > self.max_request_body_bytes:
            await self._send_error(send, 413, self._body_too_large_detail)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue

            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_request_body_bytes:
                await self._send_error(send, 413, self._body_too_large_detail)
                return

            body.extend(chunk)
            if not message.get("more_body", False):
                break

        body_bytes = bytes(body)
        body_sent = False

        async def replay_body() -> Message:
            nonlocal body_sent
            if body_sent:
                return {"type": "http.disconnect"}

            body_sent = True
            return {
                "type": "http.request",
                "body": body_bytes,
                "more_body": False,
            }

        await self.app(scope, replay_body, send)

    def _check_rate_limit(self, scope: Scope) -> int | None:
        path = scope.get("path", "")
        method = scope.get("method", "")
        is_hash_request = method == "POST" and path == "/api/v1/hash/text"
        is_mcp_request = path == "/mcp" or path.startswith("/mcp/")
        if not is_hash_request and not is_mcp_request:
            return None

        client = scope.get("client")
        client_key = str(client[0]) if client else "unknown"
        return self.rate_limiter.retry_after(client_key)

    def _content_length(self, scope: Scope) -> int | None:
        values = [
            value
            for name, value in scope["headers"]
            if name.lower() == b"content-length"
        ]
        if not values:
            return None
        if len(values) != 1 or not values[0].isdigit():
            return -1
        return int(values[0])

    async def _send_error(
        self,
        send: Send,
        status_code: int,
        detail: str,
        *,
        retry_after: int | None = None,
    ) -> None:
        body = json.dumps({"detail": detail}).encode("utf-8")
        headers = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode("ascii")),
        ]
        if retry_after is not None:
            headers.append((b"retry-after", str(retry_after).encode("ascii")))

        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": headers,
            }
        )
        await send({"type": "http.response.body", "body": body})
