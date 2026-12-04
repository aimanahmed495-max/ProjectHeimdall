# Draft AI usage entry — local demo controls

Request: replace terminal-based OSINT report submissions with a local interface
for the final showcase, preserving the existing corroboration pipeline.

Implementation: a loopback-only control server and browser page using existing
requests/python-dotenv dependencies. Separate ntfy and RSS submission buttons,
authenticated camera-state display, and Dormant reset retaining camera settings.
No direct Active action, model changes, migrations or database access.

Review points: backend credentials stay server-side; source submissions use a
separate HTTP client without the backend bearer token; write requests require
Host/Origin checks and a random request token. Delivery and activation are
reported separately. Reset does not clear the separate runner's tracker.

Validation: 15 focused mocked tests passed; Ruff and Python compilation passed.
The repository-wide scripts/check could not run because its expected .venv/backend,
.venv/osint and .venv/frontend environments are absent in the review workspace. Live verification on Arham's Mac remains
required, including Pending after one source, corroboration after a second,
preview activation, and capture stopping after reset. Team review pending.

Follow-up: added managed demo sessions for repeated showcase runs. The page
owns one real OSINT subprocess and an in-memory local RSS server. Prepare new
demo stops owned work, resets Dormant, rotates the topic and clears feed/tracker
state by replacing the session. Fixed argument-list execution, no shell.
Validation: 20 focused mocked tests pass, including startup cleanup and reset
failure, unique topics, owned process cleanup, and rejecting dead-worker status.
Ruff, compilation and JS syntax pass. Mac live verification remains pending.
