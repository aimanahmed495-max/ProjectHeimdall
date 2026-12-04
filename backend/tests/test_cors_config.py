"""Tests for configurable CORS origins."""

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from backend.app.cors_config import (
    DEFAULT_CORS_ORIGINS,
    cors_allowed_origins,
    parse_cors_origins,
)


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_defaults_apply_when_unset_or_blank(raw):
    assert parse_cors_origins(raw) == DEFAULT_CORS_ORIGINS
    assert DEFAULT_CORS_ORIGINS == [
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ]


def test_default_list_is_a_copy():
    parse_cors_origins(None).append("http://mutated.example")

    assert "http://mutated.example" not in DEFAULT_CORS_ORIGINS


def test_custom_origins_are_trimmed_and_deduplicated_in_order():
    raw = (
        " https://console.example.com , http://localhost:8501,"
        "https://console.example.com "
    )

    assert parse_cors_origins(raw) == [
        "https://console.example.com",
        "http://localhost:8501",
    ]


@pytest.mark.parametrize(
    "raw",
    [
        "*",
        "https://a.example.com,*",
        " * ",
    ],
)
def test_wildcard_is_rejected(raw):
    with pytest.raises(ValueError, match=r"\*"):
        parse_cors_origins(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "https://a.example.com,,https://b.example.com",
        "https://a.example.com,",
        ",https://a.example.com",
        "https://a.example.com, ,https://b.example.com",
    ],
)
def test_empty_entries_are_rejected(raw):
    with pytest.raises(ValueError, match="empty entry"):
        parse_cors_origins(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "console.example.com",
        "ftp://console.example.com",
        "https://console.example.com/",
        "https://console.example.com/app",
        "https://*.example.com",
        "null",
    ],
)
def test_malformed_origins_are_rejected(raw):
    with pytest.raises(ValueError, match="http"):
        parse_cors_origins(raw)


def test_cors_allowed_origins_reads_the_environment(monkeypatch):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://console.example.com")

    assert cors_allowed_origins() == ["https://console.example.com"]

    monkeypatch.delenv("CORS_ALLOWED_ORIGINS")

    assert cors_allowed_origins() == DEFAULT_CORS_ORIGINS


def test_cors_allowed_origins_fails_fast_on_wildcard(monkeypatch):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*")

    with pytest.raises(ValueError):
        cors_allowed_origins()


def preflight(client, origin):
    return client.options(
        "/ping",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
        },
    )


def test_configured_origins_drive_the_cors_middleware(monkeypatch):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://console.example.com")
    app = FastAPI()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_allowed_origins(),
        allow_methods=["GET"],
    )

    @app.get("/ping")
    def ping():
        return {"ok": True}

    client = TestClient(app)

    allowed = preflight(client, "https://console.example.com")
    blocked = preflight(client, "http://localhost:8501")

    assert allowed.headers["access-control-allow-origin"] == (
        "https://console.example.com"
    )
    assert "access-control-allow-origin" not in blocked.headers


def test_real_app_allows_default_local_console_only(unauthenticated_client):
    allowed = unauthenticated_client.options(
        "/health",
        headers={
            "Origin": "http://localhost:8501",
            "Access-Control-Request-Method": "GET",
        },
    )
    blocked = unauthenticated_client.options(
        "/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:8501"
    assert "access-control-allow-origin" not in blocked.headers
