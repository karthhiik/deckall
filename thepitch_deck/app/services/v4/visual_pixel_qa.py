"""Rendered screenshot + pixel QA for V4 decks.

The checks here are free/local: Playwright captures the existing Studio
presentation route, then Pillow inspects the PNG pixels. No OCR, LLM, or paid
API is used, so the report never invents visual facts.
"""

from __future__ import annotations

import io
import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Mapping, Sequence

from app.config import settings
from app.services.v4.slide_screenshot import CapturedSlidePage, capture_deck_render_pages


_SCHEMA_VERSION = 4
_EXPECTED_WIDTH = 1920
_EXPECTED_HEIGHT = 1080
_MIN_WIDTH = 1200
_MIN_HEIGHT = 675
_REPAIRABLE_ISSUE_CODES = {
    "near_blank_render",
    "too_dark_low_detail",
    "too_light_low_detail",
    "possible_content_cropped_at_edge",
    "possible_low_text_contrast",
    "possible_right_edge_artifact",
    "capture_size_mismatch",
    "low_capture_resolution",
    "director_background_low_detail",
    "director_background_contrast_risk",
    "text_region_low_contrast",
    "director_text_region_contrast_risk",
    "director_background_edge_clipping_risk",
    "repeated_director_background",
    "foreground_image_structured_visual_conflict",
    "foreground_image_crop_policy_risk",
    "diagram_style_missing",
    "missing_generated_background_image",
}


CapturedPageInput = bytes | CapturedSlidePage | Mapping[str, Any]


@dataclass(frozen=True)
class PixelQaIssue:
    code: str
    severity: str
    slide_index: int
    message: str
    recommendation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SlidePixelQaReport:
    slide_index: int
    passed: bool
    score: int
    width: int
    height: int
    mean_luminance: float
    luminance_stddev: float
    edge_ink_ratio: float
    right_edge_artifact_score: float
    contrast_risk_score: float
    issues: list[PixelQaIssue] = field(default_factory=list)
    director_background: dict[str, Any] = field(default_factory=dict)
    text_region_contrast: dict[str, Any] = field(default_factory=dict)
    image_load_failures: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slide_index": self.slide_index,
            "passed": self.passed,
            "score": self.score,
            "width": self.width,
            "height": self.height,
            "mean_luminance": round(self.mean_luminance, 2),
            "luminance_stddev": round(self.luminance_stddev, 2),
            "edge_ink_ratio": round(self.edge_ink_ratio, 4),
            "right_edge_artifact_score": round(self.right_edge_artifact_score, 4),
            "contrast_risk_score": round(self.contrast_risk_score, 4),
            "director_background": dict(self.director_background),
            "text_region_contrast": dict(self.text_region_contrast),
            "image_load_failures": list(self.image_load_failures),
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True)
class DeckPixelQaReport:
    schema_version: int
    status: str
    passed: bool
    score: int
    summary: str
    captured_at: str
    frontend_origin: str
    slide_reports: list[SlidePixelQaReport]
    issues: list[PixelQaIssue]
    repair_payloads: list[dict[str, Any]] = field(default_factory=list)
    capture_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "passed": self.passed,
            "score": self.score,
            "summary": self.summary,
            "captured_at": self.captured_at,
            "frontend_origin": self.frontend_origin,
            "slide_reports": [report.to_dict() for report in self.slide_reports],
            "issues": [issue.to_dict() for issue in self.issues],
            "repair_payloads": list(self.repair_payloads),
            "capture_error": self.capture_error,
        }


async def run_project_visual_pixel_qa(
    *,
    project_id: str,
    slide_count: int,
    frontend_origin: str | None = None,
    auth_token: str | None = None,
    per_slide_timeout_s: float = 8.0,
    compiled_slides: Sequence[Mapping[str, Any]] | None = None,
    capture: Callable[..., Awaitable[Sequence[CapturedPageInput]]] = capture_deck_render_pages,
) -> DeckPixelQaReport:
    """Capture the real presentation route and inspect screenshots."""

    origin = (frontend_origin or settings.FRONTEND_ORIGIN or "http://localhost:8080").rstrip("/")
    if slide_count <= 0:
        return DeckPixelQaReport(
            schema_version=_SCHEMA_VERSION,
            status="not_run",
            passed=False,
            score=0,
            summary="Visual pixel QA did not run because the deck has no slides.",
            captured_at=_now(),
            frontend_origin=origin,
            slide_reports=[],
            issues=[],
            capture_error="slide_count must be positive",
        )

    try:
        pages = await _capture_full_hd_pages(
            capture=capture,
            project_id=project_id,
            slide_count=slide_count,
            frontend_origin=origin,
            auth_token=auth_token,
            per_slide_timeout_s=per_slide_timeout_s,
        )
    except Exception as exc:  # noqa: BLE001
        return DeckPixelQaReport(
            schema_version=_SCHEMA_VERSION,
            status="capture_failed",
            passed=False,
            score=0,
            summary="Visual pixel QA could not capture rendered slides.",
            captured_at=_now(),
            frontend_origin=origin,
            slide_reports=[],
            issues=[],
            capture_error=str(exc)[:500],
        )

    slide_reports = analyze_screenshot_pngs(pages, compiled_slides=compiled_slides)
    deck_issues = [issue for report in slide_reports for issue in report.issues]
    score = _deck_score(slide_reports)
    repair_payloads = build_pixel_qa_repair_requests(
        project_id=project_id,
        slide_reports=slide_reports,
    )
    passed = bool(slide_reports) and score >= 75 and not any(
        issue.severity == "blocker" for issue in deck_issues
    )
    status = "passed" if passed else "needs_review"
    summary = (
        f"Rendered pixel QA passed with score {score}/100."
        if passed
        else f"Rendered pixel QA found {len(deck_issues)} issue(s); review before investor export."
    )
    return DeckPixelQaReport(
        schema_version=_SCHEMA_VERSION,
        status=status,
        passed=passed,
        score=score,
        summary=summary,
        captured_at=_now(),
        frontend_origin=origin,
        slide_reports=slide_reports,
        issues=deck_issues,
        repair_payloads=repair_payloads,
    )


