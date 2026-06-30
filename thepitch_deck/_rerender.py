#!/usr/bin/env python3
"""Re-render a deck from a cached compiled-slides JSON dump (no LLM calls)."""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

src = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/live_aerwave_compiled.json"
company = sys.argv[2] if len(sys.argv) > 2 else "Aerwave"
compiled = json.load(open(src, encoding="utf-8"))
html = render_premium_deck(slides=compiled, company_name=company, industry="logistics",
                           description="drone delivery for rural healthcare")
out = ROOT / "qa_outputs" / f"live_{company.lower()}.html"
out.write_text(html, encoding="utf-8")
print(f"[OK] {len(html):,} bytes -> {out}  render errors: {html.count('render error')}")
