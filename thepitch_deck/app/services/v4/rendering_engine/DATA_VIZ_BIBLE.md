# BARISE DATA VISUALIZATION BIBLE
## Psychology-Driven Chart System for Pitch Decks

*Beyond Chronicles. Beyond Gamma. Beyond Beautiful.ai. This is the science of visual persuasion.*

---

## CORE PHILOSOPHY

**Charts in pitch decks are NOT dashboards. They are EMOTIONAL.**

A traction chart should make investors lean forward.
A market size bubble should make them gasp.
Every curve, every color, every animation serves the narrative.

### The Research Foundation

| Principle | Source | Impact |
|-----------|--------|--------|
| Preattentive Processing | Healey & Enns (2012) | Visual attributes processed in <500ms |
| Data-Ink Ratio | Edward Tufte | Remove non-data-ink, maximize signal |
| Cognitive Load | Sweller (1988) | Working memory: 7±2 chunks |
| Investor Attention | DocSend 2024-2026 | 2:24-3:44 avg viewing time |
| First Impression | Whitepage Studio | 70% decision in first 3 slides |
| Chart Comprehension | Heer & Bostock (2010) | Position > Length > Angle > Area > Color |

---

## PREATTENTIVE VISUAL ATTRIBUTES

These are processed by the brain in **under 500 milliseconds** — before conscious thought:

### Tier 1: Immediate (< 100ms)
| Attribute | Use Case | Power |
|-----------|----------|-------|
| **Color Hue** | Categorical distinction | ⚡⚡⚡⚡⚡ |
| **Position** | Quantitative comparison | ⚡⚡⚡⚡⚡ |
| **Size** | Magnitude comparison | ⚡⚡⚡⚡ |
| **Motion** | Attention direction | ⚡⚡⚡⚡⚡ |

### Tier 2: Fast (100-250ms)
| Attribute | Use Case | Power |
|-----------|----------|-------|
| **Orientation** | Grouping, direction | ⚡⚡⚡ |
| **Line Length** | Comparison | ⚡⚡⚡⚡ |
| **Curvature** | Shape distinction | ⚡⚡ |

### Tier 3: Processed (250-500ms)
| Attribute | Use Case | Power |
|-----------|----------|-------|
| **Enclosure** | Grouping | ⚡⚡ |
| **Density** | Magnitude | ⚡⚡ |
| **Shape** | Category | ⚡⚡ |

**BARISE Rule:** Use only Tier 1 attributes for primary data encoding. Tier 2-3 for supporting context.

---

## TUFTE'S DATA-INK MAXIMIZATION

Edward Tufte's principle: **Maximize the data-ink ratio.**

```
Data-Ink Ratio = Ink used for data / Total ink used
```

### What to REMOVE (Non-Data-Ink)
- ❌ Gridlines (or make them barely visible: 6% opacity)
- ❌ Axis lines (implied by data points)
- ❌ Legend boxes (integrate labels inline)
- ❌ 3D effects (distort perception)
- ❌ Gradient fills on data (obscure values)
- ❌ Decorative icons
- ❌ Chart borders

### What to KEEP (Data-Ink)
- ✓ Data points / bars / lines
- ✓ Value labels (directly on data)
- ✓ Essential axis labels
- ✓ Title (minimal)

### BARISE Implementation
```css
/* Barely-there grid */
.grid-line { 
  stroke: rgba(255,255,255,0.06);
  stroke-dasharray: 4,4;
}

/* Direct labels, not legends */
.data-label {
  font-size: 12px;
  fill: rgba(255,255,255,0.55);
}

/* Values ON the data */
.value-callout {
  font-family: 'JetBrains Mono';
  font-weight: 700;
}
```

---

## COLE NUSSBAUMER KNAFLIC PRINCIPLES

From "Storytelling with Data":

### 1. Understand the Context
- **WHO** is your audience? (Investors — time-poor, pattern-seeking)
- **WHAT** action do you want? (Write a check)
- **HOW** can data help? (Prove momentum, reduce risk)

