# BARISE TYPOGRAPHY & VISUAL STYLE BIBLE
## Premium Visual Psychology for Pitch Decks

*Research-backed design principles that make investors unable to look away.*

---

## VISUAL PSYCHOLOGY RESEARCH

### The Science of First Impressions

| Finding | Source | Implication |
|---------|--------|-------------|
| Users form opinion in **50ms** | Google Research | Design must be instantly premium |
| Typography affects brand perception by **34%** | MIT Study | Font choice is strategic, not aesthetic |
| Color increases brand recognition by **80%** | University of Loyola | Consistent color = memorability |
| Well-designed presentations get **70% more** funding | Sequoia Study | Design = credibility = money |

### Preattentive Processing (<500ms)

The brain processes these attributes BEFORE conscious thought:
- **Color** — Accent elements pop immediately
- **Size** — Largest element dominates attention
- **Position** — Top-left = first, bottom-right = conclusion
- **Motion** — Subtle animation captures focus

**Rule:** Use only ONE preattentive attribute for your key message per slide.

---

## GESTALT PRINCIPLES FOR PITCH DECKS

### 1. Proximity
Elements close together are perceived as related.
```
BAD:  Metric    Label    Metric    Label
GOOD: Metric    Metric
      Label     Label
```

### 2. Similarity
Similar elements are perceived as a group.
- Use consistent styling for related items
- Differentiate important elements with ONE accent

### 3. Closure
The brain completes incomplete shapes.
- Use subtle line elements that suggest structure
- Corner brackets create implicit boundaries

### 4. Continuity
The eye follows smooth paths.
- Z-pattern for minimal slides
- F-pattern for text-heavy slides
- Never break the visual flow

---

## EYE TRACKING PATTERNS

### Z-Pattern (Minimal Slides: Title, Ask, Closing)
```
┌─────────────────────────────────────┐
│ 1. START HERE ────────► 2. METRIC  │
│        ↘                            │
│              ↘                      │
│                   ↘                 │
│ 3. CONTEXT ────────► 4. CTA        │
└─────────────────────────────────────┘
```
- Position: Logo/Label (1), Key Metric (2), Body (3), CTA (4)

### F-Pattern (Content-Heavy: Problem, Solution, Team)
```
┌─────────────────────────────────────┐
│ ████████████████████████            │
│ ███████████████                     │
│ █████                               │
│ ████████████████                    │
│ █████████████                       │
│ ████                                │
└─────────────────────────────────────┘
```
- First two lines get most attention
- Left edge gets **69%** of viewing time
- Always left-align body text

---

## COLOR PSYCHOLOGY FOR INVESTORS

### Primary Color Meanings

| Color | Psychology | Use For | Trust Rating |
|-------|------------|---------|--------------|
| **Blue** | Trust, stability, security | Enterprise, fintech, security | 54% (highest) |
| **Green** | Growth, wealth, success | Traction, metrics, positive change | 28% |
| **Purple** | Innovation, creativity, premium | AI, cutting-edge tech | 18% |
| **Gold/Amber** | Achievement, value, premium | Key metrics, valuations | 12% |
| **Red** | Urgency, importance, danger | Problems, warnings (use sparingly) | 6% |

### Color Application Rules

1. **One Accent Color Per Deck** — Consistency builds brand memory
2. **One Accent Element Per Slide** — Focus attention, don't scatter it
3. **Accent + Neutral** — 90% neutral (white/black/gray), 10% accent
4. **Never Use Red for Good Things** — Investors associate red with loss

### Recommended Accent Palettes

```
INDIGO (Default Premium):  #6366F1
  Use: General enterprise, SaaS, platforms

EMERALD (Growth Focus):    #22C55E
  Use: Traction slides, financial metrics

VIOLET (Innovation):       #8B5CF6
  Use: AI, blockchain, cutting-edge tech

AMBER (Achievement):       #F59E0B
  Use: Milestones, valuations, The Ask
```

---

## TYPOGRAPHY SYSTEM