async def _capture_full_hd_pages(
    *,
    capture: Callable[..., Awaitable[Sequence[CapturedPageInput]]],
    project_id: str,
    slide_count: int,
    frontend_origin: str,
    auth_token: str | None,
    per_slide_timeout_s: float,
) -> list[CapturedSlidePage]:
    """Run screenshot capture at true 1920x1080 for pixel QA.

    Older tests or injected capture callables may not accept
    ``device_scale_factor``. Keep that compatibility while making the real
    Playwright capture deterministic for this QA path.
    """

    kwargs = {
        "project_id": project_id,
        "slide_count": slide_count,
        "frontend_origin": frontend_origin,
        "viewport": (_EXPECTED_WIDTH, _EXPECTED_HEIGHT),
        "auth_token": auth_token,
        "per_slide_timeout_s": per_slide_timeout_s,
    }
    try:
        pages = await capture(**kwargs, device_scale_factor=1.0)
    except TypeError as exc:
        if "device_scale_factor" not in str(exc):
            raise
        pages = await capture(**kwargs)
    return [_normalize_captured_page(page, index) for index, page in enumerate(pages)]


def analyze_screenshot_pngs(
    pages: Sequence[CapturedPageInput],
    *,
    compiled_slides: Sequence[Mapping[str, Any]] | None = None,
) -> list[SlidePixelQaReport]:
    captured_pages = [_normalize_captured_page(page, index) for index, page in enumerate(pages)]
    contexts = [
        _director_background_context(compiled_slides[index] if compiled_slides and index < len(compiled_slides) else None)
        for index, _page in enumerate(captured_pages)
    ]
    reports = [
        analyze_screenshot_png(
            page.png,
            index,
            slide_context=contexts[index],
            text_regions=page.text_regions,
            image_load_failures=page.image_load_failures,
        )
        for index, page in enumerate(captured_pages)
    ]
    return _apply_repeated_background_issues(reports)


def build_pixel_qa_repair_requests(
    *,
    project_id: str,
    slide_reports: Sequence[SlidePixelQaReport],
) -> list[dict[str, Any]]:
    """Return endpoint-ready repair calls for every repairable pixel issue."""

    requests: list[dict[str, Any]] = []
    for report in slide_reports:
        metrics = _pixel_metrics(report)
        for issue in report.issues:
            if issue.code not in _REPAIRABLE_ISSUE_CODES:
                continue
            requests.append({
                "slide_index": issue.slide_index,
                "issue_code": issue.code,
                "method": "POST",
                "endpoint": f"/api/v4/projects/{project_id}/slides/{issue.slide_index}/repair",
                "body": {
                    "issue_code": issue.code,
                    "source": "pixel_qa",
                    "layout_params": _layout_params_patch_for_issue(issue.code, slide_index=issue.slide_index),
                    "content_payload": {
                        "pixel_metrics": metrics,
                        "director_background": dict(report.director_background),
                        "text_region_contrast": dict(report.text_region_contrast),
                        "message": issue.message,
                        "recommendation": issue.recommendation,
                    },
                },
            })
    return requests


