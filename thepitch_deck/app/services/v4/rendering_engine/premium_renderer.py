"""
Premium Deck Renderer — Deterministic composition of ALL visual systems.

This is the single, complete entry point that turns structured slide data into a
production-ready premium HTML deck. Unlike the previous stub, it actually RENDERS
content and it WIRES every engine that used to be orphaned:

  • color_intelligence   → palette (50+ semantic palettes, domain-matched)
  • _DIRECTION_FONTS      → topic-aware, investor-grade font pairing (lab-aligned)
  • content_bible         → the layout law: type scale, 8pt grid, per-slide specs,
                            safe zones, one-accent rule
  • emotional_design_engine → per-slide "feel" (energy/temperature/movement) which
                            drives background intensity, shader choice and motion
  • advanced_dataviz      → storytelling charts (slope, waterfall, gauges, funnel,
                            proportional circles, lollipop, growth curve, dumbbell)
  • svg_illustration_engine → deterministic fallback vector illustrations

Design principles (why decks now look 2026, not 2015):
  1. EVERY slide has an animated, palette-driven WebGL background — never a flat,
     bland fallback. Variation in shader + intensity is driven by the slide's
     emotional role, so it reads as rhythm, not randomness.
  2. ONE design system across the whole deck — one palette, one type scale, one
     spacing grid, one font pairing, one accent rule. That kills the
     slide-to-slide inconsistency.
  3. Text legibility is guaranteed: a per-layout gradient scrim sits between the
     animated background and the content.
  4. Fully deterministic — no LLM, no API keys, no network. Same input → same
     output. This is what makes "no room for errors" enforceable.
"""

from __future__ import annotations

import hashlib
import html as _html
from typing import Any, Optional

# ── Engine imports (all verified to import cleanly, offline) ──────────────────
from app.services.v4.rendering_engine.color_intelligence import select_palette, ShaderPalette
from app.services.v4.rendering_engine import advanced_dataviz as _viz
from app.services.v4.rendering_engine import color_science as _cs
from app.services.v4.rendering_engine import content_bible as _bible
from app.services.v4.rendering_engine.design_primitives import emotional_design_engine as _emo


# ═══════════════════════════════════════════════════════════════════
# FONT SOURCING — map every heading/body font to a loadable source
# ═══════════════════════════════════════════════════════════════════

# Google Fonts families with the weight axes we need.
_GOOGLE_FONTS: dict[str, str] = {
    "Space Grotesk": "Space+Grotesk:wght@400;500;600;700",
    "Inter": "Inter:wght@300;400;500;600;700;800;900",
    "Playfair Display": "Playfair+Display:wght@400;500;600;700;800;900",
    "Source Serif 4": "Source+Serif+4:wght@400;500;600;700",
    "Manrope": "Manrope:wght@400;500;600;700;800",
    "Archivo": "Archivo:wght@400;500;600;700;800;900",
    "Karla": "Karla:wght@400;500;600;700",
    "Syne": "Syne:wght@400;500;600;700;800",
    "DM Serif Display": "DM+Serif+Display:ital@0;1",
    "DM Sans": "DM+Sans:wght@400;500;600;700",
    "Plus Jakarta Sans": "Plus+Jakarta+Sans:wght@400;500;600;700;800",
    "Cinzel": "Cinzel:wght@400;500;600;700;800;900",
    "Lora": "Lora:wght@400;500;600;700",
}

# Fontshare families (not on Google Fonts) → CSS API slugs.
_FONTSHARE_FONTS: dict[str, str] = {
    "Clash Display": "clash-display@400,500,600,700",
    "Satoshi": "satoshi@400,500,700,900",
    "Boska": "boska@400,500,700",
}

# Fonts that are serifs → get a serif fallback in the CSS stack.
_SERIF_FONTS = {"Playfair Display", "Source Serif 4", "DM Serif Display", "Cinzel", "Lora", "Boska"}


def _font_stack(font: str) -> str:
    """Build a safe CSS font-family stack for a chosen font."""
    fallback = "Georgia, 'Times New Roman', serif" if font in _SERIF_FONTS else "system-ui, -apple-system, sans-serif"
    return f"'{font}', {fallback}"


# ── Colour helpers for shader-gradient presence ──────────────────────────────
def _hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return 12, 12, 16


def _rgb_hex(r: int, g: int, b: int) -> str:
    return "#%02x%02x%02x" % (max(0, min(255, int(r))), max(0, min(255, int(g))), max(0, min(255, int(b))))


def _mix_hex(a: str, b: str, t: float) -> str:
    ar, ag, ab = _hex_rgb(a)
    br, bg, bb = _hex_rgb(b)
    return _rgb_hex(ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t)


def _lum(h: str) -> float:
    r, g, b = _hex_rgb(h)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def _shader_cols(palette) -> str:
    """Three vivid shader stops [deep base, glowing mid, bright accent spark] —
    the QuantumPay deep-ocean recipe. Dark palettes get their mid lifted toward
    the accent so EVERY deck glows (navy, green, ember) instead of going murky."""
    base = palette.shader_c3 or palette.flat_dark or "#06080d"
    mid = palette.shader_c0
    bright = palette.shader_c2 or palette.accent
    if _lum(mid) < 0.14:                       # murky → lift toward the spark
        mid = _mix_hex(mid, bright, min(0.6, (0.14 - _lum(mid)) * 4.5))
    return f"{base},{mid},{bright}"


# ── PREMIUM BACKGROUND SYSTEM (perceptual / OKLab) ───────────────────────────
# Deep base + ONE soft accent glow, rendered with color_science:
#   harmony guard · chroma damping · perceptual blend · tonal elevation.
# The light SOURCE is consistent across a deck (seeded per deck → unique per
# deck), while glow INTENSITY breathes per slide with the emotional energy.

# emotional_design_engine energy → glow presence multiplier (per slide).
_ENERGY_GLOW = {
    "kinetic": 1.16, "building": 1.0, "releasing": 0.86, "still": 0.74,
}

# Candidate deck "sun" positions (primary, secondary). One pair is chosen per
# deck from the seed, giving each deck a consistent — but distinct — light.
_LIGHT_ANCHORS = [
    ("78% 16%", "20% 86%"),
    ("22% 18%", "82% 84%"),
    ("50% 6%",  "50% 104%"),
    ("84% 74%", "16% 24%"),
    ("18% 80%", "82% 22%"),
]

# Semantic color-MIX mode: how many harmonized hues the background blends.
#   single → one accent glow (calmest; ultra-conservative domains)
#   duo    → two analogous hues (rich + cohesive; the default)
#   trio   → three harmonized hues (boldest; expressive domains)
_MIX_SINGLE_DOMAINS = frozenset({
    "banking", "insurance", "legal", "law", "government", "accounting",
    "compliance", "enterprise", "consulting", "corporate", "governance",
})
_MIX_TRIO_DOMAINS = frozenset({
    "consumer", "social", "dating", "fashion", "beauty", "lifestyle",
    "gaming", "entertainment", "music", "creator", "content", "video",
    "streaming", "media", "advertising", "marketing", "crypto", "defi",
    "web3", "nft", "blockchain", "luxury", "jewelry", "art", "gallery",
    "influencer", "performance", "growth",
})


def _mix_mode_for(palette: ShaderPalette) -> str:
    """Decide how many hues the background blends, from the palette's semantic
    domain fit. Conservative domains stay single/calm; expressive domains get
    the richest multi-hue blend. Default is the cohesive two-tone 'duo'."""
    domains = {str(d).lower() for d in (getattr(palette, "domain_fit", None) or [])}
    if domains & _MIX_TRIO_DOMAINS:
        return "trio"
    if domains & _MIX_SINGLE_DOMAINS:
        return "single"
    return "duo"


def _seeded_mix(palette: ShaderPalette, seed: int) -> str:
    """Per-deck background glow richness. Conservative/expressive domains keep
    their intended mode; the neutral default ('duo') is seed-varied across
    single/duo/trio so two neutral-domain startups don't both get the identical
    glow. Reuses the existing single/duo/trio layer builders (all AA-guarded)."""
    base = _mix_mode_for(palette)
    if base != "duo":
        return base
    return ("single", "duo", "duo", "trio")[(seed >> 4) % 4]


def _deck_light_signature(company_name: str, first_slide: dict, palette: ShaderPalette) -> dict:
    """One light signature per deck — a consistent 'sun' (direction + anchor) and
    a base intensity, derived deterministically from deck identity.

    Unique per deck (seeded by company + opener headline + palette), identical
    on re-render of the same deck. This is what makes a deck feel lit by one
    light, while different decks look different."""
    key = f"{company_name}|{(first_slide or {}).get('headline', '')}|{palette.name}"
    seed = int(hashlib.sha1(key.encode("utf-8")).hexdigest()[:8], 16)
    anchor, anchor2 = _LIGHT_ANCHORS[seed % len(_LIGHT_ANCHORS)]
    return {
        "seed": seed,
        "angle": 130 + (seed % 70),               # 130..199° light direction
        "anchor": anchor,
        "anchor2": anchor2,
        "base_intensity": 0.92 + (seed % 17) / 100.0,   # 0.92..1.08 per deck
        "mix": _seeded_mix(palette, seed),        # single | duo | trio (seed-varied)
    }


def _alpha_hex(a: float) -> str:
    """0..1 → 2-digit hex alpha suffix."""
    return "%02x" % max(0, min(255, int(round(a * 255))))


def _glow_color(base: str, hex_color: str, *, hue_shift: float = 0.0, cap: float = 0.15) -> str:
    """Condition a glow color: optional analogous hue shift, then harmony guard
    (keep analogous to base) + chroma damping (no vibration on dark)."""
    if hue_shift:
        L, C, H = _cs.hex_to_oklch(hex_color)
        hex_color = _cs.oklch_to_hex((L, C, (H + hue_shift) % 360.0))
    hex_color = _cs.harmonize_glow(base, hex_color, max_arc=50.0)
    return _cs.damp_chroma_for_dark(hex_color, base, max_chroma=cap)


def _drift_pos(pos: str, i: int) -> str:
    """Nudge a 'x% y%' anchor by a small deterministic per-slide offset so the
    secondary glow drifts gently (variety) while the primary 'sun' stays fixed
    (consistency). Bounded so it never wanders out of its region."""
    try:
        xs, ys = pos.split()
        x = float(xs.rstrip("%")); y = float(ys.rstrip("%"))
    except Exception:
        return pos
    dx = ((i * 13) % 17) - 8
    dy = ((i * 7) % 13) - 6
    return f"{max(-10.0, min(110.0, x + dx)):.0f}% {max(-10.0, min(110.0, y + dy)):.0f}%"


def _build_background(palette, kind: str, i: int, n: int, brief, sig: dict):
    """Premium static background rendered with perceptual (OKLab) color math.

      • harmony guard   → every glow hue kept analogous to base (no gray zone)
      • chroma damping  → accents won't vibrate against the dark base
      • perceptual mix  → glow blended in OKLab (smooth, never muddy)
      • tonal elevation → base lifted in perceived lightness for real depth
      • semantic mix    → single / duo / trio hues, chosen by the palette domain
      • emotion + sig   → glow INTENSITY varies per slide by energy; light SOURCE
                          is consistent across the whole deck (seeded per deck)
      • legibility      → glow capped so headline text stays ≥ WCAG AA

    Returns (background_html, "clean"). Deterministic. No texture, no animation.
    """
    base = palette.flat_dark or palette.shader_c3 or "#0a1628"
    raw_accent = palette.shader_c2 or palette.accent or "#0ea5e9"
    accent = _glow_color(base, raw_accent, cap=0.15)
    mid = _glow_color(base, palette.shader_c0 or palette.accent or base, cap=0.13)
    if _cs.relative_luminance(mid) < 0.02:           # murky mid → lift in OKLab
        mid = _cs.perceptual_mix(base, accent, 0.5)
    mid_glow = _cs.perceptual_mix(base, mid, 0.55)
    top = _cs.lighten(base, 0.055)                   # tonal-elevation lift

    # Per-slide glow intensity: emotional energy × per-deck base intensity.
    energy = getattr(getattr(brief, "emotion", None), "energy", None) if brief else None
    role = _ENERGY_GLOW.get(energy, 1.1 if kind in _HERO_KINDS else 0.85)
    intensity = role * float(sig.get("base_intensity", 1.0))

    mix = sig.get("mix", "duo")

    # Consistent 'sun' (deck anchor) for the primary glow; gentle per-slide drift
    # on the secondary so slides vary without the light source jumping.
    p1 = sig.get("anchor", "78% 16%")
    p2 = _drift_pos(sig.get("anchor2", "20% 86%"), i)
    angle = int(sig.get("angle", 150))

    # Build the glow layers per mix mode. Each entry = (color, alpha, position).
    acc_a = min(0.32, 0.255 * intensity)
    if mix == "single":
        layers = [
            (accent, acc_a, p1, 72, acc_a * 0.40),
            (mid_glow, min(0.28, 0.225 * intensity), p2, 82, None),
        ]
    elif mix == "trio":
        neigh_a = _glow_color(base, raw_accent, hue_shift=-26.0, cap=0.13)
        third = _drift_pos("30% 92%", i)
        layers = [
            (accent, min(0.30, 0.24 * intensity), p1, 64, None),
            (neigh_a, min(0.24, 0.19 * intensity), p2, 62, None),
            (mid_glow, min(0.24, 0.2 * intensity), third, 78, None),
        ]
    else:  # duo (default): accent + an analogous +30° neighbor
        neigh_a = _glow_color(base, raw_accent, hue_shift=30.0, cap=0.14)
        layers = [
            (accent, acc_a, p1, 70, acc_a * 0.33),
            (neigh_a, min(0.27, 0.215 * intensity), p2, 74, None),
        ]

    # Legibility guard: stack all glows onto the lit point conservatively and
    # ensure headline text clears AA with margin (target 5.0, not just 4.5);
    # dampen uniformly if any palette/mix is ever too bright. Light accents
    # (cyan/mint/gold) lift the base most, so the margin matters.
    tp = palette.text_primary if str(palette.text_primary).startswith("#") else "#ffffff"
    scale = 1.0
    for _ in range(6):
        lit = top
        for (col, a, _pos, _sz, _a2) in layers:
            lit = _cs.perceptual_mix(lit, col, min(0.5, a * scale))
        if _cs.contrast_ratio(tp, lit) >= 5.0:
            break
        scale *= 0.85

    # Emit radial layers + the base linear gradient.
    radials = []
    for (col, a, pos, sz, a2) in layers:
        a = a * scale
        if a2 is not None:
            radials.append(
                f"radial-gradient({sz}% {sz}% at {pos}, {col}{_alpha_hex(a)} 0%, "
                f"{col}{_alpha_hex(a2 * scale)} 42%, transparent {sz}%)"
            )
        else:
            radials.append(
                f"radial-gradient({sz}% {sz}% at {pos}, {col}{_alpha_hex(a)} 0%, transparent {sz}%)"
            )
    radials.append(f"linear-gradient({angle}deg, {top} 0%, {base} 64%)")
    bg = '<div class="bg" style="background:' + ",".join(radials) + '"></div>'
    return bg, "clean"


def _build_font_links(heading: str, body: str) -> str:
    """Build <link> tags loading only the fonts actually used (Google + Fontshare)."""
    links: list[str] = [
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
    ]
    google: list[str] = []
    fontshare: list[str] = []
    # JetBrains Mono is always loaded for tabular numerals on metrics.
    google.append("JetBrains+Mono:wght@400;500;700")
    for font in {heading, body}:
        if font in _GOOGLE_FONTS:
            google.append(_GOOGLE_FONTS[font])
        elif font in _FONTSHARE_FONTS:
            fontshare.append(_FONTSHARE_FONTS[font])
    if google:
        fam = "&".join(f"family={g}" for g in dict.fromkeys(google))
        links.append(f'<link href="https://fonts.googleapis.com/css2?{fam}&display=swap" rel="stylesheet">')
    for slug in dict.fromkeys(fontshare):
        links.append(f'<link href="https://api.fontshare.com/v2/css?f[]={slug}&display=swap" rel="stylesheet">')
    return "\n".join(links)


# ═══════════════════════════════════════════════════════════════════
# PALETTE → VISUAL DIRECTION (drives font personality per topic)
# ═══════════════════════════════════════════════════════════════════

