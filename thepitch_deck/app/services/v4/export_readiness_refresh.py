"""Export-time readiness self-heal.

Export readiness (``export_ready`` / ``quality_state`` / ``export_blockers``) is
computed once at generation time and persisted on the project. When the design
contract logic is later corrected — e.g. a decorative / background / title-slide
image that was wrongly marked as a hard-required asset — already-generated decks
keep their stale ``blocked`` verdict and cannot export until regenerated.

This module re-resolves each slide's design contract from the *live* slide
document (deterministic, no LLM, no network) and drops only the image-related
export blockers that the current contract logic no longer considers blocking.
Every other blocker (trust / citation, text density, genuinely-required and
still-unresolved foreground images, etc.) is preserved exactly. It can therefore
only relax a stale verdict toward the correct one — never tighten it, never
fabricate readiness for a deck that is genuinely blocked.

The helper is degrade-safe: any failure leaves the persisted verdict untouched.
"""

from __future__ import annotations

from typing import Any, Mapping

import structlog

from app.services.v4.design_contract_v3 import resolve_design_contract_v3

logger = structlog.get_logger()

# Export blockers whose root cause is "this slide expects an image that is not
# resolved". All of them key off the design contract's image_requirement, so a
# corrected contract that no longer *requires* the image clears every one.
IMAGE_BLOCKER_CODES = frozenset(
    {
        "design_contract_required_image_missing",
        "image_pending_before_delivery",
        "visual_plan_image_unresolved",
    }
)

# "Founder must supply this" blocker. It is re-checked against the LIVE slide
# document: once the founder has filled the slide (so the persisted slide no
# longer carries requires_user_input / data_request_marker), the stale "blocked"
# verdict must clear — without ever inventing content.
FOUNDER_INPUT_BLOCKER_CODE = "requires_user_input"


def _founder_input_still_blocks(slide_doc: Mapping[str, Any]) -> bool:
    """True only if the LIVE slide still genuinely needs founder input.

    Mirrors ``production_quality_gate._requires_founder_input`` against the
    persisted slide doc. Degrades to ``True`` (keep the blocker) when unsure, so a
    slide is never silently unblocked.
    """
    try:
        if bool(slide_doc.get("requires_user_input")):
            return True
        if bool(slide_doc.get("data_request_marker")):
            return True
        return False
    except Exception as exc:  # noqa: BLE001
        logger.warning("export_readiness_founder_input_check_failed", error=str(exc)[:200])
        return True


def _image_still_blocks(slide_doc: Mapping[str, Any]) -> bool:
    """Return True only if, under the *current* contract logic, this slide still
    has a genuinely-required image asset that is unresolved.

    Degrades to ``True`` (keep the blocker) on any resolution error, so a slide
    we cannot evaluate is never silently unblocked.
    """
    try:
        contract = resolve_design_contract_v3(slide_doc, source="export_refresh")
    except Exception as exc:  # noqa: BLE001
        logger.warning("export_readiness_contract_resolve_failed", error=str(exc)[:200])
        return True
    requirement = contract.get("image_requirement") if isinstance(contract, Mapping) else None
    if not isinstance(requirement, Mapping):
        # No image_requirement block means the contract no longer treats this as
        # an image-required slide.
        return False
    if not bool(requirement.get("required")):
        return False
    return str(requirement.get("status") or "") != "resolved"


def recompute_export_blockers(
    *,
    export_blockers: list[dict[str, Any]],
    slide_docs_by_index: Mapping[int, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Filter persisted export blockers against the current contract logic.

    Drops an image blocker only when the slide it points at no longer has a
    required-and-unresolved image. All non-image blockers, and image blockers
    on slides that still genuinely require an image, are preserved unchanged.
    """
    remaining: list[dict[str, Any]] = []
    for blocker in export_blockers:
        if not isinstance(blocker, Mapping):
            remaining.append(blocker)  # unknown shape — never drop
            continue
        code = str(blocker.get("code") or "")
        idx = blocker.get("slide_index")
        slide_doc = slide_docs_by_index.get(idx) if isinstance(idx, int) else None

        if code in IMAGE_BLOCKER_CODES:
            if slide_doc is None:
                remaining.append(dict(blocker))  # cannot re-evaluate → keep
            elif _image_still_blocks(slide_doc):
                remaining.append(dict(blocker))
            # else: corrected contract no longer requires this image → drop.
            continue

        if code == FOUNDER_INPUT_BLOCKER_CODE:
            if slide_doc is None:
                remaining.append(dict(blocker))  # cannot re-evaluate → keep
            elif _founder_input_still_blocks(slide_doc):
                remaining.append(dict(blocker))
            # else: founder has filled the slide → drop the stale blocker.
            continue

        # Any other blocker (trust, density, etc.) is preserved untouched.
        remaining.append(dict(blocker))
    return remaining


async def refresh_export_readiness(db: Any, project_id: str, proj: Mapping[str, Any]) -> dict[str, Any] | None:
    """Re-evaluate a blocked deck's export readiness against the current contract.

    Returns the updated ``{export_ready, quality_state, export_blockers}`` dict
    (already persisted to the project) when the verdict changed to export-ready,
    otherwise ``None`` (caller keeps the existing 409). Degrade-safe: never
    raises into the export path.
    """
    try:
        export_blockers = list(proj.get("export_blockers") or [])
        if not export_blockers:
            return None
        # Only attempt the heal when at least one blocker is one we can safely
        # re-evaluate against live slide state (stale image requirement, or a
        # founder-input flag the founder may have already resolved). Trust /
        # density blockers are out of scope here and are never relaxed.
        _healable = IMAGE_BLOCKER_CODES | {FOUNDER_INPUT_BLOCKER_CODE}
        if not any(
            isinstance(b, Mapping) and str(b.get("code") or "") in _healable
            for b in export_blockers
        ):
            return None

        cursor = db.slides.find(
            {"$or": [{"project_id": project_id}, {"presentation_id": project_id}]}
        ).sort("index", 1)
        docs = await cursor.to_list(length=200)
        slide_docs_by_index: dict[int, Mapping[str, Any]] = {}
        for d in docs:
            if isinstance(d, Mapping) and isinstance(d.get("index"), int):
                slide_docs_by_index[int(d["index"])] = d
        if not slide_docs_by_index:
            return None

        remaining = recompute_export_blockers(
            export_blockers=export_blockers,
            slide_docs_by_index=slide_docs_by_index,
        )
        if len(remaining) >= len(export_blockers):
            # Nothing was relaxed — the deck is still genuinely blocked.
            return None
        if remaining:
            # Some real blockers remain (e.g. trust, or a genuinely-required
            # foreground image) — do not flip to export-ready.
            return None

        # All remaining blockers cleared → the deck is export-ready under the
        # corrected contract. Preserve the persisted score for the quality_state
        # nuance (ready vs ready_with_warnings).
        score = 0
        gate = proj.get("production_quality_gate")
        if isinstance(gate, Mapping):
            try:
                score = int(gate.get("score") or 0)
            except (TypeError, ValueError):
                score = 0
        quality_state = "ready" if score >= 75 else "ready_with_warnings"
        updated = {
            "export_ready": True,
            "quality_state": quality_state,
            "export_blockers": [],
        }
        await db.presentations.update_one({"_id": project_id}, {"$set": updated})
        logger.info(
            "export_readiness_refreshed",
            project_id=project_id,
            cleared=len(export_blockers),
            quality_state=quality_state,
        )
        return updated
    except Exception as exc:  # noqa: BLE001 — never block export on the helper
        logger.warning("export_readiness_refresh_failed", project_id=project_id, error=str(exc)[:200])
        return None
