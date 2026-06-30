"""Computer-vision saliency compiler for V4 slide images.

M5 of the slide architecture derives image crop/focal metadata from real
image pixels. It intentionally stays local and deterministic: no LLM, no
remote vision API, no synthetic focal coordinates when bytes are unavailable.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Literal, Mapping
from urllib.parse import unquote, urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.storage.local_image_store import resolve_path as resolve_stored_image_path


IMAGE_SALIENCY_SCHEMA_VERSION = 1
IMAGE_SALIENCY_KIND = "barise.v4.image_saliency_spec"
IMAGE_SALIENCY_PROTOCOL = "barise.image-saliency.v1"

_SAMPLE_WIDTH = 160
_SAMPLE_HEIGHT = 90
_MIN_DETAIL_SCORE = 0.035


class StrictSaliencyModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


class FocalPointSpec(StrictSaliencyModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    source: Literal["pixel_saliency", "low_detail_center"] = "pixel_saliency"
    object_position: str = Field(min_length=3, max_length=32)


class SaliencyRegion(StrictSaliencyModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    w: float = Field(ge=0.0, le=1.0)
    h: float = Field(ge=0.0, le=1.0)
    score: float = Field(ge=0.0, le=1.0)
    area_ratio: float = Field(ge=0.0, le=1.0)
    kind: Literal["salient_region"] = "salient_region"


class SaliencyLayoutShift(StrictSaliencyModel):
    text_side: Literal["left", "right", "balanced"]
    visual_side: Literal["left", "right", "balanced"]
    reason: Literal[
        "focal_region_right",
        "focal_region_left",
        "focal_region_center",
        "low_confidence",
    ]
    confidence: float = Field(ge=0.0, le=1.0)


class ImageSaliencySpec(StrictSaliencyModel):
    schema_version: int = Field(default=IMAGE_SALIENCY_SCHEMA_VERSION, ge=1)
    kind: Literal["barise.v4.image_saliency_spec"] = IMAGE_SALIENCY_KIND
    protocol: Literal["barise.image-saliency.v1"] = IMAGE_SALIENCY_PROTOCOL
    source: Literal["pillow_pixel_saliency"] = "pillow_pixel_saliency"
    image_url: str = Field(min_length=1, max_length=2048)
    image_path_hint: str | None = Field(default=None, max_length=2048)
    width: int = Field(gt=0, le=20000)
    height: int = Field(gt=0, le=20000)
    focal_point: FocalPointSpec
    regions: list[SaliencyRegion] = Field(default_factory=list, max_length=8)
    analysis_strategy: Literal["edge_contrast_saturation_centroid"] = "edge_contrast_saturation_centroid"
    layout_shift: SaliencyLayoutShift
    object_position: str = Field(min_length=3, max_length=32)
    css_variables: dict[str, str] = Field(default_factory=dict)
    qa: dict[str, bool | int | float | str] = Field(default_factory=dict)
    fingerprint: str = Field(default="", max_length=40)

    @field_validator("css_variables")
    @classmethod
    def _css_variables_are_custom_properties(cls, value: dict[str, str]) -> dict[str, str]:
        for key, item in value.items():
            if not key.startswith("--"):
                raise ValueError("css variable keys must be custom properties")
            if any(ch in item for ch in "{};"):
                raise ValueError("css variable values must be declaration-safe")
        return value


def build_image_saliency_spec(
    *,
    image_url: str,
    slide: Any | None = None,
    image_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Return a strict saliency spec derived from decoded image pixels.

    ``None`` means the compiler could not resolve/decode real image bytes.
    Callers should then keep existing layout heuristics instead of fabricating
    a CV result.
    """

    resolved = _resolve_image_path(image_url=image_url, explicit_path=image_path)
    if resolved is None:
        return None

    try:
        from PIL import Image
    except Exception:
        return None

    try:
        with Image.open(resolved) as image:
            image = image.convert("RGB")
            width, height = image.size
            sample = image.resize((_SAMPLE_WIDTH, _SAMPLE_HEIGHT))
            pixels = list(sample.getdata())
    except Exception:
        return None

    if not pixels:
        return None

    scores = _saliency_scores(pixels, _SAMPLE_WIDTH, _SAMPLE_HEIGHT)
    region = _salient_region(scores, _SAMPLE_WIDTH, _SAMPLE_HEIGHT)
    focal = _focal_point(scores, region, _SAMPLE_WIDTH, _SAMPLE_HEIGHT)
    confidence = _confidence(scores, region)
    if confidence < _MIN_DETAIL_SCORE:
        focal = (0.5, 0.5)
        focal_source: Literal["pixel_saliency", "low_detail_center"] = "low_detail_center"
    else:
        focal_source = "pixel_saliency"
    object_position = _object_position(*focal)
    layout_shift = _layout_shift(focal[0], confidence)
    region_spec = _region_spec(region, confidence)

    spec = ImageSaliencySpec(
        image_url=str(image_url),
        image_path_hint=_path_hint(resolved),
        width=width,
        height=height,
        focal_point=FocalPointSpec(
            x=focal[0],
            y=focal[1],
            confidence=min(1.0, max(0.0, confidence)),
            source=focal_source,
            object_position=object_position,
        ),
        regions=[region_spec] if region_spec else [],
        layout_shift=layout_shift,
        object_position=object_position,
        css_variables=_css_variables(focal=focal, layout_shift=layout_shift),
        qa={
            "image_saliency_compiled": True,
            "real_pixels_analyzed": True,
            "low_detail_center_fallback": focal_source == "low_detail_center",
            "sample_width": _SAMPLE_WIDTH,
            "sample_height": _SAMPLE_HEIGHT,
        },
    )
    return _finalize(spec).to_dict()


