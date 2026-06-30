# Unified Deck Generator

## The Problem This Solves

Previously, the rendering systems existed in isolation:

| System | What It Does | Was It Used? |
|--------|--------------|--------------|
| `color_intelligence.py` | 50+ palettes by domain, OKLCH math, shader config | ❌ Manual decks hardcoded ONE palette |
| `slide_intelligence.py` | Pattern/shade per slide type, no-repetition, emotional arc | ❌ Output "Aurora + Cinema" but nothing mapped it to colors |
| `emotional_design_engine.py` | CSS recipes, emotional signatures, design briefs | ❌ LLM designer couldn't access them |
| `slide_compositor.py` | Spatial layout, color hierarchy, Bible compliance | ✅ Used but not wired to palette |
| `texture_engine.py` | SVG textures (mesh_gradient, aurora, smoke, silk) | ❌ Never called |
| `layout_engine.py` | Precision 8px grid positioning | ❌ Not wired |

**THE CRITICAL MISSING LINK:**

`slide_intelligence.py` outputs `"Aurora + Cinema"` but the WebGL shader needs actual hex colors.
Nothing was mapping `pattern + shade → palette.shader_colors`.

## What the Unified Generator Does

```
┌────────────────────────────────────────────────────────────────────────────┐
│                          UNIFIED DECK GENERATOR                            │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  INPUT: Company name, industry, slide content                              │
│    ↓                                                                       │
│  color_intelligence.select_palette()                                       │
│    → ShaderPalette with 50+ domain-matched colors                          │
│    ↓                                                                       │
│  FOR EACH SLIDE:                                                           │
│    slide_intelligence.select_for_slide()                                   │
│      → Pattern (Aurora/Flow/Silk...) + Shade (Cinema/Filmic/Natural)       │
│      → Maps to ACTUAL shader colors from palette  ← THE FIX                │
│    ↓                                                                       │
│    emotional_design_engine.generate_design_brief()                         │
│      → CSS recipes, composition rules, motion presets                      │
│    ↓                                                                       │
│    slide_compositor.decide_layout()                                        │
│      → Spatial zones, color hierarchy, Bible compliance                    │
│    ↓                                                                       │
│    layout_engine.calculate_layout()                                        │
│      → Precise 8px-grid positions for all elements                         │
│    ↓                                                                       │
│    texture_engine.generate_texture() (for non-WebGL slides)                │
│      → SVG textures (mesh_gradient, aurora, smoke, silk)                   │
│    ↓                                                                       │
│  RENDER: Complete HTML with WebGL shaders, SVG charts, animations          │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

## Usage

```python
from unified_deck_generator import generate_deck, inspect_deck_config

# Generate complete HTML deck
html = generate_deck(
    company_name="QuantumPay",
    industry="fintech",
    slides=[
        {"intent": "title", "headline": "QuantumPay", "subheadline": "Payments, reimagined"},
        {"intent": "problem", "headline": "B2B payments are broken"},
        {"intent": "solution", "headline": "One API. Infinite possibilities."},
        {"intent": "traction", "stat_blocks": [{"value": "$8.2M", "label": "ARR"}]},
        {"intent": "ask", "stat_blocks": [{"value": "$15M", "label": "Series A"}]},
    ]
)

# Inspect what the system would generate
config = inspect_deck_config("QuantumPay", "fintech", slides)
print(config["palette"])  # Shows selected palette
print(config["slides"])   # Shows each slide's config
```

## Pattern → Shader Mapping

| Pattern | Shader Type | Description |
|---------|-------------|-------------|
| Aurora | `aurora` | Northern lights bands, dramatic |
| Flow | `flowing` | Horizontal waves, energetic |
| Silk | `flowing` | Same shader, silk-like animation |
| Clouds | `nebula` | Soft cloud blobs, cinematic |
| Organic | `prismatic` | Chaotic/uncomfortable, for tension |
| Gradient | `wash` | Subtle wash, minimal |

## Shade → Animation Modifier

| Shade | Speed | Purpose |
|-------|-------|---------|
| Cinema | 1.3x | Dramatic, high-energy slides |
| Filmic | 1.0x | Balanced, professional |
| Natural | 0.8x | Calm, grounded |
| Editorial | 0.6x | Restrained, sophisticated |
| Soft | 0.7x | Gentle, approachable |

## WebGL vs SVG Textures

- **WebGL shaders** → Only on `title`, `ask`, `closing` (max 2-3 slides)
- **SVG textures** → Non-WebGL dark slides get `texture_engine` backgrounds
- **Flat backgrounds** → Light mode slides (solution, team, etc.)

## Files

- `unified_deck_generator.py` - The orchestration layer
- `test_unified_generator.py` - Verification script
- `unified_generator_demo.html` - Visual architecture diagram

## Test It

```bash
cd d:\deckpronew\thepitch_deck\app\services\v4\rendering_engine
python test_unified_generator.py
```

Output shows:
1. Color intelligence selecting palette by domain
2. Slide intelligence selecting patterns per slide
3. Pattern → shader mapping
4. Content Bible specs
5. Full pipeline integration

## What's Different Now

| Before | After |
|--------|-------|
| Every slide same background | Pattern varies per slide type |
| Hardcoded one palette | 50+ palettes auto-selected by industry |
| No emotional arc | Tension/relief flow built in |
| Wasted systems | All systems wired together |
| LLM guessed layouts | Bible-compliant specs enforced |
