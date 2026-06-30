from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from app.services.v4.image_saliency import (
    IMAGE_SALIENCY_PROTOCOL,
    build_image_saliency_spec,
)
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.slide_compiler import compile_slide


def _salient_image(path: Path, *, side: str) -> Path:
    image = Image.new("RGB", (400, 225), (8, 11, 18))
    draw = ImageDraw.Draw(image)
    box = (280, 55, 380, 165) if side == "right" else (20, 55, 120, 165)
    draw.rectangle(box, fill=(246, 214, 65))
    draw.rectangle((box[0] + 20, box[1] + 20, box[2] - 20, box[3] - 20), fill=(240, 66, 88))
    image.save(path)
    return path


def test_pixel_saliency_detects_right_focal_region(tmp_path: Path) -> None:
    image_path = _salient_image(tmp_path / "right-focal.png", side="right")

    spec = build_image_saliency_spec(image_url=str(image_path))

    assert spec is not None
    assert spec["protocol"] == IMAGE_SALIENCY_PROTOCOL
    assert spec["qa"]["real_pixels_analyzed"] is True
    assert spec["focal_point"]["source"] == "pixel_saliency"
    assert spec["focal_point"]["x"] >= 0.60
    assert spec["layout_shift"]["text_side"] == "left"
    assert spec["layout_shift"]["visual_side"] == "right"
    assert spec["object_position"].endswith("%")
    assert spec["css_variables"]["--barise-saliency-active"] == "1"


def test_pixel_saliency_detects_left_focal_region(tmp_path: Path) -> None:
    image_path = _salient_image(tmp_path / "left-focal.png", side="left")

    spec = build_image_saliency_spec(image_url=str(image_path))

    assert spec is not None
    assert spec["focal_point"]["x"] <= 0.40
    assert spec["layout_shift"]["text_side"] == "right"
    assert spec["layout_shift"]["visual_side"] == "left"


def test_compiler_emits_image_saliency_into_props_and_artifacts(tmp_path: Path) -> None:
    image_path = _salient_image(tmp_path / "compile-right-focal.png", side="right")
    slide = GeneratedSlide(
        index=1,
        intent="solution",
        layout="image-right",
        headline="Saliency-aware crop",
        subheadline="The photo focal point controls the image crop.",
        body="Real pixel analysis should move text away from the focal region.",
        image_url=str(image_path),
        image_position="foreground",
    )

    compiled = compile_slide(
        slide=slide,
        image_url=str(image_path),
        deck_title="M5 Saliency Test",
    )
    spec = compiled["image_saliency_spec"]
    kit = compiled["artifacts"]["kit_jsx"]
    props = kit["props_json"]
    layout_params = props["layoutParams"]

    assert spec["protocol"] == IMAGE_SALIENCY_PROTOCOL
    assert props["imageSaliency"]["fingerprint"] == spec["fingerprint"]
    assert props["image_focal_position"] == spec["object_position"]
    assert layout_params["image_saliency"]["fingerprint"] == spec["fingerprint"]
    assert layout_params["saliency_text_side"] == "left"
    assert kit["image_saliency_spec"]["fingerprint"] == spec["fingerprint"]
    assert compiled["artifacts"]["engine"]["image_saliency_spec"]["fingerprint"] == spec["fingerprint"]
    assert compiled["render_qa"]["image_saliency_fingerprint"] == spec["fingerprint"]
