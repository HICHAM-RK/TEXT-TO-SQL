"""Restrict single-installation provider credentials to local API clients."""

from urllib.parse import urlsplit

from fastapi import HTTPException, Request

from text_to_sql_api.config import Settings

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def require_local_ai(request: Request, settings: Settings) -> None:
    origin = request.headers.get("origin")
    if (
        settings.environment == "production"
        or request.client is None
        or request.client.host not in _LOOPBACK
        or (settings.environment != "test" and request.url.hostname not in _LOOPBACK)
        or (
            origin is not None
            and (origin not in settings.cors_origins or urlsplit(origin).hostname not in _LOOPBACK)
        )
    ):
        raise HTTPException(403, "AI credentials are available only in the local installation.")
