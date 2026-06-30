from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.services.v4.deck_contracts import attach_generation_contract
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.presentation_ast import (
    PAST_SCHEMA_VERSION,
    ChartBlock,
    DeckPresentationAst,
    TableBlock,
    TextBlock,
)
from app.services.v4.skeleton_planner import DeckSkeleton, SlideSkeleton


def _skeleton(layout_hint: str = "two-column") -> DeckSkeleton:
    return DeckSkeleton(
        project_id="past-test-project",
        title="PAST Test Deck",
        narrative_arc="investor_pitch",
        slides=[
            SlideSkeleton(
                index=0,
                intent="problem",
                purpose="Frame the problem",
                headline_target="Problem",
                density_target="medium",
                layout_hint=layout_hint,
            )
        ],
    )


def test_past_models_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        TextBlock(
            id="s000.headline",
            type="text_block",
            role="headline",
            content="Strict schema",
            unexpected=True,
        )


def test_attach_generation_contract_builds_tree_shaped_slide_and_deck_past() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="problem",
        layout="two-column",
        headline="Manual onboarding slows compliance teams",
        body="Teams spend hours reconciling the same evidence.",
        image_prompt="A compliance analyst reviewing evidence queues",
        citations=[{"url": "https://example.com/source", "title": "Source"}],
    )

    deck_spec, contracts = attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={"palette": {"background": "#0B1020", "text": "#F8FAFC"}},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )

    assert deck_spec["presentation_ast_schema_version"] == PAST_SCHEMA_VERSION
    assert deck_spec["presentation_ast"]["kind"] == "barise.v4.presentation_ast"
    assert deck_spec["presentation_ast"]["slides"][0]["root"]["type"] == "container"
    assert contracts[0]["presentation_ast"]["schema_version"] == PAST_SCHEMA_VERSION
    assert slide.presentation_ast["kind"] == "barise.v4.slide_presentation_ast"
    assert slide.presentation_ast["root"]["children"][0]["type"] == "column_group"
    assert "headline" in slide.presentation_ast["source_fields"]
    assert "image" in slide.presentation_ast["source_fields"]


def test_visual_blocks_validate_real_data_shapes() -> None:
    chart = ChartBlock(
        id="s000.chart",
        type="chart_block",
        chart_type="bar",
        data=[{"label": "Manual reviews", "value": 42}],
    )

    assert chart.data[0].value == 42
    with pytest.raises(ValidationError):
        TableBlock(
            id="s000.table",
            type="table_block",
            headers=["Metric", "Value"],
            rows=[["Only one cell"]],
        )


def test_deck_past_rejects_duplicate_slide_indices() -> None:
    slide_ast = {
        "schema_version": PAST_SCHEMA_VERSION,
        "kind": "barise.v4.slide_presentation_ast",
        "slide_index": 0,
        "intent": "problem",
        "layout_type": "title",
        "narrative_role": "opening",
        "density_target": "balanced",
        "source_fields": ["headline"],
        "root": {
            "id": "s000.root",
            "type": "container",
            "direction": "column",
            "children": [
                {
                    "id": "s000.headline",
                    "type": "text_block",
                    "role": "headline",
                    "content": "Problem",
                    "density_target": "balanced",
                }
            ],
        },
    }

    with pytest.raises(ValidationError):
        DeckPresentationAst(
            title="Duplicate",
            slides=[slide_ast, slide_ast],
        )
