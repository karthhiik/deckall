#!/usr/bin/env python3
"""Live end-to-end generation through the REAL pipeline stages (LLM + research),
then render the deck via the new deterministic premium_renderer.

Stages: design tokens -> research (live APIs) -> skeleton (LLM) -> write (LLM)
        -> compile -> render_premium_deck.
"""
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.services.v4.design_resolver import resolve_design_tokens
from app.services.v4.research_collector import ResearchCollector
from app.services.v4.skeleton_planner import SkeletonPlanner
from app.services.v4.parallel_writer import ParallelWriter
from app.services.v4.slide_compiler import compile_slides
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

PROMPT = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else (
    "Series A pitch for Aerwave — a drone-based last-mile delivery network for "
    "rural healthcare. We deliver medicines and lab samples to clinics that are "
    "hours from the nearest road. 140 clinics served, 22,000 deliveries completed, "
    "$3.1M ARR. Raising $18M to expand across three states."
)
COMPANY = sys.argv[1] if len(sys.argv) > 1 else "Aerwave"
INDUSTRY = "logistics"
SLIDES = 8


async def main() -> None:
    t0 = time.perf_counter()
    print(f"[*] Live generation — {COMPANY} ({INDUSTRY})")

    print("[1] Design tokens...")
    tokens = resolve_design_tokens(design_profile={}, purpose="pitch_deck", industry=INDUSTRY, mode="premium")
    dt = tokens.to_dict()

    print("[2] Research (live APIs)...")
    research = await ResearchCollector().collect(
        query=PROMPT, industry=INDUSTRY, company_name=COMPANY, mode="premium", purpose="pitch_deck",
    )
    print(f"    citations: {len(research.citations)}  news: {len(research.news_citations)}")

    print("[3] Skeleton (LLM)...")
    skeleton = await SkeletonPlanner(model_tier="premium").plan(
        project_id="live-test", user_query=PROMPT, research=research,
        slide_count=SLIDES, narrative_arc="investor_pitch",
    )
    print(f"    title: {skeleton.title[:60]}  slides: {len(skeleton.slides)}")

    print("[4] Writing slides (LLM)...")
    slides = await ParallelWriter().write_all(
        skeleton=skeleton, research=research, mode="premium", purpose="pitch_deck", design_tokens=dt,
    )
    print(f"    written: {len(slides)}")

    print("[5] Compile...")
    compiled = compile_slides(slides=slides, design_tokens=dt, deck_title=skeleton.title)

    # dump compiled JSON for schema inspection (no LLM needed to re-check)
    import json
    dump = ROOT / "qa_outputs" / f"live_{COMPANY.lower()}_compiled.json"
    dump.write_text(json.dumps(compiled, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"    compiled dump -> {dump}")

    print("[6] Render (deterministic premium_renderer)...")
    html = render_premium_deck(slides=compiled, company_name=COMPANY, industry=INDUSTRY, description=PROMPT)
    out = ROOT / "qa_outputs" / f"live_{COMPANY.lower()}.html"
    out.write_text(html, encoding="utf-8")

    print(f"\n[DONE] {len(html):,} bytes in {time.perf_counter()-t0:.1f}s -> {out}")
    print(f"       render errors: {html.count('render error')}")


if __name__ == "__main__":
    asyncio.run(main())