_PALETTE_DIRECTION: dict[str, str] = {
    # Trust / finance
    "deep_ocean": "midnight_navy", "sapphire_trust": "swiss_editorial",
    "navy_ember": "midnight_navy", "deep_teal": "sage_calm", "deep_lagoon": "midnight_navy",
    # AI / tech
    "neural_purple": "neon_futurism", "indigo_void": "obsidian_tech",
    "electric_cyan": "obsidian_tech", "quantum_pink": "neon_futurism",
    "midnight_sky": "minimal_dark", "blueprint": "obsidian_tech", "obsidian_fire": "bold_contrast",
    # Energy / bold
    "volcanic_ember": "bold_contrast", "crimson_bold": "bold_contrast",
    "gold_rush": "luxury_gold", "amber_glow": "warm_narrative", "dark_coral": "coral_energy",
    # Growth / nature / health
    "forest_depth": "earth_organic", "living_green": "earth_organic", "arctic_mint": "sage_calm",
    # Calm / enterprise
    "slate_authority": "swiss_editorial", "warm_stone": "warm_narrative",
    "monochrome_pure": "minimal_dark",
    # Consumer / playful
    "neon_rose": "coral_energy", "violet_dream": "berry_creative",
    "fresh_mint": "pastel_soft", "dusk_bloom": "coral_energy", "acid_lime": "bold_contrast",
    # Luxury
    "royal_magenta": "luxury_gold", "burnished_gold": "luxury_gold",
}

_STYLE_DIRECTION_FALLBACK = {
    "organic": "earth_organic",
    "flowing": "sage_calm",
    "geometric": "obsidian_tech",
    "minimal": "swiss_editorial",
}


def _visual_direction_for(palette: ShaderPalette) -> str:
    return _PALETTE_DIRECTION.get(palette.name) or _STYLE_DIRECTION_FALLBACK.get(palette.texture_style, "minimal_dark")


# ── Typography selection (single source of truth) ────────────────────────────
# direction → (heading font, body font, heading weight). Investor-grade faces
# only, aligned with the proven combinations in tests/typography_lab.html:
# Plus Jakarta Sans / Inter for premium-enterprise, Space Grotesk for tech,
# a refined serif (Source Serif 4 / Fraunces) for trust & editorial. JetBrains
# Mono is always loaded for metrics. No youthful/display faces (Clash Display,
# Syne, Archivo, …) — those read as marketing-template, not boardroom.
_DIRECTION_FONTS: dict[str, tuple[str, str, int]] = {
    "minimal_dark":       ("Plus Jakarta Sans", "Inter", 800),
    "swiss_editorial":    ("Plus Jakarta Sans", "Inter", 700),
    "light_professional": ("Plus Jakarta Sans", "Inter", 700),
    "obsidian_tech":      ("Space Grotesk", "Inter", 700),
    "neon_futurism":      ("Space Grotesk", "Inter", 700),
    "bold_contrast":      ("Space Grotesk", "Inter", 800),
    "cinematic_dark":     ("Space Grotesk", "Inter", 800),
    "midnight_navy":      ("Source Serif 4", "Inter", 700),
    "luxury_gold":        ("Fraunces", "Inter", 700),
    "warm_narrative":     ("Fraunces", "Inter", 600),
    "earth_organic":      ("Fraunces", "Inter", 600),
    "sage_calm":          ("Manrope", "Inter", 700),
    "coral_energy":       ("Manrope", "Inter", 700),
    "berry_creative":     ("Manrope", "Inter", 700),
    "pastel_soft":        ("Manrope", "Inter", 700),
}
_DEFAULT_FONTS: tuple[str, str, int] = ("Plus Jakarta Sans", "Inter", 700)


def _fonts_for_direction(direction: str) -> tuple[str, str, int]:
    """Return (heading_font, body_font, heading_weight) for a visual direction."""
    return _DIRECTION_FONTS.get(direction, _DEFAULT_FONTS)


# ═══════════════════════════════════════════════════════════════════
# WEBGL SHADER SYSTEM (proven) — 5 animated fragment shaders
# ═══════════════════════════════════════════════════════════════════

def _build_webgl_shader_js() -> str:
    return r'''
const VS='attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';
const COMMON=`precision highp float;uniform float t;uniform vec2 r;uniform vec3 c1,c2,c3;
float noise(vec2 p){vec2 i=floor(p);vec2 f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);
float a=dot(sin(i*vec2(127.1,311.7)+cos(i.yx*vec2(269.5,183.3))),vec2(43758.5,22578.1));
float b=dot(sin((i+vec2(1,0))*vec2(127.1,311.7)+cos((i+vec2(1,0)).yx*vec2(269.5,183.3))),vec2(43758.5,22578.1));
float c=dot(sin((i+vec2(0,1))*vec2(127.1,311.7)+cos((i+vec2(0,1)).yx*vec2(269.5,183.3))),vec2(43758.5,22578.1));
float d=dot(sin((i+vec2(1,1))*vec2(127.1,311.7)+cos((i+vec2(1,1)).yx*vec2(269.5,183.3))),vec2(43758.5,22578.1));
return fract(mix(mix(a,b,f.x),mix(c,d,f.x),f.y)/1e4);}
float fbm(vec2 p,float time){float v=0.,a=.5,f=1.;mat2 rot=mat2(.8,-.6,.6,.8);
for(int i=0;i<6;i++){v+=a*noise(p*f+time*.02*float(i+1));p=rot*p;f*=2.;a*=.5;}return v;}
float blob(vec2 p,vec2 ctr,float sz,float sf){float d=length(p-ctr);return smoothstep(sz+sf,sz-sf,d);}
vec3 s2l(vec3 c){return pow(max(c,0.),vec3(2.2));}
vec3 l2s(vec3 c){return pow(max(c,0.),vec3(.4545));}
vec3 l2ok(vec3 c){float l=.4122*c.r+.5363*c.g+.0514*c.b;float m=.2119*c.r+.6807*c.g+.1074*c.b;float s=.0883*c.r+.282*c.g+.6302*c.b;
l=pow(max(l,0.),.333);m=pow(max(m,0.),.333);s=pow(max(s,0.),.333);
return vec3(.2105*l+.7936*m-.0041*s,1.9779*l-2.4285*m+.4506*s,.0259*l+.7827*m-.8086*s);}
vec3 ok2l(vec3 c){float l=c.x+.3963*c.y+.2158*c.z;float m=c.x-.1056*c.y-.0639*c.z;float s=c.x-.0894*c.y-1.2914*c.z;
return vec3(4.0767*l*l*l-3.3077*m*m*m+.231*s*s*s,-1.2684*l*l*l+2.6097*m*m*m-.3413*s*s*s,-.0042*l*l*l-.7034*m*m*m+1.7076*s*s*s);}
vec3 mixOK(vec3 a,vec3 b,float tt){return l2s(max(ok2l(mix(l2ok(s2l(a)),l2ok(s2l(b)),clamp(tt,0.,1.))),0.));}
float luma(vec3 c){return dot(c,vec3(.2126,.7152,.0722));}`;
const PATTERNS={
Nebula:`float T=t*.0006;vec2 np=uv*1.5;
float nn=fbm(np+vec2(T*.6,T*.3),t*.02);
nn+=fbm(np*2.-vec2(T*.9,T*.45),t*.03)*.5;
nn+=fbm(np*4.+vec2(T*.3,T*.15),t*.04)*.25;
float blend=clamp(nn*.35+.45,0.,1.);`,
Radial:`float T=t*.0024;vec2 rp=uv-.5;float rang=atan(rp.y,rp.x);float rdist=length(rp);
float blend=sin(rang*2.+rdist*6.-T*2.)*.25+rdist*.35+.4;blend=clamp(blend,0.,1.);`,
Ember:`float T=t*.00015;float blend=0.;
for(int i=0;i<5;i++){float fi=float(i);float phase=fi*1.3;
vec2 pos=vec2(.2+fi*.15+sin(T*(.4+fi*.1)+phase)*.12,.3+fi*.1+cos(T*(.35+fi*.08)+phase)*.15);
float pulse=.5+.3*sin(t*(.0008+fi*.0002)+phase);float d=length(uv-pos);
float glow=exp(-d*(4.-fi*.3))*pulse;float bloom=exp(-d*(1.5-fi*.1))*pulse*.3;blend+=glow+bloom;}
blend=clamp(blend*.7,0.,1.);blend=mix(blend,blend+uv.y*.15,.5);`};
const SHADES={
Lush:`col=max(col,vec3(.015,.012,.02));col=col*col*(3.-2.*col);float l=luma(col);col.r+=l*.015;col.b+=(1.-l)*.01;
float vig=1.-pow(length((uv-.5)*1.4),2.)*.3;col*=vig;col+=col*smoothstep(.5,.9,l)*.08;`,
Noir:`col=max(col,vec3(.008,.006,.012));col=pow(col,vec3(1.1));col=col*col*(3.-2.*col);float l=luma(col);
col.b+=(1.-l)*.02;col.r-=(1.-l)*.01;float vig=1.-pow(length((uv-.5)*1.6),2.)*.4;col*=vig;`,
Haze:`col=col*.85+.08;col=mix(col,col*col*(3.-2.*col),.5);float l=luma(col);col=mix(col,vec3(l),.12);
float vig=1.-pow(length((uv-.5)*1.1),2.)*.15;col*=vig;col+=vec3(.02,.018,.025)*(1.-l);`};
function buildFS(pat,shd){return COMMON+'\nvoid main(){vec2 uv=gl_FragCoord.xy/r;\n'+(PATTERNS[pat]||PATTERNS.Nebula)+
'\nvec3 col;float b=clamp(blend,0.,1.);if(b<.5){col=mixOK(c1,c2,b*2.);}else{col=mixOK(c2,c3,(b-.5)*2.);}col=mixOK(col,c3,pow(b,3.)*.1);\n'+
(SHADES[shd]||SHADES.Lush)+'\nfloat grain=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233))+t*.01)*43758.5453);col*=.997+grain*.003;gl_FragColor=vec4(clamp(col,0.,1.),1.);}';}
function _hexGL(h){h=h.replace('#','');if(h.length===3){h=h[0]+h[0]+h[1]+h[1]+h[2]+h[2];}return[parseInt(h.slice(0,2),16)/255,parseInt(h.slice(2,4),16)/255,parseInt(h.slice(4,6),16)/255];}
function _err(m){(window.__shaderErrors=window.__shaderErrors||[]).push(String(m).slice(0,140));}
function _initGL(c){
  const pat=c.dataset.pattern||'Nebula',grd=c.dataset.grade||'Lush';
  const cols=(c.dataset.colors||'').split(',').map(x=>_hexGL(x.trim()));
  const spd=parseFloat(c.dataset.speed)||0.25;
  const gl=c.getContext('webgl',{alpha:false,antialias:false});
  if(!gl){c.remove();return;}
  function sh(type,src){const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){_err(gl.getShaderInfoLog(s));return null;}return s;}
  const vsh=sh(gl.VERTEX_SHADER,VS),fsh=sh(gl.FRAGMENT_SHADER,buildFS(pat,grd));
  if(!vsh||!fsh){c.remove();return;}
  const p=gl.createProgram();gl.attachShader(p,vsh);gl.attachShader(p,fsh);gl.linkProgram(p);
  if(!gl.getProgramParameter(p,gl.LINK_STATUS)){_err(gl.getProgramInfoLog(p));c.remove();return;}
  gl.useProgram(p);
  const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
  const a=gl.getAttribLocation(p,'a');gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);
  gl.uniform3fv(gl.getUniformLocation(p,'c1'),cols[0]||[0.02,0.03,0.04]);
  gl.uniform3fv(gl.getUniformLocation(p,'c2'),cols[1]||[0.08,0.1,0.12]);
  gl.uniform3fv(gl.getUniformLocation(p,'c3'),cols[2]||[0.2,0.3,0.4]);
  const uT=gl.getUniformLocation(p,'t'),uR=gl.getUniformLocation(p,'r');
  function rs(){const d=Math.min(devicePixelRatio,2);c.width=c.clientWidth*d;c.height=c.clientHeight*d;gl.viewport(0,0,c.width,c.height);gl.uniform2f(uR,c.width,c.height);}
  rs();window.addEventListener('resize',rs);
  const s0=performance.now();const _exp=location.search.indexOf('export=1')>=0;
  (function loop(){const t=(performance.now()-s0);gl.uniform1f(uT,t*spd);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);if(_exp&&t>700)return;requestAnimationFrame(loop);})();
}
function _bootShader(el){if(!el)return;var c=el.querySelector('canvas.bg');if(c&&c.dataset.on!=='1'){c.dataset.on='1';_initGL(c);}}
if(location.search.indexOf('export=1')>=0){document.querySelectorAll('.s').forEach(_bootShader);}
else{window.__bootShader=_bootShader;_bootShader(document.querySelector('.s'));}'''


def _build_navigation_js(n: int) -> str:
    return ('''
let cur=0;const N=__N__,sl=[...document.querySelectorAll('.s')],dc=document.getElementById('dt'),bar=document.getElementById('progress');
if(location.search.indexOf('export=1')>=0){const dk=document.getElementById('dk');if(dk)dk.classList.add('exporting');document.documentElement.style.overflow='visible';document.body.style.overflow='visible';document.body.style.height='auto';}
for(let i=0;i<N;i++){const b=document.createElement('button');b.className='dd';b.setAttribute('aria-label','Slide '+(i+1));b.onclick=()=>go(i);dc.appendChild(b);}
const dt=[...dc.querySelectorAll('.dd')];
function go(n){if(n<0||n>=N||n===cur)return;sl[cur].classList.remove('on');dt[cur].classList.remove('on');cur=n;sl[cur].classList.add('on');dt[cur].classList.add('on');bar.style.width=((cur+1)/N*100)+'%';}
document.addEventListener('keydown',e=>{if(['ArrowRight',' ','PageDown'].includes(e.key)){e.preventDefault();go(cur+1);}if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(cur-1);}});
sl[0].classList.add('on');dt[0].classList.add('on');bar.style.width=(1/N*100)+'%';''').replace("__N__", str(n))


# ═══════════════════════════════════════════════════════════════════
# GLOBAL CSS — built from content_bible (type scale, grid, colors)
# Uses placeholder substitution (no f-string brace escaping = no bugs).
# ═══════════════════════════════════════════════════════════════════

def _shader_from_style(style: str) -> str:
    """Map a palette texture_style to a shader name (compat for llm_designer)."""
    return {"organic": "nebula", "flowing": "flowing", "geometric": "prismatic",
            "minimal": "wash"}.get(style or "", "aurora")


def _build_particles_js() -> str:
    """Particle initializer (compat for llm_designer shell)."""
    return ("function _mkParticles(id,count){var el=document.getElementById(id);if(!el)return;"
            "for(var i=0;i<count;i++){var p=document.createElement('div');p.className='particle';"
            "p.style.left=(Math.random()*100)+'%';p.style.animationDelay=(Math.random()*20)+'s';"
            "p.style.animationDuration=(15+Math.random()*15)+'s';el.appendChild(p);}}")


def _build_global_css(accent: str) -> str:
    """Premium shell CSS for the LLM-designed deck (compat for llm_designer).
    The LLM authors per-slide inline styles; this provides the shell + the
    QuantumPay component classes it can lean on."""
    css = r'''
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;overflow:hidden;background:#05060a;color:#fff;font-family:'Inter',system-ui,sans-serif;-webkit-font-smoothing:antialiased}
#dk{position:relative;width:100vw;height:100vh;overflow:hidden}
#progress{position:fixed;top:0;left:0;height:2px;background:__ACC__;z-index:9999;transition:width .5s}
.s{position:absolute;inset:0;opacity:0;pointer-events:none;transition:opacity .6s cubic-bezier(.16,1,.3,1)}
.s.on{opacity:1;pointer-events:auto}
.si{position:absolute;inset:0;padding:56px 72px;overflow:hidden}
canvas.bg{position:absolute;inset:0;width:100%;height:100%;z-index:0}
.particles{position:absolute;inset:0;z-index:1;pointer-events:none;overflow:hidden}
.particle{position:absolute;width:3px;height:3px;border-radius:50%;background:__ACC__55;animation:float-p 20s infinite linear}
@keyframes float-p{0%{transform:translateY(100vh);opacity:0}10%{opacity:1}90%{opacity:1}100%{transform:translateY(-10vh);opacity:0}}
.nav{position:fixed;top:50%;transform:translateY(-50%);z-index:999;width:36px;height:36px;border-radius:50%;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);color:rgba(255,255,255,.5);cursor:pointer;display:flex;align-items:center;justify-content:center;backdrop-filter:blur(8px)}
#pv{left:14px}#nx{right:14px}
#dt{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);display:flex;gap:6px;z-index:999}
.dd{width:6px;height:6px;border-radius:50%;background:rgba(255,255,255,.15);cursor:pointer;border:none}
.dd.on{background:__ACC__;width:20px;border-radius:3px}
.disp{font-family:'Plus Jakarta Sans','Inter';font-size:clamp(56px,8vw,96px);font-weight:800;line-height:.92;letter-spacing:-.04em}
.hero{font-family:'Plus Jakarta Sans','Inter';font-size:clamp(40px,5vw,56px);font-weight:700;line-height:1;letter-spacing:-.03em}
.h1{font-size:clamp(32px,4vw,42px);font-weight:700;line-height:1.1;letter-spacing:-.02em}
.h2{font-size:clamp(22px,2.4vw,28px);font-weight:600;line-height:1.2}
.body{font-size:clamp(15px,1.4vw,18px);font-weight:400;line-height:1.6}
.mono{font-family:'JetBrains Mono';font-variant-numeric:tabular-nums}
.label{font-size:11px;font-weight:600;letter-spacing:.12em;text-transform:uppercase}
.accent{color:__ACC__}.muted{color:rgba(255,255,255,.4)}.sub{color:rgba(255,255,255,.65)}
.glass{background:rgba(255,255,255,.04);backdrop-filter:blur(20px);border:1px solid rgba(255,255,255,.08);border-radius:16px}
.grain{position:absolute;inset:0;pointer-events:none;opacity:.015}
.vignette{position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at center,transparent 0,rgba(0,0,0,.18) 100%)}
@keyframes fade-up{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:none}}
'''
    return css.replace("__ACC__", accent or "#0ea5e9")


