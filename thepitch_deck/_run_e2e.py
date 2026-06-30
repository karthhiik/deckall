"""Real end-to-end run of the FULL content_pipeline.generate() — live LLMs +
live research. Bypasses only the FastAPI router + Mongo persistence; every
generation engine (research_collector, skeleton, parallel_writer, design_director,
critic, self_correction, compile, deck_grader) runs for real."""
import asyncio, io, json, os, sys, time, traceback
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

COMPANY = "Northwind"
INDUSTRY = "logistics / freight tech"
QUERY = ("Northwind is an autonomous freight brokerage that uses AI to match "
         "truck loads to carriers in seconds, eliminating empty miles. Create an "
         "investor pitch deck. We have $9.8M ARR, 38,000 connected trucks, growing 9x.")

analysis = {
    "detected_purpose": "pitch_deck",
    "detected_audience": "Investors",
    "audience_sophistication": "investor",
    "detected_industry": INDUSTRY,
    "detected_company_name": COMPANY,
    "entities": [
        {"type": "company", "value": COMPANY, "confidence": 1.0},
        {"type": "metric", "value": "$9.8M ARR", "confidence": 1.0},
        {"type": "metric", "value": "38,000 trucks", "confidence": 1.0},
    ],
    "suggested_narrative_arc": "problem_solution",
    "suggested_slide_count": 6,
    "input_richness_score": 0.85,
    "confidence": 0.9,
}

_t0 = time.monotonic()
def log(*a):
    print(f"[{time.monotonic()-_t0:6.1f}s]", *a, flush=True)

async def progress(stage, payload):
    keys = {k: payload[k] for k in list(payload)[:3]} if isinstance(payload, dict) else {}
    log("STAGE", stage, keys)

async def main():
    from app.services.v4.content_pipeline import V4ContentPipeline
    pipeline = V4ContentPipeline()
    log("pipeline constructed; starting generate() mode=premium")
    result = await pipeline.generate(
        project_id="e2e_local_001",
        user_id="local_dev",
        user_query=QUERY,
        analysis=analysis,
        mode="premium",
        purpose="pitch_deck",
        industry=INDUSTRY,
        company_name=COMPANY,
        target_slide_count=6,
        generate_images=False,
        progress=progress,
    )
    log("GENERATE COMPLETE")

    # ── Which engines actually fired (evidence) ──
    slides = result.slides
    lp0 = (slides[0].layout_params or {}) if slides else {}
    log("slides:", len(slides))
    log("research citations:", len(getattr(result.research, "citations", []) or []),
        "news:", len(getattr(result.research, "news_citations", []) or []))
    log("design_director status (slide0):", lp0.get("director_status"),
        "model:", lp0.get("design_model_used"))
    log("critic score:", getattr(result.critic, "overall_score", getattr(result.critic, "score", "?")))
    log("self_correction:", bool(result.self_correction), (result.self_correction or {}).get("accepted") if isinstance(result.self_correction, dict) else None)
    log("deck_grade:", (result.deck_grade or {}).get("overall") if isinstance(result.deck_grade, dict) else result.deck_grade)
    log("compiled_slides:", len(result.compiled_slides or []))

    # dump slide content (proves real LLM-written copy + numbers)
    dump = []
    for s in slides:
        dump.append({
            "index": s.index, "intent": s.intent, "headline": s.headline,
            "subheadline": getattr(s, "subheadline", ""),
            "bullets": getattr(s, "bullets", []),
            "stat_blocks": getattr(s, "stat_blocks", []),
            "director": (s.layout_params or {}).get("director_status"),
        })
    open("qa_outputs/e2e_slides.json", "w", encoding="utf-8").write(json.dumps(dump, indent=2, default=str))
    log("wrote qa_outputs/e2e_slides.json")

    # ── Render the real slides through premium_renderer ──
    from app.services.v4.rendering_engine.premium_renderer import render_premium_deck
    slide_dicts = []
    for s in slides:
        slide_dicts.append({
            "index": s.index, "intent": s.intent or "", "headline": s.headline or "",
            "subheadline": getattr(s, "subheadline", "") or "", "body": getattr(s, "body", "") or "",
            "bullets": list(getattr(s, "bullets", []) or []),
            "stat_blocks": list(getattr(s, "stat_blocks", []) or []),
            "chart": getattr(s, "chart", None), "table": getattr(s, "table", None),
            "timeline": getattr(s, "timeline", None), "comparison": getattr(s, "comparison", None),
            "team_members": list(getattr(s, "team_members", []) or []),
            "image_url": getattr(s, "image_url", "") or "",
            "layout_params": s.layout_params if isinstance(s.layout_params, dict) else {},
        })
    html = render_premium_deck(slides=slide_dicts, company_name=COMPANY, industry=INDUSTRY, description=QUERY)
    open("qa_outputs/e2e_real_deck.html", "w", encoding="utf-8").write(html)
    log("wrote qa_outputs/e2e_real_deck.html bytes=", len(html))

try:
    asyncio.run(main())
except Exception:
    traceback.print_exc()
    sys.exit(1)
