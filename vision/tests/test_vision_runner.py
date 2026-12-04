"""Unit tests for VisionRunner. No network, model, or camera."""

from __future__ import annotations

import logging

import pytest
from fakes import (
    FakeClient,
    FakeDetector,
    FakeFrame,
    FakeFrameSource,
    FakePreview,
    HeimdallAPIUnavailableError,
    make_settings,
)

from frame_sources import PI_CAMERA_MESSAGE
from throttle import DetectionThrottle
from vision_runner import VisionRunner


def advancing_clock(start: float = 0.0):
    """Return ``(clock, sleep)`` that advances time when sleep is called."""

    now = [start]

    def clock() -> float:
        return now[0]

    def sleep(delay: float) -> None:
        now[0] += delay

    return clock, sleep


def active_state(fps: float = 5) -> dict:
    return {
        "camera_id": 1,
        "mode": "Active",
        "fps": fps,
        "resolution": "720p",
    }


def dormant_state() -> dict:
    return {
        "camera_id": 1,
        "mode": "Dormant",
        "fps": 5,
        "resolution": "720p",
    }


def test_dormant_camera_does_not_open_or_post():
    client = FakeClient([dormant_state()])
    source = FakeFrameSource()
    detector = FakeDetector()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        detector,
        source,
        make_settings(state_poll_seconds=1.0),
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=1) == 0

    assert source.open_count == 0
    assert detector.calls == 0
    assert client.threat_events == []
    assert client.system_logs == []


def test_dormant_then_active_opens_and_posts():
    client = FakeClient([dormant_state(), active_state(fps=2)])
    source = FakeFrameSource()
    detector = FakeDetector([("person", 0.91, 10.0, 20.0, 100.0, 200.0)])
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        detector,
        source,
        make_settings(
            camera_id=7,
            state_poll_seconds=1.0,
            event_cooldown_seconds=0.0,
            active_fps=2.0,
        ),
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=2) == 0

    assert source.open_count >= 1
    assert detector.calls >= 1
    assert len(client.threat_events) >= 1
    event = client.threat_events[0]
    assert event["camera_id"] == 7
    assert event["status"] == "Pending"
    assert event["object_class"] == "person"
    assert client.system_logs[0]["module"] == "vision"


def test_active_then_dormant_closes_source():
    client = FakeClient([active_state(fps=2), dormant_state()])
    source = FakeFrameSource()
    detector = FakeDetector()
    clock, sleep = advancing_clock()
    settings = make_settings(
        state_poll_seconds=1.0,
        event_cooldown_seconds=0.0,
        active_fps=2.0,
    )
    runner = VisionRunner(
        client,
        detector,
        source,
        settings,
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=1) == 0
    posts_after_active = len(client.threat_events)
    assert source.open_count >= 1
    assert posts_after_active >= 1

    assert runner.run(max_cycles=1) == 0
    assert source.is_open is False
    assert source.close_count >= 1
    assert len(client.threat_events) == posts_after_active
    assert detector.calls == posts_after_active


def test_camera_404_logs_warning_and_keeps_polling(caplog):
    client = FakeClient([None, None])
    source = FakeFrameSource()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        FakeDetector(),
        source,
        make_settings(state_poll_seconds=1.0),
        sleep=sleep,
        clock=clock,
    )

    with caplog.at_level(logging.WARNING):
        assert runner.run(max_cycles=2) == 0

    assert source.open_count == 0
    assert client.threat_events == []
    assert any("not found" in record.message.lower() for record in caplog.records)


def test_runner_never_writes_camera_state():
    client = FakeClient([active_state(fps=2)])
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        FakeDetector(),
        FakeFrameSource(),
        make_settings(
            state_poll_seconds=1.0,
            event_cooldown_seconds=0.0,
            active_fps=2.0,
        ),
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=1) == 0
    # FakeClient raises AssertionError if post/set_camera_state are called.
    assert not hasattr(client, "set_camera_state_called")


def test_frame_pacing_follows_active_fps():
    client = FakeClient([active_state()])
    source = FakeFrameSource()
    detector = FakeDetector()
    sleeps: list[float] = []
    now = [0.0]

    def clock() -> float:
        return now[0]

    def sleep(delay: float) -> None:
        sleeps.append(delay)
        now[0] += delay

    runner = VisionRunner(
        client,
        detector,
        source,
        make_settings(
            state_poll_seconds=1.0,
            event_cooldown_seconds=0.0,
            active_fps=60.0,
        ),
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=1) == 0

    assert sleeps
    assert all(pytest.approx(delay, rel=1e-6) == 1.0 / 60.0 for delay in sleeps)
    assert detector.calls == len(sleeps) == 60