def _bible_css_root() -> str:
    """Emit the layout + type LAW from content_bible as CSS variables, so the
    export renderer obeys the single source of truth (TYPE_SCALE / SPACING /
    SAFE_ZONES / LINE_HEIGHTS) instead of its own hardcoded literals."""
    ts = _bible.TYPE_SCALE
    sp = _bible.SPACING
    sz = _bible.SAFE_ZONES
    lh = _bible.LINE_HEIGHTS
    return (
        f"--sp-micro:{sp['micro']}px;--sp-small:{sp['small']}px;--sp-medium:{sp['medium']}px;"
        f"--sp-large:{sp['large']}px;--sp-xl:{sp['xl']}px;--sp-safe:{sp['safe']}px;"
        f"--safe-top:{sz['top']}px;--safe-right:{sz['right']}px;--safe-bottom:{sz['bottom']}px;--safe-left:{sz['left']}px;"
        f"--type-base:{ts['base']}px;--type-body:{ts['body']}px;--type-h3:{ts['h3']}px;"
        f"--type-h2:{ts['h2']}px;--type-h1:{ts['h1']}px;--type-display:{ts['display']}px;--type-mega:{ts['mega']}px;"
        f"--lh-display:{lh['display']};--lh-h1:{lh['h1']};--lh-h2:{lh['h2']};--lh-h3:{lh['h3']};--lh-body:{lh['body']};"
    )


_GLOBAL_CSS_TEMPLATE = r'''
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;overflow:hidden;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}
body{background:#04060a;color:#fff;font-family:var(--body-stack)}
:root{
  --accent:__ACCENT__;--accent-muted:__ACCENT_MUTED__;
  --c-head:__C_HEAD__;--c-sub:__C_SUB__;--c-body:__C_BODY__;--c-muted:__C_MUTED__;--c-label:__C_LABEL__;
  --head-stack:__HEAD_STACK__;--body-stack:__BODY_STACK__;--head-weight:__HEAD_WEIGHT__;
  __BIBLE_VARS__
  --print-bg:__PRINT_BG__;
}
#dk{position:relative;width:100vw;height:100vh;overflow:hidden;perspective:1600px;background:#04060a}
#progress{position:fixed;top:0;left:0;height:2px;background:var(--accent);z-index:9999;transition:width .6s cubic-bezier(.16,1,.3,1)}
.s{position:absolute;inset:0;opacity:0;pointer-events:none;transform:scale(.99);transition:opacity .7s cubic-bezier(.16,1,.3,1),transform .7s cubic-bezier(.16,1,.3,1)}
.s.on{opacity:1;pointer-events:auto;transform:scale(1)}
.bg{position:absolute;inset:0;width:100%;height:100%;z-index:0;display:block}
.scrim{position:absolute;inset:0;z-index:1;pointer-events:none}
.grain{position:absolute;inset:0;z-index:2;pointer-events:none;opacity:__GRAIN__;mix-blend-mode:overlay;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
.vignette{position:absolute;inset:0;z-index:2;pointer-events:none;background:radial-gradient(ellipse at center,transparent 38%,rgba(0,0,0,__VIGNETTE__) 100%)}
.si{position:absolute;inset:0;z-index:3;display:flex;flex-direction:column;justify-content:center;gap:clamp(6px,1.1vh,16px);padding:clamp(44px,5.5vh,76px) clamp(60px,6vw,96px) clamp(52px,6vh,76px) clamp(60px,6vw,96px);overflow:hidden}
.si.center{justify-content:center}
.si.top{justify-content:flex-start}
.si>*{flex:0 0 auto}
/* Headline alignment — fed by Design Director layout_params.headline_alignment.
   Scoped to headings + sub so bullets/charts/cards keep their own flow.
   Absent/left → current left-aligned editorial default. */
.si.ha-center .h-mega,.si.ha-center .h1,.si.ha-center .h2{text-align:center}
.si.ha-center .sub{text-align:center;margin-left:auto;margin-right:auto}
.si.ha-right .h-mega,.si.ha-right .h1,.si.ha-right .h2{text-align:right}
.si.ha-right .sub{text-align:right;margin-left:auto}
/* Headline measure — fed by layout_params.headline_max_width_pct. Caps the
   headline line-length for a tighter editorial rag; absent → full width. */
.h-mega,.h1,.h2{max-width:var(--hmw,none)}
.si.ha-center .h-mega,.si.ha-center .h1,.si.ha-center .h2{margin-left:auto;margin-right:auto}
/* Density-driven whitespace — fed by Design Director layout_params.density_level.
   Sparse breathes (more side padding + gap); dense tightens. Balanced = base. */
.si.dn-sparse{gap:clamp(10px,2vh,24px);padding-left:clamp(64px,6.5vw,104px);padding-right:clamp(64px,6.5vw,104px)}
.si.dn-dense{gap:clamp(3px,.6vh,8px);padding-left:clamp(52px,5.5vw,84px);padding-right:clamp(52px,5.5vw,84px)}
/* Kicker label */
.kick{font-family:var(--head-stack);font-size:13px;font-weight:600;letter-spacing:.22em;text-transform:uppercase;color:var(--accent);margin-bottom:var(--sp-large);opacity:0;animation:rise .7s cubic-bezier(.16,1,.3,1) .05s both}
/* Headlines */
.h-mega{font-family:var(--head-stack);font-weight:var(--head-weight);line-height:var(--lh-display);letter-spacing:-0.035em;color:var(--c-head);font-size:clamp(58px,8.4vw,112px)}
.h1{font-family:var(--head-stack);font-weight:var(--head-weight);line-height:var(--lh-h1);letter-spacing:-0.03em;color:var(--c-head);font-size:clamp(46px,5.9vw,74px)}
.h2{font-family:var(--head-stack);font-weight:var(--head-weight);line-height:var(--lh-h2);letter-spacing:-0.02em;color:var(--c-head);font-size:clamp(37px,4.7vw,58px)}
.sub{font-size:clamp(21px,2.2vw,32px);font-weight:400;line-height:var(--lh-body);color:var(--c-sub);max-width:60ch;margin-top:var(--sp-medium)}
.tag{font-size:clamp(15px,1.2vw,18px);color:var(--c-muted);margin-top:var(--sp-large);letter-spacing:.01em}
.accent{color:var(--accent)}
.mono{font-family:'JetBrains Mono',ui-monospace,monospace;font-variant-numeric:tabular-nums}
/* Bullets */
.bullets{display:flex;flex-direction:column;gap:var(--sp-medium);margin-top:var(--sp-xl);max-width:66ch}
.bul{display:flex;gap:18px;align-items:stretch}
.bul .bmk{flex:0 0 auto;width:2px;align-self:stretch;min-height:1.4em;margin-top:2px;border-radius:2px;background:linear-gradient(180deg,var(--accent),color-mix(in srgb,var(--accent) 10%,transparent))}
.bul .btext{display:flex;flex-direction:column;gap:4px}
.bul .bx{font-size:clamp(20px,2vw,28px);color:var(--c-head);font-weight:600;line-height:1.3;letter-spacing:-0.01em}
.bul .bd{font-size:clamp(17px,1.5vw,22px);color:var(--c-muted);line-height:1.5}
/* Hero stat */
.statwrap{margin:var(--sp-large) 0}
.statbig{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.04em;color:var(--accent);font-size:clamp(48px,7.4vw,var(--type-display));line-height:.95}
.statbig.head{color:var(--c-head)}
.statlbl{font-size:clamp(18px,1.6vw,24px);color:var(--c-muted);margin-top:var(--sp-small);max-width:46ch}
/* Stat grid */
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(20px,2.4vw,44px);margin-top:var(--sp-xl)}
.card{background:rgba(255,255,255,.035);border:1px solid rgba(255,255,255,.08);border-radius:18px;padding:clamp(22px,2.2vw,34px);backdrop-filter:blur(14px)}
.card .cv{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.03em;color:var(--accent);font-size:clamp(36px,4.6vw,var(--type-h1));line-height:1}
.card .cl{font-size:14px;color:var(--c-muted);margin-top:10px;line-height:1.4}
/* Steps — connected flow with numbered tokens */
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(20px,2.6vw,44px);margin-top:var(--sp-xl);position:relative}
.steps::before{content:'';position:absolute;top:18px;left:7%;right:7%;height:1px;background:linear-gradient(90deg,transparent,color-mix(in srgb,var(--accent) 50%,transparent),transparent)}
.step{position:relative;padding-top:54px}
.step .sn{position:absolute;top:0;left:0;width:38px;height:38px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:color-mix(in srgb,var(--accent) 16%,#04060a);border:1.5px solid var(--accent);color:var(--accent);font-family:'JetBrains Mono',monospace;font-size:13px;font-weight:700;letter-spacing:.04em}
.step .st{font-family:var(--head-stack);font-size:clamp(19px,1.7vw,25px);font-weight:600;color:var(--c-head);margin-top:4px}
.step .sd{font-size:15px;color:var(--c-muted);line-height:1.55;margin-top:10px;max-width:30ch}
/* Two-column data */
.split{display:grid;grid-template-columns:1.05fr .95fr;gap:clamp(32px,4vw,72px);align-items:center;margin-top:var(--sp-large);flex:1;min-height:0}
.split.tight{align-items:start}
.vizbox{width:100%}
.bigbox{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);border-radius:20px;padding:clamp(26px,2.6vw,40px);text-align:center;backdrop-filter:blur(14px)}
.bigbox .bv{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.03em;color:var(--accent);font-size:clamp(44px,5.4vw,82px);line-height:1}
.bigbox .bl{font-size:14px;color:var(--c-muted);margin-top:12px}
/* Metrics + pricing */
.mcol{display:flex;flex-direction:column;gap:16px}
.metric{display:flex;justify-content:space-between;align-items:baseline;background:rgba(255,255,255,.035);border:1px solid rgba(255,255,255,.08);border-radius:14px;padding:18px 22px}
.metric .mv{font-family:var(--head-stack);font-weight:700;color:var(--accent);font-size:clamp(26px,2.6vw,38px)}
.metric .ml{font-size:15px;color:var(--c-sub)}
.pricing{background:rgba(255,255,255,.035);border:1px solid rgba(255,255,255,.08);border-radius:18px;padding:8px 24px}
.tier{display:flex;justify-content:space-between;padding:18px 0;border-bottom:1px solid rgba(255,255,255,.07)}
.tier:last-child{border-bottom:none}
.tier .tn{color:var(--c-sub);font-size:16px}
.tier .tp{color:var(--accent);font-weight:600;font-size:16px}
/* Comparison */
.cmp{margin-top:var(--sp-xl);border:1px solid rgba(255,255,255,.08);border-radius:18px;overflow:hidden;max-width:1000px;width:100%;margin-left:auto;margin-right:auto;backdrop-filter:blur(14px);background:rgba(255,255,255,.02)}
.cmp .ch{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:18px 28px;background:rgba(255,255,255,.04);font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase}
.cmp .ch .us{color:var(--accent)}
.cmp .ch .them{color:var(--c-muted)}
.cmp .row{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:18px 28px;border-top:1px solid rgba(255,255,255,.06)}
.cmp .row .us{color:var(--c-head);display:flex;gap:10px;align-items:center;font-size:16px}
.cmp .row .them{color:var(--c-muted);display:flex;gap:10px;align-items:center;font-size:16px}
.ic-y{color:#34d399;font-weight:700}.ic-n{color:#fb7185;font-weight:700}
/* Team */
.team{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(20px,2.6vw,40px);margin-top:var(--sp-xl)}
.member{background:rgba(255,255,255,.035);border:1px solid rgba(255,255,255,.08);border-radius:18px;padding:clamp(22px,2.2vw,30px)}
.member .mn{font-family:var(--head-stack);font-weight:600;font-size:20px;color:var(--c-head)}
.member .mr{font-size:13px;color:var(--accent);margin-top:6px;letter-spacing:.04em}
.member .mb{font-size:14px;color:var(--c-muted);margin-top:14px;line-height:1.5}
/* Timeline */
.tl{display:flex;justify-content:space-between;align-items:flex-start;margin-top:var(--sp-xl);position:relative;padding:0 8px}
.tl::before{content:'';position:absolute;left:8px;right:8px;top:9px;height:2px;background:linear-gradient(90deg,var(--accent),color-mix(in srgb,var(--accent) 20%,transparent))}
.node{position:relative;text-align:center;flex:1}
.node .dot{width:14px;height:14px;border-radius:50%;background:var(--accent);margin:3px auto 0;box-shadow:0 0 0 4px color-mix(in srgb,var(--accent) 22%,transparent)}
.node.dim .dot{background:rgba(255,255,255,.25);box-shadow:none}
.node .ny{font-family:'JetBrains Mono',monospace;font-weight:700;color:var(--c-head);font-size:16px;margin-top:16px}
.node .ne{font-size:13px;color:var(--c-muted);margin-top:8px;line-height:1.4;padding:0 8px}
/* Funds */
.funds{display:flex;gap:clamp(32px,5vw,80px);align-items:center;margin-top:var(--sp-xl);justify-content:center}
.legend{display:flex;flex-direction:column;gap:18px}
.fund{display:flex;gap:16px;align-items:center}
.fund .fp{font-family:var(--head-stack);font-weight:800;color:var(--accent);font-size:28px;width:74px}
.fund .fu{font-size:16px;color:var(--c-sub)}
.illu{width:clamp(220px,26vw,360px);opacity:.95;margin:0 auto}
.illu svg{width:100%;height:auto;display:block}
/* Background atmospheric depth layer (atmospheric_elements) */
.atmo{position:absolute;inset:0;z-index:1;pointer-events:none}
.atmo svg{position:absolute;inset:0;width:100%;height:100%}
/* Footer brand */
.brand{position:absolute;left:clamp(64px,7vw,108px);bottom:34px;z-index:4;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--c-label)}
.pageno{position:absolute;right:clamp(64px,7vw,108px);bottom:34px;z-index:4;font-family:'JetBrains Mono',monospace;font-size:12px;color:var(--c-label)}
/* Nav */
.nav{position:fixed;top:50%;transform:translateY(-50%);z-index:999;width:40px;height:40px;border-radius:50%;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);color:rgba(255,255,255,.6);cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:15px;transition:all .2s;backdrop-filter:blur(8px)}
.nav:hover{background:rgba(255,255,255,.13);color:#fff}
#pv{left:18px}#nx{right:18px}
#dt{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);display:flex;gap:7px;z-index:999}
.dd{width:7px;height:7px;border-radius:50%;background:rgba(255,255,255,.2);cursor:pointer;border:none;transition:all .3s;padding:0}
.dd.on{background:var(--accent);width:22px;border-radius:4px}
/* Problem split — headline above, bullets + hero stat balanced */
.psplit{display:grid;grid-template-columns:1.02fr .98fr;gap:clamp(32px,4.2vw,68px);align-items:center;margin-top:var(--sp-large);width:100%}
.psplit .bullets{margin-top:0}
.statcard{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);border-left:3px solid var(--accent);border-radius:18px;padding:clamp(26px,2.8vw,40px);backdrop-filter:blur(14px)}
/* Business model — unit-economics KPI strip + pricing pills */
.minilbl{font-size:12px;letter-spacing:.18em;text-transform:uppercase;color:var(--c-label);font-weight:600;margin:var(--sp-large) 0 14px}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(18px,2.2vw,34px);width:100%}
.kpi{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);border-top:2px solid var(--accent);border-radius:18px;padding:clamp(22px,2.4vw,34px);backdrop-filter:blur(14px)}
.kpi .kv{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.03em;color:var(--accent);font-size:clamp(38px,4.4vw,62px);line-height:1}
.kpi .kl{font-size:14px;color:var(--c-muted);margin-top:10px;letter-spacing:.03em}
.pricerow{display:flex;gap:16px;flex-wrap:wrap}
.pill{display:flex;gap:14px;align-items:baseline;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:999px;padding:14px 28px}
.pill .pn{color:var(--c-sub);font-size:15px}
.pill .pp{color:var(--accent);font-weight:700;font-size:17px;font-family:var(--head-stack)}
/* Pricing as hero + unit-economics support strip */
.pricehero{display:grid;grid-template-columns:repeat(2,1fr);gap:clamp(20px,2.4vw,36px);width:100%}
.pcard{position:relative;overflow:hidden;background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.1);border-radius:20px;padding:clamp(26px,2.8vw,42px);backdrop-filter:blur(14px)}
.pcard::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--accent)}
.pcard .pp{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.03em;color:var(--accent);font-size:clamp(40px,4.8vw,70px);line-height:1}
.pcard .pt{font-size:16px;color:var(--c-sub);margin-top:12px;letter-spacing:.02em}
.kstrip{display:flex;gap:clamp(28px,4.5vw,72px);width:100%;flex-wrap:wrap}
.kstat{display:flex;flex-direction:column}
.kstat .kv2{font-family:var(--head-stack);font-weight:700;color:var(--c-head);font-size:clamp(26px,2.8vw,42px);line-height:1}
.kstat .kl2{font-size:13px;color:var(--c-muted);margin-top:8px;letter-spacing:.05em;text-transform:uppercase}
/* ── Design-system variants ─────────────────────────────────────────── */
/* Title archetypes */
.title-center{text-align:center;display:flex;flex-direction:column;align-items:center}
.title-center .sub,.title-center .tag{margin-left:auto;margin-right:auto}
.title-split{display:grid;grid-template-columns:1.3fr .7fr;gap:clamp(32px,4vw,72px);align-items:center;width:100%}
/* Traction: hero-dominant */
.trac-split{display:grid;grid-template-columns:1.2fr .8fr;gap:clamp(28px,3.4vw,56px);align-items:center;margin-top:var(--sp-large);width:100%}
.trac-hero .th-v{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.04em;color:var(--accent);font-size:clamp(72px,11vw,150px);line-height:.92}
.trac-hero .th-l{font-size:clamp(15px,1.4vw,19px);color:var(--c-muted);margin-top:10px;max-width:24ch}
.trac-rail{display:flex;flex-direction:column;gap:18px;border-left:1px solid rgba(255,255,255,.1);padding-left:clamp(20px,2.4vw,36px)}
.trac-side .ts-v{font-family:var(--head-stack);font-weight:700;color:var(--c-head);font-size:clamp(30px,3.2vw,46px);line-height:1}
.trac-side .ts-l{font-size:13px;color:var(--c-muted);margin-top:6px;letter-spacing:.04em}
/* Traction: editorial list */
.trac-list{display:flex;flex-direction:column;margin-top:var(--sp-xl);width:100%;max-width:920px}
.trac-row{display:grid;grid-template-columns:minmax(0,260px) 1fr;gap:clamp(20px,3vw,48px);align-items:baseline;padding:22px 0;border-top:1px solid rgba(255,255,255,.1)}
.trac-row .tr-v{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.03em;color:var(--accent);font-size:clamp(40px,4.6vw,68px);line-height:1}
.trac-row .tr-l{font-size:clamp(15px,1.4vw,19px);color:var(--c-sub)}
/* Ask: split + left-anchored */
.ask-split{display:grid;grid-template-columns:1fr .9fr;gap:clamp(36px,4.5vw,80px);align-items:center;width:100%}
.ask-split .h-mega{text-align:left}
.ask-anchor{width:100%}
.ask-anchor .h-mega{text-align:left}
.funds-row{display:flex;gap:clamp(28px,4vw,64px);flex-wrap:wrap;margin-top:var(--sp-xl)}
.ask-cols{display:grid;grid-template-columns:1fr 1fr;gap:clamp(24px,3vw,56px);max-width:1000px;margin:var(--sp-large) auto 0;text-align:left}
.ask-cols .bullets{margin-top:0}
/* Market archetypes */
.split.wide.rev{grid-template-columns:.75fr 1.55fr}
.market-stack{display:flex;flex-direction:column;gap:clamp(20px,2.4vw,32px);width:100%;margin-top:var(--sp-large);align-items:center}
.market-stack .vizbox{width:100%;max-width:840px;margin:0 auto}
.market-stack .vizbox svg{max-height:46vh}
.tam-band{display:flex;align-items:baseline;gap:20px;justify-content:center;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);border-radius:16px;padding:20px 36px}
.tam-band .tb-v{font-family:var(--head-stack);font-weight:800;letter-spacing:-0.03em;color:var(--accent);font-size:clamp(36px,4.4vw,60px)}
.tam-band .tb-l{font-size:15px;color:var(--c-muted)}
/* Business: split */
.biz-split{display:grid;grid-template-columns:1fr .9fr;gap:clamp(32px,4vw,68px);align-items:center;width:100%}
.biz-split .bizcol .minilbl{margin-top:0}
.pcol{display:flex;flex-direction:column;gap:16px}
.kcol{display:flex;flex-direction:column;gap:18px}
/* Competition: rows */
.cmp-rows{margin-top:var(--sp-xl);width:100%;max-width:1000px}
.cmp-rh{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:0 8px 14px;font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase}
.cmp-rh .us{color:var(--accent)}.cmp-rh .them{color:var(--c-muted)}
.cmp-line{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:20px 8px;border-top:1px solid rgba(255,255,255,.1)}
.cmp-line .cl-us{color:var(--c-head);display:flex;gap:10px;align-items:center;font-size:clamp(16px,1.5vw,20px)}
.cmp-line .cl-them{color:var(--c-muted);font-size:clamp(15px,1.4vw,18px);display:flex;align-items:center}
/* Competition: versus */
.vs{display:grid;grid-template-columns:1fr auto 1fr;gap:clamp(20px,2.6vw,40px);align-items:center;margin-top:var(--sp-xl);width:100%}
.vs-card{border-radius:18px;padding:clamp(24px,2.6vw,36px);border:1px solid rgba(255,255,255,.1)}
.vs-us{background:color-mix(in srgb,var(--accent) 10%,transparent);border-color:color-mix(in srgb,var(--accent) 34%,transparent)}
.vs-them{background:rgba(255,255,255,.02)}
.vs-h{font-family:var(--head-stack);font-weight:700;font-size:clamp(18px,1.7vw,24px);margin-bottom:16px}
.vs-us .vs-h{color:var(--accent)}.vs-them .vs-h{color:var(--c-muted)}
.vs-card ul{list-style:none}
.vs-card li{display:flex;gap:10px;align-items:flex-start;padding:9px 0;font-size:clamp(14px,1.35vw,18px);color:var(--c-sub)}
.vs-them li{color:var(--c-muted)}
.vs-or{font-family:var(--head-stack);font-size:14px;color:var(--c-muted);letter-spacing:.1em}
/* Card-style systems (applied at deck level) */
.sys-card-outline .card,.sys-card-outline .kpi,.sys-card-outline .member,.sys-card-outline .statcard,.sys-card-outline .bigbox,.sys-card-outline .pcard{background:transparent;border:1px solid color-mix(in srgb,var(--accent) 34%,transparent);backdrop-filter:none}
.sys-card-bar .card,.sys-card-bar .kpi,.sys-card-bar .member,.sys-card-bar .pcard{background:rgba(255,255,255,.03);border:none;border-left:3px solid var(--accent);border-radius:0 14px 14px 0}
/* Entrance animations + emotion-driven variants (spring easings) */
@keyframes rise{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0;transform:scale(.9)}to{opacity:1;transform:none}}
@keyframes rise{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0;transform:scale(.9)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes slide-r{from{opacity:0;transform:translateX(-20px)}to{opacity:1;transform:none}}
@keyframes floaty{0%,100%{transform:translateY(0)}50%{transform:translateY(-12px)}}
@keyframes glowpulse{0%,100%{text-shadow:0 0 0 rgba(0,0,0,0)}50%{text-shadow:0 0 26px color-mix(in srgb,var(--accent) 55%,transparent)}}
.s.on .anim{animation:rise .75s cubic-bezier(.16,1,.3,1) both}
.s.on .anim-pop{animation:pop .7s cubic-bezier(.34,1.56,.64,1) both}
/* continuous "alive" motion (independent of entry) */
.s.on .illu{animation:floaty 7s ease-in-out infinite, fade 1s ease-out both}
.statbig,.bigbox .bv,.pcard .pp,.card .cv,.kstat .kv2{animation:glowpulse 3.8s ease-in-out infinite}
/* emotion-driven entry: kinetic=overshoot pop, building=rise, releasing/still=fade */
.s.on.e-pop .anim{animation-name:pop;animation-timing-function:cubic-bezier(.34,1.56,.64,1)}
.s.on.e-fade .anim,.s.on.e-fade .anim-pop{animation-name:fade;animation-timing-function:ease-out}
.s.on.e-soft .anim,.s.on.e-soft .anim-pop{animation-name:fade;animation-duration:1.05s;animation-timing-function:ease-out}
@media (prefers-reduced-motion: reduce){*{animation-duration:.01ms!important}}
/* ── ON-SCREEN EXPORT MODE (?export=1) ───────────────────────────────────
   Stacks every slide visible (keeps WebGL shaders) so a capture worker can
   screenshot each .s individually for retina image-PPTX. Animations frozen to
   their end state for a deterministic capture. */
#dk.exporting{position:static;width:auto;height:auto;overflow:visible}
#dk.exporting .s{position:relative;inset:auto;opacity:1;transform:none;width:100vw;height:100vh}
#dk.exporting .anim,#dk.exporting .anim-pop{opacity:1!important;transform:none!important;animation:none!important}
#dk.exporting *{animation:none!important}
#dk.exporting .nav,#dk.exporting #dt,#dk.exporting #progress,#dk.exporting .illu{animation:none!important}
#dk.exporting .nav,.exporting~#dt{display:none!important}
/* ── PRINT / PDF EXPORT ──────────────────────────────────────────────────
   Each slide becomes its own full page. WebGL canvas can't print, so we paint
   a static, on-brand gradient (--print-bg) and freeze all entry animations to
   their final state. Result: crisp VECTOR text + charts, no black pages. */
@media print{
  @page{size:1280px 720px;margin:0}
  html,body{overflow:visible!important;height:auto!important;background:var(--print-bg)}
  #dk{position:static!important;width:auto!important;height:auto!important;overflow:visible!important}
  #progress,.nav,#dt,.pageno{display:none!important}
  .s{position:relative!important;inset:auto!important;opacity:1!important;
     transform:none!important;width:100vw;height:100vh;page-break-after:always;
     break-after:page;overflow:hidden;background:var(--print-bg)}
  .s:last-child{page-break-after:auto;break-after:auto}
  canvas.bg{display:none!important}
  .grain{display:none!important}
  .anim,.anim-pop,.s .anim,.s .anim-pop{opacity:1!important;transform:none!important;animation:none!important}
  *{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}
}
'''


