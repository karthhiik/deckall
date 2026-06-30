"""
Modern editorial layout set (2026) — asymmetric, type-led arrangements.

The existing `slide_composition` slots are symmetric/centered ("headline top,
content below") — the dated 2010s signature. This module encodes the 2026
editorial language researched from current pitch-deck design:

  • off-center anchoring (left-third / bottom-left), not centered templates
  • type-as-hero (oversized headline/number is the design)
  • asymmetric negative space used compositionally (60–70% empty)
  • varied block weights (one dominant element + smaller supports), not equal cards
  • one bold accent, dark-mode friendly

Each layout is a list of slot dicts in the SAME shape as
`slide_composition.ContentSlot.to_dict()` (id, x_pct, y_pct, width_pct,
height_pct, font_level, max_lines, alignment, visual_priority) so any renderer
that consumes composition slots can consume these unchanged. Deterministic data,
no LLM.
"""
from __future__ import annotations

from typing import Any


def _slot(id: str, x: float, y: float, w: float, h: float, font: str = "body",
          lines: int = 3, align: str = "left", prio: int = 5) -> dict[str, Any]:
    return {"id": id, "x_pct": x, "y_pct": y, "width_pct": w, "height_pct": h,
            "font_level": font, "max_lines": lines, "alignment": align,
            "visual_priority": prio, "semantic_role": id}


# name → ordered slot list. Coordinates are % of the 16:9 canvas.
MODERN_LAYOUTS: dict[str, list[dict[str, Any]]] = {
    # COVER — headline anchored low-left, huge, vast empty upper-right.
    "cover-left-anchor": [
        _slot("headline", 6, 50, 60, 30, "display", 3, "left", 10),
        _slot("subheadline", 6, 83, 46, 10, "h3", 2, "left", 6),
    ],
    # TRACTION/MARKET — one hero number at billboard scale, off-center left;
    # tiny kicker above, supporting metrics on a baseline strip.
    "stat-billboard": [
        _slot("headline", 6, 11, 50, 9, "h3", 1, "left", 6),
        _slot("stats", 6, 24, 64, 46, "display", 1, "left", 10),
        _slot("subheadline", 6, 76, 52, 10, "body", 2, "left", 4),
    ],
    # PROBLEM — one oversized statement, upper-left; pain metric floats bottom-right.
    "editorial-statement": [
        _slot("headline", 6, 18, 64, 26, "h1", 3, "left", 10),
        _slot("body", 6, 48, 48, 20, "body", 4, "left", 6),
        _slot("stats", 70, 68, 24, 22, "display", 1, "right", 7),
    ],
    # SOLUTION/FEATURES — asymmetric bento: headline left, varied-weight cards lower.
    "bento-asymmetric": [
        _slot("headline", 6, 9, 58, 16, "h2", 2, "left", 9),
        _slot("cards", 6, 30, 88, 58, "body", 4, "left", 7),
    ],
    # CHART/DATA — 60/40 split, thesis left, chart bleeds toward the right edge.
    "split-60-40-bleed": [
        _slot("headline", 6, 12, 38, 18, "h2", 3, "left", 9),
        _slot("body", 6, 34, 34, 46, "body", 5, "left", 5),
        _slot("chart", 44, 14, 54, 74, "body", 1, "center", 8),
    ],
    # QUOTE — oversized type fills the slide, attribution small.
    "full-bleed-type": [
        _slot("headline", 6, 30, 78, 44, "display", 3, "left", 10),
        _slot("subheadline", 6, 80, 40, 9, "h3", 1, "left", 5),
    ],
    # TIMELINE/ROADMAP — headline upper-left, horizontal band lower-mid.
    "timeline-band": [
        _slot("headline", 6, 10, 60, 15, "h2", 2, "left", 9),
        _slot("visual", 6, 42, 88, 42, "body", 1, "center", 7),
    ],
    # TEAM — headline left, member row lower (asymmetric, not centered grid).
    "team-row": [
        _slot("headline", 6, 12, 50, 16, "h2", 2, "left", 9),
        _slot("cards", 6, 38, 88, 48, "body", 3, "left", 7),
    ],
    # COMPARISON — asymmetric "us vs them", us column weighted larger.
    "comparison-weighted": [
        _slot("headline", 6, 8, 70, 14, "h2", 2, "left", 9),
        _slot("cards", 6, 28, 88, 62, "body", 4, "left", 7),
    ],
    # CLOSING — the rare justified-center moment (mirror of cover).
    "closing-center": [
        _slot("headline", 14, 38, 72, 26, "display", 2, "center", 10),
        _slot("subheadline", 26, 70, 48, 10, "h3", 1, "center", 5),
    ],
}

# Map a kit/intent to its modern editorial arrangement.
MODERN_FOR_KIT: dict[str, str] = {
    "TitleHero": "cover-left-anchor", "CinematicHero": "cover-left-anchor",
    "DuotoneHero": "cover-left-anchor", "FullBleedImage": "full-bleed-type",
    "StatHero": "stat-billboard", "FloatingStat": "stat-billboard",
    "ChartBlock": "split-60-40-bleed",
    "FeatureGrid": "bento-asymmetric", "GlassCard": "bento-asymmetric", "BentoGrid": "bento-asymmetric",
    "ComparisonBlock": "comparison-weighted",
    "TimelineBlock": "timeline-band", "DiagramBlock": "timeline-band",
    "TeamGrid": "team-row", "QuoteBlock": "full-bleed-type",
}


def modern_slots(name: str) -> list[dict[str, Any]]:
    """Return the modern slot list for a layout name (empty if unknown)."""
    return [dict(s) for s in MODERN_LAYOUTS.get(name, [])]


def modern_slots_for_kit(kit: str) -> tuple[str, list[dict[str, Any]]]:
    """Map a kit → (modern layout name, slot list)."""
    name = MODERN_FOR_KIT.get(kit, "editorial-statement")
    return name, modern_slots(name)


__all__ = ["MODERN_LAYOUTS", "MODERN_FOR_KIT", "modern_slots", "modern_slots_for_kit"]
