# Agent task queue

One task per run. Branch `agent/<task-id>`, one PR to `main`. Protected paths (see AGENTS.md) mean plan only.

T01 shared object classes | deps: none | done
  In `ai-brain/`, normalize the classifier output to one of person, vehicle, crowd, package, unknown so different sources can corroborate. Map obvious synonyms (man, woman, suspect to person; car, truck, van to vehicle; and so on). Anything else becomes unknown. Do not change the model call or prompt wording beyond listing the allowed classes.
  Accept: unit tests for each mapping and the unknown fallback; a corroboration test where two sources return different synonyms for the same class and still corroborate; `bash scripts/check` passes.

T02 pipeline E2E, matching sources | deps: none | done
  `tests/e2e_pipeline/test_osint_pipeline.py`, marker `e2e` (`tests/e2e/` is the Playwright package). Start the real API as a subprocess against the local test Postgres (backend venv), register the OSINT user and camera 1, then run `LiveOsintRunner` with two `StaticAdapter` sources and a scripted fake classifier returning the same class, `max_cycles=1`. Assert camera 1 becomes Active and the threat events become Corroborated.
  Accept: the test passes locally; no network; the API subprocess is always stopped. If this needs a new dependency or a ci.yml change: plan only.

T03 pipeline E2E, negative and failure cases | deps: T02 | done
  Same harness. Cases: different classes leave camera 1 Dormant; reports outside the window do not corroborate; one source raising a request error does not stop the other source or the runner; the same source twice does not corroborate.
  Accept: one test per case, all pass, none flaky across five consecutive runs.

T04 CI step for the pipeline E2E | deps: T02 | done
  Plan only (touches `.github/workflows/ci.yml`). An `e2e` job already exists (Docker Compose + Playwright). Prefer adding a step to it over a new job; otherwise a job with a Postgres service that runs `pytest -m e2e`.
  Accept: plan in `docs/agent/plans/T04.md` with the exact YAML and why it is safe.

T06 OSINT structured logging | deps: none | done
  Replace ad hoc prints for pipeline events in `ai-brain/` with `logging` that emits JSON lines with timestamp, level, request_id and user_id. Keep the existing console banner output unchanged.
  Accept: caplog tests assert each field is present on classify, corroborate, and error events; existing tests still pass.

T08 OWASP audit refresh | deps: T01 | done
  Docs only. Update A04, A10, A07, A09 and the Summary rows in `docs/OWASP_AUDIT.md` for the live OSINT path: corroboration now gates camera activation, and the OSINT module fetches the configured ntfy server and RSS feed URL. Every claim cites the file it came from.
  Accept: no sentence contradicts the current code; Open items updated.

T09 OSINT pipeline doc | deps: none | done
  Docs only. `docs/OSINT_PIPELINE.md`: data flow, source adapters, env variable table, failure behavior.
  Accept: the env table matches `ai-brain/.env.example` exactly; no variable invented.

T11 docstring pass, OSINT module | deps: T01, T03, T06 | done
  Google-style docstrings (Args, Returns, Raises) on every public class and method in `ai-brain/`. No behavior change.
  Accept: `bash scripts/check` passes; the diff contains only docstrings and comments.

T12 OSINT QA log draft | deps: T03 | done
  `docs/qa/osint-qa-log.md`: test, edge case, severity (low/medium/high), result, resolution, linked issue (TODO if none). Only rows backed by a test that exists and was run.
  Accept: no row without a test behind it. Aiman posts it on the QA issue.

T13 OSINT README refresh | deps: T01 | done
  `ai-brain/README.md` and the OSINT statements in `README.md`. Remove the stale claim that OSINT does not switch the camera. Document the flag, shared classes, the E2E suite, and the demo steps.
  Accept: no statement contradicts the code.

T14 demo reset and preflight script | deps: none | done
  `scripts/demo_reset.sh`: check `/health`, log in with the OSINT credentials from the environment, set camera 1 to Dormant (read its current fps and resolution first), print the ntfy and RSS demo commands. Never print credentials.
  Accept: shellcheck-clean by inspection; documented in `ai-brain/README.md`.

T15 Bluesky adapter | deps: T01 | done
  Plan only first (new dependency and network behavior; verify the Bluesky API and auth requirements). Then a `SourceAdapter` behind `FEATURE_BLUESKY` (default off) with fixture tests, registered as a source, with `.env.example` and docs updated.
  Accept: plan in `docs/agent/plans/T15.md`; build only after Aiman approves it.

