"""Render Tokens — the SINGLE authoritative visual contract for the renderer.

THE PROBLEM THIS SOLVES (permanently):
Design decisions were scattered across `project.design_tokens` (the deliberate,
resolved identity: palette + fonts), per-slide `layout_params.style_family_palette`
(weak generic defaults), and assorted `layout_params.*` fields. The frontend
cherry-picked the WEAKEST sources (the blue style-family default, a null font),
so the real identity (e.g. cream + amber + Cinzel) never reached the screen.

THE FIX:
`resolve_render_tokens()` merges every source ONCE, with explicit precedence, into
a single object the renderer consumes verbatim. No cherry-picking downstream, no
fallback-to-blue. If a value is missing it degrades here, in one place.

PRECEDENCE (identity wins over generic defaults):
  color/type identity : design_tokens.palette / design_tokens.fonts   (authoritative)
  per-slide structure : layout_params.background_layers / density / etc (kept, recolored)
  last resort         : typography_engine by visual_direction, then safe defaults
"""

from __future__ import annotations

from typing import Any, Mapping

from app.services.v4.rendering_engine.typography_engine import fonts_for_direction

RENDER_TOKENS_KIND = "barise.v4.render_tokens"
RENDER_TOKENS_VERSION = 1

_DEF_PALETTE = {
    "primary": "#0C0A09", "accent": "#2563eb", "background": "#0a0e14", "surface": "#11161f",
    "text_primary": "#ffffff", "text_secondary": "rgba(255,255,255,.7)", "text_muted": "rgba(255,255,255,.45)",
    "border": "rgba(255,255,255,.1)",
}


