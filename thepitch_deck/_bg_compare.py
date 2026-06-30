"""Build a visual side-by-side: current sRGB background recipe vs the OKLab
perceptual recipe (perceptual blend + tonal-elevation shade ramp + chroma
damping + harmony guard). Renders real palettes from color_intelligence."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine import color_science as cs
from app.services.v4.rendering_engine.color_intelligence import PALETTES

# ── current recipe: literal port of premium_renderer._mix_hex + _build_background ──
def _hex_rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3: h = "".join(c*2 for c in h)
    return tuple(int(h[i:i+2],16) for i in (0,2,4))
def _rgb_hex(r,g,b):
    return "#%02x%02x%02x" % (max(0,min(255,int(r))),max(0,min(255,int(g))),max(0,min(255,int(b))))
def srgb_mix(a,b,t):
    ar,ag,ab=_hex_rgb(a); br,bg,bb=_hex_rgb(b)
    return _rgb_hex(ar+(br-ar)*t, ag+(bg-ag)*t, ab+(bb-ab)*t)
def lum(h):
    r,g,b=[c/255 for c in _hex_rgb(h)]
    return 0.2126*r+0.7152*g+0.0722*b

def current_bg(p):
    base = p.flat_dark or p.shader_c3 or "#0a1628"
    accent = p.shader_c2 or p.accent or "#0ea5e9"
    mid = p.shader_c0 or p.accent or base
    if lum(mid) < 0.12:
        mid = srgb_mix(mid, accent, 0.5)
    top = srgb_mix(base, mid, 0.5)
    return (f"radial-gradient(70% 70% at 78% 18%, {accent}4d 0%, {accent}1f 38%, transparent 70%),"
            f"radial-gradient(80% 80% at 18% 82%, {mid}4d 0%, transparent 72%),"
            f"linear-gradient(150deg, {top} 0%, {base} 62%)")

def oklab_bg(p):
    base = p.flat_dark or p.shader_c3 or "#0a1628"
    accent = p.shader_c2 or p.accent or "#0ea5e9"
    mid = p.shader_c0 or p.accent or base
    # 1. harmony guard: keep glow analogous to base
    accent = cs.harmonize_glow(base, accent, max_arc=50.0)
    mid = cs.harmonize_glow(base, mid, max_arc=50.0)
    # 2. chroma damping so the glow doesn't vibrate on dark
    accent = cs.damp_chroma_for_dark(accent, base, max_chroma=0.15)
    mid = cs.damp_chroma_for_dark(mid, base, max_chroma=0.13)
    # 3. tonal-elevation: lift the top of the base gradient perceptually (depth)
    top = cs.lighten(base, 0.06)                 # surface a touch lighter
    mid_glow = cs.perceptual_mix(base, mid, 0.55) # glow blended in OKLab (no muddy mid)
    # rgba helpers via 8-digit alpha hex
    return (f"radial-gradient(72% 72% at 78% 16%, {accent}4d 0%, {accent}1c 40%, transparent 72%),"
            f"radial-gradient(82% 82% at 16% 84%, {mid_glow}4a 0%, transparent 74%),"
            f"linear-gradient(150deg, {top} 0%, {base} 64%)")

# pick a spread of palettes across domains
names = ["deep_ocean","navy_ember","neural_purple","volcanic_ember","forest_depth",
         "quantum_pink","gold_rush","electric_cyan","crimson_bold","slate_authority",
         "living_green","royal_magenta"]
by = {p.name: p for p in PALETTES}
chosen = [by[n] for n in names if n in by]

cards = []
for p in chosen:
    cards.append(f"""
    <div class="row">
      <div class="meta"><b>{p.name}</b><span>{p.mood}</span></div>
      <div class="pair">
        <div class="slide" style="background:{current_bg(p)}">
          <div class="tag">BEFORE · sRGB</div>
          <div class="h" style="color:{p.text_primary}">Payments at the speed of light</div>
          <div class="s">One number dominates. <span style="color:{p.accent}">$156T</span></div>
        </div>
        <div class="slide" style="background:{oklab_bg(p)}">
          <div class="tag">AFTER · OKLab</div>
          <div class="h" style="color:{p.text_primary}">Payments at the speed of light</div>
          <div class="s">One number dominates. <span style="color:{cs.damp_chroma_for_dark(p.accent, p.flat_dark or '#0a1628', max_chroma=0.16)}">$156T</span></div>
        </div>
      </div>
    </div>""")

html = f"""<!doctype html><html><head><meta charset=utf-8>
<title>Background: sRGB vs OKLab</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#070709;color:#fff;font-family:'Inter',system-ui,sans-serif;padding:40px}}
h1{{font-size:24px;font-weight:700;margin-bottom:6px;letter-spacing:-.02em}}
.lead{{color:rgba(255,255,255,.5);margin-bottom:32px;font-size:14px;max-width:70ch;line-height:1.6}}
.row{{margin-bottom:34px}}
.meta{{display:flex;gap:14px;align-items:baseline;margin-bottom:10px}}
.meta b{{font-size:15px;letter-spacing:.02em}}
.meta span{{color:rgba(255,255,255,.4);font-size:13px}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.slide{{position:relative;height:300px;border-radius:16px;overflow:hidden;
  display:flex;flex-direction:column;justify-content:center;padding:40px;
  box-shadow:0 1px 0 rgba(255,255,255,.06) inset}}
.tag{{position:absolute;top:14px;left:16px;font-size:10px;letter-spacing:.18em;
  text-transform:uppercase;color:rgba(255,255,255,.6);font-weight:600}}
.h{{font-size:30px;font-weight:700;line-height:1.05;letter-spacing:-.02em}}
.s{{margin-top:14px;color:rgba(255,255,255,.55);font-size:15px}}
.s span{{font-weight:700}}
</style></head><body>
<h1>Background recipe — BEFORE (sRGB) vs AFTER (OKLab perceptual)</h1>
<p class="lead">Left = current premium_renderer recipe (sRGB hex blend). Right = OKLab perceptual blend
+ harmony guard (glow pulled analogous) + chroma damping (accent won't vibrate on dark) +
tonal-elevation lift. Same palettes, same layout — only the color math changes.</p>
{''.join(cards)}
</body></html>"""

out = os.path.join("qa_outputs","bg_compare.html")
os.makedirs("qa_outputs", exist_ok=True)
open(out,"w",encoding="utf-8").write(html)
print("WROTE", out, "palettes:", len(chosen))
