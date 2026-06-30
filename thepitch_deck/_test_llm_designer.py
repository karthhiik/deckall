#!/usr/bin/env python3
"""Generate a full deck through the LLM designer (render_deck_llm) — the premium
QuantumPay-grade path. Real per-slide LLM-authored HTML."""
import asyncio, sys, time
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.services.v4.rendering_engine.llm_designer import render_deck_llm

slides = [
    {"intent": "title", "headline": "QuantumPay", "subheadline": "Cross-border payments at the speed of light"},
    {"intent": "problem", "headline": "Cross-border payments take 3-5 days and cost up to 7%",
     "bullets": [{"label": "Slow rails", "detail": "Legacy correspondent banking adds days"},
                 {"label": "Hidden fees", "detail": "Up to 7% lost to spreads"}],
     "stat_block": {"primary_stat": "$23B", "primary_label": "Lost annually"}},
    {"intent": "solution", "headline": "One API. Instant settlement.",
     "bullets": [{"label": "Instant Settlement", "detail": "Real-time in under 10 seconds"},
                 {"label": "Bank-Grade Security", "detail": "End-to-end encryption"},
                 {"label": "150+ Countries", "detail": "One API for global coverage"}]},
    {"intent": "market", "headline": "A $156T market",
     "stat_block": {"primary_stat": "$156T", "primary_label": "Annual volume", "secondary_stat": "$9.8T", "secondary_label": "TAM"}},
    {"intent": "traction", "headline": "$12.8M ARR, +340% YoY",
     "chart": {"type": "line", "title": "ARR", "data": [{"label": "Q1", "value": 100}, {"label": "Q2", "value": 210}, {"label": "Q3", "value": 440}]}},
    {"intent": "ask", "headline": "$12M", "subheadline": "Series A round"},
]
meta = {"title": "QuantumPay", "company_name": "QuantumPay", "industry": "fintech",
        "description": "cross-border payments"}


async def main():
    t0 = time.perf_counter()
    html = await render_deck_llm(slides=slides, design_tokens={}, metadata=meta, concurrency=4)
    out = ROOT / "qa_outputs" / "llm_designer_deck.html"
    out.write_text(html, encoding="utf-8")
    print(f"[OK] {len(html):,} bytes in {time.perf_counter()-t0:.1f}s -> {out}")
    print("placeholders:", html.count("[HEADLINE]") + html.count("[SOLUTION"))

asyncio.run(main())
