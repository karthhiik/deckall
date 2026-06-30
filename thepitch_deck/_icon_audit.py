#!/usr/bin/env python3
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from app.services.v4.rendering_engine.premium_renderer import _icon_name_for

d = json.load(open("qa_outputs/6a3c3ec070bdd01bd9513af8_slides.json", encoding="utf-8"))
for i, s in enumerate(d):
    used = set()
    bl = s.get("bullets") or []
    if not bl:
        continue
    print(f"slide {i+1} ({s.get('intent')}):")
    for b in bl:
        if isinstance(b, dict):
            t = f"{b.get('label','')} {b.get('detail','')}"
        else:
            t = str(b)
        print(f"   [{_icon_name_for(t, used):8}]  {t.strip()[:64]}")
