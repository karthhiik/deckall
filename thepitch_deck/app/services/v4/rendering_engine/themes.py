"""Theme definitions for the premium renderer.

Provides the Theme dataclass and resolve_theme() which converts
design_tokens into the shape consumed by llm_designer.py and
premium_renderer.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional


@dataclass
class ThemeColors:
    primary: str = "#3b82f6"
    secondary: str = "#8b5cf6"
    accent: str = "#f59e0b"
    background: str = "#0b1120"
    surface: str = "#1e293b"
    text_primary: str = "#f8fafc"
    text_secondary: str = "rgba(255,255,255,.6)"
    text_muted: str = "rgba(255,255,255,.35)"
    border: str = "rgba(255,255,255,.08)"
    gradient_start: str = "#0f172a"
    gradient_end: str = "#1e1b4b"
    success: str = "#10b981"
    warning: str = "#f59e0b"
    danger: str = "#ef4444"


@dataclass
class ThemeTypography:
    font_heading: str = "'Inter', system-ui, sans-serif"
    font_body: str = "'Inter', system-ui, sans-serif"
    font_display: str = "'Instrument Serif', Georgia, serif"
    font_mono: str = "'JetBrains Mono', monospace"


@dataclass
class Theme:
    colors: ThemeColors = field(default_factory=ThemeColors)
    typography: ThemeTypography = field(default_factory=ThemeTypography)
    density: str = "comfortable"
    motion: str = "editorial"


def resolve_theme(
    design_tokens: Optional[Mapping[str, Any]] = None,
    theme_override: Optional[str] = None,
) -> Theme:
    """Convert design_tokens dict into a Theme instance.
    
    Falls back to sensible dark defaults if tokens are missing.
    """
    tokens = design_tokens if isinstance(design_tokens, Mapping) else {}
    palette = tokens.get("palette") or {}
    fonts = tokens.get("fonts") or {}

    colors = ThemeColors(
        primary=str(palette.get("primary") or "#3b82f6"),
        secondary=str(palette.get("secondary") or "#8b5cf6"),
        accent=str(palette.get("accent") or "#38bdf8"),
        background=str(palette.get("background") or "#0b1120"),
        surface=str(palette.get("surface") or "#1e293b"),
        text_primary=str(palette.get("text_primary") or "#f8fafc"),
        text_secondary=str(palette.get("text_secondary") or "rgba(255,255,255,.6)"),
        text_muted=str(palette.get("text_muted") or "rgba(255,255,255,.35)"),
        border=str(palette.get("border") or "rgba(255,255,255,.08)"),
        gradient_start=str(palette.get("gradient_start") or palette.get("background") or "#0f172a"),
        gradient_end=str(palette.get("gradient_end") or palette.get("surface") or "#1e1b4b"),
        success=str(palette.get("success") or "#10b981"),
        warning=str(palette.get("warning") or "#f59e0b"),
        danger=str(palette.get("danger") or "#ef4444"),
    )

    typography = ThemeTypography(
        font_heading=f"'{fonts.get('heading', 'Inter')}', system-ui, sans-serif",
        font_body=f"'{fonts.get('body', 'Inter')}', system-ui, sans-serif",
        font_display=f"'{fonts.get('display', 'Instrument Serif')}', Georgia, serif",
        font_mono=str(fonts.get("mono") or "'JetBrains Mono', monospace"),
    )

    return Theme(
        colors=colors,
        typography=typography,
        density=str(tokens.get("density") or "comfortable"),
        motion=str(tokens.get("visual_direction") or "editorial"),
    )
