# Master test report (Prototype 4)

Every number below comes from a raw log in [`docs/validation/logs/`](logs/) (saved as `.txt` because `.gitignore` excludes `*.log`). Nothing is estimated.

- **Run date:** 2026-12-04 02:40 UTC (2026-12-03 20:40 America/Chicago)
- **Code under test:** `main` at merge commit `46c4bca` (PR #133), plus no local changes to code
- **Environment:** Linux sandbox, Python 3.11, PostgreSQL 16 (local), Node 22.23.5. Test settings are CI's: database `test`, throwaway JWT key, `UTC` database timezone.
- **Latest CI run:** <https://github.com/aimanahmed495-max/ProjectHeimdall/actions/runs/47270778167> (PR #136, commit `c8746fa`): all 7 jobs passed (backend, osint, frontend, secret-scan, vision, e2e, e2e-pipeline). Screenshot: [ci-run-pr136-all-green.png](screenshots/ci-run-pr136-all-green.png). CI in this repo runs on pull requests, not on pushes to `main`.

## Summary

| Area | Result | Log |
|---|---|---|
| Unit: backend | 153 passed, coverage 98% (805 statements, 18 missed; floor 60%) | `backend-pytest.txt` |
| Unit: ai-brain | 89 passed | `ai-brain-pytest.txt` |
| Unit: vision | 23 passed | `vision-pytest.txt` |
| Unit: dashboard/host (`tests/`) | 5 passed, 6 deselected (the `e2e` marker) | `frontend-pytest.txt` |
| Unit: console JS (`tests/frontend-console`) | 50 tests passed | `frontend-console-npm-test.txt` |
| Integration: backend against Postgres | same run as backend unit tests (see below) | `backend-pytest.txt` |
| E2E: OSINT/vision pipeline | 6 passed (`pytest -m e2e tests/e2e_pipeline`) | `e2e-pipeline-pytest.txt` |
| E2E: browser (Playwright, `tests/e2e`) | not run in agent environment | see CI |
| Performance (k6) | local run only; deployed run NOT RUN | [`../validation/performance.md`](performance.md) |
| Security: rate limiting | 11 passed | `rate-limit-pytest.txt` |
| Security: dependency audit | backend, ai-brain, vision clean; frontend not clean | `pip-audit-*.txt` |
| Lint and complexity | ruff clean; complexipy within limit for backend, ai-brain, vision | `lint-complexity.txt` |
| Accessibility | Lighthouse 13.5.0: score 100 (live login page; automated only) | [`wcag-audit.md`](wcag-audit.md) |

## Unit and integration

Commands (repository root, env as in `scripts/check`):

```
pytest backend/tests --cov=backend.app --cov-report=term-missing --cov-fail-under=60
pytest ai-brain/tests -q
pytest vision/tests -q
pytest tests/ -q
npm test            # in tests/frontend-console, after npm ci
```

The backend tests call the FastAPI app through its test client against a migrated PostgreSQL database, so they are the integration tests: routes, authentication, soft deletes, migrations, logging, CORS and the OpenAPI staleness check run against real database sessions. The ai-brain and vision tests use fakes and mocked HTTP; no Groq, ntfy or camera was used.

Backend log notes (not failures):
- 2 pytest warnings. One is a `DeprecationWarning` from sentry-sdk: the `send_default_pii` option is deprecated in favour of `data_collection`.
- The test that initialises the real Sentry SDK uses the unresolvable host `example.invalid`, and the log shows "Sentry is attempting to send 2 pending events" at exit. No network request can succeed, but it does mean that test queues events.

## End-to-end

`pytest -m e2e tests/e2e_pipeline -q`: 6 passed. It starts the real API in a subprocess against the test database and drives the OSINT and vision clients with fakes (no Groq, no ntfy).

The Playwright suite in `tests/e2e` needs a browser and Docker Compose. It was **not run in the agent environment**. Its result is the `e2e` job in the latest CI run (link above).

## Performance

See [performance.md](performance.md). One local run (23,181 requests, 0% failed, p95 152 ms) on a 2-CPU sandbox with the API, database and k6 on one machine. The deployed-URL run is NOT RUN.

## Security

- **Rate limiting:** `pytest backend/tests/test_rate_limit.py`: 11 passed (`rate-limit-pytest.txt`). The limiter is in memory and per process, as described in `docs/OWASP_AUDIT.md`.
- **OWASP Top 10 review:** [docs/OWASP_AUDIT.md](../OWASP_AUDIT.md) (static review of the code; not a penetration test).
- **Dependency audit** (`pip-audit -r <file>`, no ignores):
  - `backend/requirements-dev.txt`: no known vulnerabilities.
  - `ai-brain/requirements.txt`: no known vulnerabilities.
  - `vision/requirements.txt`: no known vulnerabilities.
  - `frontend/requirements.txt`: **80 report rows in 2 packages**: `pillow 11.3.0` (76 rows) and `streamlit 1.48.1` (4 rows). This audit is not part of CI today. Streamlit 1.54.0 resolves to pillow 12.3.0 but caps pillow below 13, and some advisories list 13.0.0 as the only fix. Options are in [docs/agent/plans/T24.md](../agent/plans/T24.md).
  - CI still carries six `--ignore-vuln` entries for the backend audit. With no ignores the backend audit passes, so they are no longer needed; removing them is the T24 plan and needs a change to `ci.yml`.
- **Secrets:** the CI `secret-scan` job (TruffleHog) is not reproduced here.

## Accessibility

Lighthouse 13.5.0 reported an accessibility score of **100** on the live login page (automated, logged-out screen only; manual checks not performed). Details and limits: [wcag-audit.md](wcag-audit.md).

## Production deployment (2026-12-03)

- **Hosting:** Render free tier. Docker web services `heimdall-api` and `heimdall-console`, plus managed PostgreSQL 17. Migrations were applied to the Render database with `alembic upgrade head` (head `0dafecf04f65`) from a local Docker container.
- **Live console:** https://heimdall.aimanahmed.page with a Render-issued TLS certificate. Screenshot: [live-site-login-https.png](screenshots/live-site-login-https.png). Login with a newly registered account worked end to end (console, API, database).
- **Probes:** Render calls `GET /ready` on the API every 5 seconds; the service logs show `200 OK` once the database is reachable and `503` while it was not (before the database credentials were fixed).
- **Monitoring:** Sentry project `projectheimdall`. A test message ("Heimdall production monitoring test") reached the project: [sentry-issues-feed.png](screenshots/sentry-issues-feed.png). The live API logs `Sentry error monitoring enabled` at startup: [render-logs-sentry-enabled.png](screenshots/render-logs-sentry-enabled.png). Deploy shown live: [render-deploy-live.png](screenshots/render-deploy-live.png).
- **Incident, recorded for honesty:** the first `SENTRY_DSN` set on the service was malformed. `init_sentry()` raised `BadDsn: Unsupported scheme ''` at import time, so every deploy between about 10:57 PM and 11:29 PM CT failed at startup. Render kept serving the previous good deploy, so the site stayed up. The value was corrected and the deploy went live at 11:34 PM CT. Follow-up: make `init_sentry` log a warning instead of crashing the API on a bad DSN.
- **Free-tier limits:** instances sleep after inactivity (first request can take about a minute) and the free database expires on 2027-01-02.

## Not covered

- Playwright browser suite and anything needing Docker (not run here).
- A deployed performance run: the k6 load test was not run against the live site (Render free tier).
- A server-generated error from the live API in Sentry: the event shown below was sent by a manual test script, not by the running service.
- The `scripts/check` wrapper's own output is not archived; the individual commands above are.
