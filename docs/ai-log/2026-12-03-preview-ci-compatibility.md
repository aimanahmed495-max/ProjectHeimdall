# Draft: preview pipeline integration compatibility

- CI on PR #138 failed in e2e-pipeline after successful OSINT corroboration.
  Run 47272647235, job 144838722468: the legacy VisionSettings constructor lacked
  show_window, active_fps and dormant_fps. Five pipeline cases passed; one failed.
- Inspecting the integration test also found its detector fake still returned
  two values instead of class/confidence/xyxy required by the preview interface.
- Integrated current main into the preview branch, retained default-off preview
  and added constructor defaults matching existing environment defaults. Updated
  the integration fake to emit six-value boxed detections. No tests disabled,
  assertions weakened, dependencies changed or auth checks bypassed.
- Added regression coverage for legacy settings callers. Local vision tests and
  a frame smoke check with the actual integration fake pass. Full HTTP/Postgres
  E2E cannot run in the isolated workspace because sockets are restricted; GitHub
  CI must confirm the repair. Existing scripts/check virtualenvs are absent.
- This fixes the preview prerequisite only. The tested showcase working tree
  and its running Docker stack should remain unchanged during PR validation.
