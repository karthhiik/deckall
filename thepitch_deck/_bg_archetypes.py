"""Background ARCHETYPE showcase — distinct background 'languages', all built on
the OKLab color_science engine (harmony guard + chroma damping + perceptual mix
+ tonal elevation). Aurora intentionally excluded. Renders each archetype across
several palettes so we can veto/approve before wiring into the renderer."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine import color_science as cs
from app.services.v4.rendering_engine.color_intelligence import PALETTES

def ah(a): return "%02x" % max(0, min(255, int(round(a*255))))

def cond(base, c, cap=0.15, shift=0.0):
    if shift:
        L,C,H = cs.hex_to_oklch(c); c = cs.oklch_to_hex((L,C,(H+shift)%360))
    c = cs.harmonize_glow(base, c, max_arc=50.0)
    return cs.damp_chroma_for_dark(c, base, max_chroma=cap)

# Fine SVG grain as a data URI (feTurbulence → desaturate). The 2026 grain.
GRAIN = ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E"
         "%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/%3E"
         "%3CfeColorMatrix type='saturate' values='0'/%3E%3C/filter%3E"
         "%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")")

def base_of(p): return p.flat_dark or p.shader_c3 or "#0a1628"

# ── Archetype background CSS builders (return the `background` value) ──
def spotlight(p):
    base=base_of(p); acc=cond(base, p.shader_c2 or p.accent); mid=cond(base, p.shader_c0 or p.accent,0.13)
    midg=cs.perceptual_mix(base,mid,0.55); top=cs.lighten(base,0.055)
    return (f"radial-gradient(72% 72% at 78% 16%, {acc}{ah(.28)} 0%, {acc}{ah(.11)} 40%, transparent 72%),"
            f"radial-gradient(82% 82% at 20% 86%, {midg}{ah(.24)} 0%, transparent 74%),"
            f"linear-gradient(150deg, {top} 0%, {base} 64%)")

def blueprint(p):
    base=base_of(p); acc=cond(base, p.shader_c2 or p.accent); top=cs.lighten(base,0.05)
    grid_c=cs.lighten(base,0.18)  # faint lighter line color
    return (f"linear-gradient({grid_c}1a 1px, transparent 1px),"
            f"linear-gradient(90deg, {grid_c}1a 1px, transparent 1px),"
            f"radial-gradient(60% 60% at 80% 12%, {acc}{ah(.22)} 0%, transparent 70%),"
            f"linear-gradient(150deg, {top} 0%, {base} 66%)")

def blueprint_size():
    return "52px 52px, 52px 52px, auto, auto"

def editorial(p):
    base=base_of(p); acc=cond(base, p.shader_c2 or p.accent,0.12); top=cs.lighten(base,0.04)
    # near-solid: one tiny restrained corner glow only
    return (f"radial-gradient(50% 45% at 92% 6%, {acc}{ah(.16)} 0%, transparent 60%),"
            f"linear-gradient(160deg, {top} 0%, {base} 70%)")

def spectrum(p):
    base=base_of(p); acc=cond(base, p.shader_c2 or p.accent); acc2=cond(base, p.shader_c2 or p.accent,0.13,shift=-22)
    top=cs.lighten(base,0.06)
    # cinematic: big soft bloom one side, second hue opposite, strong vignette
    return (f"radial-gradient(90% 80% at 18% 22%, {acc}{ah(.30)} 0%, transparent 66%),"
            f"radial-gradient(70% 70% at 88% 90%, {acc2}{ah(.22)} 0%, transparent 70%),"
            f"radial-gradient(120% 120% at 50% 50%, transparent 40%, {base}{ah(.0)} 60%, #00000066 100%),"
            f"linear-gradient(150deg, {top} 0%, {base} 64%)")

def mesh(p):
    base=base_of(p); acc=cond(base, p.shader_c2 or p.accent); n1=cond(base, p.shader_c2 or p.accent,0.14,shift=28); n2=cond(base, p.shader_c0 or p.accent,0.13,shift=-20)
    top=cs.lighten(base,0.055)
    return (f"radial-gradient(55% 60% at 75% 18%, {acc}{ah(.26)} 0%, transparent 64%),"
            f"radial-gradient(50% 55% at 18% 30%, {n1}{ah(.22)} 0%, transparent 62%),"
            f"radial-gradient(60% 60% at 40% 92%, {n2}{ah(.22)} 0%, transparent 70%),"
            f"linear-gradient(150deg, {top} 0%, {base} 66%)")

ARCH = [
    ("SPOTLIGHT", "calm authority · finance/enterprise", spotlight, None),
    ("BLUEPRINT", "engineered precision · data/dev/infra", blueprint, blueprint_size()),
    ("EDITORIAL", "quiet luxury · consulting/editorial", editorial, None),
    ("SPECTRUM",  "bold energy · consumer/growth", spectrum, None),
    ("MESH",      "rich + modern · AI/creative", mesh, None),
]

names=["deep_ocean","neural_purple","forest_depth","gold_rush","obsidian_fire"]
by={p.name:p for p in PALETTES}; chosen=[by[n] for n in names if n in by]

rows=[]
for p in chosen:
    cells=[]
    for label, note, fn, size in ARCH:
        bg=fn(p)
        sizecss = f"background-size:{size};" if size else ""
        cells.append(f"""
        <div class="sl" style="background:{bg};{sizecss}">
          <div class="grain"></div>
          <div class="t">{label}</div>
          <div class="h" style="color:{p.text_primary}">$156T</div>
          <div class="n">{note}</div>
        </div>""")
    rows.append(f"""<div class="row"><div class="meta"><b>{p.name}</b><span>{p.mood}</span></div>
      <div class="grid">{''.join(cells)}</div></div>""")

html=f"""<!doctype html><html><head><meta charset=utf-8><title>Background archetypes</title><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#070709;color:#fff;font-family:'Inter',system-ui,sans-serif;padding:36px}}
h1{{font-size:23px;font-weight:700;margin-bottom:6px;letter-spacing:-.02em}}
.lead{{color:rgba(255,255,255,.5);margin-bottom:28px;font-size:14px;max-width:84ch;line-height:1.6}}
.row{{margin-bottom:26px}} .meta{{display:flex;gap:12px;align-items:baseline;margin-bottom:9px}}
.meta b{{font-size:14px}} .meta span{{color:rgba(255,255,255,.4);font-size:12px}}
.grid{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px}}
.sl{{position:relative;height:210px;border-radius:13px;overflow:hidden;display:flex;flex-direction:column;justify-content:center;align-items:center}}
.grain{{position:absolute;inset:0;background-image:{GRAIN};background-size:160px 160px;opacity:.05;mix-blend-mode:overlay;pointer-events:none}}
.t{{position:absolute;top:12px;left:13px;font-size:9px;letter-spacing:.16em;text-transform:uppercase;color:rgba(255,255,255,.65);font-weight:600}}
.n{{position:absolute;bottom:12px;left:13px;right:13px;font-size:10px;color:rgba(255,255,255,.45)}}
.h{{font-size:46px;font-weight:800;letter-spacing:-.03em}}
</style></head><body>
<h1>Background archetypes (Aurora excluded) — all OKLab + grain</h1>
<p class="lead">Five distinct background 'languages', each chosen by domain/mood in the live system. Same palette across each row.
All harmony-guarded + chroma-damped so multi-hue never clashes, all finished with fine grain. Tell me which survive.</p>
{''.join(rows)}
</body></html>"""
os.makedirs("qa_outputs",exist_ok=True)
open(os.path.join("qa_outputs","bg_archetypes.html"),"w",encoding="utf-8").write(html)
print("WROTE qa_outputs/bg_archetypes.html  palettes:", len(chosen))
