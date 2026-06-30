"""
CONTENT PLACEMENT BIBLE — Python Implementation

This module encodes the research-backed content placement specifications
from CONTENT_PLACEMENT_BIBLE.md into strict, machine-enforced rules.

The Bible is the law. Every slide we generate must comply.

Sources:
- DocSend 2024-2026 analytics
- Sequoia/YC/a16z guidelines
- Cognitive load theory (Miller's Law: 7±2)
- Typography research (Baymard, NNGroup)
- Guy Kawasaki 10/20/30 rule

═══════════════════════════════════════════════════════════════════
BARISE — Beyond YC. Beyond Sequoia. This is how we win.
═══════════════════════════════════════════════════════════════════
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# ═══════════════════════════════════════════════════════════════════
# TYPE SCALE SYSTEM (Perfect Fourth: 1.333 ratio)
# ═══════════════════════════════════════════════════════════════════

TYPE_SCALE = {
    "base": 18,       # Captions, labels, footnotes
    "body": 24,       # Body text, bullet items
    "h3": 32,         # Subheadlines, supporting text
    "h2": 42,         # Section headlines
    "h1": 56,         # Primary headlines
    "display": 80,    # Hero numbers, key statements (72-96px range)
    "mega": 140,      # Single massive metrics (120px+ for TRACTION, ASK slides)
}

LINE_HEIGHTS = {
    "display": 1.0,   # Tight for impact
    "h1": 1.1,
    "h2": 1.2,
    "h3": 1.3,
    "body": 1.6,      # Readable
    "caption": 1.4,   # Compact but clear
}

LETTER_SPACING = {
    "display": "-0.04em",   # Tighter for elegance
    "headline": "-0.02em",
    "body": "0",            # Normal
    "label": "0.1em",       # Looser for small caps/uppercase
    "label_wide": "0.15em", # Section labels
}


# ═══════════════════════════════════════════════════════════════════
# CANVAS & SAFE ZONES (8-point grid system)
# ═══════════════════════════════════════════════════════════════════

CANVAS = {
    "width": 1920,
    "height": 1080,
    "aspect_ratio": "16:9",
}

SAFE_ZONES = {
    "top": 64,
    "bottom": 64,
    "left": 80,
    "right": 80,
}

# Content area after safe zones
CONTENT_AREA = {
    "width": CANVAS["width"] - SAFE_ZONES["left"] - SAFE_ZONES["right"],   # 1760
    "height": CANVAS["height"] - SAFE_ZONES["top"] - SAFE_ZONES["bottom"], # 952
}

# 8-point grid spacing
SPACING = {
    "micro": 8,      # Between label and value
    "small": 16,     # Between related items
    "medium": 24,    # Between sections on same slide
    "large": 32,     # Between headline and body
    "xl": 48,        # Margins, major separations
    "safe": 64,      # Safe zone from edges
}


# ═══════════════════════════════════════════════════════════════════
# COLOR SYSTEM (Dark mode primary)
# ═══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class ColorScheme:
    """Color assignments for a slide."""
    headline: str = "#ffffff"
    subheadline: str = "rgba(255,255,255,0.7)"
    body: str = "rgba(255,255,255,0.55)"
    muted: str = "rgba(255,255,255,0.35)"
    label: str = "rgba(255,255,255,0.25)"
    
    # Accent is dynamically assigned — only ONE element gets it
    accent: str = "#6366F1"  # Default indigo
    
    @classmethod
    def for_mode(cls, mode: Literal["dark", "light"], accent: str = "#6366F1") -> "ColorScheme":
        if mode == "light":
            return cls(
                headline="#1a1a1a",
                subheadline="rgba(0,0,0,0.6)",
                body="rgba(0,0,0,0.5)",
                muted="rgba(0,0,0,0.35)",
                label="rgba(0,0,0,0.25)",
                accent=accent,
            )
        return cls(accent=accent)


# ═══════════════════════════════════════════════════════════════════
# SLIDE TYPE SPECIFICATIONS
# ═══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class SlideSpec:
    """Content specifications for a slide type."""
    intent: str
    emotion: str
    empty_space_pct: int        # Target empty space (60-85%)
    max_words: int
    max_bullets: int
    max_numbers: int
    accent_target: str          # What element gets accent color
    
    # Typography specifics
    headline_size: str          # Key from TYPE_SCALE
    headline_max_chars: int
    subheadline_size: str
    body_size: str
    
    # Layout hints
    layout_hint: str            # e.g., "center", "left-heavy", "split"
    focal_point: str            # Primary visual anchor
    
    # Content rules
    notes: str = ""


# The 12 canonical slide types from the Bible
SLIDE_SPECS: dict[str, SlideSpec] = {
    "title": SlideSpec(
        intent="title",
        emotion="INTRIGUE, CONFIDENCE",
        empty_space_pct=75,
        max_words=15,
        max_bullets=0,
        max_numbers=0,
        accent_target="product name OR one word in tagline",
        headline_size="mega",  # 120px for cover
        headline_max_chars=25,
        subheadline_size="h3",
        body_size="body",
        layout_hint="center",
        focal_point="company name",
        notes="70% empty space minimum. Company name IS the design.",
    ),
    
    "problem": SlideSpec(
        intent="problem",
        emotion="TENSION, URGENCY",
        empty_space_pct=65,
        max_words=50,
        max_bullets=2,
        max_numbers=1,
        accent_target="the pain number (e.g., '$340B')",
        headline_size="h1",
        headline_max_chars=80,
        subheadline_size="body",
        body_size="body",
        layout_hint="left-heavy",
        focal_point="problem statement upper-third",
        notes="ONE powerful statement dominates. Let whitespace create tension.",
    ),
    
    "solution": SlideSpec(
        intent="solution",
        emotion="RELIEF, CLARITY",
        empty_space_pct=60,
        max_words=55,
        max_bullets=4,
        max_numbers=1,
        accent_target="nothing OR one key benefit",
        headline_size="h2",
        headline_max_chars=60,
        subheadline_size="body",
        body_size="body",
        layout_hint="left-heavy",
        focal_point="solution headline",
        notes="Breath of fresh air. Benefits as single phrases, not sentences.",
    ),
    
    "how_it_works": SlideSpec(
        intent="how_it_works",
        emotion="UNDERSTANDING, CONFIDENCE",
        empty_space_pct=55,
        max_words=40,
        max_bullets=3,
        max_numbers=0,
        accent_target="step numbers or connecting line",
        headline_size="h2",
        headline_max_chars=50,
        subheadline_size="h3",
        body_size="body",
        layout_hint="3-column-center",
        focal_point="step numbers (01, 02, 03)",
        notes="3 steps maximum. Brain groups in threes.",
    ),
    
    "market": SlideSpec(
        intent="market",
        emotion="GROUNDING, EXCITEMENT",
        empty_space_pct=65,
        max_words=35,
        max_bullets=0,
        max_numbers=3,
        accent_target="TAM number",
        headline_size="mega",  # THE number is massive
        headline_max_chars=15,
        subheadline_size="body",
        body_size="body",
        layout_hint="center",
        focal_point="THE massive number",
        notes="ONE number dominates. Supporting context below. TAM/SAM/SOM in footer.",
    ),
    
    "traction": SlideSpec(
        intent="traction",
        emotion="MOMENTUM, CONFIDENCE",
        empty_space_pct=60,
        max_words=30,
        max_bullets=0,
        max_numbers=5,
        accent_target="hero metric OR growth percentage",
        headline_size="mega",
        headline_max_chars=20,
        subheadline_size="body",
        body_size="body",
        layout_hint="hero-center",
        focal_point="hero metric at 140px",
        notes="ONE hero metric gets 50%+ visual weight. Supporting metrics in footer strip.",
    ),
    
    "business_model": SlideSpec(
        intent="business_model",
        emotion="TRUST, LOGIC",
        empty_space_pct=55,
        max_words=50,
        max_bullets=3,
        max_numbers=4,
        accent_target="key unit economic (e.g., '82% margin')",
        headline_size="h2",
        headline_max_chars=60,
        subheadline_size="h3",
        body_size="body",
        layout_hint="two-column",
        focal_point="model headline + unit economics",
        notes="Two columns: left = revenue streams, right = unit economics.",
    ),
    
    "competition": SlideSpec(
        intent="competition",
        emotion="CONFIDENCE, DIFFERENTIATION",
        empty_space_pct=60,
        max_words=45,
        max_bullets=4,
        max_numbers=1,
        accent_target="your company name OR key differentiator",
        headline_size="h2",
        headline_max_chars=70,
        subheadline_size="body",
        body_size="body",
        layout_hint="left-heavy",
        focal_point="moat statement",
        notes="NO feature comparison matrices. Lead with unfair advantage.",
    ),
    
    "team": SlideSpec(
        intent="team",
        emotion="TRUST, CREDIBILITY",
        empty_space_pct=60,
        max_words=40,
        max_bullets=0,
        max_numbers=0,
        accent_target="section label only",
        headline_size="h2",
        headline_max_chars=40,
        subheadline_size="body",
        body_size="caption",  # Credentials are small
        layout_hint="vertical-list",
        focal_point="names in clean vertical list",
        notes="2-4 people max. ONE credential per person. No avatar circles.",
    ),
    
    "roadmap": SlideSpec(
        intent="roadmap",
        emotion="VISION, AMBITION",
        empty_space_pct=60,
        max_words=35,
        max_bullets=4,
        max_numbers=0,
        accent_target="current/next milestone",
        headline_size="h2",
        headline_max_chars=50,
        subheadline_size="h3",
        body_size="body",
        layout_hint="timeline-horizontal",
        focal_point="milestone markers",
        notes="3-4 milestones max. Connected by barely-visible line.",
    ),
    
    "ask": SlideSpec(
        intent="ask",
        emotion="ACTION, URGENCY",
        empty_space_pct=80,
        max_words=25,
        max_bullets=3,
        max_numbers=2,
        accent_target="THE AMOUNT",
        headline_size="mega",  # 180-200px
        headline_max_chars=10,
        subheadline_size="h3",
        body_size="caption",
        layout_hint="center",
        focal_point="the fundraise amount at billboard scale",
        notes="80% empty space. Number should be memorable: '$15M' not '$14.73M'.",
    ),
    
    "closing": SlideSpec(
        intent="closing",
        emotion="WARMTH, INVITATION",
        empty_space_pct=85,
        max_words=15,
        max_bullets=0,
        max_numbers=0,
        accent_target="nothing",
        headline_size="display",
        headline_max_chars=20,
        subheadline_size="h3",
        body_size="caption",
        layout_hint="center",
        focal_point="company name + closing statement",
        notes="Mirror title slide. 'Let's talk' better than 'Thank you'.",
    ),
}


# Intent aliases (map variations to canonical types)
INTENT_ALIASES: dict[str, str] = {
    "cover": "title",
    "intro": "title",
    "opening": "title",
    "pain": "problem",
    "pain_point": "problem",
    "value_prop": "solution",
    "product": "solution",
    "features": "solution",
    "process": "how_it_works",
    "workflow": "how_it_works",
    "tam": "market",
    "market_opportunity": "market",
    "metrics": "traction",
    "momentum": "traction",
    "financials": "traction",
    "revenue_model": "business_model",
    "unit_economics": "business_model",
    "moat": "competition",
    "why_us": "competition",
    "differentiation": "competition",
    "team_slide": "team",
    "founders": "team",
    "leadership": "team",
    "milestones": "roadmap",
    "timeline": "roadmap",
    "path_forward": "roadmap",
    "fundraise": "ask",
    "investment": "ask",
    "the_ask": "ask",
    "thank_you": "closing",
    "contact": "closing",
    "thanks": "closing",
}


def get_slide_spec(intent: str) -> SlideSpec:
    """Get the Bible spec for a slide intent."""
    intent_lower = intent.lower().strip().replace(" ", "_")
    canonical = INTENT_ALIASES.get(intent_lower, intent_lower)
    return SLIDE_SPECS.get(canonical, SLIDE_SPECS["solution"])  # Default fallback


# ═══════════════════════════════════════════════════════════════════
# CONTENT VALIDATION
# ═══════════════════════════════════════════════════════════════════

@dataclass
class ContentValidation:
    """Result of validating slide content against Bible specs."""
    is_valid: bool
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)


def validate_content(
    intent: str,
    headline: str = "",
    subheadline: str = "",
    body: str = "",
    bullets: list[str] | None = None,
    stat_blocks: list[dict] | None = None,
) -> ContentValidation:
    """Validate slide content against Bible specifications."""
    spec = get_slide_spec(intent)
    bullets = bullets or []
    stat_blocks = stat_blocks or []

    # Coerce bullets to strings (real pipeline passes {label, detail} dicts)
    def _bullet_text(b):
        if isinstance(b, dict):
            return " ".join(
                str(b.get(k, "")) for k in ("label", "detail", "text", "title", "body") if b.get(k)
            ).strip() or str(b)
        return str(b)

    bullets = [_bullet_text(b) for b in bullets]

    violations = []
    warnings = []
    suggestions = []
    
    # Word count check
    all_text = f"{headline} {subheadline} {body} {' '.join(bullets)}"
    word_count = len(all_text.split())
    if word_count > spec.max_words:
        violations.append(
            f"Word count ({word_count}) exceeds max ({spec.max_words}) for {intent} slide"
        )
    
    # Bullet count check
    if len(bullets) > spec.max_bullets:
        violations.append(
            f"Bullet count ({len(bullets)}) exceeds max ({spec.max_bullets}) for {intent} slide"
        )
    
    # Number count check
    if len(stat_blocks) > spec.max_numbers:
        warnings.append(
            f"Stat count ({len(stat_blocks)}) exceeds recommended max ({spec.max_numbers})"
        )
    
    # Headline length check
    if len(headline) > spec.headline_max_chars:
        warnings.append(
            f"Headline ({len(headline)} chars) exceeds recommended max ({spec.headline_max_chars})"
        )
    
    # Line length check (50-75 chars optimal)
    for bullet in bullets:
        if len(bullet) > 75:
            warnings.append(f"Bullet too long ({len(bullet)} chars): '{bullet[:30]}...'")
    
    # Specific slide type suggestions
    if spec.intent == "title" and len(subheadline.split()) > 12:
        suggestions.append("Tagline should be 8-12 words max for title slide")
    
    if spec.intent == "team":
        for stat in stat_blocks:
            cred = stat.get("label", "") + stat.get("value", "")
            if len(cred) > 50:
                suggestions.append(f"Credential too long: shorten to ~35 chars")
    
    if spec.intent == "ask" and stat_blocks:
        amount = stat_blocks[0].get("value", "")
        if "." in amount and len(amount.split(".")[-1]) > 1:
            suggestions.append("Round the ask amount: '$15M' not '$14.73M'")
    
    return ContentValidation(
        is_valid=len(violations) == 0,
        violations=violations,
        warnings=warnings,
        suggestions=suggestions,
    )


# ═══════════════════════════════════════════════════════════════════
# CSS GENERATION
# ═══════════════════════════════════════════════════════════════════

def generate_bible_css(mode: Literal["dark", "light"] = "dark") -> str:
    """Generate CSS variables based on Bible specifications."""
    colors = ColorScheme.for_mode(mode)
    
    return f"""