def analyze_screenshot_png(
    png: bytes,
    slide_index: int,
    *,
    slide_context: Mapping[str, Any] | None = None,
    text_regions: Sequence[Mapping[str, Any]] | None = None,
    image_load_failures: Sequence[Mapping[str, Any]] | None = None,
) -> SlidePixelQaReport:
    try:
        from PIL import Image
    except Exception as exc:  # noqa: BLE001
        issue = PixelQaIssue(
            code="pillow_unavailable",
            severity="blocker",
            slide_index=slide_index,
            message="Pillow is unavailable, so screenshot pixels could not be inspected.",
            recommendation="Install Pillow in the server4 environment.",
        )
        return _failed_report(slide_index, issue, str(exc))

    try:
        with Image.open(io.BytesIO(png)) as image:
            image = image.convert("RGB")
            width, height = image.size
            sample = image.resize((96, 54))
            pixels = list(sample.getdata())
            text_region_contrast = _text_region_contrast_report(
                image,
                text_regions or [],
                width=width,
                height=height,
            )
    except Exception as exc:  # noqa: BLE001
        issue = PixelQaIssue(
            code="png_decode_failed",
            severity="blocker",
            slide_index=slide_index,
            message="Screenshot PNG could not be decoded.",
            recommendation="Re-run capture and verify the presentation route returns a real slide.",
        )
        return _failed_report(slide_index, issue, str(exc))

    lums = [_lum(pixel) for pixel in pixels]
    mean = sum(lums) / max(1, len(lums))
    variance = sum((value - mean) ** 2 for value in lums) / max(1, len(lums))
    stddev = math.sqrt(variance)
    edge_ratio = _edge_ink_ratio(pixels, 96, 54)
    right_artifact = _right_edge_artifact_score(pixels, 96, 54)
    contrast_risk = _contrast_risk_score(lums, pixels, 96, 54)
    issues: list[PixelQaIssue] = []
    director_background = dict(slide_context or {})
    visual_contract = (
        director_background.get("visual_contract")
        if isinstance(director_background.get("visual_contract"), Mapping)
        else {}
    )
    image_failures = _sanitize_image_load_failures(image_load_failures)
    has_text_region_measurements = int(text_region_contrast.get("region_count") or 0) > 0
    primary_visual_kind = str(visual_contract.get("primary_visual_kind") or "").lower()
    image_policy = str(visual_contract.get("image_policy") or "").lower()
    image_position = str(director_background.get("image_position") or "").lower()
    image_fit = str(director_background.get("image_fit") or "").lower()
    image_url = str(director_background.get("image_url") or "").strip()

    if str(visual_contract.get("status") or "").lower() == "invalid":
        issues.append(
            PixelQaIssue(
                code="invalid_visual_contract",
                severity="blocker",
                slide_index=slide_index,
                message="Slide visual contract is invalid, so render/export cannot be trusted.",
                recommendation="Regenerate or repair the slide visual contract before export.",
            )
        )
    if primary_visual_kind.endswith("_code") and (image_position == "foreground" or image_policy.startswith("foreground")):
        issues.append(
            PixelQaIssue(
                code="foreground_image_structured_visual_conflict",
                severity="blocker",
                slide_index=slide_index,
                message="Slide combines a code-rendered visual with a foreground generated image.",
                recommendation="Demote the image to background atmosphere or remove it so the structured visual owns the slide.",
            )
        )
    if primary_visual_kind == "diagram_code" and str(visual_contract.get("diagram_style") or "none") == "none":
        issues.append(
            PixelQaIssue(
                code="diagram_style_missing",
                severity="warn",
                slide_index=slide_index,
                message="Diagram slide has no diagram style, so it may fall back to a plain mapping.",
                recommendation="Assign a premium diagram style such as pipeline, radial_map, swimlane, or layered_architecture.",
            )
        )
    if image_policy == "foreground_contain" and image_fit == "cover":
        issues.append(
            PixelQaIssue(
                code="foreground_image_crop_policy_risk",
                severity="warn",
                slide_index=slide_index,
                message="Foreground image is configured with cover fit and may crop important subject matter.",
                recommendation="Use contain fit for foreground product, circular, UI, or diagram-adjacent assets.",
            )
        )
    if primary_visual_kind == "generated_background" and image_policy == "background_only" and not image_url:
        issues.append(
            PixelQaIssue(
                code="missing_generated_background_image",
                severity="blocker",
                slide_index=slide_index,
                message="Slide contract expects a generated background image, but no image URL was resolved.",
                recommendation="Regenerate or rerun the image stage so the slide uses a real background asset instead of CSS-only fallback.",
            )
        )

    if image_failures:
        issues.append(
            PixelQaIssue(
                code="broken_image_resource",
                severity="blocker",
                slide_index=slide_index,
                message=f"{len(image_failures)} rendered image resource(s) failed to load.",
                recommendation="Repair the slide image URL or regenerate the required image before export.",
            )
        )
    if width != _EXPECTED_WIDTH or height != _EXPECTED_HEIGHT:
        issues.append(
            PixelQaIssue(
                code="capture_size_mismatch",
                severity="warn",
                slide_index=slide_index,
                message=f"Screenshot resolution is {width}x{height}; pixel QA expects {_EXPECTED_WIDTH}x{_EXPECTED_HEIGHT}.",
                recommendation="Run screenshot QA with a 1920x1080 viewport and device scale factor 1.",
            )
        )
    if width < _MIN_WIDTH or height < _MIN_HEIGHT:
        issues.append(
            PixelQaIssue(
                code="low_capture_resolution",
                severity="warn",
                slide_index=slide_index,
                message=f"Screenshot resolution is {width}x{height}, below the expected 16:9 QA capture size.",
                recommendation="Run QA with a 1920x1080 viewport before export.",
            )
        )
    if stddev < 4.0:
        issues.append(
            PixelQaIssue(
                code="near_blank_render",
                severity="blocker",
                slide_index=slide_index,
                message="Rendered slide appears near blank based on pixel variance.",
                recommendation="Open the slide in Studio and regenerate or repair rendering.",
            )
        )
    if mean < 8.0 and stddev < 18.0:
        issues.append(
            PixelQaIssue(
                code="too_dark_low_detail",
                severity="warn",
                slide_index=slide_index,
                message="Rendered slide is extremely dark with little visible detail.",
                recommendation="Increase contrast or add a stronger text/background separation.",
            )
        )
    if mean > 247.0 and stddev < 18.0:
        issues.append(
            PixelQaIssue(
                code="too_light_low_detail",
                severity="warn",
                slide_index=slide_index,
                message="Rendered slide is extremely light with little visible detail.",
                recommendation="Increase contrast before sharing or exporting.",
            )
        )
    if stddev >= 4.0 and contrast_risk > 0.72 and not has_text_region_measurements:
        issues.append(
            PixelQaIssue(
                code="possible_low_text_contrast",
                severity="warn",
                slide_index=slide_index,
                message="Rendered slide has weak local pixel contrast; text may not separate cleanly from the background.",
                recommendation="Add a text scrim or shift text into a higher-contrast safe area.",
            )
        )
    failing_text_regions = int(text_region_contrast.get("failing_count") or 0)
    if failing_text_regions > 0:
        issues.append(
            PixelQaIssue(
                code="text_region_low_contrast",
                severity="warn",
                slide_index=slide_index,
                message=(
                    f"{failing_text_regions} rendered text region(s) are below their WCAG contrast threshold."
                ),
                recommendation="Shift the affected text into a safer area or add a targeted scrim behind the text group.",
            )
        )
    if director_background.get("has_director_background") and stddev < 10.0:
        issues.append(
            PixelQaIssue(
                code="director_background_low_detail",
                severity="warn",
                slide_index=slide_index,
                message="Director-generated background has low visual detail in the rendered screenshot.",
                recommendation="Increase background layer variation or add a subtle grid/mesh layer without changing slide content.",
            )
        )
    if director_background.get("has_director_background") and contrast_risk > 0.72 and not has_text_region_measurements:
        issues.append(
            PixelQaIssue(
                code="director_background_contrast_risk",
                severity="warn",
                slide_index=slide_index,
                message="Director-generated background may reduce text/background separation.",
                recommendation="Add a stronger text scrim or shift text into a safer contrast area.",
            )
        )
    if director_background.get("has_director_background") and failing_text_regions > 0:
        issues.append(
            PixelQaIssue(
                code="director_text_region_contrast_risk",
                severity="warn",
                slide_index=slide_index,
                message="Director background is reducing contrast in measured text bounding regions.",
                recommendation="Keep the director background, but add a targeted text-region scrim or shift the text frame.",
            )
        )
    if edge_ratio > 0.34:
        issues.append(
            PixelQaIssue(
                code="possible_content_cropped_at_edge",
                severity="warn",
                slide_index=slide_index,
                message="High amount of non-background pixels appears near the slide edge.",
                recommendation="Check safe areas; important text or controls may be clipped.",
            )
        )
    if director_background.get("has_director_background") and edge_ratio > 0.34:
        issues.append(
            PixelQaIssue(
                code="director_background_edge_clipping_risk",
                severity="warn",
                slide_index=slide_index,
                message="Director background or foreground content is crowding the slide safe area.",
                recommendation="Increase safe-area padding and pull content away from the edge.",
            )
        )
    if right_artifact > 0.72:
        issues.append(
            PixelQaIssue(
                code="possible_right_edge_artifact",
                severity="warn",
                slide_index=slide_index,
                message="A strong vertical artifact appears near the right edge.",
                recommendation="Inspect presentation navigation/overlay controls and remove unintended side rails.",
            )
        )

    score = _slide_score(issues)
    return SlidePixelQaReport(
        slide_index=slide_index,
        passed=score >= 75 and not any(issue.severity == "blocker" for issue in issues),
        score=score,
        width=width,
        height=height,
        mean_luminance=mean,
        luminance_stddev=stddev,
        edge_ink_ratio=edge_ratio,
        right_edge_artifact_score=right_artifact,
        contrast_risk_score=contrast_risk,
        issues=issues,
        director_background=director_background,
        text_region_contrast=text_region_contrast,
        image_load_failures=image_failures,
    )


