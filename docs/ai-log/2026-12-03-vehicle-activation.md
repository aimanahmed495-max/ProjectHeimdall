# Draft AI assistance log: vehicle activation profile

- Request: finish presenter tasks; use existing YOLO vehicle classes rather than
  a new specialized model. No teammate messages were sent.
- Planned protected model/migration edits in
  `docs/agent/plans/situational-activation.md` before implementation.
- Added persisted general/vehicle camera profile with reversible migration and
  validation. Default-off flags in OSINT/vision preserve legacy behavior.
- Added vehicle example, backend profile display, filtered annotations/event
  writes and Active profile overlay. No auth, source-independence or time-window
  checks were removed. Documented lack of OCR, compute savings and offline replay.
- Validation in isolated Linux Python 3.12 environment: 113 OSINT tests, 53 vision
  tests; 91 backend tests using a temporary SQLite engine instead of PostgreSQL.
  The synthetic integration test covers two sources -> real API -> vehicle-only
  vision writes -> Dormant reset. Ruff and complexity checks pass.
- PostgreSQL upgrade and downgrade SQL generated successfully. Native PostgreSQL
  execution was blocked by this workspace's socket restriction. SQLite results
  do not validate PostgreSQL migration execution. Full scripts/check could not
  run because the prescribed three project virtualenvs are absent.
- No live providers, camera or model were used by tests. Mac Python 3.11, Docker
  migration and webcam acceptance remain pending user validation. No production
  database or real reports were modified.
