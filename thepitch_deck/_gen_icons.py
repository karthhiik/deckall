"""Render the premium_renderer duotone icon set."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.premium_renderer import _ICONS
from app.services.v4.rendering_engine.color_intelligence import select_palette

p = select_palette(company_name="QuantumPay", industry="fintech")
ACC = p.accent

def icon_svg(fill, line):
    return (f'<svg viewBox="0 0 24 24" width="40" height="40">'
            f'<g fill="{ACC}" opacity="0.22" stroke="none">{fill}</g>'
            f'<g fill="none" stroke="{ACC}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{line}</g>'
            f'</svg>')

tiles = "".join(f'''<div class="tile">
  <div class="chip">{icon_svg(fill, line)}</div>
  <div class="nm">{name}</div>
</div>''' for name,(fill,line) in _ICONS.items())

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Icons</title>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@600&family=Inter:wght@500&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0a1628;color:#fff;font-family:Inter,sans-serif;padding:40px}}
h1{{font-size:20px;font-weight:700}} .sub{{color:rgba(255,255,255,.5);font-size:13px;margin:6px 0 28px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:16px}}
.tile{{border:1px solid rgba(255,255,255,.08);border-radius:14px;padding:24px 16px;text-align:center;background:rgba(255,255,255,.02)}}
.chip{{width:64px;height:64px;margin:0 auto 14px;border-radius:15px;display:flex;align-items:center;justify-content:center;background:{ACC}14;border:1px solid {ACC}33}}
.nm{{font-family:'JetBrains Mono';font-size:12px;color:rgba(255,255,255,.7)}}
</style></head><body>
<h1>Duotone Icons ({len(_ICONS)}) — premium_renderer</h1>
<div class="sub">Soft filled silhouette + crisp line overlay. Auto-matched to bullet text by keyword. deep_ocean accent.</div>
<div class="grid">{tiles}</div>
</body></html>'''
open('qa_outputs/icons.html','w',encoding='utf-8').write(html)
print("WROTE qa_outputs/icons.html", len(_ICONS))
