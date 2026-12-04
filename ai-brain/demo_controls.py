"""Loopback-only controls for submitting synthetic reports to the real pipeline."""

from __future__ import annotations

import json
import logging
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import requests
from demo_session import DemoSession
from dotenv import load_dotenv

LOG = logging.getLogger(__name__)
PAGE = Path(__file__).with_name("demo_controls.html")


class DemoControls:
    """Submit reports and access the authenticated API without exposing credentials."""

    def __init__(self, managed: bool = False) -> None:
        """Read existing environment settings and create a private API session."""
        self.api = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
        self.camera = int(os.getenv("CAMERA_ID", "1"))
        self.ntfy = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
        self.topic = os.getenv("NTFY_TOPIC", "")
        feed = os.getenv("RSS_FEED_URL", "http://localhost:8001/feed.xml")
        parsed = urlsplit(feed)
        if parsed.hostname not in {"localhost", "127.0.0.1"}:
            raise ValueError("Demo RSS controls require a local RSS_FEED_URL.")
        self.rss = feed.rsplit("/", 1)[0] + "/items"
        self.session = requests.Session()
        self.lock = threading.Lock()
        self.csrf = secrets.token_urlsafe(32)
        self.demo = DemoSession() if managed else None
        self.actions = threading.Lock()

    def prepare(self) -> dict:
        """Create fresh sources and OSINT memory while preserving stored history."""
        if self.demo is None:
            raise ValueError("Managed demo session is not enabled.")
        result = self.demo.prepare(self.reset)
        self.topic = self.demo.topic
        self.rss = "http://127.0.0.1:8003/items"
        return result

    def _login(self) -> None:
        username = os.getenv("OSINT_API_USERNAME")
        password = os.getenv("OSINT_API_PASSWORD")
        if not username or not password:
            raise ValueError("OSINT service-account credentials are missing.")
        response = self.session.post(
            self.api + "/auth/login",
            json={"username": username, "password": password},
            timeout=10,
        )
        response.raise_for_status()
        self.session.headers["Authorization"] = (
            "Bearer " + response.json()["access_token"]
        )

    def _api(self, method: str, path: str, **kwargs: object) -> dict:
        if "Authorization" not in self.session.headers:
            self._login()
        response = self.session.request(method, self.api + path, timeout=10, **kwargs)
        if response.status_code == 401:
            self._login()
            response = self.session.request(
                method,
                self.api + path,
                timeout=10,
                **kwargs,
            )
        response.raise_for_status()
        return response.json()

    def camera_state(self) -> dict:
        """Read actual camera state, refreshing the token once on HTTP 401."""
        with self.lock:
            state = self._api("GET", f"/camera-states/{self.camera}")
            state["demo_status"] = (
                self.demo.status() if self.demo else "External runner"
            )
            return state

    def reset(self) -> dict:
        """Set Dormant while preserving the current FPS and resolution settings."""
        with self.lock:
            path = f"/camera-states/{self.camera}"
            state = self._api("GET", path)
            updated = self._api(
                "PUT",
                path,
                json={
                    "mode": "Dormant",
                    "fps": state["fps"],
                    "resolution": state["resolution"],
                },
            )
            if updated.get("mode") != "Dormant":
                raise ValueError("API did not confirm Dormant mode.")
            return updated

    def submit(self, source: str, text: str) -> dict:
        """Publish to one source; delivery does not imply corroboration."""
        if self.demo and self.demo.status() != "Demo ready":
            raise ValueError("Prepare a new demo before submitting reports.")
        if not isinstance(text, str) or not text.strip() or len(text) > 2000:
            raise ValueError("Enter a report between 1 and 2000 characters.")
        text = text.strip()
        if source == "ntfy":
            if not self.topic or self.topic == "heimdall-demo-change-me":
                raise ValueError("Set a unique NTFY_TOPIC in ai-brain/.env first.")
            response = requests.post(
                f"{self.ntfy}/{self.topic}",
                data=text.encode("utf-8"),
                timeout=10,
            )
            response.raise_for_status()
        elif source == "rss":
            response = requests.post(
                self.rss,
                data={"text": text},
                timeout=10,
                allow_redirects=False,
            )
            if response.status_code != 303:
                raise ValueError(
                    "RSS feed did not confirm submission (expected HTTP 303)."
                )
        else:
            raise ValueError("Unknown report source.")
        return {"message": f"Report delivered to {source}. Await pipeline processing."}


class ControlServer(ThreadingHTTPServer):
    """Bind controls to loopback and share the private controller."""

    def __init__(self, controls: DemoControls) -> None:
        """Bind a fixed local port; the existing RSS server remains on 8001."""
        self.controls = controls
        super().__init__(("127.0.0.1", 8002), ControlHandler)


class ControlHandler(BaseHTTPRequestHandler):
    """Serve the page and a small same-origin control API."""

    def _trusted(self) -> bool:
        expected = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == expected

    def _reply(self, status: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: dict) -> None:
        self._reply(status, json.dumps(value).encode())

    def do_GET(self) -> None:
        """Serve the interface or the current camera state."""
        if not self._trusted():
            self._json(403, {"error": "Use http://127.0.0.1:8002/"})
            return
        if self.path == "/":
            page = PAGE.read_text().replace("__CSRF__", self.server.controls.csrf)
            self._reply(200, page.encode(), "text/html")
        elif self.path == "/state":
            self._perform(self.server.controls.camera_state)
        else:
            self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        """Accept only same-origin requests carrying the page's random token."""
        token = self.headers.get("X-Demo-Token", "")
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if (
            not self._trusted()
            or self.headers.get("Origin") != origin
            or not secrets.compare_digest(token, self.server.controls.csrf)
        ):
            self._json(403, {"error": "Reload the local controls page."})
            return
        with self.server.controls.actions:
            self._perform(self._action)

    def _action(self) -> dict:
        if self.path == "/new-demo":
            return self.server.controls.prepare()
        if self.path == "/reset":
            return self.server.controls.reset()
        if self.path != "/submit":
            raise ValueError("Unknown action.")
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > 12000:
            raise ValueError("Invalid report size.")
        payload = json.loads(self.rfile.read(length))
        if not isinstance(payload, dict):
            raise ValueError("Expected a report object.")
        return self.server.controls.submit(payload.get("source"), payload.get("text"))

    def _perform(self, action) -> None:
        try:
            self._json(200, action())
        except requests.RequestException as exc:
            status = exc.response.status_code if exc.response is not None else None
            message = (
                f"Service returned HTTP {status}."
                if status
                else "Service unavailable or timed out. Check its terminal."
            )
            self._json(
                502, {"error": message + " Delivery may be uncertain; check logs."}
            )
        except ValueError as exc:
            self._json(400, {"error": str(exc)[:240]})
        except (KeyError, TypeError, OSError):
            self._json(
                400, {"error": "Invalid input, configuration or service response."}
            )

    def log_message(self, format: str, *args: object) -> None:
        """Log status only, never submitted reports or credentials."""
        LOG.info("Controls HTTP response: %s", args[1] if len(args) > 1 else "")


def main() -> None:
    """Load existing OSINT configuration and run the local controls until Ctrl+C."""
    load_dotenv(Path(__file__).with_name(".env"))
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    server = ControlServer(DemoControls(managed=True))
    LOG.info("Demo controls: http://127.0.0.1:8002/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOG.info("Stopped demo controls.")
    finally:
        server.controls.demo.close()
        server.server_close()


if __name__ == "__main__":
    main()
