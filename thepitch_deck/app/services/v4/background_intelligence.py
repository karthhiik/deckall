"""
Background Intelligence — Content-aware, industry-textured, micro-animated backgrounds.

Three upgrades that push backgrounds from 8/10 to 10/10:

1. CONTENT-AWARE MESH POSITIONING
   The radial glow moves AWAY from where text lives. If text is left-aligned,
   the mesh is top-right. If centered stats, the glow is directly behind the number.
   
2. PER-INDUSTRY TEXTURE LANGUAGE
   Each industry gets a unique texture DNA — not generic noise. Fintech = ledger lines,
   AI = circuit traces, Healthcare = organic grain, Luxury = metallic sheen.
   
3. MICRO-MOTION CSS KEYFRAMES
   Barely-perceptible movement: mesh drifts 2% over 8s, grid pulses subtly.
   Makes the deck feel alive without being distracting. Pure CSS — no JS, no cost.
   Respects prefers-reduced-motion automatically.

Integration:
  Called from visual_rhythm.py's `_layers_for_strategy` replacement, or directly
  from the design director. Returns enhanced background_layers with:
  - Adjusted mesh positions based on text region
  - Industry-specific texture layers
  - CSS animation keyframe strings for the frontend
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Mapping, Optional


# ═══════════════════════════════════════════════════════════════════
# 1. CONTENT-AWARE MESH POSITIONING
# ═══════════════════════════════════════════════════════════════════

# Map text alignment → where the mesh glow should concentrate
# Rule: glow goes where the eye has SPACE, not where the text is
_TEXT_REGION_TO_MESH_POSITION: dict[str, dict[str, float]] = {
    # Text lives left → mesh goes right
    "left": {"primary_x": 0.78, "primary_y": 0.22, "secondary_x": 0.85, "secondary_y": 0.75},
    # Text lives center → mesh goes behind/below (subtle underlay)
    "center": {"primary_x": 0.50, "primary_y": 0.45, "secondary_x": 0.50, "secondary_y": 0.80},
    # Text lives right → mesh goes left
    "right": {"primary_x": 0.18, "primary_y": 0.25, "secondary_x": 0.22, "secondary_y": 0.78},
    # Stats hero → glow directly behind the number (center-top)
    "stat-hero": {"primary_x": 0.50, "primary_y": 0.35, "secondary_x": 0.65, "secondary_y": 0.70},
    # Chart dominant → mesh top-left (away from chart area which is center-bottom)
    "chart-area": {"primary_x": 0.15, "primary_y": 0.15, "secondary_x": 0.80, "secondary_y": 0.20},
    # Full bleed image → no mesh (skip)
    "image-full": {"primary_x": 0.50, "primary_y": 0.50, "secondary_x": 0.50, "secondary_y": 0.50},
}


def content_aware_mesh_position(
    *,
    headline_alignment: str = "left",
    has_stat_blocks: bool = False,
    has_chart: bool = False,
    has_image: bool = False,
    layout_variant: str = "",
) -> dict[str, float]:
    """Compute mesh glow positions based on where content lives.
    
    Returns {primary_x, primary_y, secondary_x, secondary_y} in 0-1 range.
    """
    if has_image:
        return _TEXT_REGION_TO_MESH_POSITION["image-full"]
    if has_stat_blocks:
        return _TEXT_REGION_TO_MESH_POSITION["stat-hero"]
    if has_chart:
        return _TEXT_REGION_TO_MESH_POSITION["chart-area"]
    
    alignment = (headline_alignment or "left").lower()
    if alignment in _TEXT_REGION_TO_MESH_POSITION:
        return _TEXT_REGION_TO_MESH_POSITION[alignment]
    
    return _TEXT_REGION_TO_MESH_POSITION["left"]


# ═══════════════════════════════════════════════════════════════════
# 2. PER-INDUSTRY TEXTURE LANGUAGE
# ═══════════════════════════════════════════════════════════════════

# Each industry gets a unique texture that becomes part of its visual DNA.
# These are CSS background-image patterns (repeating SVG data URIs or gradients).
# They render at very low opacity (2-6%) as a subtle texture layer.

_INDUSTRY_TEXTURES: dict[str, dict[str, Any]] = {
    "fintech": {
        "name": "ledger-lines",
        "description": "Horizontal ledger lines like a financial statement",
        "css_pattern": (
            "repeating-linear-gradient("
            "0deg, transparent, transparent 31px, {accent} 31px, {accent} 32px)"
        ),
        "opacity": 0.035,
        "size": "100% 32px",
    },
    "ai": {
        "name": "circuit-trace",
        "description": "Right-angle circuit board traces",
        "css_pattern": (
            "linear-gradient(90deg, transparent 49.5%, {accent} 49.5%, {accent} 50.5%, transparent 50.5%),"
            "linear-gradient(0deg, transparent 49.5%, {accent} 49.5%, {accent} 50.5%, transparent 50.5%)"
        ),
        "opacity": 0.025,
        "size": "60px 60px, 60px 60px",
    },
    "healthcare": {
        "name": "organic-grain",
        "description": "Soft organic noise texture like paper",
        "css_pattern": (
            "radial-gradient(circle at 25% 25%, {accent} 1px, transparent 1px),"
            "radial-gradient(circle at 75% 75%, {accent} 0.5px, transparent 0.5px)"
        ),
        "opacity": 0.03,
        "size": "20px 20px, 30px 30px",
    },
    "luxury": {
        "name": "metallic-sheen",
        "description": "Diagonal metallic sheen lines",
        "css_pattern": (
            "repeating-linear-gradient("
            "135deg, transparent, transparent 40px, {accent} 40px, {accent} 41px)"
        ),
        "opacity": 0.04,
        "size": "100% 100%",
    },
    "saas": {
        "name": "dot-matrix",
        "description": "Clean dot grid like a design system",
        "css_pattern": (
            "radial-gradient(circle, {accent} 1px, transparent 1px)"
        ),
        "opacity": 0.04,
        "size": "24px 24px",
    },
    "security": {
        "name": "hex-mesh",
        "description": "Hexagonal mesh like a shield pattern",
        "css_pattern": (
            "linear-gradient(30deg, {accent} 12%, transparent 12.5%, transparent 87%, {accent} 87.5%),"
            "linear-gradient(150deg, {accent} 12%, transparent 12.5%, transparent 87%, {accent} 87.5%),"
            "linear-gradient(30deg, {accent} 12%, transparent 12.5%, transparent 87%, {accent} 87.5%),"
            "linear-gradient(150deg, {accent} 12%, transparent 12.5%, transparent 87%, {accent} 87.5%)"
        ),
        "opacity": 0.02,
        "size": "80px 140px, 80px 140px, 80px 140px, 80px 140px",
    },
    "education": {
        "name": "ruled-paper",
        "description": "Subtle ruled-paper lines",
        "css_pattern": (
            "repeating-linear-gradient("
            "0deg, transparent, transparent 27px, {accent} 27px, {accent} 28px)"
        ),
        "opacity": 0.03,
        "size": "100% 28px",
    },
    "consumer": {
        "name": "soft-circles",
        "description": "Playful concentric circles at large scale",
        "css_pattern": (
            "radial-gradient(circle at 50% 50%, transparent 30%, {accent} 30.5%, {accent} 31%, transparent 31.5%)"
        ),
        "opacity": 0.025,
        "size": "200px 200px",
    },
    "real_estate": {
        "name": "blueprint-grid",
        "description": "Architectural blueprint grid paper",
        "css_pattern": (
            "linear-gradient(90deg, {accent} 1px, transparent 1px),"
            "linear-gradient(0deg, {accent} 1px, transparent 1px)"
        ),
        "opacity": 0.04,
        "size": "48px 48px, 48px 48px",
    },
    "default": {
        "name": "subtle-noise",
        "description": "Generic subtle noise dots",
        "css_pattern": (
            "radial-gradient(circle, {accent} 0.5px, transparent 0.5px)"
        ),
        "opacity": 0.025,
        "size": "16px 16px",
    },
}

# Industry keyword → texture key mapping
_INDUSTRY_TEXTURE_MAP: dict[str, str] = {
    "fintech": "fintech", "finance": "fintech", "banking": "fintech", "payments": "fintech",
    "ai": "ai", "ml": "ai", "data": "ai", "saas": "saas", "devtool": "ai",
    "healthcare": "healthcare", "biotech": "healthcare", "wellness": "healthcare", "medical": "healthcare",
    "luxury": "luxury", "hospitality": "luxury", "high_end": "luxury", "fashion": "luxury",
    "security": "security", "cybersecurity": "security", "cyber": "security",
    "education": "education", "edtech": "education",
    "consumer": "consumer", "ecommerce": "consumer", "retail": "consumer", "gaming": "consumer",
    "real_estate": "real_estate", "construction": "real_estate", "architecture": "real_estate",
}


def get_industry_texture(
    industry: Optional[str] = None,
    accent_color: str = "#3b82f6",
) -> dict[str, Any]:
    """Get the texture specification for an industry.
    
    Returns a dict with css_pattern, opacity, size, and name.
    The css_pattern has {accent} replaced with the actual color.
    """
    key = _INDUSTRY_TEXTURE_MAP.get((industry or "").lower().strip(), "default")
    texture = dict(_INDUSTRY_TEXTURES.get(key, _INDUSTRY_TEXTURES["default"]))
    
    # Replace {accent} placeholder with actual color
    texture["css_pattern"] = texture["css_pattern"].replace("{accent}", accent_color)
    texture["industry_key"] = key
    
    return texture


# ═══════════════════════════════════════════════════════════════════
# 3. MICRO-MOTION CSS KEYFRAMES
# ═══════════════════════════════════════════════════════════════════

# Subtle CSS animations that make backgrounds feel alive.
# All animations:
#   - Are barely perceptible (2-3% movement over 8-12 seconds)
#   - Use linear or ease-in-out timing (no bouncing)
#   - Automatically disabled via prefers-reduced-motion
#   - Are infinite loops (no jarring restart)

def build_background_motion_css(
    *,
    slide_index: int,
    strategy: str = "default",
    accent_color: str = "#3b82f6",
) -> str:
    """Generate CSS keyframe animation for background micro-motion.
    
    Returns a CSS string the frontend injects into the slide's style scope.
    Each slide gets a UNIQUE animation name (keyed by index) so they don't
    conflict when multiple slides are in DOM simultaneously.
    """
    anim_id = f"bg-drift-{slide_index}"
    
    # Different strategies get different motion types
    if strategy in ("brand-hero", "mesh-gradient", "title_hero_image", "material_gradient"):
        # Mesh drift: radial gradients shift position slowly
        css = f"""
