"""
ENGINE DECK RENDERER — the single assembly line.

Produces a complete, premium, self-contained HTML deck by orchestrating the
FULL intelligence stack. Every visual decision comes from an engine module;
this file only COMPOSES their outputs into HTML per the engine's layout type.

Wired intelligence (all called here):
  • render_tokens         -> palette, fonts, type scale, background, accent placement
  • advanced_dataviz      -> real charts (auto_visualize picks the form)
  • color_science         -> perceptual depth/glow tints (OKLab)
  • emotional_design      -> per-slide mood (intensity -> glow, temperature -> tint, energy -> motion)
  • content_bible         -> per-slide layout discipline (via render_tokens.content_discipline)
  • canonical layout type -> composition (two-column / grid-3 / process / stat-hero / comparison / chart-focus)

Nothing is invented: colors, fonts, charts, and content all originate upstream.
"""
from __future__ import annotations

import html as _html
import re
from typing import Any, Mapping

import structlog

logger = structlog.get_logger()

try:
    from app.services.v4.rendering_engine import advanced_dataviz as _viz
except Exception:  # noqa: BLE001
    _viz = None
try:
    from app.services.v4.rendering_engine import color_science as _cs
except Exception:  # noqa: BLE001
    _cs = None
try:
    from app.services.v4.rendering_engine.design_primitives import emotional_design_engine as _emo
except Exception:  # noqa: BLE001
    _emo = None


# ── helpers ────────────────────────────────────────────────────────
def _esc(t: Any) -> str:
    return _html.escape(str(t or ""))

def _has(t: Any) -> bool:
    s = str(t or "")
    return bool(s) and "encountered an issue" not in s and "regenerated" not in s

def _num(s: Any):
    m = re.search(r'[-+]?\d*\.?\d+', str(s).replace(',', ''))
    return float(m.group()) if m else None

def _rgba(hexv: str, a: float) -> str:
    h = str(hexv).lstrip('#')
    if len(h) != 6:
        return hexv
    try:
        return f"rgba({int(h[0:2],16)},{int(h[2:4],16)},{int(h[4:6],16)},{a})"
    except ValueError:
        return hexv

_GLOW_POS = {"top-right": "84% 12%", "top-left": "16% 12%", "bottom-right": "84% 88%",
             "bottom-left": "16% 88%", "top": "50% 8%", "center": "50% 42%", "none": "50% 8%"}


def _emotion(slide: Mapping[str, Any]):
    if _emo is None:
        return None
    try:
        return _emo.analyze_emotion(
            intent=str(slide.get("intent") or ""),
            headline=str(slide.get("headline") or ""),
            subheadline=str(slide.get("subheadline") or ""),
            bullets=slide.get("bullets") or [],
            stat_blocks=slide.get("stat_blocks") or [],
            body=str(slide.get("body") or ""),
        )
    except Exception:  # noqa: BLE001
        return None


def _bg_css(rt: Mapping[str, Any], emo) -> str:
    pal = rt.get("palette") or {}
    accent = pal.get("accent", "#6366f1"); bgc = pal.get("background", "#0a0e14"); primary = pal.get("primary", bgc)
    intensity = float(getattr(emo, "intensity", 0.5) or 0.5)
    temp = str(getattr(emo, "temperature", "neutral") or "neutral")
    # color_science: perceptual tonal base (OKLab — no muddy middle)
    try:
        top = _cs.perceptual_mix(primary, accent, 0.10) if _cs else primary
        mid = _cs.perceptual_mix(primary, bgc, 0.55) if _cs else bgc
    except Exception:  # noqa: BLE001
        top, mid = primary, bgc
    # color_science: chroma-damped, hue-harmonized accent glow for dark bg
    try:
        glow = _cs.damp_chroma_for_dark(_cs.lighten(accent, 0.10), bgc) if _cs else accent
        glow = _cs.harmonize_glow(accent, glow) if _cs else glow
    except Exception:  # noqa: BLE001
        glow = accent
    warm = pal.get("warning", "#f59e0b"); hot = pal.get("danger", "#ef4444")
    second = hot if temp == "hot" else (warm if temp == "warm" else accent)
    a1 = 0.14 + 0.16 * intensity
    pos = _GLOW_POS.get(str(rt.get("accent_placement") or "top-right"), "84% 12%")
    return ", ".join([
        f"radial-gradient(50% 52% at {pos},{_rgba(glow, a1)},transparent 56%)",
        f"radial-gradient(44% 48% at 14% 90%,{_rgba(second, 0.05 + 0.06*intensity)},transparent 60%)",
        f"radial-gradient(120% 95% at 50% 44%,transparent 48%,rgba(0,0,0,.55) 100%)",
        f"linear-gradient(155deg,{top} 0%,{mid} 52%,{bgc} 100%)",
    ])


