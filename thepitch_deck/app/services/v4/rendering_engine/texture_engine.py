"""
Texture Engine — Generates premium organic background textures.

Produces those rich, photographic-quality backgrounds you see in
top-tier decks (think: Apple keynotes, Stripe, Linear) — without
using any actual images.

The technique: SVG filters (feTurbulence, feDisplacementMap, feBlur,
feColorMatrix) layered with CSS gradients create organic, almost
living textures that feel like real materials.

TEXTURE TYPES:
  - Mesh Gradient: Soft color blobs that blend into each other (like Apple's gradient mesh)
  - Aurora: Flowing bands of color (like northern lights)
  - Smoke: Soft, cloudy, moody texture (like studio photography backdrop)
  - Crystal: Sharp light refractions with prismatic colors
  - Silk: Smooth flowing waves (like liquid fabric)
  - Topography: Contour-line patterns (technical/data feel)
  - Grain Film: Subtle noise with color tinting (analog film look)

USAGE:
  - User selects or system auto-assigns a texture type
  - Texture is generated as inline SVG + CSS (no external assets)
  - Applied to 1-3 slides max (cover, key moment, closing)
  - Text always remains readable over the texture

COLOR PALETTE INPUT:
  The user provides 2-4 colors, and the texture engine creates
  an organic blend between them. The system can also auto-derive
  colors from the brand accent.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import random
import math


@dataclass
class TexturePalette:
    """Colors for texture generation."""
    primary: str         # Dominant color
    secondary: str       # Secondary blend
    tertiary: str        # Accent spark (used sparingly)
    base: str            # Background base (usually darkest or lightest)
    
    @classmethod
    def from_accent(cls, accent: str, mood: str = "dark") -> "TexturePalette":
        """Auto-derive a texture palette from a single accent color.
        
        This is the key magic — give it one brand color, get a full
        texture palette that feels intentional.
        """
        # Pre-computed palettes based on common accent hues
        ACCENT_PALETTES = {
            # Oranges/Reds
            "#F97316": cls("#1a3a5c", "#0d2847", "#f9731620", "#0a1628"),
            "#EA580C": cls("#2d1520", "#1a0e18", "#ea580c15", "#0f0a10"),
            "#f43f5e": cls("#1a1028", "#0f0a1a", "#f43f5e18", "#0a0810"),
            # Blues
            "#6366f1": cls("#1a1040", "#0f0830", "#6366f120", "#080618"),
            "#0ea5e9": cls("#0a2840", "#061a30", "#0ea5e918", "#040f1a"),
            "#3b82f6": cls("#0f1a3a", "#0a1228", "#3b82f618", "#060c1a"),
            # Greens
            "#10b981": cls("#0a2820", "#061a15", "#10b98118", "#040f0c"),
            "#22c55e": cls("#0c2a18", "#081c10", "#22c55e15", "#04100a"),
            # Golds
            "#d97706": cls("#1a1508", "#120e05", "#d9770618", "#0a0a04"),
            "#f59e0b": cls("#1c1808", "#141005", "#f59e0b15", "#0c0a04"),
        }
        
        if accent in ACCENT_PALETTES:
            return ACCENT_PALETTES[accent]
        
        # Default dark palette
        if mood == "dark":
            return cls("#1a2a4a", "#0d1a30", f"{accent}18", "#0a0f1a")
        else:
            return cls("#e8f0ff", "#d4e4f8", f"{accent}08", "#f8fbff")


@dataclass
class TextureOutput:
    """Generated texture ready to embed."""
    svg_filter: str      # SVG filter definition (goes in <defs>)
    css_layers: str      # CSS background layers
    html: str            # Complete HTML to embed
    texture_type: str    # Which texture was used
    notes: str           # Design notes


# ═══════════════════════════════════════════════════════════════════
# TEXTURE GENERATORS
# ═══════════════════════════════════════════════════════════════════

def mesh_gradient(
    palette: TexturePalette,
    intensity: float = 0.7,
    uid: str = "mg",
) -> TextureOutput:
    """Apple-style mesh gradient — soft color blobs blending organically.
    
    This creates multiple radial gradients at different positions,
    layered with a subtle turbulence displacement for organic feel.
    """
    # Position randomization for organic feel
    blobs = [
        {"x": "25%", "y": "30%", "size": "50%", "color": palette.primary},
        {"x": "70%", "y": "60%", "size": "45%", "color": palette.secondary},
        {"x": "50%", "y": "80%", "size": "35%", "color": palette.tertiary},
        {"x": "80%", "y": "20%", "size": "30%", "color": palette.primary},
    ]
    
    svg_filter = f'''<svg width="0" height="0" style="position:absolute">
  <defs>
    <filter id="{uid}-displace" x="-20%" y="-20%" width="140%" height="140%">
      <feTurbulence type="fractalNoise" baseFrequency="0.008" numOctaves="3" seed="{random.randint(1,99)}" result="noise"/>
      <feDisplacementMap in="SourceGraphic" in2="noise" scale="60" xChannelSelector="R" yChannelSelector="G"/>
    </filter>
  </defs>
</svg>'''
    
    css_layers = f'''
.{uid}-wrap {{
  position: absolute; inset: 0; z-index: 0; overflow: hidden;
  background: {palette.base};
}}
.{uid}-mesh {{
  position: absolute; inset: -20%; width: 140%; height: 140%;
  filter: url(#{uid}-displace) blur(60px);
  opacity: {intensity};
}}
.{uid}-blob {{
  position: absolute; border-radius: 50%;
  mix-blend-mode: screen;
}}
.{uid}-grain {{
  position: absolute; inset: 0; opacity: .02;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}}'''
    
    blob_html = ""
    for i, b in enumerate(blobs):
        blob_html += f'''<div class="{uid}-blob" style="left:{b['x']};top:{b['y']};width:{b['size']};height:{b['size']};background:radial-gradient(ellipse,{b['color']},transparent 70%)"></div>\n'''
    
    html = f'''{svg_filter}
<style>{css_layers}</style>
<div class="{uid}-wrap">
  <div class="{uid}-mesh">
    {blob_html}
  </div>
  <div class="{uid}-grain"></div>
</div>'''
    
    return TextureOutput(
        svg_filter=svg_filter,
        css_layers=css_layers,
        html=html,
        texture_type="mesh_gradient",
        notes="Soft organic color blobs with displacement. Text should be white with high contrast.",
    )


def aurora_texture(
    palette: TexturePalette,
    intensity: float = 0.6,
    uid: str = "au",
) -> TextureOutput:
    """Northern lights / flowing bands of color.
    
    Creates horizontal wave bands with subtle animation.
    Uses SVG turbulence as a displacement map on gradient bands.
    """
    svg_filter = f'''<svg width="0" height="0" style="position:absolute">
  <defs>
    <filter id="{uid}-wave" x="-10%" y="-10%" width="120%" height="120%">
      <feTurbulence type="turbulence" baseFrequency="0.015 0.003" numOctaves="2" seed="{random.randint(1,50)}" result="turb"/>
      <feDisplacementMap in="SourceGraphic" in2="turb" scale="40" xChannelSelector="R" yChannelSelector="G"/>
      <feGaussianBlur stdDeviation="3"/>
    </filter>
  </defs>
</svg>'''
    
    css_layers = f'''
.{uid}-wrap {{
  position: absolute; inset: 0; z-index: 0; overflow: hidden;
  background: {palette.base};
}}
.{uid}-bands {{
  position: absolute; inset: -10%;
  width: 120%; height: 120%;
  filter: url(#{uid}-wave);
  opacity: {intensity};
}}
.{uid}-band {{
  position: absolute; width: 100%;
  border-radius: 50%;
  mix-blend-mode: screen;
  animation: {uid}-drift 20s ease-in-out infinite alternate;
}}
@keyframes {uid}-drift {{
  0% {{ transform: translateX(0) rotate(0deg); }}
  100% {{ transform: translateX(3%) rotate(1deg); }}
}}
.{uid}-grain {{
  position: absolute; inset: 0; opacity: .015;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.75' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}}'''
    
    # Generate 3-4 diagonal bands
    bands_html = f'''
<div class="{uid}-band" style="top:15%;left:-10%;height:35%;background:linear-gradient(160deg,transparent,{palette.primary}80,{palette.secondary}60,transparent);animation-duration:22s"></div>
<div class="{uid}-band" style="top:40%;left:5%;height:30%;background:linear-gradient(155deg,transparent,{palette.secondary}60,{palette.tertiary},transparent);animation-duration:18s;animation-delay:-5s"></div>
<div class="{uid}-band" style="top:60%;left:-5%;height:25%;background:linear-gradient(165deg,transparent,{palette.primary}40,transparent);animation-duration:25s;animation-delay:-10s"></div>'''
    
    html = f'''{svg_filter}
<style>{css_layers}</style>
<div class="{uid}-wrap">
  <div class="{uid}-bands">{bands_html}</div>
  <div class="{uid}-grain"></div>
</div>'''
    
    return TextureOutput(
        svg_filter=svg_filter,
        css_layers=css_layers,
        html=html,
        texture_type="aurora",
        notes="Flowing color bands with wave displacement. Elegant, dynamic. Works best on cover/closing.",
    )


def smoke_texture(
    palette: TexturePalette,
    intensity: float = 0.5,
    uid: str = "sm",
) -> TextureOutput:
    """Studio photography smoke/cloud backdrop.
    
    Soft, moody, cloudy texture. Created with high-frequency
    turbulence + heavy blur + color tinting.
    """
    svg_filter = f'''<svg width="0" height="0" style="position:absolute">
  <defs>
    <filter id="{uid}-cloud" x="-30%" y="-30%" width="160%" height="160%" color-interpolation-filters="sRGB">
      <feTurbulence type="fractalNoise" baseFrequency="0.012" numOctaves="4" seed="{random.randint(1,99)}" result="turb"/>
      <feColorMatrix in="turb" type="saturate" values="0" result="gray"/>
      <feComponentTransfer in="gray" result="contrast">
        <feFuncR type="linear" slope="1.5" intercept="-0.2"/>
        <feFuncG type="linear" slope="1.5" intercept="-0.2"/>
        <feFuncB type="linear" slope="1.5" intercept="-0.2"/>
      </feComponentTransfer>
      <feGaussianBlur in="contrast" stdDeviation="8" result="blur"/>
      <feBlend in="SourceGraphic" in2="blur" mode="overlay"/>
    </filter>
  </defs>
</svg>'''
    
    css_layers = f'''
.{uid}-wrap {{
  position: absolute; inset: 0; z-index: 0; overflow: hidden;
  background: {palette.base};
}}
.{uid}-cloud {{
  position: absolute; inset: -30%;
  width: 160%; height: 160%;
  background: 
    radial-gradient(ellipse 80% 70% at 30% 40%, {palette.primary}60, transparent 60%),
    radial-gradient(ellipse 60% 80% at 70% 60%, {palette.secondary}50, transparent 55%),
    radial-gradient(ellipse 50% 50% at 50% 50%, {palette.tertiary}, transparent 50%);
  filter: url(#{uid}-cloud) blur(40px);
  opacity: {intensity};
  animation: {uid}-shift 30s ease-in-out infinite alternate;
}}
@keyframes {uid}-shift {{
  0% {{ transform: translate(0, 0) scale(1); }}
  100% {{ transform: translate(2%, 1%) scale(1.02); }}
}}
.{uid}-vignette {{
  position: absolute; inset: 0;
  background: radial-gradient(ellipse 70% 70% at 50% 50%, transparent 30%, {palette.base}80 100%);
}}
.{uid}-grain {{
  position: absolute; inset: 0; opacity: .03;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}}'''
    
    html = f'''{svg_filter}
<style>{css_layers}</style>
<div class="{uid}-wrap">
  <div class="{uid}-cloud"></div>
  <div class="{uid}-vignette"></div>
  <div class="{uid}-grain"></div>
</div>'''
    
    return TextureOutput(
        svg_filter=svg_filter,
        css_layers=css_layers,
        html=html,
        texture_type="smoke",
        notes="Soft cloudy/moody atmosphere. Studio photography feel. Text needs heavy weight to cut through.",
    )


def silk_texture(
    palette: TexturePalette,
    intensity: float = 0.5,
    uid: str = "sk",
) -> TextureOutput:
    """Flowing silk/liquid fabric texture.
    
    Smooth, undulating waves with a glossy quality.
    Created with low-frequency turbulence + stretch.
    """
    svg_filter = f'''<svg width="0" height="0" style="position:absolute">
  <defs>
    <filter id="{uid}-silk" x="-10%" y="-10%" width="120%" height="120%">
      <feTurbulence type="turbulence" baseFrequency="0.005 0.02" numOctaves="3" seed="{random.randint(1,99)}" result="turb"/>
      <feDisplacementMap in="SourceGraphic" in2="turb" scale="80" xChannelSelector="R" yChannelSelector="B"/>
      <feGaussianBlur stdDeviation="2"/>
    </filter>
  </defs>
</svg>'''
    
    css_layers = f'''
.{uid}-wrap {{
  position: absolute; inset: 0; z-index: 0; overflow: hidden;
  background: {palette.base};
}}
.{uid}-fabric {{
  position: absolute; inset: -10%;
  width: 120%; height: 120%;
  background: linear-gradient(
    135deg,
    {palette.primary}80 0%,
    {palette.secondary}60 25%,
    {palette.primary}50 50%,
    {palette.tertiary} 75%,
    {palette.secondary}70 100%
  );
  filter: url(#{uid}-silk);
  opacity: {intensity};
  animation: {uid}-flow 25s ease-in-out infinite alternate;
}}
@keyframes {uid}-flow {{
  0% {{ transform: translate(0, 0) rotate(0deg); }}
  100% {{ transform: translate(1%, -1%) rotate(0.5deg); }}
}}
.{uid}-sheen {{
  position: absolute; inset: 0;
  background: linear-gradient(135deg, transparent 30%, rgba(255,255,255,.03) 50%, transparent 70%);
}}
.{uid}-grain {{
  position: absolute; inset: 0; opacity: .015;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}}'''
    
    html = f'''{svg_filter}
<style>{css_layers}</style>
<div class="{uid}-wrap">
  <div class="{uid}-fabric"></div>
  <div class="{uid}-sheen"></div>
  <div class="{uid}-grain"></div>
</div>'''
    
    return TextureOutput(
        svg_filter=svg_filter,
        css_layers=css_layers,
        html=html,
        texture_type="silk",
        notes="Smooth flowing waves with glossy quality. Luxury/premium feel. Great for fintech, fashion.",
    )


def topography_texture(
    palette: TexturePalette,
    intensity: float = 0.3,
    uid: str = "tp",
) -> TextureOutput:
    """Contour line / topography pattern.
    
    Technical, data-driven feel. Like a terrain map.
    Good for tech companies, data platforms.
    """
    # Generate SVG contour lines using feTurbulence + threshold
    svg_filter = f'''<svg width="0" height="0" style="position:absolute">
  <defs>
    <filter id="{uid}-topo" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
      <feTurbulence type="fractalNoise" baseFrequency="0.02" numOctaves="4" seed="{random.randint(1,99)}" result="turb"/>
      <feColorMatrix in="turb" type="matrix" 
        values="0 0 0 0 0
                0 0 0 0 0
                0 0 0 0 0
                0 0 0 20 -10" result="threshold"/>
    </filter>
    <pattern id="{uid}-pat" x="0" y="0" width="100%" height="100%" patternUnits="userSpaceOnUse">
      <rect width="100%" height="100%" filter="url(#{uid}-topo)" opacity="{intensity}"/>
    </pattern>
  </defs>
</svg>'''
    
    css_layers = f'''
.{uid}-wrap {{
  position: absolute; inset: 0; z-index: 0; overflow: hidden;
  background: 
    radial-gradient(ellipse 80% 80% at 30% 70%, {palette.primary}15, transparent 50%),
    radial-gradient(ellipse 60% 60% at 70% 30%, {palette.secondary}10, transparent 50%),
    {palette.base};
}}
.{uid}-lines {{
  position: absolute; inset: 0;
  background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='400' height='400'%3E%3Cfilter id='t'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.02' numOctaves='4' seed='42'/%3E%3CfeColorMatrix type='matrix' values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 20 -10'/%3E%3C/filter%3E%3Crect width='400' height='400' filter='url(%23t)' opacity='.06'/%3E%3C/svg%3E");
  background-size: 600px 600px;
}}
.{uid}-grain {{
  position: absolute; inset: 0; opacity: .02;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}}'''
    
    html = f'''<style>{css_layers}</style>
<div class="{uid}-wrap">
  <div class="{uid}-lines"></div>
  <div class="{uid}-grain"></div>
</div>'''
    
    return TextureOutput(
        svg_filter=svg_filter,
        css_layers=css_layers,
        html=html,
        texture_type="topography",
        notes="Contour-line pattern. Technical/data feel. Good for tech companies. Subtle — won't fight text.",
    )


# ═══════════════════════════════════════════════════════════════════
# TEXTURE SELECTION — Maps domain/mood to best texture
# ═══════════════════════════════════════════════════════════════════

DOMAIN_TEXTURES: dict[str, list[str]] = {
    "fintech": ["mesh_gradient", "silk"],
    "saas": ["smoke", "topography"],
    "ai": ["aurora", "mesh_gradient"],
    "healthcare": ["silk", "smoke"],
    "consumer": ["mesh_gradient", "aurora"],
    "enterprise": ["smoke", "topography"],
    "crypto": ["aurora", "mesh_gradient"],
    "climate": ["aurora", "silk"],
    "education": ["smoke", "silk"],
    "marketplace": ["mesh_gradient", "smoke"],
}

TEXTURE_GENERATORS = {
    "mesh_gradient": mesh_gradient,
    "aurora": aurora_texture,
    "smoke": smoke_texture,
    "silk": silk_texture,
    "topography": topography_texture,
}


def generate_texture(
    texture_type: str,
    palette: Optional[TexturePalette] = None,
    accent: str = "#F97316",
    mood: str = "dark",
    intensity: float = 0.6,
    uid: str = "tex",
) -> TextureOutput:
    """Main entry point — generate a texture.
    
    Args:
        texture_type: "mesh_gradient", "aurora", "smoke", "silk", "topography"
        palette: Optional custom palette. If None, auto-derived from accent.
        accent: Brand accent color (used if no palette provided)
        mood: "dark" or "light"
        intensity: 0-1, how visible the texture is
        uid: Unique ID prefix for CSS classes (avoid conflicts between slides)
    """
    if palette is None:
        palette = TexturePalette.from_accent(accent, mood)
    
    generator = TEXTURE_GENERATORS.get(texture_type, mesh_gradient)
    return generator(palette, intensity, uid)


def auto_select_texture(
    domain: str = "",
    company_name: str = "",
    intent: str = "",
) -> str:
    """Auto-select the best texture type based on context.
    
    Returns texture type name.
    """
    # Domain-based selection
    domain_lower = domain.lower()
    for key, textures in DOMAIN_TEXTURES.items():
        if key in domain_lower:
            return textures[0]
    
    # Intent-based fallback
    if intent in ("title", "ask", "closing"):
        return "mesh_gradient"  # Premium feel for key slides
    
    return "smoke"  # Safe default