### 2. Choose an Appropriate Display
| Data Type | Best Chart | Why |
|-----------|------------|-----|
| Change over time | Line chart | Shows trajectory |
| Part-to-whole | Donut | Proportions clear |
| Comparison | Bar chart | Position is precise |
| Single metric | Hero number | Impossible to miss |
| Progress | Ring/Progress bar | Goal-oriented |

### 3. Eliminate Clutter
- Remove everything that isn't serving the story
- If in doubt, remove it

### 4. Focus Attention
- **ONE element** gets the accent color
- Use strategic contrast
- Leverage preattentive attributes

### 5. Think Like a Designer
- Alignment creates order
- White space is not wasted
- Consistency breeds trust

### 6. Tell a Story
- Every chart has a narrative
- The title states the insight, not the data type
- ❌ "Revenue 2023-2024"
- ✓ "Revenue grew 340% in 12 months"

---

## CHART SELECTION MATRIX

Given your data shape, choose the optimal chart:

### PRIMARY CHARTS (Use frequently)

| Data Shape | Best Chart | Emotion | Slide Types |
|------------|------------|---------|-------------|
| Single impressive number | **Hero Metric** | IMPACT | Traction, Ask, Market |
| Growth over time (5-10 points) | **Growth Line** | MOMENTUM | Traction, Financials |
| 3-5 numbers to compare | **Metric Row** | CONFIDENCE | Traction, Model |
| Part-to-whole (2-4 segments) | **Simple Donut** | CLARITY | Model, Market |
| Ranking comparison | **Comparison Bar** | DOMINANCE | Competition, Model |

### SECONDARY CHARTS (Use situationally)

| Data Shape | Best Chart | Emotion | Slide Types |
|------------|------------|---------|-------------|
| TAM/SAM/SOM nested | **Bubble Scale** | OPPORTUNITY | Market |
| Conversion pipeline | **Funnel** | EFFICIENCY | Traction, Model |
| Future milestones | **Timeline** | VISION | Roadmap |
| Metric + trend | **Sparkline Card** | TRAJECTORY | Traction |
| Goal progress | **Progress Ring** | ACHIEVEMENT | Traction, Roadmap |

### ADVANCED CHARTS (Use sparingly)

| Data Shape | Best Chart | Emotion | Slide Types |
|------------|------------|---------|-------------|
| Cumulative growth | **Stacked Area** | COMPOUND | Traction |
| Target vs actual | **Gauge** | ATTAINMENT | Traction |
| Net changes | **Waterfall** | EXPLANATION | Model |
| Ranking with values | **Lollipop** | PRECISION | Competition |

---

## ANIMATION PSYCHOLOGY

Research shows animated charts improve:
- **Engagement** by 38% (Heer & Robertson)
- **Recall** by 24% (Animated vs static)
- **Comprehension** for complex relationships

### Animation Timing Principles

| Animation Type | Duration | Easing | Purpose |
|----------------|----------|--------|---------|
| Entry (fade in) | 400-600ms | ease-out | Gentle arrival |
| Draw (line reveal) | 1.5-2s | cubic-bezier(0.16,1,0.3,1) | Narrative flow |
| Emphasis (pulse) | 3-4s loop | ease-in-out | Sustained attention |
| Data point pop | 300-500ms | cubic-bezier(0.34,1.56,0.64,1) | Satisfying |
| Value count-up | 1-1.5s | ease-out | Anticipation |

### Stagger Timing
```javascript
// Sequential reveal builds narrative
delay = baseDelay + (index * 0.1);  // 100ms stagger

// Group reveal shows relationships
delay = baseDelay + (groupIndex * 0.2);  // 200ms per group
```

### Motion Principles
1. **Draw from origin** — Lines start from first point, not center
2. **Grow from anchor** — Bars grow from baseline
3. **Reveal with purpose** — Order matches reading order (left→right, top→bottom)
4. **Breathe, don't flash** — Slow pulses (3-4s), not rapid blinks

