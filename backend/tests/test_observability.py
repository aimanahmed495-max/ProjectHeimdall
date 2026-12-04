"""Tests for optional Sentry initialisation and event scrubbing."""

import pytest

from backend.app import observability
from backend.app.observability import FILTERED, init_sentry, scrub_event


@pytest.fixture
def sentry_init(monkeypatch):
    calls = []
    monkeypatch.setattr(
        observability.sentry_sdk, "init", lambda **kwargs: calls.append(kwargs)
    )
    for name in (
        "SENTRY_DSN",
        "SENTRY_ENVIRONMENT",
        "SENTRY_TRACES_SAMPLE_RATE",
    ):
        monkeypatch.delenv(name, raising=False)
    return calls


@pytest.mark.parametrize("dsn", [None, "", "   "])
def test_init_is_skipped_without_dsn(sentry_init, monkeypatch, dsn):
    if dsn is not None:
        monkeypatch.setenv("SENTRY_DSN", dsn)

    assert init_sentry() is False
    assert sentry_init == []


def test_init_uses_safe_defaults_when_dsn_is_set(sentry_init, monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://key@example.invalid/1")

    assert init_sentry() is True

    (options,) = sentry_init
    assert options["dsn"] == "https://key@example.invalid/1"
    assert options["environment"] == "development"
    assert options["traces_sample_rate"] == 0.0
    assert options["send_default_pii"] is False
    assert options["include_local_variables"] is False
    assert options["max_request_body_size"] == "never"
    assert options["before_send"] is scrub_event


def test_init_reads_environment_and_sample_rate(sentry_init, monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://key@example.invalid/1")
    monkeypatch.setenv("SENTRY_ENVIRONMENT", "production")
    monkeypatch.setenv("SENTRY_TRACES_SAMPLE_RATE", "0.25")

    init_sentry()

    (options,) = sentry_init
    assert options["environment"] == "production"
    assert options["traces_sample_rate"] == 0.25


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("5", 1.0), ("-1", 0.0), ("abc", 0.0), ("0.5", 0.5)],
)
def test_sample_rate_is_clamped_or_defaulted(
    sentry_init, monkeypatch, raw, expected
):
    monkeypatch.setenv("SENTRY_DSN", "https://key@example.invalid/1")
    monkeypatch.setenv("SENTRY_TRACES_SAMPLE_RATE", raw)

    init_sentry()

    assert sentry_init[0]["traces_sample_rate"] == expected


def test_blank_environment_falls_back_to_development(sentry_init, monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://key@example.invalid/1")
    monkeypatch.setenv("SENTRY_ENVIRONMENT", "  ")

    init_sentry()

    assert sentry_init[0]["environment"] == "development"


def test_scrub_event_filters_credentials_and_keeps_other_headers():
    event = {
        "message": "boom",
        "request": {
            "headers": {
                "Authorization": "Bearer abc.def.ghi",
                "Cookie": "session=secret",
                "X-Api-Key": "key-123",
                "User-Agent": "pytest",
            },
            "cookies": {"session": "secret"},
            "query_string": "token=secret-in-query",
            "data": {
                "username": "alice",
                "password": "hunter2",
                "nested": [{"access_token": "tok", "ok": 1}],
            },
        },
    }

    scrubbed = scrub_event(event)

    request = scrubbed["request"]
    assert request["headers"]["Authorization"] == FILTERED
    assert request["headers"]["Cookie"] == FILTERED
    assert request["headers"]["X-Api-Key"] == FILTERED
    assert request["headers"]["User-Agent"] == "pytest"
    assert request["cookies"] == FILTERED
    assert request["query_string"] == FILTERED
    assert request["data"]["username"] == "alice"
    assert request["data"]["password"] == FILTERED
    assert request["data"]["nested"] == [{"access_token": FILTERED, "ok": 1}]
    assert scrubbed["message"] == "boom"
    for secret in ("abc.def.ghi", "session=secret", "hunter2", "secret-in-query"):
        assert secret not in repr(scrubbed)


def test_scrub_event_filters_string_bodies():
    event = {"request": {"data": "password=hunter2&user=alice"}}

    assert scrub_event(event)["request"]["data"] == FILTERED


@pytest.mark.parametrize("event", [{}, {"request": None}, {"request": "x"}])
def test_scrub_event_ignores_events_without_a_request(event):
    assert scrub_event(dict(event)) == event


def test_real_sdk_accepts_the_options_we_pass(monkeypatch):
    """Guard against SDK option renames: init_sentry must work unmocked."""

    sentry_sdk = observability.sentry_sdk
    monkeypatch.setenv("SENTRY_DSN", "https://key@example.invalid/1")

    try:
        assert init_sentry() is True
        client = sentry_sdk.get_client()
        assert client.is_active()
        assert client.options["send_default_pii"] is False
        assert client.options["include_local_variables"] is False
        assert client.options["before_send"] is scrub_event
    finally:
        sentry_sdk.get_client().close()
        sentry_sdk.init()
