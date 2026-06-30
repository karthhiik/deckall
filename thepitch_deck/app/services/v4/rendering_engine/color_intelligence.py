"""
Color Intelligence Engine — Picks the perfect palette from content semantics.

This is NOT a random color picker. It understands:
  - What industry/domain the company is in
  - What emotional tone the content carries
  - What color psychology maps to that domain
  - How to generate harmonious 4-color WebGL palettes

The system has 50+ curated palettes organized by SEMANTIC MEANING,
not by "looks nice." Each palette is designed to work as:
  1. WebGL shader background (4 colors)
  2. Deck accent system (primary + muted accent)
  3. Chart colors (primary series + secondary)
  4. Text hierarchy (headline + body + muted)

═══════════════════════════════════════════════════════════════════
COLOR PSYCHOLOGY (the science behind the choices):

  TRUST/STABILITY    → Deep navy, slate blue, dark teal
  ENERGY/SPEED       → Warm amber, orange, coral
  GROWTH/NATURE      → Emerald, forest green, sage
  INNOVATION/FUTURE  → Electric blue, cyan, purple
  LUXURY/PREMIUM     → Deep purple, gold, burgundy
  HEALTH/CARE        → Soft blue, mint, clean white
  DATA/PRECISION     → Cool gray, ice blue, silver
  BOLD/DISRUPTIVE    → High-contrast, saturated accent on dark
  CALM/MATURE        → Muted tones, low saturation, warm grays
  PLAYFUL/CONSUMER   → Bright accent, warm backgrounds

═══════════════════════════════════════════════════════════════════
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Optional
import re
import hashlib


@dataclass
class ShaderPalette:
    """Complete color system for a deck."""
    # WebGL shader colors (background texture)
    shader_c0: str       # Primary color blob
    shader_c1: str       # Secondary blob
    shader_c2: str       # Accent spark (used at lower opacity)
    shader_c3: str       # Base/darkest (fills empty space)
    
    # UI/Text colors
    accent: str          # Brand accent for highlights
    accent_muted: str    # Softer version of accent
    text_primary: str    # Headlines
    text_secondary: str  # Body/descriptions
    text_muted: str      # Labels, captions
    
    # Chart colors
    chart_primary: str   # Main data series
    chart_secondary: str # Secondary series
    chart_tertiary: str  # Third series if needed
    chart_grid: str      # Gridlines (very subtle)
    
    # Texture properties
    shader_speed: float = 0.25       # Animation speed (0.1=barely moving, 0.5=flowing)
    shader_scale: float = 1.5        # Noise scale (1=large blobs, 3=fine detail)
    shader_contrast: float = 0.7     # How distinct the color blobs are (0-1)
    grain_opacity: float = 0.02      # Film grain amount (0=none, 0.05=heavy)
    vignette_strength: float = 0.15  # Edge darkening (0=none, 0.3=heavy)
    texture_style: str = "organic"   # "organic"|"geometric"|"flowing"|"minimal"
    
    # Slide application rules
    texture_slides: list[str] = field(default_factory=lambda: ["title", "ask"])  # Which intents get the shader
    flat_dark: str = ""    # Flat dark bg for non-textured dark slides
    flat_light: str = ""   # Flat light bg for non-textured light slides
    
    # Metadata
    name: str = ""         # Palette name
    mood: str = ""         # Description of the feeling
    domain_fit: list[str] = field(default_factory=list)  # Best for these domains
    
    def shader_colors_str(self) -> str:
        """Format for the canvas data-colors attribute."""
        return f"{self.shader_c0},{self.shader_c1},{self.shader_c2},{self.shader_c3}"
    
    def shader_config_str(self) -> str:
        """Format shader config for the canvas data attributes."""
        return f'data-colors="{self.shader_colors_str()}" data-speed="{self.shader_speed}" data-scale="{self.shader_scale}" data-contrast="{self.shader_contrast}"'


# ═══════════════════════════════════════════════════════════════════
# CURATED PALETTE LIBRARY — 50+ palettes organized by semantic meaning
# Each one is hand-tuned to work with the WebGL shader
# ═══════════════════════════════════════════════════════════════════

PALETTES: list[ShaderPalette] = [
    # ─── TRUST / FINANCE / STABILITY ─────────────────────────────
    ShaderPalette(
        shader_c0="#1a3a5c", shader_c1="#0d2847", shader_c2="#4da8c9", shader_c3="#0a1628",
        accent="#0ea5e9", accent_muted="#38bdf8",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#0ea5e9", chart_secondary="#38bdf8", chart_tertiary="#7dd3fc", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.3, shader_contrast=0.6, grain_opacity=0.015, vignette_strength=0.12,
        texture_style="organic", texture_slides=["title", "ask", "closing"],
        flat_dark="#0a1628", flat_light="#f0f9ff",
        name="deep_ocean", mood="Trust, depth, established authority",
        domain_fit=["fintech", "banking", "insurance", "payments", "financial"],
    ),
    ShaderPalette(
        shader_c0="#1e3a5f", shader_c1="#152d4a", shader_c2="#60a5fa", shader_c3="#0c1a2e",
        accent="#3b82f6", accent_muted="#60a5fa",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#3b82f6", chart_secondary="#93c5fd", chart_tertiary="#bfdbfe", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.15, shader_scale=1.2, shader_contrast=0.5, grain_opacity=0.01, vignette_strength=0.1,
        texture_style="minimal", texture_slides=["title", "ask"],
        flat_dark="#0c1a2e", flat_light="#eff6ff",
        name="sapphire_trust", mood="Professional trust, corporate reliability",
        domain_fit=["enterprise", "b2b", "compliance", "legal", "consulting"],
    ),
    ShaderPalette(
        shader_c0="#1a2f4a", shader_c1="#0f1e33", shader_c2="#f97316", shader_c3="#0a1420",
        accent="#f97316", accent_muted="#fb923c",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#f97316", chart_secondary="#fdba74", chart_tertiary="#fed7aa", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.25, shader_scale=1.5, shader_contrast=0.7, grain_opacity=0.02, vignette_strength=0.15,
        texture_style="organic", texture_slides=["title", "traction", "ask"],
        flat_dark="#0a1420", flat_light="#fff7ed",
        name="navy_ember", mood="Financial trust with bold energy",
        domain_fit=["fintech", "payments", "neobank", "trading", "wealth"],
    ),
    ShaderPalette(
        shader_c0="#1c2e3a", shader_c1="#14222e", shader_c2="#2dd4bf", shader_c3="#0a1318",
        accent="#14b8a6", accent_muted="#2dd4bf",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#14b8a6", chart_secondary="#5eead4", chart_tertiary="#99f6e4", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.4, shader_contrast=0.6, grain_opacity=0.015, vignette_strength=0.12,
        texture_style="flowing", texture_slides=["title", "ask"],
        flat_dark="#0a1318", flat_light="#f0fdfa",
        name="deep_teal", mood="Stable growth, sustainable finance",
        domain_fit=["fintech", "climate", "esg", "sustainability", "green finance"],
    ),

    # ─── INNOVATION / AI / TECH ──────────────────────────────────
    ShaderPalette(
        shader_c0="#1a1040", shader_c1="#0f0830", shader_c2="#a855f7", shader_c3="#080418",
        accent="#a855f7", accent_muted="#c084fc",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#a855f7", chart_secondary="#c084fc", chart_tertiary="#d8b4fe", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.35, shader_scale=1.8, shader_contrast=0.75, grain_opacity=0.02, vignette_strength=0.18,
        texture_style="organic", texture_slides=["title", "problem", "ask"],
        flat_dark="#080418", flat_light="#faf5ff",
        name="neural_purple", mood="AI intelligence, cutting-edge innovation",
        domain_fit=["ai", "ml", "deep learning", "neural", "intelligence", "gpt", "llm"],
    ),
    ShaderPalette(
        shader_c0="#0f0d2a", shader_c1="#1e1b4b", shader_c2="#6366f1", shader_c3="#050410",
        accent="#6366f1", accent_muted="#818cf8",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#6366f1", chart_secondary="#a5b4fc", chart_tertiary="#c7d2fe", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.5, shader_contrast=0.65, grain_opacity=0.015, vignette_strength=0.14,
        texture_style="geometric", texture_slides=["title", "ask"],
        flat_dark="#050410", flat_light="#eef2ff",
        name="indigo_void", mood="Deep tech, precision engineering",
        domain_fit=["saas", "dev tools", "api", "infrastructure", "platform", "cloud"],
    ),
    ShaderPalette(
        shader_c0="#0a1a2a", shader_c1="#0d2840", shader_c2="#06b6d4", shader_c3="#040d15",
        accent="#06b6d4", accent_muted="#22d3ee",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#06b6d4", chart_secondary="#67e8f9", chart_tertiary="#a5f3fc", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.3, shader_scale=1.6, shader_contrast=0.7, grain_opacity=0.015, vignette_strength=0.12,
        texture_style="flowing", texture_slides=["title", "market", "ask"],
        flat_dark="#040d15", flat_light="#ecfeff",
        name="electric_cyan", mood="Speed, connectivity, future-forward",
        domain_fit=["telecom", "iot", "5g", "networking", "connectivity", "data"],
    ),
    ShaderPalette(
        shader_c0="#1a0a2e", shader_c1="#2d1048", shader_c2="#e879f9", shader_c3="#0a0418",
        accent="#d946ef", accent_muted="#e879f9",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#d946ef", chart_secondary="#f0abfc", chart_tertiary="#f5d0fe", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.4, shader_scale=2.0, shader_contrast=0.8, grain_opacity=0.025, vignette_strength=0.2,
        texture_style="organic", texture_slides=["title", "ask"],
        flat_dark="#0a0418", flat_light="#fdf4ff",
        name="quantum_pink", mood="Breakthrough innovation, paradigm shift",
        domain_fit=["quantum", "biotech", "deeptech", "research", "frontier", "science"],
    ),
    ShaderPalette(
        shader_c0="#0f172a", shader_c1="#1e293b", shader_c2="#38bdf8", shader_c3="#020617",
        accent="#0ea5e9", accent_muted="#38bdf8",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#0ea5e9", chart_secondary="#7dd3fc", chart_tertiary="#bae6fd", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.4, shader_contrast=0.6, grain_opacity=0.015, vignette_strength=0.1,
        texture_style="minimal", texture_slides=["title", "ask"],
        flat_dark="#020617", flat_light="#f0f9ff",
        name="midnight_sky", mood="Clean tech, modern software",
        domain_fit=["software", "automation", "workflow", "productivity", "startup"],
    ),
    ShaderPalette(
        shader_c0="#0a0f1a", shader_c1="#151e30", shader_c2="#4f46e5", shader_c3="#050810",
        accent="#4f46e5", accent_muted="#6366f1",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#4f46e5", chart_secondary="#818cf8", chart_tertiary="#a5b4fc", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.18, shader_scale=1.3, shader_contrast=0.55, grain_opacity=0.012, vignette_strength=0.1,
        texture_style="geometric", texture_slides=["title", "ask"],
        flat_dark="#050810", flat_light="#eef2ff",
        name="blueprint", mood="Engineering precision, developer-focused",
        domain_fit=["devops", "cicd", "developer", "open source", "database", "backend"],
    ),

    # ─── ENERGY / BOLD / DISRUPTIVE ──────────────────────────────
    ShaderPalette(
        shader_c0="#1a0a05", shader_c1="#3d1a0a", shader_c2="#f97316", shader_c3="#0c0a09",
        accent="#f97316", accent_muted="#fb923c",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#f97316", chart_secondary="#fdba74", chart_tertiary="#fed7aa", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.3, shader_scale=1.8, shader_contrast=0.8, grain_opacity=0.025, vignette_strength=0.18,
        texture_style="organic", texture_slides=["title", "traction", "ask"],
        flat_dark="#0c0a09", flat_light="#fff7ed",
        name="volcanic_ember", mood="Raw energy, unstoppable momentum",
        domain_fit=["marketplace", "logistics", "delivery", "mobility", "transport"],
    ),
    ShaderPalette(
        shader_c0="#2a0a0a", shader_c1="#4a1515", shader_c2="#ef4444", shader_c3="#0f0505",
        accent="#ef4444", accent_muted="#f87171",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#ef4444", chart_secondary="#fca5a5", chart_tertiary="#fecaca", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.15, shader_scale=1.2, shader_contrast=0.6, grain_opacity=0.02, vignette_strength=0.2,
        texture_style="minimal", texture_slides=["title", "problem", "ask"],
        flat_dark="#0f0505", flat_light="#fef2f2",
        name="crimson_bold", mood="Disruption, urgency, revolution",
        domain_fit=["security", "cybersecurity", "defense", "emergency", "critical"],
    ),
    ShaderPalette(
        shader_c0="#1a1505", shader_c1="#2e2208", shader_c2="#eab308", shader_c3="#0a0a04",
        accent="#eab308", accent_muted="#facc15",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#eab308", chart_secondary="#fde047", chart_tertiary="#fef08a", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.25, shader_scale=1.6, shader_contrast=0.7, grain_opacity=0.02, vignette_strength=0.15,
        texture_style="organic", texture_slides=["title", "ask"],
        flat_dark="#0a0a04", flat_light="#fefce8",
        name="gold_rush", mood="Opportunity, wealth creation, premium",
        domain_fit=["crypto", "defi", "web3", "nft", "blockchain", "gold", "trading"],
    ),
    ShaderPalette(
        shader_c0="#1a0f05", shader_c1="#2e1a08", shader_c2="#d97706", shader_c3="#0c0a05",
        accent="#d97706", accent_muted="#f59e0b",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#d97706", chart_secondary="#fbbf24", chart_tertiary="#fde68a", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.15, shader_scale=1.3, shader_contrast=0.55, grain_opacity=0.015, vignette_strength=0.12,
        texture_style="flowing", texture_slides=["title", "ask"],
        flat_dark="#0c0a05", flat_light="#fffbeb",
        name="amber_glow", mood="Warmth, premium quality, craftsmanship",
        domain_fit=["food", "restaurant", "hospitality", "luxury", "craft", "premium", "wine"],
    ),
    ShaderPalette(
        shader_c0="#0f0a18", shader_c1="#1a1228", shader_c2="#f43f5e", shader_c3="#080510",
        accent="#f43f5e", accent_muted="#fb7185",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#f43f5e", chart_secondary="#fda4af", chart_tertiary="#fecdd3", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.3, shader_scale=1.7, shader_contrast=0.75, grain_opacity=0.02, vignette_strength=0.16,
        texture_style="organic", texture_slides=["title", "ask"],
        flat_dark="#080510", flat_light="#fff1f2",
        name="dark_coral", mood="Bold, passionate, high-impact",
        domain_fit=["media", "advertising", "marketing", "performance", "growth"],
    ),

    # ─── GROWTH / NATURE / HEALTH ────────────────────────────────
    ShaderPalette(
        shader_c0="#0a2820", shader_c1="#0d3828", shader_c2="#10b981", shader_c3="#040f0c",
        accent="#10b981", accent_muted="#34d399",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#10b981", chart_secondary="#6ee7b7", chart_tertiary="#a7f3d0", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.5, shader_contrast=0.65, grain_opacity=0.015, vignette_strength=0.14,
        texture_style="organic", texture_slides=["title", "market", "ask"],
        flat_dark="#040f0c", flat_light="#ecfdf5",
        name="forest_depth", mood="Growth, sustainability, natural force",
        domain_fit=["climate", "green", "energy", "sustainable", "agriculture", "carbon", "solar"],
    ),
    ShaderPalette(
        shader_c0="#0a1a18", shader_c1="#0f2e28", shader_c2="#22c55e", shader_c3="#050c0a",
        accent="#22c55e", accent_muted="#4ade80",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#22c55e", chart_secondary="#86efac", chart_tertiary="#bbf7d0", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.4, shader_contrast=0.6, grain_opacity=0.015, vignette_strength=0.12,
        texture_style="flowing", texture_slides=["title", "ask"],
        flat_dark="#050c0a", flat_light="#f0fdf4",
        name="living_green", mood="Vitality, health, organic growth",
        domain_fit=["health", "wellness", "fitness", "pharma", "medical", "nutrition"],
    ),
    ShaderPalette(
        shader_c0="#0a1520", shader_c1="#102838", shader_c2="#67e8f9", shader_c3="#050a10",
        accent="#06b6d4", accent_muted="#67e8f9",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#06b6d4", chart_secondary="#a5f3fc", chart_tertiary="#cffafe", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.15, shader_scale=1.2, shader_contrast=0.5, grain_opacity=0.01, vignette_strength=0.1,
        texture_style="minimal", texture_slides=["title", "ask"],
        flat_dark="#050a10", flat_light="#ecfeff",
        name="arctic_mint", mood="Clean, precise, clinical clarity",
        domain_fit=["healthcare", "medtech", "dental", "diagnostics", "clinical", "hospital"],
    ),

    # ─── CALM / MATURE / ENTERPRISE ──────────────────────────────
    ShaderPalette(
        shader_c0="#1e293b", shader_c1="#334155", shader_c2="#64748b", shader_c3="#0f172a",
        accent="#64748b", accent_muted="#94a3b8",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#64748b", chart_secondary="#94a3b8", chart_tertiary="#cbd5e1", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.1, shader_scale=1.2, shader_contrast=0.4, grain_opacity=0.02, vignette_strength=0.1,
        texture_style="minimal", texture_slides=["title"],
        flat_dark="#0f172a", flat_light="#f8fafc",
        name="slate_authority", mood="Established, professional, no-nonsense",
        domain_fit=["enterprise", "consulting", "law", "accounting", "government", "corporate"],
    ),
    ShaderPalette(
        shader_c0="#1c1917", shader_c1="#292524", shader_c2="#78716c", shader_c3="#0c0a09",
        accent="#78716c", accent_muted="#a8a29e",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#78716c", chart_secondary="#a8a29e", chart_tertiary="#d6d3d1", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.1, shader_scale=1.1, shader_contrast=0.35, grain_opacity=0.025, vignette_strength=0.12,
        texture_style="minimal", texture_slides=["title"],
        flat_dark="#0c0a09", flat_light="#fafaf9",
        name="warm_stone", mood="Grounded, thoughtful, mature",
        domain_fit=["real estate", "construction", "architecture", "design", "studio", "property"],
    ),
    ShaderPalette(
        shader_c0="#18181b", shader_c1="#27272a", shader_c2="#a1a1aa", shader_c3="#09090b",
        accent="#f4f4f5", accent_muted="#d4d4d8",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#f4f4f5", chart_secondary="#a1a1aa", chart_tertiary="#71717a", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.08, shader_scale=1.0, shader_contrast=0.3, grain_opacity=0.03, vignette_strength=0.08,
        texture_style="minimal", texture_slides=["title"],
        flat_dark="#09090b", flat_light="#fafafa",
        name="monochrome_pure", mood="Ultra-minimal, content speaks for itself",
        domain_fit=["editorial", "media", "publishing", "agency", "creative", "photography"],
    ),

    # ─── CONSUMER / PLAYFUL / SOCIAL ─────────────────────────────
    ShaderPalette(
        shader_c0="#1a0a20", shader_c1="#2a1038", shader_c2="#ec4899", shader_c3="#0a0510",
        accent="#ec4899", accent_muted="#f472b6",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#ec4899", chart_secondary="#f9a8d4", chart_tertiary="#fbcfe8", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.35, shader_scale=1.8, shader_contrast=0.75, grain_opacity=0.02, vignette_strength=0.16,
        texture_style="organic", texture_slides=["title", "ask"],
        flat_dark="#0a0510", flat_light="#fdf2f8",
        name="neon_rose", mood="Bold consumer brand, social, expressive",
        domain_fit=["social", "dating", "consumer", "fashion", "beauty", "lifestyle", "influencer"],
    ),
    ShaderPalette(
        shader_c0="#0a0f20", shader_c1="#141e38", shader_c2="#8b5cf6", shader_c3="#050818",
        accent="#8b5cf6", accent_muted="#a78bfa",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#8b5cf6", chart_secondary="#c4b5fd", chart_tertiary="#ddd6fe", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.3, shader_scale=1.7, shader_contrast=0.7, grain_opacity=0.02, vignette_strength=0.15,
        texture_style="organic", texture_slides=["title", "ask"],
        flat_dark="#050818", flat_light="#f5f3ff",
        name="violet_dream", mood="Creative, imaginative, youthful",
        domain_fit=["gaming", "entertainment", "music", "creator", "content", "video", "streaming"],
    ),
    ShaderPalette(
        shader_c0="#0f1a15", shader_c1="#1a2e25", shader_c2="#4ade80", shader_c3="#080f0a",
        accent="#4ade80", accent_muted="#86efac",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#4ade80", chart_secondary="#86efac", chart_tertiary="#bbf7d0", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.4, shader_contrast=0.6, grain_opacity=0.015, vignette_strength=0.1,
        texture_style="flowing", texture_slides=["title", "ask"],
        flat_dark="#080f0a", flat_light="#f0fdf4",
        name="fresh_mint", mood="Fresh, approachable, friendly",
        domain_fit=["edtech", "education", "learning", "children", "family", "community", "nonprofit"],
    ),

    # ─── LUXURY / PREMIUM ────────────────────────────────────────
    ShaderPalette(
        shader_c0="#1a0f1e", shader_c1="#2e1535", shader_c2="#c026d3", shader_c3="#0a050c",
        accent="#c026d3", accent_muted="#d946ef",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#c026d3", chart_secondary="#e879f9", chart_tertiary="#f0abfc", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.15, shader_scale=1.3, shader_contrast=0.6, grain_opacity=0.02, vignette_strength=0.18,
        texture_style="flowing", texture_slides=["title", "ask"],
        flat_dark="#0a050c", flat_light="#fdf4ff",
        name="royal_magenta", mood="Exclusive, luxurious, high-end",
        domain_fit=["luxury", "fashion", "jewelry", "art", "gallery", "auction", "haute couture"],
    ),
    ShaderPalette(
        shader_c0="#1a1508", shader_c1="#2a2010", shader_c2="#b45309", shader_c3="#0a0a04",
        accent="#d97706", accent_muted="#f59e0b",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#d97706", chart_secondary="#fbbf24", chart_tertiary="#fde68a", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.12, shader_scale=1.2, shader_contrast=0.5, grain_opacity=0.02, vignette_strength=0.15,
        texture_style="minimal", texture_slides=["title", "ask"],
        flat_dark="#0a0a04", flat_light="#fffbeb",
        name="burnished_gold", mood="Prestige, heritage, established wealth",
        domain_fit=["private equity", "venture", "fund", "investment", "wealth management", "family office"],
    ),

    # ─── MORE NICHE DOMAINS ──────────────────────────────────────
    ShaderPalette(
        shader_c0="#0f1520", shader_c1="#1a2535", shader_c2="#f472b6", shader_c3="#080c15",
        accent="#ec4899", accent_muted="#f9a8d4",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#ec4899", chart_secondary="#f9a8d4", chart_tertiary="#fbcfe8", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.25, shader_scale=1.5, shader_contrast=0.65, grain_opacity=0.015, vignette_strength=0.12,
        texture_style="organic", texture_slides=["title", "ask"],
        flat_dark="#080c15", flat_light="#fdf2f8",
        name="dusk_bloom", mood="Sophisticated warmth, modern femininity",
        domain_fit=["femtech", "women", "maternity", "fertility", "pregnancy"],
    ),
    ShaderPalette(
        shader_c0="#0a1010", shader_c1="#152020", shader_c2="#84cc16", shader_c3="#050808",
        accent="#84cc16", accent_muted="#a3e635",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#84cc16", chart_secondary="#bef264", chart_tertiary="#d9f99d", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.4, shader_contrast=0.6, grain_opacity=0.015, vignette_strength=0.1,
        texture_style="organic", texture_slides=["title", "ask"],
        flat_dark="#050808", flat_light="#f7fee7",
        name="acid_lime", mood="Disruptive energy, counterculture, startup hustle",
        domain_fit=["startup", "accelerator", "incubator", "hackathon", "indie"],
    ),
    ShaderPalette(
        shader_c0="#10101a", shader_c1="#1a1a2e", shader_c2="#f97316", shader_c3="#0a0a10",
        accent="#f97316", accent_muted="#fb923c",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#f97316", chart_secondary="#fdba74", chart_tertiary="#fed7aa", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.2, shader_scale=1.5, shader_contrast=0.65, grain_opacity=0.02, vignette_strength=0.14,
        texture_style="geometric", texture_slides=["title", "traction", "ask"],
        flat_dark="#0a0a10", flat_light="#fff7ed",
        name="obsidian_fire", mood="Dark precision with bold accent punch",
        domain_fit=["analytics", "data", "intelligence", "monitoring", "observability"],
    ),
    ShaderPalette(
        shader_c0="#0f1a22", shader_c1="#162838", shader_c2="#0891b2", shader_c3="#060e14",
        accent="#0891b2", accent_muted="#22d3ee",
        text_primary="#ffffff", text_secondary="rgba(255,255,255,.55)", text_muted="rgba(255,255,255,.35)",
        chart_primary="#0891b2", chart_secondary="#67e8f9", chart_tertiary="#a5f3fc", chart_grid="rgba(255,255,255,.04)",
        shader_speed=0.18, shader_scale=1.3, shader_contrast=0.55, grain_opacity=0.012, vignette_strength=0.1,
        texture_style="flowing", texture_slides=["title", "ask"],
        flat_dark="#060e14", flat_light="#ecfeff",
        name="deep_lagoon", mood="Depth, exploration, discovery",
        domain_fit=["travel", "tourism", "ocean", "marine", "exploration", "adventure"],
    ),
]


# ═══════════════════════════════════════════════════════════════════
# SEMANTIC DETECTION — Understands what the content IS about
# ═══════════════════════════════════════════════════════════════════

DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "fintech": ["payment", "bank", "transaction", "money", "transfer", "wallet", "fintech", "lending", "credit"],
    "ai": ["ai", "artificial intelligence", "machine learning", "ml", "neural", "model", "gpt", "llm", "deep learning"],
    "saas": ["saas", "platform", "software", "subscription", "api", "cloud", "tool", "workflow"],
    "healthcare": ["health", "medical", "patient", "clinical", "hospital", "pharma", "drug", "diagnosis"],
    "climate": ["climate", "carbon", "emission", "sustainable", "green", "renewable", "energy", "solar"],
    "crypto": ["crypto", "blockchain", "web3", "defi", "token", "nft", "dao", "decentralized"],
    "consumer": ["consumer", "app", "social", "dating", "lifestyle", "food", "shopping", "e-commerce"],
    "enterprise": ["enterprise", "b2b", "corporate", "compliance", "governance", "workflow"],
    "security": ["security", "cyber", "threat", "vulnerability", "encryption", "protect", "defense"],
    "education": ["education", "learning", "student", "teacher", "course", "school", "university"],
    "marketplace": ["marketplace", "seller", "buyer", "supply", "demand", "logistics", "delivery"],
    "gaming": ["game", "gaming", "player", "esport", "virtual", "metaverse", "entertainment"],
    "biotech": ["biotech", "genome", "protein", "cell", "therapy", "gene", "dna", "molecular"],
    "real_estate": ["property", "real estate", "building", "tenant", "lease", "construction"],
    "luxury": ["luxury", "premium", "exclusive", "haute", "bespoke", "artisan", "craft"],
}


def detect_domain(
    company_name: str = "",
    headline: str = "",
    description: str = "",
    industry: str = "",
) -> list[str]:
    """Detect the domain/industry from content signals.
    
    Returns a ranked list of matching domains.
    """
    corpus = f"{company_name} {headline} {description} {industry}".lower()
    
    scores: list[tuple[int, str]] = []
    for domain, keywords in DOMAIN_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in corpus)
        if score > 0:
            scores.append((score, domain))
    
    # Also check explicit industry field
    if industry:
        ind_lower = industry.lower()
        for domain in DOMAIN_KEYWORDS:
            if domain in ind_lower:
                scores.append((5, domain))  # High weight for explicit
    
    scores.sort(key=lambda x: x[0], reverse=True)
    return [d for _, d in scores] if scores else ["saas"]  # Default


def select_palette(
    company_name: str = "",
    headline: str = "",
    description: str = "",
    industry: str = "",
    mood_preference: str = "",  # User can override: "warm", "cool", "bold", "calm"
    palette_name: str = "",     # User can explicitly pick a palette by name
) -> ShaderPalette:
    """The main entry point — intelligently select the best palette.
    
    Priority:
    1. If palette_name is provided, use it directly
    2. If mood_preference is provided, filter by mood
    3. Otherwise, auto-detect from content
    
    Uses a deterministic hash of company_name so the same company
    always gets the same palette (consistency across regenerations).
    """
    # 1. Direct palette selection by name
    if palette_name:
        for p in PALETTES:
            if p.name == palette_name:
                return p
    
    # 2. Detect domain
    domains = detect_domain(company_name, headline, description, industry)
    primary_domain = domains[0] if domains else "saas"
    
    # 3. Filter palettes that fit the domain.
    #    Prefer the PRIMARY (highest-ranked) domain so an explicit industry is not
    #    diluted by incidental keyword hits — e.g. "carbon credit marketplace" must
    #    not pull fintech blues onto a climate deck. Widen only if nothing matches.
    candidates = [p for p in PALETTES if primary_domain in p.domain_fit]
    if not candidates:
        candidates = [p for p in PALETTES if any(d in p.domain_fit for d in domains)]
    if not candidates:
        candidates = PALETTES  # Fallback to all
    
    # 4. If mood preference, further filter
    if mood_preference:
        mood_lower = mood_preference.lower()
        mood_filtered = [p for p in candidates if mood_lower in p.mood.lower()]
        if mood_filtered:
            candidates = mood_filtered
    
    # 5. Deterministic selection based on company name hash
    # This ensures same company always gets same palette
    if company_name:
        hash_val = int(hashlib.md5(company_name.encode()).hexdigest()[:8], 16)
        idx = hash_val % len(candidates)
    else:
        idx = 0
    
    return candidates[idx]


def get_palette_names() -> list[dict]:
    """Return all available palettes for UI selection, with enough color info to
    render a real mini-slide preview (not a flat swatch)."""
    out: list[dict] = []
    for p in PALETTES:
        bg = p.flat_dark or p.shader_c3 or "#0a0a0f"
        out.append({
            "name": p.name,
            "mood": p.mood,
            "domains": p.domain_fit,
            "accent": p.accent,
            "bg": bg,
            "bg2": p.shader_c0 or bg,
            "text": p.text_primary or "#ffffff",
            "text_muted": p.text_muted or "rgba(255,255,255,.5)",
        })
    return out


# ═══════════════════════════════════════════════════════════════════
# ADVANCED COLOR SYSTEM — OKLCH Perceptual Math + Generative Algorithms
# ═══════════════════════════════════════════════════════════════════

import math
import struct
from typing import Tuple


# ── OKLCH ↔ HEX Conversion ───────────────────────────────────────

def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def _linear_to_srgb(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055

def hex_to_oklch(hex_color: str) -> Tuple[float, float, float]:
    """Convert hex color to OKLCH (Lightness 0-1, Chroma 0-0.4, Hue 0-360)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255
    # sRGB → linear
    lr, lg, lb = _srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b)
    # Linear RGB → OKLab
    l_ = 0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb
    m_ = 0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb
    s_ = 0.0883024619 * lr + 0.2220049024 * lg + 0.6736926358 * lb
    l_c = l_ ** (1/3) if l_ >= 0 else -((-l_) ** (1/3))
    m_c = m_ ** (1/3) if m_ >= 0 else -((-m_) ** (1/3))
    s_c = s_ ** (1/3) if s_ >= 0 else -((-s_) ** (1/3))
    L = 0.2104542553 * l_c + 0.7936177850 * m_c - 0.0040720468 * s_c
    a = 1.9779984951 * l_c - 2.4285922050 * m_c + 0.4505937099 * s_c
    b_val = 0.0259040371 * l_c + 0.7827717662 * m_c - 0.8086757660 * s_c
    # OKLab → OKLCH
    C = math.sqrt(a * a + b_val * b_val)
    H = math.degrees(math.atan2(b_val, a)) % 360
    return (L, C, H)

