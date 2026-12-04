# OWASP Top 10 (2021) audit

Audit of the Heimdall prototype as implemented in this repository, originally reviewed on 2026-10-08 and refreshed on 2026-11-05 for the live OSINT path (A04, A07, A09, A10). Every control below was checked against the current source. This is a local prototype: Docker Compose publishes plain HTTP, and there is no separate production configuration in the repo.

Scope: `backend/app/`, `backend/alembic/versions/`, `docker-compose.yml`, the `.env.example` files, `ai-brain/`, `vision/`, `frontend/`, `.github/workflows/ci.yml`, and `.github/dependabot.yml`.

| Status | Meaning |
| --- | --- |
| Implemented | The category is addressed by the current code for this prototype. |
| Partial | Some controls exist, and a concrete gap remains. |
| Open | The category applies and the code does not address it. |
| Not applicable | The category has no relevant sink in this repository. |

## A01 Broken Access Control

**Applies.** The API stores and returns operational records, and the browser console calls those routes.

**What the code does.** `backend/app/main.py` attaches `Depends(get_current_user)` to every data route. `GET /health` is public and runs `SELECT 1`. Authentication routes live in `backend/app/auth.py`:

| Route | Access |
| --- | --- |
| `GET /health` | Public |
| `POST /auth/register` | Public when `ENABLE_USER_REGISTRATION` is enabled; otherwise HTTP 403 |
| `POST /auth/login` | Public |
| `GET /auth/me` | Bearer token |
| `POST/GET/DELETE /sources` and `GET /sources/{source_id}` | Bearer token |
| `POST/GET /threat-events`, `GET/PATCH/DELETE /threat-events/{event_id}` | Bearer token |
| `POST/GET /alert-logs`, `GET/PATCH/DELETE /alert-logs/{alert_id}` | Bearer token |
| `POST/GET /camera-states`, `GET/PUT /camera-states/{camera_id}` | Bearer token |
| `POST/GET /system-logs` | Bearer token |

`get_current_user` requires an `Authorization: Bearer` token, decodes it, and loads a row from `users` that is active and has `deleted_at` unset. Missing, malformed, expired, and unknown tokens all return HTTP 401 with `WWW-Authenticate: Bearer`.

There is no role column on `users` in `backend/app/models.py` and no role check in `backend/app/auth.py` or `backend/app/main.py`. Any active account can create, read, update, and soft-delete every record. Records are not scoped to the caller.

CORS origins come from `CORS_ALLOWED_ORIGINS` (`backend/app/cors_config.py`, used in `backend/app/main.py`) and default to `http://localhost:8501` and `http://127.0.0.1:8501`. A `*`, an empty entry, or a malformed origin raises `ValueError` at startup, and `backend/tests/test_cors_config.py` covers the parser and a real preflight. The middleware keeps `allow_credentials=False`, methods `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, and `OPTIONS`, and headers `Authorization` and `Content-Type`.

`ENABLE_USER_REGISTRATION` defaults to `true` in `backend/app/auth.py` and in `docker-compose.yml`. A caller who can reach the API can register and then use every protected route. The FastAPI application constructor does not disable `/docs`, `/redoc`, or `/openapi.json`.

**Status: Partial.**

**Remaining gap.** No roles, no per-record ownership, and self-service registration is on unless the environment variable is set to a false value.

## A02 Cryptographic Failures

**Applies.** Passwords and session tokens are security-sensitive.

**What the code does.** `backend/app/security.py` reads `JWT_SECRET_KEY`, `JWT_ALGORITHM` (default `HS256`), and `JWT_ACCESS_TOKEN_MINUTES` (default `30`) from the environment. Import fails with `RuntimeError` if `JWT_SECRET_KEY` is missing. `create_access_token` signs a payload of `sub` (the user id as a string), `iat`, and `exp` with PyJWT. `decode_access_token` requires those three claims and accepts only the configured algorithm.

`PasswordHash.recommended()` from `pwdlib` hashes and verifies passwords. `backend/requirements.txt` installs `pwdlib[argon2]`. `POST /auth/register` stores `password_hash` and never returns it: `UserRead` in `backend/app/schemas.py` includes `user_id`, `username`, `is_active`, `created_at`, and `deleted_at` only.

Database credentials are also environment variables. `backend/app/database.py` requires `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`, defaults host and port to `localhost` and `5432`, and URL-encodes the password. `docker-compose.yml` injects the same Postgres variables plus the JWT settings into the API container. `.env.example` files contain names and placeholders. `.gitignore` ignores `.env` and `.env.*` except `.env.example`.

The Compose file publishes `http://localhost:8000` and `http://localhost:8501`. Nothing in the repo terminates TLS. The access token is returned in the JSON body (`TokenResponse` in `backend/app/schemas.py`). The console keeps it in a JavaScript variable (`authState.token` in `frontend/heimdall_console.html`) and does not write it to `localStorage` or `sessionStorage`. There is no refresh token and no server-side session store.

