"""Canonical public URL helpers for Server4 share links."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

CANONICAL_PUBLIC_APP_ORIGIN = "https://ai.barise.in"

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def _candidate_origins(value: Any) -> list[str]:
    if value is None:
        return []
    raw = str(value).strip()
    if not raw:
        return []
    return [part.strip().rstrip("/") for part in raw.split(",") if part.strip()]


def _normalize_origin(value: str) -> str:
    raw = value.strip().rstrip("/")
    if not raw:
        return ""
    try:
        parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    except Exception:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    host = parsed.hostname.lower()
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme}://{host}{port}"


def is_local_origin(value: Any) -> bool:
    for candidate in _candidate_origins(value):
        parsed = urlparse(candidate if "://" in candidate else f"https://{candidate}")
        if (parsed.hostname or "").lower() in _LOCAL_HOSTS:
            return True
    return False


def normalize_public_frontend_origin(value: Any = None) -> str:
    """Return a public HTTPS frontend origin, falling back to ai.barise.in.

    Share links are customer-facing, so local/dev origins must never leak into
    copied URLs even when the API is exercised from a local Vite session.
    """

    for candidate in _candidate_origins(value):
        origin = _normalize_origin(candidate)
        if not origin or is_local_origin(origin):
            continue
        if origin.startswith("https://"):
            return origin
    return CANONICAL_PUBLIC_APP_ORIGIN


def build_public_app_url(path: str, *, public_origin: Any = None) -> str:
    raw_path = (path or "").strip()
    if not raw_path or raw_path.startswith("//") or "://" in raw_path:
        raise ValueError("Public app URLs must be built from an internal path")
    if not raw_path.startswith("/"):
        raw_path = f"/{raw_path}"
    return f"{normalize_public_frontend_origin(public_origin)}{raw_path}"
