"""
Atmospheric Visual Elements — Subtle, crafted design accents.

NOT full-bleed hero images. NOT generic AI-generated art.
These are the SUBTLE design elements that make a premium deck feel CRAFTED:

  - Geometric accent shapes (corner anchors, divider flourishes)
  - Gradient mesh orbs (soft ambient glow behind stat blocks)
  - Precision line-art (single-stroke concept sketches)
  - Dot-grid textures (aerospace engineering aesthetic)
  - Radial burst accents (emphasis around key numbers)
  - Flowing topology lines (connecting related elements)
  - Abstract noise fields (depth without distraction)

Philosophy:
  - The illustration COMPLEMENTS the content, never competes with it
  - 80% negative space — breathing room is the luxury signal
  - One accent color at 15-40% opacity — never loud
  - Positioned in the MARGINS, not center stage
  - Should feel like a $50K agency designed the slide
  - NO text, NO labels, NO literal representations

Each element is self-contained SVG (deterministic, instant, no AI gen needed).
The slide compiler attaches these as `atmospheric_element` in props — the
frontend renders them as absolute-positioned decorative layers BEHIND content.

Placement rules:
  - stat-hero slides: soft radial glow behind the big number
  - feature-grid slides: geometric accent in top-right corner
  - title slides: flowing topology mesh at 8% opacity full-width
  - data slides: precision grid underlay with accent color at axis intersections
  - problem slides: subtle tension lines (converging from edges)
  - solution slides: expansion burst (radiating from center-left)
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Mapping, Optional


# ═══════════════════════════════════════════════════════════════════
# CORE: Atmospheric Element Contract
# ═══════════════════════════════════════════════════════════════════

def build_atmospheric_element(
    *,
    intent: str,
    position: int,
    accent_color: str = "#3b82f6",
    background_dark: bool = True,
    headline: str = "",
    has_stat_blocks: bool = False,
    has_chart: bool = False,
    has_image: bool = False,
) -> Optional[dict[str, Any]]:
    """Build the atmospheric element spec for a slide.
    
    Returns a dict with:
      - svg: self-contained SVG string
      - placement: where to position (top-right, center-back, bottom-left, etc.)
      - opacity: suggested CSS opacity (0.05 - 0.35)
      - z_index: layer order (always behind content)
      - blend_mode: CSS mix-blend-mode
    
    Returns None for slides that shouldn't have decorative elements
    (image-heavy slides, team grids with photos).
    """
    # Skip for slides where decoration would clash
    if has_image:
        return None
    
    intent_lower = (intent or "").lower()
    
    # Select the right atmospheric treatment
    if intent_lower in ("title", "cover", "intro") or position == 0:
        return _topology_mesh(accent_color, background_dark, seed=f"title-{position}")
    elif intent_lower in ("closing", "thanks", "vision", "ask"):
        return _radial_burst(accent_color, background_dark, seed=f"close-{position}")
    elif has_stat_blocks or intent_lower in ("traction", "metrics", "financials", "market"):
        return _stat_glow(accent_color, background_dark, seed=f"stat-{position}")
    elif has_chart:
        return _precision_grid(accent_color, background_dark, seed=f"chart-{position}")
    elif intent_lower in ("problem",):
        return _tension_lines(accent_color, background_dark, seed=f"prob-{position}")
    elif intent_lower in ("solution", "product", "how_it_works"):
        return _expansion_burst(accent_color, background_dark, seed=f"sol-{position}")
    elif intent_lower in ("competition", "comparison"):
        return _divider_flourish(accent_color, background_dark, seed=f"comp-{position}")
    elif intent_lower in ("team",):
        return _corner_accent(accent_color, background_dark, seed=f"team-{position}")
    else:
        # Default: subtle corner geometric for body slides
        return _corner_accent(accent_color, background_dark, seed=f"body-{position}")


# ═══════════════════════════════════════════════════════════════════
# ELEMENT GENERATORS
# ═══════════════════════════════════════════════════════════════════

def _seed_values(seed: str, count: int = 8) -> list[float]:
    """Deterministic pseudo-random values from seed string."""
    digest = hashlib.sha256(seed.encode()).digest()
    return [digest[i] / 255.0 for i in range(min(count, len(digest)))]


def _topology_mesh(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Flowing network mesh — for title/cover slides.
    
    Subtle connected nodes with flowing bezier curves.
    Positioned full-width at low opacity as a depth layer.
    """
    vals = _seed_values(seed, 16)
    w, h = 1920, 1080
    opacity_base = 0.08 if dark else 0.05
    
    # Generate 5-8 nodes with flowing connections
    node_count = 5 + int(vals[0] * 3)
    nodes = []
    for i in range(node_count):
        x = 100 + vals[i] * (w - 200)
        y = 100 + vals[i + 1] * (h - 200) if i + 1 < len(vals) else h * 0.5
        nodes.append((x, y))
    
    elements = []
    
    # Flowing bezier connections (not straight lines — organic feel)
    for i in range(len(nodes) - 1):
        x1, y1 = nodes[i]
        x2, y2 = nodes[i + 1]
        # Control points for organic curve
        cx1 = x1 + (x2 - x1) * 0.4 + (vals[i % len(vals)] - 0.5) * 200
        cy1 = y1 + (y2 - y1) * 0.3
        cx2 = x1 + (x2 - x1) * 0.6
        cy2 = y2 - (y2 - y1) * 0.3 + (vals[(i + 2) % len(vals)] - 0.5) * 150
        line_opacity = opacity_base * (0.3 + vals[i % len(vals)] * 0.7)
        elements.append(
            f'<path d="M {x1:.0f} {y1:.0f} C {cx1:.0f} {cy1:.0f}, {cx2:.0f} {cy2:.0f}, {x2:.0f} {y2:.0f}" '
            f'fill="none" stroke="{accent}" stroke-width="0.5" opacity="{line_opacity:.3f}"/>'
        )
    
    # Small node dots
    for i, (x, y) in enumerate(nodes):
        r = 1.5 + vals[i % len(vals)] * 2
        node_opacity = opacity_base * (0.4 + vals[i % len(vals)] * 0.6)
        elements.append(
            f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="{accent}" opacity="{node_opacity:.3f}"/>'
        )
    
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="position:absolute;inset:0;pointer-events:none">'
        f'{"".join(elements)}</svg>'
    )
    
    return {
        "svg": svg,
        "placement": "full-canvas",
        "opacity": opacity_base,
        "z_index": -2,
        "blend_mode": "screen" if dark else "multiply",
        "element_type": "topology_mesh",
    }


