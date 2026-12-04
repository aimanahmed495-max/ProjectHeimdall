"""Own an isolated RSS server and OSINT process for repeatable local demos."""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable

from demo_feed import DemoFeedServer, DemoFeedStore

PACKAGE = Path(__file__).resolve().parent


class DemoSession:
    """Control only this page's child process and in-memory RSS feed."""

    def __init__(self) -> None:
        """Start without creating processes or opening a listening port."""
        self.process = None
        self.feed = None
        self.feed_thread = None
        self.temp = None
        self.topic = ""
        self.ready = False
        self.lock = threading.Lock()

    def status(self) -> str:
        """Report process readiness without claiming successful source polling."""
        if self.process is None:
            return "No managed demo. Click Prepare new demo."
        if self.process.poll() is not None:
            return "OSINT process stopped. Check CONTROL and prepare a new demo."
        return "Demo ready" if self.ready else "Starting demo…"

    def prepare(self, reset_camera: Callable[[], dict]) -> dict:
        """Stop owned work, reset Dormant and start fresh independent sources."""
        with self.lock:
            self.close()
            reset_camera()
            try:
                return self._start()
            except Exception:
                self.close()
                raise

    def _start(self) -> dict:
        self.topic = "heimdall-demo-" + secrets.token_hex(16)
        self.feed = DemoFeedServer(8003, DemoFeedStore())
        self.feed_thread = threading.Thread(target=self.feed.serve_forever, daemon=True)
        self.feed_thread.start()
        self.temp = tempfile.TemporaryDirectory(prefix="heimdall-demo-")
        ready_path = Path(self.temp.name) / "ready"
        env = os.environ.copy()
        env.update(
            {
                "FEATURE_LIVE_OSINT": "true",
                "FEATURE_BLUESKY": "false",
                "NTFY_TOPIC": self.topic,
                "RSS_FEED_URL": "http://127.0.0.1:8003/feed.xml",
            }
        )
        self.process = subprocess.Popen(
            [sys.executable, "-u", str(PACKAGE / "demo_live.py"), str(ready_path)],
            cwd=PACKAGE,
            env=env,
        )
        self._wait_ready(ready_path)
        self.ready = True
        return {"message": "New demo ready. Camera reset; send ntfy first, then RSS."}

    def _wait_ready(self, ready_path: Path) -> None:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise ValueError("OSINT failed to start. Check CONTROL output.")
            if ready_path.is_file():
                return
            time.sleep(0.1)
        raise ValueError("OSINT startup timed out. Check CONTROL output.")

    def close(self) -> None:
        """Stop only owned work; never kill a process by name or modify history."""
        self.ready = False
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            self.process = None
        if self.feed is not None:
            self.feed.shutdown()
            self.feed.server_close()
            self.feed_thread.join(timeout=2)
            self.feed = None
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
