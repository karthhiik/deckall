#!/usr/bin/env python3
"""Smoke test: does unified_deck_generator_v2 (the engine that made QuantumPay)
still produce a full premium HTML deck? Render to a file and report."""
import sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.services.v4.rendering_engine.unified_deck_generator_v2 import generate_html

slides = [
    {"intent": "title", "headline": "QuantumPay", "subheadline": "Cross-border payments at the speed of light"},
    {"intent": "problem", "headline": "Cross-border payments take 3-5 days and cost up to 7%",
     "bullets": [{"label": "Slow rails", "detail": "Legacy correspondent banking adds days"},
                 {"label": "Hidden fees", "detail": "Up to 7% lost to spreads and charges"}]},
    {"intent": "solution", "headline": "One API. Instant settlement.",
     "bullets": [{"label": "Instant Settlement", "detail": "Real-time in under 10 seconds"},
                 {"label": "Bank-Grade Security", "detail": "End-to-end encryption"},
                 {"label": "150+ Countries", "detail": "One API for global coverage"}]},
    {"intent": "market", "headline": "$156T moves across borders annually",
     "stat_blocks": [{"primary_stat": "$156T", "primary_label": "Annual volume", "secondary_stat": "$23B", "secondary_label": "Lost to fees"}]},
    {"intent": "traction", "headline": "Momentum",
     "chart": {"type": "line", "title": "ARR", "data": [{"label": "Q1", "value": 100}, {"label": "Q2", "value": 180}, {"label": "Q3", "value": 320}]}},
    {"intent": "ask", "headline": "Join us", "subheadline": "Raising $12M Series A"},
]

try:
    html = generate_html(company_name="QuantumPay", industry="fintech",
                         slides=slides, description="cross-border payments")
    out = ROOT / "qa_outputs" / "unified_quantumpay.html"
    out.write_text(html, encoding="utf-8")
    print(f"[OK] generate_html -> {out}  ({len(html):,} bytes)")
    print("has webgl:", "getContext" in html or "FragColor" in html or "canvas" in html.lower())
    print("render errors:", html.lower().count("render error"))
except Exception as e:
    import traceback
    print("[FAIL] unified_deck_generator_v2.generate_html raised:")
    traceback.print_exc()
