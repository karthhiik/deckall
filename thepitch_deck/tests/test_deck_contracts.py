from __future__ import annotations

from app.services.v4.deck_contracts import (
    SCHEMA_VERSION,
    attach_generation_contract,
    build_deck_health,
    layout_ast_to_render_hints,
)
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.presentation_ast import PAST_SCHEMA_VERSION
from app.services.v4.presentation_solver import CONSTRAINT_LAYOUT_SCHEMA_VERSION
from app.services.v4.production_quality_gate import (
    attach_production_quality_gate,
    evaluate_production_quality,
    summarize_production_quality_gate,
)
from app.services.v4.skeleton_planner import DeckSkeleton, SlideSkeleton
from app.services.v4.slide_compiler import compile_slides


def _skeleton() -> DeckSkeleton:
    return DeckSkeleton(
        project_id="test-project",
        title="Test Deck",
        narrative_arc="investor_pitch",
        slides=[
            SlideSkeleton(
                index=0,
                intent="problem",
                purpose="Frame the problem",
                headline_target="The problem",
                density_target="medium",
                layout_hint="two-column",
                evidence_refs=["https://example.com/source"],
            )
        ],
    )


def test_attach_generation_contract_mutates_slides_with_spec_ast_and_qa() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="problem",
        layout="two-column",
        headline="Manual onboarding slows compliance teams",
        body="Teams spend hours reconciling the same evidence.",
        citations=[{"url": "https://example.com/source", "title": "Source"}],
    )

    deck_spec, contracts = attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )

    assert deck_spec["schema_version"] == SCHEMA_VERSION
    assert deck_spec["presentation_ast_schema_version"] == PAST_SCHEMA_VERSION
    assert deck_spec["constraint_layout_schema_version"] == CONSTRAINT_LAYOUT_SCHEMA_VERSION
    assert deck_spec["slide_count"] == 1
    assert deck_spec["solver"]["engine"] in {"kiwisolver", "deterministic_fallback"}
    assert deck_spec["presentation_ast"]["slides"][0]["schema_version"] == PAST_SCHEMA_VERSION
    assert deck_spec["constraint_layout"][0]["source"] == "presentation_ast"
    assert 0 in contracts
    assert contracts[0]["presentation_ast"]["kind"] == "barise.v4.slide_presentation_ast"
    assert contracts[0]["constraint_layout"]["kind"] == "barise.v4.past_constraint_layout"
    assert slide.slide_spec["density_budget"]["bullet_count"] >= 1
    assert slide.layout_ast["nodes"][0]["role"] == "headline"
    assert slide.presentation_ast["root"]["type"] == "container"
    assert slide.constraint_layout["checks"]["no_semantic_group_overlap"] is True
    assert "text_overflow" in slide.qa_contract["required_checks"]


def test_compile_slide_preserves_generation_contract() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="market",
        layout="stat-hero",
        headline="Market demand is measurable",
        stat_blocks=[{"value": "42%", "label": "teams reporting delay"}],
        citations=[{"url": "https://example.com/source"}],
    )
    attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )

    compiled = compile_slides(slides=[slide], deck_title="Test Deck")

    assert compiled[0]["slide_spec"]["schema_version"] == SCHEMA_VERSION
    assert compiled[0]["layout_ast"]["schema_version"] == SCHEMA_VERSION
    assert compiled[0]["presentation_ast"]["schema_version"] == PAST_SCHEMA_VERSION
    assert compiled[0]["constraint_layout"]["source"] == "presentation_ast"
    assert compiled[0]["qa_contract"]["slide_index"] == 0
    assert compiled[0]["source_slide"]["slide_spec"]["schema_version"] == SCHEMA_VERSION
    assert compiled[0]["source_slide"]["presentation_ast"]["schema_version"] == PAST_SCHEMA_VERSION
    assert compiled[0]["source_slide"]["constraint_layout"]["source"] == "presentation_ast"
    layout_params = compiled[0]["artifacts"]["kit_jsx"]["props_json"]["layoutParams"]
    assert layout_params["constraint_layout_schema_version"] == CONSTRAINT_LAYOUT_SCHEMA_VERSION
    assert layout_params["solver_source"] == "presentation_ast"
    assert layout_params["constraint_layout"]["frames"]["headline"]["w"] > 0
    assert compiled[0]["constraint_layout"] == compiled[0]["artifacts"]["kit_jsx"]["constraint_layout"]
    assert compiled[0]["artifacts"]["kit_jsx"]["presentation_ast"]["schema_version"] == PAST_SCHEMA_VERSION


def test_layout_ast_render_hints_are_bounded_and_serializable() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="problem",
        layout="two-column",
        headline="Manual onboarding slows compliance teams",
        body="Teams spend hours reconciling the same evidence.",
    )
    attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )

    hints = layout_ast_to_render_hints(layout_ast=slide.layout_ast, slide_spec=slide.slide_spec)

    assert hints["constraint_layout"]["source"] == "layout_ast"
    assert hints["constraint_layout"]["frames"]["headline"]["x"] >= 0
    assert 50 <= hints["headline_max_width_pct"] <= 85
    assert hints["headline_alignment"] in {"left", "center", "right"}


