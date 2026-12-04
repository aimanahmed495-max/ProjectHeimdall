# Heimdall Core API

Prototype FastAPI and PostgreSQL backend for receiving, validating, storing, and retrieving data from Heimdall’s system modules.

The database follows the five-table design from the May 2026 final report.

## Prototype 2 scope

Prototype 2 integrates:

- PostgreSQL through Docker
- Normalized tables connected through foreign keys and constraints
- FastAPI endpoints with request validation
- Argon2 password hashing and JWT authentication
- Authenticated vision and OSINT pipelines
- Camera-state tracking and threat-event ingestion
- Frontend authentication and dashboard access
- Alembic migrations, rollback, and automated tests

## Prototype 2 authentication foundation

The backend now includes a supporting authentication layer alongside the five report-domain tables.

Authentication features include:

- User registration with username and password validation
- Argon2 password hashing
- Signed JWT access tokens
- Bearer-token validation
- Active-account and soft-delete checks
- Protected current-user retrieval

## Current data flow

```text
A system module sends JSON to an API endpoint
→ FastAPI validates the JSON
→ SQLAlchemy creates a database record
→ PostgreSQL stores the record
→ a GET endpoint returns the stored data as JSON
```

Requests may be submitted manually through Swagger, through automated tests, or automatically by the authenticated vision and OSINT pipelines.

## Requirements

- Python 3.9+
- Docker Desktop
- Docker Compose

## Run the complete backend with Docker

Build and start both PostgreSQL and FastAPI:

```bash
docker compose up -d --build
```

Check container status:

```bash
docker compose ps
```

The PostgreSQL health check must pass before the API starts. The API container automatically applies pending Alembic migrations and then starts Uvicorn.

Open:

```text
API documentation: http://127.0.0.1:8000/docs
Health check:      http://127.0.0.1:8000/health
```

View API logs:

```bash
docker compose logs api
```

The local setup below remains available when developers want to run FastAPI from a Python virtual environment while PostgreSQL runs through Docker.

## Local setup

From the repository root, create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install development dependencies:

```bash
pip install -r backend/requirements-dev.txt
```

Create the local environment file:

```bash
cp .env.example .env
```

Generate a local JWT signing secret:

```bash
openssl rand -hex 32
```

Add the generated value and authentication settings to the private `.env` file:

```text
JWT_SECRET_KEY=replace_with_generated_secret
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_MINUTES=30
ENABLE_USER_REGISTRATION=true
LOGIN_MAX_FAILURES=5
LOGIN_IP_MAX_FAILURES=50
LOGIN_FAILURE_WINDOW_SECONDS=900
```

Set `ENABLE_USER_REGISTRATION=false` after the required accounts have been created to disable public registration.

`LOGIN_MAX_FAILURES` is the sliding-window cap per (client IP, username). `LOGIN_IP_MAX_FAILURES` caps failures per IP across usernames. `LOGIN_FAILURE_WINDOW_SECONDS` is the window length. Set `LOGIN_MAX_FAILURES=0` to disable the limiter.

Start PostgreSQL:

```bash
docker compose up -d postgres
```

Apply database migrations:

```bash
(cd backend && alembic upgrade head)
```

Start the API:

```bash
uvicorn backend.app.main:app --reload
```

Open the interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

## Database decision

The final report proposed SQLite for local prototyping and PostgreSQL for the complete system.

Prototype 2 continues using PostgreSQL locally through Docker. This keeps development closer to the intended final database and allows PostgreSQL constraints, foreign keys, and migrations to be tested early.

Docker provides an isolated environment in which PostgreSQL runs. Docker is not the database itself.

## Database tables

### `osint_sources`

Stores approved public information sources.

Fields:

- `source_id`
- `source_name`
- `source_type`
- `url`
- `reliability_score`
- `deleted_at` (optional)

### `threat_events`

Stores possible threat detections produced by camera or OSINT pipelines.

Fields:

- `event_id`
- `timestamp`
- `source_id` (optional)
- `object_class`
- `confidence_score`
- `camera_id` (optional)
- `status`
- `corroborated_at` (optional)
- `deleted_at` (optional)

### `alert_logs`

Stores alerts associated with threat events.

Fields:

- `alert_id`
- `event_id`
- `alert_time`
- `alert_level`
- `message`
- `acknowledged`
- `deleted_at` (optional)

### `camera_states`

Stores the current operating state of each registered camera. Each `camera_id` is unique.
Fields:

- `state_id`
- `camera_id`
- `mode`
- `fps`
- `resolution`
- `timestamp`

These records track the current operating state of registered cameras. The vision pipeline updates them between `Active` and `Dormant`; physical camera control remains outside the current prototype scope.

### `system_logs`

Stores messages produced by Heimdall modules.

Fields:

- `log_id`
- `event_id`
- `log_time`
- `module`
- `message`

`event_id` is optional because some system activity may not belong to a specific threat.

More database details are available in `DATABASE_DESIGN.md`.

### Supporting `users` table

Stores authentication accounts separately from the five report-domain tables.

Fields:

- `user_id`
- `username`
- `password_hash`
- `is_active`
- `created_at`
- `deleted_at`

Passwords are stored only as Argon2 hashes. `deleted_at` supports soft deletion without destroying account records.

## API endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| `GET` | `/health` | Public | Verify the API and PostgreSQL connection |
| `GET` | `/ready` | Public | Readiness probe: 200 when PostgreSQL answers `SELECT 1`, 503 `{"status": "not_ready"}` when it does not |
| `POST` | `/sources` | Bearer token | Store an OSINT source |
| `GET` | `/sources` | Bearer token | Retrieve active OSINT sources |
| `GET` | `/sources/{source_id}` | Bearer token | Retrieve one active OSINT source |
| `DELETE` | `/sources/{source_id}` | Bearer token | Soft-delete an OSINT source |
| `POST` | `/threat-events` | Bearer token | Store a threat event |
| `GET` | `/threat-events` | Bearer token | Retrieve active threat events |
| `GET` | `/threat-events/{event_id}` | Bearer token | Retrieve one active threat event |
| `PATCH` | `/threat-events/{event_id}` | Bearer token | Update status or corroboration time |
| `DELETE` | `/threat-events/{event_id}` | Bearer token | Soft-delete a threat event |
| `POST` | `/alert-logs` | Bearer token | Store an alert for a threat |
| `GET` | `/alert-logs` | Bearer token | Retrieve active alert logs |
| `GET` | `/alert-logs/{alert_id}` | Bearer token | Retrieve one active alert log |
| `PATCH` | `/alert-logs/{alert_id}` | Bearer token | Update an alert’s acknowledgement state |
| `DELETE` | `/alert-logs/{alert_id}` | Bearer token | Soft-delete an alert log |
| `POST` | `/camera-states` | Bearer token | Register a camera state |
| `GET` | `/camera-states` | Bearer token | Retrieve camera states |
| `GET` | `/camera-states/{camera_id}` | Bearer token | Retrieve one registered camera state |
| `PUT` | `/camera-states/{camera_id}` | Bearer token | Update a registered camera state |
| `POST` | `/system-logs` | Bearer token | Store a system log |
| `GET` | `/system-logs` | Bearer token | Retrieve system logs |
| `POST` | `/auth/register` | Public when enabled | Register a user with a hashed password |
| `POST` | `/auth/login` | Public | Validate credentials and return a JWT. Returns 429 with `Retry-After` after too many failures |
| `GET` | `/auth/me` | Bearer token | Retrieve the authenticated user |

Protected requests must include an `Authorization: Bearer <access_token>` header. Missing, malformed, expired, or invalid tokens return HTTP 401.

DELETE operations for OSINT sources, threat events, and alert logs are soft deletions. The database row remains stored with a `deleted_at` timestamp, while normal GET endpoints exclude it. Requests to retrieve or update a soft-deleted record return HTTP 404.

