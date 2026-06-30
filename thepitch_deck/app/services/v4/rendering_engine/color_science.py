"""
Color Science — perceptual color math for premium, depth-correct backgrounds.
═══════════════════════════════════════════════════════════════════════════════

This module is the MATH layer beneath the background system. It does four jobs,
each backed by color science (not taste):

  1. PERCEPTUAL BLEND (OKLab) — blend two colors without the desaturated
     "muddy middle" that sRGB/hex interpolation produces. OKLab keeps chroma up
     through the transition.                            (Ottosson 2020; W3C)

  2. TONAL ELEVATION SHADE RAMP — express depth in dark UI by stepping
     *perceived lightness* (OKLab L) evenly, not by casting shadows. This is how
     premium dark interfaces read as deep instead of flat.   (Material, dark-UI)

  3. CHROMA DAMPING ON DARK — reduce an accent's chroma as the base gets darker
     so it stops "vibrating"/looking garish against a dark background.
                                                              (designed dark mode)

  4. HARMONY GUARD — keep a base and its glow analogous (close in hue) so the
     gradient never mixes toward gray (mixing toward a complementary = neutral).

It is pure-stdlib (math only), deterministic, and side-effect free. Every
function is covered by the audit suite in `_audit_color_science.py`.

────────────────────────────────────────────────────────────────────────────
OKLab reference (Björn Ottosson, 2020): https://bottosson.github.io/posts/oklab/
Pipeline: sRGB(0-1, gamma) → linear sRGB → LMS → cbrt → OKLab.  OKLCH is the
cylindrical form (L, Chroma, Hue°).
"""

from __future__ import annotations

import math
from typing import Tuple

RGB = Tuple[float, float, float]   # 0..1 each, gamma-encoded sRGB
Oklab = Tuple[float, float, float]  # L (0..~1), a, b
Oklch = Tuple[float, float, float]  # L, C (>=0), H (degrees 0..360)


# ═══════════════════════════════════════════════════════════════════
# HEX ⇄ RGB(0..1)
# ═══════════════════════════════════════════════════════════════════

def hex_to_rgb(value: str) -> RGB:
    """'#rrggbb' / '#rgb' → (r, g, b) in 0..1. Raises ValueError on bad input."""
    s = value.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"bad hex color: {value!r}")
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0
    return (r, g, b)


def _clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def rgb_to_hex(rgb: RGB) -> str:
    """(r, g, b) in 0..1 → '#rrggbb' (clamped, rounded)."""
    r, g, b = rgb
    return "#%02x%02x%02x" % (
        int(round(_clamp01(r) * 255)),
        int(round(_clamp01(g) * 255)),
        int(round(_clamp01(b) * 255)),
    )


# ═══════════════════════════════════════════════════════════════════
# sRGB gamma ⇄ linear-light
# ═══════════════════════════════════════════════════════════════════

def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


# ═══════════════════════════════════════════════════════════════════
# linear sRGB ⇄ OKLab  (Ottosson constants)
# ═══════════════════════════════════════════════════════════════════

def rgb_to_oklab(rgb: RGB) -> Oklab:
    r, g, b = (_srgb_to_linear(rgb[0]), _srgb_to_linear(rgb[1]), _srgb_to_linear(rgb[2]))

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = _cbrt(l)
    m_ = _cbrt(m)
    s_ = _cbrt(s)

    return (
        0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
    )


def oklab_to_rgb(lab: Oklab) -> RGB:
    L, a, b = lab
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bb = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    return (
        _clamp01(_linear_to_srgb(r)),
        _clamp01(_linear_to_srgb(g)),
        _clamp01(_linear_to_srgb(bb)),
    )


def _cbrt(x: float) -> float:
    """Real cube root (handles negatives; LMS values are >=0 in practice)."""
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


# ═══════════════════════════════════════════════════════════════════
# OKLab ⇄ OKLCH
# ═══════════════════════════════════════════════════════════════════

def oklab_to_oklch(lab: Oklab) -> Oklch:
    L, a, b = lab
    C = math.hypot(a, b)
    H = math.degrees(math.atan2(b, a))
    if H < 0:
        H += 360.0
    return (L, C, H)


def oklch_to_oklab(lch: Oklch) -> Oklab:
    L, C, H = lch
    rad = math.radians(H)
    return (L, C * math.cos(rad), C * math.sin(rad))


# ── Convenience hex ⇄ oklab/oklch ──
def hex_to_oklab(value: str) -> Oklab:
    return rgb_to_oklab(hex_to_rgb(value))


def oklab_to_hex(lab: Oklab) -> str:
    return rgb_to_hex(oklab_to_rgb(lab))


def hex_to_oklch(value: str) -> Oklch:
    return oklab_to_oklch(hex_to_oklab(value))


def oklch_to_hex(lch: Oklch) -> str:
    return oklab_to_hex(oklch_to_oklab(lch))


# ═══════════════════════════════════════════════════════════════════
# JOB 1 — PERCEPTUAL BLEND (no muddy middle)
# ═══════════════════════════════════════════════════════════════════

def perceptual_mix(hex_a: str, hex_b: str, t: float) -> str:
    """Blend two hex colors at fraction t (0→a, 1→b) in OKLab space.

    Unlike sRGB hex interpolation, OKLab keeps chroma up through the midpoint,
    so the transition stays vivid instead of going gray/muddy."""
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    la = hex_to_oklab(hex_a)
    lb = hex_to_oklab(hex_b)
    return oklab_to_hex((
        la[0] + (lb[0] - la[0]) * t,
        la[1] + (lb[1] - la[1]) * t,
        la[2] + (lb[2] - la[2]) * t,
    ))


