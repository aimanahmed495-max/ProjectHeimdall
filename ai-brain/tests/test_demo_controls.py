"""Synthetic tests for source delivery, token renewal and reset semantics."""

import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from demo_controls import ControlHandler, DemoControls  # noqa: E402


@pytest.fixture
def controls(monkeypatch):
    monkeypatch.setenv("RSS_FEED_URL", "http://localhost:8001/feed.xml")
    monkeypatch.setenv("OSINT_API_USERNAME", "synthetic-service")
    monkeypatch.setenv("OSINT_API_PASSWORD", "synthetic-test-password")
    monkeypatch.setenv("NTFY_TOPIC", "synthetic-topic")
    value = DemoControls()
    value.session = Mock(headers={})
    return value


def response(payload, status=200):
    result = Mock(status_code=status)
    result.json.return_value = payload
    return result


def test_expired_token_reauthenticates_once(controls):
    controls.session.headers["Authorization"] = "Bearer old"
    controls.session.request.side_effect = [
        response({}, 401),
        response({"camera_id": 1, "mode": "Dormant"}),
    ]
    controls.session.post.return_value = response({"access_token": "fresh"})
    assert controls.camera_state()["mode"] == "Dormant"
    assert controls.session.headers["Authorization"] == "Bearer fresh"
    assert controls.session.post.call_count == 1
    assert controls.session.request.call_count == 2


def test_reset_preserves_camera_settings(controls):
    controls.session.headers["Authorization"] = "Bearer synthetic"
    controls.session.request.side_effect = [
        response({"mode": "Active", "fps": 7, "resolution": "480p"}),
        response({"mode": "Dormant"}),
    ]
    assert controls.reset()["mode"] == "Dormant"
    assert controls.session.request.call_args.kwargs["json"] == {
        "mode": "Dormant",
        "fps": 7,
        "resolution": "480p",
    }


@pytest.mark.parametrize("text", ["", "  ", None, "a" * 2001])
def test_invalid_report_never_published(controls, text):
    with patch("demo_controls.requests.post") as publish:
        with pytest.raises(ValueError):
            controls.submit("ntfy", text)
        publish.assert_not_called()


def test_ntfy_request_never_uses_backend_bearer(controls):
    controls.session.headers["Authorization"] = "Bearer private"
    with patch("demo_controls.requests.post") as publish:
        controls.submit("ntfy", "Synthetic person report")
    assert "headers" not in publish.call_args.kwargs
    controls.session.request.assert_not_called()


def test_rss_accepts_expected_redirect_without_following(controls):
    with patch("demo_controls.requests.post", return_value=response({}, 303)) as post:
        controls.submit("rss", "Person & vehicle")
    assert post.call_args.kwargs["data"] == {"text": "Person & vehicle"}
    assert post.call_args.kwargs["allow_redirects"] is False


def test_rss_unexpected_status_is_not_success(controls):
    with patch("demo_controls.requests.post", return_value=response({}, 500)):
        with pytest.raises(ValueError):
            controls.submit("rss", "Synthetic report")


def test_ntfy_failure_is_not_success(controls):
    failed = response({}, 500)
    failed.raise_for_status.side_effect = requests.HTTPError()
    with patch("demo_controls.requests.post", return_value=failed):
        with pytest.raises(requests.HTTPError):
            controls.submit("ntfy", "Synthetic report")


def test_remote_rss_is_rejected(monkeypatch):
    monkeypatch.setenv("RSS_FEED_URL", "https://example.org/feed.xml")
    with pytest.raises(ValueError):
        DemoControls()


def test_reset_rejects_unconfirmed_mode(controls):
    controls.session.headers["Authorization"] = "Bearer synthetic"
    controls.session.request.side_effect = [
        response({"fps": 5, "resolution": "720p"}),
        response({"mode": "Active"}),
    ]
    with pytest.raises(ValueError):
        controls.reset()


@pytest.mark.parametrize(
    "host,origin,token",
    [
        ("untrusted.example:8002", "http://127.0.0.1:8002", "synthetic-token"),
        ("127.0.0.1:8002", "https://untrusted.example", "synthetic-token"),
        ("127.0.0.1:8002", "http://127.0.0.1:8002", "wrong-token"),
    ],
)
def test_untrusted_mutations_never_run(host, origin, token):
    handler = object.__new__(ControlHandler)
    handler.server = Mock(server_port=8002)
    handler.server.controls.csrf = "synthetic-token"
    handler.headers = {"Host": host, "Origin": origin, "X-Demo-Token": token}
    handler._json = Mock()
    handler._perform = Mock()
    handler.do_POST()
    assert handler._json.call_args.args[0] == 403
    handler._perform.assert_not_called()
