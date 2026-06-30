"""Export "no failure" guarantee: a deck is never exported with render-failure
placeholder slides. ``capture_deck_screenshots_strict`` raises
``DeckRenderIncompleteError`` listing the failed slides so the export route can
return a clear, retryable 409 instead of shipping a broken file.
"""

from __future__ import annotations

import asyncio

import pytest

import app.services.v4.slide_screenshot as ss
from app.services.v4.slide_screenshot import (
    CapturedSlidePage,
    DeckRenderIncompleteError,
    capture_deck_screenshots_strict,
)


def _page(index: int, failed: bool = False) -> CapturedSlidePage:
    return CapturedSlidePage(
        png=b"\x89PNG\r\n\x1a\n",
        slide_index=index,
        viewport_width=1920,
        viewport_height=1080,
        failed=failed,
    )


def test_strict_capture_returns_pngs_when_all_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_pages(**kwargs):
        return [_page(0), _page(1), _page(2)]

    monkeypatch.setattr(ss, "capture_deck_render_pages", fake_pages)

    pngs = asyncio.run(
        capture_deck_screenshots_strict(project_id="p", slide_count=3, frontend_origin="http://x")
    )
    assert len(pngs) == 3
    assert all(isinstance(b, bytes) for b in pngs)


def test_strict_capture_raises_on_any_failed_slide(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_pages(**kwargs):
        return [_page(0), _page(1, failed=True), _page(2), _page(3, failed=True)]

    monkeypatch.setattr(ss, "capture_deck_render_pages", fake_pages)

    with pytest.raises(DeckRenderIncompleteError) as exc:
        asyncio.run(
            capture_deck_screenshots_strict(project_id="p", slide_count=4, frontend_origin="http://x")
        )
    assert exc.value.failed_indices == [1, 3]
    assert exc.value.total == 4


def test_strict_capture_raises_on_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_pages(**kwargs):
        return []

    monkeypatch.setattr(ss, "capture_deck_render_pages", fake_pages)

    with pytest.raises(DeckRenderIncompleteError):
        asyncio.run(
            capture_deck_screenshots_strict(project_id="p", slide_count=2, frontend_origin="http://x")
        )