/* BARISE Content Placement Bible — CSS Variables */
:root {{
  /* Canvas */
  --canvas-width: {CANVAS['width']}px;
  --canvas-height: {CANVAS['height']}px;
  
  /* Safe Zones */
  --safe-top: {SAFE_ZONES['top']}px;
  --safe-bottom: {SAFE_ZONES['bottom']}px;
  --safe-left: {SAFE_ZONES['left']}px;
  --safe-right: {SAFE_ZONES['right']}px;
  
  /* Type Scale (Perfect Fourth 1.333) */
  --type-base: {TYPE_SCALE['base']}px;
  --type-body: {TYPE_SCALE['body']}px;
  --type-h3: {TYPE_SCALE['h3']}px;
  --type-h2: {TYPE_SCALE['h2']}px;
  --type-h1: {TYPE_SCALE['h1']}px;
  --type-display: {TYPE_SCALE['display']}px;
  --type-mega: {TYPE_SCALE['mega']}px;
  
  /* Line Heights */
  --lh-display: {LINE_HEIGHTS['display']};
  --lh-h1: {LINE_HEIGHTS['h1']};
  --lh-h2: {LINE_HEIGHTS['h2']};
  --lh-h3: {LINE_HEIGHTS['h3']};
  --lh-body: {LINE_HEIGHTS['body']};
  --lh-caption: {LINE_HEIGHTS['caption']};
  
  /* Letter Spacing */
  --ls-display: {LETTER_SPACING['display']};
  --ls-headline: {LETTER_SPACING['headline']};
  --ls-body: {LETTER_SPACING['body']};
  --ls-label: {LETTER_SPACING['label']};
  --ls-label-wide: {LETTER_SPACING['label_wide']};
  
  /* Spacing (8-point grid) */
  --sp-micro: {SPACING['micro']}px;
  --sp-small: {SPACING['small']}px;
  --sp-medium: {SPACING['medium']}px;
  --sp-large: {SPACING['large']}px;
  --sp-xl: {SPACING['xl']}px;
  
  /* Colors */
  --color-headline: {colors.headline};
  --color-subheadline: {colors.subheadline};
  --color-body: {colors.body};
  --color-muted: {colors.muted};
  --color-label: {colors.label};
  --color-accent: {colors.accent};
}}
"""


# ═══════════════════════════════════════════════════════════════════
# LLM PROMPT GENERATION
# ═══════════════════════════════════════════════════════════════════

def format_bible_prompt(intent: str, mode: Literal["dark", "light"] = "dark") -> str:
    """Generate Bible-compliant LLM prompt section for a slide type."""
    spec = get_slide_spec(intent)
    colors = ColorScheme.for_mode(mode)
    
    return f"""
