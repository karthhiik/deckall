"""
Slide Illustration Generator — Creates premium abstract illustrations for deck cards.

Instead of generic clip-art or thin SVG wireframes, this generates
high-quality isometric/abstract illustrations using the AI image pipeline.

The system:
  1. Analyzes the slide content (intent, headline, keywords)
  2. Maps to a visual concept (growth, security, connectivity, speed, etc.)
  3. Generates a specialized prompt optimized for abstract technical illustrations
  4. Routes to the image pipeline (DALL-E / Flux / SD)
  5. Returns a URL to the generated illustration

Illustration Style Guide:
  - Isometric 3D line-art with subtle fills
  - Single accent color on transparent/dark background
  - Technical/blueprint aesthetic — not cartoonish
  - Abstract enough to work universally, specific enough to feel intentional
  - High detail, geometric precision
  - No text, no labels, no words in the illustration

Usage:
  Called during slide compilation for slides that have metric cards,
  feature grids, or any layout that benefits from a supporting illustration.
"""

from __future__ import annotations

import re
from typing import Any, Optional

import structlog

logger = structlog.get_logger(__name__)


# ═══════════════════════════════════════════════════════════════
# CONCEPT MAPPING — What visual concept matches the content?
# ═══════════════════════════════════════════════════════════════

CONCEPT_KEYWORDS: dict[str, list[str]] = {
    "growth": ["growth", "scale", "expand", "increase", "revenue", "arr", "traction", "hockey stick"],
    "speed": ["fast", "speed", "quick", "instant", "real-time", "latency", "millisecond", "rapid"],
    "security": ["security", "protect", "shield", "encrypt", "compliance", "audit", "safe", "guard"],
    "network": ["connect", "network", "api", "integrate", "platform", "ecosystem", "mesh", "node"],
    "data": ["data", "analytics", "monitor", "observe", "metric", "dashboard", "insight", "intelligence"],
    "automation": ["automate", "autonomous", "ai", "agent", "workflow", "pipeline", "process", "orchestrate"],
    "money": ["payment", "transaction", "financial", "money", "banking", "transfer", "wallet", "fintech"],
    "infrastructure": ["infrastructure", "stack", "layer", "foundation", "backbone", "core", "system"],
    "precision": ["accuracy", "precision", "quality", "reliable", "uptime", "99.9", "zero-defect"],
    "global": ["global", "worldwide", "continent", "country", "international", "cross-border", "market"],
}


def detect_illustration_concept(
    intent: str = "",
    headline: str = "",
    bullets: list[str] = None,
    keywords: list[str] = None,
) -> str:
    """Detect the best visual concept for an illustration."""
    bullets = bullets or []
    keywords = keywords or []
    
    corpus = f"{intent} {headline} {' '.join(bullets)} {' '.join(keywords)}".lower()
    
    scores: list[tuple[int, str]] = []
    for concept, signals in CONCEPT_KEYWORDS.items():
        score = sum(1 for s in signals if s in corpus)
        if score > 0:
            scores.append((score, concept))
    
    scores.sort(key=lambda x: x[0], reverse=True)
    
    if scores:
        return scores[0][1]
    
    # Fallback based on intent
    intent_map = {
        "title": "infrastructure",
        "problem": "data",
        "solution": "network",
        "traction": "growth",
        "market": "global",
        "team": "network",
        "competition": "speed",
        "business_model": "money",
        "how_it_works": "automation",
        "ask": "growth",
        "technology": "precision",
    }
    return intent_map.get(intent, "data")


# ═══════════════════════════════════════════════════════════════
# PROMPT TEMPLATES — Optimized for abstract technical illustrations
# ═══════════════════════════════════════════════════════════════

# Base style that applies to ALL illustrations
ILLUSTRATION_STYLE_BASE = (
    "Isometric 3D technical illustration, single color line-art with subtle gradient fills, "
    "blueprint aesthetic, high detail geometric precision, abstract and modern, "
    "transparent background, no text, no labels, no words, no human figures, "
    "clean vector-like quality, premium technical documentation style, "
    "subtle depth and shadow, 1:1 square composition"
)

# Concept-specific subjects
CONCEPT_PROMPTS: dict[str, str] = {
    "growth": (
        "Abstract representation of exponential growth — ascending geometric blocks "
        "forming an upward spiral staircase, with data particles flowing upward, "
        "small chart elements integrated into the architecture"
    ),
    "speed": (
        "Abstract representation of velocity and real-time processing — "
        "streamlined geometric forms with motion lines, circular turbine-like mechanism "
        "with radiating energy paths, suggests instant computation"
    ),
    "security": (
        "Abstract representation of protection and security — "
        "multi-layered geometric shield structure with interlocking hexagonal panels, "
        "internal lattice visible through translucent outer shell, lock mechanism at center"
    ),
    "network": (
        "Abstract representation of connectivity — "
        "complex node graph with multiple connection paths, central hub with radiating links, "
        "layered platform architecture, API gateway visualization"
    ),
    "data": (
        "Abstract representation of data intelligence — "
        "crystalline data structure with flowing information streams, "
        "stacked analytical layers, geometric dashboard elements, "
        "prism splitting light into data channels"
    ),
    "automation": (
        "Abstract representation of autonomous systems — "
        "self-operating mechanical assembly with gears and circuits, "
        "AI neural pathways connecting decision nodes, "
        "robotic precision arms manipulating abstract workflow blocks"
    ),
    "money": (
        "Abstract representation of financial infrastructure — "
        "layered payment processing architecture, transaction flow channels, "
        "currency exchange mechanism with multiple input/output paths, "
        "vault-like geometric structure"
    ),
    "infrastructure": (
        "Abstract representation of technical infrastructure — "
        "multi-tier server stack with interconnected layers, "
        "cloud architecture diagram as 3D structure, "
        "foundational blocks supporting complex upper structures"
    ),
    "precision": (
        "Abstract representation of precision and reliability — "
        "perfectly calibrated measurement instrument, "
        "atomic clock-like mechanism with concentric precision rings, "
        "zero-tolerance engineering components"
    ),
    "global": (
        "Abstract representation of global scale — "
        "interconnected geographic nodes on a geometric sphere wireframe, "
        "satellite relay paths, cross-continental data highways, "
        "multi-region architecture"
    ),
}

