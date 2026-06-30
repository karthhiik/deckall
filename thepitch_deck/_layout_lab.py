#!/usr/bin/env python3
"""LAYOUT LAB — isolates and verifies every layout-related engine the
DirectorRenderer obeys: intent_engine + rhythm_planner (kit selection),
slide_composition (slot geometry), content_bible (per-intent limits + type
scale), font_level/height placement. One probe slide per content shape; each
SHOULD drive a different kit. Free (no LLM)."""
import re, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.services.v4.rendering_engine.director_renderer import render_director_deck

OUT = ROOT / "qa_outputs" / "director_exp"
OUT.mkdir(parents=True, exist_ok=True)
TOK = {"accent": "#34d399", "background": "#04130d", "surface": "#0a2419",
       "text_primary": "#eafff5", "text_secondary": "rgba(220,255,240,.6)"}


def _lp(i):
    return {"headline_alignment": ["left", "center", "left"][i % 3], "headline_max_width_pct": 60,
            "vertical_position": "center", "density_level": "balanced", "emphasis": "mixed",
            "variant": ["glass", "gradient", "solid"][i % 3], "entry_animation": "fade-up",
            "background_layers": [{"type": "linear-gradient", "angle": 120 + i * 20,
                                   "from": TOK["background"], "to": TOK["surface"], "opacity": 1.0}],
            "accent_placement": "top-left", "accent_color_use": "bold",
            "style_family_id": "minimal_saas", "background_style": "editorial-clean"}


# One probe per content shape → SHOULD select a distinct kit
PROBES = [
    ("title", "Northwind", {"subheadline": "Autonomous freight, solved"}, "TitleHero|CinematicHero|DuotoneHero"),
    ("traction", "9x growth in 90 days",
     {"stat_blocks": [{"primary_stat": "9x", "primary_label": "Growth"},
                      {"primary_stat": "97%", "primary_label": "Retention"}]}, "StatHero|FloatingStat"),
    ("market", "A $1.4T market",
     {"chart_data": [{"label": "21", "value": 10}, {"label": "22", "value": 32}, {"label": "23", "value": 71}]}, "ChartBlock|StatHero"),
    ("competition", "Why we win",
     {"comparison": {"columns": [{"name": "Us", "highlight": True}, {"name": "Them"}],
                     "rows": [{"feature": "Speed", "values": ["8s", "45m"]}, {"feature": "Cost", "values": ["-15%", "+0%"]}]}}, "ComparisonBlock"),
    ("roadmap", "Where we're headed",
     {"timeline": {"events": [{"date": "Q1", "title": "Launch"}, {"date": "Q2", "title": "Scale"}, {"date": "Q3", "title": "Expand"}]}}, "TimelineBlock"),
    ("team", "The team",
     {"team_members": [{"name": "A", "role": "CEO"}, {"name": "B", "role": "CTO"}, {"name": "C", "role": "COO"}]}, "TeamGrid"),
    ("solution", "Our solution",
     {"bullets": ["Real-time matching", "Dynamic pricing engine", "Zero manual booking steps"]}, "FeatureGrid|BentoGrid|GlassCard|TitleHero"),
    ("quote", "What customers say",
     {"quote": "Northwind cut our empty miles by 70%."}, "QuoteBlock"),
]


def main():
    slides = []
    for i, (intent, headline, extra, _exp) in enumerate(PROBES):
        s = {"index": i, "intent": intent, "headline": headline, "layout_params": _lp(i)}
        s.update(extra)
        slides.append(s)
    html, cov = render_director_deck(slides, design_tokens=TOK, company_name="LayoutLab", industry="logistics")
    (OUT / "layout_lab.html").write_text(html, encoding="utf-8")

    kits = re.findall(r'data-kit="([^"]*)"', html)
    layouts = re.findall(r'data-layout="([^"]*)"', html)
    slotcounts = re.findall(r'data-slots="(\d+)"', html)
    slotfonts = sorted(set(re.findall(r'class="dr-slot" style="[^"]*font-size:clamp\(\d+px,[\d.]+vw,(\d+)px\)', html)))

    print("LAYOUT LAB — per-probe kit selection")
    print("-" * 72)
    print(f"{'INTENT':<13}{'CHOSEN KIT':<18}{'CANONICAL':<14}{'EXPECTED':<24}{'OK'}")
    checks = []
    for i, (intent, _h, _e, exp) in enumerate(PROBES):
        kit = kits[i] if i < len(kits) else "?"
        canon = layouts[i] if i < len(layouts) else "?"
        ok = any(e in kit for e in exp.split("|"))
        checks.append(ok)
        print(f"{intent:<13}{kit:<18}{canon:<14}{exp:<24}{'PASS' if ok else 'FAIL'}")

    print("-" * 72)
    def show(label, cond, ev=""):
        print(f"  [{'PASS' if cond else 'FAIL'}] {label:42} {ev}")

    show("intent_engine picks varied kits", len(set(kits)) >= 6, f"{len(set(kits))} distinct: {sorted(set(kits))}")
    show("kit matches content shape", all(checks), f"{sum(checks)}/{len(checks)} probes correct")
    show("slide_composition slots present", all(int(c) >= 1 for c in slotcounts), f"slot counts: {slotcounts}")
    show("font_level honored (size variety)", len(slotfonts) >= 3, f"distinct slot sizes: {slotfonts}")
    show("rhythm: no 3 identical adjacent", _no_triple(kits), f"sequence: {kits}")
    eng = cov["engines_used"]
    show("content_bible obeyed", eng.get("content_bible"), "")
    show("rhythm_planner obeyed", eng.get("rhythm_planner"), "")
    show("intent_engine obeyed", eng.get("intent_engine"), "")
    print(f"\n  engines_used: {eng}")
    print(f"  wrote {OUT / 'layout_lab.html'}")


def _no_triple(seq):
    for i in range(len(seq) - 2):
        if seq[i] and seq[i] == seq[i + 1] == seq[i + 2]:
            return False
    return True


if __name__ == "__main__":
    main()