═══ CONTENT PLACEMENT BIBLE — MANDATORY RULES ═══

SLIDE TYPE: {spec.intent.upper()}
EMOTION: {spec.emotion}
TARGET EMPTY SPACE: {spec.empty_space_pct}%

CONTENT LIMITS (STRICT):
  • Max words: {spec.max_words}
  • Max bullets: {spec.max_bullets}
  • Max numbers/stats: {spec.max_numbers}
  • Headline max chars: {spec.headline_max_chars}

TYPOGRAPHY (MUST USE):
  • Headline: {TYPE_SCALE.get(spec.headline_size, TYPE_SCALE['h1'])}px, weight 700-800, line-height {LINE_HEIGHTS.get(spec.headline_size, 1.1)}
  • Subheadline: {TYPE_SCALE.get(spec.subheadline_size, TYPE_SCALE['h3'])}px, weight 400-500, line-height {LINE_HEIGHTS.get(spec.subheadline_size, 1.3)}
  • Body: {TYPE_SCALE.get(spec.body_size, TYPE_SCALE['base'])}px, weight 400, line-height {LINE_HEIGHTS['body']}
  • Letter spacing headlines: {LETTER_SPACING['headline']}
  • Letter spacing labels: {LETTER_SPACING['label_wide']} (uppercase)

