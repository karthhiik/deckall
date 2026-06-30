"""Per-slide background variation (deep design polish).

Verifies that compile_slides now derives a themed, intent-aware background for
each slide from the deck palette + creative direction, instead of leaving every
slide on the single default deck background. Editor overrides still win.
"""

from __future__ import annotations

from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.slide_compiler import compile_slides, _derive_slide_background


_TOKENS = {
    "palette": {
        "primary": "#0043CE",
        "secondary": "#1E40AF",
        "accent": "#7C3AED",
        "background": "#0B0D12",
        "surface": "#141821",
        "surface_alt": "#1C2230",
        "gradient_start": "#0043CE",
        "gradient_end": "#7C3AED",
        "text_primary": "#F8FAFC",
    },
}


def _bg(compiled: dict) -> tuple:
    return compiled.get("background_color"), compiled.get("background_gradient")


def test_brand_hero_intent_gets_gradient() -> None:
    # Opener/title → brand-hero style → gradient background.
    slide = GeneratedSlide(index=0, intent="title", headline="Acme")
    compiled = compile_slides(slides=[slide], deck_title="Deck", design_tokens=_TOKENS)
    color, gradient = _bg(compiled[0])
    assert gradient and "linear-gradient" in gradient


def test_data_slide_gets_flat_surface() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="market",
        headline="TAM $5B",
        stat_blocks=[{"value": "$5B", "label": "TAM"}],
    )
    compiled = compile_slides(slides=[slide], deck_title="Deck", design_tokens=_TOKENS)
    color, gradient = _bg(compiled[0])
    # Data surfaces are flat (no gradient) for chart/stat legibility.
    assert color is not None
    assert gradient is None


def test_editor_override_is_respected() -> None:
    slide = GeneratedSlide(index=2, intent="title", headline="Acme")
    slide.background_color = "#FF00FF"
    compiled = compile_slides(slides=[slide], deck_title="Deck", design_tokens=_TOKENS)
    color, _ = _bg(compiled[0])
    assert color == "#FF00FF"


def test_no_design_tokens_leaves_background_null() -> None:
    # Older decks without design tokens keep the frontend default fallback.
    slide = GeneratedSlide(index=0, intent="title", headline="Acme")
    compiled = compile_slides(slides=[slide], deck_title="Deck")
    color, gradient = _bg(compiled[0])
    assert color is None and gradient is None


def test_backgrounds_vary_across_a_deck() -> None:
    slides = [
        GeneratedSlide(index=0, intent="title", headline="Acme"),
        GeneratedSlide(index=1, intent="market", headline="TAM",
                       stat_blocks=[{"value": "$5B", "label": "TAM"}]),
        GeneratedSlide(index=2, intent="problem", headline="The problem today"),
        GeneratedSlide(index=3, intent="solution", headline="Our approach"),
    ]
    compiled = compile_slides(slides=slides, deck_title="Deck", design_tokens=_TOKENS)
    signatures = {
        (c.get("background_color"), c.get("background_gradient")) for c in compiled
    }
    # At least two distinct background treatments across the deck.
    assert len(signatures) >= 2


def test_derive_helper_handles_missing_palette() -> None:
    assert _derive_slide_background(
        design_tokens={}, creative_direction=None, has_image=False
    ) == (None, None)