**Status: Partial.**

**Remaining gap.** Local traffic is unencrypted HTTP. A stolen bearer token stays valid until `exp` because the server does not keep a revocation list.

## A03 Injection

**Applies.** Clients send JSON that is written to PostgreSQL, and the console renders API data.

**What the code does.** Request bodies are Pydantic models in `backend/app/schemas.py`. Constraints include string lengths, username pattern `^[A-Za-z0-9_.-]+$`, password length 12–128 on registration, scores bounded from 0 to 1, positive ids and FPS, camera mode `Dormant` or `Active`, and a model validator that requires a threat event to have `source_id`, `camera_id`, or both. Invalid bodies are rejected by FastAPI before a row is inserted.

Queries in `backend/app/main.py` and `backend/app/auth.py` use the SQLAlchemy ORM (`select`, `db.get`, `db.scalar`). The only SQL string in the application is `text("SELECT 1")` on `GET /health`. User text is passed as bound column values, not concatenated into SQL. PostgreSQL check constraints in `backend/app/models.py` repeat the score ranges and the threat-event origin rule.

`osint_sources.url` is a non-empty string. The schema does not require an HTTP URL. The API stores that value and does not pass it to a shell or a database function.

**Status: Implemented.**

**Remaining gap.** `url` is not validated as a URL. That does not create a SQL injection path. See A10 for how that field is used.

## A04 Insecure Design

**Applies.** The prototype is a shared operational store with a single class of user, and the live OSINT path can change camera mode.

**What the code does.** The implemented design is a FastAPI service in front of PostgreSQL, with OSINT and vision as separate HTTP clients and a browser console that polls the API. Threat events must name an OSINT source, a camera, or both (`ck_threat_events_has_origin` in `backend/app/models.py`). Soft-deleted sources, events, and alerts are hidden from normal reads and cannot be referenced by new rows (`backend/app/main.py`). Duplicate usernames, source names, and camera ids return HTTP 409.

The same design gives every registered user full read and write access, leaves registration on by default, and has no abuse throttling (see A07). `FEATURE_LIVE_OSINT` defaults to off in `ai-brain/osint_settings.py` (`live_osint_enabled`). When it is off, `ai-brain/main.py` classifies local mock JSON only; that path does not call the vision module and does not change camera mode. When the flag is on, `LiveOsintRunner` in `ai-brain/live_osint.py` polls the configured ntfy and RSS adapters, classifies matching items, and feeds them to `CorroborationTracker` in `ai-brain/corroboration.py`. Camera activation runs only after that tracker returns a corroboration: two distinct `source_id` values with the same normalized object class inside `CORROBORATION_WINDOW_SECONDS` (default 300). The same source twice never corroborates, and class `unknown` never corroborates even from two sources. On a hit, `CameraActivator` in `ai-brain/camera_activation.py` PATCHes the events to `Corroborated`, PUTs `CAMERA_ID` (default 1) to `Active`, and posts a system log. The camera row must already exist. `VisionRunner` in `vision/vision_runner.py` polls `GET /camera-states/{VISION_CAMERA_ID}` and opens its frame source only while that mode is `Active`. Vision never POSTs or PUTs camera state (`vision/vision_client.py` has no write helpers), so it cannot activate itself. Vision threat events carry `camera_id` and no `source_id`, so they never enter `CorroborationTracker`. `FEATURE_PI_CAMERA` defaults to off in `vision/vision_settings.py`; when on, `PiCameraSource` refuses to open until T18.
The same design gives every registered user full read and write access, leaves registration on by default, and has no abuse throttling (see A07). `FEATURE_LIVE_OSINT` defaults to off in `ai-brain/osint_settings.py` (`live_osint_enabled`). When it is off, `ai-brain/main.py` classifies local mock JSON only; that path does not call the vision module and does not change camera mode. When the flag is on, `LiveOsintRunner` in `ai-brain/live_osint.py` polls the configured ntfy and RSS adapters (and `BlueskyAdapter` when `FEATURE_BLUESKY` is on), classifies matching items, and feeds them to `CorroborationTracker` in `ai-brain/corroboration.py`. Camera activation runs only after that tracker returns a corroboration: two distinct `source_id` values with the same normalized object class inside `CORROBORATION_WINDOW_SECONDS` (default 300). The same source twice never corroborates, and class `unknown` never corroborates even from two sources. On a hit, `CameraActivator` in `ai-brain/camera_activation.py` PATCHes the events to `Corroborated`, PUTs `CAMERA_ID` (default 1) to `Active`, and posts a system log. The camera row must already exist. `vision/main.py` still processes still images for camera id 1 and does not depend on OSINT for its current capture loop.

