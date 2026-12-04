"""Exercise corroboration -> real API profile -> filtered vision event writes."""

from datetime import datetime, timezone
from pathlib import Path


class ApiBridge:
    """Adapt authenticated TestClient calls to the two module client protocols."""

    def __init__(self, client):
        self.client = client

    def patch_threat_event(self, event_id, update):
        return self._json(self.client.patch(f"/threat-events/{event_id}", json=update))

    def put_camera_state(self, camera_id, state):
        return self._json(self.client.put(f"/camera-states/{camera_id}", json=state))

    def get_camera_state(self, camera_id):
        return self._json(self.client.get(f"/camera-states/{camera_id}"))

    def post_threat_event(self, event):
        return self._json(self.client.post("/threat-events", json=event))

    def post_system_log(self, entry):
        return self._json(self.client.post("/system-logs", json=entry))

    @staticmethod
    def _json(response):
        assert response.status_code in (200, 201), response.text
        return response.json()


def test_vehicle_corroboration_to_persisted_profile_and_detection(client, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root / "ai-brain"))
    monkeypatch.syspath_prepend(str(root / "vision"))
    from camera_activation import CameraActivator
    from corroboration import CorroborationTracker

    from vision.tests.fakes import (
        FakeDetector,
        FakeFrameSource,
        FakePreview,
        make_settings,
    )
    from vision.vision_runner import VisionRunner

    api = ApiBridge(client)
    camera = {"camera_id": 1, "mode": "Dormant", "fps": 5, "resolution": "720p"}
    assert client.post("/camera-states", json=camera).status_code == 201
    tracker = CorroborationTracker()
    now = datetime.now(timezone.utc)
    for index in (1, 2):
        source = client.post("/sources", json={
            "source_name": f"synthetic-feed-{index}", "source_type": "synthetic",
            "url": f"https://example.com/{index}", "reliability_score": 0.8,
        }).json()
        event = api.post_threat_event({
            "source_id": source["source_id"], "object_class": "vehicle",
            "confidence_score": 0.9,
        })
        outcome = tracker.observe(
            source["source_id"], "vehicle", event["event_id"], now
        )
        if index == 1:
            assert outcome is None
            assert api.get_camera_state(1)["mode"] == "Dormant"
    CameraActivator(api, situational_activation=True).activate(outcome)
    assert api.get_camera_state(1)["detection_profile"] == "vehicle"
    preview = FakePreview()
    now_monotonic = [0.0]

    def sleep(delay):
        now_monotonic[0] += delay

    runner = VisionRunner(
        api, FakeDetector([
            ("person", 0.95, 1.0, 2.0, 3.0, 4.0),
            ("car", 0.91, 1.0, 2.0, 3.0, 4.0),
        ]), FakeFrameSource(), make_settings(situational_activation=True),
        clock=lambda: now_monotonic[0], sleep=sleep, preview=preview,
    )
    runner.run(max_cycles=1)
    events = client.get("/threat-events").json()
    vision_events = [e for e in events if e["camera_id"] == 1]
    assert [e["object_class"] for e in vision_events] == ["car"]
    assert all(e["status"] == "Corroborated" for e in events if e["source_id"])
    assert preview.profiles[0] == "vehicle"
    assert api.get_camera_state(1)["mode"] == "Active"
    api.put_camera_state(1, camera)
    assert api.get_camera_state(1)["detection_profile"] == "general"