def chroma_at_mix(hex_a: str, hex_b: str, t: float, space: str = "oklab") -> float:
    """Chroma (OKLab) of the blend midpoint — used by the audit to prove OKLab
    blends stay more colorful than sRGB blends. space='srgb' mixes in sRGB."""
    if space == "srgb":
        ra, rb = hex_to_rgb(hex_a), hex_to_rgb(hex_b)
        mixed = tuple(ra[i] + (rb[i] - ra[i]) * t for i in range(3))
        _, c, _ = oklab_to_oklch(rgb_to_oklab(mixed))  # type: ignore[arg-type]
        return c
    _, c, _ = oklab_to_oklch(hex_to_oklab(perceptual_mix(hex_a, hex_b, t)))
    return c


# ═══════════════════════════════════════════════════════════════════
# JOB 2 — TONAL ELEVATION SHADE RAMP (depth via lightness)
# ═══════════════════════════════════════════════════════════════════

def shade_ramp(base_hex: str, steps: int = 3, l_step: float = 0.05) -> list[str]:
    """Return `steps` shades of base, each lighter by ~`l_step` in OKLab L.

    This is dark-UI 'tonal elevation': surfaces that read as 'closer' are
    lighter, creating depth without shadows. The hue/chroma are preserved so
    the ramp stays on-palette. Lightness is clamped to a readable ceiling."""
    L, a, b = hex_to_oklab(base_hex)
    out: list[str] = []
    for i in range(max(1, steps)):
        Li = min(0.92, L + l_step * i)
        out.append(oklab_to_hex((Li, a, b)))
    return out


def lighten(hex_color: str, dl: float) -> str:
    """Shift OKLab lightness by dl (can be negative). Hue/chroma preserved."""
    L, a, b = hex_to_oklab(hex_color)
    return oklab_to_hex((min(1.0, max(0.0, L + dl)), a, b))


# ═══════════════════════════════════════════════════════════════════
# JOB 3 — CHROMA DAMPING ON DARK (stop the vibration)
# ═══════════════════════════════════════════════════════════════════

def damp_chroma_for_dark(accent_hex: str, base_hex: str, *, max_chroma: float = 0.16) -> str:
    """Reduce the accent's chroma when it sits on a dark base, so it doesn't
    vibrate/glare. The darker the base, the harder the cap. Lightness/hue kept.

    max_chroma is the cap at full darkness; it relaxes toward the accent's own
    chroma as the base lightens."""
    L, C, H = hex_to_oklch(accent_hex)
    base_L = hex_to_oklab(base_hex)[0]
    # darkness in 0..1 (1 = pure black base)
    darkness = max(0.0, min(1.0, 1.0 - base_L))
    # cap scales from max_chroma (dark) up to a looser 0.30 (light base)
    cap = max_chroma + (0.30 - max_chroma) * (1.0 - darkness)
    if C <= cap:
        return accent_hex
    return oklch_to_hex((L, cap, H))


# ═══════════════════════════════════════════════════════════════════
# JOB 4 — HARMONY GUARD (analogous base↔glow; avoid gray-mixing)
# ═══════════════════════════════════════════════════════════════════

def hue_delta(hex_a: str, hex_b: str) -> float:
    """Smallest angular hue distance in degrees (0..180)."""
    ha = hex_to_oklch(hex_a)[2]
    hb = hex_to_oklch(hex_b)[2]
    d = abs(ha - hb) % 360.0
    return min(d, 360.0 - d)


def harmonize_glow(base_hex: str, glow_hex: str, *, max_arc: float = 45.0) -> str:
    """If glow is more than `max_arc` from base in hue, nudge its hue toward the
    base so the gradient stays analogous (prevents the gray 'dead zone' that
    appears when blending toward a complementary). Lightness/chroma preserved.

    Low-chroma colors (near-neutral) are left untouched — hue is meaningless
    there and nudging would introduce a false tint."""
    base_L, base_C, base_H = hex_to_oklch(base_hex)
    glow_L, glow_C, glow_H = hex_to_oklch(glow_hex)
    if glow_C < 0.02 or base_C < 0.02:
        return glow_hex
    d = abs(base_H - glow_H) % 360.0
    if d > 180.0:
        d = 360.0 - d
    if d <= max_arc:
        return glow_hex
    # Rotate glow hue toward base by (d - max_arc), in the shorter direction.
    diff = (glow_H - base_H + 540.0) % 360.0 - 180.0  # signed shortest, -180..180
    direction = 1.0 if diff > 0 else -1.0
    new_H = (glow_H - direction * (d - max_arc)) % 360.0
    return oklch_to_hex((glow_L, glow_C, new_H))


# ═══════════════════════════════════════════════════════════════════
# WCAG luminance / contrast (for the audit + downstream legibility checks)
# ═══════════════════════════════════════════════════════════════════

def relative_luminance(hex_color: str) -> float:
    r, g, b = hex_to_rgb(hex_color)
    rl, gl, bl = _srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b)
    return 0.2126 * rl + 0.7152 * gl + 0.0722 * bl


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


__all__ = [
    "hex_to_rgb", "rgb_to_hex",
    "rgb_to_oklab", "oklab_to_rgb",
    "oklab_to_oklch", "oklch_to_oklab",
    "hex_to_oklab", "oklab_to_hex", "hex_to_oklch", "oklch_to_hex",
    "perceptual_mix", "chroma_at_mix",
    "shade_ramp", "lighten",
    "damp_chroma_for_dark",
    "hue_delta", "harmonize_glow",
    "relative_luminance", "contrast_ratio",
]
