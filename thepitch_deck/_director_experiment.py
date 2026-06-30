#!/usr/bin/env python3
"""DirectorRenderer experiment harness (deterministic phase).

Builds fixtures that exercise EVERY Design-Director decision, renders each deck
through BOTH the production premium_renderer and the experimental
director_renderer, and measures decision coverage + palette fidelity + diversity.

NO production code is modified. Free (no LLM). Run:
    venv\\Scripts\\python.exe _director_experiment.py
"""
import json, os, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.services.v4.rendering_engine.director_renderer import (
    render_director_deck, DIRECTOR_FIELDS, PREMIUM_CONSUMED,
)
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

OUT = ROOT / "qa_outputs" / "director_exp"
OUT.mkdir(parents=True, exist_ok=True)

# 5 companies across industries, each with a DISTINCT upstream palette decision.
COMPANIES = [
    ("CarbonLoop", "climate", {"accent": "#34d399", "background": "#04130d", "surface": "#0a2419",
                               "text_primary": "#eafff5", "text_secondary": "rgba(220,255,240,.6)"}),
    ("VaultPay", "fintech", {"accent": "#60a5fa", "background": "#060b18", "surface": "#0d1a33",
                             "text_primary": "#eaf1ff", "text_secondary": "rgba(220,235,255,.6)"}),
    ("HelixBio", "biotech", {"accent": "#f472b6", "background": "#150512", "surface": "#2a0a22",
                             "text_primary": "#ffeaf7", "text_secondary": "rgba(255,220,245,.6)"}),
    ("NeuraInfra", "ai", {"accent": "#a855f7", "background": "#0b0518", "surface": "#1a0d2e",
                          "text_primary": "#f3eaff", "text_secondary": "rgba(235,220,255,.6)"}),
    ("FleetIQ", "logistics", {"accent": "#fbbf24", "background": "#161002", "surface": "#2a1f06",
                              "text_primary": "#fff8e6", "text_secondary": "rgba(255,245,220,.6)"}),
]

VARIANTS = ["glass", "gradient", "solid", "duotone", "image"]
EMPHASES = ["typography", "stats", "quote", "image", "mixed"]
ANIMS = ["fade-up", "slide-in", "zoom", "fade-up", "none"]
DENSITY = ["sparse", "balanced", "dense", "balanced", "sparse"]
ALIGN = ["left", "center", "left", "right", "center"]
ACCENT_POS = ["top-left", "left", "top-right", "bottom-left", "top-left"]
EMPH_ANIM = ["glow", "pulse", None, "float", "glow"]


def _layout_params(i: int, tok: dict) -> dict:
    """Full Design-Director decision set for slide i — exercises every field."""
    return {
        "headline_alignment": ALIGN[i % 5],
        "headline_max_width_pct": 48 + (i % 5) * 8,
        "vertical_position": ["center", "top", "center", "bottom", "center"][i % 5],
        "density_level": DENSITY[i % 5],
        "emphasis": EMPHASES[i % 5],
        "variant": VARIANTS[i % 5],
        "image_treatment": "gradient-scrim",
        "needs_image": (i % 5 == 3),
        "image_role": "hero_background" if i % 5 == 3 else "none",
        "image_prompt": f"editorial hero visual for slide {i+1}" if i % 5 == 3 else None,
        "decorative_style": ["minimal", "geometric", "organic", "editorial", "bold"][i % 5],
        "background_pattern": ["none", "grid", "dots", "mesh", "none"][i % 5],
        "background_style": ["editorial-clean", "data-surface", "brand-hero", "cyber-grid", "editorial-clean"][i % 5],
        "background_layers": [
            {"type": "linear-gradient", "angle": 120 + i * 25, "from": tok["background"], "to": tok["surface"], "opacity": 1.0},
            {"type": "radial-gradient", "at": f"{18 + i*12}% {24 + i*8}%", "color": tok["accent"], "opacity": 0.30},
        ] + ([{"type": "grid", "color": tok["accent"], "opacity": 0.07, "size": 48}] if i % 5 == 3 else []),
        "style_family_id": ["minimal_saas", "data_driven", "warm_editorial", "cyber", "bold_contrast"][i % 5],
        "accent_placement": ACCENT_POS[i % 5],
        "icon_style": "lucide",
        "icon_map": ["bolt", "growth", "shield", "target", "network"][: (i % 4) + 1],
        "accent_color_use": "bold" if i % 2 == 0 else "subtle",
        "gradient_angle": 120 + i * 25,
        "overlay_opacity": 0.10 + (i % 5) * 0.04,
        "entry_animation": ANIMS[i % 5],
        "stagger_children": (i % 2 == 0),
        "emphasis_animation": EMPH_ANIM[i % 5],
        "section_gap_multiplier": 1.0 + (i % 3) * 0.25,
        "content_padding_multiplier": 1.0 + (i % 2) * 0.2,
    }


