"""Tests for /ready, request ids and structured JSON logging."""

import json
import logging
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.app import logging_config
from backend.app.database import get_db
from backend.app.logging_config import (
    JsonFormatter,
    configure_logging,
    resolve_request_id,
    user_id_from_authorization,
)
from backend.app.main import app
from backend.app.security import create_access_token

REQUEST_LOGGER = "heimdall.request"


class BrokenSession:
    """Stand-in session whose queries fail like a database outage."""

    def execute(self, *_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("db down"))


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def broken_db_client():
    def override_get_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def request_records(caplog):
    return [r for r in caplog.records if r.name == REQUEST_LOGGER]


def test_ready_returns_200_when_database_is_reachable(unauthenticated_client):
    response = unauthenticated_client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_ready_returns_503_when_database_check_fails(broken_db_client):
    response = broken_db_client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}


def test_ready_is_public(unauthenticated_client):
    assert unauthenticated_client.get("/ready").status_code != 401


def test_health_is_unchanged(unauthenticated_client):
    response = unauthenticated_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_safe_incoming_request_id_is_echoed(client):
    response = client.get("/docs", headers={"X-Request-ID": "trace-123.abc_9"})

    assert response.headers["X-Request-ID"] == "trace-123.abc_9"


def test_missing_request_id_is_generated(client):
    response = client.get("/docs")

    request_id = response.headers["X-Request-ID"]
    assert len(request_id) == 32
    assert int(request_id, 16) >= 0


@pytest.mark.parametrize(
    "unsafe",
    ["has space", "new\nline", '{"a":1}', "x" * 65, ""],
)
def test_unsafe_request_id_is_replaced(unsafe):
    replaced = resolve_request_id(unsafe)

    assert replaced != unsafe
    assert len(replaced) == 32


def test_request_log_has_all_fields_for_anonymous_request(client, caplog):
    caplog.set_level(logging.INFO, logger="heimdall")

    response = client.get("/docs", headers={"X-Request-ID": "req-1"})

    (record,) = request_records(caplog)
    payload = json.loads(JsonFormatter().format(record))
    assert payload["timestamp"]
    assert payload["level"] == "INFO"
    assert payload["logger"] == REQUEST_LOGGER
    assert payload["message"] == "request"
    assert payload["request_id"] == "req-1"
    assert payload["user_id"] is None
    assert payload["method"] == "GET"
    assert payload["path"] == "/docs"
    assert payload["status"] == response.status_code
    assert payload["duration_ms"] >= 0


def test_request_log_records_user_id_from_valid_token(client, caplog):
    caplog.set_level(logging.INFO, logger="heimdall")
    token = create_access_token(42)

    client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    (record,) = request_records(caplog)
    assert record.user_id == 42


def test_invalid_token_leaves_user_id_null(client, caplog):
    caplog.set_level(logging.INFO, logger="heimdall")

    client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})

    (record,) = request_records(caplog)
    assert record.user_id is None
    assert record.status == 401


@pytest.mark.parametrize(
    "header",
    [None, "", "Basic abc", "Bearer", "Bearer    ", "Bearer garbage"],
)
def test_user_id_from_authorization_rejects_bad_headers(header):
    assert user_id_from_authorization(header) is None


def test_logs_never_contain_secrets(client, caplog):
    caplog.set_level(logging.DEBUG, logger="heimdall")
    token = create_access_token(7)
    password = "S3cret-Passw0rd-xyz"

    client.get(
        "/health?api_key=query-secret-123",
        headers={"Authorization": f"Bearer {token}"},
    )
    client.post(
        "/auth/login",
        json={"username": "nobody", "password": password},
    )

    formatter = JsonFormatter()
    output = "\n".join(formatter.format(r) for r in caplog.records)
    assert output
    for secret in (token, password, "query-secret-123"):
        assert secret not in output


def test_formatter_includes_context_and_exception():
    token = logging_config.request_id_var.set("ctx-9")
    try:
        try:
            raise ValueError("boom")
        except ValueError:
            record = logging.LogRecord(
                "heimdall.test",
                logging.ERROR,
                __file__,
                1,
                "failed %s",
                ("x",),
                exc_info=sys.exc_info(),
            )
        payload = json.loads(JsonFormatter().format(record))
    finally:
        logging_config.request_id_var.reset(token)

    assert payload["message"] == "failed x"
    assert payload["request_id"] == "ctx-9"
    assert "ValueError: boom" in payload["exception"]


def test_configure_logging_is_idempotent():
    logger = logging.getLogger("heimdall")
    before = len(logger.handlers)

    configure_logging()
    configure_logging()

    assert len(logger.handlers) == before


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, logging.INFO),
        ("debug", logging.DEBUG),
        (" WARNING ", logging.WARNING),
        ("not-a-level", logging.INFO),
    ],
)
def test_log_level_resolution(raw, expected):
    assert logging_config._resolve_level(raw) == expected
