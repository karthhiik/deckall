"""Typography engine — the single source of truth for investor-grade font pairing.

Direction → (heading_font, body_font, heading_weight). Mirrors the proven pairings
in tests/typography_lab.html. Previously this logic lived only inside
``premium_renderer._DIRECTION_FONTS`` (the HTML export path), so the React
renderer never received it and rendered every deck in Inter. This module makes
the pairing reusable by the compiler (which emits it into ``layout_params`` for
the frontend) AND any renderer.

Mono (JetBrains Mono) is always available for numerals. No youthful/display faces
(Clash Display, Syne, …) — those read as marketing-template, not boardroom.
"""

from __future__ import annotations

# direction → (heading font, body font, heading weight)
DIRECTION_FONTS: dict[str, tuple[str, str, int]] = {
    "minimal_dark":       ("Plus Jakarta Sans", "Inter", 800),
    "swiss_editorial":    ("Plus Jakarta Sans", "Inter", 700),
    "light_professional": ("Plus Jakarta Sans", "Inter", 700),
    "obsidian_tech":      ("Space Grotesk", "Inter", 700),
    "neon_futurism":      ("Space Grotesk", "Inter", 700),
    "bold_contrast":      ("Space Grotesk", "Inter", 800),
    "cinematic_dark":     ("Space Grotesk", "Inter", 800),
    "midnight_navy":      ("Source Serif 4", "Inter", 700),
    "luxury_gold":        ("Fraunces", "Inter", 700),
    "warm_narrative":     ("Fraunces", "Inter", 600),
    "earth_organic":      ("Fraunces", "Inter", 600),
    "sage_calm":          ("Manrope", "Inter", 700),
    "coral_energy":       ("Manrope", "Inter", 700),
    "berry_creative":     ("Manrope", "Inter", 700),
    "pastel_soft":        ("Manrope", "Inter", 700),
}
DEFAULT_FONTS: tuple[str, str, int] = ("Plus Jakarta Sans", "Inter", 700)

# palette name → visual direction (so a deck with only a palette name still pairs)
PALETTE_DIRECTION: dict[str, str] = {
    "deep_ocean": "midnight_navy", "sapphire_trust": "swiss_editorial", "navy_ember": "midnight_navy",
    "deep_teal": "sage_calm", "deep_lagoon": "midnight_navy",
    "neural_purple": "neon_futurism", "indigo_void": "obsidian_tech", "electric_cyan": "obsidian_tech",
    "quantum_pink": "neon_futurism", "midnight_sky": "minimal_dark", "blueprint": "obsidian_tech",
    "obsidian_fire": "bold_contrast",
    "volcanic_ember": "bold_contrast", "crimson_bold": "bold_contrast", "gold_rush": "luxury_gold",
    "amber_glow": "warm_narrative", "dark_coral": "coral_energy",
    "forest_depth": "earth_organic", "living_green": "earth_organic", "arctic_mint": "sage_calm",
    "slate_authority": "swiss_editorial", "warm_stone": "warm_narrative", "monochrome_pure": "minimal_dark",
    "neon_rose": "coral_energy", "violet_dream": "berry_creative", "fresh_mint": "pastel_soft",
    "dusk_bloom": "coral_energy", "acid_lime": "bold_contrast",
    "royal_magenta": "luxury_gold", "burnished_gold": "luxury_gold",
}

# texture_style → direction fallback (when palette name is unknown)
STYLE_DIRECTION_FALLBACK: dict[str, str] = {
    "organic": "earth_organic", "flowing": "sage_calm",
    "geometric": "obsidian_tech", "minimal": "swiss_editorial",
}

# Google Fonts CSS2 family slugs for the heading faces this engine emits.
FONT_SLUGS: dict[str, str] = {
    "Plus Jakarta Sans": "Plus+Jakarta+Sans:wght@500;600;700;800",
    "Space Grotesk": "Space+Grotesk:wght@400;500;600;700",
    "Source Serif 4": "Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700",
    "Fraunces": "Fraunces:opsz,wght@9..144,400;9..144,500;9..144,600;9..144,700",
    "Manrope": "Manrope:wght@400;500;600;700;800",
    "Inter": "Inter:wght@300;400;500;600;700;800",
}


def fonts_for_direction(direction: str | None) -> tuple[str, str, int]:
    """(heading, body, weight) for a visual direction; safe default otherwise."""
    return DIRECTION_FONTS.get((direction or "").strip(), DEFAULT_FONTS)


def palette_direction(palette_name: str | None, texture_style: str | None = None) -> str:
    """Map a palette name (then texture style) to a visual direction."""
    name = (palette_name or "").strip()
    if name in PALETTE_DIRECTION:
        return PALETTE_DIRECTION[name]
    return STYLE_DIRECTION_FALLBACK.get((texture_style or "").strip(), "minimal_dark")


def fonts_for_palette(palette_name: str | None, texture_style: str | None = None) -> tuple[str, str, int]:
    """(heading, body, weight) derived from a palette name / texture style."""
    return fonts_for_direction(palette_direction(palette_name, texture_style))


def google_fonts_href(*fonts: str) -> str:
    """Build a single Google Fonts CSS2 href for the given families (+ mono)."""
    families = []
    seen: set[str] = set()
    for f in (*fonts, "Inter"):
        slug = FONT_SLUGS.get(f)
        if slug and slug not in seen:
            families.append(slug)
            seen.add(slug)
    families.append("JetBrains+Mono:wght@400;500;700")
    query = "&".join(f"family={s}" for s in families)
    return f"https://fonts.googleapis.com/css2?{query}&display=swap"


__all__ = [
    "DIRECTION_FONTS", "DEFAULT_FONTS", "PALETTE_DIRECTION", "STYLE_DIRECTION_FALLBACK",
    "FONT_SLUGS", "fonts_for_direction", "palette_direction", "fonts_for_palette",
    "google_fonts_href",
]