def _hex_to_rgb(h: str) -> tuple[int, int, int] | None:
    s = str(h or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return None
    try:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return None


def _is_dark(bg: str) -> bool:
    rgb = _hex_to_rgb(bg)
    if not rgb:
        return True
    r, g, b = rgb
    # perceived luminance (sRGB approx)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 140


def _recolor_layers(layers: Any, *, weak_accent: str | None, real_accent: str) -> list[dict]:
    """Keep the per-slide background STRUCTURE but swap the weak style-family accent
    for the deck's real accent so the background reflects the actual identity."""
    out: list[dict] = []
    if not isinstance(layers, list):
        return out
    weak = (weak_accent or "").lower()
    for layer in layers:
        if not isinstance(layer, Mapping):
            continue
        l = dict(layer)
        for key in ("color", "from", "to", "from_color", "to_color"):
            v = l.get(key)
            if isinstance(v, str) and weak and v.lower() == weak:
                l[key] = real_accent
        out.append(l)
    return out


def resolve_render_tokens(
    *,
    layout_params: Mapping[str, Any] | None,
    design_tokens: Mapping[str, Any] | None,
    intent: str | None = None,
) -> dict[str, Any]:
    """Merge all sources into ONE authoritative render-token object."""
    lp = dict(layout_params or {})
    dt = dict(design_tokens or {})

    # ── identity: design_tokens.palette wins, then style_family_palette, then default
    dt_pal = dt.get("palette") if isinstance(dt.get("palette"), Mapping) else {}
    sf_pal = lp.get("style_family_palette") if isinstance(lp.get("style_family_palette"), Mapping) else {}

    def pick(key: str, *, default: str = "") -> str:
        return str(dt_pal.get(key) or sf_pal.get(key) or _DEF_PALETTE.get(key, default) or default)

    accent = pick("accent", default="#2563eb")
    background = pick("background", default="#0a0e14")
    palette = {
        "accent": accent,
        "accent_muted": str(dt_pal.get("secondary") or sf_pal.get("accent_muted") or accent),
        "primary": pick("primary"),
        "background": background,
        "surface": pick("surface"),
        "surface_alt": str(dt_pal.get("surface_alt") or sf_pal.get("surface_alt") or pick("surface")),
        "text_primary": pick("text_primary", default="#ffffff"),
        "text_secondary": pick("text_secondary", default="rgba(255,255,255,.7)"),
        "text_muted": pick("text_muted", default="rgba(255,255,255,.45)"),
        "border": pick("border", default="rgba(255,255,255,.1)"),
        "chart": dt_pal.get("chart") or [accent, pick("primary")],
        "gradient_start": str(dt_pal.get("gradient_start") or pick("primary")),
        "gradient_end": str(dt_pal.get("gradient_end") or accent),
    }

    # ── fonts: design_tokens.fonts wins, then typography_engine by direction, then default
    dt_fonts = dt.get("fonts") if isinstance(dt.get("fonts"), Mapping) else {}
    direction = str(dt.get("visual_direction") or "")
    dir_head, dir_body, dir_weight = fonts_for_direction(direction)
    heading_font = str(dt_fonts.get("heading") or lp.get("heading_font") or dir_head)
    body_font = str(dt_fonts.get("body") or lp.get("body_font") or dir_body)
    weights = dt.get("weights") if isinstance(dt.get("weights"), Mapping) else {}
    scale = dt.get("scale") if isinstance(dt.get("scale"), Mapping) else {}
    typography = {
        "heading_font": heading_font,
        "body_font": body_font,
        "display_font": str(dt_fonts.get("display") or heading_font),
        "mono_font": str(dt_fonts.get("mono") or "ui-monospace, SFMono-Regular, Menlo, monospace"),
        "heading_weight": int(weights.get("heading") or lp.get("heading_weight") or dir_weight or 700),
        "body_weight": int(weights.get("body") or 400),
        "display_size": int(scale.get("display") or 80),
        "headline_size": int(scale.get("h1") or 56),
        "h2_size": int(scale.get("h2") or 42),
        "h3_size": int(scale.get("h3") or 32),
        "body_size": int(scale.get("body") or 20),
        "caption_size": int(scale.get("caption") or 14),
        "line_height": float(dt.get("line_height") or 1.4),
        "letter_spacing_em": float(dt.get("letter_spacing_em") or 0.0),
    }

    # ── background: keep per-slide structure, recolor weak accent → real accent
    weak_accent = str(sf_pal.get("accent") or "")
    background_layers = _recolor_layers(
        lp.get("background_layers"), weak_accent=weak_accent, real_accent=accent
    )

    # ── narrative: resolved ONCE here (was hardcoded neutral in the frontend) ──
    # Precedence: an explicit upstream narrative_tension wins; otherwise derive
    # from density + emphasis + entry so spacing/motion reflect the real plan.
    density_level = str(lp.get("density_level") or lp.get("density_target") or "balanced").lower()
    _nt = lp.get("narrative_tension") if isinstance(lp.get("narrative_tension"), Mapping) else {}
    _density_spacing = {"sparse": 1.15, "dense": 0.9}.get(density_level, 1.0)
    _entry = str(lp.get("entry_animation") or _nt.get("suggested_entry") or "fade-up")
    narrative = {
        "tension": float(_nt.get("tension") if _nt.get("tension") is not None else 0.5),
        "type_scale_boost": float(_nt.get("type_scale_boost") or 1.0),
        "accent_saturation_boost": float(_nt.get("accent_saturation_boost") or 1.0),
        "spacing_multiplier": float(
            _nt.get("spacing_multiplier")
            or lp.get("content_padding_multiplier")
            or _density_spacing
        ),
        "animation_speed": float(_nt.get("animation_speed") or 1.0),
        "gradient_intensity": float(_nt.get("gradient_intensity") or 1.0),
        "suggested_entry": _entry,
    }

    # ── content discipline: the content_bible layout law for this intent ──────
    # (empty-space target, content budget, accent target, focal point). The
    # frontend maps this onto tokens.bible_spec. Best-effort; never fatal.
    content_discipline: dict[str, Any] = {}
    try:
        from app.services.v4.rendering_engine.content_bible import get_slide_spec
        _spec = get_slide_spec(str(intent or lp.get("intent") or "solution"))
        content_discipline = {
            "intent": _spec.intent,
            "emotion": _spec.emotion,
            "empty_space_pct": _spec.empty_space_pct,
            "max_words": _spec.max_words,
            "max_bullets": _spec.max_bullets,
            "max_numbers": _spec.max_numbers,
            "accent_target": _spec.accent_target,
            "focal_point": _spec.focal_point,
            "layout_hint": _spec.layout_hint,
            "headline_max_chars": _spec.headline_max_chars,
        }
    except Exception:  # noqa: BLE001 — bible is advisory; never break the contract
        content_discipline = {}

    # ── background treatment: how the background should be rendered ───────────
    _vp = lp.get("visual_plan") if isinstance(lp.get("visual_plan"), Mapping) else {}
    background_treatment = str(
        lp.get("background_treatment")
        or _vp.get("background_treatment")
        or lp.get("decorative_style")
        or ("texture" if lp.get("industry_texture") else "")
    )

    return {
        "kind": RENDER_TOKENS_KIND,
        "schema_version": RENDER_TOKENS_VERSION,
        "is_dark": _is_dark(background),
        "palette": palette,
        "typography": typography,
        "background_layers": background_layers,
        "background_style": lp.get("background_style") or "",
        "background_motion_css": lp.get("background_motion_css") or "",
        "background_motion_class": lp.get("background_motion_class") or "",
        "industry_texture": lp.get("industry_texture") or None,
        "shape": dt.get("shape") if isinstance(dt.get("shape"), Mapping) else {},
        # composition pass-throughs (already used by the renderer)
        "headline_alignment": lp.get("headline_alignment") or "left",
        "vertical_position": lp.get("vertical_position") or "center",
        "density_level": density_level,
        "emphasis": lp.get("emphasis") or "typography",
        "visual_direction": direction,
        # ── completed contract (P0): signals previously dropped ──────────────
        "narrative": narrative,
        "content_discipline": content_discipline,
        "background_treatment": background_treatment,
        "accent_placement": lp.get("accent_placement") or "none",
    }


__all__ = ["resolve_render_tokens", "RENDER_TOKENS_KIND", "RENDER_TOKENS_VERSION"]
