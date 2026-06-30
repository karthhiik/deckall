# 2026 Illustration Bible
## Premium Pitch Deck Visual System

> Research Sources: CreativeBloq, Piktochart, Envato, SVGGenie (2025-2026 trends)

---

## Core Philosophy

**2026 is about authenticity over polish.** The AI-generated-everything era has made investors skeptical of overly perfect visuals. Modern pitch decks use:

- Hand-drawn authenticity over AI perfection
- Quiet graphic minimalism over visual noise
- Abstract geometry over human figures
- Single accent color consistency
- Purposeful motion over gratuitous animation

---

## 1. MONOLINE ICON SYSTEM

### Specifications
- **Stroke weight**: 1.5-2px consistent throughout
- **Viewbox**: 24×24 standard
- **Style**: No fills, only paths
- **Corners**: Rounded caps and joins (`stroke-linecap: round; stroke-linejoin: round`)

### Scaling Behavior
Works perfectly from 16px to 160px without modification.

```svg
<svg width="32" height="32" viewBox="0 0 24 24" 
     fill="none" stroke="currentColor" 
     stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
  <!-- icon paths -->
</svg>
```

### Core Business Icons
| Icon | Use Case |
|------|----------|
| rocket | Launch, growth, startups |
| chart | Analytics, metrics, traction |
| users | Team, customers, network |
| shield | Security, trust, compliance |
| lightning | Speed, performance, 10x |
| layers | Platform, stack, architecture |
| globe | Global, scale, market |
| cpu | AI/ML, technology, compute |
| target | Goals, focus, precision |
| trending | Growth, momentum, success |

---

## 2. ABSTRACT GEOMETRIC SHAPES

### Philosophy
**Zero human figures.** 2026 pitch decks use pure mathematical abstraction.

### Wireframe Primitives
- **Isometric Cube**: Represents structure, foundation, building blocks
- **Sphere Grid**: Represents network, global, interconnection
- **Torus Form**: Represents cycles, continuity, ecosystem

### Implementation
```svg
<!-- Wireframe with 0.3-0.5 stroke, 40-60% opacity -->
<g fill="none" stroke="var(--accent)" stroke-width="0.5" opacity="0.8">
  <!-- geometry paths -->
</g>
```

### Animation
- Slow rotation: 15-25 seconds per cycle
- Gentle float: 6-10 seconds
- Never distracting, always subtle

---

## 3. VISUAL METAPHORS

### Purpose
Instantly communicate business concepts without explanation.

### Approved Metaphors
| Concept | Visual | Use Case |
|---------|--------|----------|
| Growth | Ascending bars with arrow | Revenue, traction |
| Balance | Scale/seesaw | Trade-offs, equity |
| Network | Connected nodes | Platform effects |
| Funnel | Tapered shape | Conversion, sales |
| Security | Shield with check | Trust, compliance |
| Speed | Lightning bolt | Performance |