def test_compile_slide_keeps_explicit_layout_params_over_solver_defaults() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="problem",
        layout="two-column",
        headline="Manual onboarding slows compliance teams",
        body="Teams spend hours reconciling the same evidence.",
        layout_params={"headline_alignment": "right", "headline_max_width_pct": 52},
    )
    attach_generation_contract(
        slides=[slide],
        skeleton=_skeleton(),
        design_tokens={},
        purpose="pitch_deck",
        mode="standard",
        trust_data={},
    )

    compiled = compile_slides(slides=[slide], deck_title="Test Deck")
    layout_params = compiled[0]["artifacts"]["kit_jsx"]["props_json"]["layoutParams"]

    assert layout_params["headline_alignment"] == "right"
    assert layout_params["headline_max_width_pct"] == 52
    assert layout_params["constraint_layout"]["frames"]["headline"]["w"] > 0


def test_deck_health_flags_contract_coverage_mismatch() -> None:
    health = build_deck_health(
        deck_spec={"schema_version": SCHEMA_VERSION, "slide_count": 2, "slides": [{}], "layout_ast": [{}]},
        slides=[],
        compiled_slides=[],
        design_verdict={"passed": True, "overall_score": 90},
        production_quality_gate={"passed": True, "score": 90},
        trust_data={},
    )

    assert health["status"] == "blocked"
    assert any(issue["code"] == "contract_coverage_mismatch" for issue in health["issues"])


def test_production_quality_gate_attaches_before_export_summary() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="traction",
        layout="two-column",
        headline="Customer onboarding is measurable",
        body="Operators can inspect every handoff before revenue expansion stalls.",
    )
    compiled = compile_slides(slides=[slide], deck_title="Test Deck")

    deck_report = attach_production_quality_gate(
        compiled_slides=compiled,
        source_slides=[slide],
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        mode="premium",
        user_query="Customer onboarding is measurable",
    )
    summary = summarize_production_quality_gate(compiled)

    assert compiled[0]["production_quality_gate"]["slide_index"] == 0
    assert deck_report.to_dict()["slide_reports"][0]["slide_index"] == 0
    assert summary["slide_reports"]
    assert summary["checks"]["export_readiness_metadata"] is True
    assert "has not run" not in summary["summary"]


def test_production_quality_gate_blocks_data_required_slides() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="market",
        layout="two-column",
        headline="Data Required",
        subheadline="Provide 2 missing data point(s).",
        body="This slide needs specific evidence before it can be completed accurately.",
        bullets=[{"label": "Market Size", "detail": "Awaiting input"}],
        requires_user_input=True,
        data_request_marker=True,
    )
    compiled = compile_slides(slides=[slide], deck_title="Test Deck")

    deck_report = attach_production_quality_gate(
        compiled_slides=compiled,
        source_slides=[slide],
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        mode="premium",
        user_query="Investor deck",
    )
    summary = summarize_production_quality_gate(compiled)
    issue_codes = {
        issue["code"]
        for issue in summary["slide_reports"][0]["issues"]
        if issue.get("severity") == "blocker"
    }

    assert deck_report.blocked is True
    assert summary["blocked"] is True
    assert "requires_user_input" in issue_codes
    assert "placeholder_text_visible" in issue_codes


def test_production_quality_gate_blocks_unresolved_required_images() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="problem",
        layout="image-right",
        headline="Visual evidence is required",
        render_decision={"modality": "image", "renderer": "phoenix"},
    )
    compiled = compile_slides(slides=[slide], deck_title="Image Deck")

    deck_report = attach_production_quality_gate(
        compiled_slides=compiled,
        source_slides=[slide],
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        mode="premium",
        user_query="Investor deck",
    )
    blocker_codes = {
        issue.code
        for issue in deck_report.slide_reports[0].issues
        if issue.severity == "blocker"
    }

    assert deck_report.blocked is True
    assert "image_pending_before_delivery" in blocker_codes
    assert "design_contract_required_image_missing" in blocker_codes


