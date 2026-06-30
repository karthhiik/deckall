from __future__ import annotations

import pytest

from app.config import settings
from app.core.public_urls import (
    CANONICAL_PUBLIC_APP_ORIGIN,
    build_public_app_url,
    normalize_public_frontend_origin,
)
from app.routers.v4_share import _share_base_url


def test_public_frontend_origin_rejects_localhost() -> None:
    assert normalize_public_frontend_origin("http://127.0.0.1:3000") == CANONICAL_PUBLIC_APP_ORIGIN
    assert normalize_public_frontend_origin("http://localhost:3000") == CANONICAL_PUBLIC_APP_ORIGIN


def test_public_frontend_origin_accepts_https_public_host() -> None:
    assert normalize_public_frontend_origin("https://ai.barise.in/") == "https://ai.barise.in"


def test_build_public_app_url_requires_internal_path() -> None:
    assert (
        build_public_app_url(
            "/presentations/share/share_123",
            public_origin="http://127.0.0.1:3000",
        )
        == "https://ai.barise.in/presentations/share/share_123"
    )
    with pytest.raises(ValueError, match="internal path"):
        build_public_app_url("http://127.0.0.1:3000/presentations/share/share_123")


def test_v4_share_base_url_uses_public_frontend_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "FRONTEND_ORIGIN", "http://127.0.0.1:3000")
    monkeypatch.setattr(settings, "PUBLIC_FRONTEND_URL", "https://ai.barise.in")

    assert _share_base_url() == "https://ai.barise.in"


def test_v4_share_base_url_never_returns_local_public_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "PUBLIC_FRONTEND_URL", "http://localhost:3000")

    assert _share_base_url() == "https://ai.barise.in"
