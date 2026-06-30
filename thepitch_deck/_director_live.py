#!/usr/bin/env python3
"""LIVE validation for the DirectorRenderer experiment.

Runs the REAL content_pipeline once, then renders the SAME generated slides
through BOTH premium_renderer and director_renderer, using the REAL Design
Director layout_params + real design_tokens. Reports decision coverage on a
genuine (non-fixture) deck. One deck only — minimal credit usage.
"""
import asyncio, io, sys, json
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

COMPANY, INDUSTRY = "Lumen", "fintech"
QUERY = ("Lumen is an AI-native treasury platform that automates cash forecasting "
         "and FX hedging for mid-market companies. Create an investor pitch deck. "
         "We have $4.2M ARR, 280 customers, growing 6x year over year.")
analysis = {
    "detected_purpose": "pitch_deck", "detected_audience": "Investors",
    "audience_sophistication": "investor", "detected_industry": INDUSTRY,
    "detected_company_name": COMPANY,
    "entities": [{"type": "company", "value": COMPANY, "confidence": 1.0}],
    "suggested_narrative_arc": "problem_solution", "suggested_slide_count": 6,
    "input_richness_score": 0.8, "confidence": 0.9,
}


async def progress(stage, payload):
    pass


def _tokens_to_director(t: dict) -> dict:
    t = t or {}
    return {
        "accent": t.get("accent") or t.get("primary") or t.get("brand") or "#888",
        "background": t.get("background") or t.get("bg") or "#0a0a0a",
        "surface": t.get("surface") or t.get("background") or "#151515",
        "text_primary": t.get("text_primary") or t.get("on_background") or "#ffffff",
        "text_secondary": t.get("text_secondary") or t.get("muted") or "rgba(255,255,255,.6)",
    }


async def main():
    from app.services.v4.content_pipeline import V4ContentPipeline
    from app.services.v4.rendering_engine.premium_renderer import render_premium_deck
    from app.services.v4.rendering_engine.director_renderer import render_director_deck

    pipeline = V4ContentPipeline()
    print("running live pipeline (premium mode)...", flush=True)
    result = await pipeline.generate(
        project_id="dir_live_001", user_id="local_dev", user_query=QUERY,
        analysis=analysis, mode="premium", purpose="pitch_deck",
        industry=INDUSTRY, company_name=COMPANY, target_slide_count=6,
        generate_images=False, progress=progress,
    )
    print("pipeline complete; slides:", len(result.slides), flush=True)

    slide_dicts = []
    for s in result.slides:
        slide_dicts.append({
            "index": s.index, "intent": s.intent or "", "headline": s.headline or "",
            "subheadline": getattr(s, "subheadline", "") or "",
            "bullets": list(getattr(s, "bullets", []) or []),
            "stat_blocks": list(getattr(s, "stat_blocks", []) or []),
            "chart": getattr(s, "chart", None),
            "layout_params": s.layout_params if isinstance(s.layout_params, dict) else {},
        })

    tokens = _tokens_to_director(result.design_tokens or {})
    out = ROOT / "qa_outputs" / "director_exp"
    out.mkdir(parents=True, exist_ok=True)

    p_html = render_premium_deck(slides=slide_dicts, company_name=COMPANY, industry=INDUSTRY, description=QUERY)
    d_html, cov = render_director_deck(slide_dicts, design_tokens=tokens, company_name=COMPANY, industry=INDUSTRY)
    (out / f"LIVE_{COMPANY}_premium.html").write_text(p_html, encoding="utf-8")
    (out / f"LIVE_{COMPANY}_director.html").write_text(d_html, encoding="utf-8")

    pal_dir = tokens["accent"].lower() in d_html.lower()
    pal_prem = tokens["accent"].lower() in p_html.lower()
    print("\n── LIVE DECK COVERAGE (real Design Director output) ──")
    print("upstream accent decision :", tokens["accent"])
    print("director coverage %      :", cov["director_coverage_pct"])
    print("premium coverage %       :", cov["premium_coverage_pct"])
    print("director palette fidelity:", pal_dir)
    print("premium palette fidelity :", pal_prem)
    # which real fields the Director actually populated this run
    hits = {k: v for k, v in cov["field_hits"].items() if v > 0}
    print("real fields populated    :", json.dumps(hits))
    print("wrote LIVE decks to", out)


asyncio.run(main())