`BlueskyAdapter` (`ai-brain/bluesky_adapter.py`) timestamps items from AppView `indexedAt`, not client-set `record.createdAt`, so a backdated or future-dated post cannot pull itself into or out of the corroboration window by spoofing `createdAt`. Every watched Bluesky account shares one registered source (`bluesky-watchlist`), so two Bluesky accounts never corroborate each other and cannot activate a camera alone.

**Status: Partial.**

**Remaining gap.** One shared privilege level and open registration are the access-control design, not an unfinished check around a role model. The `users` table has no role to enforce. Live corroboration gates activation, but any authenticated account can still PUT a camera to `Active` directly through the API.

## A05 Security Misconfiguration

**Applies.** Local Docker, environment files, and framework defaults are the deployment surface.

**What the code does.** `backend/app/main.py` constructs `FastAPI(...)` without `debug=True`. The API command in `docker-compose.yml` and `backend/Dockerfile` is Uvicorn on `0.0.0.0:8000` without `--reload`. `backend/Dockerfile` and `frontend/Dockerfile` use `python:3.11-slim` and do not set a `USER`, so the containers run as root. Compose publishes PostgreSQL on host port 5432, the API on 8000, and Streamlit on 8501. The database image is `postgres:17-alpine` with a health check that must pass before the API starts. The API command runs `alembic upgrade head` and then Uvicorn.

`.env.example`, `ai-brain/.env.example`, and `vision/.env.example` list variable names and placeholders. Real values are loaded from the environment or from gitignored `.env` files (`backend/app/database.py`, `backend/app/security.py`, `ai-brain/osint_client.py`, `vision/vision_client.py`). CORS is limited to the origins in `CORS_ALLOWED_ORIGINS` (default: the local Streamlit origins; wildcards are rejected). The interactive docs routes stay at the FastAPI defaults.

**Status: Partial.**

**Remaining gap.** Root containers, a database port published on the host, public API docs, and registration defaulting to on. Those match a local prototype and are not locked down further in this repo.

## A06 Vulnerable and Outdated Components

**Applies.** Python dependencies are installed in CI and in the images.

**What the code does.** `.github/workflows/ci.yml` runs `pip-audit` for `backend/requirements-dev.txt`, `ai-brain/requirements.txt`, and `vision/requirements.txt` on pull requests to `main`. The backend audit ignores these accepted findings because the comments in that workflow say the fixes need major upgrades:

- `PYSEC-2026-1845` — pytest 9. The pin is `pytest==8.4.2` in `backend/requirements-dev.txt` (development and test only).
- `PYSEC-2026-161`, `PYSEC-2026-248`, `PYSEC-2026-249`, `PYSEC-2026-2280`, and `PYSEC-2026-2281` — starlette 1.x. `fastapi==0.128.8` in `backend/requirements.txt` pulls Starlette 0.x.

