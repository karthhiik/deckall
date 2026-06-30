"""
Slide HTML Author — the LLM authoring slot (Integration item #1).

DESIGN OWNERSHIP:
The MODEL authors the entire slide — all HTML *and* all CSS/visual design. This
module contributes ZERO hand-written design: it only (a) hands the model the
engine-resolved contract (palette hexes, fonts, type scale, the exact copy, the
layout intent), (b) forbids deviation, and (c) sanitises the output for safety.
So the design comes from the codebase's LLM, the data comes from the engine's
pipeline, and nothing is authored by hand.

PLUGGABILITY:
Runs on the shared ``ModelRouter`` (TaskType.REVEALJS_HTML) — DeepSeek-V3 today,
a stronger model (Claude) drops into the same slot with no call-site change.

FAITHFULNESS (obey, don't improvise):
  • Colours: the model may use ONLY the palette hexes provided.
  • Fonts: ONLY the resolved families (loaded via Google Fonts).
  • Content: reproduced verbatim; inventing copy/numbers is forbidden.
  • Output is sanitised: markdown fences and <script> removed; only the slide
    document is kept. On any failure → ``None`` (caller falls back to the
    deterministic React renderer; generation never blocks).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence

import structlog

logger = structlog.get_logger()

STAGE_W = 1280
STAGE_H = 720
AUTHOR_KIND = "barise.v4.authored_html"


@dataclass
class AuthoredSlide:
    """Result of authoring one slide: the HTML plus the engine plan used."""
    html: str
    plan: Any                 # slide_variants.SlidePlan
    variant_id: str
    archetype: str
    intent: str


# ═══════════════════════════════════════════════════════════════════
# CONTRACT SERIALISATION — engine data handed to the model (no design here).
# ═══════════════════════════════════════════════════════════════════

def _clean(v: Any) -> str:
    return str(v or "").strip()


def _palette_for_prompt(rt: Mapping[str, Any]) -> dict[str, Any]:
    pal = rt.get("palette") if isinstance(rt.get("palette"), Mapping) else {}
    keys = ("accent", "primary", "background", "surface", "surface_alt",
            "text_primary", "text_secondary", "text_muted")
    out = {k: pal.get(k) for k in keys if pal.get(k)}
    if isinstance(pal.get("chart"), list):
        out["chart"] = pal["chart"]
    return out


def _fonts_for_prompt(rt: Mapping[str, Any]) -> dict[str, Any]:
    typ = rt.get("typography") if isinstance(rt.get("typography"), Mapping) else {}
    return {
        "heading_font": typ.get("heading_font") or "Inter",
        "body_font": typ.get("body_font") or "Inter",
        "mono_font": typ.get("mono_font") or "ui-monospace, monospace",
        "scale_px": {
            "display": typ.get("display_size") or 57, "h1": typ.get("headline_size") or 43,
            "h2": typ.get("h2_size") or 32, "h3": typ.get("h3_size") or 24,
            "body": typ.get("body_size") or 18, "caption": typ.get("caption_size") or 13,
        },
    }


def _content_for_prompt(slide: Mapping[str, Any]) -> dict[str, Any]:
    c: dict[str, Any] = {
        "intent": _clean(slide.get("intent")),
        "layout": _clean(slide.get("layout")),
        "headline": _clean(slide.get("headline")),
        "subheadline": _clean(slide.get("subheadline")),
        "body": _clean(slide.get("body")),
        "bullets": [_clean(b) for b in (slide.get("bullets") or []) if _clean(b)],
    }
    stats = []
    for s in (slide.get("stat_blocks") or []):
        if not isinstance(s, Mapping):
            continue
        if _clean(s.get("primary_stat")):
            stats.append({"value": _clean(s.get("primary_stat")), "label": _clean(s.get("primary_label"))})
            if _clean(s.get("secondary_stat")):
                stats.append({"value": _clean(s.get("secondary_stat")), "label": _clean(s.get("secondary_label"))})
        elif _clean(s.get("value")):
            stats.append({"value": _clean(s.get("value")), "label": _clean(s.get("label"))})
    if stats:
        c["stats"] = stats
    comp = slide.get("comparison")
    if isinstance(comp, Mapping) and comp.get("columns"):
        c["comparison"] = {
            "columns": [(x.get("name") if isinstance(x, Mapping) else x) for x in comp.get("columns") or []],
            "highlight_index": next((i for i, x in enumerate(comp.get("columns") or [])
                                     if isinstance(x, Mapping) and x.get("highlight")), -1),
            "rows": [{"feature": _clean(r.get("feature")), "values": list(r.get("values") or [])}
                     for r in (comp.get("rows") or []) if isinstance(r, Mapping)],
        }
    for k in ("chart", "timeline", "table"):
        if slide.get(k):
            c[k] = slide.get(k)
    return c


# ── Engine-resolved visual-intent passthrough (content_discipline) ──
def _layout_intent(slide: Mapping[str, Any], rt: Mapping[str, Any]) -> dict[str, Any]:
    cd = rt.get("content_discipline") if isinstance(rt.get("content_discipline"), Mapping) else {}
    return {
        "layout_hint": cd.get("layout_hint") or "left-heavy",
        "focal_point": cd.get("focal_point") or "headline",
        "accent_target": cd.get("accent_target") or "one key element",
        "emphasis": rt.get("emphasis") or "typography",
        "empty_space_pct": cd.get("empty_space_pct") or 60,
        "emotion": cd.get("emotion") or "",
        "accent_placement": rt.get("accent_placement") or "top-right",
    }


# ═══════════════════════════════════════════════════════════════════
# PROMPT — the model authors ALL design; we only constrain to the contract.
# ═══════════════════════════════════════════════════════════════════

_SYSTEM = (
    "You are a world-class pitch-deck designer and front-end engineer. You author ONE "
    "complete, self-contained, visually OUTSTANDING 1280x720 presentation slide as a full "
    "HTML document. You write ALL of the HTML and ALL of the CSS yourself.\n\n"
    "QUALITY BAR (this is judged by investors): cinematic depth (layered gradients, a soft "
    "accent glow, subtle vignette), strong typographic hierarchy, generous whitespace, ONE "
    "disciplined accent, glass/elevated cards for data, tabular mono numerals for stats, and "
    "tasteful entrance motion via CSS @keyframes (respect prefers-reduced-motion). Make it "
    "look like a top-tier YC / Sequoia deck — never a flat 2010 PowerPoint.\n\n"
    "HARD CONSTRAINTS (faithful, non-negotiable):\n"
    "1. COLORS: use ONLY the hex values in the provided palette. Do not introduce any other color "
    "(except black/white overlays for shadow/scrim). The accent is the only saturated color.\n"
    "2. FONTS: use ONLY the provided font families. Load them via a Google Fonts <link>.\n"
    "3. CONTENT: reproduce the provided text VERBATIM. Invent NO words, numbers, names, or claims. "
    "If a field is empty, omit it gracefully (no placeholder text). If stats/chart/comparison data "
    "is given, visualize it; if not, do NOT fabricate a chart.\n"
    "4. SIZE & FILL: the root slide element is exactly 1280x720, position:relative, overflow:hidden. "
    "COMPOSE TO FILL the whole frame edge-to-edge with intentional margins — do NOT leave a large "
    "empty bottom or right quadrant, and do NOT let anything overflow or clip. Treat 1280x720 as a "
    "hard canvas: everything fits inside it with margin to spare. If content is heavy, increase "
    "whitespace and trim visual chrome, not the copy. Use relative widths (%/flex/grid), not fixed "
    "pixel widths wider than the frame.\n"
    "5. LAYOUT ARCHETYPE & VARIANT (decided by the engine, non-negotiable): build the structure "
    "described in `layout.archetype` + `layout.variant_directive`. This is the single most important "
    "instruction. Do NOT default to a generic 'headline-left + cards-right' layout — it is forbidden "
    "unless the variant explicitly calls for it. Different slides MUST look structurally different.\n"
    "6. SLIDE FUNCTION & DISCIPLINE: this slide plays a specific role in the investor narrative "
    "(`function.role`) and must answer the investor's silent question (`function.investor_question`). "
    "Obey `function.content_budget` strictly — investors hold only ~4 things in mind per slide, so "
    "keep it to one key idea + at most ~4 supporting elements, with generous whitespace. Make "
    "`function.emphasis` the clear focal point. Set the mood to `function.emotion` through contrast, "
    "glow intensity and pacing (tension on the problem, relief on the solution, momentum on traction, "
    "decisiveness on the ask) so the deck has narrative rhythm.\n"
    "7. Honor the visual intent (focal_point, accent_placement).\n"
    "8. OUTPUT: a single complete document starting with <!doctype html>. Inline <style> only. "
    "No <script>. No external resources except the Google Fonts <link>. No markdown fences, no commentary."
)


def _build_messages(slide: Mapping[str, Any], rt: Mapping[str, Any], plan: Any) -> list[dict[str, str]]:
    fn = plan.function
    payload = {
        "palette": _palette_for_prompt(rt),
        "fonts": _fonts_for_prompt(rt),
        "layout": {
            "archetype": plan.archetype,
            "variant": plan.variant_id,
            "variant_directive": plan.variant_directive,
        },
        "function": {
            "intent": plan.intent,
            "role": fn.role,
            "investor_question": fn.investor_question,
            "content_budget": fn.content_budget,
            "emotion": fn.emotion,
            "emphasis": fn.emphasis,
        },
        "visual_intent": _layout_intent(slide, rt),
        "content": _content_for_prompt(slide),
        "page_number": plan.page_no,
        "is_dark": bool(rt.get("is_dark", True)),
    }
    user = (
        "Author the slide now. Here is the engine-resolved contract (data + the engine's layout/"
        "narrative decisions — the visual design is yours, within the constraints):\n\n"
        + json.dumps(payload, ensure_ascii=False, indent=1)
        + "\n\nReturn ONLY the complete HTML document."
    )
    return [{"role": "system", "content": _SYSTEM}, {"role": "user", "content": user}]


# ═══════════════════════════════════════════════════════════════════
# SANITISE — safety only; we never alter the model's design.
# ═══════════════════════════════════════════════════════════════════

def _sanitize_document(raw: str) -> str:
    s = (raw or "").strip()
    s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    # security: strip scripts and non-font external links
    s = re.sub(r"(?is)<script.*?</script>", "", s)
    s = re.sub(r"(?is)<script[^>]*>", "", s)

    def _keep_link(m: re.Match) -> str:
        tag = m.group(0)
        return tag if "fonts.googleapis.com" in tag or "fonts.gstatic.com" in tag or "preconnect" in tag else ""
    s = re.sub(r"(?is)<link[^>]*>", _keep_link, s)

    idx = s.lower().find("<!doctype")
    if idx == -1:
        idx = s.lower().find("<html")
    if idx > 0:
        s = s[idx:]
    return s.strip()


def _looks_like_slide(doc: str) -> bool:
    d = doc.lower()
    return ("<html" in d or "<!doctype" in d) and "<style" in d and len(doc) > 400


async def author_slide_html(
    slide: Mapping[str, Any],
    render_tokens: Mapping[str, Any],
    *,
    router: Any = None,
    page_no: int = 1,
    model: str = "deepseek-v3",
    temperature: float = 0.6,
    max_tokens: int = 4096,
    seed: int = 0,
    recent_variant_ids: Optional[list[str]] = None,
    forced_layout: str | None = None,
    forced_variant: str | None = None,
) -> Optional[str]:
    """Author one slide's complete HTML (design authored entirely by the model,
    locked to the engine contract + the engine's layout/variant/narrative plan).
    Returns the HTML document or ``None`` on failure.

    Back-compat wrapper around :func:`author_slide`. If ``recent_variant_ids`` is
    passed, the chosen variant id is appended to it so callers can enforce
    adjacent-slide diversity across the deck.
    """
    result = await author_slide(
        slide, render_tokens, router=router, page_no=page_no, model=model,
        temperature=temperature, max_tokens=max_tokens, seed=seed,
        recent_variant_ids=recent_variant_ids or [],
        forced_layout=forced_layout, forced_variant=forced_variant,
    )
    if result is None:
        return None
    if recent_variant_ids is not None:
        recent_variant_ids.append(result.variant_id)
    return result.html


async def author_slide(
    slide: Mapping[str, Any],
    render_tokens: Mapping[str, Any],
    *,
    router: Any = None,
    page_no: int = 1,
    model: str = "deepseek-v3",
    temperature: float = 0.6,
    max_tokens: int = 4096,
    seed: int = 0,
    recent_variant_ids: Sequence[str] = (),
    forced_layout: str | None = None,
    forced_variant: str | None = None,
) -> "Optional[AuthoredSlide]":
    """Author one slide and return the HTML plus the engine plan used.

    The engine resolves the structural variant (variety, seeded per deck) and the
    functional/narrative spec (psychology); the model authors all HTML/CSS within
    that plan. ``forced_layout``/``forced_variant`` pin a user-chosen layout (the
    editor's "Change Layout"). Returns ``None`` on failure (caller falls back)."""
    try:
        from app.services.llm.model_router import get_model_router, TaskType
    except Exception as exc:  # noqa: BLE001
        logger.warning("slide_author_router_import_failed", error=str(exc)[:160])
        return None

    try:
        from app.services.v4.slide_variants import plan_slide
        plan = plan_slide(
            slide, seed=seed, page_no=page_no, recent_variant_ids=recent_variant_ids,
            forced_layout=forced_layout, forced_variant=forced_variant,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("slide_author_plan_failed", error=str(exc)[:160], index=slide.get("index"))
        return None

    router = router or get_model_router()
    messages = _build_messages(slide, render_tokens, plan)
    resp = None
    # Force the requested model (deepseek-v3) — the REVEALJS_HTML routing chain
    # leads with Cloudflare models that time out / return stubs for full HTML.
    try:
        resp = await router.complete_with_model(
            model, messages, temperature=temperature, max_tokens=max_tokens,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("slide_author_forced_model_failed", model=model, error=str(exc)[:160])
        try:
            resp = await router.complete(
                task_type=TaskType.REVEALJS_HTML, messages=messages,
                temperature=temperature, max_tokens=max_tokens, phase="slide_author",
            )
        except Exception as exc2:  # noqa: BLE001
            logger.warning("slide_author_llm_failed", error=str(exc2)[:200], index=slide.get("index"))
            return None

    raw = getattr(resp, "content", None) or getattr(resp, "text", None) or ""
    doc = _sanitize_document(raw)
    if not _looks_like_slide(doc):
        logger.warning("slide_author_bad_output", index=slide.get("index"), length=len(doc))
        return None

    logger.info("slide_author_ok", index=slide.get("index"), intent=plan.intent,
                archetype=plan.archetype, variant=plan.variant_id,
                model=getattr(resp, "model", "?"), html_len=len(doc))
    return AuthoredSlide(html=doc, plan=plan, variant_id=plan.variant_id,
                         archetype=plan.archetype, intent=plan.intent)


__all__ = ["author_slide", "author_slide_html", "AuthoredSlide",
           "AUTHOR_KIND", "STAGE_W", "STAGE_H"]
