#!/usr/bin/env python3
"""LAYOUT INTELLIGENCE DEMO — one visual page showing everything the layout
engines produce, end to end, with zero LLM:

  1. slide_composition  → slot geometry maps (where each block goes per kit)
  2. composition_engine → golden/balance/whitespace/focal scores per kit
  3. intent_engine      → which layout it picks per slide intent (+ score/why)
  4. gestalt_engine     → grouping plan + perception audit per sample slide

Run: venv\\Scripts\\python.exe _layout_demo.py
"""
import sys, html
from types import SimpleNamespace as NS
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.services.v4.layout.slide_composition import build_composition_plan
from app.services.v4.composition_engine import score_composition
from app.services.v4.layout.intent_engine import select_layout, select_layout_candidates
from app.services.v4.gestalt_engine import GElement, build_gestalt_plan, score_gestalt
from app.services.v4.layout.modern_layouts import modern_slots_for_kit

E = lambda s: html.escape(str(s))
OUT = ROOT / "qa_outputs" / "layout_demo.html"

_ROLE_COLOR = {
    "headline": "#60a5fa", "subheadline": "#93c5fd", "stats": "#34d399",
    "chart": "#fbbf24", "visual": "#fbbf24", "cards": "#f472b6", "body": "#a78bfa",
}
KITS = ["TitleHero", "StatHero", "ChartBlock", "FeatureGrid", "ComparisonBlock",
        "TimelineBlock", "TeamGrid", "DiagramBlock", "FullBleedImage", "GlassCard"]

# Mini-canvas font sizes per content_bible font_level (scaled ~0.27 of 1920w).
_MINI_FONT = {"mega": 30, "display": 24, "h1": 19, "h2": 16, "h3": 12, "body": 10, "base": 9, "caption": 9}
_SAMPLE = {
    "headline": "AI matches truck loads to carriers in seconds",
    "subheadline": "Eliminating 35% empty miles across the freight network",
    "body": "Northwind's autonomous brokerage books freight instantly, replacing the manual broker desk with real-time matching and dynamic pricing.",
}
_SAMPLE_STATS = [("9×", "Load growth"), ("97%", "Carrier retention"), ("8s", "Avg match time")]
_SAMPLE_CARDS = ["Real-time load matching", "Dynamic pricing engine", "Zero manual booking"]


def _slot_content(slot_id: str, font_px: int, accent: str) -> str:
    if slot_id == "headline":
        return f'<div style="font-weight:800;line-height:1.05;color:#fff">{E(_SAMPLE["headline"])}</div>'
    if slot_id == "subheadline":
        return f'<div style="color:#9fb0c8;line-height:1.3">{E(_SAMPLE["subheadline"])}</div>'
    if slot_id == "body":
        return f'<div style="color:#9fb0c8;line-height:1.4">{E(_SAMPLE["body"])}</div>'
    if slot_id == "stats":
        cells = "".join(
            f'<div style="text-align:center"><div style="font:800 {font_px}px monospace;color:{accent};line-height:1">{E(v)}</div>'
            f'<div style="font-size:7px;color:#8a98ad;margin-top:2px">{E(l)}</div></div>'
            for v, l in _SAMPLE_STATS)
        return f'<div style="display:flex;gap:10px;justify-content:center;align-items:flex-end;height:100%">{cells}</div>'
    if slot_id in ("chart", "visual"):
        import math
        bars = "".join(f'<div style="width:14%;height:{h}%;background:linear-gradient(180deg,{accent},{accent}55);border-radius:2px"></div>'
                       for h in (35, 55, 48, 72, 90))
        return f'<div style="display:flex;gap:6px;align-items:flex-end;justify-content:center;height:100%;padding-bottom:4px">{bars}</div>'
    if slot_id == "cards":
        cells = "".join(
            f'<div style="flex:1;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:5px;padding:6px">'
            f'<div style="width:7px;height:7px;border-radius:50%;background:{accent};margin-bottom:5px"></div>'
            f'<div style="font-size:8px;color:#cfdaeb;line-height:1.25">{E(c)}</div></div>'
            for c in _SAMPLE_CARDS)
        return f'<div style="display:flex;gap:8px;height:100%;align-items:stretch">{cells}</div>'
    return f'<div style="color:#9fb0c8">{E(slot_id)}</div>'