`.github/dependabot.yml` schedules weekly updates for pip (`/backend`, `/ai-brain`, `/vision`, `/frontend`), GitHub Actions, and Docker (`/backend`, `/frontend`). Backend runtime requirements are version-pinned. `ai-brain/requirements.txt` is not pinned (`langgraph`, `langchain-groq`, `requests`, `python-dotenv`). The frontend CI job installs `frontend/requirements.txt` and does not run `pip-audit`. That job does run `npm ci` and `npm test` for `tests/frontend-console`.

**Status: Partial.**

**Remaining gap.** The six ignored backend advisories, unpinned OSINT requirements, and no `pip-audit` step for the frontend job.

## A07 Identification and Authentication Failures

**Applies.** Operators, the OSINT client (mock and live), and the vision client all log in with a username and password.

**What the code does.** `POST /auth/register` lowercases the username, enforces the schema rules above, and stores an Argon2 hash. `POST /auth/login` looks up an active, non-deleted user by lowercased username and calls `verify_password`. Failure uses one message, `Invalid or expired authentication credentials.`, for an unknown user and a wrong password (`backend/app/auth.py`). Success returns a signed access token and `token_type` `bearer`.

`GET /auth/me` returns the user for that token. Inactive or soft-deleted users fail both login and later requests. The OSINT client (`ai-brain/osint_client.py`) and the vision client (`vision/vision_client.py`) post to `/auth/login` and send `Authorization: Bearer` on later calls. The vision client re-authenticates once and retries when a later request returns HTTP 401, so a long-lived runner can survive `JWT_ACCESS_TOKEN_MINUTES` expiry without restarting. The OSINT client does not yet retry on 401. Both the mock path and the live path in `ai-brain/main.py` call `HeimdallAPIClient.authenticate()` with `OSINT_API_USERNAME` and `OSINT_API_PASSWORD` before registering sources or polling feeds. The live path also calls `GET /auth/me` through `current_user_id()` so JSON pipeline logs can tag `user_id` (`ai-brain/osint_logging.py`). The console (`frontend/heimdall_console.html`) logs in the same way, then calls `/auth/me`, and clears the password field after the attempt. Logout in the console drops the in-memory token only. There is no logout route.

`backend/app/rate_limit.py` implements an in-memory sliding-window limiter wired into `POST /auth/login` in `backend/app/auth.py`. Failures are keyed by `(client IP, lowercased username)` with a looser per-IP cap across usernames. Defaults are `LOGIN_MAX_FAILURES=5`, `LOGIN_IP_MAX_FAILURES=50`, and `LOGIN_FAILURE_WINDOW_SECONDS=900` (root `.env.example`). The check runs before the user lookup and Argon2 verify. Over the limit, the API returns HTTP 429 with detail `Too many failed login attempts. Try again later.` and a `Retry-After` header. A successful login clears that (IP, username) counter but not the IP counter. `LOGIN_MAX_FAILURES=0` disables the limiter. State lives in one process, is lost on restart, and is not shared across workers; under Docker Desktop, host clients often share one NAT IP. The console already maps HTTP 429 to a “too many attempts” string (`frontend/heimdall_console.html`). There is still no hard account lockout.

**Status: Partial.**

**Remaining gap.** Tokens cannot be revoked before expiry. There is no account lockout. The live OSINT service account authenticates once at startup over the same login route (a 429 at startup fails loudly via `HeimdallAPIError`).

## A08 Software and Data Integrity Failures

**Applies.** Dependencies, migrations, and CI are the integrity controls in this repo.

**What the code does.** `.github/workflows/ci.yml` runs on pull requests to `main`. The backend job checks out the repo, installs pinned requirements, runs Ruff, complexipy, `alembic upgrade head` against PostgreSQL 17, pytest with a coverage floor of 60 percent, and `pip-audit`. The OSINT and vision jobs lint, run complexipy, test (vision tests are skipped when `vision/tests` is missing), and audit. The `secret-scan` job runs TruffleHog (`trufflesecurity/trufflehog@main`) with `fetch-depth: 0` and `--only-verified`.

Alembic revisions in `backend/alembic/versions/` are the schema history. Current models match the head revision `0dafecf04f65`, which adds soft-delete and corroboration columns. `alert_actions` was created in `226eb47c96bb` and dropped in the upgrade path of `017083aec8b1`. It is not in `backend/app/models.py`.

