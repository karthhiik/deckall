"""
Premium Color Palettes for Background Shader
Each palette is 4 colors: [base_dark, primary, accent_bright, deep_background]
"""

from dataclasses import dataclass
from typing import List, Tuple, Dict


@dataclass
class Palette:
    name: str
    colors: List[Tuple[float, float, float]]  # 4 RGB colors, 0-1 range
    
    def to_uniforms(self) -> Dict[str, List[float]]:
        return {
            'u_color0': list(self.colors[0]),
            'u_color1': list(self.colors[1]),
            'u_color2': list(self.colors[2]),
            'u_color3': list(self.colors[3]),
        }
    
    def to_hex(self) -> List[str]:
        return [
            '#{:02x}{:02x}{:02x}'.format(
                int(c[0]*255), int(c[1]*255), int(c[2]*255)
            ) for c in self.colors
        ]


def hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    """Convert hex color to RGB tuple (0-1 range)"""
    hex_color = hex_color.lstrip('#')
    return (
        int(hex_color[0:2], 16) / 255.0,
        int(hex_color[2:4], 16) / 255.0,
        int(hex_color[4:6], 16) / 255.0,
    )


def create_palette(name: str, hex_colors: List[str]) -> Palette:
    """Create palette from 4 hex colors"""
    return Palette(
        name=name,
        colors=[hex_to_rgb(c) for c in hex_colors]
    )


# ═══════════════════════════════════════════════════════════════════
# PREMIUM PALETTE LIBRARY
# ═══════════════════════════════════════════════════════════════════

PALETTES: Dict[str, Palette] = {
    
    # ─── TECH / STARTUP ───────────────────────────────────────────
    
    'indigo_night': create_palette('Indigo Night', [
        '#0f0d2a', '#1e1776', '#6366f1', '#08090e'
    ]),
    
    'ocean_depths': create_palette('Ocean Depths', [
        '#0c4a6e', '#0369a1', '#0ea5e9', '#020617'
    ]),
    
    'cyber_teal': create_palette('Cyber Teal', [
        '#083344', '#0e7490', '#22d3ee', '#0a0a0a'
    ]),
    
    'electric_blue': create_palette('Electric Blue', [
        '#1e3a5f', '#1d4ed8', '#60a5fa', '#0f172a'
    ]),
    
    # ─── WARM / ENERGETIC ─────────────────────────────────────────
    
    'sunset_ember': create_palette('Sunset Ember', [
        '#451a03', '#c2410c', '#f97316', '#0c0a09'
    ]),
    
    'rose_gold': create_palette('Rose Gold', [
        '#4c0519', '#be123c', '#fb7185', '#0f0f0f'
    ]),
    
    'amber_glow': create_palette('Amber Glow', [
        '#451a03', '#b45309', '#fbbf24', '#0c0a09'
    ]),
    
    'coral_reef': create_palette('Coral Reef', [
        '#7f1d1d', '#dc2626', '#f87171', '#0a0a0a'
    ]),
    
    # ─── NATURE / ORGANIC ─────────────────────────────────────────
    
    'forest_deep': create_palette('Forest Deep', [
        '#14532d', '#15803d', '#22c55e', '#052e16'
    ]),
    
    'mint_fresh': create_palette('Mint Fresh', [
        '#064e3b', '#059669', '#34d399', '#022c22'
    ]),
    
    'sage_mist': create_palette('Sage Mist', [
        '#1a2e1a', '#3f6b3f', '#86efac', '#0f1a0f'
    ]),
    
    # ─── PURPLE / CREATIVE ────────────────────────────────────────
    
    'royal_purple': create_palette('Royal Purple', [
        '#2e1065', '#7e22ce', '#a855f7', '#0c0a09'
    ]),
    
    'deep_violet': create_palette('Deep Violet', [
        '#1e1b4b', '#4338ca', '#818cf8', '#030712'
    ]),
    
    'lavender_dusk': create_palette('Lavender Dusk', [
        '#3b0764', '#9333ea', '#c084fc', '#0a0a0a'
    ]),
    
    # ─── NEUTRAL / CORPORATE ──────────────────────────────────────
    
    'slate_pro': create_palette('Slate Pro', [
        '#1e293b', '#475569', '#94a3b8', '#020617'
    ]),
    
    'charcoal': create_palette('Charcoal', [
        '#18181b', '#3f3f46', '#a1a1aa', '#09090b'
    ]),
    
    'midnight': create_palette('Midnight', [
        '#0f172a', '#334155', '#64748b', '#020617'
    ]),
    
    # ─── SPECIAL / VIBRANT ────────────────────────────────────────
    
    'aurora': create_palette('Aurora', [
        '#064e3b', '#0891b2', '#2dd4bf', '#0a0a0a'
    ]),
    
    'neon_dreams': create_palette('Neon Dreams', [
        '#1e1b4b', '#7c3aed', '#f472b6', '#0a0a0a'
    ]),
    
    'cosmic': create_palette('Cosmic', [
        '#0c0a09', '#3730a3', '#8b5cf6', '#030712'
    ]),
}


def get_palette(name: str) -> Palette:
    """Get palette by name, returns indigo_night as default"""
    return PALETTES.get(name, PALETTES['indigo_night'])


def get_all_palettes() -> Dict[str, Palette]:
    """Get all available palettes"""
    return PALETTES.copy()


def get_palette_names() -> List[str]:
    """Get list of all palette names"""
    return list(PALETTES.keys())