def _stat_glow(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Soft radial glow — for stat/traction slides.
    
    A single large diffuse orb positioned behind the hero stat.
    Makes the number feel like it's GLOWING without being distracting.
    """
    vals = _seed_values(seed, 4)
    w, h = 560, 320
    
    # Position the glow slightly off-center (golden ratio)
    cx = w * 0.382 + vals[0] * w * 0.1
    cy = h * 0.45 + vals[1] * h * 0.1
    r = min(w, h) * 0.55
    
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="position:absolute;inset:0;pointer-events:none">'
        f'<defs><radialGradient id="sg-{seed[:8]}" cx="50%" cy="50%" r="60%">'
        f'<stop offset="0%" stop-color="{accent}" stop-opacity="0.18"/>'
        f'<stop offset="60%" stop-color="{accent}" stop-opacity="0.04"/>'
        f'<stop offset="100%" stop-color="{accent}" stop-opacity="0"/>'
        f'</radialGradient></defs>'
        f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{r:.0f}" ry="{r * 0.7:.0f}" '
        f'fill="url(#sg-{seed[:8]})"/>'
        f'</svg>'
    )
    
    return {
        "svg": svg,
        "placement": "center-back",
        "opacity": 0.25 if dark else 0.12,
        "z_index": -1,
        "blend_mode": "screen" if dark else "soft-light",
        "element_type": "stat_glow",
    }


def _precision_grid(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Engineering grid underlay — for chart/data slides.
    
    Subtle axis-aligned grid with accent dots at intersections.
    Makes data slides feel technical and precise.
    """
    vals = _seed_values(seed, 4)
    w, h = 560, 280
    grid_size = 40 + int(vals[0] * 20)
    
    elements = []
    line_opacity = 0.04 if dark else 0.06
    dot_opacity = 0.12 if dark else 0.08
    
    # Horizontal lines
    for y in range(grid_size, h, grid_size):
        elements.append(
            f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" '
            f'stroke="{accent}" stroke-width="0.5" opacity="{line_opacity}"/>'
        )
    
    # Vertical lines
    for x in range(grid_size, w, grid_size):
        elements.append(
            f'<line x1="{x}" y1="0" x2="{x}" y2="{h}" '
            f'stroke="{accent}" stroke-width="0.5" opacity="{line_opacity}"/>'
        )
    
    # Accent dots at intersections (only every other one for subtlety)
    for y in range(grid_size, h, grid_size * 2):
        for x in range(grid_size, w, grid_size * 2):
            elements.append(
                f'<circle cx="{x}" cy="{y}" r="1.5" fill="{accent}" opacity="{dot_opacity}"/>'
            )
    
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="position:absolute;inset:0;pointer-events:none">'
        f'{"".join(elements)}</svg>'
    )
    
    return {
        "svg": svg,
        "placement": "chart-underlay",
        "opacity": 0.15 if dark else 0.08,
        "z_index": -1,
        "blend_mode": "normal",
        "element_type": "precision_grid",
    }