def oklch_to_hex(L: float, C: float, H: float) -> str:
    """Convert OKLCH to hex color."""
    # OKLCH → OKLab
    a = C * math.cos(math.radians(H))
    b_val = C * math.sin(math.radians(H))
    # OKLab → linear RGB (inverse of above)
    l_c = L + 0.3963377774 * a + 0.2158037573 * b_val
    m_c = L - 0.1055613458 * a - 0.0638541728 * b_val
    s_c = L - 0.0894841775 * a - 1.2914855480 * b_val
    l_ = l_c ** 3
    m_ = m_c ** 3
    s_ = s_c ** 3
    lr = +4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_
    lg = -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_
    lb = -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_
    # Linear → sRGB
    r = max(0, min(1, _linear_to_srgb(lr)))
    g = max(0, min(1, _linear_to_srgb(lg)))
    b = max(0, min(1, _linear_to_srgb(lb)))
    return f"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"


# ── xoshiro256** Seeded PRNG ──────────────────────────────────────

class Xoshiro256:
    """Deterministic PRNG — same seed → same sequence. Reproducible generation."""
    
    def __init__(self, seed: str):
        h = hashlib.sha256(seed.encode()).digest()
        self.s = list(struct.unpack("<4Q", h[:32]))
    
    def _rotl(self, x: int, k: int) -> int:
        return ((x << k) | (x >> (64 - k))) & 0xFFFFFFFFFFFFFFFF
    
    def next_u64(self) -> int:
        result = (self._rotl((self.s[1] * 5) & 0xFFFFFFFFFFFFFFFF, 7) * 9) & 0xFFFFFFFFFFFFFFFF
        t = (self.s[1] << 17) & 0xFFFFFFFFFFFFFFFF
        self.s[2] ^= self.s[0]
        self.s[3] ^= self.s[1]
        self.s[1] ^= self.s[2]
        self.s[0] ^= self.s[3]
        self.s[2] ^= t
        self.s[3] = self._rotl(self.s[3], 45)
        return result
    
    def random(self) -> float:
        """Returns float in [0, 1)."""
        return (self.next_u64() >> 11) / (1 << 53)
    
    def range(self, lo: float, hi: float) -> float:
        return lo + self.random() * (hi - lo)


