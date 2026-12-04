"""Optional Sentry error monitoring for the API."""

import logging
import os
from typing import Any, Dict, Optional

import sentry_sdk

logger = logging.getLogger("heimdall.observability")

FILTERED = "[Filtered]"

_SENSITIVE_HEADERS = {
    "authorization",
    "cookie",
    "set-cookie",
    "proxy-authorization",
    "x-api-key",
}
_SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "token",
    "access_token",
    "authorization",
    "secret",
    "jwt_secret_key",
    "api_key",
}


def _redact(value: Any) -> Any:
    """Return a copy of ``value`` with sensitive keys replaced by FILTERED."""

    if isinstance(value, dict):
        return {
            key: FILTERED if str(key).lower() in _SENSITIVE_KEYS else _redact(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [_redact(item) for item in value]

    return value


def scrub_event(event: Dict[str, Any], hint: Optional[Dict[str, Any]] = None):
    """Remove credentials from an event before it leaves the process.

    Args:
        event: The Sentry event dictionary.
        hint: Extra data supplied by the SDK. Unused.

    Returns:
        The same event with Authorization and Cookie headers, cookies, the
        query string, and request-body secrets replaced by ``[Filtered]``.
    """

    request = event.get("request")

    if not isinstance(request, dict):
        return event

    headers = request.get("headers")

    if isinstance(headers, dict):
        request["headers"] = {
            name: FILTERED if str(name).lower() in _SENSITIVE_HEADERS else value
            for name, value in headers.items()
        }

    if request.get("cookies"):
        request["cookies"] = FILTERED

    if request.get("query_string"):
        request["query_string"] = FILTERED

    if "data" in request:
        data = request["data"]
        request["data"] = FILTERED if isinstance(data, str) else _redact(data)

    return event


def _traces_sample_rate() -> float:
    """Read SENTRY_TRACES_SAMPLE_RATE, clamped to 0..1 (default 0.0)."""

    raw = os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.0")

    try:
        return min(1.0, max(0.0, float(raw)))
    except ValueError:
        logger.warning("SENTRY_TRACES_SAMPLE_RATE is not a number; using 0.0")
        return 0.0


def init_sentry() -> bool:
    """Start Sentry when ``SENTRY_DSN`` is set.

    Environment variables: ``SENTRY_DSN`` (empty disables Sentry),
    ``SENTRY_ENVIRONMENT`` (default ``development``) and
    ``SENTRY_TRACES_SAMPLE_RATE`` (default 0.0). Personal data, local
    variables, and request bodies are never sent.

    Returns:
        True if Sentry was initialised, False if it is disabled.
    """

    dsn = os.getenv("SENTRY_DSN", "").strip()

    if not dsn:
        return False

    sentry_sdk.init(
        dsn=dsn,
        environment=os.getenv("SENTRY_ENVIRONMENT", "development").strip()
        or "development",
        traces_sample_rate=_traces_sample_rate(),
        send_default_pii=False,
        include_local_variables=False,
        max_request_body_size="never",
        before_send=scrub_event,
    )
    logger.info("Sentry error monitoring enabled")

    return True
