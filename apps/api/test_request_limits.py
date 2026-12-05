from __future__ import annotations

import asyncio

from request_limits import UploadBodyLimitMiddleware


def test_upload_body_limit_rejects_large_content_length_before_app() -> None:
    called = False
    sent = []

    async def app(scope, receive, send):
        nonlocal called
        called = True

    async def receive():
        raise AssertionError("oversized request should be rejected before reading the body")

    async def send(message):
        sent.append(message)

    middleware = UploadBodyLimitMiddleware(app, max_bytes=10)
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/v1/assignments/abc/files",
        "headers": [(b"content-length", b"11")],
    }
    asyncio.run(middleware(scope, receive, send))
    assert called is False
    assert sent[0]["status"] == 413


def test_upload_body_limit_counts_chunked_requests_before_multipart_parser() -> None:
    called = False
    sent = []
    chunks = iter([
        {"type": "http.request", "body": b"123456", "more_body": True},
        {"type": "http.request", "body": b"78901", "more_body": True},
    ])

    async def app(scope, receive, send):
        nonlocal called
        called = True

    async def receive():
        return next(chunks)

    async def send(message):
        sent.append(message)

    middleware = UploadBodyLimitMiddleware(app, max_bytes=10)
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/v1/assignments/abc/files",
        "headers": [],
    }
    asyncio.run(middleware(scope, receive, send))
    assert called is False
    assert sent[0]["status"] == 413
