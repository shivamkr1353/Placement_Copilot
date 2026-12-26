import asyncio
import json
import logging
from datetime import UTC, datetime
from http import HTTPMethod
from time import perf_counter
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .errors import error_response

logger = logging.getLogger("copilot")
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


def log_event(event: str, **fields: object) -> None:
    level = logging.ERROR if fields.get("error_code") else logging.INFO
    logger.log(
        level,
        json.dumps(
            {"timestamp": datetime.now(UTC).isoformat(), "event": event, **fields}
        ),
    )


class RequestMiddleware:
    def __init__(self, app: ASGIApp, timeout: float):
        self.app = app
        self.timeout = timeout

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        request.state.request_id = str(uuid4())
        start = perf_counter()
        status = None

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request.state.request_id
            await send(message)

        try:
            async with asyncio.timeout(self.timeout):
                await self.app(scope, receive, send_with_id)
        except Exception as exc:
            # Once headers have gone out, sending a second response is unsafe.
            if status is not None:
                request.state.error_code = "response_interrupted"
                raise RuntimeError("Response interrupted") from None
            response = error_response(
                request, 504 if isinstance(exc, TimeoutError) else 500
            )
            await response(scope, receive, send_with_id)
        finally:
            # Log route templates only. Raw URLs, inputs and exception text stay private.
            path = getattr(scope.get("route"), "path", "<unmatched>")
            if scope["path"] in {
                "/docs",
                "/redoc",
                "/openapi.json",
                "/docs/oauth2-redirect",
            }:
                path = scope["path"]
            log_event(
                "request",
                request_id=request.state.request_id,
                method=request.method if request.method in HTTPMethod else "OTHER",
                path=path,
                status=status,
                latency_ms=round((perf_counter() - start) * 1000, 2),
                error_code=getattr(request.state, "error_code", None),
            )
