"""
Brand DNA Extractor — Extracts palette from logo using k-means clustering.

Pipeline:
  1. Load logo image (PNG/JPG/WebP)
  2. Convert to LAB color space for perceptual clustering
  3. Run k-means (k=5) to find dominant colors
  4. Sort by luminance and filter near-whites/blacks
  5. Generate force-directed mesh point layout
  6. Output brand palette + mesh config for shader

The extracted colors become the shader's u_color0..u_color3 and
the mesh points/colors for IDW gradient blending.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, Tuple, List
import io
import math
import random

from PIL import Image
import numpy as np


@dataclass
class BrandDNA:
    """Extracted brand identity from logo."""
    # Core palette (4 colors for shader)
    primary: str       # Dominant brand color
    secondary: str     # Second most prominent
    accent: str        # Vibrant accent
    base: str          # Darkest/background
    
    # Extended palette (for UI/charts)
    palette_5: List[str] = field(default_factory=list)
    
    # 6-point mesh configuration
    mesh_points: List[Tuple[float, float]] = field(default_factory=list)
    mesh_colors: List[str] = field(default_factory=list)
    
    # Metadata
    source_image: str = ""
    extraction_method: str = "kmeans_lab"
    
    def to_shader_uniforms(self) -> dict:
        """Format for WebGL shader uniforms."""
        def hex_to_rgb(h: str) -> Tuple[float, float, float]:
            h = h.lstrip('#')
            return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))
        
        return {
            "u_color0": hex_to_rgb(self.primary),
            "u_color1": hex_to_rgb(self.secondary),
            "u_color2": hex_to_rgb(self.accent),
            "u_color3": hex_to_rgb(self.base),
            "u_meshPoints": self.mesh_points,
            "u_meshColors": [hex_to_rgb(c) for c in self.mesh_colors],
        }


# ═══════════════════════════════════════════════════════════════════
# COLOR SPACE CONVERSION
# ═══════════════════════════════════════════════════════════════════

def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert RGB (0-255) to LAB color space for perceptual clustering."""
    # Normalize to 0-1
    rgb = rgb.astype(np.float32) / 255.0
    
    # sRGB to linear
    mask = rgb > 0.04045
    rgb[mask] = ((rgb[mask] + 0.055) / 1.055) ** 2.4
    rgb[~mask] = rgb[~mask] / 12.92
    
    # Linear RGB to XYZ (D65 illuminant)
    M = np.array([
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041]
    ])
    xyz = rgb @ M.T
    
    # Normalize by D65 white point
    xyz[:, 0] /= 0.95047
    xyz[:, 1] /= 1.00000
    xyz[:, 2] /= 1.08883
    
    # XYZ to LAB
    epsilon = 0.008856
    kappa = 903.3
    
    mask = xyz > epsilon
    xyz_f = np.zeros_like(xyz)
    xyz_f[mask] = xyz[mask] ** (1/3)
    xyz_f[~mask] = (kappa * xyz[~mask] + 16) / 116
    
    L = 116 * xyz_f[:, 1] - 16
    a = 500 * (xyz_f[:, 0] - xyz_f[:, 1])
    b = 200 * (xyz_f[:, 1] - xyz_f[:, 2])
    
    return np.column_stack([L, a, b])


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    """Convert LAB back to RGB (0-255)."""
    L, a, b = lab[:, 0], lab[:, 1], lab[:, 2]
    
    # LAB to XYZ
    fy = (L + 16) / 116
    fx = a / 500 + fy
    fz = fy - b / 200
    
    epsilon = 0.008856
    kappa = 903.3
    
    xr = np.where(fx**3 > epsilon, fx**3, (116 * fx - 16) / kappa)
    yr = np.where(L > kappa * epsilon, ((L + 16) / 116)**3, L / kappa)
    zr = np.where(fz**3 > epsilon, fz**3, (116 * fz - 16) / kappa)
    
    # Denormalize by D65
    xyz = np.column_stack([xr * 0.95047, yr * 1.00000, zr * 1.08883])
    
    # XYZ to linear RGB
    M_inv = np.array([
        [ 3.2404542, -1.5371385, -0.4985314],
        [-0.9692660,  1.8760108,  0.0415560],
        [ 0.0556434, -0.2040259,  1.0572252]
    ])
    rgb = xyz @ M_inv.T
    
    # Clip and gamma
    rgb = np.clip(rgb, 0, 1)
    mask = rgb > 0.0031308
    rgb[mask] = 1.055 * (rgb[mask] ** (1/2.4)) - 0.055
    rgb[~mask] = 12.92 * rgb[~mask]
    
    return (rgb * 255).astype(np.uint8)


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    """Convert RGB tuple to hex string."""
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    """Convert hex string to RGB tuple."""
    h = hex_str.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def get_luminance(rgb: Tuple[int, int, int]) -> float:
    """Calculate relative luminance (0-1)."""
    r, g, b = [c / 255.0 for c in rgb]
    
    def linearize(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    
    return 0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b)


