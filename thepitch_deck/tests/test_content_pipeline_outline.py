from __future__ import annotations

from app.services.v4.content_pipeline import V4ContentPipeline
from app.services.v4.skeleton_planner import DeckSkeleton, SlideSkeleton


def _slide(index: int, intent: str) -> SlideSkeleton:
    return SlideSkeleton(
        index=index,
        intent=intent,
        purpose=f"Original {intent} purpose",
        headline_target=f"Original {intent} headline",
        key_points=[f"Original {intent} point"],
        layout_hint="auto",
        required_quant_signals=["unrelated_metric"],
    )


def test_explicit_premium_outline_does_not_append_pitch_defaults() -> None:
    skeleton = DeckSkeleton(
        project_id="project_123",
        title="Barise Match Intelligence release deck",
        narrative_arc="strategic_partnership",
        slides=[
            _slide(0, "title"),
            _slide(1, "problem"),
            _slide(2, "solution"),
            _slide(3, "market"),
            _slide(4, "traction"),
            _slide(5, "team"),
            _slide(6, "ask"),
            _slide(7, "competition"),
            _slide(8, "roadmap"),
            _slide(9, "thank_you"),
        ],
    )

    ordered = V4ContentPipeline._reorder_skeleton(
        skeleton,
        [
            "title",
            "overview",
            "solution",
            "how_it_works",
            "technology",
            "traction",
            "go-to-market",
            "competition",
            "roadmap",
            "thank_you",
        ],
    )

    assert [slide.intent for slide in ordered.slides] == [
        "title",
        "overview",
        "solution",
        "how_it_works",
        "technology",
        "traction",
        "go_to_market",
        "competition",
        "roadmap",
        "thank_you",
    ]
    assert [slide.index for slide in ordered.slides] == list(range(10))
    assert ordered.target_slide_count == 10
    assert "team" not in {slide.intent for slide in ordered.slides}
    assert "ask" not in {slide.intent for slide in ordered.slides}
    assert all(not slide.required_quant_signals for slide in ordered.slides)


def test_explicit_premium_outline_preserves_requested_target_count() -> None:
    skeleton = DeckSkeleton(
        project_id="project_123",
        title="Barise Match Intelligence release deck",
        narrative_arc="strategic_partnership",
        slides=[
            _slide(0, "title"),
            _slide(1, "problem"),
            _slide(2, "solution"),
            _slide(3, "market"),
            _slide(4, "traction"),
        ],
        target_slide_count=7,
    )

    ordered = V4ContentPipeline._reorder_skeleton(
        skeleton,
        ["title", "solution", "traction"],
    )

    assert len(ordered.slides) == 7
    assert ordered.target_slide_count == 7
    assert [slide.index for slide in ordered.slides] == list(range(7))


def test_visual_decisions_mark_body_slide_for_image_manifest() -> None:
    from app.services.v4.parallel_writer import GeneratedSlide

    slide = GeneratedSlide(
        index=0,
        intent="problem",
        layout="two-column",
        headline="Manual discovery stalls",
        bullets=["Signals age quickly", "Users need evidence"],
    )

    V4ContentPipeline._ensure_visual_decisions([slide])
    manifest = V4ContentPipeline._build_image_manifest(
        project_id="project_123",
        mode="premium",
        generate_images_requested=True,
        slides=[slide],
    )

    assert slide.render_decision["modality"] == "image"
    assert slide.image_prompt
    assert manifest["required_count"] == 1
    assert manifest["missing_count"] == 1
