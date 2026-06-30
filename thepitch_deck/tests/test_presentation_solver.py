from __future__ import annotations

from app.services.v4.deck_contracts import attach_generation_contract
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.presentation_solver import (
    CONSTRAINT_LAYOUT_SCHEMA_VERSION,
    constraint_layout_to_render_hints,
    solve_presentation_ast_to_constraint_layout,
)
from app.services.v4.skeleton_planner import DeckSkeleton, SlideSkeleton
from app.services.v4.slide_compiler import compile_slide


def _skeleton(layout_hint: str = "two-column") -> DeckSkeleton:
    return DeckSkeleton(
        project_id="m2-solver-test",
        title="M2 Solver Test",
        narrative_arc="investor_pitch",
        slides=[
            SlideSkeleton(
                index=0,
                intent="solution",
                purpose="Explain the product",
                headline_target="Solution",
                density_target="medium",
                layout_hint=layout_hint,
            )
        ],
    )


def _slide() -> GeneratedSlide:
    return GeneratedSlide(
        index=0,
        intent="solution",
        layout="two-column",
        headline="Evidence workspaces replace manual follow-up",
        subheadline="One workspace keeps every request, proof item, and owner visible.",
        body="Teams see outstanding proof, responsible owners, and review status without re-sending the same checklist.",
        image_prompt="A workflow dashboard with evidence tasks and owner status",
        citations=[{"url": "https://example.com/source", "title": "Source"}],
    )


def test_past_solver_lowers_ast_into_non_overlapping_runtime_frames() -> None:
    slide = _slide()
    attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={"palette": {"background": "#0B1020", "text": "#F8FAFC"}},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )

    layout = slide.constraint_layout

    assert layout["schema_version"] == CONSTRAINT_LAYOUT_SCHEMA_VERSION
    assert layout["kind"] == "barise.v4.past_constraint_layout"
    assert layout["source"] == "presentation_ast"
    assert layout["layout_family"] == "split"
    assert layout["solver"]["engine"] == "kiwisolver"
    assert layout["checks"]["inside_safe_area"] is True
    assert layout["checks"]["positive_frame_dimensions"] is True
    assert layout["checks"]["no_semantic_group_overlap"] is True
    assert layout["frames"]["headline"]["w"] > 0
    assert layout["frames"]["visual"]["w"] > 0
    assert "s000.headline" in layout["node_frames"]
    assert "--barise-frame-headline-w" in layout["css_variables"]


def test_solver_render_hints_keep_past_source_as_primary_runtime_surface() -> None:
    slide = _slide()
    attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )

    hints = constraint_layout_to_render_hints(
        constraint_layout=slide.constraint_layout,
        slide_spec=slide.slide_spec,
    )

    assert hints["solver_source"] == "presentation_ast"
    assert hints["constraint_layout"]["source"] == "presentation_ast"
    assert hints["constraint_layout_schema_version"] == CONSTRAINT_LAYOUT_SCHEMA_VERSION
    assert 50 <= hints["headline_max_width_pct"] <= 90


def test_compile_slide_rebuilds_solver_layout_from_past_when_field_is_missing() -> None:
    slide = _slide()
    attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )
    slide.constraint_layout = {}

    compiled = compile_slide(slide=slide, deck_title="M2 Solver Test")

    assert compiled["constraint_layout"]["source"] == "presentation_ast"
    assert compiled["artifacts"]["kit_jsx"]["constraint_layout"]["source"] == "presentation_ast"
    assert compiled["source_slide"]["constraint_layout"]["source"] == "presentation_ast"
    layout_params = compiled["artifacts"]["kit_jsx"]["props_json"]["layoutParams"]
    assert layout_params["solver_source"] == "presentation_ast"
    assert layout_params["constraint_layout"]["frames"]["visual"]["w"] > 0


def test_solver_accepts_raw_past_doc_without_mutating_content() -> None:
    slide = _slide()
    attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )
    solved = solve_presentation_ast_to_constraint_layout(
        presentation_ast=slide.presentation_ast,
        slide_spec=slide.slide_spec,
        layout_ast=slide.layout_ast,
        design_tokens={},
    )

    assert solved["node_order"] == slide.constraint_layout["node_order"]
    assert solved["asset_requirements"] == slide.slide_spec["asset_requirements"]
