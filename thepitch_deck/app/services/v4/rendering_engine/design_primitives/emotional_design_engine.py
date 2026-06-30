"""
Emotional Design Engine — The missing "feel" layer.

This is NOT a concept classifier. It's a CREATIVE DIRECTOR that reads content
and generates an emotional design brief with SPECIFIC advanced CSS techniques
that create visceral impact.

The problem with the current system:
  - visual_concept_engine.py says "this is GROWTH" → picks "ascending_curve"
  - llm_designer.py tells the LLM "be creative" → gets generic output

This engine says:
  "This content feels like UNSTOPPABLE MOMENTUM — raw kinetic energy.
   Use these specific CSS techniques:
   - @property animated gradient that shifts from cold→hot left-to-right
   - clip-path: polygon() to create a sharp diagonal slash across the slide
   - mix-blend-mode: overlay on a radial-gradient pulse behind the hero number
   - backdrop-filter: blur(80px) on a positioned pseudo-element
   - CSS counter-increment with @keyframes for the number to count up
   - Container query so the metric scales to dominate available space"

The LLM doesn't have to BE creative — it just has to EXECUTE specific
creative CSS instructions that we've already decided for it.

═══════════════════════════════════════════════════════════════════════════
ARCHITECTURE:
  
  Content JSON → Emotional Analysis → Design Brief (specific CSS recipes)
                                            ↓
                                    LLM receives brief → Executes CSS instructions
                                            ↓
                                    Output looks extraordinary

The magic: We encode TASTE as specific CSS recipes, not as vague adjectives.
═══════════════════════════════════════════════════════════════════════════
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Optional
import re
import random


# ═══════════════════════════════════════════════════════════════════
# EMOTIONAL SIGNATURES — How content FEELS, not what it IS
# ═══════════════════════════════════════════════════════════════════

@dataclass
class EmotionalSignature:
    """The emotional character of a piece of content."""
    primary_emotion: str       # The dominant feeling
    intensity: float           # 0-1, how strongly to express it
    energy: str                # "kinetic" | "still" | "building" | "releasing"
    temperature: str           # "cold" | "warm" | "hot" | "neutral"
    weight: str                # "heavy" | "light" | "floating" | "grounded"
    movement: str              # "ascending" | "expanding" | "converging" | "static" | "explosive"
    texture: str               # "sharp" | "soft" | "organic" | "geometric" | "liquid"


@dataclass 
class CSSRecipe:
    """A specific, executable CSS technique with code."""
    name: str
    description: str
    css_code: str              # Actual CSS to inject
    html_structure: str        # HTML skeleton needed for this to work
    requirements: list[str] = field(default_factory=list)  # What this needs
    z_layer: int = 0           # Stacking order (0=background, 10=foreground)


@dataclass
class DesignBrief:
    """Complete design instructions for a slide — specific enough to execute."""
    emotion: EmotionalSignature
    narrative: str             # One-sentence creative direction
    css_recipes: list[CSSRecipe]  # Specific techniques to use
    color_story: dict          # Exact colors with emotional reasoning
    typography_rule: str       # Specific type treatment
    composition: str           # Layout strategy
    forbidden: list[str]       # What NOT to do
    accent_moment: str         # Where the single accent hit goes


# ═══════════════════════════════════════════════════════════════════
# CSS RECIPE LIBRARY — Advanced techniques that create WOW
# These are the building blocks of extraordinary slides
# ═══════════════════════════════════════════════════════════════════

BACKGROUND_RECIPES: dict[str, list[CSSRecipe]] = {
    "kinetic_gradient": [
        CSSRecipe(
            "Animated Gradient Shift",
            "Background gradient that slowly shifts hue — creates living, breathing feel",
            """@property --angle { syntax: '<angle>'; initial-value: 0deg; inherits: false; }