def test_dormant_idle_follows_dormant_fps():
    client = FakeClient([dormant_state()])
    sleeps: list[float] = []
    now = [0.0]

    def clock() -> float:
        return now[0]

    def sleep(delay: float) -> None:
        sleeps.append(delay)
        now[0] += delay

    runner = VisionRunner(
        client,
        FakeDetector(),
        FakeFrameSource(),
        make_settings(dormant_fps=15.0),
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=1) == 0

    assert sleeps == [pytest.approx(1.0 / 15.0)]


def test_api_unavailable_keeps_polling_and_releases_source(caplog):
    client = FakeClient()
    source = FakeFrameSource()
    clock, sleep = advancing_clock()
    calls = {"n": 0}

    def flaky_get(camera_id: int):
        calls["n"] += 1
        if calls["n"] == 1:
            return active_state(fps=2)
        raise HeimdallAPIUnavailableError("down")

    client.get_camera_state = flaky_get  # type: ignore[method-assign]
    runner = VisionRunner(
        client,
        FakeDetector(),
        source,
        make_settings(
            state_poll_seconds=1.0,
            event_cooldown_seconds=0.0,
            active_fps=2.0,
        ),
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=1) == 0
    assert source.open_count >= 1

    with caplog.at_level(logging.WARNING):
        assert runner.run(max_cycles=1) == 0

    assert source.is_open is False
    assert any("unavailable" in record.message.lower() for record in caplog.records)


def test_keyboard_interrupt_closes_source_and_returns_zero():
    client = FakeClient()
    source = FakeFrameSource()
    clock, sleep = advancing_clock()

    def boom(_camera_id: int):
        raise KeyboardInterrupt()

    client.get_camera_state = boom  # type: ignore[method-assign]
    runner = VisionRunner(
        client,
        FakeDetector(),
        source,
        make_settings(),
        sleep=sleep,
        clock=clock,
    )
    source.open()

    assert runner.run(max_cycles=1) == 0
    assert source.is_open is False
    assert source.close_count >= 1


def test_pi_source_failure_exits_one():
    client = FakeClient([active_state(fps=2)])
    source = FakeFrameSource(fail_open=RuntimeError(PI_CAMERA_MESSAGE))
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        FakeDetector(),
        source,
        make_settings(state_poll_seconds=1.0),
        sleep=sleep,
        clock=clock,
    )

    assert runner.run(max_cycles=1) == 1
    assert source.is_open is False


def test_throttle_posts_once_inside_cooldown_then_again():
    clock, _sleep = advancing_clock()
    throttle = DetectionThrottle(cooldown_seconds=10.0, clock=clock)

    assert throttle.allow("person") is True
    assert throttle.allow("person") is False
    assert throttle.allow("car") is True
    _sleep(10.0)
    assert throttle.allow("person") is True


def test_runner_applies_throttle_across_frames():
    client = FakeClient([active_state(fps=5)])
    source = FakeFrameSource()
    detector = FakeDetector(
        [
            ("person", 0.9, 10.0, 20.0, 100.0, 200.0),
            ("car", 0.8, 30.0, 40.0, 130.0, 140.0),
        ]
    )
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        detector,
        source,
        make_settings(
            state_poll_seconds=1.0,
            event_cooldown_seconds=30.0,
            active_fps=5.0,
        ),
        sleep=sleep,
        clock=clock,
        throttle=DetectionThrottle(30.0, clock=clock),
    )

    assert runner.run(max_cycles=1) == 0

    classes = [event["object_class"] for event in client.threat_events]
    assert classes.count("person") == 1
    assert classes.count("car") == 1


def test_active_frames_update_fake_preview():
    frame = FakeFrame("cam")
    client = FakeClient([active_state(fps=2)])
    source = FakeFrameSource(frames=[("frame-1", frame)])
    detector = FakeDetector([("person", 0.88, 10.0, 20.0, 100.0, 200.0)])
    preview = FakePreview()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        detector,
        source,
        make_settings(
            state_poll_seconds=1.0,
            event_cooldown_seconds=0.0,
            active_fps=2.0,
        ),
        sleep=sleep,
        clock=clock,
        preview=preview,
    )

    assert runner.run(max_cycles=1) == 0

    assert preview.shown
    shown_frame, shown_detections = preview.shown[0]
    assert shown_frame is frame
    assert shown_detections == [("person", 0.88, 10.0, 20.0, 100.0, 200.0)]
    assert preview.close_count >= 1


def test_dormant_closes_preview_without_show():
    client = FakeClient([dormant_state()])
    preview = FakePreview()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        FakeDetector(),
        FakeFrameSource(),
        make_settings(state_poll_seconds=1.0),
        sleep=sleep,
        clock=clock,
        preview=preview,
    )

    assert runner.run(max_cycles=1) == 0

    assert preview.shown == []
    assert preview.close_count >= 1


