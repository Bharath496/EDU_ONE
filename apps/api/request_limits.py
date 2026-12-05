"""Bound upload request bodies before Starlette parses multipart form data."""
from __future__ import annotations

import re
from typing import Any, Awaitable, Callable

ASGIApp = Callable[[dict[str, Any], Callable, Callable], Awaitable[None]]
UPLOAD_PATH = re.compile(r"^/v1/assignments/[^/]+/files$")


class UploadBodyLimitMiddleware:
    """Buffer a bounded upload body before passing it to multipart parsing."""

    def __init__(self, app: ASGIApp, max_bytes: int = 12 * 1024 * 1024) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        if (
            scope.get("type") != "http"
            or scope.get("method") != "POST"
            or not UPLOAD_PATH.fullmatch(scope.get("path", ""))
        ):
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        declared_length = headers.get(b"content-length")
        if declared_length:
            try:
                if int(declared_length) > self.max_bytes:
                    await self._too_large(send)
                    return
            except ValueError:
                pass

        messages: list[dict[str, Any]] = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                messages.append(message)
                continue
            total += len(message.get("body", b""))
            if total > self.max_bytes:
                await self._too_large(send)
                return
            messages.append(message)
            if not message.get("more_body", False):
                break

        index = 0

        async def replay_receive() -> dict[str, Any]:
            nonlocal index
            if index < len(messages):
                message = messages[index]
                index += 1
                return message
            return {"type": "http.disconnect"}

        await self.app(scope, replay_receive, send)

    async def _too_large(self, send: Callable) -> None:
        body = b'{"detail":"Upload request body exceeds the 12 MiB limit"}'
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body})