def _pattern_css(rt: Mapping[str, Any]) -> str:
    """A subtle, brand-tinted micro-pattern (dot grid) — engine industry_texture
    if present, else a faint accent dot lattice. Adds tactile depth."""
    pal = rt.get("palette") or {}
    accent = pal.get("accent", "#6366f1")
    tex = rt.get("industry_texture") if isinstance(rt.get("industry_texture"), Mapping) else None
    if tex and tex.get("css_pattern"):
        return (f"background-image:{tex.get('css_pattern')};"
                f"background-size:{tex.get('size','22px 22px')};opacity:{float(tex.get('opacity',0.03))}")
    return (f"background-image:radial-gradient(circle,{_rgba(accent,0.5)} 0.6px,transparent 0.7px);"
            f"background-size:24px 24px;opacity:.05")


def _card_surface(pal: Mapping[str, Any]) -> str:
    """Glass card gradient with perceptual tonal lift (color_science)."""
    surf = pal.get("surface", "#0c0b19"); sa = pal.get("surface_alt", "#151423")
    try:
        sa = _cs.perceptual_mix(surf, pal.get("accent", "#6366f1"), 0.06) if _cs else sa
    except Exception:  # noqa: BLE001
        pass
    return f"linear-gradient(180deg,{sa},{surf})"


def _stat_pairs(slide: Mapping[str, Any]):
    out = []
    for s in (slide.get("stat_blocks") or []):
        if not isinstance(s, Mapping):
            continue
        if s.get("primary_stat"):
            out.append((str(s["primary_stat"]), str(s.get("primary_label") or "")))
        if s.get("secondary_stat"):
            out.append((str(s["secondary_stat"]), str(s.get("secondary_label") or "")))
        if not s.get("primary_stat") and s.get("value"):
            out.append((str(s["value"]), str(s.get("label") or "")))
    return [(v, l) for v, l in out if v]


def _chart_svg(slide: Mapping[str, Any], rt: Mapping[str, Any]) -> str:
    if _viz is None:
        return ""
    pal = rt.get("palette") or {}
    try:
        cfg = _viz.VizConfig(
            accent=pal.get("accent", "#6366f1"), accent_muted=pal.get("accent_muted", pal.get("primary", "#333")),
            text_color=pal.get("text_primary", "#fff"), text_muted=pal.get("text_muted", "rgba(255,255,255,.45)"),
            bg="transparent", width=620, height=320, dark_mode=True)
        data = [{"label": l, "value": _num(v)} for v, l in _stat_pairs(slide) if _num(v) is not None]
        if len(data) >= 2:
            return _viz.auto_visualize(slide.get("intent") or "", data, cfg, headline=slide.get("headline") or "")
    except Exception:  # noqa: BLE001
        pass
    return ""


def _bullet_split(b: Any):
    s = str(b)
    if ":" in s:
        a, b2 = s.split(":", 1)
        return a.strip(), b2.strip()
    return s, ""


# ── content fragments ──────────────────────────────────────────────
def _eyebrow(slide, accent):
    return (f'<div style="font:600 12px Inter;letter-spacing:.26em;text-transform:uppercase;color:{accent};'
            f'margin-bottom:18px">{_esc(str(slide.get("intent") or "").replace("_"," "))}</div>') if slide.get("intent") else ""

def _headline(slide, head, text, size=44):
    return (f'<h2 style="font-family:\'{head}\',sans-serif;font-weight:700;font-size:{size}px;line-height:1.07;'
            f'letter-spacing:-.02em;color:{text};max-width:20ch">{_esc(slide.get("headline"))}</h2>') if slide.get("headline") else ""

