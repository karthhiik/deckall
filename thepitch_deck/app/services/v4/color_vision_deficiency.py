"""
Color Vision Deficiency (CVD) Simulation & Validation.

Ensures chart palettes, text colors, and visual elements are
distinguishable for users with color blindness (8% of males, 0.5% of females).

Three types supported:
  - Protanopia (no red cones — ~1% of males)
  - Deuteranopia (no green cones — ~6% of males, most common)
  - Tritanopia (no blue cones — very rare, ~0.01%)

Implementation uses the Brettel/Viénot/Mollon (1997) simulation matrices
operating in linear sRGB space. These are the same transforms used by
Chrome DevTools, Figma, and Adobe accessibility tools.

Public API:
  - simulate_cvd(hex_color, deficiency_type) → simulated hex
  - validate_palette_cvd(colors) → CVDValidationResult
  - fix_palette_cvd(colors) → list of adjusted hex colors
  - ensure_chart_palette_distinguishable(colors) → fixed list
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


# ═══════════════════════════════════════════════════════════════════
# LINEAR sRGB ↔ HEX
# ═══════════════════════════════════════════════════════════════════

def _srgb_to_linear(c: float) -> float:
    """Convert sRGB gamma-encoded value [0,1] to linear."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    """Convert linear [0,1] to sRGB gamma-encoded."""
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def _hex_to_linear_rgb(hex_color: str) -> tuple[float, float, float]:
    """Convert hex string to linear RGB [0,1] triple."""
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    r = _srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = _srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = _srgb_to_linear(int(h[4:6], 16) / 255.0)
    return r, g, b


def _linear_rgb_to_hex(r: float, g: float, b: float) -> str:
    """Convert linear RGB [0,1] to hex string."""
    def clamp(v: float) -> int:
        return max(0, min(255, int(round(_linear_to_srgb(max(0.0, min(1.0, v))) * 255))))
    return f"#{clamp(r):02x}{clamp(g):02x}{clamp(b):02x}"


# ═══════════════════════════════════════════════════════════════════
# CVD SIMULATION MATRICES (Brettel/Viénot/Mollon 1997)
# ═══════════════════════════════════════════════════════════════════
# These 3x3 matrices transform linear sRGB to the perceived color
# for each deficiency type. Source: WebAIM, Figma accessibility docs.

# Protanopia (no L-cones, cannot see red)
_PROTAN_MATRIX = [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
]

# Deuteranopia (no M-cones, cannot see green)
_DEUTAN_MATRIX = [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.011820, 0.042940, 0.968881],
]

# Tritanopia (no S-cones, cannot see blue)
_TRITAN_MATRIX = [
    [1.255528, -0.076749, -0.178779],
    [-0.078411, 0.930809, 0.147602],
    [0.004733, 0.691367, 0.303900],
]

_CVD_MATRICES = {
    "protanopia": _PROTAN_MATRIX,
    "deuteranopia": _DEUTAN_MATRIX,
    "tritanopia": _TRITAN_MATRIX,
}


def _apply_matrix(matrix: list[list[float]], r: float, g: float, b: float) -> tuple[float, float, float]:
    """Apply a 3x3 color transformation matrix."""
    nr = matrix[0][0] * r + matrix[0][1] * g + matrix[0][2] * b
    ng = matrix[1][0] * r + matrix[1][1] * g + matrix[1][2] * b
    nb = matrix[2][0] * r + matrix[2][1] * g + matrix[2][2] * b
    return nr, ng, nb


# ═══════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════

def simulate_cvd(hex_color: str, deficiency: str = "deuteranopia") -> str:
    """Simulate how a color appears to someone with color vision deficiency.
    
    Args:
        hex_color: Input color as hex string (#rrggbb)
        deficiency: "protanopia", "deuteranopia", or "tritanopia"
    
    Returns:
        Simulated color as hex string
    """
    matrix = _CVD_MATRICES.get(deficiency.lower(), _DEUTAN_MATRIX)
    r, g, b = _hex_to_linear_rgb(hex_color)
    sr, sg, sb = _apply_matrix(matrix, r, g, b)
    return _linear_rgb_to_hex(sr, sg, sb)


def _perceptual_distance(hex1: str, hex2: str) -> float:
    """Calculate perceptual color distance between two colors.
    
    Uses a simplified CIEDE2000-inspired metric in linear RGB space.
    Returns a distance value where:
      - <0.02: indistinguishable
      - 0.02-0.05: barely distinguishable
      - 0.05-0.10: clearly different
      - >0.10: very different
    """
    r1, g1, b1 = _hex_to_linear_rgb(hex1)
    r2, g2, b2 = _hex_to_linear_rgb(hex2)
    # Weighted euclidean (human eye is most sensitive to green)
    dr = (r1 - r2) * 0.30
    dg = (g1 - g2) * 0.59
    db = (b1 - b2) * 0.11
    return math.sqrt(dr * dr + dg * dg + db * db)


# Minimum perceptual distance between chart colors for accessibility.
# Below this threshold, CVD users cannot distinguish adjacent segments.
MIN_CVD_DISTANCE = 0.045


@dataclass
class CVDPairIssue:
    """A pair of colors that are indistinguishable under a CVD type."""
    color1_index: int
    color2_index: int
    color1_hex: str
    color2_hex: str
    deficiency: str
    simulated_distance: float
    original_distance: float


@dataclass 
class CVDValidationResult:
    """Result of validating a palette for color vision deficiency."""
    passes: bool
    issues: list[CVDPairIssue] = field(default_factory=list)
    worst_pair_distance: float = 1.0
    deficiency_scores: dict[str, float] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "passes": self.passes,
            "issue_count": len(self.issues),
            "worst_pair_distance": round(self.worst_pair_distance, 4),
            "deficiency_scores": {k: round(v, 4) for k, v in self.deficiency_scores.items()},
            "issues": [
                {
                    "color1_index": i.color1_index,
                    "color2_index": i.color2_index,
                    "color1_hex": i.color1_hex,
                    "color2_hex": i.color2_hex,
                    "deficiency": i.deficiency,
                    "simulated_distance": round(i.simulated_distance, 4),
                }
                for i in self.issues[:6]
            ],
        }


def validate_palette_cvd(
    colors: list[str],
    *,
    min_distance: float = MIN_CVD_DISTANCE,
) -> CVDValidationResult:
    """Validate a color palette is distinguishable under all CVD types.
    
    Checks every pair of colors under protanopia, deuteranopia, and tritanopia.
    Returns detailed results with failing pairs.
    """
    issues: list[CVDPairIssue] = []
    worst_distance = 1.0
    deficiency_scores: dict[str, float] = {}
    
    for deficiency in ("deuteranopia", "protanopia", "tritanopia"):
        min_dist_for_type = 1.0
        simulated = [simulate_cvd(c, deficiency) for c in colors]
        
        for i in range(len(simulated)):
            for j in range(i + 1, len(simulated)):
                dist = _perceptual_distance(simulated[i], simulated[j])
                min_dist_for_type = min(min_dist_for_type, dist)
                
                if dist < min_distance:
                    orig_dist = _perceptual_distance(colors[i], colors[j])
                    issues.append(CVDPairIssue(
                        color1_index=i,
                        color2_index=j,
                        color1_hex=colors[i],
                        color2_hex=colors[j],
                        deficiency=deficiency,
                        simulated_distance=dist,
                        original_distance=orig_dist,
                    ))
        
        worst_distance = min(worst_distance, min_dist_for_type)
        deficiency_scores[deficiency] = min_dist_for_type
    
    return CVDValidationResult(
        passes=len(issues) == 0,
        issues=issues,
        worst_pair_distance=worst_distance,
        deficiency_scores=deficiency_scores,
    )


def fix_palette_cvd(
    colors: list[str],
    *,
    min_distance: float = MIN_CVD_DISTANCE,
    max_iterations: int = 8,
) -> list[str]:
    """Adjust a palette so all colors are distinguishable under CVD.
    
    Strategy: for conflicting pairs, shift the hue of the second color
    in OKLCH space until the simulated distance exceeds the threshold.
    Preserves the first 2 colors (primary + accent) and adjusts the rest.
    """
    from app.services.v4.design_resolver import hex_to_oklch, oklch_to_hex
    
    fixed = list(colors)
    
    for iteration in range(max_iterations):
        result = validate_palette_cvd(fixed, min_distance=min_distance)
        if result.passes:
            break
        
        # Fix the worst issue by shifting hue of the higher-index color
        for issue in sorted(result.issues, key=lambda x: x.simulated_distance):
            idx_to_fix = max(issue.color1_index, issue.color2_index)
            # Don't modify the first 2 colors (brand primary + accent)
            if idx_to_fix < 2:
                idx_to_fix = issue.color2_index if issue.color2_index >= 2 else None
                if idx_to_fix is None:
                    continue
            
            L, C, H = hex_to_oklch(fixed[idx_to_fix])
            # Shift hue by 35° and slightly adjust chroma
            H = (H + 35) % 360
            C = max(0.10, min(0.25, C * 1.1))
            fixed[idx_to_fix] = oklch_to_hex(L, C, H)
            break  # Re-validate after each fix
    
    return fixed


def ensure_chart_palette_distinguishable(colors: list[str]) -> list[str]:
    """Ensure a chart color palette works for color-blind users.
    
    This is the main entry point called from the design resolver
    after the chart palette is generated. It validates and fixes
    the palette if needed.
    
    Returns the original palette if it passes, or a fixed version.
    """
    if len(colors) < 2:
        return colors
    
    result = validate_palette_cvd(colors)
    if result.passes:
        return colors
    
    return fix_palette_cvd(colors)