---

## VARIETY SYSTEM

**Critical:** Repeated identical charts feel lazy. Each chart type needs 3-5 treatments.

### Hero Metric Variations

| Variation | Description | Best For |
|-----------|-------------|----------|
| **Central Monument** | Massive center number with label above | Single impressive metric |
| **Delta Dominant** | Growth percentage emphasized, number secondary | Showing change |
| **Comparison Hero** | Current vs Previous side by side | Before/after |
| **Supporting Strip** | Hero + 3-4 smaller metrics below | Context needed |
| **Animated Counter** | Number counts up on entry | High-energy reveal |

### Growth Line Variations

| Variation | Description | Best For |
|-----------|-------------|----------|
| **Classic Glow** | Single line with glowing trail, gradient fill | Standard growth |
| **Milestone Markers** | Line with labeled achievement points | Story-rich trajectory |
| **Projection Zone** | Solid history + dashed future forecast | Forward-looking |
| **Confidence Band** | Line with shaded uncertainty range | Conservative estimates |
| **Multi-Line** | 2-3 lines (you vs market) | Competitive context |

### Metric Row Variations

| Variation | Description | Best For |
|-----------|-------------|----------|
| **Divider Strip** | Numbers with thin vertical dividers | Equal importance |
| **Card Grid** | Each metric in subtle card | Grouped context |
| **Progressive** | Larger→smaller left to right | Hierarchy needed |
| **Icon Enhanced** | Tiny icons above each metric | Quick recognition |

### Simple Donut Variations

| Variation | Description | Best For |
|-----------|-------------|----------|
| **Center Value** | Main number in center, legend right | Total + breakdown |
| **Percentage Focus** | Largest segment emphasized | Dominant category |
| **Side-by-Side** | Two donuts comparing periods | Period comparison |
| **Nested Rings** | Inner/outer for related metrics | Hierarchical data |

### Comparison Bar Variations

| Variation | Description | Best For |
|-----------|-------------|----------|
| **Horizontal Classic** | Labels left, bars right, values end | Standard ranking |
| **Highlight Leader** | Top bar gets accent color | You're #1 |
| **Paired Bars** | Two bars per category | Before/after or A/B |
| **Bullet Style** | Target marker on bar | Actual vs target |
| **Diverging** | Bars extend left/right from center | Positive/negative |

---

## ARCHETYPE-AWARE TREATMENTS

Each Jungian brand archetype has emotional treatments:

### High Energy Archetypes (Hero, Magician, Explorer)
- **Animations:** Faster reveals (0.6-0.8s), more dramatic
- **Colors:** Higher chroma, bolder accents
- **Lines:** Thicker strokes (4px+)
- **Curves:** More dynamic beziers

### Balanced Archetypes (Creator, Ruler, Sage)
- **Animations:** Measured (0.8-1.2s), elegant
- **Colors:** Sophisticated, controlled chroma
- **Lines:** Refined strokes (2-3px)
- **Curves:** Smooth, confident

### Calm Archetypes (Caregiver, Innocent, Everyperson)
- **Animations:** Gentle (1-1.5s), reassuring
- **Colors:** Warmer, softer tones
- **Lines:** Lighter strokes
- **Curves:** Organic, approachable

### Intense Archetypes (Outlaw, Lover, Jester)
- **Animations:** Punchy (0.4-0.6s), unexpected
- **Colors:** Bold contrasts
- **Lines:** Variable weights
- **Curves:** Expressive, less predictable

---

## COGNITIVE LOAD MANAGEMENT

### Miller's Law: 7±2 Items
- Maximum data points visible at once: **5-9**
- Maximum bars in comparison: **5-7**
- Maximum donut segments: **4-5**

### Chunking Strategy
```
Bad:  12 monthly data points all labeled
Good: 4 quarters with Q labels, monthly resolution in curve

Bad:  8 metrics in a row
Good: Hero metric + 3-4 supporting metrics below
```

