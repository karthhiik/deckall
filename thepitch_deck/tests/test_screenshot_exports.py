"""Export conversion fidelity: PDF / PPTX / DOCX are all assembled from the SAME
rendered-slide screenshots, so every format is pixel-faithful to the deck the
user saved/reviewed in Studio. These tests verify each builder turns real PNG
bytes into a valid, non-empty file of the right type and never silently drops a
page.
"""

from __future__ import annotations

import io
import zipfile

from PIL import Image

from app.services.v4.screenshot_exports import (
    build_docx_from_screenshots,
    build_pdf_from_screenshots,
    build_pptx_from_screenshots,
)


def _png(color: str = "#123456", size: tuple[int, int] = (1920, 1080)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=color).save(buf, format="PNG")
    return buf.getvalue()


def _pages(n: int) -> list[bytes]:
    palette = ["#0b1020", "#123456", "#3c5218", "#7a1f1f", "#1f5f7a"]
    return [_png(palette[i % len(palette)]) for i in range(n)]


def test_pdf_has_one_page_per_slide() -> None:
    pdf = build_pdf_from_screenshots(_pages(3), "Deck")
    assert pdf.startswith(b"%PDF")
    # Pillow writes one PDF page per image; count the /Type /Page objects.
    assert pdf.count(b"/Page") >= 3


def test_pptx_has_one_slide_per_screenshot() -> None:
    pptx = build_pptx_from_screenshots(_pages(4), "Deck")
    assert pptx, "pptx bytes must not be empty"
    # A .pptx is a zip; each slide is ppt/slides/slideN.xml and each image is a
    # ppt/media/* part. Verify slide + media counts match the input.
    with zipfile.ZipFile(io.BytesIO(pptx)) as zf:
        names = zf.namelist()
    slides = [n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml")]
    media = [n for n in names if n.startswith("ppt/media/")]
    assert len(slides) == 4
    assert len(media) == 4  # one full-bleed image per slide


def test_docx_embeds_every_slide_image() -> None:
    docx = build_docx_from_screenshots(_pages(2), "Deck")
    assert docx, "docx bytes must not be empty"
    with zipfile.ZipFile(io.BytesIO(docx)) as zf:
        names = zf.namelist()
    media = [n for n in names if n.startswith("word/media/")]
    assert len(media) == 2


def test_builders_reject_empty_input() -> None:
    for builder in (
        build_pdf_from_screenshots,
        build_pptx_from_screenshots,
        build_docx_from_screenshots,
    ):
        try:
            builder([], "Deck")
        except ValueError:
            continue
        raise AssertionError(f"{builder.__name__} must reject empty page list")