def _global_css(palette: ShaderPalette, head_font: str, body_font: str, head_weight: int) -> str:
    css = _GLOBAL_CSS_TEMPLATE
    repl = {
        "__ACCENT__": palette.accent,
        "__ACCENT_MUTED__": palette.accent_muted,
        "__C_HEAD__": palette.text_primary,
        "__C_SUB__": palette.text_secondary,
        "__C_BODY__": palette.text_secondary,
        "__C_MUTED__": palette.text_muted,
        "__C_LABEL__": "rgba(255,255,255,.3)",
        "__HEAD_STACK__": _font_stack(head_font),        "__BODY_STACK__": _font_stack(body_font),
        "__HEAD_WEIGHT__": str(head_weight),
        "__GRAIN__": str(palette.grain_opacity),
        "__VIGNETTE__": str(palette.vignette_strength),
        "__BIBLE_VARS__": _bible_css_root(),
    }
    # Static brand gradient for print/PDF (WebGL can't rasterise into print).
    _sc = _shader_cols(palette).split(",")
    _base = palette.flat_dark or "#06080d"
    if len(_sc) == 3:
        repl["__PRINT_BG__"] = (
            f"radial-gradient(ellipse 120% 90% at 50% 32%,{_sc[2]} 0%,{_sc[0]} 45%,{_base} 100%)"
        )
    else:
        repl["__PRINT_BG__"] = _base
    for k, v in repl.items():
        css = css.replace(k, v)
    return css


# ═══════════════════════════════════════════════════════════════════
# SMALL HELPERS
# ═══════════════════════════════════════════════════════════════════

def _esc(t: Any) -> str:
    return _html.escape(str(t)) if t is not None else ""


def _viz_config(palette: ShaderPalette, width: int = 560, height: int = 300) -> "_viz.VizConfig":
    # Luminous hero tint derived perceptually from this deck's accent (OKLab),
    # so chart glow matches the deck's own light signature instead of a fixed hue.
    try:
        accent_bright = _cs.lighten(palette.accent, 0.14)
    except Exception:
        accent_bright = palette.accent
    return _viz.VizConfig(
        accent=palette.accent,
        accent_muted=palette.accent_muted,
        text_color=palette.text_primary or "#ffffff",
        text_muted=palette.text_muted or "rgba(255,255,255,.4)",
        grid_color=palette.chart_grid or "rgba(255,255,255,.06)",
        width=width,
        height=height,
        animate=True,
        dark_mode=True,
        accent_bright=accent_bright,
        glow=True,
    )


# Map content intent → a concrete render "kind"
_KIND: dict[str, str] = {
    "title": "title", "cover": "title", "intro": "title", "opening": "title",
    "hook": "title", "opening_hook": "title", "title_slide": "title",
    "problem": "problem", "pain": "problem", "pain_point": "problem", "challenge": "problem",
    "solution": "solution", "value_prop": "solution", "product": "solution", "features": "solution",
    "how_it_works": "how_it_works", "process": "how_it_works", "workflow": "how_it_works",
    "technology": "how_it_works", "architecture": "how_it_works",
    "market": "market", "tam": "market", "market_opportunity": "market",
    "why_now": "market", "opportunity": "market", "market_size": "market",
    "traction": "traction", "metrics": "traction", "momentum": "traction",
    "customers": "traction", "case_study": "traction", "partnerships": "traction", "validation": "traction",
    "business_model": "business_model", "revenue_model": "business_model", "unit_economics": "business_model",
    "go_to_market": "business_model", "gtm": "business_model", "distribution": "business_model",
    "growth_strategy": "business_model", "pricing": "business_model",
    "competition": "competition", "moat": "competition", "why_us": "competition", "differentiation": "competition",
    "competitive_landscape": "competition", "advantage": "competition",
    "team": "team", "founders": "team", "leadership": "team", "team_slide": "team",
    "roadmap": "roadmap", "timeline": "roadmap", "milestones": "roadmap", "path_forward": "roadmap",
    "financials": "financials", "finances": "financials", "projections": "financials",
    "impact": "financials", "outcomes": "financials", "results": "financials",
    "ask": "ask", "fundraise": "ask", "investment": "ask", "the_ask": "ask",
    "funding_use": "ask", "use_of_funds": "ask", "fund_allocation": "ask", "allocation": "ask", "raise": "ask",
    "closing": "closing", "thank_you": "closing", "contact": "closing", "thanks": "closing",
    "vision": "closing", "future": "closing", "north_star": "closing", "mission": "closing",
    "summary": "closing", "recap": "closing",
}

_HERO_KINDS = {"title", "market", "traction", "ask", "closing"}

# ── DESIGN SYSTEM — ONE fixed editorial layout for every deck ─────────────────
# The old style_families + hash-seeded per-deck variant selector (what produced
# inconsistent per-deck layouts) has been removed. Layout is now consistent and
# editorial across every deck; per-deck distinctiveness comes from the palette +
# OKLab light signature and the per-deck data-viz slot, NOT from shuffling
# structural archetypes. (Slide content renderers read these slot defaults; the
# business/competition/traction renderers use their own editorial frames.)
_SYS: dict[str, str] = {
    "id": "editorial", "card": "glass", "title": "center", "mood": "clean",
    "traction": "hero", "ask": "center", "market": "chart_left",
    "business": "split", "competition": "table",
}


