"""The checked-in API spec and reference must match the running app."""

import importlib.util
from pathlib import Path

import pytest
from fastapi.routing import APIRoute

from backend.app.main import app

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def export():
    spec = importlib.util.spec_from_file_location(
        "export_openapi", ROOT / "scripts" / "export_openapi.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_openapi_json_is_up_to_date(export):
    expected = export.render_json(export.build_spec())

    assert (ROOT / "docs" / "api" / "openapi.json").read_text() == expected, (
        "docs/api/openapi.json is stale: run python scripts/export_openapi.py"
    )


def test_api_reference_is_up_to_date(export):
    expected = export.render_markdown(export.build_spec())

    assert (ROOT / "docs" / "API.md").read_text() == expected, (
        "docs/API.md is stale: run python scripts/export_openapi.py"
    )


def test_every_route_is_in_the_reference():
    reference = (ROOT / "docs" / "API.md").read_text()
    routes = [
        (method, route.path)
        for route in app.routes
        if isinstance(route, APIRoute) and route.include_in_schema
        for method in route.methods - {"HEAD", "OPTIONS"}
    ]

    assert routes
    for method, path in routes:
        assert f"| `{method}` | `{path}` |" in reference


def test_check_mode_reports_stale_files(export, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(export, "OPENAPI_PATH", tmp_path / "openapi.json")
    monkeypatch.setattr(export, "API_DOC_PATH", tmp_path / "API.md")
    monkeypatch.setattr(export, "ROOT", tmp_path)

    assert export.main(["--check"]) == 1
    assert "stale: openapi.json" in capsys.readouterr().out

    assert export.main([]) == 0
    assert export.main(["--check"]) == 0


def test_protected_routes_are_marked_as_bearer(export):
    spec = export.build_spec()

    assert not spec["paths"]["/health"]["get"].get("security")
    assert not spec["paths"]["/auth/login"]["post"].get("security")
    assert spec["paths"]["/sources"]["get"]["security"]
    assert spec["paths"]["/auth/me"]["get"]["security"]
