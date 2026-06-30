import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine import color_science as cs
from app.services.v4.rendering_engine.color_intelligence import PALETTES

rows = []
for p in PALETTES:
    base = p.flat_dark or p.shader_c3 or "#0a1628"
    acc = p.shader_c2 or p.accent or "#0ea5e9"
    acc = cs.harmonize_glow(base, acc, max_arc=50.0)
    acc = cs.damp_chroma_for_dark(acc, base, max_chroma=0.15)
    top = cs.lighten(base, 0.055)
    lit = cs.perceptual_mix(top, acc, 0.34)
    tp = p.text_primary if str(p.text_primary).startswith("#") else "#ffffff"
    rows.append((round(cs.contrast_ratio(tp, lit), 2), p.name, lit))
rows.sort()
print("LOWEST CONTRAST PALETTES (worst-case lit point vs headline text):")
for r, n, lit in rows[:8]:
    print(f"  {r:5.2f}:1   {n:20s} lit={lit}")
print(f"\nTotal palettes: {len(rows)}  |  worst: {rows[0][0]}  |  best: {rows[-1][0]}")
print("Below 4.5 AA:", [n for r,n,_ in rows if r < 4.5])
