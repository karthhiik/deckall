"""Tests for the Trust-layer export gate (Group 1, Task 5 / Task 5.1).

Covers Req 3.3, 3.6, 16.5, 16.7 and Property 4 (no silent export):
  * blockers present → 409 with the persisted blocker list
  * premium force=true overrides blockers (audit-logged)
  * standard user cannot force (handled in route; helper still 409s)
  * no blockers but no approval → 428 (no silent export)
  * no blockers + approved=true → gate passes
  * older deck (export_ready None, no blockers) still requires approval
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.models.render import ExportFormat, ExportRequest
from app.routers.export import _enforce_export_gate


def _req(*, approved: bool = False, force: bool = False, force_reason: str | None = None) -> ExportRequest:
    return ExportRequest(
        format=ExportFormat.PPTX,
        approved=approved,
        force=force,
        force_reason=force_reason,
    )


def _pres(*, export_ready=None, quality_state=None, blockers=None, mode="standard") -> dict:
    return {
        "_id": "p1",
        "mode": mode,
        "export_ready": export_ready,
        "quality_state": quality_state,
        "export_blockers": blockers or [],
    }


def test_blockers_raise_409_with_list() -> None:
    pres = _pres(
        export_ready=False,
        quality_state="blocked",
        blockers=[{"slide_index": 1, "code": "unverified_hard_fact", "message": "no citation"}],
    )
    with pytest.raises(HTTPException) as exc:
        _enforce_export_gate(pres, _req(approved=True), is_premium=False)
    assert exc.value.status_code == 409
    assert exc.value.detail["code"] == "export_blocked"
    assert exc.value.detail["blockers"]


def test_premium_force_overrides_blockers() -> None:
    pres = _pres(
        export_ready=False,
        quality_state="blocked",
        blockers=[{"slide_index": 1, "code": "unverified_hard_fact", "message": "no citation"}],
        mode="premium",
    )
    decision = _enforce_export_gate(
        pres, _req(approved=True, force=True, force_reason="investor deadline"), is_premium=True
    )
    assert decision["gate"] == "forced_override"
    assert decision["blockers_overridden"] == 1
    assert decision["force_reason"] == "investor deadline"


def test_standard_force_still_blocks_at_helper() -> None:
    # The route forbids standard force before calling the helper, but the
    # helper itself must not honor force for a non-premium caller.
    pres = _pres(
        export_ready=False,
        quality_state="blocked",
        blockers=[{"slide_index": 1, "code": "unverified_hard_fact", "message": "x"}],
        mode="standard",
    )
    with pytest.raises(HTTPException) as exc:
        _enforce_export_gate(pres, _req(approved=True, force=True), is_premium=False)
    assert exc.value.status_code == 409


def test_no_blockers_without_approval_raises_428() -> None:
    pres = _pres(export_ready=True, quality_state="ready", blockers=[])
    with pytest.raises(HTTPException) as exc:
        _enforce_export_gate(pres, _req(approved=False), is_premium=False)
    assert exc.value.status_code == 428
    assert exc.value.detail["code"] == "approval_required"


def test_no_blockers_with_approval_passes() -> None:
    pres = _pres(export_ready=True, quality_state="ready", blockers=[])
    decision = _enforce_export_gate(pres, _req(approved=True), is_premium=False)
    assert decision["gate"] == "approved"
    assert decision["blockers_overridden"] == 0


def test_older_deck_no_readiness_still_requires_approval() -> None:
    # Pre-trust-layer deck: export_ready is None, no blockers persisted.
    pres = _pres(export_ready=None, quality_state=None, blockers=[])
    with pytest.raises(HTTPException) as exc:
        _enforce_export_gate(pres, _req(approved=False), is_premium=False)
    assert exc.value.status_code == 428


def test_older_deck_no_readiness_with_approval_passes() -> None:
    pres = _pres(export_ready=None, quality_state=None, blockers=[])
    decision = _enforce_export_gate(pres, _req(approved=True), is_premium=False)
    assert decision["gate"] == "approved"
