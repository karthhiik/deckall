"""Deep showcase — render EVERY atmospheric element + industry texture in the
codebase, on the clean gradient, so we can see them all."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine.premium_renderer import _mix_hex, _lum
from app.services.v4 import atmospheric_elements as atmo
from app.services.v4 import background_intelligence as bgi
from app.services.v4.rendering_engine.color_intelligence import PALETTES

p = select_palette(company_name="QuantumPay", industry="fintech")
ACC = p.accent
base = p.flat_dark or "#0a1628"
mid = p.shader_c0 or p.accent
top = _mix_hex(base, mid, 0.62); deep = _mix_hex(base, "#05080f", 0.5)
GRAD = (f"radial-gradient(75% 75% at 78% 20%, {ACC}80 0%, {ACC}33 34%, transparent 66%),"
        f"radial-gradient(85% 85% at 18% 84%, {mid}66 0%, transparent 70%),"
        f"linear-gradient(150deg, {top} 0%, {base} 52%, {deep} 100%)")

# ── 1. Atmospheric elements (8 types via representative intents) ──
ATMO_CASES = [
    ("title", "topology mesh", dict(intent="title", position=0)),
    ("ask", "radial burst", dict(intent="ask", position=1)),
    ("traction", "stat glow", dict(intent="traction", position=2, has_stat_blocks=True)),
    ("chart", "precision grid", dict(intent="market", position=3, has_chart=True)),
    ("problem", "tension lines", dict(intent="problem", position=4)),
    ("solution", "expansion burst", dict(intent="solution", position=5)),
    ("competition", "divider flourish", dict(intent="competition", position=6)),
    ("team", "corner accent", dict(intent="team", position=7)),
]
atmo_tiles = []
for label, name, kw in ATMO_CASES:
    el = atmo.build_atmospheric_element(accent_color=ACC, background_dark=True, **kw)
    if not el:
        continue
    svg = el["svg"]; op = el.get("opacity", 0.2); blend = el.get("blend_mode", "normal")
    atmo_tiles.append(f'''<div class="tile">
  <div class="bg" style="background:{GRAD}">
    <div class="atmo" style="opacity:{op};mix-blend-mode:{blend}">{svg}</div>
    <div class="demo"><div class="k">{label.upper()}</div><div class="big">Aa 12.8</div></div>
  </div>
  <div class="cap">{name} <span class="dim">· {el.get("element_type","")}</span></div>
</div>''')

# ── 2. Industry textures (all) ──
tex_tiles = []
for key in ["fintech","ai","healthcare","luxury","saas","security","education","consumer","real_estate","default"]:
    tx = bgi.get_industry_texture(industry=key, accent_color=ACC)
    css = tx["css_pattern"]; op = tx["opacity"]; size = tx["size"]
    tex_tiles.append(f'''<div class="tile">
  <div class="bg" style="background:{GRAD}">
    <div class="tex" style="background-image:{css};background-size:{size};opacity:{min(op*6,0.5)}"></div>
    <div class="demo"><div class="k">{key.upper()}</div><div class="big">Aa 12.8</div></div>
  </div>
  <div class="cap">{tx["name"]} <span class="dim">· industry texture (shown 6&#215; opacity)</span></div>
</div>''')

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>All Visual Backgrounds</title>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@800&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#06080d;color:#fff;font-family:'Inter',sans-serif;padding:34px}}
h1{{font-size:21px;font-weight:700;margin-bottom:4px}}
h2{{font-size:15px;font-weight:700;margin:30px 0 14px;color:{ACC}}}
.sub{{color:rgba(255,255,255,.5);font-size:13px;margin-bottom:8px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:18px}}
.tile{{border-radius:14px;overflow:hidden;border:1px solid rgba(255,255,255,.08);background:#0a0d14}}
.bg{{position:relative;height:180px;overflow:hidden}}
.atmo{{position:absolute;inset:0}}
.tex{{position:absolute;inset:0;background-repeat:repeat}}
.demo{{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding:28px;z-index:3}}
.k{{font-size:9px;letter-spacing:.14em;color:{ACC};font-weight:600;margin-bottom:8px}}
.big{{font-family:'Plus Jakarta Sans';font-weight:800;font-size:40px;letter-spacing:-.03em}}
.cap{{padding:13px 16px;font-family:'JetBrains Mono';font-weight:800;font-size:13px;text-transform:capitalize}}
.dim{{color:rgba(255,255,255,.4);font-weight:400;font-family:Inter;text-transform:none;font-size:11px}}
</style></head><body>
<h1>Every visual background in the codebase</h1>
<div class="sub">On the clean gradient + deep_ocean palette. Atmospheric = subtle SVG accents behind content. Textures = per-industry micro-patterns.</div>
<h2>Atmospheric Elements ({len(atmo_tiles)}) — subtle accents, auto-picked per slide type</h2>
<div class="grid">{"".join(atmo_tiles)}</div>
<h2>Industry Textures ({len(tex_tiles)}) — per-industry micro-pattern (2-6% opacity in real use)</h2>
<div class="grid">{"".join(tex_tiles)}</div>
</body></html>'''

out = os.path.join("qa_outputs","all_visuals.html")
with open(out,"w",encoding="utf-8") as f: f.write(html)
print("WROTE", out, "atmo:", len(atmo_tiles), "tex:", len(tex_tiles))