def _normalize_captured_page(page: CapturedPageInput, index: int) -> CapturedSlidePage:
    if isinstance(page, CapturedSlidePage):
        return page
    if isinstance(page, bytes):
        return CapturedSlidePage(
            png=page,
            slide_index=index,
            viewport_width=_EXPECTED_WIDTH,
            viewport_height=_EXPECTED_HEIGHT,
        )
    if isinstance(page, Mapping):
        png = page.get("png") or page.get("screenshot") or page.get("bytes")
        if isinstance(png, bytes):
            regions = page.get("text_regions")
            failures = page.get("image_load_failures")
            return CapturedSlidePage(
                png=png,
                slide_index=int(page.get("slide_index") or index),
                viewport_width=int(page.get("viewport_width") or _EXPECTED_WIDTH),
                viewport_height=int(page.get("viewport_height") or _EXPECTED_HEIGHT),
                text_regions=list(regions) if isinstance(regions, list) else [],
                image_load_failures=list(failures) if isinstance(failures, list) else [],
            )
    raise TypeError(f"Unsupported capture page type at index {index}: {type(page).__name__}")


def _text_region_contrast_report(
    image: Any,
    text_regions: Sequence[Mapping[str, Any]],
    *,
    width: int,
    height: int,
) -> dict[str, Any]:
    measured: list[dict[str, Any]] = []
    for raw_region in text_regions[:96]:
        region = dict(raw_region)
        text_rgb = _parse_css_rgb(region.get("color"))
        if not text_rgb:
            continue
        box = _scaled_text_box(region, image_width=width, image_height=height)
        if not box:
            continue
        bg_pixels = _background_pixels_for_text_box(image, box, text_rgb)
        if not bg_pixels:
            continue
        bg_rgb = _median_rgb(bg_pixels)
        ratio = _wcag_contrast_ratio(text_rgb, bg_rgb)
        font_size = _float(region.get("font_size_px"), 0.0)
        font_weight = _font_weight_number(region.get("font_weight"))
        threshold = 3.0 if _is_large_text(font_size, font_weight) else 4.5
        passed = ratio >= threshold
        measured.append({
            "target": str(region.get("target") or "")[:80],
            "x": round(box[0], 1),
            "y": round(box[1], 1),
            "width": round(box[2] - box[0], 1),
            "height": round(box[3] - box[1], 1),
            "font_size_px": round(font_size, 1),
            "font_weight": font_weight,
            "text_color": _rgb_hex(text_rgb),
            "sampled_background": _rgb_hex(bg_rgb),
            "contrast_ratio": round(ratio, 2),
            "threshold": threshold,
            "passed": passed,
        })

    failing = [region for region in measured if not region["passed"]]
    minimum = min((float(region["contrast_ratio"]) for region in measured), default=None)
    return {
        "status": "measured" if measured else "not_available",
        "region_count": len(measured),
        "failing_count": len(failing),
        "minimum_ratio": round(minimum, 2) if minimum is not None else None,
        "failing_regions": failing[:12],
        "regions": measured[:24],
    }


