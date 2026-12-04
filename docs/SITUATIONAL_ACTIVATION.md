# Vehicle activation using the existing detector

Requires the demo controls and Dormant preview changes (89461d4).
This feature does not add a model or new Python dependency.

## Install and enable

Stop CONTROL and VISION with Ctrl+C, then from the repository root:

```bash
docker compose up -d --build api
docker compose ps
curl -fsS http://localhost:8000/health
docker compose exec api sh -c 'cd backend && alembic current'
```

API startup runs the new reversible migration, `8f41e2c6a903`. Existing camera
rows become `detection_profile=general`. Wait for the API to become healthy
before starting clients. Do not seed again or delete any database volume.

In CONTROL:

```bash
FEATURE_SITUATIONAL_ACTIVATION=true python ai-brain/demo_controls.py
```

In VISION:

```bash
(cd vision && FEATURE_SITUATIONAL_ACTIVATION=true VISION_SHOW_WINDOW=true VISION_DORMANT_PREVIEW=true VISION_DORMANT_PREVIEW_FPS=1 python main.py)
```

Both commands assume `.venv-p3` is activated. Prefixes override dotenv defaults
for these processes only. CONTROL passes the flag to its managed OSINT child.
Manual OSINT/RSS processes must remain stopped.

## Acceptance demonstration

1. Open http://127.0.0.1:8002/ and refresh the page to load the updated controls.
2. Prepare new demo. Confirm Dormant, Demo ready, and small NO INFERENCE preview.
3. Choose Vehicle example. This sets synthetic text; it does not submit anything.
4. Send ntfy, wait for its classified event. Camera must remain Dormant.
5. Send RSS with the same text inside 300 seconds.
6. Confirm **Corroborated vehicle** in CONTROL, camera Active, and backend
   detection profile vehicle. The real classifier decides the class; if it
   reports something else, inspect the output rather than forcing the camera.
7. Active preview reads `ACTIVE | VEHICLE`. Only bicycle, car, motorcycle, bus,
   and truck boxes and events are retained. With no vehicle in the image, seeing
   no boxes is correct. Use a consented live scene or clearly labeled demo image;
   a screen image is only a detector demonstration, not a real incident.
8. Reset Dormant. Confirm general profile, low-rate preview and no new inference.
9. Prepare new demo, choose Person example and repeat. Confirm Active/general
   with the original all-class behavior. Repeat the whole cycle once more.

## Contract and limits

The authenticated camera API accepts `detection_profile: general | vehicle`
on camera creation and full PUT updates. The default is general, so existing
clients remain compatible. Dormant/vehicle is rejected. OSINT sets the field
only with its default-off feature flag. Vision only reads camera state.

With the vision flag enabled, a missing or invalid Active profile pauses capture
until a valid state arrives. With the flag disabled, legacy all-class detection
continues. Deploy the API first, then enable both clients. The stored profile
is configuration, not proof that a camera or detector is running.

Vehicle filtering happens **after normal YOLO inference**. It does not lower
model compute, identify a specific car, read license plates, perform OCR, or
provide a specialized model. Person/crowd/package keep general behavior.
Camera selection and the two-source/time-window rule are unchanged. No RBAC
has been added; existing authenticated camera-write permissions still apply.

## Connectivity and recovery

The backend, database, existing loaded YOLO model and local preview can run
without Internet. New live OSINT corroboration still needs ntfy and Groq.
An upstream failure must not be presented as a successful activation. Do not
replace independent-source checks with a direct Active button for that claim.

If Internet fails, describe that dependency, use the already Active local vision
demo if available, or show a clearly labeled recording of the successful flow.
Download/cache model weights and record a working demonstration beforehand.
Do not claim automatic offline OSINT recovery or durable report replay; neither
is implemented. After connectivity returns, Prepare new demo and send fresh
reports. Failed classification may already have consumed the source item.

If the local API is unavailable, vision closes capture at the next failed poll,
continues retrying and resumes only from a successfully read state. It does not
change the stored camera mode. Unsent detections are not durably queued.

## Verification and rollback

```bash
python -m pytest vision/tests -q
python -m pytest ai-brain/tests -q
git diff --check
```

Backend API tests require a separate test PostgreSQL database. Never run the
backend test suite against the demonstration database: its fixtures delete rows.
Run the repository CI checks against its test database before merging.

To disable targeted detection, stop both clients and restart without their
FEATURE_SITUATIONAL_ACTIVATION prefixes, then Prepare new demo. Leave the
additive migration in place. A full schema rollback requires deploying the old
API and running `alembic downgrade 0dafecf04f65`; that removes the new profile
only. Do not downgrade while the updated API is serving requests.