def _tension_lines(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Converging tension lines — for problem slides.
    
    Lines converge from edges toward center, creating visual PRESSURE.
    Subtle enough to not be noticed consciously but creates unease.
    """
    vals = _seed_values(seed, 12)
    w, h = 1920, 1080
    
    elements = []
    line_count = 6 + int(vals[0] * 4)
    
    for i in range(line_count):
        # Lines originate from edges and converge toward center
        edge = i % 4  # 0=top, 1=right, 2=bottom, 3=left
        t = vals[i % len(vals)]
        
        if edge == 0:
            x1, y1 = t * w, 0
        elif edge == 1:
            x1, y1 = w, t * h
        elif edge == 2:
            x1, y1 = t * w, h
        else:
            x1, y1 = 0, t * h
        
        # Converge toward golden-ratio center point
        x2 = w * 0.618 + (vals[(i + 3) % len(vals)] - 0.5) * w * 0.2
        y2 = h * 0.5 + (vals[(i + 5) % len(vals)] - 0.5) * h * 0.3
        
        line_opacity = 0.03 + vals[i % len(vals)] * 0.04
        
        elements.append(
            f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
            f'stroke="{accent}" stroke-width="0.5" opacity="{line_opacity:.3f}" '
            f'stroke-dasharray="4,8"/>'
        )
    
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="position:absolute;inset:0;pointer-events:none">'
        f'{"".join(elements)}</svg>'
    )
    
    return {
        "svg": svg,
        "placement": "full-canvas",
        "opacity": 0.12 if dark else 0.06,
        "z_index": -2,
        "blend_mode": "normal",
        "element_type": "tension_lines",
    }


def _expansion_burst(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Radiating expansion lines — for solution/product slides.
    
    Lines radiate OUTWARD from a focal point (opposite of tension).
    Creates a feeling of relief, opening, possibility.
    """
    vals = _seed_values(seed, 12)
    w, h = 1920, 1080
    
    # Focal point in the left third (content usually lives center-right)
    cx = w * 0.25 + vals[0] * w * 0.1
    cy = h * 0.5 + (vals[1] - 0.5) * h * 0.2
    
    elements = []
    ray_count = 8 + int(vals[2] * 6)
    
    for i in range(ray_count):
        angle = (i / ray_count) * math.pi * 2 + vals[i % len(vals)] * 0.3
        length = 200 + vals[i % len(vals)] * 400
        
        x2 = cx + math.cos(angle) * length
        y2 = cy + math.sin(angle) * length
        
        ray_opacity = 0.03 + vals[i % len(vals)] * 0.05
        
        elements.append(
            f'<line x1="{cx:.0f}" y1="{cy:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
            f'stroke="{accent}" stroke-width="0.5" opacity="{ray_opacity:.3f}" '
            f'stroke-linecap="round"/>'
        )
    
    # Small central dot
    elements.append(
        f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="3" fill="{accent}" opacity="0.15"/>'
    )
    
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="position:absolute;inset:0;pointer-events:none">'
        f'{"".join(elements)}</svg>'
    )
    
    return {
        "svg": svg,
        "placement": "full-canvas",
        "opacity": 0.10 if dark else 0.05,
        "z_index": -2,
        "blend_mode": "screen" if dark else "multiply",
        "element_type": "expansion_burst",
    }