def filled_card(kit: str, accent: str = "#34d399", slots=None, title=None) -> str:
    if slots is None:
        plan = build_composition_plan(kit_component=kit,
                                      props={"headline": _SAMPLE["headline"], "subheadline": _SAMPLE["subheadline"]},
                                      layout_key="demo", density="balanced")
        slots = [s.to_dict() for s in plan.slots]
    blocks = ""
    for d in slots:
        fpx = _MINI_FONT.get(d["font_level"], 11)
        align = d.get("alignment", "left")
        blocks += (f'<div class="fslot" style="left:{d["x_pct"]}%;top:{d["y_pct"]}%;'
                   f'width:{d["width_pct"]}%;height:{d["height_pct"]}%;font-size:{fpx}px;text-align:{align};'
                   f'-webkit-line-clamp:{d["max_lines"]}">{_slot_content(d["id"], fpx, accent)}</div>')
    return (f'<div class="card"><div class="kit-name">{E(title or kit)}</div>'
            f'<div class="canvas filled">{blocks}</div></div>')


def filled_card_modern(kit: str, accent: str = "#34d399") -> str:
    name, slots = modern_slots_for_kit(kit)
    return filled_card(kit, accent=accent, slots=slots, title=f"{kit} → {name}")


def slot_map_card(kit: str) -> str:
    plan = build_composition_plan(kit_component=kit,
                                  props={"headline": "Headline goes here", "subheadline": "Supporting line"},
                                  layout_key="demo", density="balanced")
    slots = ""
    for s in plan.slots:
        d = s.to_dict()
        col = _ROLE_COLOR.get(d["id"], "#94a3b8")
        slots += (f'<div class="slot" style="left:{d["x_pct"]}%;top:{d["y_pct"]}%;'
                  f'width:{d["width_pct"]}%;height:{d["height_pct"]}%;border-color:{col};color:{col}">'
                  f'<b>{E(d["id"])}</b><span>{E(d["font_level"])} · ≤{d["max_lines"]}ln · p{d["visual_priority"]}</span></div>')
    return (f'<div class="card"><div class="kit-name">{E(kit)}</div>'
            f'<div class="canvas">{slots}</div>'
            f'<div class="meta">{len(plan.slots)} slots · fallback → {E(plan.fallback_layouts[0])}</div></div>')


def score_bar(label: str, val: float) -> str:
    pct = int(val * 100)
    return (f'<div class="bar-row"><span class="bl">{E(label)}</span>'
            f'<div class="bt"><div class="bf" style="width:{pct}%"></div></div>'
            f'<span class="bv">{val:.2f}</span></div>')


def comp_card(kit: str) -> str:
    has_img = kit in ("FullBleedImage", "EditorialImage")
    sc = score_composition(kit_id=kit, variant="demo", content_density=0.5,
                           has_image=has_img, element_count=3)
    bars = (score_bar("golden ratio", sc.golden_ratio) + score_bar("balance", sc.balance)
            + score_bar("whitespace", sc.whitespace) + score_bar("alignment", sc.alignment)
            + score_bar("focal point", sc.focal_point))
    return (f'<div class="card"><div class="kit-name">{E(kit)} '
            f'<span class="overall">{sc.overall:.2f}</span></div>{bars}</div>')


def _sample_slide(intent: str) -> NS:
    s = NS(intent=intent, headline="Sample headline for this slide", subheadline="",
           bullets=[], stat_blocks=[], chart=None, comparison=None, timeline=None,
           team_members=[], quote="", layout="", purpose="pitch_deck", body="", image_url=None,
           image_prompt=None, render_decision={}, template_kit_component="")
    if intent in ("solution", "features"):
        s.bullets = ["Real-time matching", "Dynamic pricing", "Zero manual steps"]
    if intent in ("traction", "market", "financials"):
        s.stat_blocks = [{"value": "9x", "label": "Growth"}, {"value": "97%", "label": "Retention"}]
    if intent == "market":
        s.chart = {"data": [{"label": "21", "value": 10}, {"label": "22", "value": 40}]}
    if intent == "competition":
        s.comparison = {"columns": [{"name": "Us"}, {"name": "Them"}],
                        "rows": [{"feature": "Speed", "values": ["8s", "45m"]}, {"feature": "Cost", "values": ["-15%", "0"]}]}
    if intent == "roadmap":
        s.timeline = {"events": [{"date": "Q1", "title": "Launch"}, {"date": "Q2", "title": "Scale"}]}
    if intent == "team":
        s.team_members = [{"name": "A", "role": "CEO"}, {"name": "B", "role": "CTO"}]
    if intent == "quote":
        s.quote = "Northwind cut our empty miles by 70%."
    return s


def intent_rows() -> str:
    rows = ""
    intents = ["title", "problem", "solution", "market", "traction", "competition",
               "roadmap", "team", "quote", "financials"]
    for i, intent in enumerate(intents):
        cand = select_layout(slide=_sample_slide(intent), deck_purpose="pitch_deck",
                             deck_index=i, deck_total=len(intents))
        rows += (f'<tr><td>{E(intent)}</td><td class="kit">{E(cand.kit_id)}:{E(cand.layout_variant)}</td>'
                 f'<td>{cand.score:.0f}</td><td class="why">{E(cand.rationale)}</td></tr>')
    return rows


