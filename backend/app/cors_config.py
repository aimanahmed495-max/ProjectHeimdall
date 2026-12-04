"""Allowed CORS origins read from the environment."""

import os
import re
from typing import List, Optional

DEFAULT_CORS_ORIGINS = [
    "http://localhost:8501",
    "http://127.0.0.1:8501",
]

# An origin is scheme://host[:port] with no path, query, or trailing slash.
_ORIGIN = re.compile(r"^https?://[^/\s,*]+$")


def parse_cors_origins(raw: Optional[str]) -> List[str]:
    """Turn a comma-separated origin list into validated origins.

    Args:
        raw: Value of ``CORS_ALLOWED_ORIGINS``, or None.

    Returns:
        The default local Streamlit origins when ``raw`` is unset or blank,
        otherwise the listed origins in order with duplicates removed.

    Raises:
        ValueError: If any entry is ``*``, empty, or not a plain
            ``http(s)://host[:port]`` origin.
    """

    if raw is None or not raw.strip():
        return list(DEFAULT_CORS_ORIGINS)

    origins: List[str] = []

    for entry in (item.strip() for item in raw.split(",")):
        if entry == "*":
            raise ValueError("CORS_ALLOWED_ORIGINS must not contain '*'.")

        if not entry:
            raise ValueError("CORS_ALLOWED_ORIGINS contains an empty entry.")

        if not _ORIGIN.match(entry):
            raise ValueError(
                f"CORS_ALLOWED_ORIGINS entry {entry!r} must look like "
                "http(s)://host[:port] with no path or trailing slash."
            )

        if entry not in origins:
            origins.append(entry)

    return origins


def cors_allowed_origins() -> List[str]:
    """Return the origins allowed to call the API from a browser."""

    return parse_cors_origins(os.getenv("CORS_ALLOWED_ORIGINS"))
