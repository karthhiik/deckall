"""
Cinematic Rendering Engine — Production-grade WebGL shader system.

This module provides a complete cinematic background system for pitch decks:

ARCHITECTURE:
  ┌──────────────────────────────────────────────────────────────────┐
  │                    THREE-TIER RUNTIME                            │
  ├──────────────────┬─────────────────────┬────────────────────────┤
  │ Tier 0 (Low)     │ Tier 1 (Standard)   │ Tier 2 (High)          │
  │ WebM loop only   │ Culled shader +     │ Full cinematic shader  │
  │ No real-time     │ noise atlas         │ All 9 stages           │
  │ shader           │ 30fps @ 1080p       │ 60fps @ 1440p          │
  └──────────────────┴─────────────────────┴────────────────────────┘

SHADER PIPELINE (9 stages):
  1. 3D Continuous Noise Field (temporal z = deck progress)
  2. Anisotropic fBm Micro Noise (5+1 octaves)
  3. Curl Noise + UV Warp
  4. 6-Point IDW Mesh Gradient with Morph
  5. Intent Temperature Shift (Oklab)
  6. Perceptual Saliency Vignette
  7. Volumetric Light Shafts
  8. Film Grain
  9. Film Stock S-Curve + Split Toning

COMPONENTS:
  - shaders/: GLSL ES 2.0 shader files
  - gpu_tier: GPU detection and shader variant selection
  - brand_extractor: Logo → palette via k-means clustering
  - mesh_generator: Force-directed mesh layout
  - saliency_map: Content-aware vignette masking
  - bake_engine: Playwright-based static export
  - transition_orchestrator: JavaScript animation code

USAGE:
  from app.services.v4.rendering_engine import (
      extract_brand_dna,
      generate_deck_meshes,
      generate_full_transition_js,
      bake_shader,
      GPUTier,
  )
  
  # Extract brand from logo
  brand = extract_brand_dna("logo.png")
  
  # Generate meshes for slides
  meshes = generate_deck_meshes(slides, brand.to_shader_uniforms())
  
  # Generate JS for transitions
  js = generate_full_transition_js(meshes)
  
  # Bake static export
  png_bytes = bake_shader(BakeConfig(...))
"""

from __future__ import annotations

# GPU Tier Detection
from .gpu_tier import (
    GPUTier,
    GPUProfile,
    classify_gpu,
    create_gpu_profile,
    generate_detection_js,
    get_shader_variant_for_tier,
)

# Brand Extraction
from .brand_extractor import (
    BrandDNA,
    extract_brand_dna,
    extract_brand_dna_from_url,
    create_default_brand_dna,
    force_directed_layout,
)

# Mesh Generation
from .mesh_generator import (
    MeshConfig,
    generate_mesh_for_slide,
    generate_deck_meshes,
    interpolate_mesh,
    golden_ratio_spiral_points,
)

# Saliency Maps
from .saliency_map import (
    ContentRegion,
    SaliencyConfig,
    extract_regions_from_layout,
    generate_saliency_map,
    generate_saliency_for_slide,
    generate_shadow_casters_from_layout,
)

# Shader Baking
from .bake_engine import (
    BakeConfig,
    generate_bake_html,
    bake_shader,
    bake_deck_backgrounds,
)

# Transitions
from .transition_orchestrator import (
    TransitionConfig,
    EasingType,
    generate_full_transition_js,
    generate_deck_transitions,
    generate_intent_based_transition_config,
)

# Version
__version__ = "2.0.0"

__all__ = [
    # GPU
    "GPUTier",
    "GPUProfile", 
    "classify_gpu",
    "create_gpu_profile",
    "generate_detection_js",
    "get_shader_variant_for_tier",
    # Brand
    "BrandDNA",
    "extract_brand_dna",
    "extract_brand_dna_from_url",
    "create_default_brand_dna",
    "force_directed_layout",
    # Mesh
    "MeshConfig",
    "generate_mesh_for_slide",
    "generate_deck_meshes",
    "interpolate_mesh",
    "golden_ratio_spiral_points",
    # Saliency
    "ContentRegion",
    "SaliencyConfig",
    "extract_regions_from_layout",
    "generate_saliency_map",
    "generate_saliency_for_slide",
    "generate_shadow_casters_from_layout",
    # Baking
    "BakeConfig",
    "generate_bake_html",
    "bake_shader",
    "bake_deck_backgrounds",
    # Transitions
    "TransitionConfig",
    "EasingType",
    "generate_full_transition_js",
    "generate_deck_transitions",
    "generate_intent_based_transition_config",
]
