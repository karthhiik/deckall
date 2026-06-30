"""
Perceptual Saliency Map Generator — Content-aware vignette masking.

Generates a saliency map that indicates where content exists on a slide:
  - White (1.0) = Content present, protect from vignette
  - Black (0.0) = Empty space, safe to darken
  - Gradient = Soft falloff for natural blending

The shader uses this map to avoid darkening areas with text/images.
This creates a professional vignette that frames content rather than
obscuring it.

Implementation uses Gaussian blur of content bounding boxes rather
than actual saliency detection (which would require ML inference).
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Optional
import math


@dataclass
class ContentRegion:
    """Bounding box of content on a slide."""
    x: float      # Left edge in UV space (0..1)
    y: float      # Top edge in UV space (0..1)
    width: float  # Width in UV space
    height: float # Height in UV space
    weight: float = 1.0  # Importance weight (1.0 = full protection)
    content_type: str = "text"  # text, image, chart, etc.


@dataclass
class SaliencyConfig:
    """Configuration for saliency map generation."""
    regions: List[ContentRegion]
    blur_sigma: float = 0.08  # Gaussian blur sigma in UV space
    min_protection: float = 0.0  # Minimum saliency value (0 = full darken allowed)
    edge_falloff: float = 0.15  # How far the protection extends beyond content


# ═══════════════════════════════════════════════════════════════════
# CONTENT REGION EXTRACTION
# ═══════════════════════════════════════════════════════════════════

def extract_regions_from_layout(layout: dict) -> List[ContentRegion]:
    """Extract content regions from a slide layout dict.
    
    Expected layout format matches html_transformer.py output:
    {
        "elements": [
            {"type": "text", "bounds": {"x": 0.1, "y": 0.2, "w": 0.8, "h": 0.3}},
            {"type": "image", "bounds": {"x": 0.3, "y": 0.5, "w": 0.4, "h": 0.4}},
        ]
    }
    """
    regions = []
    
    for element in layout.get("elements", []):
        bounds = element.get("bounds", {})
        content_type = element.get("type", "unknown")
        
        # Weight by content type (text is most important to protect)
        weight_map = {
            "headline": 1.0,
            "text": 0.9,
            "subheading": 0.95,
            "body": 0.85,
            "image": 0.7,
            "chart": 0.8,
            "icon": 0.5,
            "logo": 0.6,
        }
        weight = weight_map.get(content_type, 0.75)
        
        if bounds:
            regions.append(ContentRegion(
                x=bounds.get("x", 0),
                y=bounds.get("y", 0),
                width=bounds.get("w", 0.1),
                height=bounds.get("h", 0.1),
                weight=weight,
                content_type=content_type,
            ))
    
    return regions


def extract_regions_from_html(html: str) -> List[ContentRegion]:
    """Extract content regions by parsing slide HTML.
    
    Looks for elements with data-bounds attributes or infers
    from common class patterns.
    """
    import re
    
    regions = []
    
    # Find elements with explicit bounds
    bounds_pattern = r'data-bounds="([^"]+)"'
    for match in re.finditer(bounds_pattern, html):
        try:
            parts = match.group(1).split(',')
            if len(parts) >= 4:
                regions.append(ContentRegion(
                    x=float(parts[0]),
                    y=float(parts[1]),
                    width=float(parts[2]),
                    height=float(parts[3]),
                ))
        except (ValueError, IndexError):
            continue
    
    # If no explicit bounds, use heuristic regions for common layouts
    if not regions:
        # Assume standard deck layout with margins
        regions = [
            # Title area (top portion)
            ContentRegion(x=0.08, y=0.08, width=0.84, height=0.15, weight=1.0, content_type="headline"),
            # Main content area (center)
            ContentRegion(x=0.08, y=0.25, width=0.84, height=0.55, weight=0.85, content_type="body"),
        ]
    
    return regions


# ═══════════════════════════════════════════════════════════════════
# SALIENCY MAP COMPUTATION
# ═══════════════════════════════════════════════════════════════════

def gaussian_2d(
    x: float, y: float,
    cx: float, cy: float,
    sigma: float
) -> float:
    """2D Gaussian function centered at (cx, cy)."""
    dx = x - cx
    dy = y - cy
    return math.exp(-(dx*dx + dy*dy) / (2 * sigma * sigma))


def box_sdf(
    x: float, y: float,
    box_x: float, box_y: float,
    box_w: float, box_h: float,
) -> float:
    """Signed distance to box edge (negative inside, positive outside)."""
    # Distance to each edge
    left = box_x - x
    right = x - (box_x + box_w)
    top = box_y - y
    bottom = y - (box_y + box_h)
    
    # Inside the box
    if left <= 0 and right <= 0 and top <= 0 and bottom <= 0:
        return max(left, right, top, bottom)  # Negative
    
    # Outside: distance to nearest corner/edge
    dx = max(left, right, 0)
    dy = max(top, bottom, 0)
    return math.sqrt(dx*dx + dy*dy)


def compute_saliency_at_point(
    x: float, y: float,
    regions: List[ContentRegion],
    edge_falloff: float = 0.15,
) -> float:
    """Compute saliency value at a point.
    
    Returns:
        0.0 = No content (safe to darken)
        1.0 = Content present (protect from vignette)
    """
    max_saliency = 0.0
    
    for region in regions:
        # Expanded region for falloff
        expanded_x = region.x - edge_falloff
        expanded_y = region.y - edge_falloff
        expanded_w = region.width + 2 * edge_falloff
        expanded_h = region.height + 2 * edge_falloff
        
        # Distance to region
        dist = box_sdf(x, y, region.x, region.y, region.width, region.height)
        
        if dist <= 0:
            # Inside region
            saliency = region.weight
        elif dist < edge_falloff:
            # In falloff zone
            t = dist / edge_falloff
            saliency = region.weight * (1 - t * t)  # Quadratic falloff
        else:
            # Outside region
            saliency = 0.0
        
        max_saliency = max(max_saliency, saliency)
    
    return max_saliency


def generate_saliency_map(
    config: SaliencyConfig,
    width: int = 64,
    height: int = 64,
) -> List[List[float]]:
    """Generate a saliency map as a 2D array.
    
    Args:
        config: Saliency configuration with regions
        width: Map width in pixels
        height: Map height in pixels
        
    Returns:
        2D array of saliency values (0..1)
    """
    saliency_map = []
    
    for y in range(height):
        row = []
        uv_y = y / (height - 1)
        
        for x in range(width):
            uv_x = x / (width - 1)
            
            saliency = compute_saliency_at_point(
                uv_x, uv_y,
                config.regions,
                config.edge_falloff,
            )
            
            # Apply minimum protection
            saliency = max(saliency, config.min_protection)
            
            row.append(saliency)
        
        saliency_map.append(row)
    
    return saliency_map


def saliency_map_to_png(saliency_map: List[List[float]]) -> bytes:
    """Convert saliency map to grayscale PNG bytes.
    
    Returns:
        PNG image as bytes (can be passed to texture upload)
    """
    from PIL import Image
    import io
    
    height = len(saliency_map)
    width = len(saliency_map[0]) if height > 0 else 0
    
    # Convert to 8-bit grayscale
    pixels = []
    for row in saliency_map:
        for value in row:
            pixels.append(int(value * 255))
    
    img = Image.new('L', (width, height))
    img.putdata(pixels)
    
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    return buffer.getvalue()


def generate_saliency_for_slide(
    layout: Optional[dict] = None,
    html: Optional[str] = None,
    width: int = 64,
    height: int = 64,
) -> bytes:
    """Generate saliency map PNG for a slide.
    
    Args:
        layout: Structured layout dict (preferred)
        html: Raw HTML (fallback)
        width: Texture width
        height: Texture height
        
    Returns:
        PNG bytes for WebGL texture
    """
    if layout:
        regions = extract_regions_from_layout(layout)
    elif html:
        regions = extract_regions_from_html(html)
    else:
        # Default safe zones (title + body)
        regions = [
            ContentRegion(x=0.08, y=0.08, width=0.84, height=0.15, weight=1.0),
            ContentRegion(x=0.08, y=0.28, width=0.84, height=0.52, weight=0.8),
        ]
    
    config = SaliencyConfig(
        regions=regions,
        blur_sigma=0.08,
        edge_falloff=0.12,
    )
    
    saliency_map = generate_saliency_map(config, width, height)
    return saliency_map_to_png(saliency_map)


def generate_shadow_casters_from_layout(layout: dict) -> List[Tuple[float, float, float, float]]:
    """Extract shadow caster rectangles for light shaft occlusion.
    
    Returns up to 4 rectangles that will block light shafts.
    """
    regions = extract_regions_from_layout(layout)
    
    # Filter to only image/chart regions (text doesn't block shafts)
    blockers = [
        r for r in regions
        if r.content_type in ("image", "chart", "logo")
    ]
    
    # Convert to (x, y, w, h) tuples, limit to 4
    casters = [
        (r.x, r.y, r.width, r.height)
        for r in blockers[:4]
    ]
    
    # Pad to exactly 4 (shader expects 4)
    while len(casters) < 4:
        casters.append((0.0, 0.0, 0.0, 0.0))
    
    return casters
