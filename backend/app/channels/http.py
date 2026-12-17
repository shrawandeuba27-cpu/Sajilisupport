"""The one HTTP client used to talk to Meta and to partners. Tests replace get_client() with a fake server."""

import httpx

_shared: httpx.Client | None = None


def get_client() -> httpx.Client:
    global _shared
    if _shared is None:
        # Redirects are never followed: a partner's address must not be able to bounce us to an internal one.
        _shared = httpx.Client(timeout=httpx.Timeout(10.0, connect=5.0), follow_redirects=False)
    return _shared


def close_client() -> None:
    global _shared
    if _shared is not None:
        _shared.close()
        _shared = None
