"""Show 'mix of colors' background options, all OKLab-blended + harmony-guarded
so multi-hue stays sophisticated (analogous), never clashing rainbow slop.

  A) SINGLE  — base + one accent glow (what's shipped now)
  B) DUO     — two analogous hues (accent + a +28° neighbor) = gentle two-tone
  C) TRIO    — base->mid->accent, three harmonized stops = richest depth
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine import color_science as cs
from app.services.v4.rendering_engine.color_intelligence import PALETTES

def ah(a): return "%02x" % max(0,min(255,int(round(a*255))))

def cond(base, c, cap=0.15):
    c = cs.harmonize_glow(base, c, max_arc=50.0)
    return cs.damp_chroma_for_dark(c, base, max_chroma=cap)

def neighbor(hex_color, deg):
    L,C,H = cs.hex_to_oklch(hex_color)
    return cs.oklch_to_hex((L, C, (H+deg)%360))

def single(p):
    base=p.flat_dark or p.shader_c3 or "#0a1628"
    acc=cond(base, p.shader_c2 or p.accent or "#0ea5e9")
    mid=cond(base, p.shader_c0 or p.accent or base, 0.13)
    if cs.relative_luminance(mid)<0.02: mid=cs.perceptual_mix(base,acc,0.5)
    midg=cs.perceptual_mix(base,mid,0.55); top=cs.lighten(base,0.055)
    return (f"radial-gradient(72% 72% at 78% 16%, {acc}{ah(.30)} 0%, {acc}{ah(.12)} 40%, transparent 72%),"
            f"radial-gradient(82% 82% at 20% 86%, {midg}{ah(.26)} 0%, transparent 74%),"
            f"linear-gradient(150deg, {top} 0%, {base} 64%)")

def duo(p):
    base=p.flat_dark or p.shader_c3 or "#0a1628"
    acc=cond(base, p.shader_c2 or p.accent or "#0ea5e9")
    # second hue = analogous neighbor (+28°), harmonized + damped
    acc2=cond(base, neighbor(p.shader_c2 or p.accent or "#0ea5e9", 30), 0.14)
    top=cs.lighten(base,0.055)
    return (f"radial-gradient(70% 70% at 80% 14%, {acc}{ah(.30)} 0%, {acc}{ah(.10)} 42%, transparent 70%),"
            f"radial-gradient(74% 74% at 16% 88%, {acc2}{ah(.26)} 0%, transparent 72%),"
            f"linear-gradient(150deg, {top} 0%, {base} 64%)")

def trio(p):
    base=p.flat_dark or p.shader_c3 or "#0a1628"
    acc=cond(base, p.shader_c2 or p.accent or "#0ea5e9")
    mid=cond(base, p.shader_c0 or p.accent or base, 0.13)
    acc2=cond(base, neighbor(p.shader_c2 or p.accent or "#0ea5e9", -26), 0.13)
    if cs.relative_luminance(mid)<0.02: mid=cs.perceptual_mix(base,acc,0.5)
    top=cs.lighten(base,0.06)
    midg=cs.perceptual_mix(base,mid,0.5)
    return (f"radial-gradient(64% 64% at 82% 12%, {acc}{ah(.30)} 0%, transparent 66%),"
            f"radial-gradient(60% 60% at 12% 30%, {acc2}{ah(.22)} 0%, transparent 64%),"
            f"radial-gradient(80% 80% at 30% 92%, {midg}{ah(.24)} 0%, transparent 74%),"
            f"linear-gradient(150deg, {top} 0%, {base} 66%)")

names=["deep_ocean","neural_purple","forest_depth","volcanic_ember","quantum_pink",
       "electric_cyan","gold_rush","royal_magenta","living_green","navy_ember"]
by={p.name:p for p in PALETTES}; chosen=[by[n] for n in names if n in by]

rows=[]
for p in chosen:
    rows.append(f"""
    <div class="row"><div class="meta"><b>{p.name}</b><span>{p.mood}</span></div>
    <div class="grid">
      <div class="sl" style="background:{single(p)}"><div class="t">A · SINGLE</div><div class="h" style="color:{p.text_primary}">$156T</div></div>
      <div class="sl" style="background:{duo(p)}"><div class="t">B · DUO (2 hues)</div><div class="h" style="color:{p.text_primary}">$156T</div></div>
      <div class="sl" style="background:{trio(p)}"><div class="t">C · TRIO (3 hues)</div><div class="h" style="color:{p.text_primary}">$156T</div></div>
    </div></div>""")

html=f"""<!doctype html><html><head><meta charset=utf-8><title>Color mix options</title><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#070709;color:#fff;font-family:'Inter',system-ui,sans-serif;padding:40px}}
h1{{font-size:23px;font-weight:700;margin-bottom:6px;letter-spacing:-.02em}}
.lead{{color:rgba(255,255,255,.5);margin-bottom:30px;font-size:14px;max-width:80ch;line-height:1.6}}
.row{{margin-bottom:30px}} .meta{{display:flex;gap:12px;align-items:baseline;margin-bottom:9px}}
.meta b{{font-size:14px}} .meta span{{color:rgba(255,255,255,.4);font-size:12px}}
.grid{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}}
.sl{{position:relative;height:240px;border-radius:14px;overflow:hidden;display:flex;align-items:center;justify-content:center}}
.t{{position:absolute;top:12px;left:14px;font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:rgba(255,255,255,.6);font-weight:600}}
.h{{font-size:56px;font-weight:800;letter-spacing:-.03em}}
</style></head><body>
<h1>Background — color mix options (all OKLab-blended + harmony-guarded)</h1>
<p class="lead">A = single accent glow (shipped). B = two analogous hues (accent + a 30° neighbor) for a gentle two-tone wash.
C = three harmonized hues for the richest depth. All hues are kept analogous and chroma-damped, so multi-color stays
premium and cohesive — never clashing AI-rainbow slop. Same palette across each row.</p>
{''.join(rows)}
</body></html>"""
os.makedirs("qa_outputs",exist_ok=True)
open(os.path.join("qa_outputs","bg_mix.html"),"w",encoding="utf-8").write(html)
print("WROTE qa_outputs/bg_mix.html")