# ═══════════════════════════════════════════════════════════════════
# K-MEANS CLUSTERING (simplified implementation)
# ═══════════════════════════════════════════════════════════════════

def kmeans_lab(pixels: np.ndarray, k: int = 5, max_iter: int = 50) -> np.ndarray:
    """Run k-means clustering in LAB space.
    
    Args:
        pixels: Nx3 array of LAB colors
        k: Number of clusters
        max_iter: Maximum iterations
        
    Returns:
        k x 3 array of cluster centroids in LAB
    """
    # Random initialization from data
    np.random.seed(42)  # Deterministic for reproducibility
    indices = np.random.choice(len(pixels), k, replace=False)
    centroids = pixels[indices].copy()
    
    for _ in range(max_iter):
        # Assign pixels to nearest centroid
        distances = np.sqrt(((pixels[:, np.newaxis] - centroids) ** 2).sum(axis=2))
        labels = np.argmin(distances, axis=1)
        
        # Update centroids
        new_centroids = np.zeros_like(centroids)
        for i in range(k):
            cluster_pixels = pixels[labels == i]
            if len(cluster_pixels) > 0:
                new_centroids[i] = cluster_pixels.mean(axis=0)
            else:
                new_centroids[i] = centroids[i]
        
        # Check convergence
        if np.allclose(centroids, new_centroids, atol=0.1):
            break
        centroids = new_centroids
    
    return centroids


# ═══════════════════════════════════════════════════════════════════
# FORCE-DIRECTED MESH LAYOUT
# ═══════════════════════════════════════════════════════════════════

def force_directed_layout(
    n_points: int = 6,
    iterations: int = 100,
    seed: int = 42
) -> List[Tuple[float, float]]:
    """Generate force-directed mesh point layout.
    
    Creates aesthetically distributed points that:
    - Cover the canvas well
    - Maintain minimum separation
    - Avoid clustering in corners
    
    Returns:
        List of (x, y) tuples in 0..1 UV space
    """
    random.seed(seed)
    
    # Initialize with golden ratio spiral for even distribution
    phi = (1 + math.sqrt(5)) / 2
    points = []
    for i in range(n_points):
        t = i / n_points
        r = 0.35 + 0.15 * t  # Radius from center
        theta = 2 * math.pi * phi * i
        x = 0.5 + r * math.cos(theta)
        y = 0.5 + r * math.sin(theta)
        points.append([x, y])
    
    # Force-directed refinement
    min_dist = 0.2
    damping = 0.85
    
    for _ in range(iterations):
        forces = [[0.0, 0.0] for _ in range(n_points)]
        
        # Repulsion between points
        for i in range(n_points):
            for j in range(i + 1, n_points):
                dx = points[i][0] - points[j][0]
                dy = points[i][1] - points[j][1]
                dist = max(math.sqrt(dx*dx + dy*dy), 0.01)
                
                if dist < min_dist:
                    force = (min_dist - dist) / dist * 0.5
                    forces[i][0] += dx * force
                    forces[i][1] += dy * force
                    forces[j][0] -= dx * force
                    forces[j][1] -= dy * force
        
        # Attraction to canvas center (weak)
        for i in range(n_points):
            dx = 0.5 - points[i][0]
            dy = 0.5 - points[i][1]
            forces[i][0] += dx * 0.02
            forces[i][1] += dy * 0.02
        
        # Apply forces with damping
        for i in range(n_points):
            points[i][0] += forces[i][0] * damping
            points[i][1] += forces[i][1] * damping
            
            # Clamp to valid UV range with margin
            points[i][0] = max(0.1, min(0.9, points[i][0]))
            points[i][1] = max(0.1, min(0.9, points[i][1]))
    
    return [(p[0], p[1]) for p in points]


