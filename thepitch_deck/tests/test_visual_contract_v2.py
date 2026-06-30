from app.services.v4.image_prompt_policy import append_no_text_policy, sanitize_prompt_subject
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.visual_contract import apply_visual_contract, build_visual_contract


def test_diagram_slide_forbids_generated_foreground_image():
    slide = GeneratedSlide(
        index=3,
        intent="how_it_works",
        layout="diagram",
        headline="Match pipeline",
        diagram={
            "nodes": [{"id": "a", "label": "Signal"}, {"id": "b", "label": "Card"}],
            "edges": [{"from": "a", "to": "b"}],
        },
        image_prompt="Diagram visualizes the sequential flow of the matchmaking pipeline",
        render_decision={"modality": "code", "code_block": "diagram"},
        layout_params={"image_role": "split_visual", "needs_image": True},
    )

    contract = apply_visual_contract(slide)

    assert contract["primary_visual_kind"] == "diagram_code"
    assert contract["diagram_style"] == "pipeline"
    assert contract["image_policy"] in {"background_only", "none"}
    assert "generated_foreground_with_structured_visual" in contract["forbidden_combinations"]
    assert slide.layout_params["visual_contract"]["primary_visual_kind"] == "diagram_code"
    assert slide.layout_params["design_contract_v3"]["version"] == "design-contract-v3"
    assert slide.layout_params["design_contract_v3"]["visual_owner"] == "diagram"
    assert slide.layout_params["design_contract_v3"]["primary_visual_kind"] == "diagram"
    assert slide.layout_params["design_contract_v3"]["diagram_contract"]["node_count"] == 2


def test_risky_foreground_image_prompt_is_demoted():
    slide = GeneratedSlide(
        index=1,
        intent="process",
        layout="two-column",
        headline="Operational map",
        image_prompt="Dashboard diagram with labeled boxes and chart text",
        render_decision={"modality": "image"},
        layout_params={"image_role": "split_visual"},
    )

    contract = build_visual_contract(slide)

    assert contract["primary_visual_kind"] == "none"
    assert contract["image_policy"] == "none"
    assert "image_prompt_text_or_diagram_risk" in contract["errors"]


def test_image_prompt_policy_removes_raw_headline_text_pressure():
    subject = sanitize_prompt_subject("No grounded data Barise Match Intelligence")
    prompt = append_no_text_policy(f"Abstract visual for {subject}")

    assert "No grounded data" not in subject
    assert "Match Intelligence" not in subject
    assert "no pseudo-words" in prompt.lower()
    assert "no ui labels" in prompt.lower()


def test_generated_background_contract_marks_image_stage_needed():
    slide = GeneratedSlide(
        index=0,
        intent="title",
        layout="title-only",
        headline="Barise Match Intelligence",
        image_prompt="Premium abstract atmosphere for startup matchmaking",
        render_decision={"modality": "code"},
        layout_params={"visual_plan": {"image_role": "hero_background", "needs_image": True}},
    )

    contract = apply_visual_contract(slide)

    assert contract["primary_visual_kind"] == "generated_background"
    assert contract["image_policy"] == "background_only"
    assert slide.layout_params["needs_image"] is True
    assert slide.layout_params["image_role"] == "atmospheric_support"
    assert slide.layout_params["image_requirement"] == "required"
    assert slide.layout_params["design_contract_v3"]["image_requirement"]["required"] is True
    assert slide.layout_params["design_contract_v3"]["image_requirement"]["status"] == "missing_required"
    assert slide.layout_params["design_contract_v3"]["background_strategy"] == "image_background"


def test_hyphenated_director_image_role_is_normalized_to_background():
    slide = GeneratedSlide(
        index=0,
        intent="title",
        layout="title-only",
        headline="Barise Match Intelligence",
        image_prompt="Premium abstract atmosphere for startup matchmaking",
        render_decision={"modality": "code"},
        layout_params={"image_role": "hero-background"},
    )

    contract = apply_visual_contract(slide)

    assert contract["primary_visual_kind"] == "generated_background"
    assert contract["image_policy"] == "background_only"
    assert slide.layout_params["image_role"] == "hero_background"
