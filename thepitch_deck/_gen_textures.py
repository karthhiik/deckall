"""Texture showcase — render every texture_engine texture with the deep_ocean
palette so we can decide what to keep / cut / add."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine.texture_engine import (
    generate_texture, TexturePalette, TEXTURE_GENERATORS
)

palette = select_palette(company_name="QuantumPay", industry="fintech")
tp = TexturePalette.from_accent(palette.accent, "dark")
tp.base = palette.flat_dark or "#0a1628"

NOTES = {
    "mesh_gradient": "Apple-style soft colour blobs. Calm, premium. STATIC. Best all-rounder.",
    "aurora": "Northern-lights diagonal bands. Gentle 20s drift. Dramatic — hero slides.",
    "smoke": "Studio cloud/haze. Moody. Slow 30s drift. Good for problem/tension.",
    "silk": "Flowing liquid fabric. Glossy, luxury. Slow 25s flow. Fintech/fashion.",
    "topography": "Contour-line terrain map. Technical/data feel. Very subtle.",
}

tiles = []
for i, ttype in enumerate(TEXTURE_GENERATORS.keys()):
    bg = generate_texture(texture_type=ttype, palette=tp, intensity=0.7, uid=f"t{i}").html
    note = NOTES.get(ttype, "")
    tiles.append(f'''
<div class="tile">
  <div class="bgwrap">{bg}</div>
  <div class="cap"><div class="nm">{ttype}</div><div class="nt">{note}</div></div>
</div>''')

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Texture Showcase</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@600&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#06080d;color:#fff;font-family:'Inter',sans-serif;padding:40px}}
h1{{font-size:22px;font-weight:700;margin-bottom:6px}}
.sub{{color:rgba(255,255,255,.5);font-size:13px;margin-bottom:30px}}
.acc{{color:{palette.accent}}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:24px}}
.tile{{border-radius:16px;overflow:hidden;border:1px solid rgba(255,255,255,.08);background:#0a0d14}}
.bgwrap{{position:relative;height:280px;overflow:hidden}}
.cap{{padding:16px 20px}}
.nm{{font-family:'JetBrains Mono',monospace;font-size:15px;font-weight:600;color:{palette.accent};text-transform:capitalize}}
.nt{{color:rgba(255,255,255,.6);font-size:13px;margin-top:6px;line-height:1.5}}
</style></head><body>
<h1>Texture Engine — all 5 textures <span class="acc">(deep_ocean palette)</span></h1>
<div class="sub">Palette accent {palette.accent} · these are the background options. Tell me which to KEEP, CUT, or what to ADD.</div>
<div class="grid">{"".join(tiles)}</div>
</body></html>'''

out = os.path.join("qa_outputs", "texture_showcase.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("WROTE", out, "textures:", list(TEXTURE_GENERATORS.keys()))
