# Performance validation (k6)

Script: `scripts/k6/load.js` (see `scripts/k6/README.md`). Thresholds: p95 under 500 ms, failed requests under 1%.

## Run 1: local, development hardware only

Measured 2026-12-03 in the agent sandbox. This is **not** a measurement of the deployed system. Repeat against the live URL with `BASE_URL=... k6 run scripts/k6/load.js` and add the result below before submission.

| Item | Value |
|---|---|
| k6 | v0.55.0 |
| Target | API from branch `agent/T26` (includes `/ready`), one uvicorn worker |
| Database | local PostgreSQL 16, same machine |
| Machine | 2 vCPU Linux sandbox; k6, API and database all shared it |
| Data | near-empty test database, one synthetic user |
| Stages | ramp to 20 VUs (70 s), then stress to 100 VUs (60 s), 1 s think time |

Results (whole run, ramp and stress combined; per-stage figures were not separated):

| Metric | Value |
|---|---|
| Requests | 23,181 |
| Throughput | 164.9 requests/s average |
| Latency avg / median | 43.96 ms / 25.79 ms |
| Latency p90 / p95 | 112.03 ms / 152.06 ms |
| Latency max | 549.94 ms |
| Failed requests | 0.00% (0 of 23,181) |
| Checks | 100% (23,180 of 23,180 passed) |
| Thresholds | both passed (p95 < 500 ms, failed < 1%) |

Caveats: the load generator competed with the server for 2 CPUs, the database held almost no rows, and there was no network latency or TLS. Expect different numbers on the deployed host and with real data volume.

## Run 2: deployed URL

NOT RUN. Needs the live deployment.