## Health, readiness and request logging

`GET /health` and `GET /ready` are unauthenticated. `/ready` returns `{"status": "ready", "database": "connected"}` with HTTP 200 when the database answers, and `{"status": "not_ready"}` with HTTP 503 when it does not. Use `/health` for liveness and `/ready` for readiness checks.

Every response carries an `X-Request-ID` header. A caller-supplied id is reused only if it is 1 to 64 characters from `A-Z a-z 0-9 . _ -`; otherwise the API generates a uuid4 hex id. `backend/app/logging_config.py` writes one JSON line per request to stdout on the `heimdall.request` logger:

```json
{"timestamp": "2026-12-03T19:50:12.123456+00:00", "level": "INFO", "logger": "heimdall.request", "message": "request", "request_id": "1f1fa46973a3415882179fd5f2f6b239", "user_id": 46, "method": "GET", "path": "/threat-events", "status": 200, "duration_ms": 4.82}
```

`user_id` is the `sub` claim of a validly signed bearer token, or `null`. It is a log field only; `get_current_user` still authenticates every data route. Query strings, headers and request bodies are never logged. Set `LOG_LEVEL` (default `INFO`) to change verbosity.

## CORS origins

The API answers browser requests only from the origins in `CORS_ALLOWED_ORIGINS`, a comma-separated list. When it is unset or blank the API allows `http://localhost:8501` and `http://127.0.0.1:8501` (the local Streamlit console). Each entry must look like `https://console.example.com` or `https://host:port`, with no path and no trailing slash. A `*` entry, an empty entry (such as a trailing comma), or a malformed origin stops the API at startup with a `ValueError`, so a bad value fails fast instead of silently widening access. Set it to the console's public origin when you deploy, for example `CORS_ALLOWED_ORIGINS=https://console.example.com`. Docker Compose does not pass this variable to the `api` container yet (planned in T23). Credentials are never allowed cross-origin (`allow_credentials=False`).

## Error monitoring (Sentry)

Sentry is optional and off by default. `backend/app/observability.py` starts it only when `SENTRY_DSN` is set:

| Variable | Default | Meaning |
|---|---|---|
| `SENTRY_DSN` | empty (disabled) | Project DSN from sentry.io |
| `SENTRY_ENVIRONMENT` | `development` | Environment tag on every event |
| `SENTRY_TRACES_SAMPLE_RATE` | `0.0` | Fraction of requests traced, clamped to 0..1 |

The API never sends personal data (`send_default_pii=False`), stack-frame local variables (`include_local_variables=False`), or request bodies (`max_request_body_size="never"`). A `before_send` hook also replaces Authorization and Cookie headers, cookies, the query string and any `password` or `token` field with `[Filtered]`. The DSN is read from the environment and must never be committed. Docker Compose does not pass these variables to the `api` container yet, so for a Compose run add them to the `api` service `environment` block (planned in T23). `sentry-sdk` is pinned to 2.77.0 because 3.x replaced the `send_default_pii` and `include_local_variables` options; moving to 3.x needs a separate change.

## Example requests

### OSINT source

```json
{
  "source_name": "National Weather Service",
  "source_type": "Public API",
  "url": "https://www.weather.gov/",
  "reliability_score": 0.95
}
```

### Threat event

```json
{
  "object_class": "Firearm",
  "confidence_score": 0.92,
  "camera_id": 1,
  "status": "Pending"
}
```

### Alert log

```json
{
  "event_id": 1,
  "alert_level": "Critical",
  "message": "High-confidence firearm detection",
  "acknowledged": false
}
```

### Camera state

```json
{
  "camera_id": 1,
  "mode": "Dormant",
  "fps": 5,
  "resolution": "720p"
}
```

Valid prototype modes are `Dormant` and `Active`.

### System log

```json
{
  "event_id": null,
  "module": "OSINT",
  "message": "OSINT polling started"
}
```

