#!/usr/bin/env python3
"""Inspect the live deck: per-slide chart/stat content + background canvas presence."""
import json, re
from pathlib import Path

comp = json.load(open("qa_outputs/live_aerwave_compiled.json", encoding="utf-8"))
print("=== COMPILED CONTENT (source_slide) ===")
for i, s in enumerate(comp):
    src = s.get("source_slide") or {}
    ch = src.get("chart")
    print(f"slide {i+1}: intent={src.get('intent')!r:18} "
          f"chart={'YES '+str(ch.get('type')) if isinstance(ch,dict) else 'no':10} "
          f"stat_blocks={len(src.get('stat_blocks') or [])} "
          f"timeline={'yes' if src.get('timeline') else 'no'} "
          f"comparison={'yes' if src.get('comparison') else 'no'}")

html = Path("qa_outputs/live_aerwave.html").read_text(encoding="utf-8")
print("\n=== RENDERED HTML markers ===")
print("canvas.bg count :", len(re.findall(r'<canvas class="bg"', html)))
print("<svg> count     :", len(re.findall(r'<svg', html)))
print("vizbox count    :", len(re.findall(r'class="vizbox"', html)))
print("WebGL shader js :", 'getContext' in html or 'webgl' in html.lower())
m = re.search(r'data-colors="([^"]+)"', html)
print("first canvas colors:", m.group(1) if m else None)
