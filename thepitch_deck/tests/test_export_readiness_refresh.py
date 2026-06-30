"""Export-readiness self-heal: stale image blockers are dropped only when the
current design-contract logic no longer requires the image; every other blocker
(and genuinely-required unresolved foreground images) is preserved.
"""

from __future__ import annotations

from app.services.v4.export_readiness_refresh import (
    IMAGE_BLOCKER_CODES,
    _image_still_blocks,
    recompute_export_blockers,
)


def _background_title_doc(index: int = 0, image_url=None) -> dict:
    return {
        "index": index,
        "intent": "title",
        "layout": "title-only",
        "image_url": image_url,
        "image_prompt": "Atmospheric hero backdrop",
        "render_decision": {"modality": "image"},
        "layout_params": {
            "visual_contract": {
                "primary_visual_kind": "generated_background",
                "image_policy": "background_only",
            },
            "image_policy": "background_only",
            "visual_plan": {
                "primary_visual_kind": "generated_background",
                "image_policy": "background_only",
                "image_role": "hero_background",
            },
        },
    }


def _foreground_content_doc(index: int = 3, image_url=None) -> dict:
    return {
        "index": index,
        "intent": "product",
        "layout": "image_left",
        "image_url": image_url,
        "image_prompt": "Annotated product screenshot",
        "render_decision": {"modality": "image"},
        "layout_params": {
            "visual_contract": {
                "primary_visual_kind": "generated_foreground",
                "image_policy": "foreground_contain",
            },
            "image_policy": "foreground_contain",
            "visual_plan": {
                "primary_visual_kind": "generated_foreground",
                "image_policy": "foreground_contain",
                "image_required": True,
            },
        },
    }


def test_image_still_blocks_background_title_is_false() -> None:
    assert _image_still_blocks(_background_title_doc()) is False


def test_image_still_blocks_unresolved_foreground_content_is_true() -> None:
    assert _image_still_blocks(_foreground_content_doc()) is True


def test_image_still_blocks_resolved_foreground_is_false() -> None:
    assert _image_still_blocks(_foreground_content_doc(image_url="https://cdn/x.png")) is False


def test_background_image_blocker_dropped() -> None:
    blockers = [
        {"slide_index": 0, "code": "design_contract_required_image_missing", "message": "x"},
    ]
    remaining = recompute_export_blockers(
        export_blockers=blockers,
        slide_docs_by_index={0: _background_title_doc()},
    )
    assert remaining == []


def test_genuinely_required_foreground_blocker_preserved() -> None:
    blockers = [
        {"slide_index": 3, "code": "image_pending_before_delivery", "message": "x"},
    ]
    remaining = recompute_export_blockers(
        export_blockers=blockers,
        slide_docs_by_index={3: _foreground_content_doc()},
    )
    assert len(remaining) == 1
    assert remaining[0]["code"] == "image_pending_before_delivery"


def test_non_image_blocker_always_preserved() -> None:
    blockers = [
        {"slide_index": 1, "code": "unverified_hard_fact", "message": "trust"},
        {"slide_index": 0, "code": "design_contract_required_image_missing", "message": "x"},
    ]
    remaining = recompute_export_blockers(
        export_blockers=blockers,
        slide_docs_by_index={0: _background_title_doc(), 1: _background_title_doc(1)},
    )
    codes = {b["code"] for b in remaining}
    assert "unverified_hard_fact" in codes
    assert "design_contract_required_image_missing" not in codes


def test_missing_slide_doc_keeps_image_blocker() -> None:
    blockers = [
        {"slide_index": 7, "code": "design_contract_required_image_missing", "message": "x"},
    ]
    remaining = recompute_export_blockers(export_blockers=blockers, slide_docs_by_index={})
    assert len(remaining) == 1


def test_image_blocker_codes_are_frozenset() -> None:
    assert "design_contract_required_image_missing" in IMAGE_BLOCKER_CODES
    assert "visual_plan_image_unresolved" in IMAGE_BLOCKER_CODES


def test_requires_user_input_blocker_dropped_when_slide_filled() -> None:
    # Founder has filled the slide (live doc no longer flags requires_user_input)
    # → the stale blocker must clear. No content is invented.
    blockers = [
        {"slide_index": 4, "code": "requires_user_input", "message": "Data Required"},
    ]
    filled_doc = {"index": 4, "intent": "market", "requires_user_input": False}
    remaining = recompute_export_blockers(
        export_blockers=blockers,
        slide_docs_by_index={4: filled_doc},
    )
    assert remaining == []


def test_requires_user_input_blocker_kept_when_still_flagged() -> None:
    blockers = [
        {"slide_index": 4, "code": "requires_user_input", "message": "Data Required"},
    ]
    unfilled_doc = {"index": 4, "intent": "market", "requires_user_input": True}
    remaining = recompute_export_blockers(
        export_blockers=blockers,
        slide_docs_by_index={4: unfilled_doc},
    )
    assert len(remaining) == 1
    assert remaining[0]["code"] == "requires_user_input"


def test_requires_user_input_kept_when_data_request_marker_set() -> None:
    blockers = [
        {"slide_index": 2, "code": "requires_user_input", "message": "Data Required"},
    ]
    doc = {"index": 2, "intent": "traction", "requires_user_input": False, "data_request_marker": True}
    remaining = recompute_export_blockers(
        export_blockers=blockers,
        slide_docs_by_index={2: doc},
    )
    assert len(remaining) == 1


def test_requires_user_input_kept_when_slide_doc_missing() -> None:
    blockers = [
        {"slide_index": 9, "code": "requires_user_input", "message": "Data Required"},
    ]
    remaining = recompute_export_blockers(export_blockers=blockers, slide_docs_by_index={})
    assert len(remaining) == 1