def _scaled_text_box(
    region: Mapping[str, Any],
    *,
    image_width: int,
    image_height: int,
) -> tuple[int, int, int, int] | None:
    viewport_width = _float(region.get("viewport_width"), float(_EXPECTED_WIDTH)) or float(_EXPECTED_WIDTH)
    viewport_height = _float(region.get("viewport_height"), float(_EXPECTED_HEIGHT)) or float(_EXPECTED_HEIGHT)
    scale_x = image_width / max(1.0, viewport_width)
    scale_y = image_height / max(1.0, viewport_height)
    x1 = int(round(_float(region.get("x"), 0.0) * scale_x))
    y1 = int(round(_float(region.get("y"), 0.0) * scale_y))
    x2 = int(round((_float(region.get("x"), 0.0) + _float(region.get("width"), 0.0)) * scale_x))
    y2 = int(round((_float(region.get("y"), 0.0) + _float(region.get("height"), 0.0)) * scale_y))
    x1 = max(0, min(image_width - 1, x1))
    y1 = max(0, min(image_height - 1, y1))
    x2 = max(0, min(image_width, x2))
    y2 = max(0, min(image_height, y2))
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    return x1, y1, x2, y2


def _background_pixels_for_text_box(
    image: Any,
    box: tuple[int, int, int, int],
    text_rgb: tuple[int, int, int],
) -> list[tuple[int, int, int]]:
    x1, y1, x2, y2 = box
    inside = [
        pixel for pixel in _sample_box_pixels(image, (x1, y1, x2, y2), max_samples=1200)
        if _rgb_distance(pixel, text_rgb) > 42
    ]
    if len(inside) >= 40:
        return inside

    pad = 16
    ring_boxes = [
        (x1, y1 - pad, x2, y1),
        (x1, y2, x2, y2 + pad),
        (x1 - pad, y1, x1, y2),
        (x2, y1, x2 + pad, y2),
    ]
    ring: list[tuple[int, int, int]] = []
    for ring_box in ring_boxes:
        ring.extend(_sample_box_pixels(image, ring_box, max_samples=300))
    return ring or inside


def _sample_box_pixels(
    image: Any,
    box: tuple[int, int, int, int],
    *,
    max_samples: int,
) -> list[tuple[int, int, int]]:
    width, height = image.size
    x1, y1, x2, y2 = box
    x1 = max(0, min(width - 1, x1))
    y1 = max(0, min(height - 1, y1))
    x2 = max(0, min(width, x2))
    y2 = max(0, min(height, y2))
    if x2 <= x1 or y2 <= y1:
        return []
    area = max(1, (x2 - x1) * (y2 - y1))
    step = max(1, int(math.sqrt(area / max(1, max_samples))))
    pixels: list[tuple[int, int, int]] = []
    for y in range(y1, y2, step):
        for x in range(x1, x2, step):
            pixel = image.getpixel((x, y))
            pixels.append((int(pixel[0]), int(pixel[1]), int(pixel[2])))
    return pixels


def _parse_css_rgb(value: Any) -> tuple[int, int, int] | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.startswith("#"):
        channels = _hex_channels(text)
        return channels if channels else None
    match = re.match(r"rgba?\(([^)]+)\)", text, flags=re.IGNORECASE)
    if not match:
        return None
    parts = [part.strip() for part in match.group(1).split(",")]
    if len(parts) < 3:
        return None
    try:
        return (
            max(0, min(255, int(round(float(parts[0]))))),
            max(0, min(255, int(round(float(parts[1]))))),
            max(0, min(255, int(round(float(parts[2]))))),
        )
    except ValueError:
        return None


def _hex_channels(value: str) -> tuple[int, int, int] | None:
    text = value.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return None
    try:
        return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    except ValueError:
        return None