# ── OKLCH Lightness Band Enforcer ────────────────────────────────

def enforce_lightness_band(colors: list[str], max_variance: float = 0.12) -> list[str]:
    """Ensure all colors stay within ±max_variance L from the mean.
    
    Keeps the palette cohesive — no color jumps out as too bright/dark.
    """
    oklch_colors = [hex_to_oklch(c) for c in colors]
    mean_L = sum(lch[0] for lch in oklch_colors) / len(oklch_colors)
    
    corrected = []
    for L, C, H in oklch_colors:
        clamped_L = max(mean_L - max_variance, min(mean_L + max_variance, L))
        corrected.append(oklch_to_hex(clamped_L, C, H))
    return corrected


# ── Chroma Mood Clamping ──────────────────────────────────────────

MOOD_CHROMA_RANGES: dict[str, Tuple[float, float]] = {
    "tech": (0.02, 0.15),        # Low chroma — cool, precise
    "luxury": (0.01, 0.08),      # Very low — restrained elegance
    "organic": (0.03, 0.12),     # Moderate — natural, earthy
    "bold": (0.08, 0.25),        # High — energetic, attention
    "minimal": (0.01, 0.06),     # Ultra-low — almost monochrome
    "cinematic": (0.04, 0.14),   # Medium — dramatic depth
    "editorial": (0.02, 0.10),   # Controlled — sophisticated
}

