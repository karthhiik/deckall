from __future__ import annotations

import io
from typing import Any

import pytest
from PIL import Image

from app.services.v4.visual_pixel_qa import (
    analyze_screenshot_png,
    run_project_visual_pixel_qa,
)


def _png(width: int, height: int, color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _split_low_contrast_png() -> bytes:
    image = Image.new("RGB", (1920, 1080), color=(120, 120, 120))
    for x in range(960, 1920):
        for y in range(1080):
            image.putpixel((x, y), (134, 134, 134))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _crowded_edge_png() -> bytes:
    image = Image.new("RGB", (1920, 1080), color=(242, 242, 242))
    # Keep the four corner samples clean so the edge heuristic compares
    # real edge content against the slide background, not against itself.
    for x in range(120, 1800):
        for y in range(0, 52):
            image.putpixel((x, y), (12, 12, 12))
        for y in range(1028, 1080):
            image.putpixel((x, y), (12, 12, 12))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def test_blank_render_generates_repairable_pixel_qa_issue() -> None:
    report = analyze_screenshot_png(_png(1920, 1080, (7, 7, 7)), slide_index=0)

    codes = {issue.code for issue in report.issues}
    assert "near_blank_render" in codes
    assert report.passed is False
    assert report.width == 1920
    assert report.height == 1080


def test_low_local_contrast_is_flagged_without_ocr_or_llm() -> None:
    report = analyze_screenshot_png(_split_low_contrast_png(), slide_index=1)

    codes = {issue.code for issue in report.issues}
    assert "possible_low_text_contrast" in codes
    assert report.contrast_risk_score > 0.72


def test_dom_text_region_contrast_replaces_whole_slide_contrast_warning() -> None:
    report = analyze_screenshot_png(
        _split_low_contrast_png(),
        slide_index=1,
        text_regions=[
            {
                "target": "headline",
                "x": 120,
                "y": 140,
                "width": 720,
                "height": 120,
                "color": "rgb(126, 126, 126)",
                "font_size_px": 48,
                "font_weight": "700",
                "viewport_width": 1920,
                "viewport_height": 1080,
            }
        ],
    )

    codes = {issue.code for issue in report.issues}
    assert "text_region_low_contrast" in codes
    assert "possible_low_text_contrast" not in codes
    assert report.text_region_contrast["status"] == "measured"
    assert report.text_region_contrast["failing_regions"][0]["target"] == "headline"


def test_broken_image_dom_failure_blocks_visual_qa_even_when_slide_is_not_blank() -> None:
    report = analyze_screenshot_png(
        _png(1920, 1080, (28, 35, 52)),
        slide_index=2,
        image_load_failures=[
            {
                "src": "http://127.0.0.1:8003/api/v4/images/project/slide-2.png",
                "alt": "Slide image",
                "x": 240,
                "y": 320,
                "width": 600,
                "height": 320,
                "natural_width": 0,
                "natural_height": 0,
                "complete": True,
                "viewport_width": 1920,
                "viewport_height": 1080,
                "image_status": "load_failed",
                "visual_owner": "foreground_image",
                "image_requirement": "required",
            }
        ],
    )

    codes = {issue.code for issue in report.issues}
    assert "broken_image_resource" in codes
    assert report.passed is False
    assert report.to_dict()["image_load_failures"][0]["alt"] == "Slide image"
    assert report.to_dict()["image_load_failures"][0]["image_status"] == "load_failed"
    assert report.to_dict()["image_load_failures"][0]["visual_owner"] == "foreground_image"
    assert report.to_dict()["image_load_failures"][0]["image_requirement"] == "required"


def test_director_background_contrast_risk_is_flagged_from_metadata_context() -> None:
    report = analyze_screenshot_png(
        _split_low_contrast_png(),
        slide_index=1,
        slide_context={
            "has_director_background": True,
            "background_style": "mesh-gradient",
            "background_layer_count": 3,
            "background_signature": "abc123",
            "director_status": "llm_success",
            "design_model_used": "kimi-k2-thinking",
        },
    )

    codes = {issue.code for issue in report.issues}
    assert "director_background_contrast_risk" in codes
    assert report.director_background["design_model_used"] == "kimi-k2-thinking"


@pytest.mark.asyncio
async def test_director_background_contrast_repair_adds_high_detail_layers() -> None:
    async def fake_capture(**kwargs: Any) -> list[bytes]:
        return [_split_low_contrast_png()]

    report = await run_project_visual_pixel_qa(
        project_id="project-director-contrast",
        slide_count=1,
        frontend_origin="http://localhost:3000",
        capture=fake_capture,
        compiled_slides=[
            {
                "layout_params": {
                    "background_style": "editorial-clean",
                    "background_layers": [{"type": "solid", "color": "#06111F"}],
                    "director_status": "llm_success",
                    "design_model_used": "deepseek-v3",
                },
            }
        ],
    )
    report_doc = report.to_dict()
    payload = next(
        item for item in report_doc["repair_payloads"]
        if item["issue_code"] == "director_background_contrast_risk"
    )

    layout_params = payload["body"]["layout_params"]
    assert layout_params["background_style"] == "editorial-clean"
    assert layout_params["background_pattern"] == "gradient-mesh"
    assert [layer["type"] for layer in layout_params["background_layers"]] == [
        "solid",
        "radial-mesh",
        "radial-mesh",
        "edge-vignette",
    ]


def test_generated_background_without_image_is_blocked_by_visual_qa() -> None:
    report = analyze_screenshot_png(
        _png(1920, 1080, (28, 35, 52)),
        slide_index=0,
        slide_context={
            "has_director_background": True,
            "background_style": "editorial-clean",
            "visual_contract": {
                "primary_visual_kind": "generated_background",
                "image_policy": "background_only",
                "status": "valid",
            },
            "image_url": None,
        },
    )

    codes = {issue.code for issue in report.issues}
    assert "missing_generated_background_image" in codes
    assert report.passed is False


@pytest.mark.asyncio
async def test_text_region_contrast_repair_uses_targeted_scrim_payload() -> None:
    async def fake_capture(**kwargs: Any) -> list[dict[str, Any]]:
        return [{
            "png": _split_low_contrast_png(),
            "slide_index": 0,
            "viewport_width": 1920,
            "viewport_height": 1080,
            "text_regions": [
                {
                    "target": "headline",
                    "x": 120,
                    "y": 140,
                    "width": 720,
                    "height": 120,
                    "color": "rgb(126, 126, 126)",
                    "font_size_px": 48,
                    "font_weight": "700",
                    "viewport_width": 1920,
                    "viewport_height": 1080,
                }
            ],
        }]

    report = await run_project_visual_pixel_qa(
        project_id="project-text-region-contrast",
        slide_count=1,
        frontend_origin="http://localhost:3000",
        capture=fake_capture,
        compiled_slides=[{
            "layout_params": {
                "background_style": "mesh-gradient",
                "background_layers": [{"type": "solid", "color": "#06111F"}],
                "director_status": "llm_success",
                "design_model_used": "kimi-k2-thinking",
            },
        }],
    )
    report_doc = report.to_dict()
    payload = next(
        item for item in report_doc["repair_payloads"]
        if item["issue_code"] == "director_text_region_contrast_risk"
    )

    assert payload["body"]["layout_params"]["contrast_repair"] == "targeted_text_scrim"
    assert payload["body"]["layout_params"]["text_region_scrim"] is True
    assert payload["body"]["content_payload"]["text_region_contrast"]["failing_count"] == 1


@pytest.mark.asyncio
async def test_project_pixel_qa_uses_true_full_hd_capture_and_builds_repair_payload() -> None:
    seen: dict[str, Any] = {}

    async def fake_capture(**kwargs: Any) -> list[bytes]:
        seen.update(kwargs)
        return [_png(1920, 1080, (7, 7, 7))]

    report = await run_project_visual_pixel_qa(
        project_id="project-pixel-qa",
        slide_count=1,
        frontend_origin="http://localhost:3000",
        capture=fake_capture,
    )
    report_doc = report.to_dict()

    assert seen["viewport"] == (1920, 1080)
    assert seen["device_scale_factor"] == 1.0
    assert report_doc["repair_payloads"][0]["endpoint"] == (
        "/api/v4/projects/project-pixel-qa/slides/0/repair"
    )
    body = report_doc["repair_payloads"][0]["body"]
    assert body["source"] == "pixel_qa"
    assert body["layout_params"]["repair_hint"] == "rebuild_render_artifact_at_full_hd"


@pytest.mark.asyncio
async def test_project_pixel_qa_detects_repeated_director_backgrounds() -> None:
    async def fake_capture(**kwargs: Any) -> list[bytes]:
        return [
            _split_low_contrast_png(),
            _split_low_contrast_png(),
        ]

    repeated_layout_params = {
        "background_style": "mesh-gradient",
        "background_layers": [
            {"type": "solid", "color": "#07090e"},
            {"type": "radial-mesh", "color": "#38bdf8", "x": 0.1, "y": 0.2, "opacity": 0.36},
        ],
        "director_status": "llm_success",
        "design_model_used": "kimi-k2-thinking",
        "style_family_id": "chronicle_dark",
    }

    report = await run_project_visual_pixel_qa(
        project_id="project-repeated-bg",
        slide_count=2,
        frontend_origin="http://localhost:3000",
        capture=fake_capture,
        compiled_slides=[
            {"layout_params": repeated_layout_params},
            {"layout_params": repeated_layout_params},
        ],
    )
    report_doc = report.to_dict()
    codes = {issue["code"] for issue in report_doc["issues"]}
    repeated_payloads = [
        payload for payload in report_doc["repair_payloads"]
        if payload["issue_code"] == "repeated_director_background"
    ]

    assert "repeated_director_background" in codes
    assert report_doc["slide_reports"][1]["director_background"]["style_family_id"] == "chronicle_dark"
    assert repeated_payloads
    assert repeated_payloads[0]["body"]["layout_params"]["repair_hint"] == "rotate_director_background"
    assert repeated_payloads[0]["body"]["content_payload"]["director_background"]["design_model_used"] == "kimi-k2-thinking"


@pytest.mark.asyncio
async def test_project_pixel_qa_prefers_design_contract_background_signature() -> None:
    async def fake_capture(**kwargs: Any) -> list[bytes]:
        return [
            _split_low_contrast_png(),
            _split_low_contrast_png(),
        ]

    report = await run_project_visual_pixel_qa(
        project_id="project-contract-bg-signature",
        slide_count=2,
        frontend_origin="http://localhost:3000",
        capture=fake_capture,
        compiled_slides=[
            {
                "layout_params": {
                    "background_style": "mesh-gradient",
                    "background_layers": [{"type": "solid", "color": "#07090e"}],
                    "design_contract_v3": {"background_signature": "contract-same"},
                    "director_status": "llm_success",
                    "design_model_used": "kimi-k2-thinking",
                },
            },
            {
                "layout_params": {
                    "background_style": "editorial-surface",
                    "background_layers": [{"type": "solid", "color": "#111827"}],
                    "design_contract_v3": {"background_signature": "contract-same"},
                    "director_status": "llm_success",
                    "design_model_used": "kimi-k2-thinking",
                },
            },
        ],
    )
    report_doc = report.to_dict()
    codes = {issue["code"] for issue in report_doc["issues"]}

    assert "repeated_director_background" in codes
    assert report_doc["slide_reports"][0]["director_background"]["background_signature"] == "contract-same"
    assert report_doc["slide_reports"][1]["director_background"]["background_signature"] == "contract-same"


def test_low_detail_extreme_luminance_is_repairable() -> None:
    dark = analyze_screenshot_png(_png(1920, 1080, (4, 4, 4)), slide_index=2)
    light = analyze_screenshot_png(_png(1920, 1080, (252, 252, 252)), slide_index=3)

    assert "too_dark_low_detail" in {issue.code for issue in dark.issues}
    assert "too_light_low_detail" in {issue.code for issue in light.issues}


def test_edge_clipping_risk_is_flagged_from_1920_capture() -> None:
    report = analyze_screenshot_png(_crowded_edge_png(), slide_index=4)

    assert "possible_content_cropped_at_edge" in {issue.code for issue in report.issues}
    assert report.edge_ink_ratio > 0.34


@pytest.mark.asyncio
async def test_director_background_edge_repair_rotates_background_contract() -> None:
    async def fake_capture(**kwargs: Any) -> list[bytes]:
        return [_crowded_edge_png()]

    report = await run_project_visual_pixel_qa(
        project_id="project-director-edge",
        slide_count=1,
        frontend_origin="http://localhost:3000",
        capture=fake_capture,
        compiled_slides=[
            {
                "layout_params": {
                    "background_style": "data-surface",
                    "background_layers": [{"type": "solid", "color": "#06111F"}],
                    "director_status": "llm_success",
                    "design_model_used": "deepseek-v3",
                },
            }
        ],
    )
    report_doc = report.to_dict()
    payload = next(
        item for item in report_doc["repair_payloads"]
        if item["issue_code"] == "director_background_edge_clipping_risk"
    )

    layout_params = payload["body"]["layout_params"]
    assert layout_params["background_layer_repair"] == "safe_area_pullback"
    assert layout_params["background_style"] == "editorial-clean"
    assert layout_params["background_layers"][-1]["type"] == "edge-vignette"
