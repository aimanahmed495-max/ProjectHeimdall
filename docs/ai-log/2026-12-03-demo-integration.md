Closes #139
Closes #141
Closes #143

## What changed

Integrate the demo controls, optional Dormant preview and vehicle activation
profiles into main. PRs #140, #142 and #144 merged into their feature bases;
this follow-up brings the combined reviewed changes to the default branch.

Resolve configuration conflicts by retaining DEMO_FEED_PORT and the situational
feature flag. Retain the legacy VisionSettings defaults from the green #138
CI fix while adding Dormant/profile settings. Refresh the generated OpenAPI
schema for detection_profile. The original feature code and model/migration
plan are retained; no dependency or CI workflow changes are introduced.

## Acceptance / verification

- Local vision: 54 passed. Local OSINT: 113 passed.
- Local backend: 161 passed against an isolated SQLite engine/session factory.
  This does not substitute for PostgreSQL-backed CI.
- Ruff, generated API documentation check and git diff --check pass.
- Arham previously verified the source feature stack on Mac, including the
  PostgreSQL profile migration and live vehicle activation. The integrated
  branch still requires full CI and a final smoke check before merge.

## Could not verify

Full scripts/check cannot run in the isolated workspace: its three prescribed
virtualenvs are absent and local server sockets are restricted. PostgreSQL
integration and browser E2E must pass in CI. Do not use the demo database for
backend test fixtures. Draft until CI and teammate review are complete.

## Deployment and limits

Rebuild/migrate the API before enabling FEATURE_SITUATIONAL_ACTIVATION in both
OSINT and vision. All new runtime flags default off. Existing JWT protections,
two-source corroboration and its time window remain. No offline OSINT, RBAC,
OCR or plate recognition is added. Vehicle output filtering does not reduce
YOLO inference compute. This does not close hardware-streaming task #119.

## Checklist / assistance record

- [x] Prior feature AI log drafts, OWASP changes and migration plan retained.
- [x] Integration conflict resolution and validation recorded in this draft.
- [ ] PostgreSQL-backed and browser CI green on this integration PR.
- [ ] Teammate review before merge; refresh reviewed OWASP/API documentation.

AI assistance prepared and checked the integration after the user requested
bringing the remaining three features into main. The tested demo checkout is
kept separate; no live deployment or direct main push is performed.
