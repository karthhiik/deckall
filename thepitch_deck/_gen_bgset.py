"""Clean gradient background variations — all derived from the approved soft-glow
look. No textures, no WebGL. Pick which become the background set."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine.premium_renderer import _mix_hex

p = select_palette(company_name="QuantumPay", industry="fintech")
base = p.flat_dark or "#0a1628"
acc = p.shader_c2 or p.accent or "#0ea5e9"
mid = p.shader_c0 or p.accent
top = _mix_hex(base, mid, 0.5)

VARIANTS = {
 "Soft Glow (current)":
   f"radial-gradient(70% 70% at 78% 18%, {acc}4d 0%, {acc}1f 38%, transparent 70%),"
   f"radial-gradient(80% 80% at 18% 82%, {mid}4d 0%, transparent 72%),"
   f"linear-gradient(150deg, {top} 0%, {base} 62%)",
 "Spotlight":
   f"radial-gradient(90% 70% at 50% -10%, {acc}40 0%, {acc}14 34%, transparent 64%),"
   f"linear-gradient(180deg, {top} 0%, {base} 70%)",
 "Diagonal Duotone":
   f"radial-gradient(60% 80% at 88% 12%, {acc}3d 0%, transparent 58%),"
   f"linear-gradient(135deg, {_mix_hex(base, mid, 0.7)} 0%, {base} 55%, #060c16 100%)",
 "Halo":
   f"radial-gradient(42% 42% at 50% 44%, {acc}40 0%, {acc}12 40%, transparent 66%),"
   f"radial-gradient(90% 90% at 50% 50%, transparent 50%, #060b14 100%),"
   f"linear-gradient(160deg, {top} 0%, {base} 60%)",
 "Corner Wash":
   f"radial-gradient(70% 90% at 100% 100%, {acc}3a 0%, transparent 56%),"
   f"radial-gradient(50% 60% at 8% 10%, {mid}33 0%, transparent 60%),"
   f"linear-gradient(150deg, {top} 0%, {base} 64%)",
 "Aurora Sweep (soft)":
   f"linear-gradient(120deg, {base} 0%, {_mix_hex(base, acc, 0.18)} 42%, {_mix_hex(base, mid, 0.3)} 70%, {base} 100%),"
   f"radial-gradient(60% 50% at 30% 20%, {acc}2e 0%, transparent 60%)",
}

tiles = []
for name, css in VARIANTS.items():
    tiles.append(f'''<div class="tile">
  <div class="bg" style="background:{css}">
    <div class="demo"><div class="k">THE TRACTION</div><div class="big">$12.8M</div><div class="s">Annual Recurring Revenue</div></div>
    <div class="vig"></div>
  </div>
  <div class="cap">{name}</div>
</div>''')

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Background Set</title>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800&family=Inter:wght@500&family=JetBrains+Mono:wght@800&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#06080d;color:#fff;font-family:'Inter',sans-serif;padding:36px}}
h1{{font-size:21px;font-weight:700;margin-bottom:6px}}
.sub{{color:rgba(255,255,255,.5);font-size:13px;margin-bottom:26px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:22px}}
.tile{{border-radius:16px;overflow:hidden;border:1px solid rgba(255,255,255,.08)}}
.bg{{position:relative;height:250px;overflow:hidden}}
.vig{{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 45%,rgba(0,0,0,.3) 100%)}}
.demo{{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;padding:36px;z-index:2}}
.k{{font-size:10px;letter-spacing:.14em;color:{acc};font-weight:600;margin-bottom:10px}}
.big{{font-family:'JetBrains Mono';font-weight:800;font-size:62px;letter-spacing:-.03em}}
.s{{color:rgba(255,255,255,.6);font-size:13px;margin-top:6px}}
.cap{{padding:14px 18px;font-family:'Plus Jakarta Sans';font-weight:700;font-size:14px;background:#0a0d14}}
</style></head><body>
<h1>Background set — clean gradient variations <span style="color:{acc}">(deep_ocean)</span></h1>
<div class="sub">All static, palette-driven, zero noise. Tell me which ones to KEEP as the background set.</div>
<div class="grid">{"".join(tiles)}</div>
</body></html>'''

out = os.path.join("qa_outputs","bg_set.html")
with open(out,"w",encoding="utf-8") as f: f.write(html)
print("WROTE", out, "variants:", list(VARIANTS.keys()))