### Progressive Disclosure
1. **Immediate:** The headline insight (Hero number, growth percentage)
2. **3 seconds:** Supporting context (legend, secondary metrics)
3. **10 seconds:** Detail (exact values, period labels)

---

## ACCESSIBILITY & CONTRAST

### Color Contrast Requirements
| Element | Min Contrast | Target |
|---------|-------------|--------|
| Body text on background | 4.5:1 | 7:1 |
| Large text (24px+) | 3:1 | 4.5:1 |
| Data elements | 3:1 | 4.5:1 |
| Decorative | No requirement | — |

### Colorblind-Safe Encoding
- **Never** rely on color alone for critical data
- Use **position** + color
- Use **shape** + color for scatter plots
- Use **pattern** + color for area fills (optional)

### Accessible Palettes
```javascript
// Colorblind-friendly accent pairs
const SAFE_PAIRS = {
  primary: '#6366F1',    // Indigo
  positive: '#22c55e',   // Green (distinguish by position, not just color)
  negative: '#ef4444',   // Red
  neutral: 'rgba(255,255,255,0.35)'
};
```

---

## PITCH DECK SPECIFIC RULES

### The 3-Second Rule
- Chart insight must be clear in **3 seconds**
- If it takes longer, simplify or add a headline that states the insight

### Title as Insight
```
❌ "Q4 Revenue by Segment"
✓ "SaaS subscriptions drive 68% of revenue"

❌ "User Growth 2023-2024"  
✓ "Users grew 4x in 12 months"
```

### The One-Number Principle
- Every traction slide has ONE number that matters most
- Everything else supports that number
- The number gets 50%+ of visual weight

### Investor Pattern Matching
Investors scan for:
1. **$XM ARR** — Traction proof
2. **X% growth** — Momentum proof
3. **$XB market** — Opportunity size
4. **X% margin** — Unit economics
5. **Xk customers** — Validation

Make these numbers **impossible to miss**.

---

## IMPLEMENTATION CHECKLIST

For every chart, verify:

### Data Integrity
- [ ] Data is accurate and defensible
- [ ] Numbers match verbal claims
- [ ] Time periods are clear
- [ ] Axis scales are honest (no truncation tricks)

### Visual Design
- [ ] Follows Tufte's data-ink ratio
- [ ] Uses preattentive attributes correctly
- [ ] ONE focal point
- [ ] Accent color on max 1 data element
- [ ] 60%+ empty space around chart

### Narrative
- [ ] Title states insight, not data description
- [ ] Chart supports slide's ONE idea
- [ ] Supports investor decision-making

### Accessibility
- [ ] Color contrast meets WCAG AA
- [ ] Data not encoded by color alone
- [ ] Animations can be disabled

### Technical
- [ ] Pure SVG (no external libraries)
- [ ] Animates smoothly at 60fps
- [ ] Exports cleanly to PPTX
- [ ] Works in dark and light mode

---

## ANTI-PATTERNS (NEVER DO)

### Data Sins
- ❌ 3D charts (distort perception)
- ❌ Dual y-axes (confuse comparison)
- ❌ Pie charts with >5 segments
- ❌ Rainbow color schemes
- ❌ Gratuitous animations
- ❌ Truncated axes to exaggerate growth

### Visual Sins
- ❌ Gridlines at >10% opacity
- ❌ Legend boxes (integrate labels)
- ❌ Chart borders
- ❌ Gradient fills on data bars
- ❌ Icons embedded in bars
- ❌ Excessive decimal precision ($8.24M → $8.2M)

### Cognitive Sins
- ❌ Multiple chart types on one slide
- ❌ >7 data points without grouping
- ❌ Chart title that doesn't state insight
- ❌ Animations that distract from data

---

## CHART-BY-CHART SPECIFICATIONS

### 1. Hero Metric

**Purpose:** The centerpiece number that defines the slide.

