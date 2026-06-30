"""Rigorous audit of color_science.py. No assertions left implicit — every
property is checked against known references or first principles."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine import color_science as cs

PASS, FAIL = 0, 0
def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"  PASS  {name}")
    else:
        FAIL += 1; print(f"  FAIL  {name}  {detail}")

print("="*70)
print("  COLOR SCIENCE AUDIT")
print("="*70)

# 1. Round-trip hex -> oklab -> hex must be lossless (±1/255 per channel).
print("\n[1] Round-trip hex->oklab->hex (lossless within 1/255)")
samples = ["#000000","#ffffff","#0ea5e9","#f97316","#10b981","#a855f7",
           "#1a3a5c","#0a1628","#ec4899","#64748b","#eab308","#06b6d4"]
worst = 0
for h in samples:
    rt = cs.oklab_to_hex(cs.hex_to_oklab(h))
    o = cs.hex_to_rgb(h); r = cs.hex_to_rgb(rt)
    diff = max(abs(o[i]-r[i])*255 for i in range(3))
    worst = max(worst, diff)
    check(f"{h} -> {rt}", diff <= 1.0, f"max channel diff {diff:.2f}")
print(f"  worst round-trip error: {worst:.3f}/255")

# 2. Reference OKLab values (from Ottosson's spec, tolerance 0.01).
print("\n[2] Known OKLab reference values")
Lw,aw,bw = cs.hex_to_oklab("#ffffff")
check("white L≈1.0", abs(Lw-1.0)<0.01, f"L={Lw:.4f}")
check("white a,b≈0", abs(aw)<0.01 and abs(bw)<0.01, f"a={aw:.4f} b={bw:.4f}")
Lk,ak,bk = cs.hex_to_oklab("#000000")
check("black L≈0.0", abs(Lk)<0.01, f"L={Lk:.4f}")
# Ottosson reference: #808080-ish mid gray has near-zero a,b
Lg,ag,bg = cs.hex_to_oklab("#808080")
check("mid-gray a,b≈0", abs(ag)<0.01 and abs(bg)<0.01, f"a={ag:.4f} b={bg:.4f}")
check("gray L between 0 and 1", 0.55<Lg<0.65, f"L={Lg:.4f}")

# 3. OKLCH equal-L => equal perceived lightness (allow 8-bit + gamut tolerance).
print("\n[3] OKLCH lightness maps to perceived brightness")
hues = [cs.oklch_to_hex((0.6, 0.08, h)) for h in (30,120,210,300)]
Ls = [cs.hex_to_oklch(h)[0] for h in hues]
check("equal-L across hues stays ~equal (8-bit/gamut tol)", max(Ls)-min(Ls) < 0.012,
      f"Ls={[round(x,3) for x in Ls]}")

# 4. THE REAL, RELEVANT BENEFIT — perceptual lightness uniformity.
#    Interpolating base->glow in OKLab gives EVENLY spaced *perceived* lightness
#    steps (smooth depth, no banding). sRGB interpolation bunches the steps.
#    This is the property that makes our gradient read premium.
print("\n[4] OKLab interpolation = even perceived-lightness steps (smooth depth)")
def _step_unevenness(a, b, space):
    ts = [i/8 for i in range(9)]
    if space == "oklab":
        cols = [cs.perceptual_mix(a, b, t) for t in ts]
    else:
        ra, rb = cs.hex_to_rgb(a), cs.hex_to_rgb(b)
        cols = [cs.rgb_to_hex(tuple(ra[i]+(rb[i]-ra[i])*t for i in range(3))) for t in ts]
    Ls = [cs.hex_to_oklab(c)[0] for c in cols]
    deltas = [Ls[i+1]-Ls[i] for i in range(len(Ls)-1)]
    mean = sum(deltas)/len(deltas)
    return max(abs(d-mean) for d in deltas)  # worst deviation from even
for a,b in [("#0a1628","#0ea5e9"), ("#080418","#a855f7"), ("#0a2820","#10b981")]:
    u_ok = _step_unevenness(a,b,"oklab")
    u_srgb = _step_unevenness(a,b,"srgb")
    check(f"OKLab steps more even than sRGB for {a}->{b}", u_ok <= u_srgb + 1e-4,
          f"oklab_dev={u_ok:.4f} srgb_dev={u_srgb:.4f}")

# 4b. No gray dead-zone for our ACTUAL use (analogous base->glow): the OKLab
#     midpoint stays colorful (chroma well above zero), never muddy gray.
print("\n[4b] Analogous base->glow midpoint stays colorful (no gray dead-zone)")
for base, glow in [("#0a1628","#0ea5e9"), ("#0a2820","#10b981"),
                   ("#080418","#a855f7"), ("#0a1318","#14b8a6")]:
    c_glow = cs.hex_to_oklch(glow)[1]
    c_mid = cs.chroma_at_mix(base, glow, 0.5, "oklab")
    check(f"midpoint colorful for {base}->{glow}", c_mid >= 0.40 * c_glow,
          f"mid={c_mid:.4f} need>={0.40*c_glow:.4f}")

# 4c. Harmony guard makes a complementary pair blend-safe.
print("\n[4c] Harmony guard rescues complementary pairs")
base, comp = "#0a1628", "#f97316"
fixed_glow = cs.harmonize_glow(base, comp, max_arc=45.0)
check("harmonized glow is within arc of base",
      cs.hue_delta(base, fixed_glow) <= 45.5,
      f"hueΔ={cs.hue_delta(base, fixed_glow):.1f}")

# 5. Shade ramp: strictly increasing perceived lightness, hue preserved.
print("\n[5] Tonal-elevation shade ramp")
for base in ["#0a1628","#080418","#0c0a09"]:
    ramp = cs.shade_ramp(base, steps=4, l_step=0.05)
    Ls = [cs.hex_to_oklab(h)[0] for h in ramp]
    mono = all(Ls[i] < Ls[i+1] for i in range(len(Ls)-1))
    check(f"ramp {base} strictly lighter each step", mono, f"Ls={[round(x,3) for x in Ls]}")
    h0 = cs.hex_to_oklch(base)[2]; hN = cs.hex_to_oklch(ramp[-1])[2]
    # hue should be ~stable (allow wrap tolerance; near-neutral bases may drift)
    base_C = cs.hex_to_oklch(base)[1]
    if base_C > 0.03:
        check(f"ramp {base} hue preserved", cs.hue_delta(base, ramp[-1]) < 8.0,
              f"hueΔ={cs.hue_delta(base,ramp[-1]):.1f}")

# 6. Chroma damping: reduces chroma on dark base, never increases it.
print("\n[6] Chroma damping on dark")
for accent, base in [("#a855f7","#080418"), ("#ec4899","#0a0510"), ("#eab308","#0a0a04")]:
    damped = cs.damp_chroma_for_dark(accent, base)
    c0 = cs.hex_to_oklch(accent)[1]; c1 = cs.hex_to_oklch(damped)[1]
    check(f"{accent} on {base}: chroma not increased", c1 <= c0 + 1e-6,
          f"{c0:.4f}->{c1:.4f}")
    # hue + lightness roughly preserved
    check(f"{accent} damping preserves hue", cs.hue_delta(accent, damped) < 3.0,
          f"hueΔ={cs.hue_delta(accent,damped):.2f}")

# 7. Harmony guard: out-of-arc glow is pulled within max_arc; in-arc unchanged.
print("\n[7] Harmony guard (analogous)")
base = "#0a1628"  # deep navy, hue ~250ish
# a complementary-ish orange glow should be pulled closer
far = "#f97316"
near = cs.harmonize_glow(base, far, max_arc=45.0)
d_before = cs.hue_delta(base, far); d_after = cs.hue_delta(base, near)
check("far glow pulled within ~45° arc", d_after <= 45.5, f"{d_before:.1f}->{d_after:.1f}")
check("harmonize reduced hue distance", d_after <= d_before + 1e-6)
# an already-near glow is unchanged
near_glow = cs.oklch_to_hex((0.7,0.12, (cs.hex_to_oklch(base)[2]+20)%360))
unchanged = cs.harmonize_glow(base, near_glow, max_arc=45.0)
check("near glow unchanged", unchanged == near_glow)
# near-neutral glow untouched
neutral = "#222222"
check("neutral glow untouched", cs.harmonize_glow(base, neutral) == neutral)

# 8. Output validity: every produced hex parses and is in-gamut.
print("\n[8] Output validity (all produced colors are valid hex)")
produced = (cs.shade_ramp("#0a1628",5) +
            [cs.perceptual_mix("#0ea5e9","#f97316",t/10) for t in range(11)] +
            [cs.damp_chroma_for_dark("#a855f7","#080418")])
ok = True
for h in produced:
    try:
        rgb = cs.hex_to_rgb(h)
        if not all(0.0 <= c <= 1.0 for c in rgb): ok=False
    except Exception:
        ok=False
check("all produced hexes valid + in-gamut", ok)

# 9. Contrast sanity (WCAG): white on deep navy passes AA.
print("\n[9] WCAG contrast sanity")
cr = cs.contrast_ratio("#ffffff", "#0a1628")
check("white on deep navy >= 4.5:1", cr >= 4.5, f"ratio={cr:.2f}")

print("\n" + "="*70)
print(f"  RESULT: {PASS} passed, {FAIL} failed")
print("="*70)
sys.exit(1 if FAIL else 0)