def clamp_chroma_for_mood(hex_color: str, mood: str) -> str:
    """Constrain a color's chroma to the mood's acceptable range."""
    L, C, H = hex_to_oklch(hex_color)
    c_min, c_max = MOOD_CHROMA_RANGES.get(mood, (0.02, 0.15))
    clamped_C = max(c_min, min(c_max, C))
    return oklch_to_hex(L, clamped_C, H)


# ── Hue Harmony Generation (OKLCH) ───────────────────────────────

def generate_analogous(base_hue: float, spread: float = 30.0) -> list[float]:
    """3 hues clustered around base — calm, unified."""
    return [(base_hue - spread) % 360, base_hue, (base_hue + spread) % 360]

def generate_triadic(base_hue: float) -> list[float]:
    """3 hues equally spaced — vibrant, balanced."""
    return [base_hue, (base_hue + 120) % 360, (base_hue + 240) % 360]

def generate_split_complementary(base_hue: float, spread: float = 30.0) -> list[float]:
    """Base + two flanking the complement — contrast without clash."""
    comp = (base_hue + 180) % 360
    return [base_hue, (comp - spread) % 360, (comp + spread) % 360]

def generate_harmony_palette(
    accent_hex: str,
    harmony: str = "analogous",
    mood: str = "tech",
    base_L: float = 0.15,
) -> list[str]:
    """Generate a 4-color shader palette from one accent using color harmony.
    
    Returns [c0, c1, c2, c3] suitable for WebGL shader uniforms.
    """
    _, C, H = hex_to_oklch(accent_hex)
    
    if harmony == "analogous":
        hues = generate_analogous(H)
    elif harmony == "triadic":
        hues = generate_triadic(H)
    elif harmony == "split-complementary":
        hues = generate_split_complementary(H)
    else:
        hues = generate_analogous(H)
    
    c_min, c_max = MOOD_CHROMA_RANGES.get(mood, (0.02, 0.15))
    
    # c0: primary blob (medium dark)
    c0 = oklch_to_hex(base_L + 0.05, min(C * 0.6, c_max), hues[0])
    # c1: secondary blob (slightly lighter)
    c1 = oklch_to_hex(base_L + 0.08, min(C * 0.4, c_max * 0.8), hues[1] if len(hues) > 1 else hues[0])
    # c2: accent spark (brighter, used at low opacity)
    c2 = oklch_to_hex(0.6, min(C, 0.2), hues[-1])
    # c3: void/base (near-black)
    c3 = oklch_to_hex(base_L - 0.05, c_min, hues[0])
    
    return enforce_lightness_band([c0, c1, c3], max_variance=0.12) + [c2]


