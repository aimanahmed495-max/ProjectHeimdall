# Vehicle activation profile

## Scope
Keep the existing classifier and two-source corroboration rule. With
`FEATURE_SITUATIONAL_ACTIVATION=true` in OSINT, a corroborated `vehicle`
category sets the target camera's detection profile to `vehicle`; other
categories use `general`. The flag defaults off. No new model or dependency.

## Protected paths
Add `CameraState.detection_profile` to `backend/app/models.py` and a reversible
Alembic migration after `0dafecf04f65`. Backfill existing rows to `general`,
validate `general` or `vehicle` in the API and database, and require `general`
for Dormant rows. Existing PUT clients omit the field and reset it to general.
No changes to authentication, Docker Compose, or existing migrations.

## Behavior
The backend persists the profile alongside mode in the same update. Vision
remains a read-only camera-state client. Its separate default-off
`FEATURE_SITUATIONAL_ACTIVATION` flag applies a vehicle output filter before
preview and event posting. Supported COCO labels: bicycle, car, motorcycle,
bus, truck. General keeps existing detection behavior. Missing or invalid
profile on an Active row fails closed when the vision flag is enabled.
Dormant retains the tested optional preview and never runs inference.

## Validation and rollout
Test API defaults, profile round trips, invalid inputs, Dormant constraints,
unauthenticated requests, migration upgrade/downgrade, vehicle corroboration,
mixed-detection filtering, live profile changes, legacy behavior and API
outage recovery. Run module suites, lint, complexity and scripts/check.
Rebuild the API to run its startup migration before enabling both clients.
Roll back client flags first; downgrade removes only the new column/constraint.
Update OWASP audit and draft AI log. Mac webcam demo remains a user-side check.

## Limits
This filters outputs of the existing detector, not model execution cost.
It does not read license plates, identify a reported vehicle, or add OCR.
The authenticated OSINT client selects the profile after corroboration;
the API's existing camera-write permission model is unchanged (no RBAC).