### Color Rules
- Primary shapes: `rgba(var(--accent), 0.2-0.5)` fill
- Strokes: `var(--accent)` or `var(--fg)`
- **Green (#22c55e) ONLY for positive indicators**

---

## 4. PROCESS DIAGRAMS

### 3-Step Flow Pattern
Most effective for pitch decks. More than 4 steps loses attention.

### Layout
```
[Step 1] ──→ [Step 2] ──→ [Step 3]
```

### Styling
- Step containers: 100×100px, 24px border-radius
- Numbered badges: JetBrains Mono, accent color
- Connecting arrows: 1.5px stroke, muted color
- Final step: Success green tint (if completion-focused)

### Animation
- Staggered reveal: 0.1s delay between steps
- Arrow draw-in: stroke-dasharray animation

---

## 5. GRADIENT MESH BACKGROUNDS

### Philosophy
Aurora-style organic color flows that add depth without competing with content.

### Specifications
| Property | Value |
|----------|-------|
| Blur | 60-100px |
| Opacity | 0.2-0.5 |
| Animation | morph 15-25s, float 6-10s |
| Count | 2-4 blobs maximum |

### Color Combinations (Dark Theme)
```css
/* Primary: Indigo-Violet */
radial-gradient(ellipse, rgba(99,102,241,0.4) 0%, transparent 50%)
radial-gradient(ellipse, rgba(139,92,246,0.3) 0%, transparent 50%)

/* Accent: Pink-Emerald (sparingly) */
radial-gradient(ellipse, rgba(236,72,153,0.25) 0%, transparent 50%)
radial-gradient(ellipse, rgba(34,197,94,0.2) 0%, transparent 50%)
```

### Positioning
- Primary blob: Top-left or bottom-right (-10% to 20% offset)
- Secondary blob: Opposite corner
- Never centered (creates bullseye effect)

---

## 6. GLASSMORPHISM CARDS

### Tiers
| Tier | Background | Blur | Border | Use Case |
|------|------------|------|--------|----------|
| Basic | rgba(255,255,255,0.05) | 20px | rgba(255,255,255,0.1) | Standard cards |
| Accent | rgba(99,102,241,0.1) gradient | 20px | rgba(99,102,241,0.2) | Featured items |
| Elevated | rgba(255,255,255,0.08) | 24px | rgba(255,255,255,0.15) | Hero content |

### Required Properties
```css
.glass {
  background: rgba(255,255,255,0.03);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 16px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.04);
}
```

---

## 7. DATA VISUALIZATION AS ART

### Philosophy
Remove everything except the data. No axis labels, no gridlines, no legends.

### Minimal Chart Rules
- **Bars**: Rounded corners (rx="4"), gradient opacity
- **Lines**: 2px stroke, area fill with gradient to transparent
- **Donuts**: 12px stroke width, single highlight segment
- **Sparklines**: 2px stroke, endpoint dot only

### Color Usage
```css
/* Growth/positive */
stroke: var(--success);  /* #22c55e */

/* Neutral data */
stroke: var(--accent);   /* #6366F1 */

/* Background/inactive */
stroke: var(--fg-dim);   /* rgba(255,255,255,0.15) */
```

---

## 8. DECORATIVE LINE SYSTEMS

### Types
| Element | Use Case |
|---------|----------|
| Corner brackets | Framing content areas |
| Divider lines | Section separation |
| Grid dots | Subtle background texture |
| Geometric accents | Premium feel |

### Opacity Levels
- Primary lines: 15-25%
- Dots/grids: 30-50%
- Accent elements: Full color with low opacity

---

## 9. ANIMATION GUIDELINES

### Approved Animations
| Animation | Duration | Easing | Use Case |
|-----------|----------|--------|----------|
| float | 4-8s | ease-in-out | Floating cards, icons |
| pulse | 2-4s | ease-in-out | Attention indicators |
| glow | 3-5s | ease-in-out | Emphasis, CTAs |
| rotate | 15-25s | linear | Geometric shapes |
| fadeUp | 0.6-1s | cubic-bezier(0.16,1,0.3,1) | Entry animation |

### Forbidden
- Bounce effects (cheap)
- Fast rotations (distracting)
- Infinite loops on content (annoying)
- Parallax scroll (outdated)

---

## 10. COLOR SYSTEM

### Primary Palette
```css
:root {
  /* Backgrounds */
  --bg: #0a0a0a;
  --bg-alt: #111111;
  
  /* Foreground */
  --fg: #ffffff;
  --fg-body: rgba(255,255,255,0.65);
  --fg-muted: rgba(255,255,255,0.4);
  --fg-dim: rgba(255,255,255,0.15);
  
  /* Accent - ONE COLOR */
  --accent: #6366F1;
  --accent-rgb: 99,102,241;
  
  /* Success - METRICS ONLY */
  --success: #22c55e;
  
  /* Borders */
  --border: rgba(255,255,255,0.08);
}
```

### Critical Rules
1. **ONE accent color** (#6366F1 indigo) throughout entire deck
2. **Green (#22c55e) ONLY for positive deltas** like +340%, +$2.4M
3. **Never use green for backgrounds**, icons, or decorative elements
4. **Muted palette** with intentional accent pops

---

## Quick Reference

### File: `tests/illustration_lab.html`
- 10 sections demonstrating all illustration patterns
- Keyboard navigation: Arrow keys
- Live preview at: `http://localhost:8765/tests/illustration_lab.html`

### Integration with Other Systems
- Typography: See `TYPOGRAPHY_STYLE_BIBLE.md`
- Content placement: See `CONTENT_PLACEMENT_BIBLE.md`
- Data visualization: See `DATA_VIZ_BIBLE.md`
- Reference implementation: `tests/typography_lab.html` (gold standard)

---

*Last updated: 2026 Q2*
*Research sources: CreativeBloq 2026 Trends, Piktochart Design Guide, Envato Elements, SVGGenie AI Report*
