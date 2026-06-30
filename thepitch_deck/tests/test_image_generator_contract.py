import pytest

from app.services.image_pipeline.pipeline_router import ImagePipelineRouter
from app.services.v4 import free_photo_search, image_generator
from app.services.v4.design_resolver import resolve_design_tokens
from app.services.v4.image_generator import _should_generate, generate_images
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.visual_contract import apply_visual_contract


def test_image_generation_honors_design_director_image_contract() -> None:
    slide = GeneratedSlide(
        index=2,
        intent="solution",
        layout="diagram",
        headline="The Matching Engine",
        body="Structured diagram content is still image-backed by Design Director.",
        image_prompt="Editorial background for reciprocal matching graph",
        render_decision={"modality": "code", "code_block": "diagram"},
        layout_params={
            "needs_image": True,
            "visual_plan": {
                "needs_image": True,
                "image_role": "atmospheric_support",
            },
        },
    )

    assert _should_generate(slide) is True


def test_image_generation_keeps_non_image_code_slide_out_of_queue() -> None:
    slide = GeneratedSlide(
        index=3,
        intent="market",
        layout="chart",
        headline="Market View",
        render_decision={"modality": "code", "code_block": "chart"},
        layout_params={"needs_image": False},
    )

    assert _should_generate(slide) is False


def test_generated_background_contract_enters_image_queue() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="title",
        layout="title-only",
        headline="Barise Match Intelligence",
        image_prompt="Premium abstract atmosphere for startup matchmaking",
        render_decision={"modality": "code"},
        layout_params={"visual_plan": {"image_role": "hero_background", "needs_image": True}},
    )
    apply_visual_contract(slide)

    assert _should_generate(slide) is True
    assert slide.layout_params["image_requirement"] == "required"


@pytest.mark.asyncio
async def test_required_generated_background_failure_gets_local_atmospheric_fallback(monkeypatch) -> None:
    slide = GeneratedSlide(
        index=0,
        intent="title",
        layout="title-only",
        headline="Barise Match Intelligence",
        image_prompt="Premium abstract atmosphere for startup matchmaking",
        render_decision={"modality": "code"},
        layout_params={"visual_plan": {"image_role": "hero_background", "needs_image": True}},
    )
    apply_visual_contract(slide)

    async def fake_generate(self, ctx, preferred_tier=None, skip_tiers=None):
        return None

    async def fake_stock(query):
        return None

    async def fake_upload(image_bytes, slide_id, project_id):
        assert image_bytes.startswith(b"\x89PNG")
        return f"http://127.0.0.1:8003/api/v4/images/{project_id}/{slide_id}.png"

    monkeypatch.setattr(ImagePipelineRouter, "generate", fake_generate)
    monkeypatch.setattr(free_photo_search, "get_best_free_photo", fake_stock)
    monkeypatch.setattr(image_generator, "_upload_to_blob", fake_upload)

    tokens = resolve_design_tokens(
        design_profile={
            "brand": {
                "primary_color": "#2563EB",
                "accent_color": "#22D3EE",
                "background_color": "#071426",
            }
        },
        purpose="pitch_deck",
        industry="AI SaaS",
        mode="premium",
    )

    result = await generate_images(
        slides=[slide],
        tokens=tokens,
        project_id="project-required-fallback",
        mode="premium",
        concurrency=1,
    )

    assert result[0].image_url.endswith("/api/v4/images/project-required-fallback/slide-0.png")
    assert result[0].image_source == "local_atmospheric_fallback"
    assert result[0].image_position == "background"


@pytest.mark.asyncio
async def test_optional_background_image_failure_gets_local_atmospheric_fallback(monkeypatch) -> None:
    slide = GeneratedSlide(
        index=4,
        intent="how_it_works",
        layout="diagram",
        headline="Match pipeline",
        diagram={"nodes": [{"id": "signal", "label": "Signal"}]},
        image_prompt="Abstract atmospheric support for the matching pipeline",
        render_decision={"modality": "code", "code_block": "diagram"},
        layout_params={"image_role": "atmospheric_support", "needs_image": True},
    )
    apply_visual_contract(slide)

    async def fake_generate(self, ctx, preferred_tier=None, skip_tiers=None):
        return None

    async def fake_stock(query):
        return None

    async def fake_upload(image_bytes, slide_id, project_id):
        assert image_bytes.startswith(b"\x89PNG")
        return f"http://127.0.0.1:8003/api/v4/images/{project_id}/{slide_id}.png"

    monkeypatch.setattr(ImagePipelineRouter, "generate", fake_generate)
    monkeypatch.setattr(free_photo_search, "get_best_free_photo", fake_stock)
    monkeypatch.setattr(image_generator, "_upload_to_blob", fake_upload)

    tokens = resolve_design_tokens(
        design_profile={
            "brand": {
                "primary_color": "#2563EB",
                "accent_color": "#22D3EE",
                "background_color": "#071426",
            }
        },
        purpose="pitch_deck",
        industry="AI SaaS",
        mode="premium",
    )

    result = await generate_images(
        slides=[slide],
        tokens=tokens,
        project_id="project-fallback",
        mode="premium",
        concurrency=1,
    )

    assert result[0].image_url.endswith("/api/v4/images/project-fallback/slide-4.png")
    assert result[0].image_source == "local_atmospheric_fallback"
    assert result[0].image_position == "background"