@keyframes {anim_id} {{
  0%, 100% {{ background-position: 0% 0%; }}
  25% {{ background-position: 1% -0.5%; }}
  50% {{ background-position: 2% 1%; }}
  75% {{ background-position: 0.5% 1.5%; }}
}}
.bg-motion-{slide_index} {{
  animation: {anim_id} 12s ease-in-out infinite;
}}
"""
    elif strategy in ("data-surface", "process_blueprint", "data_room", "cyber-grid"):
        # Grid pulse: opacity subtly breathes
        css = f"""
@keyframes {anim_id} {{
  0%, 100% {{ opacity: 1; }}
  50% {{ opacity: 0.92; }}
}}
.bg-motion-{slide_index} {{
  animation: {anim_id} 8s ease-in-out infinite;
}}
"""
    elif strategy in ("premium_dark", "evidence_dark", "luxury-metallic"):
        # Sheen sweep: linear gradient angle shifts slightly
        css = f"""
@keyframes {anim_id} {{
  0%, 100% {{ filter: brightness(1.0); }}
  50% {{ filter: brightness(1.03); }}
}}
.bg-motion-{slide_index} {{
  animation: {anim_id} 10s ease-in-out infinite;
}}
"""
    else:
        # Default: very subtle scale breathe (1.000 → 1.005)
        css = f"""
