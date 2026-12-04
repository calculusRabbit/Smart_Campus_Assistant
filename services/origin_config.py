"""Shared trusted browser origins for REST and WebSocket access."""

import os
from urllib.parse import urlsplit

DEFAULT_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def get_allowed_origins() -> tuple[str, ...]:
    """Return explicitly trusted browser origins."""
    configured = os.environ.get("FRONTEND_ORIGIN")

    if configured is None:
        return DEFAULT_ORIGINS

    if not configured or any(char.isspace() or char in "*\\" for char in configured):
        raise ValueError("Invalid FRONTEND_ORIGIN")

    parsed = urlsplit(configured)
    port = parsed.port

    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or configured != f"{parsed.scheme}://{parsed.netloc}"
        or port == 0
    ):
        raise ValueError("Invalid FRONTEND_ORIGIN")

    if parsed.hostname in ("localhost", "127.0.0.1"):
        suffix = f":{port}" if port is not None else ""
        return (
            f"{parsed.scheme}://localhost{suffix}",
            f"{parsed.scheme}://127.0.0.1{suffix}",
        )

    return (configured,)


ALLOWED_ORIGINS = get_allowed_origins()
