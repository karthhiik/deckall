"""
Mesh Generator — Creates force-directed mesh layouts for IDW gradients.

Each slide gets a unique mesh configuration:
  - 6 points (Tier 2) or 4 points (Tier 1) distributed across canvas
  - Colors assigned based on slide intent and brand palette
  - Points subtly vary per slide for visual interest
  - Transitions morph between consecutive mesh states

The mesh provides the base gradient layer that the noise is blended onto.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Optional
import math
import random


@dataclass
class MeshConfig:
    """Mesh configuration for a single slide."""
    points: List[Tuple[float, float]]  # UV coordinates (0..1)
    colors: List[str]                   # Hex colors for each point
    slide_index: int
    slide_intent: str
    
    def to_shader_uniforms(self, prefix: str = "u_mesh") -> dict:
        """Format for WebGL uniform arrays."""
        def hex_to_rgb(h: str) -> Tuple[float, float, float]:
            h = h.lstrip('#')
            return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))
        
        return {
            f"{prefix}Points": self.points,
            f"{prefix}Colors": [hex_to_rgb(c) for c in self.colors],
        }


# ═══════════════════════════════════════════════════════════════════
# INTENT-BASED COLOR WEIGHTING
# Different slide intents emphasize different palette positions
# ═══════════════════════════════════════════════════════════════════

INTENT_COLOR_WEIGHTS = {
    # Intent: (primary_weight, secondary_weight, accent_weight, base_weight)
    "title": (0.4, 0.3, 0.15, 0.15),
    "problem": (0.25, 0.35, 0.1, 0.3),
    "solution": (0.45, 0.3, 0.15, 0.1),
    "market": (0.3, 0.35, 0.2, 0.15),
    "product": (0.35, 0.25, 0.25, 0.15),
    "traction": (0.3, 0.25, 0.35, 0.1),
    "team": (0.35, 0.35, 0.15, 0.15),
    "competition": (0.3, 0.4, 0.15, 0.15),
    "financials": (0.25, 0.35, 0.2, 0.2),
    "ask": (0.3, 0.25, 0.35, 0.1),
    "closing": (0.4, 0.3, 0.2, 0.1),
    "default": (0.35, 0.3, 0.2, 0.15),
}


def golden_ratio_spiral_points(
    n: int,
    center: Tuple[float, float] = (0.5, 0.5),
    inner_radius: float = 0.2,
    outer_radius: float = 0.4,
    seed: int = 0,
) -> List[Tuple[float, float]]:
    """Generate points using golden ratio spiral with controlled randomness.
    
    The golden angle ensures even angular distribution while radius
    varies smoothly from inner to outer.
    """
    phi = (1 + math.sqrt(5)) / 2
    golden_angle = 2 * math.pi / (phi * phi)
    
    random.seed(seed)
    points = []
    
    for i in range(n):
        # Base angle from golden ratio
        angle = i * golden_angle + seed * 0.1
        
        # Radius interpolates from inner to outer with some variance
        t = i / max(1, n - 1)
        radius = inner_radius + (outer_radius - inner_radius) * t
        radius += random.uniform(-0.05, 0.05)
        
        # Convert to cartesian
        x = center[0] + radius * math.cos(angle)
        y = center[1] + radius * math.sin(angle)
        
        # Clamp to safe UV range
        x = max(0.08, min(0.92, x))
        y = max(0.08, min(0.92, y))
        
        points.append((x, y))
    
    return points


def jitter_points(
    points: List[Tuple[float, float]],
    amount: float = 0.05,
    seed: int = 0,
) -> List[Tuple[float, float]]:
    """Add random jitter to points for per-slide variation."""
    random.seed(seed)
    
    jittered = []
    for x, y in points:
        dx = random.uniform(-amount, amount)
        dy = random.uniform(-amount, amount)
        jittered.append((
            max(0.08, min(0.92, x + dx)),
            max(0.08, min(0.92, y + dy)),
        ))
    
    return jittered


def assign_colors_for_intent(
    palette: dict,
    intent: str,
    n_points: int = 6,
) -> List[str]:
    """Assign mesh colors based on slide intent.
    
    Args:
        palette: Dict with 'primary', 'secondary', 'accent', 'base' keys
        intent: Slide intent (e.g., 'title', 'problem', 'ask')
        n_points: Number of mesh points
        
    Returns:
        List of hex colors for each mesh point
    """
    weights = INTENT_COLOR_WEIGHTS.get(intent, INTENT_COLOR_WEIGHTS["default"])
    
    # Available colors in order
    colors = [
        palette.get("primary", "#3b82f6"),
        palette.get("secondary", "#1e40af"),
        palette.get("accent", "#22d3ee"),
        palette.get("base", "#0a0a0f"),
    ]
    
    # Distribute colors to points based on weights
    assignments = []
    cumulative = [sum(weights[:i+1]) for i in range(len(weights))]
    
    for i in range(n_points):
        # Use point index to deterministically select color
        t = (i + 0.5) / n_points
        
        # Find which color bucket this falls into
        for j, threshold in enumerate(cumulative):
            if t <= threshold or j == len(cumulative) - 1:
                assignments.append(colors[j])
                break
    
    return assignments


def generate_mesh_for_slide(
    slide_index: int,
    slide_intent: str,
    palette: dict,
    deck_seed: int = 0,
    n_points: int = 6,
) -> MeshConfig:
    """Generate mesh configuration for a single slide.
    
    Args:
        slide_index: Index of the slide in the deck
        slide_intent: Semantic intent of the slide
        palette: Brand palette dict
        deck_seed: Seed for consistent randomness across deck
        n_points: Number of mesh points (6 for Tier 2, 4 for Tier 1)
        
    Returns:
        MeshConfig with points and colors
    """
    # Generate base points with golden ratio spiral
    base_points = golden_ratio_spiral_points(
        n=n_points,
        seed=deck_seed,
    )
    
    # Apply per-slide jitter for variation
    points = jitter_points(
        base_points,
        amount=0.03,  # Subtle variation
        seed=deck_seed + slide_index * 1000,
    )
    
    # Assign colors based on intent
    colors = assign_colors_for_intent(
        palette=palette,
        intent=slide_intent,
        n_points=n_points,
    )
    
    return MeshConfig(
        points=points,
        colors=colors,
        slide_index=slide_index,
        slide_intent=slide_intent,
    )


def generate_deck_meshes(
    slides: List[dict],
    palette: dict,
    deck_seed: Optional[int] = None,
    tier: int = 2,
) -> List[MeshConfig]:
    """Generate mesh configurations for an entire deck.
    
    Args:
        slides: List of slide dicts with 'intent' key
        palette: Brand palette dict
        deck_seed: Optional seed (defaults to hash of palette)
        tier: GPU tier (2 = 6 points, 1 = 4 points)
        
    Returns:
        List of MeshConfig, one per slide
    """
    if deck_seed is None:
        # Generate deterministic seed from palette
        seed_str = palette.get("primary", "") + palette.get("accent", "")
        deck_seed = hash(seed_str) % 100000
    
    n_points = 6 if tier >= 2 else 4
    
    meshes = []
    for i, slide in enumerate(slides):
        intent = slide.get("intent", "default")
        mesh = generate_mesh_for_slide(
            slide_index=i,
            slide_intent=intent,
            palette=palette,
            deck_seed=deck_seed,
            n_points=n_points,
        )
        meshes.append(mesh)
    
    return meshes


def interpolate_mesh(
    mesh_a: MeshConfig,
    mesh_b: MeshConfig,
    t: float,
) -> MeshConfig:
    """Interpolate between two mesh configurations for transitions.
    
    Args:
        mesh_a: Source mesh (current slide)
        mesh_b: Target mesh (next slide)
        t: Interpolation factor (0 = mesh_a, 1 = mesh_b)
        
    Returns:
        Interpolated MeshConfig
    """
    def lerp(a: float, b: float, t: float) -> float:
        return a + (b - a) * t
    
    def lerp_color(hex_a: str, hex_b: str, t: float) -> str:
        """Linear interpolation in RGB (not perceptually uniform but fast)."""
        def hex_to_rgb(h):
            h = h.lstrip('#')
            return [int(h[i:i+2], 16) for i in (0, 2, 4)]
        
        rgb_a = hex_to_rgb(hex_a)
        rgb_b = hex_to_rgb(hex_b)
        rgb_mixed = [int(lerp(rgb_a[i], rgb_b[i], t)) for i in range(3)]
        return f"#{rgb_mixed[0]:02x}{rgb_mixed[1]:02x}{rgb_mixed[2]:02x}"
    
    # Interpolate points
    points = [
        (lerp(a[0], b[0], t), lerp(a[1], b[1], t))
        for a, b in zip(mesh_a.points, mesh_b.points)
    ]
    
    # Interpolate colors
    colors = [
        lerp_color(a, b, t)
        for a, b in zip(mesh_a.colors, mesh_b.colors)
    ]
    
    return MeshConfig(
        points=points,
        colors=colors,
        slide_index=mesh_a.slide_index,
        slide_intent=mesh_a.slide_intent,
    )