def _slides(company: str, tok: dict) -> list[dict]:
    intents = ["title", "problem", "solution", "traction", "ask", "closing"]
    base = [
        {"headline": f"{company}", "subheadline": "The category-defining platform", "bullets": []},
        {"headline": "35% of value is lost to friction", "subheadline": "An industry stuck on manual process",
         "bullets": ["Slow cycles cost revenue", "No real-time visibility", "Legacy tooling everywhere"]},
        {"headline": "AI that closes the loop in seconds",
         "bullets": ["Instant matching", "Dynamic pricing", "Zero manual steps"],
         "stat_blocks": [{"primary_stat": "8s", "primary_label": "Avg cycle", "secondary_stat": "vs 45m", "secondary_label": "manual"}]},
        {"headline": "9x growth in 90 days",
         "stat_blocks": [{"primary_stat": "9x", "primary_label": "Growth", "secondary_stat": "97%", "secondary_label": "retention"}],
         "chart_data": [{"label": "Q1", "value": 10}, {"label": "Q2", "value": 32}, {"label": "Q3", "value": 71}, {"label": "Q4", "value": 140}]},
        {"headline": "Raising $12M Series A",
         "quote": "We will own the autonomous category.",
         "bullets": ["40% engineering", "35% go-to-market", "25% R&D"]},
        {"headline": "Let's build the future", "subheadline": "The network is ready for capital."},
    ]
    out = []
    for i, b in enumerate(base):
        s = dict(b)
        s["index"] = i
        s["intent"] = intents[i]
        s["layout_params"] = _layout_params(i, tok)
        out.append(s)
    return out


def _palette_fidelity(html: str, tok: dict) -> bool:
    """Does the rendered deck actually use the UPSTREAM accent color?"""
    return tok["accent"].lower() in html.lower()


def main() -> None:
    rows = []
    pairs = []
    for company, industry, tok in COMPANIES:
        slides = _slides(company, tok)
        # DirectorRenderer (faithful)
        d_html, cov = render_director_deck(slides, design_tokens=tok, company_name=company, industry=industry)
        # PremiumRenderer (production)
        p_html = render_premium_deck(slides=slides, company_name=company, industry=industry,
                                     description=f"{company} {industry} pitch")
        df = OUT / f"{company}_director.html"
        pf = OUT / f"{company}_premium.html"
        df.write_text(d_html, encoding="utf-8")
        pf.write_text(p_html, encoding="utf-8")
        pairs.append((company, pf.name, df.name))

        rows.append({
            "company": company, "industry": industry,
            "director_coverage_pct": cov["director_coverage_pct"],
            "premium_coverage_pct": cov["premium_coverage_pct"],
            "director_palette_fidelity": _palette_fidelity(d_html, tok),
            "premium_palette_fidelity": _palette_fidelity(p_html, tok),
            "engines_used": cov["engines_used"],
            "engines_used_count": cov["engines_used_count"],
            "fields_rendered_director": cov["director_rendered_fields"],
            "fields_total": cov["director_total_fields"],
        })

    # ── metrics report ──
    print(f"{'COMPANY':<12}{'IND':<11}{'DIR_COV%':<10}{'PREM_COV%':<11}{'DIR_PAL':<9}{'PREM_PAL':<9}")
    print("-" * 64)
    for r in rows:
        print(f"{r['company']:<12}{r['industry']:<11}{r['director_coverage_pct']:<10}{r['premium_coverage_pct']:<11}"
              f"{str(r['director_palette_fidelity']):<9}{str(r['premium_palette_fidelity']):<9}")
    avg_dir = round(sum(r["director_coverage_pct"] for r in rows) / len(rows), 1)
    avg_prem = round(sum(r["premium_coverage_pct"] for r in rows) / len(rows), 1)
    dir_pal = sum(1 for r in rows if r["director_palette_fidelity"])
    prem_pal = sum(1 for r in rows if r["premium_palette_fidelity"])
    print("-" * 64)
    print(f"AVG decision coverage  → Director {avg_dir}%   Premium {avg_prem}%")
    print(f"Palette fidelity       → Director {dir_pal}/{len(rows)}   Premium {prem_pal}/{len(rows)}")
    eng = rows[0]["engines_used"]
    print(f"Engines OBEYED by Director ({rows[0]['engines_used_count']}/6):")
    for name, used in eng.items():
        print(f"    {'✓' if used else '✗'} {name}")

    # index page
    idx = ['<!DOCTYPE html><meta charset="utf-8"><title>Director Experiment</title>',
           '<style>body{font:15px system-ui;background:#0a0a0a;color:#eee;padding:30px}',
           'a{color:#6cf;display:inline-block;margin:6px 14px 6px 0}h2{margin-top:24px}</style>',
           '<h1>DirectorRenderer vs PremiumRenderer</h1>']
    for company, pf, df in pairs:
        idx.append(f'<h2>{company}</h2><a href="{pf}" target="_blank">PREMIUM</a>'
                   f'<a href="{df}" target="_blank">DIRECTOR</a>')
    (OUT / "index.html").write_text("".join(idx), encoding="utf-8")
    (OUT / "metrics.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"\nWrote {len(pairs)*2} decks + index.html to {OUT}")


if __name__ == "__main__":
    main()