def _resolve_image_path(*, image_url: str, explicit_path: str | Path | None) -> Path | None:
    if explicit_path is not None:
        candidate = Path(str(explicit_path)).expanduser()
        if candidate.is_file():
            return candidate

    text = str(image_url or "").strip()
    if not text:
        return None

    direct = Path(text).expanduser()
    if direct.is_file():
        return direct

    parsed = urlparse(text)
    if parsed.scheme == "file":
        path_text = unquote(parsed.path or "")
        if len(path_text) >= 4 and path_text[0] == "/" and path_text[2] == ":":
            path_text = path_text[1:]
        candidate = Path(path_text).expanduser()
        if candidate.is_file():
            return candidate

    route_path = parsed.path if parsed.scheme else text
    marker = "/api/v4/images/"
    fallback_marker = "/v4/images/"
    if marker in route_path or fallback_marker in route_path:
        suffix = (
            route_path.split(marker, 1)[1]
            if marker in route_path
            else route_path.split(fallback_marker, 1)[1]
        ).strip("/")
        parts = [unquote(part) for part in suffix.split("/") if part]
        if len(parts) >= 2 and parts[0] != "template-previews":
            project_id = parts[0]
            filename = parts[-1]
            return resolve_stored_image_path(project_id, filename)

    return None


def _saliency_scores(
    pixels: list[tuple[int, int, int]],
    width: int,
    height: int,
) -> list[float]:
    lums = [_lum(pixel) for pixel in pixels]
    mean_lum = sum(lums) / max(1, len(lums))
    scores: list[float] = []
    center_x = (width - 1) / 2
    center_y = (height - 1) / 2
    max_dist = math.sqrt(center_x * center_x + center_y * center_y) or 1.0

    for y in range(height):
        for x in range(width):
            idx = y * width + x
            lum = lums[idx]
            left = lums[y * width + max(0, x - 1)]
            right = lums[y * width + min(width - 1, x + 1)]
            up = lums[max(0, y - 1) * width + x]
            down = lums[min(height - 1, y + 1) * width + x]
            gradient = (abs(right - left) + abs(down - up)) / 510.0
            local_contrast = abs(lum - mean_lum) / 255.0
            saturation = _saturation(pixels[idx])
            center_prior = 1.0 - (math.sqrt((x - center_x) ** 2 + (y - center_y) ** 2) / max_dist)
            scores.append(
                0.42 * gradient
                + 0.30 * local_contrast
                + 0.18 * saturation
                + 0.10 * max(0.0, center_prior)
            )
    return scores