def test_production_quality_gate_does_not_block_optional_atmospheric_background() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="how_it_works",
        layout="diagram",
        headline="Pipeline stays code-rendered",
        diagram={"nodes": [{"id": "a", "label": "A"}]},
        image_prompt="Abstract atmospheric support for the pipeline",
        render_decision={"modality": "code", "code_block": "diagram"},
        layout_params={
            "needs_image": True,
            "image_role": "atmospheric_support",
            "visual_contract": {
                "primary_visual_kind": "diagram_code",
                "image_policy": "background_only",
            },
            "image_policy": "background_only",
            "image_requirement": "optional",
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Optional Image Deck")

    deck_report = attach_production_quality_gate(
        compiled_slides=compiled,
        source_slides=[slide],
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        mode="premium",
        user_query="Investor deck",
    )
    blocker_codes = {
        issue.code
        for issue in deck_report.slide_reports[0].issues
        if issue.severity == "blocker"
    }

    assert "image_pending_before_delivery" not in blocker_codes
    assert "visual_plan_image_unresolved" not in blocker_codes


def test_production_quality_gate_does_not_block_missing_generated_background() -> None:
    # A title/hero slide whose primary visual is a decorative generated
    # background that was never resolved must still export: the slide renders
    # faithfully on its theme background. Regression for the export 409 where a
    # missing background image hard-blocked PDF/PPTX/DOCX export.
    slide = GeneratedSlide(
        index=0,
        intent="title",
        layout="hero",
        headline="Acme — Investor Pitch",
        image_prompt="Atmospheric abstract hero backdrop",
        render_decision={"modality": "image", "renderer": "phoenix"},
        layout_params={
            "visual_contract": {
                "primary_visual_kind": "generated_background",
                "image_policy": "background_only",
            },
            "image_policy": "background_only",
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Background Deck")

    deck_report = attach_production_quality_gate(
        compiled_slides=compiled,
        source_slides=[slide],
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        mode="premium",
        user_query="Investor deck",
    )
    blocker_codes = {
        issue.code
        for issue in deck_report.slide_reports[0].issues
        if issue.severity == "blocker"
    }

    assert "design_contract_required_image_missing" not in blocker_codes
    assert "image_pending_before_delivery" not in blocker_codes
    assert "visual_plan_image_unresolved" not in blocker_codes


def test_production_quality_gate_does_not_block_title_slide_unresolved_foreground() -> None:
    # A title/cover slide that the design director classified as a foreground
    # image (e.g. a hero portrait/logo treatment) but whose asset was never
    # resolved — because image generation was off or the provider failed — must
    # STILL export. The title renders meaningfully on its theme background, so
    # the missing image degrades to a decorative warning, never a hard blocker.
    # Regression for the live 409 on slide_index 0
    # (design_contract_required_image_missing).
    slide = GeneratedSlide(
        index=0,
        intent="title",
        layout="hero",
        headline="Acme — Investor Pitch",
        image_prompt="Founder hero portrait, cinematic lighting",
        render_decision={"modality": "image", "renderer": "phoenix"},
        layout_params={
            "visual_contract": {
                "primary_visual_kind": "generated_foreground",
                "image_policy": "foreground_contain",
            },
            "image_policy": "foreground_contain",
            "visual_plan": {"image_required": True},
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Title Foreground Deck")

    deck_report = attach_production_quality_gate(
        compiled_slides=compiled,
        source_slides=[slide],
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        mode="premium",
        user_query="Investor deck",
    )
    blocker_codes = {
        issue.code
        for issue in deck_report.slide_reports[0].issues
        if issue.severity == "blocker"
    }

    assert "design_contract_required_image_missing" not in blocker_codes
    assert "image_pending_before_delivery" not in blocker_codes
    assert "visual_plan_image_unresolved" not in blocker_codes


def test_content_slide_unresolved_foreground_still_blocks() -> None:
    # Guard against over-relaxing: a NON-title content slide whose meaning
    # depends on an unresolved foreground asset must still hard-block export.
    slide = GeneratedSlide(
        index=3,
        intent="product",
        layout="image_left",
        headline="The product in action",
        image_prompt="Annotated product screenshot",
        render_decision={"modality": "image", "renderer": "phoenix"},
        layout_params={
            "visual_contract": {
                "primary_visual_kind": "generated_foreground",
                "image_policy": "foreground_contain",
            },
            "image_policy": "foreground_contain",
            "visual_plan": {"image_required": True},
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Content Foreground Deck")

    deck_report = attach_production_quality_gate(
        compiled_slides=compiled,
        source_slides=[slide],
        design_tokens={"colors": {"background": "#0B1020", "text": "#F8FAFC"}},
        mode="premium",
        user_query="Investor deck",
    )
    blocker_codes = {
        issue.code
        for issue in deck_report.slide_reports[0].issues
        if issue.severity == "blocker"
    }

    assert "design_contract_required_image_missing" in blocker_codes
    dense_body = " ".join(["Operator evidence handoff remains visible"] * 28)
    compiled = [
        {
            "slide_index": i,
            "kit_component": "NarrativeSlide",
            "artifacts": {
                "kit_jsx": {
                    "props_json": {
                        "headline": "Evidence handoff is visible",
                        "body": dense_body,
                        "bullets": [dense_body],
                    }
                }
            },
            "render_qa": {"ok": True},
        }
        for i in range(4)
    ]

    report = evaluate_production_quality(
        compiled_slides=compiled,
        source_slides=[],
        design_tokens={
            "palette": {"background": "#0B1020", "text_primary": "#F8FAFC"},
            "shape": {"shadow_lg": "0 12px 40px rgba(0,0,0,0.12)"},
        },
        mode="premium",
        user_query="Evidence handoff is visible",
    )
    issue_severity = {issue.code: issue.severity for issue in report.issues}

    assert issue_severity["headline_duplication"] == "warn"
    assert issue_severity["density_violations"] == "warn"
    assert not any(issue.severity == "blocker" for issue in report.issues)