`vision/detector.py` loads Ultralytics weights from `yolov8n.pt` and can download them on first use. The repo does not pin a checksum for that file. `ai-brain/requirements.txt` is unpinned, so OSINT installs are not locked to a hash or version.

**Status: Partial.**

**Remaining gap.** Unpinned OSINT dependencies and an unsigned YOLO weight download. CI secret scanning covers verified secrets in git history, not a signed release artifact.

## A09 Security Logging and Monitoring Failures

**Applies.** Authentication and data changes should be traceable. The repo has an application log table and a CI secret scan, which are different things.

**What the code does.** `system_logs` in `backend/app/models.py` stores `module` and `message`, with an optional `event_id`. Rows are created only when a client calls `POST /system-logs`. The OSINT agent posts a row after a successful classification (`ai-brain/osint_agent.py`), including the raw alert text in the message. On live corroboration, `CameraActivator._write_activation_log` in `ai-brain/camera_activation.py` posts a second row (module `osint-agent`) that names the class, source ids, and camera Active. The vision runner posts after a throttled detection (`vision/vision_runner.py`). List and create both require a bearer token. The table has no `deleted_at` column, and `GET /system-logs` returns every row.

The live OSINT loop writes JSON lines to stderr (`ai-brain/osint_logging.py`, configured from `ai-brain/main.py` `_run_live`, emitted from `ai-brain/live_osint.py` and `ai-brain/keyword_filter.py`). Each classify, corroborate, keyword-drop, and error event carries `timestamp`, `level`, `request_id` (one per source poll and one per classified item), and `user_id` (the OSINT service account, read from `GET /auth/me` in `ai-brain/osint_client.py`). Events log the exception message and alert metadata, not credentials or the bearer token. They are not shipped anywhere; they stay on the process's stderr. The default mock path does not enable that JSON stream.

`backend/app/rate_limit.py` emits one `WARNING` the first time a login key reaches its failure limit, including the client IP, lowercased username, and which limit tripped. It does not log passwords or request bodies. `backend/app/` still does not write login success, ordinary login failure, or registration to `system_logs` or anywhere else. `backend/app/logging_config.py` adds a request-logging middleware (installed in `backend/app/main.py`). It writes one JSON line per request to stdout with `timestamp`, `level`, `logger`, `message`, `request_id`, `user_id`, `method`, `path`, `status`, and `duration_ms`. `user_id` is read from the bearer token's `sub` claim after signature and expiry validation and is used only for the log line. A caller-supplied `X-Request-ID` is echoed and logged only if it matches `[A-Za-z0-9._-]{1,64}`, so a header cannot inject newlines or JSON into the log. The middleware logs the path only, never the query string, headers, or body, and `backend/tests/test_logging_and_ready.py` asserts that a bearer token, a login password, and a query-string secret do not appear in the output. These lines go to the process's stdout and are not shipped or retained. There is no metrics or alerting service in Compose.

When `SENTRY_DSN` is set, `backend/app/observability.py` sends unhandled API exceptions to Sentry (disabled by default; `SENTRY_ENVIRONMENT` and `SENTRY_TRACES_SAMPLE_RATE` are optional). It is initialised with `send_default_pii=False`, `include_local_variables=False` and `max_request_body_size="never"`, and a `before_send` hook (`scrub_event`) replaces Authorization and Cookie headers, cookies, the query string and `password`/`token` fields with `[Filtered]`. `backend/tests/test_observability.py` covers the scrubbing and checks that the real SDK accepts these options. Events leave the process for a third-party service, so the DSN is a secret and the Sentry project must be access-controlled; the repo does not configure alert rules.

`GET /ready` (public, like `/health`) runs `SELECT 1`, returns 200 when it succeeds and 503 `{"status": "not_ready"}` when it fails, and logs only the exception class name. It exposes no version, host, or connection details.

TruffleHog in `.github/workflows/ci.yml` scans git history for verified secrets. That is a CI integrity check, not runtime monitoring of the API.

**Status: Partial.**

