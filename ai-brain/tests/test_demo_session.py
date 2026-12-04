"""Check managed-demo isolation and ownership without live services."""

import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from demo_session import DemoSession  # noqa: E402


def start_fakes():
    """Patch all process, listener and thread creation for session tests."""
    from contextlib import ExitStack

    stack = ExitStack()
    stack.enter_context(patch("demo_session.DemoFeedServer"))
    stack.enter_context(patch("demo_session.threading.Thread"))
    child = stack.enter_context(patch("demo_session.subprocess.Popen"))
    child.return_value.poll.return_value = None
    stack.enter_context(patch.object(DemoSession, "_wait_ready"))
    return stack, child


def test_prepare_uses_fresh_topic_and_empty_feed():
    session = DemoSession()
    reset = Mock(return_value={"mode": "Dormant"})
    stack, child = start_fakes()
    with stack:
        session.prepare(reset)
        first_topic = session.topic
        first_process = session.process
        session.prepare(reset)
        assert session.topic != first_topic
        assert reset.call_count == 2
        first_process.terminate.assert_called_once()
        env = child.call_args.kwargs["env"]
        assert env["NTFY_TOPIC"] == session.topic
        assert env["RSS_FEED_URL"] == "http://127.0.0.1:8003/feed.xml"
        assert env["FEATURE_BLUESKY"] == "false"
        assert child.call_args.kwargs.get("shell", False) is False
        assert session.status() == "Demo ready"
        session.close()


def test_reset_failure_never_starts_pipeline():
    session = DemoSession()
    with patch.object(session, "_start") as start:
        with pytest.raises(ValueError):
            session.prepare(Mock(side_effect=ValueError("Reset failed")))
        start.assert_not_called()


def test_startup_failure_cleans_owned_resources():
    session = DemoSession()
    stack, child = start_fakes()
    with stack, patch.object(session, "_wait_ready", side_effect=ValueError("failed")):
        with pytest.raises(ValueError):
            session.prepare(Mock())
        child.return_value.terminate.assert_called_once()
        assert session.feed is None
        assert session.temp is None
        assert session.process is None
        assert not session.ready


def test_dead_worker_is_not_ready():
    session = DemoSession()
    session.process = Mock()
    session.process.poll.return_value = 1
    session.ready = True
    assert session.status() != "Demo ready"


def test_no_owned_process_means_no_process_killed():
    session = DemoSession()
    with patch("demo_session.subprocess.Popen") as launch:
        session.close()
        launch.assert_not_called()
    assert session.status().startswith("No managed demo")