def test_optional_dormant_preview_never_infers_or_posts():
    client = FakeClient([dormant_state(), dormant_state()])
    source, detector, preview = FakeFrameSource(), FakeDetector(), FakePreview()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        detector,
        source,
        make_settings(show_window=True, dormant_preview=True, dormant_preview_fps=1),
        clock=clock,
        sleep=sleep,
        preview=preview,
    )
    assert runner.run(max_cycles=2) == 0
    assert source.read_count == len(preview.shown) == 2
    assert source.open_count == 1
    assert source.is_open is False
    assert detector.calls == 0
    assert client.threat_events == client.system_logs == []
    assert clock() == 2.0


def test_optional_preview_transitions_keep_capture_but_stop_inference():
    client = FakeClient([dormant_state(), active_state(), dormant_state()])
    source, detector, preview = FakeFrameSource(), FakeDetector(), FakePreview()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        detector,
        source,
        make_settings(
            show_window=True, dormant_preview=True, active_fps=2, state_poll_seconds=1
        ),
        clock=clock,
        sleep=sleep,
        preview=preview,
    )
    runner._run_cycle()
    assert detector.calls == 0
    runner._run_cycle()
    active_calls = detector.calls
    assert active_calls == 2
    posts = len(client.threat_events)
    runner._run_cycle()
    assert detector.calls == active_calls
    assert len(client.threat_events) == posts
    assert preview.shown[-1][1] == []
    assert source.open_count == 1
    assert source.is_open
    runner._close_source()


def test_optional_preview_without_window_does_not_capture():
    source = FakeFrameSource()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        FakeClient(),
        FakeDetector(),
        source,
        make_settings(dormant_preview=True, show_window=False),
        clock=clock,
        sleep=sleep,
    )
    assert runner.run(max_cycles=1) == 0
    assert source.open_count == source.read_count == 0


def test_api_failure_releases_optional_dormant_capture():
    client, source = FakeClient(), FakeFrameSource()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client,
        FakeDetector(),
        source,
        make_settings(show_window=True, dormant_preview=True),
        clock=clock,
        sleep=sleep,
        preview=FakePreview(),
    )
    runner._run_cycle()
    assert source.is_open
    client.raise_on_get = HeimdallAPIUnavailableError("synthetic outage")
    runner._run_cycle()
    assert not source.is_open


def test_unknown_mode_does_not_start_optional_preview():
    source = FakeFrameSource()
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        FakeClient([{"mode": "Unexpected"}]),
        FakeDetector(),
        source,
        make_settings(show_window=True, dormant_preview=True),
        clock=clock,
        sleep=sleep,
        preview=FakePreview(),
    )
    runner.run(max_cycles=1)
    assert source.open_count == source.read_count == 0


@pytest.mark.parametrize("enabled", [False, True])
def test_vehicle_profile_filters_annotations_and_posts(enabled):
    state = {**active_state(), "detection_profile": "vehicle"}
    client, preview = FakeClient([state]), FakePreview()
    detector = FakeDetector([
        (name, 0.9, 1.0, 2.0, 3.0, 4.0)
        for name in ("person", "car", "truck", "bus", "motorcycle", "bicycle", "bottle")
    ])
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client, detector, FakeFrameSource(),
        make_settings(situational_activation=enabled),
        clock=clock, sleep=sleep, preview=preview,
    )
    runner.run(max_cycles=1)
    expected = {"car", "truck", "bus", "motorcycle", "bicycle"}
    if not enabled:
        expected.update({"person", "bottle"})
    assert {e["object_class"] for e in client.threat_events} == expected
    assert {d[0] for d in preview.shown[0][1]} == expected
    assert preview.profiles[0] == ("vehicle" if enabled else None)


@pytest.mark.parametrize("profile", [None, "plate", "", {"bad": "value"}])
def test_invalid_profile_pauses_capture_when_feature_enabled(profile):
    state = {**active_state(), "detection_profile": profile}
    source, detector = FakeFrameSource(), FakeDetector()
    clock, sleep = advancing_clock()
    client = FakeClient([state])
    VisionRunner(
        client, detector, source, make_settings(situational_activation=True),
        clock=clock, sleep=sleep,
    ).run(max_cycles=1)
    assert source.open_count == detector.calls == 0
    assert client.threat_events == []


def test_vehicle_then_general_updates_filter_without_restart():
    client = FakeClient([
        {**active_state(), "detection_profile": "vehicle"},
        {**active_state(), "detection_profile": "general"},
    ])
    preview = FakePreview()
    detector = FakeDetector([
        (name, 0.9, 1.0, 2.0, 3.0, 4.0) for name in ("person", "car")
    ])
    clock, sleep = advancing_clock()
    runner = VisionRunner(
        client, detector, FakeFrameSource(),
        make_settings(situational_activation=True),
        clock=clock, sleep=sleep, preview=preview,
    )
    runner._run_cycle()
    assert {d[0] for d in preview.shown[-1][1]} == {"car"}
    runner._run_cycle()
    assert {d[0] for d in preview.shown[-1][1]} == {"car", "person"}
    runner._close_source()