@keyframes rotate-gradient { to { --angle: 360deg; } }
.slide-bg { 
  background: conic-gradient(from var(--angle), {color_1}, {color_2}, {color_3}, {color_1});
  animation: rotate-gradient 20s linear infinite;
  filter: blur(80px) saturate(1.2);
  position: absolute; inset: -40%; z-index: 0;
}""",
            '<div class="slide-bg"></div>',
            requirements=["supports @property"],
        ),
        CSSRecipe(
            "Aurora Mesh",
            "Multiple radial gradients creating an aurora borealis effect",
            """.aurora {
  position: absolute; inset: 0; z-index: 0; overflow: hidden;
  background: {base_color};
}
.aurora::before, .aurora::after {
  content: ''; position: absolute; border-radius: 50%;
  filter: blur(100px); opacity: .4; mix-blend-mode: screen;
}
.aurora::before {
  width: 60vw; height: 60vh; top: -20%; left: -10%;
  background: radial-gradient(ellipse, {glow_1}, transparent 70%);
  animation: float-1 12s ease-in-out infinite alternate;
}
.aurora::after {
  width: 50vw; height: 50vh; bottom: -15%; right: -5%;
  background: radial-gradient(ellipse, {glow_2}, transparent 70%);
  animation: float-2 15s ease-in-out infinite alternate;
}
@keyframes float-1 { to { transform: translate(10%, 10%) scale(1.1); } }
@keyframes float-2 { to { transform: translate(-8%, -8%) scale(0.9); } }""",
            '<div class="aurora"></div>',
            z_layer=0,
        ),
    ],
    
    "still_depth": [
        CSSRecipe(
            "Layered Grain",
            "Subtle film grain + depth gradient creating a premium still/quiet feel",
            """.grain-layer {
  position: absolute; inset: 0; z-index: 1; pointer-events: none;
  opacity: .035;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
.depth-vignette {
  position: absolute; inset: 0; z-index: 0;
  background: radial-gradient(ellipse 80% 80% at 50% 50%, transparent 30%, rgba(0,0,0,.15) 100%);
}""",
            '<div class="depth-vignette"></div><div class="grain-layer"></div>',
            z_layer=0,
        ),
    ],

    "warm_presence": [
        CSSRecipe(
            "Soft Radial Warmth",
            "Warm, diffused glow creating intimacy and trust",
            """.warm-glow {
  position: absolute; inset: 0; z-index: 0;
  background: 
    radial-gradient(ellipse 120% 80% at 20% 80%, {warm_1}15, transparent 50%),
    radial-gradient(ellipse 80% 120% at 80% 20%, {warm_2}10, transparent 50%),
    {base};
}""",
            '<div class="warm-glow"></div>',
            z_layer=0,
        ),
    ],

    "cold_precision": [
        CSSRecipe(
            "Geometric Grid Overlay",
            "Ultra-fine grid lines creating technical precision feeling",
            """.precision-grid {
  position: absolute; inset: 0; z-index: 0;
  background: 
    linear-gradient(90deg, rgba(255,255,255,.02) 1px, transparent 1px),
    linear-gradient(rgba(255,255,255,.02) 1px, transparent 1px),
    {base};
  background-size: 60px 60px, 60px 60px, 100% 100%;
}
.precision-grid::after {
  content: ''; position: absolute; inset: 0;
  background: radial-gradient(ellipse at 50% 50%, transparent 40%, rgba(0,0,0,.4) 100%);
}""",
            '<div class="precision-grid"></div>',
            z_layer=0,
        ),
    ],
}

ACCENT_RECIPES: dict[str, list[CSSRecipe]] = {
    "glow_pulse": [
        CSSRecipe(
            "Number Glow Pulse",
            "The hero metric gets a soft pulsing glow behind it",
            """.metric-glow {
  position: relative; display: inline-block;
}
.metric-glow::before {
  content: ''; position: absolute;
  inset: -20px -40px; border-radius: 50%;
  background: radial-gradient(ellipse, {accent}20, transparent 70%);
  animation: pulse-glow 3s ease-in-out infinite;
  z-index: -1;
}
@keyframes pulse-glow { 50% { opacity: .5; transform: scale(1.1); } }""",
            '<span class="metric-glow">{value}</span>',
            z_layer=5,
        ),
    ],

    "underline_draw": [
        CSSRecipe(
            "Animated Underline Draw",
            "A line draws itself under the key phrase — focus + elegance",
            """.draw-line {
  position: relative; display: inline;
}
.draw-line::after {
  content: ''; position: absolute;
  bottom: -4px; left: 0; right: 0; height: 3px;
  background: {accent};
  transform: scaleX(0); transform-origin: left;
  animation: draw 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  animation-delay: 0.6s;
}
@keyframes draw { to { transform: scaleX(1); } }""",
            '<span class="draw-line">{text}</span>',
            z_layer=5,
        ),
    ],

    "diagonal_slash": [
        CSSRecipe(
            "Accent Diagonal Slash",
            "Bold diagonal color slash across the slide — breaks the grid, creates energy",
            """.slash-accent {
  position: absolute; z-index: 0;
  width: 200%; height: 200%;
  top: -50%; left: -50%;
  background: {accent};
  clip-path: polygon(65% 0%, 72% 0%, 35% 100%, 28% 100%);
  opacity: .06;
}""",
            '<div class="slash-accent"></div>',
            z_layer=0,
        ),
    ],

    "corner_badge": [
        CSSRecipe(
            "Corner Accent Badge",
            "Small colored shape anchored to a corner — subtle brand presence",
            """.corner-badge {
  position: absolute; top: 0; right: 0;
  width: 120px; height: 120px;
  background: {accent};
  clip-path: polygon(100% 0%, 100% 100%, 0% 0%);
  opacity: .08;
}""",
            '<div class="corner-badge"></div>',
            z_layer=1,
        ),
    ],
}

TYPOGRAPHY_RECIPES: dict[str, CSSRecipe] = {
    "massive_statement": CSSRecipe(
        "Massive Statement",
        "Single sentence at extreme scale — the words ARE the design",
        """.mega-text {
  font-size: clamp(48px, 8vw, 140px);
  font-weight: 900;
  line-height: .85;
  letter-spacing: -.04em;
  background: linear-gradient(135deg, {color_1}, {color_2});
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}""",
        '<h1 class="mega-text">{text}</h1>',
    ),
    
    "split_weight": CSSRecipe(
        "Split Weight Headline",
        "First word thin, rest bold — creates visual hierarchy within one line",
        """.split-head span:first-child {
  font-weight: 200; opacity: .6;
}
.split-head {
  font-size: clamp(36px, 5vw, 72px);
  font-weight: 800; line-height: .95;
  letter-spacing: -.03em;
}""",
        '<h1 class="split-head"><span>{first_word}</span> {rest}</h1>',
    ),

    "editorial_serif": CSSRecipe(
        "Editorial Serif",
        "Elegant serif headline with tight leading — magazine cover feel",
        """.editorial {
  font-family: 'Instrument Serif', Georgia, serif;
  font-size: clamp(40px, 6vw, 96px);
  font-weight: 400;
  line-height: .9;
  letter-spacing: -.02em;
  font-style: italic;
}""",
        '<h1 class="editorial">{text}</h1>',
    ),

    "mono_data": CSSRecipe(
        "Monospace Data",
        "Numbers in monospace feel precise, technical, trustworthy",
        """.mono-metric {
  font-family: 'JetBrains Mono', 'SF Mono', monospace;
  font-size: clamp(60px, 10vw, 180px);
  font-weight: 700;
  letter-spacing: -.05em;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}""",
        '<div class="mono-metric">{value}</div>',
    ),
}

COMPOSITION_RECIPES: dict[str, CSSRecipe] = {
    "asymmetric_anchor": CSSRecipe(
        "Asymmetric Anchor",
        "Content anchored to bottom-left with massive breathing room above",
        """.anchor-bl {
  position: absolute; bottom: 8vh; left: 6vw;
  max-width: 55vw;
}""",
        '<div class="anchor-bl">{content}</div>',
    ),

    "center_float": CSSRecipe(
        "Center Float",
        "Single element dead center with everything else pushed to edges",
        """.center-hero {
  position: absolute; top: 50%; left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
}
.edge-meta {
  position: absolute; bottom: 5vh; left: 6vw; right: 6vw;
  display: flex; justify-content: space-between;
  font-size: 11px; letter-spacing: .15em; text-transform: uppercase;
  opacity: .4;
}""",
        '<div class="center-hero">{main}</div><div class="edge-meta">{meta}</div>',
    ),

    "golden_split": CSSRecipe(
        "Golden Ratio Split",
        "Content in 38/62 ratio — more interesting than 50/50",
        """.golden-grid {
  display: grid;
  grid-template-columns: 38fr 62fr;
  gap: clamp(24px, 4vw, 64px);
  height: 100%; align-items: center;
}""",
        '<div class="golden-grid"><div>{left}</div><div>{right}</div></div>',
    ),

    "vertical_rhythm": CSSRecipe(
        "Vertical Rhythm Stack",
        "Content stacked vertically with intentional spacing creating rhythm",
        """.v-stack {
  display: flex; flex-direction: column;
  justify-content: center; height: 100%;
  gap: 0; /* spacing controlled per element */
}
.v-stack > * + * { margin-top: clamp(16px, 3vh, 32px); }
.v-stack .spacer { margin-top: clamp(32px, 6vh, 64px); }""",
        '<div class="v-stack">{children}</div>',
    ),

    "bleed_right": CSSRecipe(
        "Bleed Right",
        "Content starts normal on left but a visual element bleeds off the right edge",
        """.bleed-layout {
  display: grid;
  grid-template-columns: 1fr 1fr;
  height: 100%; align-items: center;
}
.bleed-visual {
  position: relative; right: -6vw;
  width: calc(100% + 6vw);
  overflow: hidden; border-radius: 12px 0 0 12px;
}""",
        '<div class="bleed-layout"><div>{text}</div><div class="bleed-visual">{visual}</div></div>',
    ),
}

DATA_VIZ_RECIPES: dict[str, CSSRecipe] = {
    "css_bar_race": CSSRecipe(
        "CSS-Only Bar Race",
        "Animated horizontal bars that grow to their values — no SVG needed",
        """.bar-race { display: flex; flex-direction: column; gap: 12px; }
.bar-item { display: flex; align-items: center; gap: 12px; }
.bar-label { font-size: 12px; min-width: 100px; text-align: right; opacity: .6; }
.bar-track { flex: 1; height: 8px; background: {track_color}; border-radius: 4px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 4px; background: {fill_color};
  transform: scaleX(0); transform-origin: left;
  animation: grow-bar 1s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}
.bar-value { font-size: 14px; font-weight: 700; min-width: 50px; }
@keyframes grow-bar { to { transform: scaleX(1); } }""",
        """<div class="bar-race">
  <div class="bar-item"><span class="bar-label">{label}</span><div class="bar-track"><div class="bar-fill" style="width:{pct}%;animation-delay:{delay}s"></div></div><span class="bar-value">{value}</span></div>
</div>""",
    ),

    "counter_scroll": CSSRecipe(
        "CSS Counter Scroll",
        "Numbers that count up from 0 using CSS @property animation",
        """@property --num { syntax: '<integer>'; initial-value: 0; inherits: false; }
.counter {
  animation: count-up 2s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  counter-reset: num var(--num);
  font-variant-numeric: tabular-nums;
}
.counter::after {
  content: counter(num);
}
@keyframes count-up { to { --num: {target}; } }""",
        '<span class="counter" style="--num: 0"></span>',
    ),

    "progress_ring_css": CSSRecipe(
        "CSS-Only Progress Ring",
        "Circular progress indicator using conic-gradient — no SVG",
        """.ring {
  width: {size}px; height: {size}px; border-radius: 50%;
  background: conic-gradient({accent} 0deg, {accent} calc(var(--pct) * 3.6deg), {track} calc(var(--pct) * 3.6deg));
  display: flex; align-items: center; justify-content: center;
  position: relative;
}
.ring::before {
  content: ''; position: absolute;
  inset: {ring_width}px; border-radius: 50%;
  background: {bg_color};
}
.ring-value {
  position: relative; z-index: 1;
  font-size: 24px; font-weight: 800;
}""",
        '<div class="ring" style="--pct:{value}"><span class="ring-value">{display}</span></div>',
    ),

    "sparkline_css": CSSRecipe(
        "CSS Polygon Sparkline",
        "Tiny inline chart using clip-path polygon — pure CSS",
        """.spark {
  width: 80px; height: 24px; display: inline-block; vertical-align: middle;
  background: linear-gradient(to top, {color}20, {color}05);
  clip-path: polygon({points});
  margin: 0 8px;
}""",
        '<span class="spark"></span>',
    ),

    "comparison_scale": CSSRecipe(
        "Visual Weight Comparison",
        "Two values shown with extreme size difference communicating the gap",
        """.compare-scale {
  display: flex; align-items: baseline; gap: 16px;
}
.compare-old {
  font-size: 16px; font-weight: 400; opacity: .4;
  text-decoration: line-through;
}
.compare-new {
  font-size: clamp(48px, 8vw, 96px); font-weight: 800;
  color: {accent};
}
.compare-arrow {
  font-size: 20px; opacity: .3;
}""",
        '<div class="compare-scale"><span class="compare-old">{old}</span><span class="compare-arrow">→</span><span class="compare-new">{new}</span></div>',
    ),
}

MOTION_RECIPES: dict[str, CSSRecipe] = {
    "stagger_rise": CSSRecipe(
        "Stagger Rise",
        "Elements rise up and fade in with staggered timing — elegant entrance",
        """.stagger > * {
  opacity: 0; transform: translateY(20px);
  animation: rise 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}
.stagger > *:nth-child(1) { animation-delay: 0s; }
.stagger > *:nth-child(2) { animation-delay: 0.08s; }
.stagger > *:nth-child(3) { animation-delay: 0.16s; }
.stagger > *:nth-child(4) { animation-delay: 0.24s; }
.stagger > *:nth-child(5) { animation-delay: 0.32s; }
.stagger > *:nth-child(6) { animation-delay: 0.40s; }
@keyframes rise { to { opacity: 1; transform: none; } }""",
        '<div class="stagger">{children}</div>',
    ),

    "reveal_clip": CSSRecipe(
        "Clip Path Reveal",
        "Content reveals by expanding clip-path — cinematic feel",
        """.reveal-clip {
  clip-path: inset(0 100% 0 0);
  animation: clip-reveal 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  animation-delay: 0.3s;
}
@keyframes clip-reveal { to { clip-path: inset(0 0% 0 0); } }""",
        '<div class="reveal-clip">{content}</div>',
    ),

    "scale_in": CSSRecipe(
        "Scale In",
        "Element scales from 0.8 to 1.0 — subtle entrance with presence",
        """.scale-in {
  opacity: 0; transform: scale(0.85);
  animation: scale-enter 0.5s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  animation-delay: 0.2s;
}
@keyframes scale-enter { to { opacity: 1; transform: none; } }""",
        '<div class="scale-in">{content}</div>',
    ),
}


# ═══════════════════════════════════════════════════════════════════
# EMOTIONAL ANALYSIS — Reads content and FEELS it
# ═══════════════════════════════════════════════════════════════════

EMOTION_PATTERNS: dict[str, dict] = {
    "unstoppable_momentum": {
        "signals": ["growth", "312%", "accelerat", "explosive", "scale", "momentum",
                    "hockey stick", "10x", "100x", "tripled", "doubled"],
        "signature": EmotionalSignature(
            primary_emotion="unstoppable_momentum",
            intensity=0.9,
            energy="kinetic",
            temperature="hot",
            weight="heavy",
            movement="ascending",
            texture="sharp",
        ),
        "narrative": "This is a rocket. Don't decorate — get out of the way and let the numbers scream.",
    },
    "quiet_confidence": {
        "signals": ["retention", "97%", "99%", "net revenue", "payback", "ltv", "cac",
                    "unit economics", "margin", "profitable", "efficient"],
        "signature": EmotionalSignature(
            primary_emotion="quiet_confidence",
            intensity=0.5,
            energy="still",
            temperature="neutral",
            weight="grounded",
            movement="static",
            texture="soft",
        ),
        "narrative": "Quiet power. Let the metrics sit in silence. No fanfare needed — the numbers speak alone.",
    },
    "visceral_pain": {
        "signals": ["broken", "fail", "lost", "waste", "painful", "frustrat",
                    "fragmented", "manual", "dying", "bleeding", "crisis"],
        "signature": EmotionalSignature(
            primary_emotion="visceral_pain",
            intensity=0.85,
            energy="building",
            temperature="cold",
            weight="heavy",
            movement="static",
            texture="sharp",
        ),
        "narrative": "Make it hurt. The audience should feel uncomfortable. Tension IS the design.",
    },
    "liberating_simplicity": {
        "signals": ["one api", "single", "unified", "simple", "replaces", "instead of",
                    "15 minutes", "one click", "all-in-one", "zero config"],
        "signature": EmotionalSignature(
            primary_emotion="liberating_simplicity",
            intensity=0.7,
            energy="releasing",
            temperature="warm",
            weight="light",
            movement="expanding",
            texture="soft",
        ),
        "narrative": "Relief. Breathe. Open space. The solution should FEEL as simple as it IS.",
    },
    "massive_scale": {
        "signals": ["billion", "trillion", "$840B", "$1T", "tam", "market size",
                    "million users", "global", "worldwide", "every"],
        "signature": EmotionalSignature(
            primary_emotion="massive_scale",
            intensity=0.9,
            energy="still",
            temperature="cold",
            weight="heavy",
            movement="expanding",
            texture="geometric",
        ),
        "narrative": "One number. Impossibly large. It fills the room. Nothing else matters on this slide.",
    },
    "founder_trust": {
        "signals": ["team", "built by", "ex-stripe", "ex-google", "years experience",
                    "shipped", "scaled", "operator", "founded"],
        "signature": EmotionalSignature(
            primary_emotion="founder_trust",
            intensity=0.6,
            energy="still",
            temperature="warm",
            weight="grounded",
            movement="static",
            texture="soft",
        ),
        "narrative": "Warmth and competence. These are real people with real track records. Make it human.",
    },
    "future_vision": {
        "signals": ["raising", "series a", "series b", "vision", "roadmap", "next",
                    "by 2027", "path to", "ambition", "potential"],
        "signature": EmotionalSignature(
            primary_emotion="future_vision",
            intensity=0.8,
            energy="building",
            temperature="warm",
            weight="floating",
            movement="ascending",
            texture="liquid",
        ),
        "narrative": "Forward pull. The future is bright and you can almost see it. Create aspiration.",
    },
    "competitive_dominance": {
        "signals": ["only", "first", "no one else", "moat", "unfair advantage",
                    "patent", "proprietary", "10x better", "vs", "competitor"],
        "signature": EmotionalSignature(
            primary_emotion="competitive_dominance",
            intensity=0.75,
            energy="still",
            temperature="cold",
            weight="heavy",
            movement="static",
            texture="sharp",
        ),
        "narrative": "Absolute authority. The winner doesn't argue — they state. One line that ends the debate.",
    },
}


def analyze_emotion(
    intent: str,
    headline: str = "",
    subheadline: str = "",
    bullets: list[Any] | None = None,
    stat_blocks: list[Any] | None = None,
    body: str = "",
) -> EmotionalSignature:
    """Read the content and extract its emotional character."""
    bullets = bullets or []
    stat_blocks = stat_blocks or []
    
    corpus = " ".join([
        intent, headline, subheadline, body,
        " ".join(str(b.get("label", b) if isinstance(b, dict) else b) for b in bullets),
        " ".join(str(b.get("detail", "") if isinstance(b, dict) else "") for b in bullets),
        " ".join(str(s.get("label", "") if isinstance(s, dict) else "") for s in stat_blocks),
        " ".join(str(s.get("value", "") if isinstance(s, dict) else "") for s in stat_blocks),
    ]).lower()
    
    # Score each emotion
    scores: list[tuple[float, str]] = []
    for emotion_id, pattern in EMOTION_PATTERNS.items():
        score = sum(1 for sig in pattern["signals"] if sig.lower() in corpus)
        if score > 0:
            scores.append((score, emotion_id))
    
    scores.sort(key=lambda x: x[0], reverse=True)
    
    if not scores:
        # Default based on intent
        intent_emotions = {
            "title": "future_vision",
            "problem": "visceral_pain",
            "solution": "liberating_simplicity",
            "market": "massive_scale",
            "traction": "unstoppable_momentum",
            "team": "founder_trust",
            "ask": "future_vision",
            "competition": "competitive_dominance",
            "how_it_works": "liberating_simplicity",
            "business_model": "quiet_confidence",
            "finances": "unstoppable_momentum",
            "financials": "unstoppable_momentum",
        }
        emotion_id = intent_emotions.get(intent, "quiet_confidence")
    else:
        emotion_id = scores[0][1]
    
    return EMOTION_PATTERNS[emotion_id]["signature"]


# ═══════════════════════════════════════════════════════════════════
# DECK COLOR COHERENCE — Brand-unified palettes with emotional variation
# ═══════════════════════════════════════════════════════════════════

@dataclass
class DeckPalette:
    """A unified color system for an entire deck.
    
    Instead of each slide having a completely different color world,
    the deck has ONE brand palette with emotional variations:
    - dark_intense: for high-energy, data, problem slides
    - dark_calm: for confident, authoritative content
    - light_open: for solution, simplicity, breathing room
    - light_warm: for team, trust, human content
    - gradient_hero: for cover and closing (aspirational)
    """
    # Brand identity (stays consistent)
    accent: str
    accent_muted: str
    brand_dark: str          # Darkest shade in the palette
    brand_surface: str       # Dark surface (elevated)
    brand_light: str         # Light background
    brand_warm: str          # Warm light background
    
    def dark_intense(self) -> dict:
        """High-energy dark slide (traction, problem with data)."""
        return {
            "base": self.brand_dark,
            "surface": self.brand_surface,
            "text": "#ffffff",
            "text_muted": "rgba(255,255,255,.45)",
            "accent": self.accent,
            "glow": f"{self.accent}18",
            "gradient": f"linear-gradient(160deg, {self.brand_dark} 0%, {self.brand_surface} 100%)",
        }
    
    def dark_calm(self) -> dict:
        """Confident dark slide (market, competition)."""
        return {
            "base": self.brand_dark,
            "surface": self.brand_surface,
            "text": "#f0f0f0",
            "text_muted": "rgba(255,255,255,.4)",
            "accent": self.accent_muted,
            "glow": f"{self.accent_muted}12",
            "gradient": f"linear-gradient(180deg, {self.brand_dark} 0%, {self.brand_surface} 100%)",
        }
    
    def light_open(self) -> dict:
        """Clean light slide (solution, how it works)."""
        return {
            "base": self.brand_light,
            "surface": "#ffffff",
            "text": "#1a1a1a",
            "text_muted": "rgba(0,0,0,.45)",
            "accent": self.accent,
            "glow": f"{self.accent}0a",
            "gradient": f"linear-gradient(180deg, {self.brand_light} 0%, #ffffff 100%)",
        }
    
    def light_warm(self) -> dict:
        """Warm light slide (team, trust)."""
        return {
            "base": self.brand_warm,
            "surface": "#ffffff",
            "text": "#1a1a1a",
            "text_muted": "rgba(0,0,0,.4)",
            "accent": self.accent,
            "glow": f"{self.accent}08",
            "gradient": f"linear-gradient(180deg, {self.brand_warm} 0%, {self.brand_light} 100%)",
        }
    
    def gradient_hero(self) -> dict:
        """Dramatic gradient for cover/closing."""
        return {
            "base": self.brand_dark,
            "surface": self.brand_surface,
            "text": "#ffffff",
            "text_muted": "rgba(255,255,255,.5)",
            "accent": self.accent,
            "glow": f"{self.accent}20",
            "gradient": f"linear-gradient(155deg, {self.brand_dark} 0%, {self.brand_surface} 60%, {self.accent}08 100%)",
        }


# Pre-built palettes for common brand archetypes
DECK_PALETTES: dict[str, DeckPalette] = {
    "ember": DeckPalette(
        accent="#F97316",
        accent_muted="#EA580C",
        brand_dark="#0c0a09",
        brand_surface="#1c1917",
        brand_light="#fafaf9",
        brand_warm="#fef7f0",
    ),
    "indigo": DeckPalette(
        accent="#6366f1",
        accent_muted="#818cf8",
        brand_dark="#0f0d1a",
        brand_surface="#1e1b2e",
        brand_light="#f8f8ff",
        brand_warm="#f5f3ff",
    ),
    "emerald": DeckPalette(
        accent="#10b981",
        accent_muted="#34d399",
        brand_dark="#0a0f0d",
        brand_surface="#1a2420",
        brand_light="#f0fdf4",
        brand_warm="#f7fdf9",
    ),
    "rose": DeckPalette(
        accent="#f43f5e",
        accent_muted="#fb7185",
        brand_dark="#0f0a0b",
        brand_surface="#1f1518",
        brand_light="#fff1f2",
        brand_warm="#fef2f4",
    ),
    "midnight": DeckPalette(
        accent="#0ea5e9",
        accent_muted="#38bdf8",
        brand_dark="#0a0e14",
        brand_surface="#172032",
        brand_light="#f0f9ff",
        brand_warm="#f0f7ff",
    ),
    "gold": DeckPalette(
        accent="#d97706",
        accent_muted="#f59e0b",
        brand_dark="#0f0c08",
        brand_surface="#1c1810",
        brand_light="#fffbeb",
        brand_warm="#fef9ec",
    ),
}


def _select_color_story(
    emotion: EmotionalSignature,
    deck_palette: Optional[DeckPalette] = None,
) -> dict:
    """Map emotional signature to a color mode from the deck palette.
    
    This ensures ALL slides share the same brand colors, but each slide
    uses a different MODE (dark intense, light open, etc.) based on emotion.
    """
    if deck_palette is None:
        deck_palette = DECK_PALETTES["ember"]  # Default
    
    # Map emotion → palette mode
    if emotion.energy == "kinetic" or emotion.intensity > 0.8:
        return deck_palette.dark_intense()
    elif emotion.primary_emotion in ("visceral_pain", "competitive_dominance"):
        return deck_palette.dark_intense()
    elif emotion.primary_emotion in ("massive_scale",):
        return deck_palette.dark_calm()
    elif emotion.primary_emotion == "liberating_simplicity":
        return deck_palette.light_open()
    elif emotion.primary_emotion in ("founder_trust",):
        return deck_palette.light_warm()
    elif emotion.primary_emotion == "future_vision":
        return deck_palette.gradient_hero()
    elif emotion.primary_emotion == "quiet_confidence":
        return deck_palette.light_open()
    elif emotion.temperature == "warm" and emotion.energy in ("still", "releasing"):
        return deck_palette.light_warm()
    elif emotion.temperature == "cold":
        return deck_palette.dark_calm()
    else:
        return deck_palette.dark_calm()


def _select_recipes(emotion: EmotionalSignature, intent: str) -> list[CSSRecipe]:
    """Pick the right CSS recipes based on emotional signature."""
    recipes = []
    
    # Background recipe
    if emotion.energy == "kinetic" or emotion.intensity > 0.8:
        bg_key = "kinetic_gradient"
    elif emotion.energy == "still" and emotion.temperature in ("cold", "neutral"):
        bg_key = "cold_precision"
    elif emotion.temperature == "warm":
        bg_key = "warm_presence"
    else:
        bg_key = "still_depth"
    
    bg_options = BACKGROUND_RECIPES.get(bg_key, BACKGROUND_RECIPES["still_depth"])
    recipes.append(random.choice(bg_options))
    
    # Accent recipe based on movement
    if emotion.movement == "ascending":
        recipes.append(random.choice(ACCENT_RECIPES["glow_pulse"]))
    elif emotion.texture == "sharp":
        recipes.append(random.choice(ACCENT_RECIPES["diagonal_slash"]))
    elif emotion.energy == "releasing":
        recipes.append(random.choice(ACCENT_RECIPES["underline_draw"]))
    else:
        recipes.append(random.choice(ACCENT_RECIPES["corner_badge"]))
    
    # Motion recipe
    if emotion.energy in ("kinetic", "building"):
        recipes.append(MOTION_RECIPES["reveal_clip"])
    elif emotion.weight == "heavy":
        recipes.append(MOTION_RECIPES["scale_in"])
    else:
        recipes.append(MOTION_RECIPES["stagger_rise"])
    
    return recipes


def _select_composition(emotion: EmotionalSignature, intent: str) -> str:
    """Pick composition strategy based on emotional character."""
    if emotion.weight == "heavy" and emotion.energy == "still":
        return "center_float"
    elif emotion.energy == "kinetic" or emotion.movement == "ascending":
        return "asymmetric_anchor"
    elif emotion.movement == "expanding":
        return "bleed_right"
    elif intent in ("team", "business_model", "how_it_works"):
        return "golden_split"
    else:
        return "vertical_rhythm"


def _select_typography(emotion: EmotionalSignature, intent: str, has_big_number: bool) -> str:
    """Pick typography treatment."""
    if has_big_number and emotion.intensity > 0.7:
        return "mono_data"
    elif emotion.primary_emotion in ("massive_scale", "visceral_pain"):
        return "massive_statement"
    elif emotion.temperature == "warm" and emotion.energy in ("still", "releasing"):
        return "editorial_serif"
    else:
        return "split_weight"


def generate_design_brief(
    intent: str,
    headline: str = "",
    subheadline: str = "",
    bullets: list[Any] | None = None,
    stat_blocks: list[Any] | None = None,
    body: str = "",
    previous_emotions: list[str] | None = None,
    deck_palette: Optional[DeckPalette] = None,
) -> DesignBrief:
    """
    The main entry point. Reads content, feels it, generates specific design instructions.
    
    Args:
        deck_palette: If provided, ensures color coherence across all slides.
                      Use DECK_PALETTES["ember"] or create a custom DeckPalette.
    
    Returns a DesignBrief with EXECUTABLE CSS recipes — not vague adjectives.
    """
    previous_emotions = previous_emotions or []
    stat_blocks = stat_blocks or []
    bullets = bullets or []
    
    # 1. Feel the content
    emotion = analyze_emotion(intent, headline, subheadline, bullets, stat_blocks, body)
    
    # 2. Get the emotional narrative
    emotion_data = EMOTION_PATTERNS.get(emotion.primary_emotion, {})
    narrative = emotion_data.get("narrative", "Design for maximum impact with minimum elements.")
    
    # 3. Select color story (now using unified deck palette)
    color_story = _select_color_story(emotion, deck_palette)
    
    # 4. Select CSS recipes
    css_recipes = _select_recipes(emotion, intent)
    
    # 5. Select composition
    composition = _select_composition(emotion, intent)
    
    # 6. Select typography
    has_big_number = bool(stat_blocks) and any(
        isinstance(s, dict) and s.get("value") for s in stat_blocks
    )
    typography_rule = _select_typography(emotion, intent, has_big_number)
    
    # 7. Build forbidden list (what NOT to do based on emotion)
    forbidden = _build_forbidden(emotion, intent)
    
    # 8. Determine accent moment
    accent_moment = _determine_accent(emotion, intent, stat_blocks, headline)
    
    return DesignBrief(
        emotion=emotion,
        narrative=narrative,
        css_recipes=css_recipes,
        color_story=color_story,
        typography_rule=typography_rule,
        composition=composition,
        forbidden=forbidden,
        accent_moment=accent_moment,
    )


def _build_forbidden(emotion: EmotionalSignature, intent: str) -> list[str]:
    """What NOT to do — context-specific prohibitions."""
    forbidden = [
        "Never use more than 2 font sizes on one slide",
        "Never put colored backgrounds behind numbers",
        "Never use cards with borders for metrics",
    ]
    
    if emotion.energy == "still":
        forbidden.append("No animations, no movement — let stillness be the design")
    
    if emotion.weight == "heavy":
        forbidden.append("No light/playful elements — this slide has gravity")
    
    if emotion.primary_emotion == "visceral_pain":
        forbidden.extend([
            "No bright colors — pain is dark and cold",
            "No rounded corners — sharp edges for sharp problems",
            "No images — let the words cut",
        ])
    
    if emotion.primary_emotion == "liberating_simplicity":
        forbidden.extend([
            "No complexity — if it takes more than 3 seconds to understand, it's wrong",
            "No dark backgrounds — simplicity is light and open",
        ])
    
    if emotion.primary_emotion == "quiet_confidence":
        forbidden.extend([
            "No large text — confidence doesn't shout",
            "No accent colors on metrics — let monochrome do the talking",
        ])
    
    return forbidden


def _determine_accent(
    emotion: EmotionalSignature, 
    intent: str, 
    stat_blocks: list[Any],
    headline: str,
) -> str:
    """Where should the single accent color hit go?"""
    if stat_blocks and emotion.intensity > 0.7:
        # Accent on the most important number
        return "On the largest/most impressive metric value only"
    elif emotion.primary_emotion == "visceral_pain":
        return "On the single most painful word in the headline"
    elif intent == "solution":
        return "On the product name or key differentiator"
    elif intent == "ask":
        return "On the fundraise amount — nothing else"
    else:
        return "On one element only — the focal point of the slide"


# ═══════════════════════════════════════════════════════════════════
# FORMAT FOR LLM — Converts brief into an LLM-digestible prompt section
# ═══════════════════════════════════════════════════════════════════

def format_brief_for_llm(brief: DesignBrief) -> str:
    """Convert the design brief into prompt text for the LLM designer."""
    
    lines = []
    lines.append("═══ EMOTIONAL DESIGN BRIEF ═══")
    lines.append(f"CREATIVE DIRECTION: {brief.narrative}")
    lines.append(f"FEELING: {brief.emotion.primary_emotion} | "
                 f"energy={brief.emotion.energy} | "
                 f"temperature={brief.emotion.temperature} | "
                 f"weight={brief.emotion.weight}")
    lines.append("")
    
    # Color story
    lines.append("COLOR PALETTE (use these exact values):")
    for key, value in brief.color_story.items():
        if key != "reasoning":
            lines.append(f"  {key}: {value}")
    lines.append(f"  WHY: {brief.color_story.get('reasoning', '')}")
    lines.append("")
    
    # Composition
    comp_recipe = COMPOSITION_RECIPES.get(brief.composition)
    if comp_recipe:
        lines.append(f"COMPOSITION: {comp_recipe.name}")
        lines.append(f"  {comp_recipe.description}")
        lines.append(f"  CSS: {comp_recipe.css_code[:200]}...")
    lines.append("")
    
    # Typography
    typo_recipe = TYPOGRAPHY_RECIPES.get(brief.typography_rule)
    if typo_recipe:
        lines.append(f"TYPOGRAPHY: {typo_recipe.name}")
        lines.append(f"  {typo_recipe.description}")
        lines.append(f"  CSS: {typo_recipe.css_code}")
    lines.append("")
    
    # CSS recipes to use
    lines.append("CSS TECHNIQUES TO USE (implement these):")
    for recipe in brief.css_recipes:
        lines.append(f"  ● {recipe.name}: {recipe.description}")
        lines.append(f"    CSS:")
        for css_line in recipe.css_code.split("\n")[:8]:
            lines.append(f"      {css_line}")
        lines.append("")
    
    # Accent
    lines.append(f"ACCENT PLACEMENT: {brief.accent_moment}")
    lines.append("")
    
    # Forbidden
    lines.append("FORBIDDEN (do NOT do these):")
    for f in brief.forbidden:
        lines.append(f"  ✕ {f}")
    
    return "\n".join(lines)