# ═══════════════════════════════════════════════════════════════════
# MAIN EXTRACTION PIPELINE
# ═══════════════════════════════════════════════════════════════════

def extract_brand_dna(
    image_source: str | bytes | Image.Image,
    k: int = 5,
    filter_extremes: bool = True,
) -> BrandDNA:
    """Extract brand DNA from logo image.
    
    Args:
        image_source: File path, bytes, or PIL Image
        k: Number of colors to extract
        filter_extremes: Remove near-white and near-black colors
        
    Returns:
        BrandDNA with palette and mesh configuration
    """
    # Load image
    if isinstance(image_source, str):
        img = Image.open(image_source)
        source_name = image_source
    elif isinstance(image_source, bytes):
        img = Image.open(io.BytesIO(image_source))
        source_name = "bytes"
    else:
        img = image_source
        source_name = "pil_image"
    
    # Convert to RGB, resize for performance
    img = img.convert("RGB")
    img.thumbnail((200, 200), Image.Resampling.LANCZOS)
    
    # Get pixels
    pixels_rgb = np.array(img).reshape(-1, 3)
    
    # Remove near-transparent pixels if original had alpha
    # (already converted to RGB, so just remove near-white/black)
    if filter_extremes:
        luminances = np.array([get_luminance(tuple(p)) for p in pixels_rgb])
        mask = (luminances > 0.05) & (luminances < 0.95)
        pixels_rgb = pixels_rgb[mask]
    
    # Convert to LAB for clustering
    pixels_lab = rgb_to_lab(pixels_rgb)
    
    # Run k-means
    centroids_lab = kmeans_lab(pixels_lab, k=k)
    
    # Convert back to RGB
    centroids_rgb = lab_to_rgb(centroids_lab)
    
    # Sort by luminance (dark to light)
    colors_with_lum = [
        (rgb_to_hex(tuple(c)), get_luminance(tuple(c)))
        for c in centroids_rgb
    ]
    colors_with_lum.sort(key=lambda x: x[1])
    colors = [c[0] for c in colors_with_lum]

    # Assign roles based on luminance order
    # [darkest, ..., lightest]
    base = colors[0]           # Darkest = base/background
    primary = colors[1] if len(colors) > 1 else colors[0]  # Second darkest = primary
    secondary = colors[2] if len(colors) > 2 else primary  # Mid = secondary
    accent = colors[-1] if len(colors) > 3 else secondary  # Lightest = accent (usually vibrant)
    
    # Generate mesh layout
    mesh_points = force_directed_layout(n_points=6, seed=hash(source_name) % 10000)
    
    # Assign colors to mesh points
    # Strategy: distribute colors with some repetition for blending
    mesh_colors = [
        primary,      # Point 0: primary blob
        secondary,    # Point 1: secondary blob
        base,         # Point 2: dark anchor
        primary,      # Point 3: primary echo
        accent,       # Point 4: accent spark
        secondary,    # Point 5: secondary fade
    ]
    
    return BrandDNA(
        primary=primary,
        secondary=secondary,
        accent=accent,
        base=base,
        palette_5=colors,
        mesh_points=mesh_points,
        mesh_colors=mesh_colors,
        source_image=source_name,
        extraction_method="kmeans_lab",
    )


def extract_brand_dna_from_url(url: str) -> BrandDNA:
    """Download logo from URL and extract brand DNA."""
    import requests
    
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    
    return extract_brand_dna(response.content)


def create_default_brand_dna(
    primary: str = "#3b82f6",
    accent: str = "#22d3ee",
) -> BrandDNA:
    """Create a default brand DNA when no logo is available."""
    return BrandDNA(
        primary=primary,
        secondary=_darken_color(primary, 0.3),
        accent=accent,
        base="#0a0a0f",
        palette_5=[primary, _darken_color(primary, 0.3), accent, "#0a0a0f", "#1a1a2e"],
        mesh_points=force_directed_layout(n_points=6),
        mesh_colors=[primary, _darken_color(primary, 0.3), "#0a0a0f", primary, accent, _darken_color(primary, 0.3)],
        source_image="default",
        extraction_method="manual",
    )


def _darken_color(hex_color: str, amount: float) -> str:
    """Darken a hex color by reducing luminance."""
    rgb = hex_to_rgb(hex_color)
    darkened = tuple(max(0, int(c * (1 - amount))) for c in rgb)
    return rgb_to_hex(darkened)
