import pytest

from app.services.v4.design_director import DesignDirector
from app.services.llm.model_router import get_model_router
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.slide_compiler import compile_slides
from app.services.v4.style_families import style_family_background_layers, style_family_from_tokens


@pytest.mark.asyncio
async def test_standard_design_director_adds_style_family_runtime_metadata():
    slides = [
        GeneratedSlide(index=0, intent="title", headline="Revenue Evidence"),
        GeneratedSlide(index=1, intent="traction", headline="Usage Is Compounding", stat_blocks=[
            {"primary_stat": "42%", "primary_label": "retention"}
        ]),
    ]
    tokens = {
        "style_family": "chronicle_dark",
        "visual_direction": "premium dark editorial",
        "palette": {
            "background": "#07090e",
            "surface": "#0d111a",
            "surface_alt": "#161c2c",
            "primary": "#ffffff",
            "accent": "#38bdf8",
        },
    }

    directed = await DesignDirector().direct_slides(
        slides,
        design_tokens=tokens,
        deck_purpose="investor_pitch",
        deck_title="Revenue Evidence",
        mode="standard",
    )

    first_params = directed[0].layout_params
    second_params = directed[1].layout_params

    assert first_params["director_status"] == "deterministic_standard"
    assert first_params["design_model_used"] == "deterministic"
    assert first_params["style_family_id"] == "chronicle_dark"
    assert first_params["background_style"] == "brand-hero"
    assert first_params["background_layers"]
    assert first_params["style_family"]["colors"]["accent"] == "#38bdf8"
    assert second_params["background_style"] == "data-surface"


def test_compile_slides_preserves_director_background_layers_in_runtime_props():
    tokens = {
        "style_family": "cyberpunk_neon",
        "palette": {
            "background": "#030712",
            "surface": "#0b1220",
            "surface_alt": "#111827",
            "primary": "#f8fafc",
            "accent": "#22d3ee",
        },
    }
    style_family = style_family_from_tokens(tokens)
    background_layers = style_family_background_layers(style_family)
    slide = GeneratedSlide(
        index=0,
        intent="solution",
        headline="Search Learns The Workflow",
        subheadline="Operators see the next useful source first.",
        bullets=["Provider routing", "Evidence capture", "Quota-aware retries"],
        layout_params={
            "style_family_id": "cyberpunk_neon",
            "style_family": style_family,
            "background_style": "cyber-grid",
            "background_layers": background_layers,
            "director_status": "deterministic_standard",
            "design_model_used": "deterministic",
        },
    )

    compiled = compile_slides(
        slides=[slide],
        deck_title="Search Learns The Workflow",
        design_tokens=tokens,
    )

    runtime_params = compiled[0]["layout_params"]
    artifact_props = compiled[0]["artifacts"]["kit_jsx"]["props_json"]

    assert compiled[0]["background_style"] == "cyber-grid"
    assert compiled[0]["background_layers"] == background_layers
    assert runtime_params["style_family_id"] == "cyberpunk_neon"
    assert runtime_params["background_layers"] == background_layers
    assert artifact_props["layoutParams"]["background_layers"] == background_layers


def test_design_director_uses_singleton_router_for_project_traces():
    assert DesignDirector().router is get_model_router()


@pytest.mark.asyncio
async def test_standard_design_director_uses_image_intent_before_url_exists():
    slide = GeneratedSlide(
        index=0,
        intent="problem",
        layout="two-column",
        headline="Manual research hides signal",
        render_decision={"modality": "image", "renderer": "phoenix"},
    )

    directed = await DesignDirector().direct_slides(
        [slide],
        design_tokens={"style_family": "bold_startup"},
        deck_purpose="investor_pitch",
        deck_title="Signal Deck",
        mode="standard",
    )

    params = directed[0].layout_params
    assert params["needs_image"] is True
    assert params["variant"] == "image"
    assert params["visual_plan"]["needs_image"] is True
    assert params["background_layers"][0]["type"] == "image"


@pytest.mark.asyncio
async def test_premium_design_director_passes_project_id_and_persists_fallback_reason(monkeypatch):
    seen = {}

    async def fake_safe_complete(**kwargs):
        seen["presentation_id"] = kwargs.get("presentation_id")
        seen["phase"] = kwargs.get("phase")
        seen["timeout_s"] = kwargs.get("timeout_s")
        seen["fallback_timeout_s"] = kwargs.get("fallback_timeout_s")
        raise RuntimeError("kimi route unavailable for this test")

    monkeypatch.setattr("app.services.v4.design_director.safe_complete", fake_safe_complete)

    slides = [GeneratedSlide(index=0, intent="title", headline="Premium Design Proof")]
    directed = await DesignDirector().direct_slides(
        slides=slides,
        design_tokens={"style_family": "chronicle_dark"},
        deck_purpose="investor_pitch",
        deck_title="Premium Design Proof",
        mode="premium",
        project_id="project-premium-trace",
    )

    params = directed[0].layout_params
    assert seen["presentation_id"] == "project-premium-trace"
    assert seen["phase"] == "v4_design_director_premium_0"
    assert seen["timeout_s"] == 170.0
    assert seen["fallback_timeout_s"] == 120.0
    assert params["director_status"] == "fallback_deterministic"
    assert params["design_fallback_reason"] == "RuntimeError"
    assert "kimi route unavailable" in params["director_error"]