def candidate_fitness() -> str:
    """Top-3 layout candidates per intent with scores + rationale, so the
    'which layout for which slide' decision is visible and debuggable."""
    intents = ["title", "problem", "solution", "market", "traction",
               "competition", "roadmap", "team", "quote", "financials"]
    cards = ""
    for i, intent in enumerate(intents):
        cands = select_layout_candidates(slide=_sample_slide(intent), deck_purpose="pitch_deck",
                                         deck_index=i, deck_total=len(intents), limit=3)
        top = cands[0].score if cands else 0.0
        gap = (cands[0].score - cands[1].score) if len(cands) > 1 else 99.0
        badge = '<span class="badge bd">borderline</span>' if gap < 6 else '<span class="badge cl">clear</span>'
        rows = ""
        for j, c in enumerate(cands):
            pct = max(2, min(100, int(c.score)))
            win = " win" if j == 0 else ""
            rows += (f'<div class="cand{win}"><span class="ck">{E(c.kit_id)}:{E(c.layout_variant)}</span>'
                     f'<div class="cbt"><div class="cbf" style="width:{pct}%"></div></div>'
                     f'<span class="cs">{c.score:.0f}</span></div>'
                     f'<div class="crat">{E(c.rationale)}</div>')
        cards += (f'<div class="card"><div class="kit-name">{E(intent)} {badge}</div>{rows}'
                  f'<div class="meta">winner margin: {gap:.0f} pts</div></div>')
    return cards


def gestalt_section() -> str:
    samples = {
        "traction (stat-hero)": [
            GElement("h", "headline", "text", 28, 0.6), GElement("s", "subheadline", "text", 40, 0.3),
            GElement("st1", "stat", "number", 6, 0.95), GElement("st2", "stat", "number", 6, 0.7),
            GElement("st3", "stat", "number", 6, 0.7)],
        "solution (bullets)": [
            GElement("h", "headline", "text", 30, 0.9),
            GElement("b1", "bullet", "text", 24, 0.4), GElement("b2", "bullet", "text", 22, 0.4),
            GElement("b3", "bullet", "text", 26, 0.4)],
        "overloaded (clutter)": [
            GElement("h", "headline", "text", 30, 0.5), GElement("q", "quote", "text", 40, 0.5),
            GElement("im", "image", "image", 0, 0.5), GElement("st", "stat", "number", 6, 0.5),
            GElement("b1", "bullet", "text", 20, 0.5), GElement("ch", "chart", "chart", 0, 0.5),
            GElement("lb", "label", "text", 8, 0.3)],
    }
    out = ""
    for name, els in samples.items():
        plan = build_gestalt_plan(els, density="balanced", slide_alignment="left")
        audit = score_gestalt(plan)
        groups = "".join(
            f'<div class="ggroup"><b>{E(g.id)}</b> [{E(", ".join(g.member_ids))}] '
            f'container={E(g.container_style)} align={E(g.alignment)}'
            f'{" ★figure" if g.is_figure else ""}</div>' for g in plan.groups)
        viols = "".join(f'<li>{E(v)}</li>' for v in audit.violations) or "<li>none</li>"
        cls = "ok" if audit.overall >= 0.8 else "warn"
        out += (f'<div class="card"><div class="kit-name">{E(name)} '
                f'<span class="overall {cls}">audit {audit.overall:.2f}</span></div>'
                f'{groups}<div class="meta">focal={E(plan.focal_element_id)} · '
                f'gap {plan.intra_group_gap}/{plan.inter_group_gap}px (ratio {plan.proximity_ratio:.1f}) · '
                f'scrim {plan.scrim_intensity:.2f}</div>'
                f'<div class="viol"><b>violations:</b><ul>{viols}</ul></div></div>')
    return out