```
Typography:
  Number: 140-200px JetBrains Mono, weight 800
  Label: 12-14px Inter uppercase, letter-spacing 0.15em
  Delta: 24px JetBrains Mono, weight 700

Layout:
  Number: center-center, slight upward bias
  Label: 24px above number
  Delta: 28px below number, in pill badge

Animation:
  1. Label fades in (0.5s)
  2. Number scales up from 0.95 (0.8s, 0.2s delay)
  3. Delta badge slides in (0.6s, 0.5s delay)
  4. Supporting metrics fade in (0.5s, 0.7s delay)
  5. Subtle glow pulse on number (4s loop)
```

### 2. Growth Line

**Purpose:** Show trajectory and momentum over time.

```
Typography:
  Milestone labels: 12px Inter, weight 600
  Axis labels: 12px Inter, muted color
  Value callouts: 28px JetBrains Mono in floating box

Layout:
  Chart area: 80px padding all sides
  Y-axis: implied (no visible axis line)
  X-axis: labels at data points only

Line:
  Stroke: 4px, accent color
  Linecap: round
  Curve: Catmull-Rom spline (smooth)
  
Area fill:
  Gradient: accent 25% opacity → 0% opacity top to bottom

Animation:
  1. Grid lines fade in (0.3s)
  2. Area reveals left-to-right (2s)
  3. Line draws left-to-right (2s, same timing)
  4. Data dots pop sequentially (0.4s each, 0.1s stagger)
  5. X labels slide up (0.4s each, 0.08s stagger)
  6. Milestones reveal (0.5s each, 0.2s stagger)
  7. Glow pulse on line (3s loop)
```

### 3. Metric Row

**Purpose:** Display 3-5 metrics in a horizontal strip.

```
Typography:
  Values: 42px JetBrains Mono, weight 700
  Labels: 12-14px Inter uppercase, letter-spacing 0.08em
  Deltas: 14px JetBrains Mono, green/red

Layout:
  Horizontal: centered, 60px gap between metrics
  Dividers: 1px vertical line, 60px height, 6% opacity
  
Animation:
  Sequential slide-up (0.6s each, 0.1s stagger)
```

### 4. Simple Donut

**Purpose:** Show part-to-whole relationships.

```
Dimensions:
  Size: 280px diameter
  Stroke: 32px
  Inner radius: 84px (for center text)
  Gap between segments: 2px (using stroke-dasharray)

Colors:
  Segment 1: accent 100%
  Segment 2: accent 60%
  Segment 3: accent 35%
  Segment 4: accent 15%

Center text:
  Value: 32px JetBrains Mono
  Label: 12px Inter uppercase

Animation:
  1. Segments draw clockwise from top (1.2s)
  2. Center text fades in (0.6s, 0.8s delay)
  3. Legend items fade in (0.5s each, 0.1s stagger, 0.8s initial delay)
```

### 5. Comparison Bar

**Purpose:** Rank and compare discrete values.

```
Dimensions:
  Bar height: 32px
  Bar gap: 24px
  Max bar width: 500px (100% reference)
  Min bar width: 20px

Layout:
  Labels: right-aligned, 140px width
  Bars: left-aligned after labels
  Values: after bars, 50px min width

Highlighting:
  #1 bar: full accent color
  Other bars: muted color (35% white)

Animation:
  Bars grow from left (0.8s each, 0.12s stagger)
  Values fade in (0.5s, 0.3s after bar finishes)
```

---

## EXPORT CONSIDERATIONS

### PPTX Compatibility
- All SVG must be self-contained (no external references)
- Animations convert to PPTX entrance effects where possible
- Fallback to static for complex animations
- Embed fonts or use system fallbacks

### Resolution
- Design at 1920x1080 (1080p)
- Export at 2x for retina displays
- SVG scales infinitely

### Color Mode
- Always provide dark and light variants
- Test contrast in both modes
- Animations should work in both

---

*This document is the law for data visualization.*
*Every chart must persuade. Every pixel must earn its place.*

**BARISE — Charts that make investors write checks.**