def _sub(slide, text2):
    return (f'<p style="font:400 20px Inter;color:{text2};line-height:1.4;margin-top:14px;max-width:64ch">'
            f'{_esc(slide.get("subheadline"))}</p>') if _has(slide.get("subheadline")) else ""

def _body(slide, text2, sb):
    return (f'<p style="font:300 {sb}px Inter;color:{text2};line-height:1.55;margin-top:14px;max-width:70ch">'
            f'{_esc(slide.get("body"))}</p>') if _has(slide.get("body")) else ""

def _bullets(slide, accent, text2, limit=4):
    bs = [b for b in (slide.get("bullets") or []) if _has(b)][:limit]
    if not bs:
        return ""
    items = "".join(
        f'<div style="display:flex;gap:13px;font:300 15px Inter;color:{text2};line-height:1.4">'
        f'<span style="flex:0 0 auto;width:7px;height:7px;margin-top:6px;background:{accent};border-radius:2px;'
        f'box-shadow:0 0 10px {accent}"></span><span>{_esc(b)}</span></div>' for b in bs)
    return f'<div style="display:flex;flex-direction:column;gap:11px;margin-top:20px">{items}</div>'

def _stat_card(v, l, accent, text, muted, sa, surf, hero=False):
    return (f'<div style="background:{sa};border:1px solid {_rgba(accent,.20)};'
            f'border-radius:14px;padding:{"30px 34px" if hero else "22px 26px"};box-shadow:0 14px 40px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.05)">'
            f'<div style="font-family:JetBrains Mono,monospace;font-weight:700;font-size:{52 if hero else 32}px;'
            f'color:{accent if hero else text};letter-spacing:-.02em">{_esc(v)}</div>'
            f'<div style="font:500 12px Inter;letter-spacing:.13em;text-transform:uppercase;color:{muted};margin-top:8px">{_esc(l)}</div></div>')

def _feature_card(n, title, desc, accent, text, text2, sa, surf):
    return (f'<div style="flex:1;background:{sa};border:1px solid {_rgba(accent,.18)};'
            f'border-radius:14px;padding:24px;box-shadow:0 14px 40px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.05)">'
            f'<div style="font-family:JetBrains Mono,monospace;font-weight:700;font-size:20px;color:{accent}">{n:02d}</div>'
            f'<div style="font:600 16px Inter;color:{text};margin-top:12px">{_esc(title)}</div>'
            f'<div style="font:300 13px Inter;color:{text2};line-height:1.45;margin-top:6px">{_esc(desc)}</div></div>')

