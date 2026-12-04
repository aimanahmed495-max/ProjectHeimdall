"""Real live pipeline entrypoint with a local presenter readiness signal."""

from __future__ import annotations

import sys
from pathlib import Path

from live_osint import LiveOsintRunner
from osint_agent import OsintAgent
from osint_client import HeimdallAPIClient
from osint_logging import configure_logging


class ReadyRunner(LiveOsintRunner):
    """Signal readiness after the real runner has authenticated and registered."""

    def _print_source_ids(self, source_ids: dict) -> None:
        super()._print_source_ids(source_ids)
        Path(sys.argv[1]).write_text("ready", encoding="utf-8")


def main() -> int:
    """Run the unchanged classifier, adapters and corroboration in a child process."""
    configure_logging()
    client = HeimdallAPIClient()
    client.authenticate()
    agent = OsintAgent(client=client)
    return ReadyRunner(client, agent, user_id=client.current_user_id()).run()


if __name__ == "__main__":
    sys.exit(main())