CSS = """
body{background:#0a0e16;color:#e8eef7;font:14px/1.5 system-ui,sans-serif;margin:0;padding:32px}
h1{font-size:28px;margin:0 0 6px} h2{font-size:18px;margin:36px 0 14px;color:#8fb6ff;border-bottom:1px solid #1e2a3c;padding-bottom:6px}
.sub{color:#7d8aa0;margin-bottom:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
.card{background:#111826;border:1px solid #1e2a3c;border-radius:12px;padding:14px}
.kit-name{font-weight:700;margin-bottom:10px;display:flex;justify-content:space-between;align-items:center}
.overall{font:700 13px monospace;color:#34d399;background:#0f2a1f;padding:2px 8px;border-radius:6px}
.overall.warn{color:#fbbf24;background:#2a230f}
.canvas{position:relative;width:100%;aspect-ratio:16/9;background:#0a0f1a;border:1px solid #243149;border-radius:6px;overflow:hidden}
.slot{position:absolute;border:1.5px dashed;border-radius:4px;display:flex;flex-direction:column;justify-content:center;align-items:center;font-size:10px;text-align:center;background:rgba(255,255,255,.02)}
.slot b{font-size:11px} .slot span{opacity:.7;font-size:8px}
.meta{color:#7d8aa0;font-size:11px;margin-top:8px}
.bar-row{display:flex;align-items:center;gap:8px;margin:4px 0;font-size:12px}
.bl{width:90px;color:#a9b6cc} .bt{flex:1;height:7px;background:#172033;border-radius:4px;overflow:hidden}
.bf{height:100%;background:linear-gradient(90deg,#3b82f6,#34d399)} .bv{width:34px;text-align:right;font:600 11px monospace}
table{width:100%;border-collapse:collapse;font-size:13px} th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #182338}
th{color:#8fb6ff} .kit{font:600 12px monospace;color:#34d399} .why{color:#7d8aa0;font-size:11px} td:nth-child(3){font:600 12px monospace}
.ggroup{font-size:12px;padding:5px 8px;background:#0e1626;border-radius:5px;margin:4px 0;font-family:monospace}
.cand{display:flex;align-items:center;gap:8px;margin-top:8px;font-size:12px}
.cand.win .ck{color:#34d399;font-weight:700}
.ck{width:150px;font:600 11px monospace;color:#a9b6cc;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cbt{flex:1;height:8px;background:#172033;border-radius:4px;overflow:hidden}
.cbf{height:100%;background:linear-gradient(90deg,#3b82f6,#34d399)}
.cs{width:28px;text-align:right;font:700 12px monospace}
.crat{font-size:10px;color:#6b7890;margin:2px 0 0 158px}
.badge{font:600 10px sans-serif;padding:2px 7px;border-radius:6px}
.badge.bd{color:#fbbf24;background:#2a230f} .badge.cl{color:#34d399;background:#0f2a1f}
.viol{margin-top:8px;font-size:11px;color:#fb9aa0} .viol ul{margin:4px 0 0 16px;padding:0}
"""


def main():
    htmlout = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Layout Intelligence Demo</title>
<style>{CSS}</style></head><body>
<h1>Layout Intelligence — Live Demo</h1>
<div class="sub">Everything the layout engines produce, deterministically (no LLM). Generated from the real codebase.</div>

<h2>0 · Layouts with text — CURRENT (generic / centered)</h2>
<div class="sub">Composition slots filled with sample pitch content. Note the repeated "headline-top, content-below, centered" template — the dated 2010s signature.</div>
<div class="grid">{''.join(filled_card(k) for k in KITS)}</div>

<h2>0b · Layouts — MODERN editorial (2026) — <code>modern_layouts</code></h2>
<div class="sub">Same content, 2026 arrangement: off-center anchoring, type-as-hero, asymmetric negative space, varied block weights. This is the before/after.</div>
<div class="grid">{''.join(filled_card_modern(k) for k in KITS)}</div>

<h2>1 · Composition slot maps — <code>slide_composition.build_composition_plan</code></h2>
<div class="sub">Where each content block is positioned per kit (x/y/width/height %, font level, max lines, priority).</div>
<div class="grid">{''.join(slot_map_card(k) for k in KITS)}</div>

<h2>2 · Composition quality scores — <code>composition_engine.score_composition</code></h2>
<div class="sub">Deterministic golden-ratio / balance / whitespace / alignment / focal scoring per kit.</div>
<div class="grid">{''.join(comp_card(k) for k in KITS)}</div>

<h2>3 · Intent → layout selection — <code>intent_engine.select_layout</code></h2>
<div class="sub">Which layout the engine picks for each slide intent, with score and rationale.</div>
<table><tr><th>intent</th><th>chosen kit:variant</th><th>score</th><th>why</th></tr>{intent_rows()}</table>

<h2>3b · Layout fitness — top-3 candidates per slide — <code>select_layout_candidates</code></h2>
<div class="sub">Not just the winner — the runners-up and their scores, so you can see WHY a layout was chosen and when a slide was borderline (small winner margin = could go either way).</div>
<div class="grid">{candidate_fitness()}</div>

<h2>4 · Gestalt grouping + perception audit — <code>gestalt_engine</code></h2>
<div class="sub">Proximity grouping, common-region containers, focal point, figure/ground scrim, and the audit score.</div>
<div class="grid">{gestalt_section()}</div>
</body></html>"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(htmlout, encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