@keyframes {anim_id} {{
  0%, 100% {{ transform: scale(1.000); }}
  50% {{ transform: scale(1.003); }}
}}
.bg-motion-{slide_index} {{
  animation: {anim_id} 14s ease-in-out infinite;
  will-change: transform;
}}
"""
    
    # Always add reduced-motion override
    css += f"""
@media (prefers-reduced-motion: reduce) {{
  .bg-motion-{slide_index} {{
    animation: none !important;
  }}
}}
"""
    return css.strip()


# ═══════════════════════════════════════════════════════════════════
# PUBLIC API: Enhanced background layers
# ═══════════════════════════════════════════════════════════════════

def enhance_background_layers(
    *,
    base_layers: list[dict[str, Any]],
    slide_index: int,
    intent: str = "",
    industry: Optional[str] = None,
    accent_color: str = "#3b82f6",
    headline_alignment: str = "left",
    has_stat_blocks: bool = False,
    has_chart: bool = False,
    has_image: bool = False,
    background_strategy: str = "default",
) -> dict[str, Any]:
    """Enhance background layers with content-awareness, texture, and motion.
    
    Takes existing base_layers from the design director and adds:
    1. Repositioned mesh gradients (content-aware)
    2. Industry texture layer
    3. Micro-motion CSS
    
    Returns {
      "layers": [...enhanced layers...],
      "texture": {...industry texture spec...},
      "motion_css": "...keyframe string...",
      "mesh_positions": {...content-aware positions...},
    }
    """
    # 1. Content-aware mesh positioning
    mesh_pos = content_aware_mesh_position(
        headline_alignment=headline_alignment,
        has_stat_blocks=has_stat_blocks,
        has_chart=has_chart,
        has_image=has_image,
    )
    
    # Reposition any radial-mesh/radial-gradient layers in base_layers
    enhanced_layers = []
    mesh_idx = 0
    for layer in base_layers:
        layer_copy = dict(layer)
        layer_type = str(layer_copy.get("type", ""))
        
        if layer_type in ("radial-mesh", "radial-gradient") and not has_image:
            # Override position with content-aware coordinates
            if mesh_idx == 0:
                layer_copy["x"] = mesh_pos["primary_x"]
                layer_copy["y"] = mesh_pos["primary_y"]
                if "at" in layer_copy:
                    layer_copy["at"] = f"{mesh_pos['primary_x']*100:.0f}% {mesh_pos['primary_y']*100:.0f}%"
            else:
                layer_copy["x"] = mesh_pos["secondary_x"]
                layer_copy["y"] = mesh_pos["secondary_y"]
                if "at" in layer_copy:
                    layer_copy["at"] = f"{mesh_pos['secondary_x']*100:.0f}% {mesh_pos['secondary_y']*100:.0f}%"
            mesh_idx += 1
        
        enhanced_layers.append(layer_copy)
    
    # 2. Industry texture
    texture = get_industry_texture(industry=industry, accent_color=accent_color)
    
    # Add texture as a layer (lowest opacity, sits on top of base gradient)
    enhanced_layers.append({
        "type": "industry-texture",
        "css_pattern": texture["css_pattern"],
        "opacity": texture["opacity"],
        "size": texture["size"],
        "name": texture["name"],
    })
    
    # 3. Micro-motion CSS
    motion_css = build_background_motion_css(
        slide_index=slide_index,
        strategy=background_strategy,
        accent_color=accent_color,
    )
    
    return {
        "layers": enhanced_layers,
        "texture": texture,
        "motion_css": motion_css,
        "motion_class": f"bg-motion-{slide_index}",
        "mesh_positions": mesh_pos,
    }