def _pick_system(company_name: str, industry: str = "") -> dict[str, str]:
    """Per-deck STRUCTURAL IDENTITY — deterministically select among the layout
    variants the renderers already support, seeded by company + industry.

    Same company → same deck (stable). Different companies → visibly different
    structural systems: card treatment (glass / outline / left-bar), cover
    alignment (centered vs editorial-left), and the traction / market / ask
    silhouettes. This is what stops two startups from producing decks that
    obviously came from the same generator. Every option below is an existing,
    validated renderer branch — no new layouts, deterministic, zero latency."""
    sys = dict(_SYS)
    seed = int(hashlib.sha1(f"{company_name}|{industry}".encode("utf-8")).hexdigest()[:8], 16)

    def pick(options: tuple[str, ...], shift: int) -> str:
        return options[(seed >> shift) % len(options)]

    sys["card"] = pick(("glass", "outline", "bar"), 0)        # card texture across all card slides
    sys["title"] = pick(("center", "left"), 3)                # cover silhouette
    sys["traction"] = pick(("hero", "grid", "row"), 5)        # traction layout
    sys["market"] = pick(("chart_left", "chart_right", "stacked"), 7)  # market layout
    sys["ask"] = pick(("center", "left", "split"), 9)         # ask layout
    return sys


_DEFAULT_KICKER = {
    "problem": "The Problem", "solution": "The Solution", "how_it_works": "How It Works",
    "market": "Market Opportunity", "traction": "Traction", "business_model": "Business Model",
    "competition": "Why We Win", "team": "Team", "roadmap": "Roadmap",
    "financials": "Impact", "ask": "The Ask",
}

# Kind-aware headline fallbacks — a slide must NEVER render an empty <h1>/<h2>.
# Used only when the pipeline omits a headline (graceful degradation).
_DEFAULT_HEADLINE = {
    "title": "",  # filled with company_name at render time
    "problem": "The problem we solve",
    "solution": "Our solution",
    "how_it_works": "How it works",
    "market": "A market on the move",
    "traction": "Momentum that compounds",
    "business_model": "How we make money",
    "competition": "Why we win",
    "team": "The team behind it",
    "roadmap": "Where we're headed",
    "financials": "The impact",
    "ask": "Join us",
    "closing": "Let's build this together",
}


def _fallback_headline(kind: str, company_name: str, s: dict) -> str:
    """Derive a sensible headline when the slide carries none."""
    cand = str(s.get("kicker") or "").strip() or str(s.get("tagline") or "").strip()
    if cand:
        return cand
    if kind == "title" and company_name:
        return company_name
    return _DEFAULT_HEADLINE.get(kind) or _DEFAULT_KICKER.get(kind) or "Overview"


def _kind_for(slide: dict) -> str:
    raw = str(slide.get("intent") or "").lower().strip().replace(" ", "_")
    if slide.get("before_after"):
        return "financials"
    return _KIND.get(raw, "solution")


# ── Background (shader + intensity) driven by emotional brief ─────────────────

def _shader_for(brief, palette: ShaderPalette, kind: str) -> tuple[str, str, float, float]:
    """Return (pattern, grade, canvas_opacity, speed) for a slide.

    Biased to the CALM, premium patterns (luminous fog / radiant / soft curtains).
    The scratchy high-frequency ones (Flux/Tide) are kept in the shader library but
    not auto-selected, because behind content they read as noise, not atmosphere.
    """
    energy = "building"
    if brief is not None:
        energy = brief.emotion.energy or "building"
    # NOTE: pattern names MUST match the keys in _build_webgl_shader_js PATTERNS
    # (Nebula | Radial | Ember). Anything else silently falls back to Nebula.
    if kind in ("title", "closing"):
        pattern = "Radial"      # radiant center — hero moment
    elif kind in ("ask", "traction", "market"):
        pattern = "Ember"       # warm glowing orbs — high-energy slides
    else:
        pattern = "Nebula"      # luminous flowing fog — calm behind content
    if kind == "problem":
        grade = "Noir"
    elif kind not in _HERO_KINDS and energy in ("still", "releasing"):
        grade = "Haze"
    else:
        grade = "Lush"
    # Background presence — visible atmosphere, still under the content.
    opacity = {"kinetic": 0.92, "building": 0.8, "releasing": 0.68, "still": 0.58}.get(energy, 0.78)
    if kind in _HERO_KINDS:
        opacity = min(0.96, opacity + 0.05)
    else:
        opacity = max(0.5, opacity - 0.06)
    speed_mult = {"kinetic": 1.3, "building": 1.0, "releasing": 0.8, "still": 0.65}.get(energy, 1.0)
    speed = round(palette.shader_speed * speed_mult, 3)
    return pattern, grade, round(opacity, 2), speed


def _scrim_for(align: str) -> str:
    if align == "center":
        return "background:radial-gradient(ellipse at 50% 45%,rgba(4,6,10,.34) 0%,rgba(4,6,10,.74) 100%)"
    # content slides: darken the left where text lives, keep right airy
    return "background:linear-gradient(100deg,rgba(4,6,10,.84) 0%,rgba(4,6,10,.58) 48%,rgba(4,6,10,.22) 100%)"


# ═══════════════════════════════════════════════════════════════════
# PER-SLIDE CONTENT RENDERERS
# ═══════════════════════════════════════════════════════════════════

def _r_title(s: dict, palette: ShaderPalette, cfg) -> str:
    kicker = _esc(s.get("kicker") or s.get("industry") or "")
    tag = _esc(s.get("tagline") or "")
    sub = _esc(s.get("subheadline") or "")
    variant = _SYS.get("title", "center")
    head = (
        (f'<span class="kick">{kicker}</span>' if kicker else "")
        + f'<h1 class="h-mega anim" style="{_head_style(s.get("headline"), "mega")}">{_esc(s.get("headline"))}</h1>'
        + (f'<p class="sub anim" style="animation-delay:.15s">{sub}</p>' if sub else "")
        + (f'<p class="tag anim" style="animation-delay:.28s">{tag}</p>' if tag else "")
    )
    if variant == "split":
        return f'<div class="title-center">{head}</div>'
    if variant == "center":
        return f'<div class="title-center">{head}</div>'
    return head  # left / editorial


_VARIETY_SEED = 0  # set per-deck in render_premium_deck; drives slot-viz variety


def _pick_variant(options: tuple, salt: str = "") -> str:
    """Pick one slot form, seeded per deck — consistent within a deck, distinct
    across decks. Same deck always resolves to the same form for a given salt."""
    if not options:
        return ""
    key = f"{_VARIETY_SEED}|{salt}"
    idx = int(hashlib.sha1(key.encode("utf-8")).hexdigest()[:8], 16) % len(options)
    return options[idx]


def _editorial_frame(hero_val: str, note_html: str, chart_svg: str, palette: ShaderPalette) -> str:
    """The fixed editorial layout: one glowing hero number + why-it-matters on
    the left, the (variable) chart in the slot on the right."""
    acc = palette.accent
    try:
        acc_b = _cs.lighten(acc, 0.14)
    except Exception:
        acc_b = acc
    sub = palette.text_muted or "rgba(255,255,255,.6)"
    hero = (
        f'<div style="font-family:inherit;font-weight:800;letter-spacing:-.03em;line-height:.9;'
        f'font-size:clamp(46px,6.5vw,104px);background:linear-gradient(176deg,#fff 34%,{acc_b});'
        f'-webkit-background-clip:text;background-clip:text;color:transparent;'
        f'filter:drop-shadow(0 0 26px {acc}44)">{hero_val}</div>'
    ) if hero_val else ""
    note = f'<div style="font-size:15px;color:{sub};margin-top:14px;line-height:1.5;max-width:32ch">{note_html}</div>' if note_html else ""
    return (
        f'<div class="anim" style="display:flex;gap:44px;align-items:center;margin-top:var(--sp-large,22px)">'
        f'<div style="flex:0 0 38%;min-width:0">{hero}{note}</div>'
        f'<div style="flex:1;min-width:0">{chart_svg}</div></div>'
    )


def _traction_points(cd: list) -> list:
    pts = []
    for d in cd:
        if not isinstance(d, dict):
            continue
        pts.append({
            "label": _esc(d.get("year") or d.get("label") or ""),
            "value": _num(d.get("value", 0)),
            "display": _esc(d.get("display") or d.get("year") or d.get("label") or ""),
        })
    return pts


def _traction_hero(stats: list, pts: list) -> tuple:
    """Pick the hero number: a rate-like metric first, else a computed growth
    multiple, else the lead stat."""
    for st in stats:
        v = str(st.get("value") or "")
        if "%" in v or "\u00d7" in v or v.strip().lower().endswith("x"):
            return _esc(st.get("value")), _esc(st.get("label"))
    if pts and pts[0]["value"]:
        mult = pts[-1]["value"] / pts[0]["value"] if pts[0]["value"] else 0
        if mult >= 2:
            mtxt = f"{mult:.0f}\u00d7" if abs(mult - round(mult)) < 0.15 else f"{mult:.1f}\u00d7"
            return mtxt, "growth since launch"
    if stats:
        return _esc(stats[0].get("value")), _esc(stats[0].get("label"))
    return "", ""


def _r_traction(s: dict, palette: ShaderPalette, cfg) -> str:
    stats = [st for st in (s.get("stats") or []) if isinstance(st, dict)]
    variant = _SYS.get("traction", "row")
    head = f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'
    # ── Editorial frame: one hero + a chart whose FORM varies per deck ──
    pts = _traction_points(s.get("chart_data") or [])
    if len([p for p in pts if p["value"]]) >= 2:
        hero_val, hero_lbl = _traction_hero(stats, pts)
        note = hero_lbl
        supp = next((st for st in stats if _esc(st.get("value")) and _esc(st.get("value")) != hero_val), None)
        if supp:
            note = (note + " &nbsp;·&nbsp; " if note else "") + f'<b style="color:#fff">{_esc(supp.get("value"))}</b> {_esc(supp.get("label"))}'
        form = _pick_variant(_viz.GROWTH_VARIANTS, "traction")
        chart = _viz.render_growth(form, pts, _viz_config(palette, 640, 330))
        return head + _editorial_frame(hero_val, note, chart, palette)
    # ── Fallback (no time-series): existing stat layouts ──
    if variant == "hero" and stats:
        # promote a real metric into the hero slot; if the lead value is a phrase
        # (writer slipped prose into a stat), fall back to the balanced grid.
        if not _is_metric(stats[0].get("value")):
            hero_idx = next((i for i, st in enumerate(stats) if _is_metric(st.get("value"))), None)
            if hero_idx is None:
                variant = "grid"
            else:
                stats = [stats[hero_idx]] + [st for i, st in enumerate(stats) if i != hero_idx]
    if variant == "hero" and stats:
        first, rest = stats[0], stats[1:]
        hero = (
            '<div class="trac-hero anim-pop">'
            f'<div class="th-v">{_esc(first.get("value"))}</div>'
            f'<div class="th-l">{_esc(first.get("label"))}</div></div>'
        )
        side = "".join(
            f'<div class="trac-side anim" style="animation-delay:{0.2 + i*0.1:.2f}s">'
            f'<div class="ts-v">{_esc(st.get("value"))}</div>'
            f'<div class="ts-l">{_esc(st.get("label"))}</div></div>'
            for i, st in enumerate(rest)
        )
        return head + f'<div class="trac-split">{hero}<div class="trac-rail">{side}</div></div>'
    if variant == "grid":
        rows = "".join(
            f'<div class="trac-row anim" style="animation-delay:{0.14 + i*0.1:.2f}s">'
            f'<div class="tr-v">{_esc(st.get("value"))}</div>'
            f'<div class="tr-l">{_esc(st.get("label"))}</div></div>'
            for i, st in enumerate(stats)
        )
        return head + f'<div class="trac-list">{rows}</div>'
    # row (default) — 3 equal cards
    cards = "".join(
        f'<div class="card anim-pop" style="animation-delay:{0.14 + i*0.1:.2f}s">'
        f'<div class="cv">{_esc(st.get("value"))}</div>'
        f'<div class="cl">{_esc(st.get("label"))}</div></div>'
        for i, st in enumerate(stats)
    )
    return (
        f'<h2 class="h2 anim" style="text-align:center">{_esc(s.get("headline"))}</h2>'
        + f'<div class="grid3">{cards}</div>'
    )


def _bul_text(b: Any) -> str:
    if isinstance(b, dict):
        return str(b.get("label") or b.get("text") or b.get("title") or "")
    return str(b)


