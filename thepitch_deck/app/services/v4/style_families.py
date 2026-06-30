"""Emotional style families for V4 design resolution.

The data in this module is local, deterministic design metadata. It does not
copy external presentation frameworks; it translates the plan's references
into an internal style contract that the design director, compiler, and Studio
runtime can safely consume.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping


def _family(
    *,
    use_case: str,
    palette: str,
    fonts: tuple[str, str],
    density: str,
    motion: str,
    colors: dict[str, str],
    default_background_style: str,
    background_layers: list[dict[str, Any]],
    grid_gap_px: int,
    texture: str = "subtle",
    adapter_refs: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "use_case": use_case,
        "palette": palette,
        "fonts": fonts,
        "density": density,
        "motion": motion,
        "colors": colors,
        "typography": {
            "heading_font": fonts[0],
            "body_font": fonts[1],
            "letter_spacing_heading": "0",
            "letter_spacing_body": "0",
        },
        "default_background_style": default_background_style,
        "background_layers": background_layers,
        "default_grid_gap": grid_gap_px,
        "texture": texture,
        "adapter_refs": adapter_refs or [],
    }


STYLE_FAMILIES: dict[str, dict[str, Any]] = {
    "minimal_saas": _family(
        use_case="B2B decks",
        palette="cool_neutrals_with_blue_accent",
        fonts=("Inter", "Inter"),
        density="comfortable",
        motion="subtle",
        colors={
            "background": "#f8fafc",
            "surface": "#ffffff",
            "surface_alt": "#eef4ff",
            "primary": "#0f172a",
            "accent": "#2563eb",
            "text_primary": "#111827",
            "text_secondary": "#475569",
            "border": "#dbe4f0",
        },
        default_background_style="editorial-clean",
        background_layers=[
            {"type": "solid", "color": "#f8fafc"},
            {"type": "soft-grid", "color": "#2563eb", "opacity": 0.05, "size": 56},
        ],
        grid_gap_px=28,
        adapter_refs=["open-design:design-system", "slide-design:style-selection"],
    ),
    "bold_startup": _family(
        use_case="fundraising",
        palette="high_contrast_black_white_accent",
        fonts=("Space Grotesk", "Inter"),
        density="spacious",
        motion="dramatic",
        colors={
            "background": "#07090e",
            "surface": "#111827",
            "surface_alt": "#192033",
            "primary": "#ffffff",
            "accent": "#38bdf8",
            "text_primary": "#f8fafc",
            "text_secondary": "#cbd5e1",
            "border": "#263244",
        },
        default_background_style="mesh-gradient",
        background_layers=[
            {"type": "solid", "color": "#07090e"},
            {"type": "radial-mesh", "color": "#38bdf8", "x": 0.12, "y": 0.18, "opacity": 0.38},
            {"type": "radial-mesh", "color": "#7c3aed", "x": 0.86, "y": 0.82, "opacity": 0.26},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.18},
            {"type": "noise", "opacity": 0.045},
        ],
        grid_gap_px=24,
        adapter_refs=["open-design:hyperframes", "taste-skill:anti-generic"],
    ),
    "enterprise_consulting": _family(
        use_case="sales / strategy",
        palette="deep_navy_with_gold",
        fonts=("Source Serif 4", "Inter"),
        density="compact",
        motion="minimal",
        colors={
            "background": "#09111f",
            "surface": "#111827",
            "surface_alt": "#182338",
            "primary": "#f8fafc",
            "accent": "#d6ad60",
            "text_primary": "#f8fafc",
            "text_secondary": "#cbd5e1",
            "border": "#2d3748",
        },
        default_background_style="luxury-metallic",
        background_layers=[
            {"type": "solid", "color": "#09111f"},
            {"type": "linear-sheen", "color": "#d6ad60", "angle": 126, "opacity": 0.14},
            {"type": "hairline-grid", "color": "#d6ad60", "opacity": 0.05, "size": 72},
        ],
        grid_gap_px=30,
        texture="matte",
        adapter_refs=["webslides:editorial-blocks"],
    ),
    "luxury_minimal": _family(
        use_case="premium brands",
        palette="warm_neutral_with_black",
        fonts=("Playfair Display", "Source Sans 3"),
        density="spacious",
        motion="elegant",
        colors={
            "background": "#fcfbf9",
            "surface": "#ffffff",
            "surface_alt": "#f3efe8",
            "primary": "#18181b",
            "accent": "#a16207",
            "text_primary": "#171717",
            "text_secondary": "#57534e",
            "border": "#e5ded4",
        },
        default_background_style="editorial-clean",
        background_layers=[
            {"type": "solid", "color": "#fcfbf9"},
            {"type": "paper-grain", "opacity": 0.045},
            {"type": "edge-vignette", "color": "#a16207", "opacity": 0.08},
        ],
        grid_gap_px=36,
        texture="paper",
        adapter_refs=["slide-design:mixed-backgrounds", "taste-skill:restraint"],
    ),
    "ai_futuristic": _family(
        use_case="AI products",
        palette="dark_high_contrast_with_cyan",
        fonts=("Plus Jakarta Sans", "IBM Plex Sans"),
        density="comfortable",
        motion="kinetic",
        colors={
            "background": "#020617",
            "surface": "#070e21",
            "surface_alt": "#111827",
            "primary": "#f8fafc",
            "accent": "#22d3ee",
            "text_primary": "#f8fafc",
            "text_secondary": "#cbd5e1",
            "border": "#263244",
        },
        default_background_style="cyber-grid",
        background_layers=[
            {"type": "solid", "color": "#020617"},
            {"type": "cyber-grid", "color": "#22d3ee", "opacity": 0.085, "size": 44},
            {"type": "radial-mesh", "color": "#7c3aed", "x": 0.74, "y": 0.18, "opacity": 0.26},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.18},
            {"type": "noise", "opacity": 0.04},
        ],
        grid_gap_px=24,
        adapter_refs=["motion-canvas:kinetic-scene", "slidev:developer-visuals"],
    ),
    "playful_product": _family(
        use_case="consumer apps",
        palette="bright_multicolor",
        fonts=("DM Sans", "DM Sans"),
        density="comfortable",
        motion="bouncy",
        colors={
            "background": "#fff7ed",
            "surface": "#ffffff",
            "surface_alt": "#ffedd5",
            "primary": "#111827",
            "accent": "#f97316",
            "text_primary": "#111827",
            "text_secondary": "#6b4f2a",
            "border": "#fed7aa",
        },
        default_background_style="organic-blobs",
        background_layers=[
            {"type": "solid", "color": "#fff7ed"},
            {"type": "radial-mesh", "color": "#f97316", "x": 0.12, "y": 0.24, "opacity": 0.18},
            {"type": "radial-mesh", "color": "#22c55e", "x": 0.84, "y": 0.76, "opacity": 0.13},
        ],
        grid_gap_px=28,
        adapter_refs=["open-design:artifact-personality"],
    ),
    "data_heavy": _family(
        use_case="market reports",
        palette="cool_grayscale_with_teal",
        fonts=("IBM Plex Sans", "IBM Plex Mono"),
        density="compact",
        motion="minimal",
        colors={
            "background": "#f7faf9",
            "surface": "#ffffff",
            "surface_alt": "#e8f4f3",
            "primary": "#0f172a",
            "accent": "#0f766e",
            "text_primary": "#0f172a",
            "text_secondary": "#475569",
            "border": "#cbd5e1",
        },
        default_background_style="data-paper",
        background_layers=[
            {"type": "solid", "color": "#f7faf9"},
            {"type": "axis-grid", "color": "#0f766e", "opacity": 0.06, "size": 64},
        ],
        grid_gap_px=20,
        adapter_refs=["figmirror:data-viz-style"],
    ),
    "founder_story": _family(
        use_case="early-stage pitch",
        palette="warm_earth_tones",
        fonts=("Lora", "Inter"),
        density="spacious",
        motion="narrative",
        colors={
            "background": "#fbf6ef",
            "surface": "#ffffff",
            "surface_alt": "#f1e7db",
            "primary": "#1c1917",
            "accent": "#b45309",
            "text_primary": "#1c1917",
            "text_secondary": "#57534e",
            "border": "#e7d9c7",
        },
        default_background_style="editorial-clean",
        background_layers=[
            {"type": "solid", "color": "#fbf6ef"},
            {"type": "paper-grain", "opacity": 0.04},
            {"type": "edge-vignette", "color": "#b45309", "opacity": 0.07},
        ],
        grid_gap_px=34,
        adapter_refs=["slide-design:story-structure"],
    ),
    "chronicle_dark": _family(
        use_case="premium pitch decks",
        palette="obsidian_cyan",
        fonts=("Outfit", "Inter"),
        density="comfortable",
        motion="editorial-reveal",
        colors={
            "background": "#07090e",
            "surface": "#0d111a",
            "surface_alt": "#161c2c",
            "primary": "#ffffff",
            "accent": "#38bdf8",
            "text_primary": "#f8fafc",
            "text_secondary": "#94a3b8",
            "border": "#1e293b",
        },
        default_background_style="mesh-gradient",
        background_layers=[
            {"type": "solid", "color": "#07090e"},
            {"type": "radial-mesh", "color": "#38bdf8", "x": 0.1, "y": 0.2, "opacity": 0.42},
            {"type": "radial-mesh", "color": "#1d4ed8", "x": 0.8, "y": 0.8, "opacity": 0.28},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.2},
            {"type": "hairline-grid", "color": "#38bdf8", "opacity": 0.065, "size": 80},
            {"type": "noise", "opacity": 0.045},
        ],
        grid_gap_px=24,
        adapter_refs=["open-design:deck-export", "taste-skill:anti-repetition"],
    ),
    "editorial_light": _family(
        use_case="thought leadership",
        palette="paper_charcoal_amber",
        fonts=("Playfair Display", "Plus Jakarta Sans"),
        density="spacious",
        motion="editorial",
        colors={
            "background": "#faf9f6",
            "surface": "#ffffff",
            "surface_alt": "#f5f4f0",
            "primary": "#111111",
            "accent": "#d97706",
            "text_primary": "#171717",
            "text_secondary": "#737373",
            "border": "#e5e5e5",
        },
        default_background_style="editorial-clean",
        background_layers=[
            {"type": "solid", "color": "#faf9f6"},
            {"type": "paper-grain", "opacity": 0.04},
            {"type": "edge-vignette", "color": "#d97706", "opacity": 0.06},
        ],
        grid_gap_px=32,
        adapter_refs=["webslides:longform-editorial", "slide-design:density-limits"],
    ),
    "cyberpunk_neon": _family(
        use_case="high-energy product demos",
        palette="carbon_pink_cyan",
        fonts=("Space Grotesk", "IBM Plex Sans"),
        density="compact",
        motion="kinetic",
        colors={
            "background": "#030712",
            "surface": "#0b1220",
            "surface_alt": "#111827",
            "primary": "#f8fafc",
            "accent": "#22d3ee",
            "secondary_accent": "#f472b6",
            "text_primary": "#f8fafc",
            "text_secondary": "#cbd5e1",
            "border": "#334155",
        },
        default_background_style="cyber-grid",
        background_layers=[
            {"type": "solid", "color": "#030712"},
            {"type": "cyber-grid", "color": "#22d3ee", "opacity": 0.085, "size": 40},
            {"type": "radial-mesh", "color": "#f472b6", "x": 0.16, "y": 0.82, "opacity": 0.28},
            {"type": "linear-sheen", "color": "#22d3ee", "angle": 135, "opacity": 0.08},
        ],
        grid_gap_px=22,
        adapter_refs=["motion-canvas:vector-animation", "slidev:interactive-components"],
    ),
    "luxury_slate": _family(
        use_case="executive fundraising",
        palette="graphite_gold",
        fonts=("Cormorant Garamond", "Inter"),
        density="spacious",
        motion="elegant",
        colors={
            "background": "#1a1a1c",
            "surface": "#232326",
            "surface_alt": "#2d2d31",
            "primary": "#f7f3e8",
            "accent": "#d6ad60",
            "text_primary": "#f7f3e8",
            "text_secondary": "#c8c0ad",
            "border": "#3b3528",
        },
        default_background_style="luxury-metallic",
        background_layers=[
            {"type": "solid", "color": "#1a1a1c"},
            {"type": "linear-sheen", "color": "#d6ad60", "angle": 118, "opacity": 0.14},
            {"type": "noise", "opacity": 0.04},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.2},
        ],
        grid_gap_px=34,
        adapter_refs=["taste-skill:premium-restraint"],
    ),
}


def select_style_family(*, purpose: str, industry: str | None = None, requested: str | None = None, background_color: str | None = None) -> dict[str, Any]:
    if requested and requested in STYLE_FAMILIES:
        return {"id": requested, **deepcopy(STYLE_FAMILIES[requested])}
    key = (purpose or "").lower()
    industry_key = (industry or "").lower()

    # If explicit dark background provided, prefer dark families
    is_dark_brand = False
    if background_color and background_color.startswith("#"):
        hex_clean = background_color.lstrip("#")
        if len(hex_clean) >= 6:
            r, g, b = int(hex_clean[0:2], 16), int(hex_clean[2:4], 16), int(hex_clean[4:6], 16)
            luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
            is_dark_brand = luminance < 0.2

    if "sales" in key or "enterprise" in key:
        family = "enterprise_consulting"
    elif "report" in key or "market" in key or "financial" in key:
        family = "data_heavy"
    elif "consumer" in industry_key or "education" in industry_key:
        family = "playful_product"
    elif "ai" in industry_key or "tech" in industry_key:
        family = "ai_futuristic"
    elif "story" in key:
        family = "founder_story"
    elif is_dark_brand:
        # Brand explicitly chose dark background — honor it
        family = "bold_startup"
    else:
        family = "bold_startup" if "pitch" in key or "investor" in key or "series" in key or "seed" in key or "fundrais" in key else "minimal_saas"
    return {"id": family, **deepcopy(STYLE_FAMILIES[family])}


def style_family_from_tokens(design_tokens: Mapping[str, Any] | None) -> dict[str, Any]:
    """Resolve the active style family from design tokens.

    Keeps backwards compatibility with earlier token shapes where
    ``style_family`` was either a string or a small dict with only ``id`` and
    a few descriptive values.
    """
    tokens = design_tokens if isinstance(design_tokens, Mapping) else {}
    raw = tokens.get("style_family")
    requested: str | None = None
    if isinstance(raw, str):
        requested = raw
    elif isinstance(raw, Mapping):
        requested = str(raw.get("id") or raw.get("name") or "").strip() or None
    family = select_style_family(
        purpose=str(tokens.get("purpose") or tokens.get("deck_purpose") or ""),
        industry=str(tokens.get("industry") or ""),
        requested=requested if requested in STYLE_FAMILIES else None,
        background_color=str((tokens.get("palette") or {}).get("background") or ""),
    )
    if isinstance(raw, Mapping):
        merged = deepcopy(family)
        merged.update({str(k): deepcopy(v) for k, v in raw.items()})
        colors = deepcopy(family.get("colors") or {})
        colors.update(raw.get("colors") if isinstance(raw.get("colors"), Mapping) else {})
        if colors:
            merged["colors"] = colors
        if not merged.get("background_layers"):
            merged["background_layers"] = deepcopy(family.get("background_layers") or [])
        return merged
    return family


def style_family_palette(style_family: Mapping[str, Any] | None) -> dict[str, str]:
    colors = style_family.get("colors") if isinstance(style_family, Mapping) else None
    if not isinstance(colors, Mapping):
        return {}
    return {str(k): str(v) for k, v in colors.items() if isinstance(v, str) and v.strip()}


def style_family_background_layers(style_family: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    raw = style_family.get("background_layers") if isinstance(style_family, Mapping) else None
    if not isinstance(raw, list):
        return []
    return [dict(layer) for layer in raw if isinstance(layer, Mapping)]
