# ruff: noqa: E501  (long markdown lines in the generated-doc templates)
"""Write the static API specification from the FastAPI app.

Usage (from the repository root, with the backend dependencies installed)::

    python scripts/export_openapi.py          # rewrite the two files
    python scripts/export_openapi.py --check  # exit 1 if they are stale

Outputs ``docs/api/openapi.json`` and ``docs/API.md``. Importing the app does
not open a database connection, so dummy values are used for any PostgreSQL or
JWT variable that is not already set.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
OPENAPI_PATH = ROOT / "docs" / "api" / "openapi.json"
API_DOC_PATH = ROOT / "docs" / "API.md"

_DUMMY_ENV = {
    "POSTGRES_DB": "openapi_export",
    "POSTGRES_USER": "openapi_export",
    "POSTGRES_PASSWORD": "openapi_export",
    "JWT_SECRET_KEY": "openapi-export-not-a-secret",
}
_METHODS = ("get", "post", "put", "patch", "delete")

_API_INTRO = """# Heimdall API reference

Generated from the FastAPI app by `scripts/export_openapi.py`. Do not edit the route table by hand: change the code, then run `python scripts/export_openapi.py`. A backend test fails when this file or `docs/api/openapi.json` is out of date.

The machine-readable spec is [`docs/api/openapi.json`](api/openapi.json). A running API also serves it at `/openapi.json`, with interactive pages at `/docs` and `/redoc`.

**Authentication.** Routes marked "Bearer token" need `Authorization: Bearer <access_token>`. Get a token from `POST /auth/login`. `/health`, `/ready`, `/auth/register` and `/auth/login` are public.

## Routes

| Method | Path | Auth | Request body | Success response | Summary |
|---|---|---|---|---|---|
"""

_API_ERRORS = """
## Error responses

Errors are JSON of the form `{"detail": "..."}`. Every response carries an `X-Request-ID` header.

| Status | When |
|---|---|
| 401 | A Bearer-token route gets a missing, malformed, expired or invalid token, or an inactive user. `POST /auth/login` returns it for wrong credentials. Includes `WWW-Authenticate: Bearer`. |
| 403 | `POST /auth/register` while `ENABLE_USER_REGISTRATION` is off. |
| 404 | A record, or the source, camera, or threat event a request refers to, does not exist or is soft-deleted. |
| 409 | A duplicate: `POST /sources` (source name), `POST /camera-states` (camera id), `POST /auth/register` (username). |
| 422 | The request body or parameters fail validation. |
| 429 | `POST /auth/login` after too many failed attempts. Includes `Retry-After` in seconds. |
| 503 | `GET /ready` when the database check fails. |

Soft-deleted sources, threat events and alert logs behave as missing (404) and are hidden from list routes.
"""


def build_spec() -> Dict[str, Any]:
    """Import the app and return its OpenAPI document.

    Returns:
        The OpenAPI schema as a dictionary.
    """

    for name, value in _DUMMY_ENV.items():
        os.environ.setdefault(name, value)

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    from backend.app.main import app

    return app.openapi()


def render_json(spec: Dict[str, Any]) -> str:
    """Return the spec as stable, indented JSON ending in a newline."""

    return json.dumps(spec, indent=2, sort_keys=True) + "\n"


def _schema_name(schema: Optional[Dict[str, Any]]) -> str:
    """Name a JSON schema for the route table (``list[X]`` for arrays)."""

    if not schema:
        return "none"

    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]

    if schema.get("type") == "array":
        return f"list[{_schema_name(schema.get('items'))}]"

    return str(schema.get("type", "object"))


def _json_schema(content: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return the application/json schema of a content block, if any."""

    return ((content or {}).get("application/json") or {}).get("schema")


def _success(operation: Dict[str, Any]) -> str:
    """Describe the first 2xx response of an operation."""

    for code, response in operation.get("responses", {}).items():
        if code.startswith("2"):
            schema = _json_schema(response.get("content"))
            return f"{code} {_schema_name(schema)}" if schema else code

    return "none"


def _route_row(path: str, method: str, operation: Dict[str, Any]) -> str:
    """Build one markdown table row for an operation."""

    auth = "Bearer token" if operation.get("security") else "Public"
    body = _json_schema(operation.get("requestBody", {}).get("content"))
    request = _schema_name(body) if body else "none"

    return (
        f"| `{method.upper()}` | `{path}` | {auth} | {request} | "
        f"{_success(operation)} | {operation.get('summary', '')} |"
    )


def render_markdown(spec: Dict[str, Any]) -> str:
    """Render docs/API.md from the OpenAPI document."""

    rows: List[str] = []

    for path, item in spec["paths"].items():
        for method in _METHODS:
            if method in item:
                rows.append(_route_row(path, method, item[method]))

    return _API_INTRO + "\n".join(rows) + "\n" + _API_ERRORS


def expected_files() -> Dict[Path, str]:
    """Return each generated file with its up-to-date content."""

    spec = build_spec()

    return {
        OPENAPI_PATH: render_json(spec),
        API_DOC_PATH: render_markdown(spec),
    }


def main(argv: List[str]) -> int:
    """Rewrite the generated files, or check them with ``--check``.

    Args:
        argv: Command-line arguments without the program name.

    Returns:
        0 on success, 1 if ``--check`` finds a stale file.
    """

    files = expected_files()

    if "--check" in argv:
        stale = [
            str(path.relative_to(ROOT))
            for path, text in files.items()
            if not path.exists() or path.read_text() != text
        ]
        for name in stale:
            print(f"stale: {name} (run python scripts/export_openapi.py)")
        return 1 if stale else 0

    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"wrote {path.relative_to(ROOT)}")

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