T16 vision trigger-driven activation (#34) | deps: T02 | done
  Webcam or video-file frames into YOLOv8n, `vision/` no longer activates the camera itself, activation comes from corroboration, detections post as threat events with the camera ID, `FEATURE_PI_CAMERA` (default off) selects the source.
  Accept: plan in `docs/agent/plans/T16.md`; build after Aiman approved it.

T17 login rate limiting | deps: none | done
  In-memory login rate limiting on `POST /auth/login` (plan in `docs/agent/plans/T17.md`). Closes the OWASP A07 gap for unlimited attempts. Touches `backend/app/auth.py` under Team Lead authorization.
  Accept: failed logins return 429 with `Retry-After` after the limit; success resets the per-user counter; `bash scripts/check` passes.

T18 Raspberry Pi camera, stretch | deps: T16 | hold
  `PiCameraStream`, a capture service with `/activate` and `/deactivate`, and a log of time from activation to first frame.

T19 OSINT location filtering | deps: T01 | hold
  A place or geotag filter so signals can be tied to an area. Plan first.

Prototype 4 tasks (due Thu Dec 3, 11:59 PM CT). Cost-savings estimate is done by Aiman and is not in this queue.

T20 backend /ready and structured JSON logging (#108) | deps: none | todo
  Public `GET /ready` in `backend/app/main.py`: 200 `{"status":"ready","database":"connected"}` when `SELECT 1` works, 503 `{"status":"not_ready"}` when it fails; `/health` unchanged. Add `backend/app/logging_config.py` with a JSON-line formatter (timestamp, level, logger, message, request_id, user_id) and a middleware that uses `X-Request-ID` if sent (else uuid4), returns it in the response header, and logs one line per request (method, path, status, duration_ms). Set `user_id` only via existing `security.py` functions unchanged, else null. Do not edit `auth.py`, `security.py` or `models.py`. Never log tokens, passwords or request bodies. Update `docs/OWASP_AUDIT.md` (A09), `backend/README.md`, and `.env.example` if a new env var is added.
  Accept: TestClient and caplog tests (no network) for /ready 200 and 503, all fields present, request id echoed, no secrets in logs; `bash scripts/check` passes; backend coverage stays >= 60.

T21 Sentry error monitoring (#109) | deps: T20 | todo
  Add `sentry-sdk[fastapi]` to `backend/requirements.txt` (justify in the PR). Add `backend/app/observability.py` with `init_sentry()`, called once from `main.py`; no-op when `SENTRY_DSN` is unset. Env vars `SENTRY_DSN`, `SENTRY_ENVIRONMENT` (default `development`), `SENTRY_TRACES_SAMPLE_RATE` (default 0.0). `send_default_pii=False`; `before_send` strips Authorization headers, cookies and password fields. Add the vars to root `.env.example`. Do not edit `docker-compose.yml` (T23). Update `docs/OWASP_AUDIT.md` and `backend/README.md`.
  Accept: tests with `sentry_sdk.init` mocked (no network): skipped without DSN, correct options when set, secrets scrubbed; `bash scripts/check` passes including pip-audit.

T22 release and image-publish workflow (#110) | deps: none | todo
  Plan only (touches `.github/workflows`). Exact YAML for a new `.github/workflows/release.yml`: trigger on tags `v*.*.*`; build `backend/Dockerfile` and `frontend/Dockerfile` (repo root context) and push to `ghcr.io/aimanahmed495-max` as `heimdall-api` and `heimdall-console`, tagged with the version and `latest`; minimal permissions (`contents: write`, `packages: write`), only `GITHUB_TOKEN`, pinned actions; create the GitHub Release with generated notes, as a final release when the tag has no suffix. Include `docker pull` / `docker run` steps for the README. Do not change `ci.yml`.
  Accept: plan in `docs/agent/plans/T22.md` with why it is safe and how to dry-run it.

T23 docker-compose changes for production (#111) | deps: none | todo
  Plan only (touches `docker-compose.yml`). Exact diff: pass `SENTRY_DSN`, `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE` (and `LOG_LEVEL` if T20 adds it) to `api` with empty defaults; add an `api` healthcheck against `/ready` and make `frontend` depend on it with `condition: service_healthy`; read `HEIMDALL_API_URL` from env with the current localhost default.
  Accept: plan in `docs/agent/plans/T23.md` with why each change is safe and how to verify with `docker compose up`.

T24 remove pip-audit ignores from CI (#112) | deps: T27 | todo
  Plan only (touches `ci.yml`). After T27, run pip-audit on `backend/requirements-dev.txt` without ignores and record which of PYSEC-2026-1845, -161, -248, -249, -2280, -2281 still appear. Propose the exact `ci.yml` diff removing every ignore that no longer fires (keep any that still does, with a comment). Also propose a pip-audit step for `frontend/requirements.txt`.
  Accept: plan in `docs/agent/plans/T24.md`.

T25 CHANGELOG and contributor guide (#113) | deps: none | todo
  Docs only. `CHANGELOG.md` (Keep a Changelog) with sections v0.1.0-alpha, v0.5.0-alpha, v0.9.0-beta and Unreleased, built only from git history and merged PR titles with PR numbers. `CONTRIBUTING.md`: branch naming, Conventional Commits, issue links, `bash scripts/check`, per-module tests, code style, protected paths, AI usage log rule, how releases are tagged. Link both from `README.md`.
  Accept: every claim matches the repo; `bash scripts/check` passes.

T26 static API specification (#114) | deps: none | todo
  `scripts/export_openapi.py` writes `docs/api/openapi.json` from the FastAPI app's `openapi()` (dummy env values inside the script if needed; no live database). `docs/API.md` lists every route (method, path, auth required, request and response schema, status codes). A pytest fails if `docs/api/openapi.json` is stale.
  Accept: `bash scripts/check` passes; no route missing from the spec.

T27 dependency bumps (#115) | deps: none | todo
  Replaces Dependabot PRs #104-107: fastapi to 0.162.2 and pytest to 9.2.0 in `backend/` and `frontend/`. Run all tests, ruff, complexipy and pip-audit; fix upgrade breakage with the smallest change. List in the PR which pip-audit ignores in `ci.yml` are no longer needed, but do not edit `ci.yml` (T24).
  Accept: `bash scripts/check` passes.

T28 final documentation refresh (#116) | deps: T20, T21, T25, T26, T27, T32 | todo
  Production README (build and run steps, user guide, artifact section from `docs/agent/plans/T22.md`; live URL and badges as labeled placeholders). Refresh `docs/ARCHITECTURE.md` and `docs/OWASP_AUDIT.md` for /ready, JSON logging, Sentry and configurable CORS. Check every `.env.example` against code and docs.
  Accept: no sentence contradicts the current code; `bash scripts/check` passes.

T29 validation log archive (#117) | deps: T20, T21, T26, T27, T30, T31, T32 | todo
  `docs/validation/MASTER_TEST_REPORT.md`: real command, date, counts and coverage for unit (backend, ai-brain, vision), integration, pipeline E2E (Playwright and Docker runs: "not run in agent environment" plus the latest CI run link), performance (link `docs/validation/performance.md`), security (pip-audit, OWASP summary, rate limiting tests), accessibility (pointer to `docs/validation/wcag-audit.md`, supplied by Aiman). Raw logs in `docs/validation/logs/`. Fabricate nothing.
  Accept: every number traces to a log in the repo.

T30 k6 load test (#118) | deps: none | todo
  `scripts/k6/load.js`: log in once in `setup()` with credentials from env (never print them), then ramp and stress `/health`, `/ready`, `/sources`, `/threat-events`, `/camera-states`; thresholds p95 < 500 ms, error rate < 1%. `scripts/k6/README.md` for local and deployed `BASE_URL`. If k6 installs and the stack runs, record measured numbers in `docs/validation/performance.md`; otherwise write it as "NOT RUN" with no numbers.
  Accept: `bash scripts/check` passes; no invented numbers.

T31 dormant-mode streaming (#119) | deps: none | todo
  Behind `FEATURE_DORMANT_STREAMING` (default off), in `vision/` only. While a camera is Dormant, keep reading frames at `DORMANT_FPS` and `DORMANT_RESOLUTION` with no YOLO and no event posting; on Active use the fps and resolution from the `camera_states` row. Vision never writes camera state. In `VideoCaptureSource`, request width, height and fps, read back what the camera delivers and log it. Log frames read and seconds in each mode on every mode change. Update `vision/.env.example`, `vision/README.md`, and `docs/OWASP_AUDIT.md` if relevant. If it needs a change to `models.py`, `docker-compose.yml` or `ci.yml`: plan only.
  Accept: fake-only tests for flag off, dormant rate and resolution, switch to Active, read-back logged; `bash scripts/check` passes.

T32 configurable CORS origins (#120) | deps: T20 | todo
  Read allowed origins in `backend/app/main.py` from comma-separated `CORS_ALLOWED_ORIGINS`, defaulting to `http://localhost:8501` and `http://127.0.0.1:8501`. Reject `*` and empty entries. Add the variable to root `.env.example`. Do not edit `docker-compose.yml` (T23). Update `docs/OWASP_AUDIT.md` (A05) and `backend/README.md`.
  Accept: tests for default origins, custom origins, and `*` rejected; `bash scripts/check` passes.

Teammate items, not in this queue: WCAG audit, browser E2E (merged), auth and OAuth.