def _salient_region(
    scores: list[float],
    width: int,
    height: int,
) -> dict[str, float]:
    if not scores:
        return {"x": 0.5, "y": 0.5, "w": 0.0, "h": 0.0, "score": 0.0, "area_ratio": 0.0}

    sorted_scores = sorted(scores)
    threshold = sorted_scores[min(len(sorted_scores) - 1, int(len(sorted_scores) * 0.88))]
    salient = [
        (idx % width, idx // width, score)
        for idx, score in enumerate(scores)
        if score >= threshold and score > 0
    ]
    if not salient:
        return {"x": 0.5, "y": 0.5, "w": 0.0, "h": 0.0, "score": 0.0, "area_ratio": 0.0}

    xs = [item[0] for item in salient]
    ys = [item[1] for item in salient]
    total_score = sum(item[2] for item in salient)
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    return {
        "x": min_x / max(1, width - 1),
        "y": min_y / max(1, height - 1),
        "w": max(1, max_x - min_x + 1) / width,
        "h": max(1, max_y - min_y + 1) / height,
        "score": total_score / max(1, len(salient)),
        "area_ratio": len(salient) / max(1, width * height),
    }


def _focal_point(
    scores: list[float],
    region: Mapping[str, float],
    width: int,
    height: int,
) -> tuple[float, float]:
    total = sum(max(0.0, score) for score in scores)
    if total <= 0:
        return 0.5, 0.5

    weighted_x = 0.0
    weighted_y = 0.0
    for idx, score in enumerate(scores):
        weight = max(0.0, score)
        weighted_x += (idx % width) * weight
        weighted_y += (idx // width) * weight

    centroid_x = weighted_x / total / max(1, width - 1)
    centroid_y = weighted_y / total / max(1, height - 1)
    region_x = float(region.get("x", 0.5)) + float(region.get("w", 0.0)) / 2
    region_y = float(region.get("y", 0.5)) + float(region.get("h", 0.0)) / 2
    return (
        _clamp(0.70 * centroid_x + 0.30 * region_x),
        _clamp(0.70 * centroid_y + 0.30 * region_y),
    )


def _confidence(scores: list[float], region: Mapping[str, float]) -> float:
    if not scores:
        return 0.0
    mean = sum(scores) / len(scores)
    variance = sum((score - mean) ** 2 for score in scores) / len(scores)
    stddev = math.sqrt(variance)
    region_score = float(region.get("score", 0.0))
    area_ratio = float(region.get("area_ratio", 0.0))
    return _clamp((stddev * 2.4) + (region_score * 1.2) + min(0.18, area_ratio))


def _region_spec(region: Mapping[str, float], confidence: float) -> SaliencyRegion | None:
    if confidence < _MIN_DETAIL_SCORE:
        return None
    return SaliencyRegion(
        x=_clamp(float(region.get("x", 0.0))),
        y=_clamp(float(region.get("y", 0.0))),
        w=_clamp(float(region.get("w", 0.0))),
        h=_clamp(float(region.get("h", 0.0))),
        score=_clamp(float(region.get("score", 0.0))),
        area_ratio=_clamp(float(region.get("area_ratio", 0.0))),
    )


def _layout_shift(x: float, confidence: float) -> SaliencyLayoutShift:
    if confidence < _MIN_DETAIL_SCORE:
        return SaliencyLayoutShift(
            text_side="balanced",
            visual_side="balanced",
            reason="low_confidence",
            confidence=max(0.0, min(1.0, confidence)),
        )
    if x >= 0.60:
        return SaliencyLayoutShift(
            text_side="left",
            visual_side="right",
            reason="focal_region_right",
            confidence=confidence,
        )
    if x <= 0.40:
        return SaliencyLayoutShift(
            text_side="right",
            visual_side="left",
            reason="focal_region_left",
            confidence=confidence,
        )
    return SaliencyLayoutShift(
        text_side="balanced",
        visual_side="balanced",
        reason="focal_region_center",
        confidence=confidence,
    )


def _css_variables(
    *,
    focal: tuple[float, float],
    layout_shift: SaliencyLayoutShift,
) -> dict[str, str]:
    return {
        "--barise-saliency-active": "1",
        "--barise-saliency-focal-x": f"{focal[0]:.4f}",
        "--barise-saliency-focal-y": f"{focal[1]:.4f}",
        "--barise-saliency-object-position": _object_position(*focal),
        "--barise-saliency-text-side": layout_shift.text_side,
        "--barise-saliency-visual-side": layout_shift.visual_side,
    }


def _finalize(spec: ImageSaliencySpec) -> ImageSaliencySpec:
    data = spec.to_dict()
    data.pop("fingerprint", None)
    data["fingerprint"] = hashlib.sha1(
        json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:12]
    return ImageSaliencySpec.model_validate(data)


def _object_position(x: float, y: float) -> str:
    return f"{round(_clamp(x) * 100)}% {round(_clamp(y) * 100)}%"


def _path_hint(path: Path) -> str:
    name = path.name
    parent = path.parent.name
    return f"{parent}/{name}" if parent else name


def _lum(pixel: tuple[int, int, int]) -> float:
    r, g, b = pixel
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _saturation(pixel: tuple[int, int, int]) -> float:
    r, g, b = pixel
    high = max(r, g, b)
    low = min(r, g, b)
    if high <= 0:
        return 0.0
    return (high - low) / high


def _clamp(value: float) -> float:
    if not math.isfinite(value):
        return 0.5
    return min(1.0, max(0.0, float(value)))
