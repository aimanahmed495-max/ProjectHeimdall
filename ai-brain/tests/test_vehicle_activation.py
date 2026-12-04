"""Synthetic two-source vehicle activation; no provider or network access."""

from datetime import datetime, timezone
from unittest.mock import Mock

import pytest
from camera_activation import CameraActivator
from corroboration import CorroborationTracker
from osint_settings import situational_activation_enabled


@pytest.mark.parametrize("enabled", [False, True])
def test_vehicle_profile_requires_two_independent_sources(enabled):
    client = Mock()
    activator = CameraActivator(client, camera_id=7, situational_activation=enabled)
    tracker = CorroborationTracker()
    now = datetime.now(timezone.utc)
    assert tracker.observe(1, "car", 11, now) is None
    assert tracker.observe(1, "truck", 12, now) is None
    client.put_camera_state.assert_not_called()
    corroboration = tracker.observe(2, "car", 21, now)
    activator.activate(corroboration)
    state = client.put_camera_state.call_args.args
    assert state[0] == 7
    assert state[1]["mode"] == "Active"
    if enabled:
        assert state[1]["detection_profile"] == "vehicle"
    else:
        assert "detection_profile" not in state[1]
    assert all(
        call.args[1]["status"] == "Corroborated"
        for call in client.patch_threat_event.call_args_list
    )


def test_person_corroboration_keeps_general_profile():
    client = Mock()
    tracker = CorroborationTracker()
    now = datetime.now(timezone.utc)
    tracker.observe(1, "person", 11, now)
    outcome = tracker.observe(2, "person", 21, now)
    CameraActivator(client, situational_activation=True).activate(outcome)
    assert client.put_camera_state.call_args.args[1]["detection_profile"] == "general"


def test_feature_flag_defaults_off_and_can_be_enabled(monkeypatch):
    monkeypatch.delenv("FEATURE_SITUATIONAL_ACTIVATION", raising=False)
    assert situational_activation_enabled() is False
    monkeypatch.setenv("FEATURE_SITUATIONAL_ACTIVATION", "true")
    assert situational_activation_enabled() is True