**Remaining gap.** No full authentication or authorization audit trail. `system_logs` is caller-supplied application text, so any authenticated user can insert a log line. Live pipeline JSON logs improve OSINT observability but are not an auth audit log and are not retained by the API. The rate-limit WARNING is the only dedicated backend auth security event. Ordinary login failures appear only as `status: 401` request lines, with no username and no reason, and backend request logs are not retained or alerted on.

## A10 Server-Side Request Forgery

**Applies to outbound calls.** The API itself does not fetch a URL supplied by the client. The OSINT module does make server-side HTTP requests.

**What the code does.** `backend/app/main.py` talks only to PostgreSQL. It stores `osint_sources.url` and never requests it. That column is registration metadata written by the adapters' `registration_payload()` methods; the live loop never re-reads it for an HTTP GET.

`ai-brain/osint_client.py` uses `requests` against `BASE_URL` (default `http://localhost:8000`) with a 10-second timeout. Paths are fixed: `/auth/login`, `/auth/me`, `/sources`, `/threat-events`, `/system-logs`, and (via `CameraActivator`) `/camera-states` plus threat-event PATCH. `ai-brain/osint_agent.py` sends alert text to Groq through `ChatGroq` (`model` `openai/gpt-oss-20b`) when `GROQ_API_KEY` is set. When `FEATURE_LIVE_OSINT` is off, mock alerts are read from local JSON files in `ai-brain/main.py`, not from any feed URL.

When `FEATURE_LIVE_OSINT` is on, `LiveOsintRunner._select_adapters` in `ai-brain/live_osint.py` builds `NtfyAdapter.from_env()` and `RssAdapter.from_env()`, and appends `BlueskyAdapter.from_env()` when `FEATURE_BLUESKY` is on (`bluesky_enabled` in `ai-brain/osint_settings.py`). `NtfyAdapter` (`ai-brain/ntfy_adapter.py`) GETs `{NTFY_SERVER}/{NTFY_TOPIC}/json?poll=1&since=...` (default server `https://ntfy.sh`, topic required). `RssAdapter` (`ai-brain/rss_adapter.py`) GETs `RSS_FEED_URL` (default `http://localhost:8001/feed.xml`). `BlueskyAdapter` (`ai-brain/bluesky_adapter.py`) GETs `{BLUESKY_APPVIEW_URL}/xrpc/app.bsky.feed.getAuthorFeed` for each actor in `BLUESKY_ACTORS` (path fixed; host from the operator-set env var, never from `osint_sources.url`), with `limit=25`, `filter=posts_no_replies`, no auth header, and no credentials. All three adapters use a 10-second timeout. Those targets come from environment variables listed in `ai-brain/.env.example`. There is no URL scheme check, private-network block, or destination allowlist in the adapters or in `backend/app/schemas.py` (`url` is only `min_length=1`).

`vision/vision_client.py` calls the same style of fixed paths on `BASE_URL`, including read-only `GET /camera-states/{id}` (no camera-state POST or PUT). `vision/detector.py` can download `yolov8n.pt` through Ultralytics. The browser map in `frontend/heimdall_console.html` loads OpenStreetMap tiles in the client, not on the API server.

`frontend/demo_backend/main.py` is an in-memory mock used by `tests/test_frontend_demo_api.py`. It is not a Compose service and is not the API the OSINT client calls.

**Status: Partial.**

**Remaining gap.** Live OSINT already performs server-side GETs to operator-configured ntfy, RSS, and (when enabled) Bluesky AppView URLs with no allowlist. The API still does not fetch stored `osint_sources.url` values. Anyone who can set the OSINT process environment (or who later switches adapters to the stored column) controls those destinations.

## Data privacy

**Password hashing.** Registration writes only the Argon2 hash from `hash_password` into `users.password_hash` (`backend/app/auth.py`, `backend/app/security.py`). Login compares with `verify_password`. API responses use `UserRead`, which omits the hash.

**Soft deletes.** `deleted_at` is a nullable timestamp on these tables in `backend/app/models.py`:

| Table | `deleted_at` | API behavior |
| --- | --- | --- |
| `users` | Yes | Login and `get_current_user` ignore rows where it is set. No route sets it. |
| `osint_sources` | Yes | `DELETE /sources/{source_id}` sets it. Lists and reads skip those rows. |
| `threat_events` | Yes | `DELETE /threat-events/{event_id}` sets it. Lists and reads skip those rows. |
| `alert_logs` | Yes | `DELETE /alert-logs/{alert_id}` sets it. Lists and reads skip those rows. |
| `camera_states` | No | No soft delete. |
| `system_logs` | No | No soft delete. `GET /system-logs` returns all rows. |