def _radial_burst(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Concentrated radial emphasis — for closing/ask slides.
    
    Concentric rings fading outward from center.
    Creates focus and gravitas for the final ask.
    """
    vals = _seed_values(seed, 6)
    w, h = 800, 400
    cx, cy = w * 0.5, h * 0.5
    
    elements = []
    ring_count = 4
    
    for i in range(ring_count):
        r = 60 + i * 50 + vals[i % len(vals)] * 20
        ring_opacity = 0.12 - i * 0.025
        elements.append(
            f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r:.0f}" '
            f'fill="none" stroke="{accent}" stroke-width="0.5" opacity="{ring_opacity:.3f}"/>'
        )
    
    # Soft center glow
    elements.append(
        f'<radialGradient id="rb-{seed[:6]}" cx="50%" cy="50%" r="40%">'
        f'<stop offset="0%" stop-color="{accent}" stop-opacity="0.08"/>'
        f'<stop offset="100%" stop-color="{accent}" stop-opacity="0"/>'
        f'</radialGradient>'
    )
    elements.insert(0, f'<defs>{"".join(elements[-1:])}</defs>')
    elements.pop()  # Remove the gradient def from main elements
    elements.append(
        f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="120" fill="url(#rb-{seed[:6]})"/>'
    )
    
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="position:absolute;inset:0;pointer-events:none">'
        f'{"".join(elements)}</svg>'
    )
    
    return {
        "svg": svg,
        "placement": "center-back",
        "opacity": 0.20 if dark else 0.10,
        "z_index": -1,
        "blend_mode": "screen" if dark else "soft-light",
        "element_type": "radial_burst",
    }


def _corner_accent(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Geometric corner accent — for generic body slides.
    
    A small geometric element anchoring one corner.
    Not center-stage — a finishing touch that says "designed, not generated."
    """
    vals = _seed_values(seed, 6)
    size = 120
    
    # Pick corner based on position seed
    corners = ["top-right", "bottom-left", "top-left", "bottom-right"]
    corner = corners[int(vals[0] * 4) % 4]
    
    elements = []
    
    # Small geometric cluster: 2-3 shapes
    shapes = int(2 + vals[1] * 2)
    for i in range(shapes):
        x = 20 + vals[(i * 2) % len(vals)] * (size - 40)
        y = 20 + vals[(i * 2 + 1) % len(vals)] * (size - 40)
        shape_type = i % 3
        shape_opacity = 0.08 + vals[i % len(vals)] * 0.12
        
        if shape_type == 0:
            # Circle
            r = 4 + vals[i % len(vals)] * 8
            elements.append(
                f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" '
                f'fill="none" stroke="{accent}" stroke-width="0.5" opacity="{shape_opacity:.3f}"/>'
            )
        elif shape_type == 1:
            # Small line segment
            angle = vals[i % len(vals)] * math.pi
            length = 15 + vals[(i + 1) % len(vals)] * 20
            x2 = x + math.cos(angle) * length
            y2 = y + math.sin(angle) * length
            elements.append(
                f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
                f'stroke="{accent}" stroke-width="0.5" opacity="{shape_opacity:.3f}"/>'
            )
        else:
            # Dot
            elements.append(
                f'<circle cx="{x:.0f}" cy="{y:.0f}" r="2" '
                f'fill="{accent}" opacity="{shape_opacity:.3f}"/>'
            )
    
    svg = (
        f'<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg" '
        f'style="pointer-events:none">'
        f'{"".join(elements)}</svg>'
    )
    
    return {
        "svg": svg,
        "placement": corner,
        "opacity": 0.20 if dark else 0.12,
        "z_index": -1,
        "blend_mode": "normal",
        "element_type": "corner_accent",
    }


def _divider_flourish(accent: str, dark: bool, seed: str) -> dict[str, Any]:
    """Horizontal divider with accent dots — for comparison/competition slides.
    
    A single elegant horizontal rule with dot accents.
    Separates "them" from "us" visually without a heavy table border.
    """
    vals = _seed_values(seed, 6)
    w, h = 560, 40
    cy = h / 2
    
    elements = []
    
    # Main hairline
    elements.append(
        f'<line x1="60" y1="{cy}" x2="{w - 60}" y2="{cy}" '
        f'stroke="{accent}" stroke-width="0.5" opacity="0.15"/>'
    )
    
    # 3 accent dots along the line
    dot_positions = [w * 0.3, w * 0.5, w * 0.7]
    for i, dx in enumerate(dot_positions):
        r = 2 + vals[i % len(vals)] * 1.5
        elements.append(
            f'<circle cx="{dx:.0f}" cy="{cy}" r="{r:.1f}" fill="{accent}" opacity="0.20"/>'
        )
    
    svg = (
        f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="pointer-events:none">'
        f'{"".join(elements)}</svg>'
    )
    
    return {
        "svg": svg,
        "placement": "center-divider",
        "opacity": 0.25 if dark else 0.15,
        "z_index": -1,
        "blend_mode": "normal",
        "element_type": "divider_flourish",
    }
