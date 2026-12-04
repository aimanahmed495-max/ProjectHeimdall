"""Structured JSON logging and per-request logging middleware."""

import json
import logging
import os
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, Optional

from jwt import InvalidTokenError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from .security import decode_access_token

REQUEST_ID_HEADER = "X-Request-ID"
LOGGER_NAME = "heimdall"
REQUEST_LOGGER_NAME = "heimdall.request"

# Incoming ids are echoed back and written to logs, so only a short, plain
# character set is accepted. Anything else is replaced with a fresh uuid4.
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
user_id_var: ContextVar[Optional[int]] = ContextVar("user_id", default=None)

_EXTRA_FIELDS = ("method", "path", "status", "duration_ms")


class JsonFormatter(logging.Formatter):
    """Format log records as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        """Render a record as JSON.

        Args:
            record: The log record to render.

        Returns:
            A single-line JSON string with timestamp, level, logger, message,
            request_id and user_id, plus request fields when present.
        """

        payload: Dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": _field(record, "request_id", request_id_var),
            "user_id": _field(record, "user_id", user_id_var),
        }

        for name in _EXTRA_FIELDS:
            if hasattr(record, name):
                payload[name] = getattr(record, name)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def _field(record: logging.LogRecord, name: str, var: ContextVar) -> Any:
    """Return a record attribute, falling back to the request context."""

    if hasattr(record, name):
        return getattr(record, name)

    return var.get()


def _resolve_level(raw_level: Optional[str]) -> int:
    """Convert a LOG_LEVEL value to a logging level, defaulting to INFO."""

    level = logging.getLevelName((raw_level or "INFO").strip().upper())

    return level if isinstance(level, int) else logging.INFO


def configure_logging() -> None:
    """Attach one JSON stdout handler to the ``heimdall`` logger.

    The level comes from the optional ``LOG_LEVEL`` environment variable and
    falls back to INFO for a missing or unknown value. Calling this more than
    once does not add duplicate handlers.
    """

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(_resolve_level(os.getenv("LOG_LEVEL")))

    if any(getattr(h, "_heimdall_json", False) for h in logger.handlers):
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler._heimdall_json = True  # type: ignore[attr-defined]
    logger.addHandler(handler)


def resolve_request_id(incoming: Optional[str]) -> str:
    """Return the incoming request id when it is safe, else a new one.

    Args:
        incoming: Value of the ``X-Request-ID`` header, if any.

    Returns:
        The incoming id when it matches the safe pattern, otherwise a uuid4 hex
        string.
    """

    if incoming and _SAFE_REQUEST_ID.match(incoming):
        return incoming

    return uuid.uuid4().hex


def user_id_from_authorization(header: Optional[str]) -> Optional[int]:
    """Read the user id from a bearer token without touching the database.

    The id is used only as a log field. Authentication is still enforced by
    ``get_current_user`` on every data route.

    Args:
        header: Raw ``Authorization`` header value, if any.

    Returns:
        The integer ``sub`` claim of a valid token, or None.
    """

    if not header:
        return None

    scheme, _, token = header.partition(" ")

    if scheme.lower() != "bearer" or not token:
        return None

    try:
        return int(decode_access_token(token.strip())["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        return None


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Assign a request id, expose it in the response, and log each request."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Process one request.

        Args:
            request: The incoming request.
            call_next: Callable that runs the rest of the application.

        Returns:
            The application response with an ``X-Request-ID`` header added.
        """

        request_id = resolve_request_id(request.headers.get(REQUEST_ID_HEADER))
        user_id = user_id_from_authorization(request.headers.get("authorization"))
        request_token = request_id_var.set(request_id)
        user_token = user_id_var.set(user_id)
        started = time.perf_counter()
        logger = logging.getLogger(REQUEST_LOGGER_NAME)

        try:
            response = await call_next(request)
        except Exception:
            logger.error(
                "request failed",
                extra=_request_extra(request, 500, started, request_id, user_id),
                exc_info=True,
            )
            raise
        finally:
            request_id_var.reset(request_token)
            user_id_var.reset(user_token)

        response.headers[REQUEST_ID_HEADER] = request_id
        logger.info(
            "request",
            extra=_request_extra(
                request, response.status_code, started, request_id, user_id
            ),
        )

        return response


def _request_extra(
    request: Request,
    status: int,
    started: float,
    request_id: str,
    user_id: Optional[int],
) -> Dict[str, Any]:
    """Build the structured fields for a request log line.

    Only the method and path are logged. Query strings, headers and bodies are
    left out so tokens and passwords never reach the log.
    """

    return {
        "request_id": request_id,
        "user_id": user_id,
        "method": request.method,
        "path": request.url.path,
        "status": status,
        "duration_ms": round((time.perf_counter() - started) * 1000, 2),
    }
