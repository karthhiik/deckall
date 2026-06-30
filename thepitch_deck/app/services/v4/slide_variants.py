"""
Slide Variant System — the engine's layout-variety + narrative-psychology brain.

PURPOSE
Two jobs, both grounded in researched investor-psychology + the codebase's own
canonical layout catalog (``app/services/v4/layout/canonical.py``):

1. VARIETY ACROSS DECKS. Each canonical layout (slide *shape*) has 2-4 distinct
   STRUCTURAL variants. A deterministic per-deck seed + an adjacent-slide
   diversity rule pick a content-appropriate variant, so two different companies'
   decks — and neighbouring slides within one deck — never collapse into the same
   look. This is what kills "every deck we generate looks identical".

2. NARRATIVE CORRECTNESS PER SLIDE. Each functional intent (problem, solution,
   market, team, ask, …) carries the researched spec: its job, the silent
   investor question it must answer, a hard CONTENT BUDGET (working memory holds
   ~4 elements, so <=4 per slide), the emotional beat (pacing across the arc),
   and which element to emphasise.

The selector returns a plan that ``slide_author`` injects into the prompt. The
MODEL still authors all HTML/CSS; this module only decides WHICH researched
structure + narrative discipline applies. No hand-written design.

RESEARCH BASIS (see docs/PITCH_DECK_PSYCHOLOGY.md for full citations):
  • DocSend: ~3m44s total read; first 3 slides are the filter; per-slide time
    Team>Financials>Traction>Problem>Solution>Model>Market>Competition>Product.
  • Sequoia: open with what-changed / what-you-do / fast-facts; demo the solution;
    show market math; name all competitors; team credentials; milestones not costs.
  • Cognitive load: <=4 concepts / <=4 bullets per slide; one idea on slides 1-3.
  • Psychology: anchoring (first impression frames the rest), narrative > data,
    halo effect (clean visual system reads as a competent team).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

# ── Intent normalisation ────────────────────────────────────────────
# Mirrors premium_renderer's intent aliases so the function guide maps to the
# real pipeline vocabulary.
_INTENT_ALIASES: dict[str, str] = {
    "title": "title", "cover": "title", "opening": "title", "intro": "title",
    "problem": "problem", "pain": "problem", "pain_point": "problem", "challenge": "problem",
    "solution": "solution", "value_prop": "solution", "product": "solution", "features": "solution",
    "how_it_works": "how_it_works", "process": "how_it_works", "workflow": "how_it_works",
    "technology": "how_it_works", "architecture": "how_it_works",
    "market": "market", "tam": "market", "market_opportunity": "market", "market_size": "market",
    "why_now": "why_now", "opportunity": "why_now", "timing": "why_now",
    "traction": "traction", "metrics": "traction", "momentum": "traction", "customers": "traction",
    "case_study": "traction", "partnerships": "traction", "validation": "traction",
    "business_model": "business_model", "revenue_model": "business_model",
    "unit_economics": "business_model", "go_to_market": "business_model", "gtm": "business_model",
    "distribution": "business_model", "growth_strategy": "business_model", "pricing": "business_model",
    "competition": "competition", "moat": "competition", "why_us": "competition",
    "differentiation": "competition", "competitive_landscape": "competition", "advantage": "competition",
    "team": "team", "founders": "team", "about_us": "team",
    "roadmap": "roadmap", "milestones": "roadmap", "future": "roadmap",
    "financials": "financials", "projections": "financials", "forecast": "financials",
    "ask": "ask", "fundraise": "ask", "investment": "ask", "the_ask": "ask",
    "funding_use": "ask", "use_of_funds": "ask", "raise": "ask",
    "closing": "closing", "thank_you": "closing", "contact": "closing", "thanks": "closing",
    "vision": "closing", "north_star": "closing", "mission": "closing", "summary": "closing",
}


def normalize_intent(intent: str | None) -> str:
    if not intent:
        return ""
    key = str(intent).strip().lower().replace("-", "_").replace(" ", "_")
    return _INTENT_ALIASES.get(key, key)


# ── Functional spec per slide (the researched psychology) ───────────
@dataclass(frozen=True)
class FunctionSpec:
    role: str                 # one-line job of the slide
    investor_question: str    # the silent question it must answer
    content_budget: str       # how much / what to show (cognitive-load discipline)
    emotion: str              # the emotional beat for pacing across the arc
    emphasis: str             # the single element to make the focal point


# Encodes Sequoia + DocSend + cognitive-load research. Every budget obeys the
# <=4-elements working-memory limit and the "one idea on the first slides" rule.
_FUNCTION_GUIDE: dict[str, FunctionSpec] = {
    "title": FunctionSpec(
        role="Cover/hero — orient, don't brand. Answer 'what is this & why care' in 5 seconds.",
        investor_question="What is this and should I keep reading?",
        content_budget="Company name + ONE value-proposition line (the focal point) + at most one category/audience cue. Nothing else.",
        emotion="calm, confident anticipation",
        emphasis="the value-proposition line",
    ),
    "problem": FunctionSpec(
        role="Prove a real, urgent pain exists — if nothing is broken, the solution won't matter.",
        investor_question="Is this a real, urgent problem for a lot of people?",
        content_budget="ONE sharp pain, ideally quantified with a single stat. Singularity of focus — never list multiple unrelated problems. <=3 supporting points.",
        emotion="tension, urgency",
        emphasis="the pain statement or its one quantifying stat",
    ),
    "solution": FunctionSpec(
        role="Frame the product as the OBVIOUS answer to that exact pain.",
        investor_question="Does this credibly solve the problem just stated?",
        content_budget="One clear value statement + up to 3 benefit pillars. Show value, not a feature list. Understood in <30s.",
        emotion="relief, clarity",
        emphasis="the core value statement",
    ),
    "how_it_works": FunctionSpec(
        role="Show the mechanism — how the solution actually delivers.",
        investor_question="How does it work, and is it real?",
        content_budget="3-5 ordered steps OR a simple system view. One idea per step, short labels.",
        emotion="methodical clarity",
        emphasis="the left-to-right flow / sequence",
    ),
    "why_now": FunctionSpec(
        role="The discontinuous shift (tech, regulation, behaviour) that opens the window now.",
        investor_question="Why couldn't this have been built 5 years ago — why now?",
        content_budget="ONE inflection: a single trend line or a before/after. No clutter.",
        emotion="momentum, inevitability",
        emphasis="the inflection point / trend",
    ),
    "market": FunctionSpec(
        role="Show the opportunity is large AND that you understand it granularly (TAM/SAM/SOM).",
        investor_question="How big is this, and do they really understand the market?",
        content_budget="TAM -> SAM -> SOM with HOW it was calculated (bottom-up beats a cited report). Avoid the '1% of a huge market' trap. <=4 numbers.",
        emotion="opportunity, scale",
        emphasis="the SAM / the calculation logic",
    ),
    "traction": FunctionSpec(
        role="Proof it works — the most persuasive slide when strong.",
        investor_question="Is this working, and is it accelerating?",
        content_budget="The TRAJECTORY (up-and-to-the-right), not just a number — show growth rate / MoM. <=4 metrics.",
        emotion="momentum, energy",
        emphasis="the growth curve",
    ),
    "business_model": FunctionSpec(
        role="How you make money and why it scales (revenue grows faster than cost).",
        investor_question="How does this make money and is it scalable?",
        content_budget="Pricing + unit economics. Put CAC/LTV here (they get asked if missing). <=4 elements.",
        emotion="pragmatic confidence",
        emphasis="the revenue mechanic or a key unit-economics number",
    ),
    "competition": FunctionSpec(
        role="Proactively name ALL competitors and show your difference (better from you than discovered later).",
        investor_question="Why do you win, and what's the moat?",
        content_budget="A 2x2 or comparison matrix, honest (no strawman). <=4 competitors / <=5 rows.",
        emotion="assertive, sharp",
        emphasis="your differentiated position",
    ),
    "team": FunctionSpec(
        role="The actual bet — investors spend the MOST time here. Why THIS team wins.",
        investor_question="Do I want to back these specific people under pressure?",
        content_budget="Per founder: photo, name, title + 2 compelling RELEVANT credentials. The most polished slide. <=4 people prominently.",
        emotion="warmth, credibility, trust",
        emphasis="founder faces + the standout credential",
    ),
    "roadmap": FunctionSpec(
        role="Where this goes next — ambition with concrete milestones.",
        investor_question="Where is this heading and is it ambitious yet credible?",
        content_budget="3-4 phases/milestones on a clear timeline. Outcomes, not task lists.",
        emotion="forward momentum, ambition",
        emphasis="the trajectory toward the vision",
    ),
    "financials": FunctionSpec(
        role="Credible projections tied to milestones — scrutinised more than founders expect.",
        investor_question="Do the numbers hold up?",
        content_budget="One page, one clean projection. Milestones, not a wall of figures. <=4 lines/series.",
        emotion="decisive, grounded",
        emphasis="the headline projection or key ratio",
    ),
    "ask": FunctionSpec(
        role="A single ask number + what milestones it buys (Sequoia: milestones, not costs).",
        investor_question="How much, and what does it unlock?",
        content_budget="ONE number (the raise) + a short list of milestones it funds. Nothing else competing.",
        emotion="decisive confidence",
        emphasis="the raise amount",
    ),
    "closing": FunctionSpec(
        role="A memorable, aspirational close / call to action — the last frame they remember.",
        investor_question="What's the lasting impression?",
        content_budget="One aspirational line or vision + contact. Heavy negative space. <=2 elements.",
        emotion="aspirational, memorable",
        emphasis="the closing statement",
    ),
}

_DEFAULT_FUNCTION = FunctionSpec(
    role="Communicate one clear idea that advances the narrative.",
    investor_question="What should I take away from this slide?",
    content_budget="One key idea, <=4 supporting elements, generous whitespace.",
    emotion="clear, composed",
    emphasis="the headline / key point",
)


# ── Structural variants per canonical layout (the variety engine) ───
# Each variant is a distinct STRUCTURE for the same slide shape. Directives are
# structural only — the model still authors all CSS within the deck's palette.
_LAYOUT_VARIANTS: dict[str, list[tuple[str, str]]] = {
    "title-only": [
        ("hero-centered", "Centered hero: value-prop headline dead-center at display size, one supporting line beneath, symmetric negative space all around."),
        ("hero-left-rule", "Left-anchored hero: value-prop set left with a thin vertical accent rule beside it; company name small above; vast open space to the right."),
        ("hero-baseline", "Cinematic baseline: company name/mark small at top-left, the value-prop headline anchored to the lower third, expansive empty space above it."),
    ],
    "two-column": [
        ("text-left-visual-right", "Text column left (headline + supporting line), the paired visual/card block right; balanced 50/50."),
        ("visual-left-text-right", "Visual/figure block left, text column right; mirror of the default to vary rhythm."),
        ("statement-detail-stack", "A bold statement spanning the upper area, with the supporting detail in a calm lower band — vertical two-part split, not side-by-side."),
    ],
    "grid-3": [
        ("equal-cards-row", "A single row (or 2x2) of EQUAL cards — same size and weight — under a short section headline."),
        ("bento-asymmetric", "A bento grid: one larger feature tile plus smaller supporting tiles, varied sizes but visually balanced."),
        ("numbered-cards", "Numbered cards (01/02/03) in a clean grid, each a peer with a number, title and one line."),
    ],
    "stat-hero": [
        ("single-giant", "ONE enormous number centered as the hero with a small label beneath; everything else subordinate."),
        ("metric-quad", "Up to four big numbers in a 2x2 quad, each with a short label; numbers dominate."),
        ("stat-row", "A horizontal row of 2-3 large stats separated by thin dividers, with a one-line takeaway above."),
    ],
    "chart-focus": [
        ("chart-dominant", "The chart occupies the dominant 65% of the frame; headline + one-line takeaway sit to the side."),
        ("chart-full-takeaway", "Near-full-width chart with a single bold takeaway line above it; minimal chrome."),
        ("chart-left-insights", "Chart on the left, 2-3 short insight callouts stacked on the right."),
    ],
    "comparison": [
        ("two-col-versus", "Two parallel columns (us vs them), the favored column lifted with the accent; rows aligned."),
        ("matrix", "A compact comparison matrix: feature rows x entity columns, your column highlighted."),
        ("before-after", "A before/after split: the old painful way on one side, your way on the other."),
    ],
    "timeline": [
        ("horizontal-spine", "A horizontal spine with ordered nodes left-to-right; clear connecting line."),
        ("vertical-milestones", "A vertical timeline of milestones top-to-bottom, alternating sides for rhythm."),
        ("phase-bands", "3-4 phase bands progressing across the frame, each a clear era with a label."),
    ],
    "process": [
        ("horizontal-steps", "3-5 ordered steps flowing left-to-right with arrows/connectors; each step its own separated block (number, title, line) — numbers never overlap text."),
        ("vertical-flow", "A vertical numbered flow top-to-bottom; each step a clean row with a connector down the side."),
        ("loop-cycle", "A circular/cyclical arrangement showing a repeating loop, steps around the ring."),
    ],
    "diagram": [
        ("hub-spoke", "A central hub with spokes to surrounding nodes; relationships shown by connectors, nodes never overlapping."),
        ("flywheel", "A flywheel/loop of 3-4 reinforcing stages arranged in a ring."),
        ("layered-stack", "A layered stack/architecture (tiers stacked), labels to the side."),
    ],
    "table": [
        ("clean-grid", "A clean data table: distinct header row, aligned columns, comfortable row rhythm, mono numerals."),
        ("pricing-tiers", "Pricing tiers as side-by-side columns, the recommended tier lifted with the accent."),
    ],
    "quote": [
        ("centered-pullquote", "One large quotation centered and breathing, attribution small beneath; type and space only."),
        ("quote-side-attribution", "Quote set large on the left, attribution + source as a small block on the right."),
    ],
    "image-full": [
        ("full-bleed-scrim", "Full-bleed visual (or rich gradient field) with text over a legibility scrim; minimal text, maximal atmosphere."),
        ("split-image-text", "Image fills one half edge-to-edge, text occupies the other half with calm margins."),
    ],
    "bullet-points": [
        ("statement-plus-points", "A bold statement up top, then 3-4 well-spaced points beneath; strong hierarchy, lots of air."),
        ("two-column-points", "Headline across the top, points split into two balanced columns to use width."),
        ("text-led", "A single text-led column: headline + 3-4 generously spaced points, wide right margin."),
    ],
}

_HERO_INTENTS = {"title", "closing"}


@dataclass
class SlidePlan:
    intent: str
    archetype: str            # canonical layout id
    variant_id: str
    variant_directive: str
    function: FunctionSpec
    page_no: int = 1
    extras: dict[str, Any] = field(default_factory=dict)


def deck_seed(*parts: Any) -> int:
    """Deterministic per-deck seed from stable inputs (e.g. company name + id)."""
    raw = "||".join(str(p or "") for p in parts)
    return int(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12], 16)


def _content_signals(slide: Mapping[str, Any]) -> dict[str, Any]:
    bullets = [b for b in (slide.get("bullets") or []) if b]
    stats = slide.get("stat_blocks") or slide.get("stats") or []
    comp = slide.get("comparison") if isinstance(slide.get("comparison"), Mapping) else {}
    return {
        "n_bullets": len(bullets),
        "n_stats": len(stats) if isinstance(stats, (list, tuple)) else 0,
        "has_chart": bool(slide.get("chart")),
        "has_timeline": bool(slide.get("timeline")),
        "has_table": bool(slide.get("table")),
        "n_comp_cols": len((comp or {}).get("columns") or []),
        "body_len": len(str(slide.get("body") or "")),
    }


def _normalize_layout(layout: str | None) -> str:
    try:
        from app.services.v4.layout.canonical import normalize_layout
        return normalize_layout(layout, fallback="bullet-points")
    except Exception:  # noqa: BLE001
        return (layout or "bullet-points").strip().lower().replace("_", "-")


def _score_variant(variant_id: str, sig: Mapping[str, Any]) -> int:
    """Light content-shape affinity so the chosen variant fits the data.
    Ties are broken by the deck seed (variety), not by score."""
    s = 0
    if variant_id == "single-giant" and sig["n_stats"] <= 1:
        s += 2
    if variant_id == "metric-quad" and sig["n_stats"] >= 3:
        s += 2
    if variant_id == "stat-row" and sig["n_stats"] == 2:
        s += 2
    if variant_id == "two-column-points" and sig["n_bullets"] >= 4:
        s += 1
    if variant_id == "text-led" and sig["n_bullets"] <= 3:
        s += 1
    if variant_id == "matrix" and sig["n_comp_cols"] >= 3:
        s += 2
    if variant_id == "before-after" and sig["n_comp_cols"] == 2:
        s += 1
    if variant_id in ("chart-dominant", "chart-full-takeaway") and sig["has_chart"]:
        s += 1
    if variant_id == "bento-asymmetric" and sig["n_bullets"] in (4, 5, 6):
        s += 1
    return s


def select_variant(
    archetype: str,
    slide: Mapping[str, Any],
    *,
    seed: int,
    page_no: int,
    recent_variant_ids: Sequence[str] = (),
) -> tuple[str, str]:
    """Pick a structural variant: content-shape affinity first, then a
    deterministic seed rotation for cross-deck variety, while avoiding the
    variant used on the immediately preceding slide(s)."""
    variants = _LAYOUT_VARIANTS.get(archetype)
    if not variants:
        return ("default", "")
    sig = _content_signals(slide)
    recent = set(recent_variant_ids[-2:])

    scored = [(vid, txt, _score_variant(vid, sig)) for vid, txt in variants]
    top = max(s for _, _, s in scored)
    # Candidates within 1 point of the best affinity: keeps the choice
    # content-appropriate while leaving room for the seed to diverge across decks
    # (a strong, unique signal still pins a single variant; a weak signal lets the
    # seed pick among near-equals so different decks don't all look identical).
    pool = [(vid, txt) for vid, txt, s in scored if s >= top - 1]
    # Prefer not repeating a recent variant when alternatives exist.
    fresh = [(vid, txt) for vid, txt in pool if vid not in recent]
    pool = fresh or pool
    # Deterministic rotation across the deck: seed + page picks within the pool.
    idx = (seed + page_no * 2654435761) % len(pool)
    return pool[idx]


def variant_catalog() -> list[dict[str, Any]]:
    """The full layout + structural-variant catalog (for the editor's layout
    picker). Returns each canonical layout with its real variants + directives —
    the same data the author uses, so the picker offers only genuine options."""
    out: list[dict[str, Any]] = []
    for archetype, variants in _LAYOUT_VARIANTS.items():
        out.append({
            "layout": archetype,
            "variants": [{"id": vid, "directive": txt} for vid, txt in variants],
        })
    return out


def plan_slide(
    slide: Mapping[str, Any],
    *,
    seed: int,
    page_no: int = 1,
    recent_variant_ids: Sequence[str] = (),
    forced_layout: str | None = None,
    forced_variant: str | None = None,
) -> SlidePlan:
    """Resolve the full per-slide plan: functional intent (psychology) +
    structural variant (variety). Intent wins for cover/closing so those never
    render as a generic content slide.

    ``forced_layout`` / ``forced_variant`` let the editor pin a specific layout +
    structural variant (the "Change Layout" action). When a forced variant is a
    real member of the (forced or resolved) layout, it is used verbatim instead
    of the seeded selection — same rules, just user-chosen."""
    intent = normalize_intent(slide.get("intent"))

    forced_arch = _normalize_layout(forced_layout) if forced_layout else None
    if forced_arch and forced_arch in _LAYOUT_VARIANTS:
        # User explicitly chose a layout — honor it even for cover/closing.
        archetype = forced_arch
    elif intent in _HERO_INTENTS:
        archetype = "title-only"
    else:
        archetype = _normalize_layout(slide.get("layout"))
        if archetype not in _LAYOUT_VARIANTS:
            archetype = "bullet-points"

    # Honor a forced variant only if it is a real member of the chosen layout.
    forced_pair: tuple[str, str] | None = None
    if forced_variant:
        for vid, txt in _LAYOUT_VARIANTS.get(archetype, []):
            if vid == forced_variant:
                forced_pair = (vid, txt)
                break

    if forced_pair is not None:
        variant_id, variant_directive = forced_pair
    else:
        variant_id, variant_directive = select_variant(
            archetype, slide, seed=seed, page_no=page_no, recent_variant_ids=recent_variant_ids,
        )
    function = _FUNCTION_GUIDE.get(intent, _DEFAULT_FUNCTION)
    return SlidePlan(
        intent=intent or "(generic)",
        archetype=archetype,
        variant_id=variant_id,
        variant_directive=variant_directive,
        function=function,
        page_no=page_no,
    )


__all__ = [
    "FunctionSpec", "SlidePlan", "plan_slide", "select_variant",
    "deck_seed", "normalize_intent", "variant_catalog",
]
