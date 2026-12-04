# Heimdall API reference

Generated from the FastAPI app by `scripts/export_openapi.py`. Do not edit the route table by hand: change the code, then run `python scripts/export_openapi.py`. A backend test fails when this file or `docs/api/openapi.json` is out of date.

The machine-readable spec is [`docs/api/openapi.json`](api/openapi.json). A running API also serves it at `/openapi.json`, with interactive pages at `/docs` and `/redoc`.

**Authentication.** Routes marked "Bearer token" need `Authorization: Bearer <access_token>`. Get a token from `POST /auth/login`. `/health`, `/ready`, `/auth/register` and `/auth/login` are public.

## Routes

| Method | Path | Auth | Request body | Success response | Summary |
|---|---|---|---|---|---|
| `POST` | `/auth/register` | Public | UserCreate | 201 UserRead | Register User |
| `POST` | `/auth/login` | Public | UserLogin | 200 TokenResponse | Login User |
| `GET` | `/auth/me` | Bearer token | none | 200 UserRead | Get Authenticated User |
| `GET` | `/health` | Public | none | 200 | Health Check |
| `GET` | `/ready` | Public | none | 200 | Readiness Check |
| `GET` | `/sources` | Bearer token | none | 200 list[OsintSourceRead] | Get Sources |
| `POST` | `/sources` | Bearer token | OsintSourceCreate | 201 OsintSourceRead | Create Source |
| `GET` | `/sources/{source_id}` | Bearer token | none | 200 OsintSourceRead | Get Source |
| `DELETE` | `/sources/{source_id}` | Bearer token | none | 204 | Delete Source |
| `GET` | `/threat-events` | Bearer token | none | 200 list[ThreatEventRead] | Get Threat Events |
| `POST` | `/threat-events` | Bearer token | ThreatEventCreate | 201 ThreatEventRead | Create Threat Event |
| `GET` | `/threat-events/{event_id}` | Bearer token | none | 200 ThreatEventRead | Get Threat Event |
| `PATCH` | `/threat-events/{event_id}` | Bearer token | ThreatEventUpdate | 200 ThreatEventRead | Update Threat Event |
| `DELETE` | `/threat-events/{event_id}` | Bearer token | none | 204 | Delete Threat Event |
| `GET` | `/alert-logs` | Bearer token | none | 200 list[AlertLogRead] | Get Alert Logs |
| `POST` | `/alert-logs` | Bearer token | AlertLogCreate | 201 AlertLogRead | Create Alert Log |
| `GET` | `/alert-logs/{alert_id}` | Bearer token | none | 200 AlertLogRead | Get Alert Log |
| `PATCH` | `/alert-logs/{alert_id}` | Bearer token | AlertLogUpdate | 200 AlertLogRead | Update Alert Log |
| `DELETE` | `/alert-logs/{alert_id}` | Bearer token | none | 204 | Delete Alert Log |
| `GET` | `/camera-states` | Bearer token | none | 200 list[CameraStateRead] | Get Camera States |
| `POST` | `/camera-states` | Bearer token | CameraStateCreate | 201 CameraStateRead | Create Camera State |
| `GET` | `/camera-states/{camera_id}` | Bearer token | none | 200 CameraStateRead | Get Camera State |
| `PUT` | `/camera-states/{camera_id}` | Bearer token | CameraStateUpdate | 200 CameraStateRead | Update Camera State |
| `GET` | `/system-logs` | Bearer token | none | 200 list[SystemLogRead] | Get System Logs |
| `POST` | `/system-logs` | Bearer token | SystemLogCreate | 201 SystemLogRead | Create System Log |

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
