"""Regression test for Issue #5 — slide regeneration route wiring.

The Studio editor calls POST /api/v4/projects/{id}/slides/{n}/visual-regenerate.
That route was MISSING (the frontend got a 404, so regeneration appeared
broken). This test locks the route registration so it can't silently regress,
alongside the canonical /regenerate, /elements/regenerate, and undo/redo routes.
"""

from __future__ import annotations

from app.routers import v4_editor


def _route_paths() -> set[str]:
    return {getattr(r, "path", "") for r in v4_editor.router.routes}


def test_visual_regenerate_route_registered() -> None:
    paths = _route_paths()
    assert any(p.endswith("/slides/{slide_no}/visual-regenerate") for p in paths), (
        "visual-regenerate route missing — Studio regenerate would 404"
    )


def test_canonical_regenerate_routes_registered() -> None:
    paths = _route_paths()
    assert any(p.endswith("/slides/{slide_no}/regenerate") for p in paths)
    assert any(p.endswith("/slides/{slide_no}/elements/regenerate") for p in paths)


def test_undo_redo_routes_registered() -> None:
    paths = _route_paths()
    assert any(p.endswith("/slides/{slide_no}/undo") for p in paths)
    assert any(p.endswith("/slides/{slide_no}/redo") for p in paths)
