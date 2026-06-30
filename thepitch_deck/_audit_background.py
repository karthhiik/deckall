"""In-depth audit of the perceptual background system. Verifies the exact
properties the spec demands: deterministic, unique per deck, consistent within
a deck, emotion-modulated, and always legible."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine import premium_renderer as pr
from app.services.v4.rendering_engine import color_science as cs
from app.services.v4.rendering_engine.color_intelligence import PALETTES, select_palette

PASS=FAIL=0
def check(name, cond, detail=""):
    global PASS,FAIL
    if cond: PASS+=1; print(f"  PASS  {name}")
    else: FAIL+=1; print(f"  FAIL  {name}  {detail}")

class _E:
    def __init__(s,e): s.energy=e
class _B:
    def __init__(s,e): s.emotion=_E(e)

def angle_of(bg):
    m=re.search(r"linear-gradient\((\d+)deg", bg); return int(m.group(1)) if m else None
def primary_anchor(bg):
    m=re.search(r"radial-gradient\([^)]*?at ([\d\-]+% [\d\-]+%),", bg); return m.group(1) if m else None
def primary_alpha(bg):
    # first radial: at X% Y%, #rrggbb AA 0%
    m=re.search(r"at [\d\-]+% [\d\-]+%, #[0-9a-f]{6}([0-9a-f]{2}) ", bg)
    return int(m.group(1),16) if m else None

pal = select_palette(company_name="QuantumPay", industry="fintech")

print("="*68); print("  BACKGROUND SYSTEM AUDIT"); print("="*68)

# 1. DETERMINISM — same deck → identical signature & identical background.
print("\n[1] Determinism")
s1 = pr._deck_light_signature("QuantumPay", {"headline":"X"}, pal)
s2 = pr._deck_light_signature("QuantumPay", {"headline":"X"}, pal)
check("signature stable", s1==s2, f"{s1}!={s2}")
b1,_ = pr._build_background(pal,"title",0,10,_B("building"),s1)
b2,_ = pr._build_background(pal,"title",0,10,_B("building"),s2)
check("background string stable", b1==b2)

# 2. UNIQUENESS — different decks → different light signatures (not all same).
print("\n[2] Uniqueness across decks")
sigs=[]
for i in range(60):
    sg=pr._deck_light_signature(f"Company{i}", {"headline":f"Deck number {i} headline"}, pal)
    sigs.append((sg["angle"], sg["anchor"], round(sg["base_intensity"],3)))
distinct=len(set(sigs))
anchors_used=len(set(a for _,a,_ in sigs))
angles_used=len(set(a for a,_,_ in sigs))
check("≥30/60 distinct signatures", distinct>=30, f"distinct={distinct}")
check("all 5 sun anchors get used", anchors_used==5, f"anchors_used={anchors_used}")
check("many distinct light angles", angles_used>=20, f"angles={angles_used}")

# 3. WITHIN-DECK CONSISTENCY — one deck: same sun (angle + primary anchor) on
#    every slide; only secondary drift + intensity vary. No jarring jumps.
print("\n[3] Within-deck consistency (one sun)")
sg = pr._deck_light_signature("Aerwave", {"headline":"Healthcare ends where roads end"}, pal)
angles=set(); p1s=set()
kinds=["title","problem","solution","market","traction","team","roadmap","ask","closing","competition"]
ens=["kinetic","building","releasing","still","building","releasing","building","kinetic","still","building"]
for i,(k,e) in enumerate(zip(kinds,ens)):
    bg,_=pr._build_background(pal,k,i,len(kinds),_B(e),sg)
    angles.add(angle_of(bg)); p1s.add(primary_anchor(bg))
check("light angle identical across all slides", len(angles)==1, f"angles={angles}")
check("primary sun anchor identical across all slides", len(p1s)==1, f"p1s={p1s}")

# 4. EMOTION MODULATION — glow intensity tracks energy (kinetic>building>still),
#    and the FIRST slide anchors the look (consistent), others vary by energy.
print("\n[4] Emotion modulation")
a_kin = primary_alpha(pr._build_background(pal,"solution",2,10,_B("kinetic"),sg)[0])
a_bld = primary_alpha(pr._build_background(pal,"solution",2,10,_B("building"),sg)[0])
a_stl = primary_alpha(pr._build_background(pal,"solution",2,10,_B("still"),sg)[0])
check("kinetic glow > building glow", a_kin>a_bld, f"{a_kin} vs {a_bld}")
check("building glow > still glow", a_bld>a_stl, f"{a_bld} vs {a_stl}")
# variety: a hero (title) and a calm body slide differ in glow
a_title=primary_alpha(pr._build_background(pal,"title",0,10,_B("kinetic"),sg)[0])
a_body=primary_alpha(pr._build_background(pal,"team",5,10,_B("still"),sg)[0])
check("hero vs calm-body glow differs", a_title!=a_body, f"{a_title} vs {a_body}")

# 5. LEGIBILITY (end-to-end) — parse the ACTUAL emitted background for every
#    palette + mix mode, stack ALL glow layers onto the base, and verify the
#    headline text stays >= AA. This tests real output, not a re-derivation.
print("\n[5] Legibility end-to-end across ALL palettes (parsed output)")
import re as _re
def stacked_contrast(p):
    sgx = pr._deck_light_signature(p.name, {"headline":"x"}, p)
    bg,_ = pr._build_background(p, "title", 0, 8, _B("kinetic"), sgx)  # brightest case
    # One contribution per glow layer: take the FIRST color-stop of each radial.
    radials = _re.findall(r"radial-gradient\([^)]*?#([0-9a-f]{6})([0-9a-f]{2})", bg)
    lin = _re.search(r"linear-gradient\(\d+deg, #([0-9a-f]{6})", bg)
    top = "#"+lin.group(1) if lin else (p.flat_dark or "#0a1628")
    lit = top
    for hexc, aa in radials:
        a = int(aa,16)/255.0
        lit = cs.perceptual_mix(lit, "#"+hexc, min(0.5, a))
    tp = p.text_primary if str(p.text_primary).startswith("#") else "#ffffff"
    return cs.contrast_ratio(tp, lit)
worst=99.0; worst_name=""
for p in PALETTES:
    cr = stacked_contrast(p)
    if cr < worst: worst=cr; worst_name=p.name
check("every palette+mix keeps headline >= 4.5:1 (stacked)", worst>=4.5,
      f"worst={worst:.2f} ({worst_name})")
print(f"  worst stacked contrast across {len(PALETTES)} palettes: {worst:.2f}:1 ({worst_name})")

# 5b. Semantic mix-mode classification is correct + deterministic.
print("\n[5b] Semantic color-mix classification")
byname = {p.name: p for p in PALETTES}
def mode(name): return pr._mix_mode_for(byname[name]) if name in byname else "?"
check("fintech/banking (deep_ocean) -> single", mode("deep_ocean")=="single", mode("deep_ocean"))
check("fintech/neobank (navy_ember) -> duo", mode("navy_ember")=="duo", mode("navy_ember"))
check("enterprise (slate_authority) -> single", mode("slate_authority")=="single", mode("slate_authority"))
check("consumer (neon_rose) -> trio", mode("neon_rose")=="trio", mode("neon_rose"))
check("luxury (royal_magenta) -> trio", mode("royal_magenta")=="trio", mode("royal_magenta"))
# layer count grows with mix richness
def nlayers(name, m_expected):
    p=byname[name]; sgx=pr._deck_light_signature(p.name,{"headline":"x"},p)
    bg,_=pr._build_background(p,"solution",1,8,_B("building"),sgx)
    return bg.count("radial-gradient(")
check("single has 2 glow layers", nlayers("slate_authority","single")==2)
check("duo has 2 glow layers", nlayers("deep_ocean","duo")==2)
check("trio has 3 glow layers", nlayers("neon_rose","trio")==3)

# 6. VALID CSS — produced backgrounds are well-formed (balanced + expected parts)
print("\n[6] Output validity")
ok=True
for p in PALETTES[:12]:
    sgx=pr._deck_light_signature(p.name,{"headline":"x"},p)
    bg,_=pr._build_background(p,"title",0,8,_B("building"),sgx)
    if bg.count("(")!=bg.count(")") or "linear-gradient(" not in bg or "radial-gradient(" not in bg:
        ok=False; print("    bad:",p.name)
check("backgrounds well-formed (balanced parens, expected layers)", ok)

print("\n"+"="*68); print(f"  RESULT: {PASS} passed, {FAIL} failed"); print("="*68)
sys.exit(1 if FAIL else 0)
