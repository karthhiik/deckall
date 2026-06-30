"""Visual showcase of EVERY palette in color_intelligence.py — background
preview + swatches + domains, so we can see the full range."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.color_intelligence import PALETTES
from app.services.v4.rendering_engine.premium_renderer import _mix_hex, _lum

def bg_css(p):
    base = p.flat_dark or p.shader_c3 or "#0a1628"
    accent = p.shader_c2 or p.accent or "#0ea5e9"
    mid = p.shader_c0 or p.accent or base
    if _lum(mid) < 0.12:
        mid = _mix_hex(mid, accent, 0.55)
    top = _mix_hex(base, mid, 0.62)
    deep = _mix_hex(base, "#05080f", 0.5)
    return (f"radial-gradient(75% 75% at 78% 20%, {accent}80 0%, {accent}33 34%, transparent 66%),"
            f"radial-gradient(85% 85% at 18% 84%, {mid}66 0%, transparent 70%),"
            f"linear-gradient(150deg, {top} 0%, {base} 52%, {deep} 100%)")

cards = []
for p in PALETTES:
    doms = ", ".join((p.domain_fit or [])[:4])
    swatches = "".join(
        f'<div class="sw" style="background:{c}" title="{c}"></div>'
        for c in [p.accent, p.shader_c0, p.shader_c1, p.shader_c2, p.shader_c3]
    )
    cards.append(f'''<div class="card">
  <div class="prev" style="background:{bg_css(p)}">
    <div class="big" style="color:{p.text_primary}">Aa</div>
    <div class="dot" style="background:{p.accent}"></div>
  </div>
  <div class="meta">
    <div class="nm">{p.name}</div>
    <div class="mood">{p.mood}</div>
    <div class="sws">{swatches}</div>
    <div class="dom">{doms}</div>
  </div>
</div>''')

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Color Intelligence — all palettes</title>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@800&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#06080d;color:#fff;font-family:'Inter',sans-serif;padding:34px}}
h1{{font-size:22px;font-weight:700}}
.sub{{color:rgba(255,255,255,.5);font-size:13px;margin:6px 0 26px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}}
.card{{border-radius:14px;overflow:hidden;border:1px solid rgba(255,255,255,.08);background:#0a0d14}}
.prev{{position:relative;height:130px}}
.big{{position:absolute;left:20px;top:50%;transform:translateY(-50%);font-family:'Plus Jakarta Sans';font-weight:800;font-size:46px;letter-spacing:-.03em}}
.dot{{position:absolute;right:18px;bottom:16px;width:18px;height:18px;border-radius:50%;box-shadow:0 0 18px 2px currentColor}}
.meta{{padding:14px 16px}}
.nm{{font-family:'JetBrains Mono';font-weight:800;font-size:14px;text-transform:capitalize}}
.mood{{color:rgba(255,255,255,.55);font-size:12px;margin-top:4px;line-height:1.4}}
.sws{{display:flex;gap:5px;margin-top:12px}}
.sw{{width:30px;height:18px;border-radius:4px;border:1px solid rgba(255,255,255,.1)}}
.dom{{color:rgba(255,255,255,.4);font-size:11px;margin-top:10px;letter-spacing:.02em}}
</style></head><body>
<h1>Color Intelligence — {len(PALETTES)} palettes</h1>
<div class="sub">Each palette = a full deck color system, auto-picked by topic. This is the variety engine. Tell me which to KEEP / CUT / ADD.</div>
<div class="grid">{"".join(cards)}</div>
</body></html>'''

out = os.path.join("qa_outputs","palettes.html")
with open(out,"w",encoding="utf-8") as f: f.write(html)
print("WROTE", out, "palettes:", len(PALETTES))