# ── 2026 duotone icons — filled silhouette (soft) + crisp overlay stroke.
# Each value is (fill_paths, line_paths). Content-scored, never emoji.
_ICONS: dict[str, tuple[str, str]] = {
    "target": ('<circle cx="12" cy="12" r="9"/>', '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/>'),
    "growth": ('<rect x="4" y="13" width="3.4" height="7" rx="1"/><rect x="10.3" y="9" width="3.4" height="11" rx="1"/><rect x="16.6" y="5" width="3.4" height="15" rx="1"/>', '<polyline points="3 15 9 11 13 14 21 5"/><polyline points="16 5 21 5 21 10"/>'),
    "bolt": ('<path d="M13 2 4 14h6l-1 8 9-12h-6z"/>', '<path d="M13 2 4 14h6l-1 8 9-12h-6z"/>'),
    "shield": ('<path d="M12 2l8 3v6c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V5z"/>', '<path d="M12 2l8 3v6c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V5z"/><polyline points="8.8 12 11.2 14.4 15.4 9.6"/>'),
    "globe": ('<circle cx="12" cy="12" r="9"/>', '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.6 2.4 4 5.6 4 9s-1.4 6.6-4 9c-2.6-2.4-4-5.6-4-9s1.4-6.6 4-9z"/>'),
    "users": ('<circle cx="9" cy="8" r="3.6"/><path d="M3 20a6 6 0 0 1 12 0z"/>', '<circle cx="9" cy="8" r="3.6"/><path d="M3 20a6 6 0 0 1 12 0"/><path d="M16 5.2a3.6 3.6 0 0 1 0 6.4"/><path d="M17.5 20a6 6 0 0 0-3.2-5.3"/>'),
    "layers": ('<path d="M12 3l9 5-9 5-9-5z"/>', '<path d="M12 3l9 5-9 5-9-5z"/><polyline points="3 13 12 18 21 13"/>'),
    "clock": ('<circle cx="12" cy="12" r="9"/>', '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/>'),
    "dollar": ('<circle cx="12" cy="12" r="9"/>', '<circle cx="12" cy="12" r="9"/><path d="M14.6 9.3A2.5 2.5 0 0 0 12.4 8h-1a2.2 2.2 0 0 0 0 4.4h1.2a2.2 2.2 0 0 1 0 4.4h-1a2.5 2.5 0 0 1-2.2-1.3"/><line x1="12" y1="6" x2="12" y2="8"/><line x1="12" y1="16" x2="12" y2="18"/>'),
    "network": ('<circle cx="18" cy="6" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="17" cy="18" r="2.6"/>', '<circle cx="18" cy="6" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="17" cy="18" r="2.6"/><line x1="8.3" y1="10.8" x2="15.7" y2="7.2"/><line x1="8.4" y1="13.4" x2="14.8" y2="16.6"/>'),
    "leaf": ('<path d="M20 4c0 8-5 13-13 13 0-8 5-13 13-13z"/>', '<path d="M20 4c0 8-5 13-13 13 0-8 5-13 13-13z"/><path d="M7 17c2-4.5 5-7.5 9-9.5"/>'),
    "ai": ('<path d="M12 3l1.9 5.6L19.5 10l-5.6 1.4L12 17l-1.9-5.6L4.5 10l5.6-1.4z"/>', '<path d="M12 3l1.9 5.6L19.5 10l-5.6 1.4L12 17l-1.9-5.6L4.5 10l5.6-1.4z"/><path d="M18.5 15l.7 2 .8.3-.8.3-.7 2-.7-2-.8-.3.8-.3z"/>'),
    "lock": ('<rect x="5" y="11" width="14" height="9" rx="2.2"/>', '<rect x="5" y="11" width="14" height="9" rx="2.2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'),
    "database": ('<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.6 3.1 3 7 3s7-1.4 7-3V6z"/>', '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.6 3.1 3 7 3s7-1.4 7-3"/><path d="M5 12v6c0 1.6 3.1 3 7 3s7-1.4 7-3"/>'),
    "chip": ('<rect x="7.5" y="7.5" width="9" height="9" rx="1.6"/>', '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5" rx="1"/><line x1="9" y1="3" x2="9" y2="6"/><line x1="15" y1="3" x2="15" y2="6"/><line x1="9" y1="18" x2="9" y2="21"/><line x1="15" y1="18" x2="15" y2="21"/><line x1="3" y1="9" x2="6" y2="9"/><line x1="3" y1="15" x2="6" y2="15"/><line x1="18" y1="9" x2="21" y2="9"/><line x1="18" y1="15" x2="21" y2="15"/>'),
    "heart": ('<path d="M12 20S4 14.5 4 9a4 4 0 0 1 8-1 4 4 0 0 1 8 1c0 5.5-8 11-8 11z"/>', '<path d="M12 20S4 14.5 4 9a4 4 0 0 1 8-1 4 4 0 0 1 8 1c0 5.5-8 11-8 11z"/><polyline points="6.5 12 9.5 12 11 9.5 13 14 14.5 12 17.5 12"/>'),
    "truck": ('<rect x="2" y="7" width="11" height="9" rx="1.4"/>', '<rect x="2" y="7" width="11" height="8" rx="1.4"/><path d="M13 10h4l3 3v2h-7z"/><circle cx="6" cy="18" r="1.8"/><circle cx="17" cy="18" r="1.8"/>'),
    "flag": ('<path d="M6 4h12l-2.4 3.5L18 11H6z"/>', '<line x1="6" y1="3" x2="6" y2="21"/><path d="M6 4h12l-2.4 3.5L18 11H6z"/>'),
    "cycle": ('<circle cx="12" cy="12" r="8"/>', '<path d="M5 12a7 7 0 0 1 11.8-5.1L19 9"/><polyline points="19 4 19 9 14 9"/><path d="M19 12a7 7 0 0 1-11.8 5.1L5 15"/><polyline points="5 20 5 15 10 15"/>'),
    "chart": ('<rect x="3" y="4" width="18" height="16" rx="2"/>', '<rect x="3" y="4" width="18" height="16" rx="2"/><line x1="8" y1="16" x2="8" y2="12"/><line x1="12" y1="16" x2="12" y2="9"/><line x1="16" y1="16" x2="16" y2="13"/>'),
}
# concept → keywords. The matcher SCORES each icon by keyword hits and picks the
# best fit, so each bullet gets a RELEVANT icon (not the same one repeated).
_ICON_KW: list[tuple[str, tuple[str, ...]]] = [
    ("leaf", ("climate", "carbon", "green", "sustain", "emission", "renewable", " eco", "environment", "esg", "offset", "clean energy")),
    ("ai", ("ai ", " ai", "ml ", "model", "intelligen", "neural", "algorithm", "predict", "learning", "llm", "gpt", "automat", "agent")),
    ("bolt", ("fast", "speed", "instant", "real-time", "realtime", "latency", "async", "sub-second", "stream", "live ", "rapid", "throughput", "millisecond")),
    ("shield", ("secure", "security", "trust", "complian", "verified", "verify", "evidence", "proof", "audit", "protect", "fraud", "risk", "guarantee")),
    ("lock", ("privacy", "encrypt", "private", "confidential", "permission", "access control", "gdpr", "soc2", "consent")),
    ("dollar", ("cost", "price", "pricing", "econom", "money", "fund", "capital", "monet", "billing", "payment", "revenue", "margin", "fee", "arr", "mrr", "ltv", "cac")),
    ("growth", ("growth", "scale", "increase", "expand", "trend", "roi", "grow", "momentum", "traction", "uplift", "compound", "10x", "accelerat")),
    ("chart", ("metric", "analytic", "dashboard", "report", "insight", "measure", "kpi", "benchmark", "data-driven", "stats")),
    ("database", ("database", "storage", "store", "record", "ledger", "warehouse", "dataset", "indexed", "data lake", "data ")),
    ("network", ("discover", "connect", "integrat", "network", "node", "mesh", " api", "ecosystem", "sync", "interoper", "marketplace", "match")),
    ("target", ("scor", "rank", "precision", "accura", "relevance", "target", "focus", "fit", "personaliz")),
    ("globe", ("global", "world", "reach", "anywhere", "region", "geograph", "countr", "cross-border", "international", "expansion")),
    ("users", ("team", "user", "customer", "partner", "communit", "people", "founder", "member", "client", "audience", "talent", "hire", "human")),
    ("layers", ("platform", "stack", "infrastructure", "layer", "architecture", "modular", "framework", "tier", "system", "engine")),
    ("chip", ("chip", "hardware", "compute", "processor", "gpu", "device", "sensor", "iot", "edge", "silicon", "robot")),
    ("heart", ("health", "patient", " care", "medical", "clinic", "wellness", "diagnos", "therap", "vaccine", "treatment")),
    ("truck", ("logistics", "deliver", "supply", "ship", "fleet", "transport", "fulfil", "last-mile", "route", "drone", "warehouse")),
    ("clock", ("continuous", "24/7", "247", "uptime", "always-on", "downtime", "schedule", "time", "hours", "minute")),
    ("cycle", ("recurring", "loop", "cycle", "iterate", "feedback", "subscription", "retention", "repeat", "renew")),
    ("flag", ("roadmap", "milestone", "launch", "phase", "quarter", "q1", "q2", "q3", "q4", "plan", "goal", "vision")),
]


def _icon_name_for(text: str, used: Optional[set] = None) -> str:
    """Score every concept by keyword hits; pick the best-fitting icon.
    `used` lets the caller nudge toward variety when scores tie at zero."""
    t = " " + str(text or "").lower() + " "
    best, best_score = "", 0
    for name, kws in _ICON_KW:
        score = sum(1 for k in kws if k in t)
        if score > best_score:
            best, best_score = name, score
    if best_score == 0:
        # no semantic hit — rotate through neutral-but-premium icons for variety
        pool = ("ai", "layers", "target", "network", "chart")
        idx = (len(used) if used is not None else abs(hash(t))) % len(pool)
        best = pool[idx]
    if used is not None:
        used.add(best)
    return best


def _icon_svg(text: str, used: Optional[set] = None) -> str:
    """Render a 2026 duotone icon: soft filled silhouette + crisp overlay."""
    fill, line = _ICONS.get(_icon_name_for(text, used), _ICONS["ai"])
    return (
        '<svg class="bicon" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">'
        f'<g class="ic-fill" fill="currentColor" stroke="none">{fill}</g>'
        f'<g class="ic-line" fill="none" stroke="currentColor" stroke-width="1.6" '
        f'stroke-linecap="round" stroke-linejoin="round">{line}</g>'
        '</svg>'
    )


def _as_dict_list(v: Any) -> list:
    """Coerce a value to a list of dicts (drop anything else). Guards renderers
    that iterate list-of-dict fields against malformed LLM output (string, dict,
    None, mixed) so a wrong type degrades gracefully instead of crashing."""
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _clip(s: Any, n: int) -> str:
    """Word-boundary truncate with ellipsis — a safety net so pathological
    over-long copy degrades gracefully instead of clipping off the slide."""
    s = str(s or "")
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0]
    return (cut or s[:n]).rstrip(" ,.;:-") + "…"


def _num(v: Any, default: float = 0.0) -> float:
    """Coerce a possibly-string metric ('$3.1', '22,000', '48%') to float."""
    try:
        return float(str(v).replace("$", "").replace(",", "").replace("%", "").strip())
    except (ValueError, TypeError):
        return default


def _is_metric(v: Any) -> bool:
    """True if a value reads as a real metric (short, digit-bearing) rather than
    a phrase the writer slipped into a stat slot (e.g. 'From 140 clinics')."""
    s = str(v or "").strip()
    return 0 < len(s) <= 12 and any(c.isdigit() for c in s)


def _head_style(text: Any, tier: str) -> str:
    """Length-aware headline sizing so titles never clip or dominate the slide.
    Returns an inline style (font-size clamp + line-height). px caps apply at
    1920w and scale down via vw on narrower viewports. Deterministic + testable
    by the layout QA, so the 'giant headline clipping off the top' class of bug
    cannot recur regardless of how long the LLM's headline is."""
    n = len(str(text or "").strip())
    if tier == "mega":
        cap = (104 if n <= 14 else 88 if n <= 24 else 74 if n <= 38
               else 62 if n <= 54 else 52 if n <= 72 else 44)
        lh = 1.03 if n <= 38 else 1.06
        floor = 36
    elif tier == "h1":
        cap = 64 if n <= 26 else 52 if n <= 44 else 44 if n <= 66 else 38
        lh, floor = 1.08, 30
    else:  # h2
        cap = 50 if n <= 30 else 44 if n <= 52 else 37 if n <= 74 else 32
        lh, floor = 1.14, 27
    vw = round(cap / 19.2, 2)
    return f"font-size:clamp({floor}px,{vw}vw,{cap}px);line-height:{lh}"


def _bullets_html(bullets: list, delay0: float = 0.2) -> str:
    out = []
    for i, b in enumerate(bullets or []):
        if isinstance(b, dict):
            label = _esc(b.get("label") or b.get("text") or b.get("title") or "")
            detail = _esc(b.get("detail") or b.get("desc") or b.get("description") or "")
        else:
            label, detail = _esc(str(b)), ""
        if not label and not detail:
            continue
        txt = f'<span class="bx">{label}</span>'
        if detail:
            txt += f'<span class="bd">{detail}</span>'
        out.append(
            f'<div class="bul anim" style="animation-delay:{delay0 + i*0.08:.2f}s">'
            f'<span class="bmk"></span><span class="btext">{txt}</span></div>'
        )
    return f'<div class="bullets">{"".join(out)}</div>' if out else ""


def _normalize_slide(s: dict) -> dict:
    """Adapt a canonical pipeline slide (stat_blocks/chart/comparison/team_members/
    timeline) into the renderer's schema (stats/chart_data/members/milestones/...).
    Backward-compatible: keys already in the renderer schema are kept as-is.
    """
    # The live pipeline (slide_compiler.compile_slides) returns a heavyweight
    # frontend-kit contract whose only top-level content key is `intent`; the
    # real copy lives under `source_slide`. Lift it so the renderer sees the
    # actual headline/bullets/stats/chart instead of empty fields. Hand-built
    # fixtures have no `source_slide`, so they pass through unchanged.
    src = s.get("source_slide")
    if isinstance(src, dict) and (src.get("headline") or src.get("bullets")
                                  or src.get("stat_blocks") or src.get("body")
                                  or src.get("chart") or src.get("team_members")):
        merged = dict(src)
        merged.setdefault("intent", s.get("intent") or "")
        # carry through a couple of useful top-level hints
        for k in ("background_color", "background_gradient", "layout_params"):
            if s.get(k) and not merged.get(k):
                merged[k] = s[k]
        s = merged
    out = dict(s)

    # ── stats / stat / metrics ───────────────────────────────────────────────
    # Writer emits stat_blocks as [{primary_stat,primary_label,secondary_stat,
    # secondary_label}] — ONE block can carry two stats. Older fixtures use
    # [{value,label}]. Flatten both shapes into a single stats list.
    sb = list(s.get("stat_blocks") or [])
    single = s.get("stat_block")
    if isinstance(single, dict):
        sb.append(single)
    flat_stats: list[dict] = []
    for b in sb:
        if not isinstance(b, dict):
            continue
        if b.get("value") is not None or b.get("label"):
            flat_stats.append({"value": b.get("value"), "label": b.get("label")})
            continue
        if b.get("primary_stat") is not None or b.get("primary_label"):
            flat_stats.append({"value": b.get("primary_stat"), "label": b.get("primary_label")})
        if b.get("secondary_stat") is not None or b.get("secondary_label"):
            flat_stats.append({"value": b.get("secondary_stat"), "label": b.get("secondary_label")})
    flat_stats = [st for st in flat_stats if str(st.get("value") or "").strip()]
    if flat_stats and not out.get("stats"):
        out["stats"] = flat_stats
    if flat_stats and not out.get("stat"):
        out["stat"] = flat_stats[0]
    if flat_stats and not out.get("metrics"):
        out["metrics"] = flat_stats

    # ── chart_data ────────────────────────────────────────────────────────────
    ch = s.get("chart") or {}
    if isinstance(ch, dict) and ch.get("data") and not out.get("chart_data"):
        out["chart_data"] = [{"year": d.get("label"), "value": _num(d.get("value", 0))}
                             for d in ch["data"] if isinstance(d, dict)]

    # ── members (team) ──────────────────────────────────────────────────────
    tm = s.get("team_members") or []
    if tm and not out.get("members"):
        out["members"] = [{"name": m.get("name"), "role": m.get("role"),
                           "bio": m.get("bio") or m.get("credential") or m.get("detail") or ""}
                          for m in tm if isinstance(m, dict)]

    # ── milestones (roadmap) — pipeline timeline is {events:[{date,title,
    #    description}]}; fixtures use a bare list. ───────────────────────────
    tl = s.get("timeline")
    events = tl.get("events") if isinstance(tl, dict) else (tl if isinstance(tl, list) else None)
    if events and not out.get("milestones"):
        out["milestones"] = [
            {"year": t.get("date") or t.get("year") or t.get("label") or "",
             "event": t.get("title") or t.get("event") or t.get("label") or t.get("detail") or ""}
            for t in events if isinstance(t, dict)
        ]

    # ── comparison — pipeline emits {columns:[{name,highlight}], rows:[{feature,
    #    values:[...]}]}; fixtures may use columns:[{title,items:[...]}] or an
    #    already-normalized list. ───────────────────────────────────────────
    cmp = s.get("comparison")
    if isinstance(cmp, dict) and not isinstance(out.get("comparison"), list):
        cols = cmp.get("columns") or []
        rows = cmp.get("rows")
        if cols and isinstance(rows, list):  # pipeline feature/values shape
            us_idx = next((i for i, c in enumerate(cols)
                           if isinstance(c, dict) and c.get("highlight")), 0)
            them_idx = next((i for i in range(len(cols)) if i != us_idx), None)
            comp = []
            for r in rows:
                if not isinstance(r, dict):
                    continue
                vals = r.get("values") or []
                feat = _bul_text(r.get("feature") or "")
                us_v = str(vals[us_idx]) if us_idx < len(vals) else ""
                them_v = str(vals[them_idx]) if them_idx is not None and them_idx < len(vals) else ""
                comp.append({"us": (f"{feat}: {us_v}" if feat and us_v else (feat or us_v)),
                             "them": them_v or feat})
            if comp:
                out["comparison"] = comp
                if us_idx < len(cols):
                    out.setdefault("us_label", cols[us_idx].get("name") or cols[us_idx].get("title") or "Us")
                if them_idx is not None and them_idx < len(cols):
                    out.setdefault("them_label", cols[them_idx].get("name") or cols[them_idx].get("title") or "Alternatives")
        elif len(cols) >= 2 and (cols[0].get("items") or cols[1].get("items")):  # fixture items shape
            us_items = [_bul_text(x) for x in (cols[0].get("items") or [])]
            them_items = [_bul_text(x) for x in (cols[1].get("items") or [])]
            n = max(len(us_items), len(them_items))
            out["comparison"] = [
                {"us": us_items[i] if i < len(us_items) else "",
                 "them": them_items[i] if i < len(them_items) else ""}
                for i in range(n)
            ]
            out.setdefault("us_label", cols[0].get("title") or cols[0].get("name") or "Us")
            out.setdefault("them_label", cols[1].get("title") or cols[1].get("name") or "Alternatives")

    # ── Final type-safety pass ───────────────────────────────────────────────
    # Renderers iterate these as list-of-dict; a malformed LLM value (string,
    # dict, None, mixed) must degrade to empty, never reach a .get() on a char.
    for k in ("stats", "metrics", "members", "milestones", "comparison", "pricing",
              "steps", "use_of_funds", "funds", "before_after", "chart_data"):
        if k in out:
            out[k] = _as_dict_list(out[k])
    if "stat" in out and not isinstance(out["stat"], dict):
        out["stat"] = {}

    # ── Overflow safety net ──────────────────────────────────────────────────
    # Realistic writer output is bounded; this only triggers on pathological copy
    # so a verbose/broken generation truncates gracefully instead of clipping the
    # slide. Caps on counts keep grids/timelines from overrunning the canvas.
    _CAPS = {"stats": 6, "metrics": 6, "members": 6, "milestones": 6, "comparison": 8,
             "pricing": 4, "steps": 6, "use_of_funds": 8, "funds": 8, "before_after": 8,
             "chart_data": 16}
    for k, cap in _CAPS.items():
        if isinstance(out.get(k), list) and len(out[k]) > cap:
            out[k] = out[k][:cap]
    out["headline"] = _clip(out.get("headline"), 160)
    if out.get("subheadline"):
        out["subheadline"] = _clip(out.get("subheadline"), 240)
    if out.get("tagline"):
        out["tagline"] = _clip(out.get("tagline"), 140)
    if out.get("body"):
        out["body"] = _clip(out.get("body"), 480)

    # bullets: list of str|dict only; a stray string field must not char-split.
    b = out.get("bullets")
    if isinstance(b, list):
        clean = []
        for x in b[:5]:
            if isinstance(x, dict):
                x = dict(x)
                if x.get("label"):
                    x["label"] = _clip(x["label"], 100)
                for dk in ("detail", "desc", "description"):
                    if x.get(dk):
                        x[dk] = _clip(x[dk], 150)
                clean.append(x)
            elif isinstance(x, str) and x.strip():
                clean.append(_clip(x, 170))
        out["bullets"] = clean
    elif b is not None:
        out["bullets"] = []

    return out