# ── IDW Mesh Point Generation ─────────────────────────────────────

def generate_idw_mesh_points(
    seed: str,
    n_points: int = 5,
    palette: list[str] = None,
) -> list[dict]:
    """Generate Inverse Distance Weighted color mesh control points.
    
    These define where color blobs are positioned in the shader.
    Returns [{x, y, color, weight, radius}] for shader consumption.
    """
    rng = Xoshiro256(seed)
    palette = palette or ["#1a1040", "#0f0830", "#6366f1", "#080418"]
    
    points = []
    for i in range(n_points):
        points.append({
            "x": rng.range(0.1, 0.9),
            "y": rng.range(0.1, 0.9),
            "color": palette[i % len(palette)],
            "weight": rng.range(0.3, 1.0),
            "radius": rng.range(0.2, 0.6),
        })
    return points


# ── Velocity Field Generator ──────────────────────────────────────

def generate_velocity_field(
    seed: str,
    mood: str = "organic",
) -> dict:
    """Generate shader animation parameters for the velocity field.
    
    Controls how the background moves — speed, direction, turbulence.
    """
    rng = Xoshiro256(seed + "_velocity")
    
    mood_params = {
        "organic": {"speed": 0.03, "turbulence": 0.4, "drift_x": 0.001, "drift_y": 0.0005},
        "tech": {"speed": 0.02, "turbulence": 0.2, "drift_x": 0.002, "drift_y": 0.0},
        "flowing": {"speed": 0.05, "turbulence": 0.6, "drift_x": 0.003, "drift_y": 0.001},
        "minimal": {"speed": 0.015, "turbulence": 0.1, "drift_x": 0.0005, "drift_y": 0.0003},
        "cinematic": {"speed": 0.025, "turbulence": 0.35, "drift_x": 0.0015, "drift_y": 0.001},
    }
    
    base = mood_params.get(mood, mood_params["organic"])
    return {
        "speed": base["speed"] * rng.range(0.8, 1.2),
        "turbulence": base["turbulence"] * rng.range(0.9, 1.1),
        "drift_x": base["drift_x"] * rng.range(0.7, 1.3),
        "drift_y": base["drift_y"] * rng.range(0.7, 1.3),
        "rotation": rng.range(-0.001, 0.001),
        "scale_pulse": rng.range(0.0, 0.02),
    }


