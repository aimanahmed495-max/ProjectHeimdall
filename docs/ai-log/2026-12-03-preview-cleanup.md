# Draft AI usage — preview cleanup

Reported: on macOS, camera capture stops after Dormant reset, but the OpenCV
window remains frozen and Python shows Not Responding.

Code review found close() destroyed HighGUI windows without servicing GUI events
after destruction; subsequent Dormant calls returned immediately. Proposed fix:
pump events before/after destruction and on subsequent idle calls once the GUI
backend has been initialized. Disabled/headless paths remain no-ops. No camera
state, API, classifier or model behavior changes.

Regression tests cover event order, idle servicing and reopening after close.
Real macOS verification is required; mocked tests cannot establish native Cocoa
window behavior. This is an inferred cause, not a confirmed platform fix yet.