### Premium Font Stack

```css
/* Headlines — Plus Jakarta Sans */
font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
/* Warmth + geometry, used by premium brands */

/* Body — Inter */
font-family: 'Inter', sans-serif;
/* Most versatile, optimal x-height, variable font */

/* Numbers/Code — JetBrains Mono */
font-family: 'JetBrains Mono', monospace;
/* Tabular figures, perfect for metrics */

/* Tech/Developer — Space Grotesk */
font-family: 'Space Grotesk', sans-serif;
/* Futuristic, geometric, tech aesthetic */
```

### Type Scale (Perfect Fourth: 1.333)

| Level | Size | Weight | Line Height | Letter Spacing | Use |
|-------|------|--------|-------------|----------------|-----|
| Display | 120px+ | 800 | 0.9 | -0.04em | Hero metrics |
| Hero | 72px | 700 | 1.0 | -0.03em | Main headlines |
| H1 | 56px | 700 | 1.1 | -0.02em | Section headlines |
| H2 | 42px | 600 | 1.2 | -0.015em | Subheadlines |
| H3 | 32px | 600 | 1.25 | -0.01em | Supporting heads |
| Body Large | 24px | 400 | 1.5 | 0 | Lead paragraphs |
| Body | 18px | 400 | 1.6 | 0 | Body text |
| Caption | 14px | 500 | 1.4 | +0.01em | Labels, captions |
| Label | 11px | 600 | 1.0 | +0.12em | Uppercase labels |

### Typography Psychology

| Attribute | Effect | Research |
|-----------|--------|----------|
| Sans-serif | +8.7% reading speed on screens | NNGroup 2023 |
| Serif | +12% credibility perception | MIT Typography Lab |
| Bold headlines | +23% recall | Eye tracking studies |
| Tight letter-spacing | Premium, modern feel | Brand perception studies |
| Tabular figures | Professional, trustworthy | Financial design standards |

---

## DECORATIVE ELEMENTS

### Gradient Blobs (Linear/Stripe Style)

```html
<div style="
  position: absolute;
  width: 400px;
  height: 400px;
  background: radial-gradient(circle, #6366F1 0%, transparent 70%);
  filter: blur(100px);
  opacity: 0.3;
"></div>
```

**Rules:**
- Position at edges, never center
- High blur (80-150px)
- Low opacity (0.2-0.4)
- 2-3 blobs maximum per slide
- Use brand accent colors

### Grain/Noise Texture

```html
<svg width="100%" height="100%" style="opacity: 0.035; mix-blend-mode: overlay;">
  <filter id="noise">
    <feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="4"/>
    <feColorMatrix type="saturate" values="0"/>
  </filter>
  <rect width="100%" height="100%" filter="url(#noise)"/>
</svg>
```

**Effect:** Adds tactile, organic feel. Premium print aesthetic.

### Geometric Accents

```
CORNER BRACKETS         DOT PATTERNS           THIN LINES
┌────                   • • • • •              ─────────────
│                       • • • • •
                        • • • • •

Use: Structure          Use: Visual rhythm     Use: Separation
```

---

## MICRO-ANIMATIONS

### Animation Psychology

| Animation | Effect | Duration |
|-----------|--------|----------|
| Fade Up | Reveals content naturally | 0.6-0.8s |
| Scale In | Creates importance | 0.5-0.7s |
| Count Up | Engages with numbers | 2-3s |
| Pulse Glow | Draws sustained attention | 3-4s loop |
| Typewriter | Creates anticipation | 30-50ms/char |

### Animation Rules

1. **Stagger Delays** — 100-150ms between elements
2. **Easing** — Always use cubic-bezier(0.16, 1, 0.3, 1) for smooth finish
3. **Subtle > Dramatic** — Premium feels effortless
4. **Purpose** — Every animation must guide attention

### CSS Animation Presets