SAFE ZONES (INVIOLABLE):
  • Top/Bottom: {SAFE_ZONES['top']}px / {SAFE_ZONES['bottom']}px
  • Left/Right: {SAFE_ZONES['left']}px / {SAFE_ZONES['right']}px

LAYOUT HINT: {spec.layout_hint}
FOCAL POINT: {spec.focal_point}

ACCENT COLOR RULE:
  • Accent ({colors.accent}) goes on: {spec.accent_target}
  • NOWHERE ELSE. Only this ONE element gets color.

COLOR ASSIGNMENTS:
  • Headlines: {colors.headline}
  • Subheadlines: {colors.subheadline}
  • Body text: {colors.body}
  • Labels (tiny uppercase): {colors.label}

NOTES: {spec.notes}

CRITICAL BIBLE RULES:
  ✕ NEVER exceed word/bullet limits
  ✕ NEVER use accent on more than 1 element
  ✕ NEVER center multi-line paragraphs (left-align only)
  ✕ NEVER go below 18px font size
  ✕ NEVER have less than {spec.empty_space_pct}% empty space
  ✓ Use Perfect Fourth (1.333) type scale
  ✓ Use 8-point grid for all spacing
  ✓ One focal point per slide
  ✓ Headlines readable at a glance
"""


# ═══════════════════════════════════════════════════════════════════
# BULLET MARKER STYLES
# ═══════════════════════════════════════════════════════════════════

# Refined bullet styles (not heavy dashes)
BULLET_STYLES = {
    "border-left": "padding-left:20px;border-left:2px solid rgba(99,102,241,0.3);",
    "subtle-dot": "padding-left:16px;position:relative;",  # ::before adds small dot
    "numbered": "font-family:'JetBrains Mono',monospace;",  # 01, 02, 03
    "none": "",  # Just whitespace indent
}


def get_bullet_css(style: str = "border-left") -> str:
    """Get CSS for bullet marker style."""
    return BULLET_STYLES.get(style, BULLET_STYLES["border-left"])