def _r_problem(s: dict, palette: ShaderPalette, cfg) -> str:
    stat = s.get("stat") or {}
    stat_html = ""
    if stat:
        stat_html = (
            '<div class="statcard anim-pop" style="animation-delay:.18s">'
            f'<div class="statbig">{_esc(stat.get("value"))}</div>'
            f'<div class="statlbl">{_esc(stat.get("label"))}</div></div>'
        )
    bullets = _bullets_html(s.get("bullets"), 0.28)
    head = f'<h2 class="h1 anim" style="{_head_style(s.get("headline"), "h1")}">{_esc(s.get("headline"))}</h2>'
    if stat_html and bullets:
        body = f'<div class="psplit"><div>{bullets}</div>{stat_html}</div>'
    elif stat_html:
        body = f'<div class="statwrap">{stat_html}</div>'
    else:
        body = bullets
    return head + body


def _r_solution(s: dict, palette: ShaderPalette, cfg) -> str:
    sub = _esc(s.get("subheadline") or "")
    bullets = _bullets_html(s.get("bullets"), 0.22)
    head = (
        f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'
        + (f'<p class="sub anim" style="animation-delay:.12s">{sub}</p>' if sub else "")
    )
    return head + bullets


def _r_how(s: dict, palette: ShaderPalette, cfg) -> str:
    steps = s.get("steps") or []
    head = f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'
    if not steps:
        # pipeline rarely emits structured steps — fall back to bullets, then sub
        if s.get("bullets"):
            return head + _bullets_html(s.get("bullets"), 0.18)
        sub = _esc(s.get("subheadline") or s.get("body") or "")
        return head + (f'<p class="sub anim" style="animation-delay:.12s">{sub}</p>' if sub else "")
    cells = []
    for i, st in enumerate(steps):
        cells.append(
            f'<div class="step anim" style="animation-delay:{0.16 + i*0.1:.2f}s">'
            f'<div class="sn">0{i+1}</div>'
            f'<div class="st">{_esc(st.get("title"))}</div>'
            f'<div class="sd">{_esc(st.get("desc"))}</div></div>'
        )
    return head + f'<div class="steps">{"".join(cells)}</div>'


def _looks_like_funnel(data: list) -> bool:
    """Market data shaped like TAM/SAM/SOM (named segments, descending values)
    is a funnel, NOT a time series. Time-series (4-digit years) stays a growth
    curve. Used to pick the data-appropriate chart for the market slide."""
    vals = [_num(d.get("value", 0)) for d in data if isinstance(d, dict)]
    if len(vals) < 3:
        return False
    labels = [str((d.get("year") or d.get("label") or "")).lower()
              for d in data if isinstance(d, dict)]
    seg_kw = any(k in l for l in labels for k in ("tam", "sam", "som", "segment", "addressable", "market"))
    years = sum(1 for d in data if isinstance(d, dict)
                and str(d.get("year") or "").strip().isdigit()
                and len(str(d.get("year")).strip()) == 4)
    descending = all(vals[i] >= vals[i + 1] for i in range(len(vals) - 1)) and vals[0] > 0
    return seg_kw or (descending and years == 0)


def _r_market(s: dict, palette: ShaderPalette, cfg) -> str:
    data = s.get("chart_data") or []
    head = f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'
    tam = _esc(s.get("tam") or "")
    tam_lbl = _esc(s.get("tam_label") or "")
    # graceful: no chart AND no TAM stat — render as a centered statement with
    # whatever supporting copy exists (never an empty vizbox).
    if not data and not tam:
        sub = _esc(s.get("subheadline") or s.get("body") or "")
        bullets = _bullets_html(s.get("bullets"), 0.2)
        body = (f'<p class="sub anim" style="animation-delay:.12s">{sub}</p>' if sub else "")
        if bullets:
            body += bullets
        return head + body
    viz = ""
    if data:
        # Pick the chart by DATA SHAPE: TAM/SAM/SOM segments → funnel;
        # time-series → annotated growth curve (existing default).
        if _looks_like_funnel(data):
            fdata = [{"label": _esc(d.get("year") or d.get("label")),
                      "value": _num(d.get("value", 0)),
                      "display": _esc(d.get("display")) or f'${d.get("value")}B'} for d in data]
            viz = _viz.funnel_chart(fdata, _viz_config(palette, 560, 320))
        else:
            pts = [{"label": _esc(d.get("year") or d.get("label")), "value": _num(d.get("value", 0)),
                    "display": _esc(d.get("display")) or f'${d.get("value")}B'} for d in data]
            viz = _viz.annotated_growth_curve(pts, _viz_config(palette, 560, 300))
    box = (
        '<div class="bigbox anim-pop" style="animation-delay:.3s">'
        f'<div class="bv">{tam}</div><div class="bl">{tam_lbl}</div></div>'
    ) if tam else ""
    vizdiv = f'<div class="vizbox anim" style="animation-delay:.18s">{viz}</div>' if viz else ""
    variant = _SYS.get("market", "chart_left")
    if variant == "stacked":
        band = (
            f'<div class="tam-band anim-pop" style="animation-delay:.3s"><span class="tb-v">{tam}</span>'
            f'<span class="tb-l">{tam_lbl}</span></div>'
        ) if tam else ""
        return head + f'<div class="market-stack">{vizdiv}{band}</div>'
    if variant == "chart_right":
        return head + f'<div class="split wide rev">{box}{vizdiv}</div>'
    return head + f'<div class="split wide">{vizdiv}{box}</div>'


def _r_business(s: dict, palette: ShaderPalette, cfg) -> str:
    """Business model led by the payback/LTV curve (the investor hero), with
    supporting unit-economics in glass KPI cards and pricing tiers."""
    import re
    metrics = [m for m in (s.get("metrics") or []) if isinstance(m, dict)]
    pricing = [p for p in (s.get("pricing") or []) if isinstance(p, dict)]
    head = f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'

    if not metrics and not pricing:
        sub = _esc(s.get("subheadline") or "")
        return head + (f'<p class="sub anim" style="animation-delay:.12s">{sub}</p>' if sub else "") + _bullets_html(s.get("bullets"), 0.2)

    def _lead_num(t):
        m = re.search(r"[-+]?\d*\.?\d+", str(t))
        return float(m.group()) if m else None

    acc = palette.accent
    try:
        acc_b = _cs.lighten(acc, 0.14)
    except Exception:
        acc_b = acc
    tmut = palette.text_muted or "rgba(255,255,255,.42)"

    # Parse the two numbers the curve needs: payback months + LTV:CAC ratio.
    payback = None
    ratio = None
    for m in metrics:
        lab = str(m.get("label") or "").lower()
        val = str(m.get("value") or "")
        if "payback" in lab and payback is None:
            payback = _lead_num(val) or _lead_num(lab)
        if ratio is None and (("ltv" in lab and "cac" in lab) or "\u00d7" in val
                              or val.strip().lower().endswith("x")):
            ratio = _lead_num(val)

    curve_html = ""
    if ratio or payback:
        vcfg = _viz_config(palette, 1100, 300)
        svg = _viz.payback_curve(
            vcfg,
            payback_months=payback or 4,
            ltv_cac=ratio or 3.0,
            ltv_display=(f"{ratio:.1f}\u00d7" if ratio else ""),
        )
        curve_html = f'<div class="vizbox anim" style="max-width:1000px;margin:var(--sp-large,24px) auto 4px">{svg}</div>'

    # Glass KPI cards — the supporting metrics
    kcards = ""
    for i, m in enumerate(metrics):
        kcards += (
            f'<div class="anim" style="flex:1;min-width:120px;background:linear-gradient(160deg,rgba(255,255,255,.07),rgba(255,255,255,.02));'
            f'border:1px solid rgba(255,255,255,.09);border-radius:14px;padding:16px 18px;backdrop-filter:blur(6px);animation-delay:{0.3 + i*0.07:.2f}s">'
            f'<div style="font-weight:700;font-size:24px;color:#fff">{_esc(m.get("value"))}</div>'
            f'<div style="font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:{tmut};margin-top:6px">{_esc(m.get("label"))}</div></div>'
        )
    kstrip = f'<div style="display:flex;gap:12px;flex-wrap:wrap;justify-content:center;max-width:1000px;margin:0 auto">{kcards}</div>' if kcards else ""

    # Pricing tiers — highlight the anchor (middle of three, else the first)
    pcards = ""
    n = len(pricing)
    for i, p in enumerate(pricing):
        feat = (i == 1) if n == 3 else (i == 0)
        border = (f'border:1.5px solid {acc};box-shadow:0 0 24px -8px {acc};' if feat
                  else 'border:1px solid rgba(255,255,255,.1);')
        badge = (f'<div style="font-size:9px;letter-spacing:.14em;text-transform:uppercase;color:{acc_b};margin-bottom:8px">Most popular</div>') if feat else ''
        pcards += (
            f'<div class="anim-pop" style="flex:1;min-width:130px;border-radius:16px;padding:18px 20px;{border}'
            f'background:linear-gradient(160deg,rgba(255,255,255,.05),rgba(255,255,255,.01));animation-delay:{0.4 + i*0.08:.2f}s">'
            f'{badge}<div style="font-weight:800;font-size:24px;color:{acc_b if feat else "#fff"}">{_esc(p.get("price"))}</div>'
            f'<div style="font-size:12px;color:{tmut};margin-top:6px">{_esc(p.get("tier"))}</div></div>'
        )
    pstrip = ""
    if pcards:
        pstrip = (
            f'<div style="font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:{tmut};margin:22px 0 12px;text-align:center">How we make money</div>'
            f'<div style="display:flex;gap:14px;justify-content:center;max-width:760px;margin:0 auto">{pcards}</div>'
        )

    return head + curve_html + kstrip + pstrip


def _r_competition(s: dict, palette: ShaderPalette, cfg) -> str:
    """Honest capability matrix — wins the rows that decide the deal, concedes
    the ones it should. Dots use a second channel (shape) beyond color, so the
    read survives colorblindness; the 'us' column glows as the hero."""
    rows = s.get("comparison") or []
    us_name = _esc(s.get("us_label") or s.get("company") or "Us")
    them_name = _esc(s.get("them_label") or "Legacy")
    head = f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'

    # Normalise heterogeneous row shapes into {crit, us, them, concede}
    norm = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        crit = (r.get("feature") or r.get("dimension") or r.get("criterion")
                or r.get("label") or "")
        us_txt = r.get("us") if r.get("us") is not None else r.get("us_value")
        them_txt = r.get("them") if r.get("them") is not None else r.get("them_value")
        winner = str(r.get("winner") or "").lower()
        concede = bool(r.get("concede")) or winner in ("them", "competitor")
        if not crit:
            # No separate criterion column: the 'us' text is the differentiator line
            crit = us_txt or ""
            us_txt = None
        norm.append({
            "crit": _esc(crit), "us": _esc(us_txt) if us_txt else "",
            "them": _esc(them_txt) if them_txt else "", "concede": concede,
        })

    if not norm:
        sub = _esc(s.get("subheadline") or "")
        return head + (f'<p class="sub anim" style="animation-delay:.12s">{sub}</p>' if sub else "") + _bullets_html(s.get("bullets"), 0.2)

    acc = palette.accent
    try:
        acc_b = _cs.lighten(acc, 0.14)
    except Exception:
        acc_b = acc
    tmut = palette.text_muted or "rgba(255,255,255,.42)"

    # Build the capability matrix: us is the hero column, one competitor column.
    columns = [{"name": us_name, "hero": True}, {"name": them_name}]
    matrix_rows = []
    any_concede = False
    for i, r in enumerate(norm):
        concede = r["concede"]
        if concede:
            any_concede = True
        decisive = (i < 2 and not concede)
        us_state = 1 if concede else 2          # partial when we concede
        them_state = 2 if concede else 0        # they win the conceded row
        matrix_rows.append({"label": r["crit"], "decisive": decisive,
                            "values": [us_state, them_state]})

    vcfg = _viz_config(palette, 1100, 300)
    svg = _viz.capability_matrix(vcfg, columns, matrix_rows)
    viz = f'<div class="vizbox anim" style="max-width:1000px;margin:var(--sp-large,24px) auto 0">{svg}</div>'

    note = ""
    if any_concede:
        note = (f'<div style="margin-top:6px;text-align:center;font-size:11px;color:{tmut}">'
                f'We don&#39;t claim to win every box &mdash; only the ones that decide the deal.</div>')

    return head + viz + note


def _r_team(s: dict, palette: ShaderPalette, cfg) -> str:
    members = s.get("members") or []
    cells = []
    for i, m in enumerate(members):
        cells.append(
            f'<div class="member anim" style="animation-delay:{0.14 + i*0.1:.2f}s">'
            f'<div class="mn">{_esc(m.get("name"))}</div>'
            f'<div class="mr">{_esc(m.get("role"))}</div>'
            f'<div class="mb">{_esc(m.get("bio"))}</div></div>'
        )
    return (
        f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'
        + f'<div class="team">{"".join(cells)}</div>'
    )


