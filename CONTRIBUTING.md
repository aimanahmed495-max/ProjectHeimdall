# Contributing to Heimdall

Heimdall is a course project (CS 599 Senior Design 2). Every change is reviewed by the Team Lead and logged. This guide covers what a good change looks like. Setup steps live in [docs/DEVELOPER_SETUP.md](docs/DEVELOPER_SETUP.md); architecture is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Workflow

1. **Start from an issue.** Every bug fix or feature has a GitHub issue. Post test results and bug reports on the issue, not only in the pull request.
2. **Branch from `main`.** One task, one branch, one pull request. `main` is protected, so nothing is pushed to it directly. Name branches by type:
   - `feature/<topic>` for product changes
   - `fix/<topic>` for bug fixes
   - `chore/<topic>` for maintenance
   - `docs/<topic>` for documentation
   - `test/<topic>` and `ci/<topic>` for tests and CI
   - `agent/<task-id>` for coding-agent runs (see `docs/agent/TASKS.md`)
3. **Commit small, with [Conventional Commits](https://www.conventionalcommits.org/).** Use `feat:`, `fix:`, `docs:`, `chore:`, `test:`, `ci:` or `refactor:`, for example `fix(osint): never corroborate on unknown class`.
4. **Run the checks** (below) before you open the pull request.
5. **Open a pull request to `main`** using the template in `.github/PULL_REQUEST_TEMPLATE.md`. Start the body with `Closes #<issue>`, describe what changed, paste the check result, and list anything you could not verify. If you add a dependency, say why in the pull request.
6. **Get a teammate's review** before merging. The Team Lead verifies the pull request, the linked issue, and the AI log entry.

## Checks

CI runs on every pull request to `main`. To run the same checks locally:

```bash
bash scripts/check
```

It prints only failures and ends with `OK`. It needs the three virtualenvs that `scripts/agent-setup` builds under `.venv/` and a local PostgreSQL with the `test` user and database that the script exports. It runs Ruff (rules E, F, I, C901, max complexity 10), complexipy (max cognitive complexity 15), `alembic upgrade head`, and the backend, OSINT, vision, and frontend test suites.

Per-module commands are in the root [README](README.md#tests-and-linting). The browser console tests (`npm test` in `tests/frontend-console`) and the Playwright suite in `tests/e2e` run in CI.

## Code style

- Python 3.11 compatible, with type hints on public functions.
- Classes and public methods get docstrings with `Args:` and `Returns:`, in the style of `ai-brain/live_osint.py`.
- Keep modules small, with clear error handling. Use `logging` for new log events, not `print`.
- Tests never hit real services: no Groq, no ntfy.sh, no network. Use fakes or mocked `requests`. All test data is synthetic.

## Rules that must not break

These come from `AGENTS.md`:

1. OSINT and vision are HTTP clients of the backend. They never import `backend/` code or touch the database.
2. Domain rows are soft-deleted with `deleted_at`. Never add a hard delete.
3. Never weaken authentication: Argon2 hashing, signed expiring JWTs, `get_current_user` on every data route.
4. Configuration comes from environment variables. When you add one, update that module's `.env.example` in the same change.
5. Incomplete features sit behind a flag that defaults to off (`FEATURE_LIVE_OSINT`, `FEATURE_PI_CAMERA`).
6. Corroboration needs two distinct source ids with the same object class inside the window. Do not loosen it.
7. Every Alembic migration has a working downgrade.
8. A security-relevant behavior change updates `docs/OWASP_AUDIT.md` in the same pull request.

## Protected paths

Do not change `docker-compose.yml`, `.github/workflows/ci.yml`, `backend/alembic/versions/`, `backend/app/auth.py`, `backend/app/security.py`, or `backend/app/models.py` without a written plan first. Put the plan in `docs/agent/plans/<task-id>.md` and open a pull request with the plan only.

## Secrets and data

Never read, print, log, or commit a `.env` file or an API key. Use `.env.example` for structure. Never commit model weights or database dumps.

## AI usage log

`AI_USAGE_LOG.md` is the certified course log, and only the Team Lead edits it. When AI helped with a change, draft the entry in `docs/ai-log/` (one file per session day, or per task) with the course template fields: date, team member, tool, issue, branch, prompt, output summary, human review, and verification. List only commands you actually ran. The Team Lead reviews the draft, fills every `TODO (Aiman)`, and moves it into `AI_USAGE_LOG.md`.

## Releases

Release tags look like `v<major>.<minor>.<patch>` with an optional suffix (`v0.1.0-alpha`, `v0.5.0-alpha`, `v0.9.0-beta`). The Team Lead tags `main` after CI is green and publishes a GitHub release for the tag, marking prototype releases as pre-releases. The final course release is `v1.0.0-RELEASE`. Add each release to [CHANGELOG.md](CHANGELOG.md).