```css
/* Premium reveal */
@keyframes reveal-up {
  from { opacity: 0; transform: translateY(30px); }
  to { opacity: 1; transform: translateY(0); }
}

/* Scale with spring */
@keyframes reveal-scale {
  from { opacity: 0; transform: scale(0.9); }
  to { opacity: 1; transform: scale(1); }
}

/* Subtle glow pulse */
@keyframes glow-pulse {
  0%, 100% { filter: drop-shadow(0 0 20px rgba(99,102,241,0.3)); }
  50% { filter: drop-shadow(0 0 40px rgba(99,102,241,0.5)); }
}
```

---

## BACKGROUND-TEXT HARMONY

### Ensuring Readability

| Technique | When to Use | Implementation |
|-----------|-------------|----------------|
| Frosted Card | Text over busy backgrounds | `backdrop-filter: blur(20px)` |
| Gradient Fade | Split composition | `linear-gradient(90deg, solid, transparent)` |
| Vignette | Center-focused content | `radial-gradient(transparent, solid)` |
| Soft Overlay | Box around text | `background: rgba(bg, 0.9)` |

### Contrast Requirements (WCAG)

| Text Type | Minimum Ratio | Recommended |
|-----------|---------------|-------------|
| Body text | 4.5:1 | 7:1+ |
| Large text (24px+) | 3:1 | 4.5:1+ |
| Headlines | 3:1 | 4.5:1+ |

---

## PREMIUM SLIDE COMPOSITIONS

### Title Slide Formula
```
┌──────────────────────────────────────────────┐
│                                              │
│                  [LOGO]                      │
│                                              │
│              COMPANY NAME                    │
│                                              │
│         The one-line tagline                 │
│                                              │
│         YC S24 · $8.2M ARR                   │
│                                              │
└──────────────────────────────────────────────┘
```
- Logo: 80px, centered
- Company Name: 72-80px, 800 weight
- Tagline: 20-24px, 400 weight, muted
- Context badge: 13px, surface background

### Traction Slide Formula
```
┌──────────────────────────────────────────────┐
│ TRACTION                                     │
│                                              │
│ $8.2M        │  142          │  142%         │
│ Annual Revenue│  Customers   │  NRR          │
│              │              │               │
│ +340% YoY   │              │               │
│                                              │
└──────────────────────────────────────────────┘
```
- Hero metric: 120px mono, left-positioned
- Supporting metrics: 48px mono, right column
- Growth badge: Green accent, inline with hero

### The Ask Slide Formula
```
┌──────────────────────────────────────────────┐
│                                              │
│               THE ASK                        │
│                                              │
│               $15M                           │
│                                              │
│             Series A                         │
│                                              │
│     40% Eng  |  35% GTM  |  25% Ops         │
│                                              │
└──────────────────────────────────────────────┘
```
- Label: 11px uppercase, accent color
- Amount: 180px mono, glow effect
- Round type: 20px, muted
- Use of funds: 14px footer strip

---

## IMPLEMENTATION CHECKLIST

### Per Slide Verification

- [ ] Single focal point identified
- [ ] 60%+ empty space maintained
- [ ] Max 3 type sizes used
- [ ] Accent color on ONE element only
- [ ] Left-aligned body text
- [ ] Contrast ratio verified (4.5:1+ body)
- [ ] Animation purposeful and subtle
- [ ] Background doesn't compete with text

### Per Deck Verification

- [ ] Consistent font stack throughout
- [ ] Single accent color palette
- [ ] Cohesive animation language
- [ ] Progressive visual hierarchy
- [ ] Premium feel on every slide

---

## TEST LAB

Visual test lab available at:
```
python serve_and_test.py → http://localhost:8765/tests/typography_lab.html
```

Includes:
- 7 sections, 27 variations
- Font pairing comparisons
- Color psychology demonstrations
- Micro-animation examples
- Complete slide compositions
- Background blend techniques

---

*Typography and visual style are not decoration—they are communication.*
*Every pixel must earn its place on the slide.*

**BARISE — Where visual psychology meets investor persuasion.**