def _r_roadmap(s: dict, palette: ShaderPalette, cfg) -> str:
    miles = s.get("milestones") or []
    n = len(miles)
    cur = s.get("current_index", (n // 2) if n else 0)
    nodes = []
    for i, m in enumerate(miles):
        dim = "" if i == cur else " dim"
        nodes.append(
            f'<div class="node{dim} anim" style="animation-delay:{0.16 + i*0.09:.2f}s">'
            f'<div class="dot"></div>'
            f'<div class="ny">{_esc(m.get("year"))}</div>'
            f'<div class="ne">{_esc(m.get("event"))}</div></div>'
        )
    return (
        f'<h2 class="h2 anim">{_esc(s.get("headline"))}</h2>'
        + f'<div class="tl">{"".join(nodes)}</div>'
    )


def _r_financials(s: dict, palette: ShaderPalette, cfg) -> str:
    ba = s.get("before_after") or []
    head = f'<h2 class="h2 anim" style="text-align:center">{_esc(s.get("headline"))}</h2>'
    if ba:
        rows = []
        for d in ba:
            unit = d.get("unit", "")
            rows.append({
                "label": _esc(d.get("label")),
                "before": _num(d.get("before", 0)),
                "after": _num(d.get("after", 0)),
                "display_before": f'{d.get("before")}{unit}',
                "display_after": f'{d.get("after")}{unit}',
            })
        viz = _viz.slope_chart(rows, _viz_config(palette, 560, 280))
        return head + f'<div class="vizbox anim" style="animation-delay:.2s;max-width:880px;margin:var(--sp-xl) auto 0">{viz}</div>'
    # chart series (writer often emits a growth/impact chart here)
    cd = s.get("chart_data") or []
    if cd:
        pts = [{"label": _esc(d.get("year")), "value": _num(d.get("value", 0)),
                "display": str(d.get("year") or "")} for d in cd]
        viz = _viz.annotated_growth_curve(pts, _viz_config(palette, 620, 300))
        return head + f'<div class="vizbox anim" style="animation-delay:.2s;max-width:900px;margin:var(--sp-xl) auto 0">{viz}</div>'
    # graceful: stat cards, else bullets
    stats = s.get("stats") or []
    if stats:
        cards = "".join(
            f'<div class="card anim-pop" style="animation-delay:{0.14 + i*0.1:.2f}s">'
            f'<div class="cv">{_esc(st.get("value"))}</div>'
            f'<div class="cl">{_esc(st.get("label"))}</div></div>'
            for i, st in enumerate(stats[:3])
        )
        return head + f'<div class="grid3">{cards}</div>'
    return head + _bullets_html(s.get("bullets"), 0.2)


def _cube_grid(funds: list, palette: ShaderPalette, size: int = 340) -> str:
    """A 10x10 waffle of cubes (fills bottom-up) — one shape, no built-in legend."""
    colors = [palette.accent, palette.accent_muted, "rgba(255,255,255,.30)", "rgba(255,255,255,.15)"]
    assigned: list[str] = []
    for i, f in enumerate(funds):
        try:
            v = int(str(f.get("pct", "0")).replace("%", "").strip())
        except ValueError:
            v = 0
        assigned.extend([colors[i % len(colors)]] * v)
    assigned = assigned[:100]
    while len(assigned) < 100:
        assigned.append("rgba(255,255,255,.07)")
    gap = 6
    cell = (size - 9 * gap) / 10
    rects = []
    for i in range(100):
        row = 9 - (i // 10)   # fill bottom-up for a "rising" feel
        col = i % 10
        x = col * (cell + gap)
        y = row * (cell + gap)
        rects.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="3" '
            f'fill="{assigned[i]}" opacity="0">'
            f'<animate attributeName="opacity" to="1" dur="0.25s" begin="{i*0.012:.2f}s" fill="freeze"/></rect>'
        )
    return (
        f'<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" '
        f'style="max-width:100%;height:auto" xmlns="http://www.w3.org/2000/svg">{"".join(rects)}</svg>'
    )


def _r_ask(s: dict, palette: ShaderPalette, cfg) -> str:
    funds = s.get("use_of_funds") or []
    sub = _esc(s.get("subheadline") or "")
    cubes = _cube_grid(funds, palette) if funds else ""
    legend = "".join(
        f'<div class="fund"><span class="fp">{_esc(f.get("pct"))}</span>'
        f'<span class="fu">{_esc(f.get("use"))}</span></div>'
        for f in funds
    )
    variant = _SYS.get("ask", "center")
    mega = f'<h1 class="h-mega accent anim-pop" style="{_head_style(s.get("headline"), "mega")}">{_esc(s.get("headline"))}</h1>'

    if not funds:
        # graceful: mega + sub + any bullets (use-of-funds often arrives as bullets).
        # Lay bullets in two columns so the hero stays vertically balanced.
        bl = s.get("bullets") or []
        if len(bl) > 2:
            mid = (len(bl) + 1) // 2
            cols = (f'<div class="ask-cols">{_bullets_html(bl[:mid], 0.22)}'
                    f'{_bullets_html(bl[mid:], 0.30)}</div>')
        elif bl:
            cols = f'<div style="max-width:680px;margin:var(--sp-large) auto 0">{_bullets_html(bl, 0.22)}</div>'
        else:
            cols = ""
        return (
            f'<h1 class="h-mega accent anim-pop" style="text-align:center;{_head_style(s.get("headline"), "mega")}">{_esc(s.get("headline"))}</h1>'
            + (f'<p class="sub anim" style="animation-delay:.15s;text-align:center;margin-left:auto;margin-right:auto">{sub}</p>' if sub else "")
            + cols
        )

    if variant == "split" and funds:
        left = (
            f'<div class="ask-left">{mega}'
            + (f'<p class="sub anim" style="animation-delay:.15s">{sub}</p>' if sub else "")
            + '</div>'
        )
        right = f'<div class="funds anim" style="animation-delay:.3s"><div>{cubes}</div><div class="legend">{legend}</div></div>'
        return f'<div class="ask-split">{left}{right}</div>'

    if variant == "left":
        funds_row = (
            f'<div class="funds-row anim" style="animation-delay:.3s">{legend}</div>'
        ) if funds else ""
        return (
            f'<div class="ask-anchor">{mega}'
            + (f'<p class="sub anim" style="animation-delay:.15s">{sub}</p>' if sub else "")
            + funds_row + '</div>'
        )

    # center (default)
    funds_html = (
        f'<div class="funds anim" style="animation-delay:.3s">'
        f'<div>{cubes}</div><div class="legend">{legend}</div></div>'
    ) if funds else ""
    return (
        f'<h1 class="h-mega accent anim-pop" style="text-align:center;{_head_style(s.get("headline"), "mega")}">{_esc(s.get("headline"))}</h1>'
        + (f'<p class="sub anim" style="animation-delay:.15s;text-align:center;margin-left:auto;margin-right:auto">{sub}</p>' if sub else "")
        + funds_html
    )


def _r_closing(s: dict, palette: ShaderPalette, cfg) -> str:
    sub = _esc(s.get("subheadline") or s.get("tagline") or "Let's talk.")
    contact = _esc(s.get("contact") or "")
    return (
        f'<h1 class="h-mega anim" style="text-align:center;{_head_style(s.get("headline"), "mega")}">{_esc(s.get("headline"))}</h1>'
        + f'<p class="sub anim" style="animation-delay:.15s;text-align:center;margin-left:auto;margin-right:auto">{sub}</p>'
        + (f'<p class="tag anim" style="animation-delay:.28s;text-align:center">{contact}</p>' if contact else "")
    )


_RENDERERS = {
    "title": _r_title, "problem": _r_problem, "solution": _r_solution,
    "how_it_works": _r_how, "market": _r_market, "traction": _r_traction,
    "business_model": _r_business, "competition": _r_competition, "team": _r_team,
    "roadmap": _r_roadmap, "financials": _r_financials, "ask": _r_ask, "closing": _r_closing,
}


# ═══════════════════════════════════════════════════════════════════
# MAIN ENTRY POINT
# ═══════════════════════════════════════════════════════════════════

# In-place live-edit runtime (editor embeds only): lets the editor patch a
# field's text via postMessage WITHOUT a full re-render — smooth typing.
_EDIT_RUNTIME = (
    '<script>window.addEventListener("message",function(e){var d=e.data||{};'
    'if(d&&d.type==="barise-edit"){var ns=document.querySelectorAll('
    '\'[data-edit="\'+d.field+\'"]\');for(var i=0;i<ns.length;i++){'
    'ns[i].textContent=(d.value==null?"":String(d.value));}}});</script>'
)


def _tag_editable(inner: str) -> str:
    """Tag the first headline + subheadline with ``data-edit`` so the live
    editor can patch their text in-place (postMessage). Harmless in export."""
    import re as _re
    try:
        inner = _re.sub(r'<(h1|h2)\b', r'<\1 data-edit="headline"', inner, count=1)
        inner = _re.sub(r'<p class="sub\b', '<p data-edit="subheadline" class="sub', inner, count=1)
    except Exception:  # noqa: BLE001
        pass
    return inner


def render_premium_deck(
    slides: list[dict[str, Any]],
    company_name: str = "",
    industry: str = "",
    description: str = "",
    palette_name: str = "",
    shader_type: str = "",
    only_index: Optional[int] = None,
    per_slide: bool = False,
) -> "str | list[str]":
    """Render a complete premium HTML deck from structured slide data.

    Each slide dict carries: ``intent`` plus type-specific fields (headline,
    subheadline, tagline, bullets, stat, stats, steps, chart_data, tam, metrics,
    pricing, comparison, members, milestones, before_after, use_of_funds, ...).
    Missing fields degrade gracefully — a slide never crashes the render.

    ``only_index`` (editor unification): when set, the palette, fonts, design
    system and per-deck variety seed are still derived from the WHOLE deck (so
    nothing drifts), the full render loop runs to keep per-slide background
    variety deterministic, but the returned document contains ONLY that one
    slide — statically shown (no nav, no JS) at full size. This is what the live
    editor embeds per slide, so the editor preview is byte-identical to the same
    slide in the exported PDF/PPTX.
    """
    if not slides:
        raise ValueError("render_premium_deck requires at least one slide")

    # 1. Palette (one for the whole deck → consistency)
    palette = select_palette(
        company_name=company_name,
        headline=str(slides[0].get("headline") or ""),
        description=description,
        industry=industry,
        palette_name=palette_name,
    )

    # 2. Topic-aware font pairing (no more always-Inter), lab-aligned and
    #    investor-grade. Single source of truth in _DIRECTION_FONTS.
    direction = _visual_direction_for(palette)
    head_font, body_font, head_weight = _fonts_for_direction(direction)

    # 2b. Per-deck design system (structural identity, seeded deterministically)
    global _SYS
    _SYS = _pick_system(company_name, industry)
    sys_card = _SYS["card"]

    cfg = _viz_config(palette)
    n = len(slides)
    sections: list[str] = []

    # One light signature for the whole deck — consistent 'sun', unique per deck.
    light_sig = _deck_light_signature(company_name, slides[0] if slides else {}, palette)
    global _VARIETY_SEED
    _VARIETY_SEED = int(light_sig.get("seed", 0))

    previous_emotions: list[str] = []
    prev_pattern: Optional[str] = None
    for i, slide in enumerate(slides):
        slide = _normalize_slide(slide)
        kind = _kind_for(slide)
        intent = str(slide.get("intent") or kind)

        # Guarantee a headline — never let a slide render an empty <h1>/<h2>.
        if not str(slide.get("headline") or "").strip():
            slide["headline"] = _fallback_headline(kind, company_name, slide)

        # Emotional brief drives background feel
        try:
            brief = _emo.generate_design_brief(
                intent=intent,
                headline=str(slide.get("headline") or ""),
                subheadline=str(slide.get("subheadline") or ""),
                bullets=list(slide.get("bullets") or []),
                stat_blocks=list(slide.get("stats") or []),
                body=str(slide.get("body") or ""),
                previous_emotions=previous_emotions,
            )
            previous_emotions.append(brief.emotion.primary_emotion)
        except Exception:
            brief = None

        align = "center" if kind in _HERO_KINDS else "top"
        energy = getattr(brief.emotion, "energy", "building") if brief else "building"
        entry_cls = {"kinetic": "e-pop", "building": "e-rise",
                     "releasing": "e-fade", "still": "e-soft"}.get(energy, "e-rise")

        # ── EXECUTE the upstream plan (Design Director layout_params) ──────────
        # The renderer is an executor: it applies the per-slide composition the
        # pipeline already computed. Absent/partial plan → current behavior.
        lp = slide.get("layout_params") if isinstance(slide.get("layout_params"), dict) else {}
        # Entry motion: plan-driven, else emotional-energy default above.
        _anim = str(lp.get("entry_animation") or "").lower()
        entry_cls = {"fade-up": "e-rise", "slide-in": "e-soft",
                     "zoom": "e-pop", "fade": "e-fade"}.get(_anim, entry_cls)
        # Density: plan-driven whitespace class (sparse/dense; balanced = base).
        _dn = str(lp.get("density_level") or "").lower()
        dn_cls = {"sparse": " dn-sparse", "dense": " dn-dense"}.get(_dn, "")
        # Vertical placement: honor the same backend field the React renderer
        # reads (layout_params.vertical_position), so both renderers make the
        # SAME composition decision. Absent → current kind-based default.
        _vpos = str(lp.get("vertical_position") or "").lower()
        if _vpos == "center":
            align = "center"
        elif _vpos in ("top", "bottom"):
            align = "top"

        # Headline alignment: honor the Design Director's per-slide instruction
        # (left default preserves current behavior). Scoped CSS only touches the
        # headings + sub, so content layouts are unaffected.
        _ha = str(lp.get("headline_alignment") or "").lower()
        ha_cls = {"center": " ha-center", "right": " ha-right"}.get(_ha, "")

        # Headline measure: cap line-length from layout_params.headline_max_width_pct.
        # Emitted as a CSS var on .si; headings read var(--hmw). Absent → full width.
        _hmw = lp.get("headline_max_width_pct")
        si_style = (f' style="--hmw:{int(_hmw)}%"'
                    if isinstance(_hmw, (int, float)) and 30 <= _hmw <= 100 else "")

        scrim = _scrim_for(align)

        # Background — premium static gradient with perceptual (OKLab) color math.
        # Light source is consistent across the deck (light_sig); glow intensity
        # breathes per slide with the emotional energy. A light vignette frames it.
        bg_html, prev_pattern = _build_background(palette, kind, i, n, brief, light_sig)
        layers = bg_html + '<div class="vignette"></div>'

        # Content
        renderer = _RENDERERS.get(kind, _r_solution)
        try:
            inner = renderer(slide, palette, cfg)
        except Exception as exc:  # never let one slide kill the deck
            inner = f'<h2 class="h2">{_esc(slide.get("headline") or "")}</h2><p class="sub">[render error: {_esc(exc)}]</p>'
        # Tag headline + subheadline so the live editor can patch their text
        # in-place (postMessage) without a full re-render — smooth typing.
        inner = _tag_editable(inner)

        # Kicker (skip for title/ask/closing which handle their own)
        kicker = ""
        if kind not in ("title", "ask", "closing"):
            ktxt = slide.get("kicker") or _DEFAULT_KICKER.get(kind, "")
            if ktxt:
                kicker = f'<span class="kick">{_esc(ktxt)}</span>'

        brand = f'<div class="brand">{_esc(company_name)}</div>' if company_name else ""
        pageno = f'<div class="pageno">{i+1:02d} / {n:02d}</div>'

        sections.append(
            f'<section class="s {entry_cls}">{layers}'
            f'<div class="si {align}{dn_cls}{ha_cls}"{si_style}>{kicker}{inner}</div>'
            f'{brand}{pageno}</section>'
        )

    css = _global_css(palette, head_font, body_font, head_weight)
    font_links = _build_font_links(head_font, body_font)
    title = _esc(company_name or (slides[0].get("headline") if slides else "") or "Deck")

    head = (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{title}</title>\n{font_links}\n<style>{css}</style></head><body>"
    )

    # Single-slide mode (live editor preview). One section, shown statically via
    # the `exporting` layout (full-size, animations frozen, no nav/JS). All
    # design state above was derived from the WHOLE deck, so this is identical to
    # the same slide in the full-deck export — true WYSIWYG between editor & PDF.
    if per_slide:
        # One render pass → a standalone single-slide document per slide. Used by
        # the editor (canvas + filmstrip) so the whole deck renders ONCE, not
        # once-per-slide. Each doc is byte-identical to that slide in the export.
        return [
            head
            + f'<div id="dk" class="sys-card-{sys_card} exporting">{sec}</div>'
            + _EDIT_RUNTIME
            + "</body></html>"
            for sec in sections
        ]

    if only_index is not None and 0 <= only_index < len(sections):
        return (
            head
            + f'<div id="dk" class="sys-card-{sys_card} exporting">{sections[only_index]}</div>'
            + _EDIT_RUNTIME
            + "</body></html>"
        )

    return (
        head
        + '<div id="progress"></div>'
        + f'<div id="dk" class="sys-card-{sys_card}">{"".join(sections)}</div>'
        + '<button class="nav" id="pv" aria-label="Previous" onclick="go(cur-1)">&#8592;</button>'
        + '<button class="nav" id="nx" aria-label="Next" onclick="go(cur+1)">&#8594;</button>'
        + '<div id="dt"></div>'
        + f'<script>{_build_navigation_js(n)}</script>'
        + "</body></html>"
    )


# ═══════════════════════════════════════════════════════════════════
# LLM-prompt helper (kept for the optional LLM path) — unchanged contract
# ═══════════════════════════════════════════════════════════════════

def get_palette_context_for_llm(company_name: str = "", industry: str = "", description: str = "") -> dict:
    """Return palette info formatted for injection into an LLM design prompt."""
    palette = select_palette(company_name=company_name, headline=description, industry=industry)
    return {
        "palette_name": palette.name,
        "mood": palette.mood,
        "accent": palette.accent,
        "accent_muted": palette.accent_muted,
        "text_primary": palette.text_primary,
        "text_secondary": palette.text_secondary,
        "text_muted": palette.text_muted,
        "chart_primary": palette.chart_primary,
        "chart_secondary": palette.chart_secondary,
        "flat_dark_bg": palette.flat_dark,
        "flat_light_bg": palette.flat_light,
        "shader_type": {"organic": "nebula", "flowing": "flowing", "geometric": "prismatic", "minimal": "wash"}.get(palette.texture_style, "nebula"),
        "texture_slides": palette.texture_slides,
    }


# ═══════════════════════════════════════════════════════════════════
# COMPAT SHIMS for the LLM designer path (llm_designer.render_deck_llm).
# These were referenced by the LLM renderer; provide them here so the
# premium LLM-authored path runs. Particles are intentionally disabled.
# ═══════════════════════════════════════════════════════════════════

def _shader_from_style(style: str) -> str:
    """Map a palette texture_style → a WebGL shader name."""
    return {
        "organic": "nebula", "flowing": "flowing", "geometric": "prismatic",
        "minimal": "wash", "aurora": "aurora",
    }.get(str(style or "").lower(), "aurora")


def _build_particles_js() -> str:
    """Particles disabled (they read as floating-blob clutter)."""
    return "function _mkParticles(){}"