## Database relationships

The five report-domain tables are connected through the following relationships:

- One OSINT source can contribute to many threat events.
- One registered camera can produce many threat events.
- Every threat event must reference an OSINT source, a camera, or both.
- OSINT-only events store a `source_id` and leave `camera_id` as `NULL`.
- Vision-only events store a `camera_id` and leave `source_id` as `NULL`.
- Threat events may reference both origins when OSINT and camera evidence are correlated.
- Referenced OSINT sources and cameras cannot be deleted while threat events depend on them.
- One threat event can produce many alert logs.
- Alert logs prevent deletion of their referenced threat event so alert evidence is not silently lost.
- One threat event can be referenced by many optional system logs.
- If a referenced threat event is deleted, related system logs remain and their `event_id` becomes `NULL`.

## Validation

FastAPI and Pydantic reject invalid requests before database records are created.

Current examples include:

- Confidence and reliability scores must be from `0.0` to `1.0`.
- Camera IDs must be positive.
- FPS must be positive.
- Camera mode must be `Dormant` or `Active`.
- Required text fields cannot be empty.
- Duplicate OSINT source names return a conflict response.
- Duplicate camera IDs return a conflict response.
- Every threat event requires a source ID, a camera ID, or both.
- Threat events with a camera ID cannot reference missing cameras.
- Threat events with a source ID cannot reference missing OSINT sources.
- Alert logs cannot reference missing threat events.
- System logs with an event ID cannot reference missing threat events.

PostgreSQL also enforces important score ranges and foreign-key relationships.

## Database migrations

Show the current revision:

```bash
(cd backend && alembic current)
```

Check whether the models and database match:

```bash
(cd backend && alembic check)
```

Apply all migrations:

```bash
(cd backend && alembic upgrade head)
```

Roll back the latest soft-deletion migration:

```bash
(cd backend && alembic downgrade fc324d2ad8ad)
```

Reapply it:

```bash
(cd backend && alembic upgrade head)
```

Back up important data before destructive migrations:

```bash
mkdir -p backups
docker compose exec -T postgres pg_dump -U heimdall -d heimdall > backups/heimdall_backup.sql
```

Local database backups are ignored by Git.
## Seed sample data

After migrations are applied, load fake demo rows for local development:

```bash
(cd backend && python -m app.seed)
```

The seeder is idempotent. Running it again skips rows that already exist and does not violate unique constraints.

## Tests

Make sure PostgreSQL is running and migrated:

```bash
docker compose up -d postgres
(cd backend && alembic upgrade head)
```

Run the tests from the repository root:

```bash
python -m pytest backend/tests -v
```
Run the Prototype 2 coverage gate:

```bash
python -m pytest backend/tests \
  --cov=backend.app \
  --cov-report=term-missing \
  --cov-fail-under=60
```

The current backend test suite contains 110 tests and reaches 97.56% coverage.

The current suite covers:

- Database-connected health checks
- `/ready` readiness (200 and 503), request-id handling, and JSON request logs without secrets
- Creating and retrieving all five record types
- Duplicate OSINT source handling
- Duplicate camera ID handling
- Reliability-score validation
- Confidence-score validation
- Camera ID, mode, and FPS validation
- Threat-to-source and threat-to-camera relationships
- Missing source and camera handling for threat events
- Missing threat handling for alert logs
- System logs with and without threat events
- Missing threat handling for system logs
- Seeder idempotency with existing unique camera IDs
- Retrieving and updating individual camera states
- Missing-camera responses
- Vision-client camera registration and update behavior
- User registration and duplicate-username handling
- Argon2 password-hash storage
- Login and JWT generation
- Protected-route authentication
- Invalid-token and inactive-user rejection
- Minimum 60% backend coverage enforcement

The tests use real PostgreSQL transactions and roll back their changes so local demo data is preserved.
## Stop local services

Stop the API with `Control+C`.

Stop PostgreSQL while preserving its data:

```bash
docker compose stop postgres
```