The column was added for the domain tables in Alembic revision `0dafecf04f65`, and for `users` in `4d70a0dd39ea`. Soft-deleted domain rows stay in PostgreSQL. Deletes do not remove the primary key, and foreign keys from alerts use `ON DELETE RESTRICT`.

**Where PII is stored.**

| Location | Data |
| --- | --- |
| `users.username` | Account identifier, stored lowercased |
| `users.password_hash` | Argon2 hash, not the password |
| `osint_sources` | Source name, type, and URL |
| `alert_logs.message` | Free-text alert text |
| `system_logs.message` | Free-text module messages. The OSINT agent copies the raw alert into this message (`ai-brain/osint_agent.py`), including Bluesky post text when that adapter is enabled |
| `threat_events` | Object class, confidence, status, optional source and camera ids. No image bytes |

The schema has no email, phone, or street-address columns. Vision posts class names and scores, not frames (`vision/vision_runner.py`). Webcam and video frames stay in process memory; they are never written to disk or included in API payloads. The database volume is the Docker volume `postgres_data`.

**Bluesky deletion gap.** Bluesky Developer Guideline 3 asks services to delete content a user has requested deleted. Heimdall does not re-check Bluesky for deleted posts after ingest, and `system_logs` has no soft-delete or delete path (`backend/app/models.py`). Post text that reached `system_logs.message` therefore remains. This is an accepted course open item; the build does not strip Bluesky post text from log messages.

## Summary

| Category | Applies | Status | Remaining gap |
| --- | --- | --- | --- |
| A01 Broken Access Control | Yes | Partial | No roles or object ownership. Registration defaults to on. |
| A02 Cryptographic Failures | Yes | Partial | Argon2 and signed, expiring JWTs are in place. Transport is HTTP. Tokens are not revocable. |
| A03 Injection | Yes | Implemented | ORM and Pydantic validation. `url` is only a non-empty string. |
| A04 Insecure Design | Yes | Partial | Single privilege level for every account. Live corroboration (or a direct API PUT) gates camera Active; vision only captures while Active and cannot activate itself. |
| A04 Insecure Design | Yes | Partial | Single privilege level for every account. Live corroboration gates camera Active (Bluesky uses `indexedAt` and one source id for all watched accounts); any auth user can still PUT camera state. |
| A05 Security Misconfiguration | Yes | Partial | Docs, root containers, and published Postgres. Secrets come from the environment. |
| A06 Vulnerable and Outdated Components | Yes | Partial | Accepted `pip-audit` ignores. Unpinned OSINT deps. Frontend job has no `pip-audit`. |
| A07 Identification and Authentication Failures | Yes | Partial | Hashed passwords and bearer JWTs. Mock and live OSINT share `/auth/login`. In-memory login rate limit returns 429; no lockout or token revocation. |
| A08 Software and Data Integrity Failures | Yes | Partial | CI, Alembic, Dependabot, TruffleHog. Unpinned OSINT deps and unsigned YOLO weights. |
| A09 Security Logging and Monitoring Failures | Yes | Partial | Rate-limit WARNING on first trip. Backend JSON request logs (stdout) with request ids. Optional Sentry error reporting (off unless `SENTRY_DSN` is set). No full auth audit log. Live OSINT JSON stderr logs exist. `system_logs` is client-written. |
| A10 Server-Side Request Forgery | Yes | Partial | API does not fetch stored URLs. Live OSINT GETs env-configured ntfy, RSS, and optional Bluesky AppView with no allowlist. |

## Open items