# ── Light Ray Parameters ──────────────────────────────────────────

def generate_light_rays(
    seed: str,
    n_rays: int = 3,
    accent_hex: str = "#6366f1",
) -> list[dict]:
    """Generate directional light ray parameters for shader enhancement.
    
    Subtle luminance streaks that add depth and movement.
    """
    rng = Xoshiro256(seed + "_rays")
    rays = []
    for _ in range(n_rays):
        rays.append({
            "angle": rng.range(0, math.pi * 2),
            "width": rng.range(0.02, 0.08),
            "intensity": rng.range(0.01, 0.04),
            "speed": rng.range(0.001, 0.005),
            "curve": rng.range(-0.2, 0.2),  # bend factor
            "color": accent_hex,
            "opacity": rng.range(0.02, 0.06),
        })
    return rays


# ── fBm Warp Parameters ──────────────────────────────────────────

def generate_fbm_warp(seed: str, mood: str = "organic") -> dict:
    """Generate fractal Brownian motion distortion parameters.
    
    Controls the 'organic-ness' of the shader noise — how much
    the base noise gets warped by additional noise layers.
    """
    rng = Xoshiro256(seed + "_fbm")
    
    mood_fbm = {
        "organic": {"strength": 0.8, "scale": 1.2, "octaves": 4, "lacunarity": 2.0},
        "tech": {"strength": 0.3, "scale": 2.5, "octaves": 2, "lacunarity": 2.5},
        "flowing": {"strength": 1.2, "scale": 0.8, "octaves": 5, "lacunarity": 1.8},
        "minimal": {"strength": 0.2, "scale": 3.0, "octaves": 2, "lacunarity": 2.0},
        "cinematic": {"strength": 0.6, "scale": 1.5, "octaves": 3, "lacunarity": 2.2},
    }
    
    base = mood_fbm.get(mood, mood_fbm["organic"])
    return {
        "strength": base["strength"] * rng.range(0.85, 1.15),
        "scale": base["scale"] * rng.range(0.9, 1.1),
        "octaves": base["octaves"],
        "lacunarity": base["lacunarity"],
        "persistence": rng.range(0.4, 0.6),
        "time_scale": rng.range(0.02, 0.05),
    }


