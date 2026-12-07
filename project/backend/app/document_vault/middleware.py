"""Bound total multipart request bodies before Starlette spools uploaded files."""

import json
import re

from .storage import MAX_UPLOAD_BYTES

_AMENDMENT_PATH = re.compile(r"^/api/documents/[^/]+/versions$")
_BODY_LIMIT = MAX_UPLOAD_BYTES + 1024 * 1024
_TOO_LARGE = json.dumps({"detail": "upload_too_large"}).encode("utf-8")
_INVALID_LENGTH = json.dumps({"detail": "invalid_content_length"}).encode("utf-8")


class DocumentUploadLimitMiddleware:
    def __init__(self, app, max_body_size=_BODY_LIMIT):
        self.app = app
        self.max_body_size = max_body_size

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if path != "/api/documents" and not _AMENDMENT_PATH.fullmatch(path):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            if not content_length.isdigit():
                await self._send_error(send, 400, _INVALID_LENGTH)
                return
            if int(content_length) > self.max_body_size:
                await self._send_error(send, 413, _TOO_LARGE)
                return

        total = 0
        too_large = False
        error_body_sent = False

        async def bounded_receive():
            nonlocal total, too_large
            message = await receive()
            if message["type"] == "http.request":
                total += len(message.get("body", b""))
                if total > self.max_body_size:
                    too_large = True
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        async def bounded_send(message):
            nonlocal error_body_sent
            if too_large and message["type"] == "http.response.start":
                await send({
                    "type": "http.response.start",
                    "status": 413,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(_TOO_LARGE)).encode("ascii")),
                    ],
                })
                return
            if too_large and message["type"] == "http.response.body":
                if not error_body_sent:
                    error_body_sent = True
                    await send({"type": "http.response.body", "body": _TOO_LARGE})
                return
            await send(message)

        await self.app(scope, bounded_receive, bounded_send)

    @staticmethod
    async def _send_error(send, status_code, body):
        await send({
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body})
