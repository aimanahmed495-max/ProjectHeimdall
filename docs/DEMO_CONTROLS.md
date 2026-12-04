# Local OSINT demo controls

Run from the repository root with existing OSINT requirements installed:

```bash
source .venv-p3/bin/activate
python ai-brain/demo_controls.py
```

Open **http://127.0.0.1:8002/** (use this exact address).
Credentials stay in `ai-brain/.env`, never in the browser. No new dependencies,
environment variables, backend routes or migrations are required.

## One-time setup

Stop the manually started OSINT and RSS FEED processes with Ctrl+C. Keep Docker
and the vision runner running. Click **Prepare new demo** on the controls page.
It starts its own local RSS server on port 8003 and real OSINT child process.
Logs appear in CONTROL. Wait for **Demo ready** before submitting reports.
The readiness signal confirms API login, classifier initialization and source
registration; successful live ntfy polling still depends on connectivity.

## Repeatable demonstration

1. Click Prepare new demo. Confirm Camera Dormant and Demo ready.
2. Submit ntfy; wait for classification and Pending status. Camera stays Dormant.
3. Submit the same report via RSS inside the corroboration window.
4. Confirm Corroborated events, Active camera and live vision detections.
5. Click Reset camera to Dormant; confirm inference stops. Capture also stops
   unless the optional Dormant preview is enabled.
6. For the next visitor, click Prepare new demo and repeat.

Prepare stops only the OSINT child process owned by the page, waits for it to
exit, resets the camera, and replaces the page's RSS store. Each session gets a
random ntfy topic passed to the child environment; no .env files are changed.
The child uses the real existing classifier, adapters, keyword filter,
corroboration rules and API. It cannot set Active without corroboration.
Old ntfy messages and RSS items therefore cannot leak into the new demo session.
Events already stored in PostgreSQL are retained. External OSINT runners must
remain stopped or they could independently activate the same camera.

Reset camera only changes the stored camera state. Prepare new demo also resets
the managed runner's memory and source history by replacing that session.
Preparing may take up to approximately 30 seconds plus API/cleanup time.
Starting a fresh session also obtains a fresh pipeline JWT. This does not fix
long-running production OSINT token renewal; prepare again before a session
whose token has expired. Vision remains a separate process using its own .env.

## Local scope

The server binds to 127.0.0.1 only, validates Host and mutation Origin headers,
and requires a random per-process token for writes. No CORS is enabled.
Backend JWTs are never sent to ntfy/RSS. The page launches only a fixed Python
entrypoint with the same interpreter; there is no shell or arbitrary command
execution endpoint. It terminates only child processes it created. Ctrl+C on
CONTROL closes the managed OSINT/RSS session; it does not reset the camera,
so click Reset to Dormant before stopping CONTROL.

This is a presenter tool, not production operator authorization. Do not expose
it through a tunnel/proxy. Reset uses the existing service account permissions.
It trusts local processes and existing environment configuration. Source rows
are reused by name, so their stored URLs may describe an earlier demo topic;
operational polling uses the current session's environment configuration.

Tests use synthetic data and mocked services:

```bash
python -m pytest ai-brain/tests/test_demo_controls.py ai-brain/tests/test_demo_session.py -q
```

For optional vehicle activation profiles, API rollout and connectivity recovery,
see [SITUATIONAL_ACTIVATION.md](SITUATIONAL_ACTIVATION.md).