# Color instructions per deck palette
def _color_instruction(accent: str, mode: str = "dark") -> str:
    """Generate color instruction for the image prompt."""
    if mode == "dark":
        return (
            f"Rendered in a single accent color ({accent}) with varying opacity levels "
            f"on a very dark near-black background (#0a0c10), "
            f"lines in {accent} at 40-80% opacity, fills in {accent} at 5-15% opacity, "
            f"subtle glow effects in {accent}"
        )
    else:
        return (
            f"Rendered in a single accent color ({accent}) with varying opacity levels "
            f"on a clean white background, "
            f"lines in {accent} at 50-90% opacity, fills in {accent} at 5-20% opacity"
        )


# ═══════════════════════════════════════════════════════════════
# MAIN API
# ═══════════════════════════════════════════════════════════════

def build_illustration_prompt(
    concept: str,
    accent_color: str = "#6366f1",
    mode: str = "dark",
    additional_context: str = "",
) -> str:
    """Build the full image generation prompt for an illustration.
    
    Returns a prompt string ready for DALL-E / Flux / Stable Diffusion.
    """
    subject = CONCEPT_PROMPTS.get(concept, CONCEPT_PROMPTS["data"])
    color_inst = _color_instruction(accent_color, mode)
    
    prompt = f"{ILLUSTRATION_STYLE_BASE}. {subject}. {color_inst}."
    
    if additional_context:
        prompt += f" Context: {additional_context}."
    
    return prompt[:1500]  # Stay within prompt limits


async def generate_slide_illustration(
    slide_data: dict[str, Any],
    accent_color: str = "#6366f1",
    mode: str = "dark",
    project_id: str = "",
) -> Optional[str]:
    """Generate an illustration for a slide and return the image URL.
    
    This is the main entry point called during slide compilation.
    
    Args:
        slide_data: The slide's content dict (headline, bullets, intent, etc.)
        accent_color: Brand accent color for the illustration
        mode: "dark" or "light" background mode
        project_id: For storage/upload
    
    Returns:
        URL of the generated illustration, or None if generation fails/is skipped.
    """
    intent = (slide_data.get("intent") or "").lower()
    headline = slide_data.get("headline", "")
    bullets = slide_data.get("bullets", [])
    
    # Flatten bullets if they're dicts
    flat_bullets = []
    for b in bullets:
        if isinstance(b, dict):
            flat_bullets.append(str(b.get("label", b.get("text", ""))))
        else:
            flat_bullets.append(str(b))
    
    # Detect concept
    concept = detect_illustration_concept(intent, headline, flat_bullets)
    
    # Build prompt
    prompt = build_illustration_prompt(
        concept=concept,
        accent_color=accent_color,
        mode=mode,
        additional_context=headline[:100] if headline else "",
    )
    
    logger.info(
        "illustration_prompt_built",
        intent=intent,
        concept=concept,
        prompt_length=len(prompt),
    )
    
    # Route to image pipeline
    try:
        from app.services.image_pipeline.router import ImagePipelineRouter, ImageGenerationResult
        
        router = ImagePipelineRouter()
        result: ImageGenerationResult = await router.generate(
            prompt=prompt,
            size="1024x1024",  # Square for card illustrations
            quality="standard",
        )
        
        if result and result.url:
            return result.url
        elif result and result.image_bytes:
            # Upload to blob storage
            from app.services.v4.image_generator import _upload_to_blob
            slide_id = slide_data.get("slide_id", f"illust-{concept}")
            url = await _upload_to_blob(result.image_bytes, slide_id, project_id)
            return url
        
        return None
        
    except Exception as exc:
        logger.warning("illustration_generation_failed", error=str(exc)[:200], concept=concept)
        return None


def should_generate_illustration(slide_data: dict[str, Any]) -> bool:
    """Determine if a slide would benefit from a generated illustration.
    
    Illustrations work best on:
      - Feature grids (solution, how_it_works)
      - Metric cards with context
      - Problem slides with supporting visuals
    
    NOT needed on:
      - Cover (shader is enough)
      - Traction (chart is the visual)
      - Ask (number is the visual)
      - Team (people are the content)
    """
    intent = (slide_data.get("intent") or "").lower()
    
    # Intents that benefit from illustrations
    illustration_intents = {
        "solution", "how_it_works", "technology", "product",
        "unique_advantage", "business_model",
    }
    
    if intent in illustration_intents:
        return True
    
    # If the slide has bullets/features but no chart, it might benefit
    bullets = slide_data.get("bullets", [])
    chart = slide_data.get("chart")
    if len(bullets) >= 3 and not chart:
        return True
    
    return False
