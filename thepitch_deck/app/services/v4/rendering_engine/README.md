# Cinematic Rendering Engine

Production-grade WebGL shader system for pitch deck backgrounds.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           THREE-TIER RUNTIME                                 │
├───────────────────┬─────────────────────────┬──────────────────────────────┤
│ Tier 0 (Low GPU)  │ Tier 1 (Standard GPU)   │ Tier 2 (High GPU)            │
├───────────────────┼─────────────────────────┼──────────────────────────────┤
│ WebM loop only    │ Culled shader           │ Full cinematic shader        │
│ No real-time      │ + noise atlas           │ All 9 pipeline stages        │
│ shader            │ 30fps @ 1080p           │ 60fps @ 1440p                │
│                   │ 12M ops/frame           │ 25 ops/pixel                 │
└───────────────────┴─────────────────────────┴──────────────────────────────┘
```

## Shader Pipeline (9 Stages)

Each stage executes in order. Tier 1 culls expensive stages.

| Stage | Name | Tier 2 | Tier 1 | Description |
|-------|------|--------|--------|-------------|
| 1 | 3D Noise Field | ✓ Real-time | Atlas lookup | Temporal z = deck progress |
| 2 | Anisotropic fBm | ✓ 6 octaves | 1 sample | Micro texture detail |
| 3 | Curl Warp | ✓ Full | ✗ Disabled | UV distortion for flow |
| 4 | IDW Mesh | ✓ 6 points | 4 points | Force-directed gradient |
| 5 | Temperature | ✓ Oklab | Simplified | Intent-based coloring |
| 6 | Saliency Vignette | ✓ Content-aware | Radial only | Protects text areas |
| 7 | Light Shafts | ✓ 8 steps | ✗ Disabled | Volumetric god rays |
| 8 | Film Grain | ✓ Animated | Static | Cinematic texture |
| 9 | Film Grade | ✓ S-curve + split | Basic curve | Final color grade |

## File Structure

```
rendering_engine/
├── shaders/
│   ├── cinematic_bg.vert      # Vertex shader (shared)
│   ├── cinematic_bg.frag      # Tier 2 fragment shader (full quality)
│   ├── cinematic_bg_present.frag  # Tier 1 fragment shader (culled)
│   ├── noise_atlas.frag       # Noise atlas generator
│   └── oklab.glsl             # Shared Oklab color functions
├── gpu_tier.py                # GPU detection and classification
├── brand_extractor.py         # Logo → palette via k-means
├── mesh_generator.py          # Force-directed mesh layout
├── saliency_map.py            # Content-aware vignette masking
├── bake_engine.py             # Playwright-based static export
├── transition_orchestrator.py # JavaScript animation code
├── __init__.py                # Clean API exports
└── README.md                  # This file
```

## Quick Start

### 1. Extract Brand DNA from Logo

```python
from app.services.v4.rendering_engine import extract_brand_dna

brand = extract_brand_dna("company_logo.png")
# Returns: BrandDNA with primary, secondary, accent, base colors
# Plus mesh_points and mesh_colors for shader
```

### 2. Generate Mesh Configurations

```python
from app.services.v4.rendering_engine import generate_deck_meshes

slides = [
    {"intent": "title"},
    {"intent": "problem"},
    {"intent": "solution"},
    # ...
]

palette = {
    "primary": brand.primary,
    "secondary": brand.secondary,
    "accent": brand.accent,
    "base": brand.base,
}

meshes = generate_deck_meshes(slides, palette, tier=2)
# Returns: List[MeshConfig] with points and colors per slide
```

### 3. Generate Transition JavaScript

```python
from app.services.v4.rendering_engine import generate_full_transition_js

js_code = generate_full_transition_js(meshes)
# Include in deck HTML for animated transitions
```

### 4. Bake Static Exports

```python
from app.services.v4.rendering_engine import bake_shader, BakeConfig

