# k6 load test

`load.js` logs in once, then reads `/health`, `/ready`, `/sources`, `/threat-events` and `/camera-states` in two stages:

| Stage | Virtual users | When |
|---|---|---|
| ramp | 0 to 20, hold, down | 0 to 70 s |
| stress | 0 to 100, hold, down | starts at 80 s, ends at 140 s |

Thresholds (the run exits non-zero if either fails): p95 request duration under 500 ms, failed requests under 1%.

## Run

Install k6 (https://grafana.com/docs/k6/latest/set-up/install-k6/), start the stack, and use a synthetic user (not a real account):

```bash
export K6_USERNAME=loadtest
export K6_PASSWORD='choose-a-test-password'
# Local stack
k6 run scripts/k6/load.js
# Deployed stack
BASE_URL=https://api.example.org k6 run scripts/k6/load.js
```

The user must exist. Create it once, for example with `POST /auth/register`, or use a seeded account on a local stack. Use a throwaway password and set the variables in your shell; do not put them in a file in the repo.

Quick smoke run (about a fifth of the duration): `K6_STAGE_SCALE=0.2 k6 run scripts/k6/load.js`.

## Notes
- The password and token are never printed. If login fails, the script prints only the HTTP status. Repeated wrong passwords trigger the API's login lockout (HTTP 429), so check the credentials before re-running.
- Run it against your own deployment only, not against a service you do not control.
- Results for this project go in `docs/validation/performance.md`. Record numbers only from a real run, with the environment they came from.
