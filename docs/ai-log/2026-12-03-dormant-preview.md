# Draft AI usage — optional Dormant preview

Request: let the laptop camera show a low-rate Dormant feed while keeping
classification and detection processing gated on Active camera state.

Implementation: VISION_DORMANT_PREVIEW defaults to false. With it and
VISION_SHOW_WINDOW enabled, capture remains open in Dormant and displays a
320x180 copy at VISION_DORMANT_PREVIEW_FPS (default 1). No detector or
detection-write calls run in that branch. Active processing is unchanged.
Unknown/missing state, API errors and process exit release capture.

Scope: local OpenCV preview only, not browser streaming, Pi camera support,
hardware resolution/FPS control, footage recording or measured cost savings.
The source may still capture internally at its driver-selected settings.

Validation: 45 vision tests passed; Ruff and compilation passed. New tests
cover disabled behavior, transition behavior, no Dormant inference/writes,
low-rate pacing, resize labeling, and failure cleanup. Live Mac check pending.
Repository-wide checks need the project's separate environments/PostgreSQL.