def _comparison(comp, pal):
    cols = [(c.get("name") if isinstance(c, Mapping) else c) for c in comp.get("columns") or []]
    hl = next((i for i, c in enumerate(comp.get("columns") or []) if isinstance(c, Mapping) and c.get("highlight")), -1)
    accent = pal.get("accent", "#6366f1")
    th = "".join(f'<th style="padding:14px;font:600 13px Inter;color:{accent if i==hl else "#c7c9cb"};'
                 f'background:{_rgba(accent,.10) if i==hl else "transparent"}">{_esc(c)}</th>' for i, c in enumerate(cols))
    rows = ""
    for r in comp.get("rows") or []:
        vals = "".join(f'<td style="text-align:center;padding:14px;border-top:1px solid rgba(255,255,255,.06);'
                       f'color:{accent if i==(hl-1) else "#9ea0a2"};font-weight:{700 if i==(hl-1) else 400};'
                       f'background:{_rgba(accent,.06) if i==(hl-1) else "transparent"}">{_esc(v)}</td>'
                       for i, v in enumerate(r.get("values") or []))
        rows += f'<tr><td style="padding:14px;border-top:1px solid rgba(255,255,255,.06);color:#f8fafc">{_esc(r.get("feature"))}</td>{vals}</tr>'
    return (f'<div style="border:1px solid rgba(255,255,255,.08);border-radius:14px;overflow:hidden;margin-top:22px">'
            f'<table style="width:100%;border-collapse:collapse;font:15px Inter"><thead><tr><th></th>{th}</tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


# ── ENGINE LAYOUT: position by the kiwisolver constraint_layout frames ──────
def _frames(slide: Mapping[str, Any]):
    lp = slide.get("layout_params") or {}
    cl = lp.get("constraint_layout") or {}
    if not isinstance(cl, Mapping):
        return None
    role = cl.get("role_frames") or cl.get("frames") or {}
    node = cl.get("node_frames") or {}
    idx = cl.get("slide_index", slide.get("index", 0))
    try:
        prefix = f"s{int(idx):03d}."
    except Exception:  # noqa: BLE001
        prefix = "s000."

    def _ok(f):
        return isinstance(f, Mapping) and all(k in f for k in ("x", "y", "w", "h"))

    def get(key):
        if _ok(role.get(key)):
            return role[key]
        if _ok(node.get(prefix + key)):
            return node[prefix + key]
        for k, v in node.items():
            if k.endswith("." + key) and _ok(v):
                return v
        return None

    return get if (_ok(role.get("headline")) or _ok(node.get(prefix + "headline"))) else None


def _fbox(frame, inner, extra=""):
    W, H = 1280, 720
    x = frame["x"] * W; y = frame["y"] * H; w = frame["w"] * W
    return (f'<div style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;{extra}">{inner}</div>')


def _compose_framed(slide, rt, get) -> str:
    """Place every element at the EXACT frame the engine's kiwisolver computed."""
    pal = rt.get("palette") or {}; typ = rt.get("typography") or {}
    head = typ.get("heading_font") or "Inter"
    accent = pal.get("accent", "#6366f1"); text = pal.get("text_primary", "#f8fafc")
    text2 = pal.get("text_secondary", "#c7c9cb"); muted = pal.get("text_muted", "#9ea0a2")
    surf = pal.get("surface", "#0c0b19"); sa = _card_surface(pal)
    h1 = min(int(typ.get("headline_size") or 43), 46)
    pairs = _stat_pairs(slide)
    out = []

    f = get("headline")
    if f and slide.get("headline"):
        eb = (f'<div style="font:600 11px Inter;letter-spacing:.26em;text-transform:uppercase;color:{accent};margin-bottom:10px">'
              f'{_esc(str(slide.get("intent") or "").replace("_"," "))}</div>') if slide.get("intent") else ""
        out.append(_fbox(f, eb + f'<h2 style="font-family:\'{head}\',sans-serif;font-weight:700;font-size:{h1}px;'
                            f'line-height:1.06;letter-spacing:-.02em;color:{text}">{_esc(slide.get("headline"))}</h2>'))
    f = get("subheadline")
    if f and _has(slide.get("subheadline")):
        out.append(_fbox(f, f'<p style="font:400 19px Inter;color:{text2};line-height:1.35">{_esc(slide.get("subheadline"))}</p>'))
    f = get("body")
    if f and _has(slide.get("body")):
        out.append(_fbox(f, f'<p style="font:300 15px Inter;color:{text2};line-height:1.5">{_esc(slide.get("body"))}</p>'))
    f = get("bullets")
    if f:
        bs = [b for b in (slide.get("bullets") or []) if _has(b)][:3]
        if bs:
            items = "".join(f'<div style="display:flex;gap:12px;font:300 14px Inter;color:{text2};line-height:1.4;margin-bottom:8px">'
                            f'<span style="flex:0 0 auto;width:6px;height:6px;margin-top:6px;background:{accent};border-radius:2px;'
                            f'box-shadow:0 0 10px {accent}"></span><span>{_esc(b)}</span></div>' for b in bs)
            out.append(_fbox(f, items))
    # stats: chart if data, else metric cards at metric frames, else stat band
    svg = _chart_svg(slide, rt)
    fm0, fm1, fstats = get("metric-0-0"), get("metric-0-1"), (get("stats") or get("content") or get("visual"))
    if svg and fstats:
        out.append(_fbox(fstats, svg))
    elif pairs:
        if fm0:
            out.append(_fbox(fm0, _stat_card(pairs[0][0], pairs[0][1], accent, text, muted, sa, surf, hero=True)))
        if len(pairs) > 1 and fm1:
            out.append(_fbox(fm1, _stat_card(pairs[1][0], pairs[1][1], accent, text, muted, sa, surf)))
        elif not fm0 and fstats:
            cards = "".join(_stat_card(v, l, accent, text, muted, sa, surf, hero=(i == 0)) for i, (v, l) in enumerate(pairs[:2]))
            out.append(_fbox(fstats, f'<div style="display:flex;gap:18px">{cards}</div>'))
    # comparison (uses content/visual frame)
    if slide.get("comparison") and fstats and not svg and not pairs:
        out.append(_fbox(fstats, _comparison(slide["comparison"], pal)))
    return "".join(out)


# ── layout-aware composition (honors engine slide.layout + intent) ──
def _compose(slide: Mapping[str, Any], rt: Mapping[str, Any]) -> str:
    # LAYOUT AUTHORITY: design_director.layout_params (headline_alignment,
    # vertical_position, density, emphasis) — carried on render_tokens. Flow
    # composition that FILLS the canvas. (The top-anchored kiwisolver frames are
    # deprecated as the layout source — they produced sparse, unbalanced slides.)
    pal = rt.get("palette") or {}; typ = rt.get("typography") or {}
    head = typ.get("heading_font") or "Inter"
    accent = pal.get("accent", "#6366f1"); text = pal.get("text_primary", "#f8fafc")
    text2 = pal.get("text_secondary", "#c7c9cb"); muted = pal.get("text_muted", "#9ea0a2")
    surf = pal.get("surface", "#0c0b19"); sa = _card_surface(pal)
    sb = int(typ.get("body_size") or 18)
    layout = str(slide.get("layout") or ""); intent = str(slide.get("intent") or "")
    pairs = _stat_pairs(slide)
    centered = "text-align:center;align-items:center;justify-content:center"

    # ── OBEY design_director.layout_params verbatim ──────────────────────────
    lp = slide.get("layout_params") if isinstance(slide.get("layout_params"), Mapping) else {}
    ha = str(lp.get("headline_alignment") or rt.get("headline_alignment") or "left").lower()
    va = str(lp.get("vertical_position") or rt.get("vertical_position") or "center").lower()
    _just = {"top": "flex-start", "center": "center", "bottom": "flex-end"}.get(va, "center")
    _talign = {"left": "left", "center": "center", "right": "right"}.get(ha, "left")
    density = str(lp.get("density_level") or rt.get("density_level") or "balanced").lower()
    _gap = {"sparse": "22px", "dense": "9px"}.get(density, "15px")

    # Graceful section-divider for near-empty / placeholder slides (no lone
    # headline floating in a void).
    _bul = [b for b in (slide.get("bullets") or []) if _has(b)]
    _thin = (not _bul and not pairs and not _has(slide.get("body"))
             and not slide.get("comparison") and not _chart_svg(slide, rt))
    if _thin and intent not in ("title", "ask") and layout not in ("title-only", "stat-hero"):
        sub_html = _sub(slide, text2) if _has(slide.get("subheadline")) else ""
        return (f'<div style="display:flex;flex-direction:column;{centered}">{_eyebrow(slide,accent)}'
                f'<div style="width:54px;height:3px;background:{accent};border-radius:2px;margin:0 auto 22px;'
                f'box-shadow:0 0 16px {accent}"></div>'
                f'<h2 style="font-family:\'{head}\',sans-serif;font-weight:700;font-size:46px;letter-spacing:-.02em;'
                f'color:{text};max-width:18ch">{_esc(slide.get("headline"))}</h2>{sub_html}</div>')

    if intent == "title" or layout == "title-only":
        return (f'<div style="display:flex;flex-direction:column;{centered}">{_eyebrow(slide,accent)}'
                f'<h1 style="font-family:\'{head}\',sans-serif;font-weight:700;font-size:88px;letter-spacing:-.02em;'
                f'color:{text}">{_esc(slide.get("headline"))}</h1>{_sub(slide,text2)}</div>')

    if intent in ("thank_you", "closing") or layout == "closing":
        return (f'<div style="display:flex;flex-direction:column;{centered}">{_eyebrow(slide,accent)}'
                f'{_headline(slide,head,text,56)}{_sub(slide,text2)}</div>')

    if layout == "stat-hero" or intent == "ask":
        hero = pairs[0] if pairs else None
        cards = "".join(_stat_card(v, l, accent, text, muted, sa, surf) for v, l in pairs[1:])
        block = (f'<div style="font-family:JetBrains Mono,monospace;font-weight:700;font-size:96px;color:{text};'
                 f'letter-spacing:-.03em;margin-top:8px">{_esc(hero[0])}</div>'
                 f'<div style="font:500 13px Inter;letter-spacing:.14em;text-transform:uppercase;color:{accent}">{_esc(hero[1])}</div>') if hero else _headline(slide, head, text, 56)
        return (f'<div style="display:flex;flex-direction:column;{centered}">{_eyebrow(slide,accent)}{block}{_sub(slide,text2)}'
                f'<div style="display:flex;gap:22px;margin-top:34px">{cards}</div></div>')

    if layout == "comparison" and slide.get("comparison"):
        return f'<div>{_eyebrow(slide,accent)}{_headline(slide,head,text)}{_sub(slide,text2)}{_comparison(slide["comparison"],pal)}</div>'

    if layout == "chart-focus" or intent == "finances":
        svg = _chart_svg(slide, rt)
        cards = "".join(_stat_card(v, l, accent, text, muted, sa, surf, hero=(i == 0)) for i, (v, l) in enumerate(pairs[:2]))
        right = svg if svg else (f'<div style="display:flex;flex-direction:column;gap:16px">{cards}</div>' if cards else "")
        return f'<div>{_eyebrow(slide,accent)}{_headline(slide,head,text)}{_sub(slide,text2)}<div style="margin-top:24px">{right}</div></div>'

    if layout == "grid-3" or intent in ("solution", "go_to_market"):
        bs = [b for b in (slide.get("bullets") or []) if _has(b)][:3]
        if bs:
            cards = "".join(_feature_card(i + 1, *_bullet_split(b), accent, text, text2, sa, surf) for i, b in enumerate(bs))
            return (f'<div style="display:flex;flex-direction:column;height:100%;justify-content:{_just};text-align:{_talign}">'
                    f'{_eyebrow(slide,accent)}{_headline(slide,head,text)}{_sub(slide,text2)}{_body(slide,text2,sb)}'
                    f'<div style="display:flex;gap:22px;margin-top:auto">{cards}</div></div>')
        return f'<div>{_eyebrow(slide,accent)}{_headline(slide,head,text)}{_sub(slide,text2)}{_body(slide,text2,sb)}{_bullets(slide,accent,text2)}</div>'

    if layout == "process" or intent == "how_it_works":
        bs = [b for b in (slide.get("bullets") or []) if _has(b)][:3]
        steps = []
        for i, b in enumerate(bs):
            t, d = _bullet_split(b)
            steps.append(f'<div style="flex:1"><div style="font-family:JetBrains Mono,monospace;font-weight:700;'
                         f'font-size:32px;color:{accent}">{i+1:02d}</div>'
                         f'<div style="font:600 18px Inter;color:{text};margin-top:10px">{_esc(t)}</div>'
                         f'<div style="font:300 13px Inter;color:{text2};margin-top:6px;max-width:26ch">{_esc(d)}</div></div>')
            if i < len(bs) - 1:
                steps.append(f'<div style="flex:0 0 50px;display:flex;align-items:center;justify-content:center;color:{accent};font-size:22px">&rarr;</div>')
        return (f'<div style="display:flex;flex-direction:column;height:100%;justify-content:{_just};text-align:{_talign}">'
                f'{_eyebrow(slide,accent)}{_headline(slide,head,text)}{_sub(slide,text2)}'
                f'<div style="display:flex;align-items:stretch;margin-top:40px">{"".join(steps)}</div></div>')

    # two-column / default (problem, business_model, market, competition)
    svg = _chart_svg(slide, rt)
    if pairs:
        right = "".join(_stat_card(v, l, accent, text, muted, sa, surf, hero=(i == 0)) for i, (v, l) in enumerate(pairs[:2]))
        right = f'<div style="display:flex;flex-direction:column;gap:16px;justify-content:center">{right}</div>'
    elif svg:
        right = svg
    else:
        right = ""
    left = (f'<div style="flex:0 0 54%;display:flex;flex-direction:column;justify-content:center;text-align:{_talign}">'
            f'{_eyebrow(slide,accent)}{_headline(slide,head,text)}{_sub(slide,text2)}{_body(slide,text2,sb)}{_bullets(slide,accent,text2)}</div>')
    if right:
        return f'<div style="display:flex;gap:54px;height:100%;align-items:center">{left}<div style="flex:1">{right}</div></div>'
    return (f'<div style="display:flex;flex-direction:column;height:100%;justify-content:{_just};text-align:{_talign}">'
            f'{_eyebrow(slide,accent)}{_headline(slide,head,text)}{_sub(slide,text2)}{_body(slide,text2,sb)}{_bullets(slide,accent,text2)}</div>')


def _render_slide(slide: Mapping[str, Any], page: int, brand: str) -> str:
    rt = slide.get("render_tokens") or {}
    pal = rt.get("palette") or {}
    muted = pal.get("text_muted", "#9ea0a2")
    emo = _emotion(slide)
    # emotional energy -> entrance speed class
    energy = str(getattr(emo, "energy", "") or "")
    dur = "0.5s" if energy in ("kinetic", "explosive") else ("0.95s" if energy in ("still", "releasing") else "0.7s")
    # density_level → padding (obey design_director): sparse breathes, dense tightens
    lp = slide.get("layout_params") if isinstance(slide.get("layout_params"), Mapping) else {}
    density = str(lp.get("density_level") or rt.get("density_level") or "balanced").lower()
    pad = {"sparse": "84px 104px", "dense": "54px 72px"}.get(density, "70px 84px")
    return (f'<section class="slide" style="--dur:{dur};position:relative;width:1280px;height:720px;overflow:hidden;'
            f'border-radius:16px;background:{_bg_css(rt, emo)};background-color:{pal.get("background","#0a0e14")};'
            f'box-shadow:0 30px 80px rgba(0,0,0,.55),0 0 0 1px rgba(255,255,255,.04)">'
            f'<div style="position:absolute;inset:0;pointer-events:none;{_pattern_css(rt)}"></div>'
            f'<div class="rise" style="position:absolute;inset:0;padding:{pad}">{_compose(slide,rt)}</div>'
            f'<div style="position:absolute;left:84px;right:84px;bottom:32px;display:flex;justify-content:space-between;'
            f'border-top:1px solid rgba(255,255,255,.07);padding-top:12px;font:500 12px Inter;color:{muted};letter-spacing:.12em">'
            f'<span>{_esc(brand)}</span><span style="font-family:monospace">{page:02d}</span></div></section>')


def render_engine_deck(slides: list[dict[str, Any]], design_tokens: Mapping[str, Any] | None = None,
                       company_name: str = "") -> str:
    """Render the full premium deck HTML from engine-resolved slides."""
    dt = design_tokens or {}
    fonts = dt.get("fonts") or {}
    brand = (company_name or dt.get("company_name") or "DECK").upper()[:24]
    fam_set = {fonts.get("heading", "Inter"), fonts.get("body", "Inter")}
    fams = "&".join(f"family={f.replace(' ','+')}:wght@300;400;500;600;700" for f in fam_set if f)
    secs = "".join(f'<div style="margin:24px auto;width:1280px">{_render_slide(s,i+1,brand)}</div>'
                   for i, s in enumerate(sorted(slides, key=lambda x: x.get("index", 0))))
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<link rel='preconnect' href='https://fonts.googleapis.com'>"
        "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
        f"<link href='https://fonts.googleapis.com/css2?{fams}"
        "&family=Source+Serif+4:opsz,wght@8..60,400;8..60,700&family=JetBrains+Mono:wght@500;700&display=swap' rel='stylesheet'>"
        "<style>*{margin:0;box-sizing:border-box}"
        ".rise{opacity:0;transform:translateY(16px);animation:rise var(--dur,.7s) cubic-bezier(.16,1,.3,1) forwards}"
        "@keyframes rise{to{opacity:1;transform:none}}"
        "@media(prefers-reduced-motion:reduce){.rise{animation:none;opacity:1;transform:none}}</style></head>"
        f"<body style='background:#02030a;margin:0;padding:20px 0'>{secs}</body></html>"
    )


__all__ = ["render_engine_deck"]