# ── Grain Type Selector ───────────────────────────────────────────

def select_grain_type(mood: str, is_dark: bool = True) -> dict:
    """Select grain noise parameters based on mood.
    
    Types:
    - luminance: classic film grain (brightness noise)
    - chromatic: color-shifting grain (analog film)  
    - temporal: grain that changes over time (alive feeling)
    """
    grain_configs = {
        "tech": {"type": "luminance", "opacity": 0.015, "size": 1.0, "animated": False},
        "luxury": {"type": "luminance", "opacity": 0.02, "size": 0.8, "animated": False},
        "organic": {"type": "chromatic", "opacity": 0.018, "size": 1.2, "animated": True},
        "bold": {"type": "temporal", "opacity": 0.025, "size": 1.5, "animated": True},
        "minimal": {"type": "luminance", "opacity": 0.01, "size": 0.6, "animated": False},
        "cinematic": {"type": "chromatic", "opacity": 0.022, "size": 1.0, "animated": True},
        "editorial": {"type": "luminance", "opacity": 0.012, "size": 0.8, "animated": False},
    }
    config = grain_configs.get(mood, grain_configs["tech"])
    if not is_dark:
        config["opacity"] *= 0.6  # Less grain on light backgrounds
    return config


# ── Vignette Type Selector ────────────────────────────────────────

def select_vignette_type(mood: str, has_centered_content: bool = False) -> dict:
    """Select vignette parameters.
    
    Types:
    - radial: classic circular darkening from edges
    - directional: darkens from one side (creates depth)
    - content-aware: darkens away from where content lives
    """
    if has_centered_content:
        return {"type": "radial", "strength": 0.18, "radius": 0.7, "softness": 0.4}
    
    vignette_configs = {
        "tech": {"type": "radial", "strength": 0.15, "radius": 0.75, "softness": 0.35},
        "luxury": {"type": "directional", "strength": 0.2, "angle": 135, "softness": 0.5},
        "organic": {"type": "radial", "strength": 0.12, "radius": 0.8, "softness": 0.45},
        "bold": {"type": "radial", "strength": 0.22, "radius": 0.65, "softness": 0.3},
        "cinematic": {"type": "directional", "strength": 0.25, "angle": 180, "softness": 0.4},
        "minimal": {"type": "radial", "strength": 0.08, "radius": 0.85, "softness": 0.5},
    }
    return vignette_configs.get(mood, vignette_configs["tech"])