config = BakeConfig(
    width=1920,
    height=1080,
    color0=brand.primary,
    color1=brand.secondary,
    color2=brand.accent,
    color3=brand.base,
    mesh_points=meshes[0].points,
    mesh_colors=meshes[0].colors,
)

png_bytes = bake_shader(config)  # Returns PNG image bytes
```

## GPU Detection

The system automatically detects GPU capability:

```python
from app.services.v4.rendering_engine import generate_detection_js

# Include in HTML <head>
detection_js = generate_detection_js()
```

This caches the result in `sessionStorage` for subsequent loads.

## Shader Uniforms Reference

### Temporal Continuity
- `u_time`: Wall clock for animation
- `u_deckProgress`: 0..1 across entire deck (z-slice in 3D noise)
- `u_slideIndex`: Current slide number
- `u_morphProgress`: 0..1 transition progress

### Palette (sRGB normalized)
- `u_color0`: Primary color
- `u_color1`: Secondary color
- `u_color2`: Accent color
- `u_color3`: Base/darkest color

### Mesh (6 points for Tier 2, 4 for Tier 1)
- `u_meshPoints[6]`: UV coordinates
- `u_meshColors[6]`: RGB colors
- `u_prevMeshPoints[6]`: Previous slide (for morph)
- `u_prevMeshColors[6]`: Previous colors

### Effects
- `u_noiseScale`: Base scale for noise
- `u_animSpeed`: Animation speed multiplier
- `u_contrast`: Blob distinction (0..1)
- `u_grainOpacity`: Film grain amount
- `u_vignetteStrength`: Edge darkening
- `u_intentTemperature`: Kelvin offset
- `u_filmStockProfile`: 0=Kodak, 1=Fuji, 2=Ilford, 3=Custom

### Textures
- `u_saliencyMap`: Grayscale content mask
- `u_noiseAtlas`: Pre-baked noise (Tier 1 only)

## Performance Budgets

| Tier | Resolution | Target FPS | Max Ops/Pixel | Ops/Frame Budget |
|------|------------|------------|---------------|------------------|
| 2 | 2560×1440 | 60 | 25 | ~92M |
| 1 | 1920×1080 | 30 | 6 | ~12M |
| 0 | 1280×720 | 30 | 0 (WebM) | 0 |

## GLSL Constraints (WebGL 1.0 / GLSL ES 2.0)

- **No dynamic loops**: All iteration manually unrolled
- **Precision**:
  - `mediump` for colors
  - `highp` for UV and Oklab matrix math
- **Texture limits**: Respect `MAX_TEXTURE_SIZE`
- **Array uniforms**: Must use explicit indices (`u_meshPoints[0]`, not `u_meshPoints[i]`)

## Film Stock Profiles

| ID | Name | Shadows | Highlights | Contrast |
|----|------|---------|------------|----------|
| 0 | Kodak | Warm amber | Golden | 0.25 |
| 1 | Fuji | Cool blue | Neutral | 0.30 |
| 2 | Ilford | Neutral | Neutral | 0.40 |
| 3 | Custom | Via uniforms | Via uniforms | Via uniforms |

## Integration Points

### html_transformer.py
Add shader canvas and initialization to deck HTML.

### pptx_export.py
Use `bake_shader()` to generate static backgrounds for PPTX slides.

### pdf_export.py
Use `bake_shader()` at higher DPI for print-quality backgrounds.

## Dependencies

- **PIL/Pillow**: Image processing for brand extraction
- **NumPy**: K-means clustering
- **Playwright** (optional): Headless browser for shader baking

Install baking support:
```bash
pip install playwright
playwright install chromium
```

## Troubleshooting

### Shader compilation errors
Check browser console for GLSL errors. Common issues:
- Missing precision qualifiers
- Invalid uniform names
- Array index out of bounds

### Poor performance
1. Check GPU tier detection
2. Verify noise atlas is loading (Tier 1)
3. Reduce resolution if needed

### Banding in gradients
Ensure `highp` is used for Oklab math. The matrices require high precision.