def _median_rgb(pixels: Sequence[tuple[int, int, int]]) -> tuple[int, int, int]:
    if not pixels:
        return (0, 0, 0)
    return tuple(
        int(sorted(pixel[channel] for pixel in pixels)[len(pixels) // 2])
        for channel in range(3)
    )


def _wcag_contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    left = _relative_luminance(a)
    right = _relative_luminance(b)
    lighter = max(left, right)
    darker = min(left, right)
    return (lighter + 0.05) / (darker + 0.05)


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    channels: list[float] = []
    for value in rgb:
        normalized = value / 255.0
        channels.append(
            normalized / 12.92
            if normalized <= 0.03928
            else ((normalized + 0.055) / 1.055) ** 2.4
        )
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _is_large_text(font_size: float, font_weight: int) -> bool:
    return font_size >= 24.0 or (font_size >= 18.66 and font_weight >= 600)


def _font_weight_number(value: Any) -> int:
    text = str(value or "").strip().lower()
    if text == "bold":
        return 700
    if text == "normal":
        return 400
    match = re.search(r"\d+", text)
    if not match:
        return 400
    return max(100, min(900, int(match.group(0))))


def _float(value: Any, fallback: float) -> float:
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else fallback
    except (TypeError, ValueError):
        return fallback


def _rgb_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _pixel_metrics(report: SlidePixelQaReport) -> dict[str, Any]:
    return {
        "width": report.width,
        "height": report.height,
        "mean_luminance": round(report.mean_luminance, 2),
        "luminance_stddev": round(report.luminance_stddev, 2),
        "edge_ink_ratio": round(report.edge_ink_ratio, 4),
        "right_edge_artifact_score": round(report.right_edge_artifact_score, 4),
        "contrast_risk_score": round(report.contrast_risk_score, 4),
        "text_region_contrast": dict(report.text_region_contrast),
        "image_load_failures": list(report.image_load_failures),
        "score": report.score,
    }


def _sanitize_image_load_failures(
    failures: Sequence[Mapping[str, Any]] | None,
) -> list[dict[str, Any]]:
    clean: list[dict[str, Any]] = []
    for failure in failures or []:
        if not isinstance(failure, Mapping):
            continue
        src = str(failure.get("src") or "").strip()
        if not src:
            continue
        clean.append({
            "src": src[:500],
            "alt": str(failure.get("alt") or "")[:120],
            "x": round(_float(failure.get("x"), 0.0), 1),
            "y": round(_float(failure.get("y"), 0.0), 1),
            "width": round(_float(failure.get("width"), 0.0), 1),
            "height": round(_float(failure.get("height"), 0.0), 1),
            "natural_width": int(_float(failure.get("natural_width"), 0.0)),
            "natural_height": int(_float(failure.get("natural_height"), 0.0)),
            "complete": bool(failure.get("complete")),
            "viewport_width": round(_float(failure.get("viewport_width"), 0.0), 1),
            "viewport_height": round(_float(failure.get("viewport_height"), 0.0), 1),
            "image_status": str(failure.get("image_status") or "")[:80],
            "visual_owner": str(failure.get("visual_owner") or "")[:80],
            "image_requirement": str(failure.get("image_requirement") or "")[:80],
        })
    return clean[:24]


def _layout_params_patch_for_issue(code: str, *, slide_index: int = 0) -> dict[str, Any]:
    """Deterministic, content-preserving visual repair hints.

    These keys are consumed by the current SlidePreview runtime and the
    compiler's layoutParams pass-through. They never create copy, citations,
    metrics, or image assets.
    """

    if code == "foreground_image_structured_visual_conflict":
        return {
            "image_policy": "background_only",
            "image_position": "background",
            "image_fit": "cover",
            "visual_contract_repair": "demote_foreground_image_to_background",
            "repair_hint": "structured_visual_owns_slide",
        }
    if code == "foreground_image_crop_policy_risk":
        return {
            "image_fit": "contain",
            "image_crop_policy": "preserve_full_subject",
            "visual_contract_repair": "foreground_contain_fit",
            "repair_hint": "avoid_foreground_image_crop",
        }
    if code == "diagram_style_missing":
        return {
            "diagram_style": "pipeline",
            "visual_contract_repair": "assign_default_diagram_style",
            "repair_hint": "render_diagram_with_connected_nodes",
        }
    if code == "missing_generated_background_image":
        return {
            "needs_image": True,
            "image_policy": "background_only",
            "image_role": "atmospheric_support",
            "image_fit": "cover",
            "image_position": "background",
            "repair_hint": "rerun_image_generation_for_background",
        }
    if code == "director_background_edge_clipping_risk":
        index = max(0, int(slide_index or 0))
        styles = ("editorial-clean", "mesh-gradient", "contrast-surface", "luxury-metallic")
        return {
            "headline_max_width_pct": 58,
            "overlay_opacity": 0.18,
            "density_level": "balanced",
            "constraint_layout": {
                "safe_area": {"x": 0.08, "y": 0.10, "w": 0.84, "h": 0.80},
            },
            "background_style": styles[index % len(styles)],
            "background_pattern": "gradient-mesh",
            "gradient_angle": (118 + index * 41) % 360,
            "background_layers": [
                {"type": "solid", "color": "#06111F", "opacity": 1},
                {
                    "type": "radial-mesh",
                    "color": "#38BDF8",
                    "x": 0.18 + min(index, 4) * 0.13,
                    "y": 0.22 + (index % 3) * 0.18,
                    "opacity": 0.18,
                },
                {"type": "edge-vignette", "color": "#030712", "opacity": 0.38},
            ],
            "background_layer_repair": "safe_area_pullback",
            "repair_hint": "increase_safe_area_padding",
        }
    if code == "possible_content_cropped_at_edge":
        return {
            "headline_max_width_pct": 58,
            "overlay_opacity": 0.16,
            "density_level": "balanced",
            "constraint_layout": {
                "safe_area": {"x": 0.08, "y": 0.10, "w": 0.84, "h": 0.80},
            },
            "background_layer_repair": "safe_area_pullback",
            "repair_hint": "increase_safe_area_padding",
        }
    if code == "possible_right_edge_artifact":
        return {
            "headline_max_width_pct": 60,
            "overlay_opacity": 0.14,
            "constraint_layout": {
                "safe_area": {"x": 0.07, "y": 0.09, "w": 0.82, "h": 0.82},
            },
            "repair_hint": "pull_content_from_right_edge",
        }
    if code in {"text_region_low_contrast", "director_text_region_contrast_risk"}:
        return {
            "headline_max_width_pct": 60,
            "overlay_opacity": 0.16,
            "text_scrim": True,
            "text_region_scrim": True,
            "text_scrim_opacity": 0.68 if code.startswith("director_") else 0.62,
            "contrast_repair": "targeted_text_scrim",
            "content_padding_multiplier": 1.06,
            "constraint_layout": {
                "safe_area": {"x": 0.07, "y": 0.09, "w": 0.86, "h": 0.82},
            },
            "background_layer_repair": "targeted_text_region_scrim",
            "repair_hint": "add_targeted_text_region_scrim",
        }
    if code in {
        "possible_low_text_contrast",
        "too_dark_low_detail",
        "too_light_low_detail",
        "director_background_contrast_risk",
        "director_background_low_detail",
    }:
        patch = {
            "image_treatment": "gradient-scrim",
            "background_image_opacity": 0.58 if code != "too_light_low_detail" else 0.68,
            "overlay_opacity": 0.24 if code.startswith("director_background") else 0.20,
            "text_scrim": True,
            "contrast_repair": "add_backdrop_scrim",
            "background_layer_repair": "increase_text_background_separation",
            "repair_hint": "increase_text_background_separation",
        }
        if code.startswith("director_background"):
            patch.update({
                "background_style": "editorial-clean",
                "background_pattern": "gradient-mesh",
                "background_layers": [
                    {"type": "solid", "color": "#050B14", "opacity": 1},
                    {"type": "radial-mesh", "color": "#38BDF8", "x": 0.18, "y": 0.22, "opacity": 0.18},
                    {"type": "radial-mesh", "color": "#7C3AED", "x": 0.82, "y": 0.78, "opacity": 0.12},
                    {"type": "edge-vignette", "color": "#030712", "opacity": 0.34},
                ],
            })
        return patch
    if code == "repeated_director_background":
        patterns = ("grid", "dots", "waves", "gradient-mesh", "noise")
        styles = ("mesh-gradient", "contrast-surface", "editorial-clean", "cyber-grid", "luxury-metallic")
        index = max(0, int(slide_index or 0))
        return {
            "background_style": styles[index % len(styles)],
            "background_pattern": patterns[(index + 2) % len(patterns)],
            "gradient_angle": (135 + index * 47) % 360,
            "overlay_opacity": 0.16,
            "background_layer_repair": "rotate_repeated_director_background",
            "repair_hint": "rotate_director_background",
        }
    if code in {"near_blank_render", "capture_size_mismatch", "low_capture_resolution"}:
        return {
            "background_image_opacity": 0.72,
            "overlay_opacity": 0.12,
            "headline_max_width_pct": 64,
            "density_level": "balanced",
            "repair_hint": "rebuild_render_artifact_at_full_hd",
        }
    return {}


def _director_background_context(compiled_slide: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(compiled_slide, Mapping):
        return {}
    layout_params = _compiled_layout_params(compiled_slide)
    layers = (
        layout_params.get("background_layers")
        if isinstance(layout_params.get("background_layers"), list)
        else compiled_slide.get("background_layers")
    )
    background_style = str(
        layout_params.get("background_style")
        or compiled_slide.get("background_style")
        or ""
    ).strip()
    director_status = str(layout_params.get("director_status") or "").strip()
    design_model_used = str(layout_params.get("design_model_used") or "").strip()
    visual_contract = layout_params.get("visual_contract") if isinstance(layout_params.get("visual_contract"), Mapping) else {}
    design_contract = (
        layout_params.get("design_contract_v3")
        if isinstance(layout_params.get("design_contract_v3"), Mapping)
        else layout_params.get("design_contract")
        if isinstance(layout_params.get("design_contract"), Mapping)
        else compiled_slide.get("design_contract_v3")
        if isinstance(compiled_slide.get("design_contract_v3"), Mapping)
        else compiled_slide.get("design_contract")
        if isinstance(compiled_slide.get("design_contract"), Mapping)
        else {}
    )
    style_family_id = str(layout_params.get("style_family_id") or compiled_slide.get("style_family_id") or "").strip()
    layer_count = len(layers) if isinstance(layers, list) else 0
    signature_payload = {
        "background_style": background_style,
        "background_pattern": layout_params.get("background_pattern"),
        "background_layers": layers if isinstance(layers, list) else [],
        "style_family_id": style_family_id,
    }
    signature = ""
    if background_style or layer_count:
        signature = hashlib.sha1(
            json.dumps(signature_payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()[:12]
    contract_signature = str(
        design_contract.get("background_signature")
        or layout_params.get("background_signature")
        or compiled_slide.get("background_signature")
        or ""
    ).strip()
    return {
        "has_director_background": bool(background_style or layer_count or director_status or design_model_used),
        "background_style": background_style or None,
        "background_layer_count": layer_count,
        "background_signature": contract_signature or signature or None,
        "director_status": director_status or None,
        "design_model_used": design_model_used or None,
        "style_family_id": style_family_id or None,
        "visual_contract": dict(visual_contract),
        "design_contract": dict(design_contract),
        "image_url": (
            compiled_slide.get("image_url")
            or layout_params.get("image_url")
            or (
                compiled_slide.get("source_slide", {}).get("image_url")
                if isinstance(compiled_slide.get("source_slide"), Mapping)
                else None
            )
        ),
        "image_fit": compiled_slide.get("image_fit") or layout_params.get("image_fit"),
        "image_position": compiled_slide.get("image_position") or layout_params.get("image_position"),
        "has_diagram": bool(compiled_slide.get("diagram")),
    }


def _compiled_layout_params(compiled_slide: Mapping[str, Any]) -> dict[str, Any]:
    layout_params = compiled_slide.get("layout_params")
    if isinstance(layout_params, Mapping):
        return dict(layout_params)
    artifacts = compiled_slide.get("artifacts")
    kit_jsx = artifacts.get("kit_jsx") if isinstance(artifacts, Mapping) else None
    props = kit_jsx.get("props_json") if isinstance(kit_jsx, Mapping) else None
    if isinstance(props, Mapping) and isinstance(props.get("layoutParams"), Mapping):
        return dict(props.get("layoutParams") or {})
    source = compiled_slide.get("source_slide")
    if isinstance(source, Mapping) and isinstance(source.get("layout_params"), Mapping):
        return dict(source.get("layout_params") or {})
    return {}


def _apply_repeated_background_issues(reports: Sequence[SlidePixelQaReport]) -> list[SlidePixelQaReport]:
    updated: list[SlidePixelQaReport] = []
    previous_signature = ""
    for report in reports:
        context = dict(report.director_background)
        signature = str(context.get("background_signature") or "")
        if signature and signature == previous_signature:
            issue = PixelQaIssue(
                code="repeated_director_background",
                severity="warn",
                slide_index=report.slide_index,
                message="Consecutive slides use the same director background signature.",
                recommendation="Rotate the background pattern, angle, or style family layer mix for this slide.",
            )
            updated.append(_report_with_added_issues(report, [issue]))
        else:
            updated.append(report)
        previous_signature = signature
    return updated


def _report_with_added_issues(
    report: SlidePixelQaReport,
    issues: Sequence[PixelQaIssue],
) -> SlidePixelQaReport:
    combined = [*report.issues, *issues]
    score = _slide_score(combined)
    return SlidePixelQaReport(
        slide_index=report.slide_index,
        passed=score >= 75 and not any(issue.severity == "blocker" for issue in combined),
        score=score,
        width=report.width,
        height=report.height,
        mean_luminance=report.mean_luminance,
        luminance_stddev=report.luminance_stddev,
        edge_ink_ratio=report.edge_ink_ratio,
        right_edge_artifact_score=report.right_edge_artifact_score,
        contrast_risk_score=report.contrast_risk_score,
        issues=combined,
        director_background=dict(report.director_background),
        text_region_contrast=dict(report.text_region_contrast),
        image_load_failures=list(report.image_load_failures),
    )


def _failed_report(slide_index: int, issue: PixelQaIssue, detail: str) -> SlidePixelQaReport:
    return SlidePixelQaReport(
        slide_index=slide_index,
        passed=False,
        score=0,
        width=0,
        height=0,
        mean_luminance=0,
        luminance_stddev=0,
        edge_ink_ratio=0,
        right_edge_artifact_score=0,
        contrast_risk_score=1,
        issues=[
            PixelQaIssue(
                code=issue.code,
                severity=issue.severity,
                slide_index=slide_index,
                message=f"{issue.message} {detail[:160]}".strip(),
                recommendation=issue.recommendation,
            )
        ],
        text_region_contrast={"status": "not_available", "region_count": 0, "failing_count": 0},
    )


def _lum(pixel: tuple[int, int, int]) -> float:
    r, g, b = pixel
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _edge_ink_ratio(pixels: Sequence[tuple[int, int, int]], width: int, height: int) -> float:
    corners = [pixels[0], pixels[width - 1], pixels[-width], pixels[-1]]
    bg = tuple(int(sum(channel) / len(corners)) for channel in zip(*corners))
    edge_pixels: list[tuple[int, int, int]] = []
    band = max(2, int(width * 0.04))
    row_band = max(2, int(height * 0.04))
    for y in range(height):
        for x in range(width):
            if x < band or x >= width - band or y < row_band or y >= height - row_band:
                edge_pixels.append(pixels[y * width + x])
    changed = sum(1 for pixel in edge_pixels if _rgb_distance(pixel, bg) > 34)
    return changed / max(1, len(edge_pixels))


def _right_edge_artifact_score(pixels: Sequence[tuple[int, int, int]], width: int, height: int) -> float:
    start = int(width * 0.80)
    best = 0.0
    for x in range(start, width - 1):
        strong = 0
        for y in range(height):
            left = pixels[y * width + x]
            right = pixels[y * width + x + 1]
            if _rgb_distance(left, right) > 48:
                strong += 1
        best = max(best, strong / max(1, height))
    return best


def _contrast_risk_score(
    lums: Sequence[float],
    pixels: Sequence[tuple[int, int, int]],
    width: int,
    height: int,
) -> float:
    if not lums:
        return 1.0
    sorted_lums = sorted(lums)
    low = sorted_lums[int(len(sorted_lums) * 0.10)]
    high = sorted_lums[min(len(sorted_lums) - 1, int(len(sorted_lums) * 0.90))]
    dynamic_range = max(0.0, high - low)

    deltas: list[float] = []
    # Skip the outermost border so scrollbars/browser rails do not dominate
    # text/background contrast risk.
    for y in range(2, height - 2, 2):
        for x in range(2, width - 2, 2):
            here = _lum(pixels[y * width + x])
            right = _lum(pixels[y * width + x + 1])
            down = _lum(pixels[(y + 1) * width + x])
            deltas.append(abs(here - right))
            deltas.append(abs(here - down))
    mean_delta = sum(deltas) / max(1, len(deltas))
    detail_score = max(
        min(1.0, dynamic_range / 80.0),
        min(1.0, mean_delta / 18.0),
    )
    return max(0.0, min(1.0, 1.0 - detail_score))


def _rgb_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    return math.sqrt(sum((av - bv) ** 2 for av, bv in zip(a, b)))


def _slide_score(issues: Sequence[PixelQaIssue]) -> int:
    score = 100
    for issue in issues:
        if issue.severity == "blocker":
            score -= 35
        elif issue.severity == "warn":
            score -= 12
    return max(0, min(100, score))


def _deck_score(slide_reports: Sequence[SlidePixelQaReport]) -> int:
    if not slide_reports:
        return 0
    return int(round(sum(report.score for report in slide_reports) / len(slide_reports)))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