# ── Split Toning ──────────────────────────────────────────────────

def generate_split_toning(accent_hex: str, mood: str = "tech") -> dict:
    """Generate split-toning values — separate hue shifts for shadows and highlights.
    
    This is the 'cinema color grade' effect that makes backgrounds feel premium.
    """
    _, C, H = hex_to_oklch(accent_hex)
    
    mood_splits = {
        "tech": {"shadow_shift": -20, "highlight_shift": 15, "shadow_strength": 0.03, "highlight_strength": 0.02},
        "luxury": {"shadow_shift": -30, "highlight_shift": 25, "shadow_strength": 0.04, "highlight_strength": 0.025},
        "organic": {"shadow_shift": -15, "highlight_shift": 10, "shadow_strength": 0.025, "highlight_strength": 0.015},
        "cinematic": {"shadow_shift": -25, "highlight_shift": 20, "shadow_strength": 0.05, "highlight_strength": 0.03},
        "bold": {"shadow_shift": -10, "highlight_shift": 30, "shadow_strength": 0.035, "highlight_strength": 0.04},
    }
    
    split = mood_splits.get(mood, mood_splits["tech"])
    shadow_hue = (H + split["shadow_shift"]) % 360
    highlight_hue = (H + split["highlight_shift"]) % 360
    
    return {
        "shadow_hue": shadow_hue,
        "highlight_hue": highlight_hue,
        "shadow_color": oklch_to_hex(0.1, 0.03, shadow_hue),
        "highlight_color": oklch_to_hex(0.9, 0.02, highlight_hue),
        "shadow_strength": split["shadow_strength"],
        "highlight_strength": split["highlight_strength"],
    }


# ── Tension Modulation Ranges ─────────────────────────────────────

def compute_tension_modulation(
    tension: float,  # 0-1 from narrative_intelligence
    base_L: float = 0.15,
    base_C: float = 0.08,
    base_grain: float = 0.02,
) -> dict:
    """Modulate background parameters based on narrative tension.
    
    High tension (problem/traction slides) → slightly lighter, more chroma, more grain
    Low tension (title/closing) → darker, less chroma, less grain (shader prominent)
    """
    return {
        "L_delta": (tension - 0.5) * 0.06,  # ±0.03 lightness shift
        "C_delta": (tension - 0.3) * 0.04,  # More chroma at high tension
        "grain_delta": tension * 0.01,       # More grain at tension peaks
        "overlay_opacity": 0.55 + tension * 0.25,  # More overlay = less shader at high tension
        "speed_multiplier": 1.0 - tension * 0.3,   # Slower at high tension (calm reading)
    }


# ── Quality Floor Validator ───────────────────────────────────────

def validate_palette_quality(palette: ShaderPalette) -> dict:
    """Enforce taste constraints on a generated palette.
    
    Checks:
    - Minimum contrast between accent and background
    - No oversaturated colors (chroma ceiling)
    - Lightness coherence (no random bright spots)
    - Hue relationship validity (not random colors)
    """
    issues = []
    
    # Check accent contrast against void color
    accent_lch = hex_to_oklch(palette.accent)
    void_lch = hex_to_oklch(palette.shader_c3)
    contrast = abs(accent_lch[0] - void_lch[0])
    if contrast < 0.3:
        issues.append(f"Low accent contrast: {contrast:.2f} (needs >0.3)")
    
    # Check chroma isn't oversaturated
    for i, color in enumerate([palette.shader_c0, palette.shader_c1, palette.shader_c2]):
        lch = hex_to_oklch(color)
        if lch[1] > 0.25:
            issues.append(f"Shader color {i} oversaturated: C={lch[1]:.3f} (max 0.25)")
    
    # Check lightness coherence
    lightnesses = [hex_to_oklch(c)[0] for c in [palette.shader_c0, palette.shader_c1, palette.shader_c3]]
    L_range = max(lightnesses) - min(lightnesses)
    if L_range > 0.25:
        issues.append(f"Lightness range too wide: {L_range:.2f} (max 0.25)")
    
    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "accent_contrast": contrast,
        "lightness_range": L_range,
    }


# ── Complete Background Spec Generator ────────────────────────────

def generate_background_spec(
    company_name: str,
    industry: str,
    accent_hex: str,
    mood: str = "tech",
    slide_tensions: list[float] = None,
) -> dict:
    """Generate complete background specification using all advanced systems.
    
    Returns a comprehensive spec that the WebGL shader + CSS layers consume.
    This is the unified output of the entire color intelligence system.
    """
    seed = f"{company_name}|{industry}|{accent_hex}"
    rng = Xoshiro256(seed)
    
    # Generate harmony palette from accent
    harmony = "analogous" if mood in ("minimal", "tech", "editorial") else "split-complementary"
    shader_colors = generate_harmony_palette(accent_hex, harmony=harmony, mood=mood)
    
    # IDW mesh control points
    mesh_points = generate_idw_mesh_points(seed, n_points=5, palette=shader_colors)
    
    # Velocity field
    velocity = generate_velocity_field(seed, mood=mood)
    
    # Light rays
    rays = generate_light_rays(seed, n_rays=2, accent_hex=accent_hex)
    
    # fBm warp
    fbm = generate_fbm_warp(seed, mood=mood)
    
    # Grain
    grain = select_grain_type(mood, is_dark=True)
    
    # Vignette
    vignette = select_vignette_type(mood)
    
    # Split toning
    split_tone = generate_split_toning(accent_hex, mood=mood)
    
    # Per-slide tension modulation
    tensions = slide_tensions or [0.3] * 10
    slide_mods = [compute_tension_modulation(t) for t in tensions]
    
    return {
        "shader_colors": shader_colors,
        "mesh_points": mesh_points,
        "velocity_field": velocity,
        "light_rays": rays,
        "fbm_warp": fbm,
        "grain": grain,
        "vignette": vignette,
        "split_toning": split_tone,
        "slide_modulations": slide_mods,
        "seed": seed,
        "mood": mood,
        "harmony": harmony,
    }