1. Add an authorization model. Today every active user can call every data route (`backend/app/main.py`).
2. Turn off public registration after service accounts exist (`ENABLE_USER_REGISTRATION` defaults to `true`).
3. Add account lockout and/or durable multi-worker login limiting. In-memory per-process rate limiting is in `backend/app/rate_limit.py` (see `docs/agent/plans/T17.md`); it is lost on restart and does not lock accounts.
4. Add a way to revoke access tokens before `exp`, or document a short lifetime as the only control. Logout is client-side only.
5. Plan TLS before any host other than localhost. Compose exposes HTTP ports only.
6. Clear the accepted backend audit ignores when the major upgrades land: `PYSEC-2026-1845` (pytest) and `PYSEC-2026-161`, `PYSEC-2026-248`, `PYSEC-2026-249`, `PYSEC-2026-2280`, `PYSEC-2026-2281` (Starlette via FastAPI). See comments in `.github/workflows/ci.yml`.
7. Pin `ai-brain/requirements.txt` and run `pip-audit` on `frontend/requirements.txt` in CI.
8. Record authentication failures and administrative changes in a log the client cannot forge. Live OSINT JSON lines on stderr and client-written `system_logs` rows are not that log.
9. Decide whether `/docs`, `/redoc`, and `/openapi.json` stay public.
10. Allowlist or otherwise constrain live OSINT outbound GETs to `NTFY_SERVER`/`NTFY_TOPIC`, `RSS_FEED_URL`, and `BLUESKY_APPVIEW_URL` (`ai-brain/ntfy_adapter.py`, `ai-brain/rss_adapter.py`, `ai-brain/bluesky_adapter.py`). The API still does not fetch the stored `osint_sources.url` column; if adapters ever switch to that column, validate it the same way before the first request.
11. Bluesky post deletion: Heimdall does not re-fetch or purge stored Bluesky post text after a user deletes a post on Bluesky, and `system_logs` has no delete path. Documented under Data privacy; accepted for the course without stripping post text from logs.

## Local presenter controls (December 3 draft)

`ai-brain/demo_controls.py` adds an optional loopback-only presenter page on
127.0.0.1:8002. It publishes synthetic reports to configured ntfy/local RSS and
uses the existing OSINT service account to read camera state and reset Dormant.
It cannot directly activate a camera or bypass corroboration. Credentials and
JWTs stay server-side; outbound source submissions do not use the API session.
Mutations require an exact local Host/Origin and a random per-process token.
No CORS is enabled. Managed sessions launch only the fixed demo_live.py entrypoint
with the current Python interpreter (no shell) and terminate only the owned child.
They use an isolated loopback RSS feed on port 8003 and a new random ntfy topic
per session, passed in memory without changing .env. Stop external OSINT runners
before using this mode. This is not RBAC or a production administration interface;
do not expose it through a tunnel/proxy. It trusts local processes and existing
environment configuration. Backend and OSINT-runner authentication behavior is
unchanged. See `docs/DEMO_CONTROLS.md` for repeated-demo limitations.


### Optional local Dormant preview (showcase branch)

VISION_DORMANT_PREVIEW defaults off. Enabling it together with
VISION_SHOW_WINDOW intentionally keeps camera capture open while Dormant,
but skips inference and detection writes. This changes the privacy behavior:
Dormant no longer means the webcam is released. The preview is local to OpenCV;
no video endpoint, browser stream, storage, or authorization change is added.
API failure and missing/unknown state release capture. The sensor may continue
using its native capture settings; reduced sensor usage has not been verified.
## Vehicle activation profile (2026-12-03)

- Camera state gains a persisted allowlisted profile (`general` or `vehicle`).
  Existing JWT-protected camera endpoints retain their authentication. This does
  not introduce per-role permissions or prove that incoming reports are genuine.
- A corroborated vehicle category can select the vehicle profile behind a
  default-off OSINT flag. The same two-distinct-source/window checks still apply.
  Other categories retain general behavior; vision cannot write camera state.
- The separate default-off vision flag filters preview annotations and event
  posts. Missing/invalid Active profiles fail closed. Dormant resets clear the
  profile; API and database reject targeted Dormant states.
- General/vehicle is configuration, not measured performance or model identity.
  This still runs normal inference; no plate recognition, identification or OCR
  has been introduced. Dormant preview retains its previously documented privacy
  behavior and can still be disabled.
- Local operation is not fully offline OSINT: upstream ntfy/Groq failures cannot
  authorize an activation. Failed upstream items/detections have no durable replay
  guarantee. See `docs/SITUATIONAL_ACTIVATION.md` for recovery and demo limits.
