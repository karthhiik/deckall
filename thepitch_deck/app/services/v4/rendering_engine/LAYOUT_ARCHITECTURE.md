# BARISE MASTER LAYOUT ARCHITECTURE
## The Definitive Positioning System for Premium Pitch Decks

*Every element has ONE correct position. No randomness. No overlap. Pure precision.*

---

## CORE PRINCIPLES

### The Science Behind Placement

| Principle | Research Source | Application |
|-----------|----------------|-------------|
| **Z-Pattern Scanning** | Nielsen Norman Group | Top-left → Top-right → Bottom-left → Bottom-right |
| **F-Pattern Reading** | Eye-tracking studies | First two lines get 80% attention, left edge dominates |
| **7±2 Rule** | Miller's Law (1956) | Max 7 items per visual grouping |
| **500ms Preattentive** | Cognitive psychology | Color, size, position processed instantly |
| **Golden Ratio** | 1.618 ratio | Natural proportions for content distribution |
| **8px Grid System** | Modern UI design | All spacing in multiples of 8 for rhythm |

### The Cardinal Rules

1. **NEVER overlap elements** — Every item has its own space
2. **NEVER guess positions** — Every coordinate is calculated
3. **NEVER break the grid** — All elements snap to 8px increments
4. **NEVER compete for attention** — ONE focal point per slide
5. **NEVER violate safe zones** — 64px minimum from edges

---

## MASTER CANVAS SPECIFICATION

### Base Dimensions
```
Canvas Size: 1920 × 1080 pixels (16:9)

╔═══════════════════════════════════════════════════════════════════════════════╗
║                                                                               ║
║   64px                                                                  64px  ║
║   ┌───────────────────────────────────────────────────────────────────────┐   ║
║   │                                                                       │   ║
║80 │                         SAFE CONTENT AREA                            │ 80 ║
║px │                          1760 × 952 px                                │ px ║
║   │                                                                       │   ║
║   └───────────────────────────────────────────────────────────────────────┘   ║
║                                                                               ║
║   64px                                                                  64px  ║
╚═══════════════════════════════════════════════════════════════════════════════╝

Safe Zone Insets:
  Top:    64px
  Bottom: 64px
  Left:   80px
  Right:  80px
  
Resulting Content Area: 1760 × 952 pixels
```

### The 8-Point Grid

All measurements are multiples of 8:
```
8   = Micro (icon-text gap)
16  = Small (label-value gap)
24  = Medium (between related elements)
32  = Large (section gaps)
48  = XL (major separations)
64  = Safe zone margins
80  = Horizontal safe zone
96  = Section dividers
```

---

## SLIDE REGION SYSTEM

Every slide is divided into **5 functional regions**:

```
┌──────────────────────────────────────────────────────────────────┐
│  HEADER REGION (H: 120px)                                        │
│  • Section labels, page indicators                               │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  PRIMARY REGION (H: flexible, min 400px)                         │
│  • Headlines, hero metrics, main visuals                         │
│  • Gets 60-70% of visual weight                                  │
│                                                                  │
├──────────────────────────────────────────────────────────────────┤
│  SECONDARY REGION (H: flexible)                                  │
│  • Supporting text, context, sub-metrics                         │
│  • Gets 20-30% of visual weight                                  │
│                                                                  │
├──────────────────────────────────────────────────────────────────┤
│  DATA REGION (H: flexible, when needed)                          │
│  • Charts, graphs, data visualizations                           │
│  • Has its own internal grid system                              │
│                                                                  │
├──────────────────────────────────────────────────────────────────┤
│  FOOTER REGION (H: 80px)                                         │
│  • CTAs, page numbers, supporting badges                         │
└──────────────────────────────────────────────────────────────────┘
```

---

## LAYOUT TEMPLATES BY SLIDE TYPE

### TEMPLATE A: SINGLE FOCUS (Title, Ask, Closing)

**Eye Pattern:** Z-scan  
**Empty Space:** 75%+  
**Regions Used:** Header (optional), Primary only

```
┌────────────────────────────────────────────────────────────────────┐
│  ·····································································  │
│  ·                                                               ·  │
│  ·                                                               ·  │
│  ·                                                               ·  │
│  ·                    ╔═══════════════════════╗                  ·  │
│  ·                    ║                       ║                  ·  │
│  ·                    ║    FOCAL ELEMENT      ║                  ·  │
│  ·                    ║    (centered)         ║                  ·  │
│  ·                    ║                       ║                  ·  │
│  ·                    ╚═══════════════════════╝                  ·  │
│  ·                                                               ·  │
│  ·                       Supporting text                         ·  │
│  ·                                                               ·  │
│  ·····································································  │
└────────────────────────────────────────────────────────────────────┘

COORDINATES (centered):
  Focal Element:
    x: 50% (center)
    y: 42% from top (golden ratio sweet spot)
    max-width: 70% of content area
    
  Supporting Text:
    x: 50% (center)
    y: focal.bottom + 24px
    max-width: 50% of content area
```

---

### TEMPLATE B: LEFT-DOMINANT (Problem, Solution, Team)

**Eye Pattern:** F-scan  
**Empty Space:** 65%  
**Regions Used:** Header, Primary, Secondary

```
┌────────────────────────────────────────────────────────────────────┐
│  LABEL ·····················································  80px  │
├────────────────────────────────────────────────────────────────────┤
│                                                               │
│  ╔════════════════════════════════╗                           │
│  ║         HEADLINE               ║            EMPTY          │
│  ║         (max 65% width)        ║            SPACE          │
│  ╚════════════════════════════════╝            (breathing     │
│                                                 room)         │
│  ┌────────────────────────────────┐                           │
│  │     Body text / bullets        │                           │
│  │     (max 55% width)            │                           │
│  └────────────────────────────────┘                           │
│                                                               │
└────────────────────────────────────────────────────────────────────┘

COORDINATES (left-aligned):
  Label:
    x: 80px (left margin)
    y: 64px (top margin)
    
  Headline:
    x: 80px
    y: label.bottom + 24px
    max-width: 65% = 1144px
    
  Body/Bullets:
    x: 80px
    y: headline.bottom + 32px
    max-width: 55% = 968px
```

---

### TEMPLATE C: SPLIT HORIZONTAL (Comparison, Before/After)

**Eye Pattern:** Z-scan between halves  
**Empty Space:** 60%  
**Regions Used:** Header, Two equal columns

```
┌────────────────────────────────────────────────────────────────────┐
│  LABEL ·····················································  80px  │
├─────────────────────────────┬──────────────────────────────────────┤
│                             │                                      │
│    LEFT COLUMN              │    RIGHT COLUMN                      │
│    (48% width)              │    (48% width)                       │
│                             │                                      │
│    ╔═══════════════╗        │    ╔═══════════════╗                 │
│    ║   Content A   ║        │    ║   Content B   ║                 │
│    ╚═══════════════╝        │    ╚═══════════════╝                 │
│                             │                                      │
│    Supporting               │    Supporting                        │
│                             │                                      │
└─────────────────────────────┴──────────────────────────────────────┘

COORDINATES:
  Column Gap: 64px (between columns)
  
  Left Column:
    x: 80px
    width: (1760 - 64) / 2 = 848px
    
  Right Column:
    x: 80px + 848px + 64px = 992px
    width: 848px
```

---

### TEMPLATE D: HERO + SUPPORT (Traction, Market)

**Eye Pattern:** Focus then scan  
**Empty Space:** 65%  
**Regions Used:** Header, Primary (hero), Secondary (metrics strip)

```
┌────────────────────────────────────────────────────────────────────┐
│  LABEL ·····················································  80px  │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  ╔═══════════════════════════════════════════╗                     │
│  ║              HERO METRIC                   ║   OPTIONAL         │
│  ║              (dominant)                    ║   SUPPORTING       │
│  ╚═══════════════════════════════════════════╝   COLUMN            │
│                                                                    │
│  ┌──────────┬──────────┬──────────┬──────────┐                     │
│  │ Metric 1 │ Metric 2 │ Metric 3 │ Metric 4 │   METRICS STRIP    │
│  └──────────┴──────────┴──────────┴──────────┘                     │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘

COORDINATES:
  Hero Metric:
    x: 80px (left-aligned) OR 50% (centered based on layout)
    y: 200px from top
    
  Metrics Strip:
    y: 80px from bottom (footer region)
    display: flex, gap: 64px
    each metric: equal width, max 4 items
```

---

### TEMPLATE E: DATA-PRIMARY (Charts, Graphs)

**Eye Pattern:** Focus on visualization  
**Empty Space:** 55%  
**Regions Used:** Header, Data (dominant), Caption

```
┌────────────────────────────────────────────────────────────────────┐
│  TITLE                                          Legend (if needed) │
│  Subtitle / Context                                                │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│                     ╔═══════════════════════════╗                  │
│                     ║                           ║                  │
│                     ║    CHART / GRAPH          ║                  │
│                     ║    (centered in frame)    ║                  │
│                     ║                           ║                  │
│                     ╚═══════════════════════════╝                  │
│                                                                    │
├────────────────────────────────────────────────────────────────────┤
│  Key Insight / Caption (left-aligned)                Source       │
└────────────────────────────────────────────────────────────────────┘

COORDINATES:
  Title Area:
    x: 80px
    y: 64px
    height: 96px
    
  Data Frame (chart area):
    x: 80px
    y: title.bottom + 32px
    width: 1760px (full content width)
    height: 640px (max)
    
  Caption/Insight:
    x: 80px
    y: chart.bottom + 24px
    
  Source:
    x: right-aligned to 1840px
    y: same as caption
```

---

## DATA VISUALIZATION PLACEMENT RULES

### Chart-Text Relationship Matrix

| Scenario | Chart Position | Text Position | Alignment |
|----------|---------------|---------------|-----------|
| Chart is hero | Center | Below or top-left | Chart centered |
| Chart supports text | Right side | Left side | Split 50/50 |
| Multiple charts | Grid layout | Above grid | Charts aligned |
| Inline stat | In text flow | Around stat | Left-aligned |

### Chart Internal Spacing

```
CHART ANATOMY:
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  24px padding (top)                                         │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                                                     │    │
│  │                   PLOT AREA                         │    │
│  │                                                     │    │
│  │                                                     │    │
│  └─────────────────────────────────────────────────────┘    │
│  ├───────────────────────────────────────────────────────┤  │
│       X-AXIS LABELS (below plot, 8px gap)                   │
│  24px padding (bottom)                                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘
│                                                              │
├─ Y-AXIS LABELS (left of plot, 8px gap)                       │
│                                                              │
24px padding (left)                               24px (right) │
```

### Chart Type Placement Rules

| Chart Type | Optimal Position | Companion Element | Spacing |
|------------|-----------------|-------------------|---------|
| Hero Metric | Center-center | Label below | 16px gap |
| Line Chart | Center or left-dominant | Insight right | 48px gap |
| Bar Chart | Left-aligned | Legend right | 32px gap |
| Donut | Center | Center labels | Inside |
| Sparkline | Inline with metric | Metric left | 24px gap |
| Comparison | Side-by-side | Title above | 16px gap |
| Timeline | Full width | Milestones on line | On-axis |

---

## TEXT PLACEMENT RULES

### Hierarchy Positioning

```
HEADLINE POSITIONING (left-aligned):
  x: 80px (margin)
  y: calculated based on content
  max-width: 65% (1144px)
  
SUBHEADLINE:
  x: same as headline
  y: headline.bottom + 24px
  max-width: 55% (968px)
  
BODY TEXT:
  x: same as headline
  y: subheadline.bottom + 32px
  max-width: 55% (968px)
  line-length: 50-75 characters
  
CAPTIONS/LABELS:
  x: depends on associated element
  y: 8px from associated element
  max-width: parent element width
```

### Text-Chart Proximity Rules

```
LABEL → CHART:     8px gap (intimate relationship)
TITLE → CHART:     24px gap (ownership)
CHART → INSIGHT:   24px gap (explanation)
CHART → SOURCE:    16px gap (attribution)
```

### Number/Metric Formatting

```
HERO METRICS (centered approach):
  Number: centered on focal point
  Label: centered below, 16px gap
  Delta badge: centered below label, 24px gap
  
HERO METRICS (left-aligned approach):
  Number: left-aligned at 80px
  Label: left-aligned below, 16px gap
  Delta badge: right of number or below
  
SUPPORTING METRICS (strip/row):
  Container: horizontal flex, gap 64px
  Each metric:
    Number: top
    Label: below number, 8px gap
    Width: equal distribution
```

---

## SPECIFIC SLIDE ARCHITECTURES

### SLIDE 1: TITLE / COVER

**Template:** Single Focus (A)  
**Eye Pattern:** Z-scan  
**Focal Point:** Company name

```
EXACT COORDINATES:
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│                                                                    │
│                            ┌───────┐                               │
│                            │ LOGO  │  y: 320px                     │
│                            └───────┘  (80×80px max)                │
│                                                                    │
│                         COMPANY NAME   y: 432px                    │
│                         (72-80px)      (vertically centered)       │
│                                                                    │
│                        The tagline     y: 528px                    │
│                        (22-24px)       (name.bottom + 24px)        │
│                                                                    │
│                      ┌─────────────────┐                           │
│                      │  Context Badge   │ y: 616px                 │
│                      └─────────────────┘                           │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘

POSITIONING LOGIC:
- Logo: x:50%, y:~30% (above name)
- Company Name: x:50%, y:~40% (golden ratio)
- Tagline: x:50%, y:name.bottom + 24px
- Badge: x:50%, y:tagline.bottom + 64px
```

---

### SLIDE 2: PROBLEM

**Template:** Left-Dominant (B)  
**Eye Pattern:** F-scan  
**Focal Point:** Problem statement

```
EXACT COORDINATES:
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│  THE PROBLEM                          x:80, y:64                   │
│  (11px label, uppercase)                                           │
│                                                                    │
│  ╔═══════════════════════════════════════════════════╗ y:120      │
│  ║  Problem Statement Headline                       ║             │
│  ║  (48-52px, max-width: 65%)                        ║             │
│  ╚═══════════════════════════════════════════════════╝             │
│                                                                    │
│  Supporting context text that provides                  y:256      │
│  additional detail (20px, max-width: 55%)                          │
│                                                                    │
│                                                                    │
│                                                   ┌──────────┐     │
│                                                   │ PAIN     │     │
│                                                   │ METRIC   │ y:700│
│                                                   │ $3.2T    │     │
│                                                   └──────────┘     │
│                                                   x:1520           │
└────────────────────────────────────────────────────────────────────┘

ELEMENTS:
1. Section Label: x:80, y:64
2. Headline: x:80, y:120, max-w:1144
3. Context: x:80, y:headline.bottom+32, max-w:968
4. Pain Metric (optional): x:right-aligned, y:bottom-right quadrant
```

---

### SLIDE 6: TRACTION

**Template:** Hero + Support (D)  
**Eye Pattern:** Focus then scan  
**Focal Point:** Hero metric (ARR)

```
EXACT COORDINATES:
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│  TRACTION                              x:80, y:64                  │
│  (11px label, green accent)                                        │
│                                                                    │
│  ╔══════════════════════╗                                          │
│  ║      $8.2M          ║               x:80, y:160                │
│  ║  (120px, JetBrains) ║               (left-aligned hero)        │
│  ╚══════════════════════╝                                          │
│  Annual Recurring Revenue              y:hero.bottom+16            │
│                                                                    │
│  ┌─────────────────┐                   y:hero.bottom+24            │
│  │ ▲ +340% YoY     │ (growth badge)                                │
│  └─────────────────┘                                               │
│                                                                    │
│  ┌──────────┬──────────┬──────────┐    y:bottom-160                │
│  │   142    │   $58K   │   142%   │    (metrics strip)             │
│  │Customers │   ACV    │   NRR    │                                │
│  └──────────┴──────────┴──────────┘                                │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘

METRICS STRIP CALCULATION:
  y: 1080 - 64 - 160 = 856px from top
  x: 80px
  item-width: (1760 - 128) / 3 = 544px each
  gap: 64px
```

---

### SLIDE 11: THE ASK

**Template:** Single Focus (A)  
**Eye Pattern:** Direct center  
**Focal Point:** The dollar amount

```
EXACT COORDINATES:
┌────────────────────────────────────────────────────────────────────┐
│                                                                    │
│                                                                    │
│                         THE ASK        y:320                       │
│                      (11px label)      x:center                    │
│                                                                    │
│                         $15M           y:400                       │
│                    (160-200px mono)    x:center                    │
│                                                                    │
│                       Series A         y:amount.bottom+20          │
│                      (20px, muted)     x:center                    │
│                                                                    │
│                                                                    │
│            40% Eng  |  35% GTM  |  25% Ops                         │
│                      (14px footer)     y:1080-120                  │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘

CENTERING FORMULA:
  x = 1920 / 2 = 960 (center)
  y (amount) = 1080 × 0.38 = ~410 (above center for visual balance)
```

---

## DATA VISUALIZATION INTEGRATION

### When Chart Accompanies Text (60/40 Split)

```
┌────────────────────────────────────────────────────────────────────┐
│  HEADLINE                                                          │
├────────────────────────────────────┬───────────────────────────────┤
│                                    │                               │
│  TEXT CONTENT                      │      CHART AREA               │
│  (40% = 704px)                     │      (60% = 1056px)           │
│                                    │                               │
│  • Bullet point 1                  │      ╔═════════════════╗      │
│  • Bullet point 2                  │      ║                 ║      │
│  • Bullet point 3                  │      ║   LINE CHART    ║      │
│                                    │      ║                 ║      │
│                                    │      ╚═════════════════╝      │
│                                    │                               │
│                                    │      Insight line             │
│                                    │                               │
└────────────────────────────────────┴───────────────────────────────┘

COORDINATES:
  Gap between columns: 64px
  Text column: x:80, width:640 (after gap calculation)
  Chart column: x:784, width:976
```

### When Chart is Primary (Full Width)

```
┌────────────────────────────────────────────────────────────────────┐
│  HEADLINE                                       Legend if needed   │
│  Subtitle                                                          │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  ╔═══════════════════════════════════════════════════════════════╗ │
│  ║                                                               ║ │
│  ║                    FULL-WIDTH CHART                           ║ │
│  ║                    (1760 × 560px max)                         ║ │
│  ║                                                               ║ │
│  ╚═══════════════════════════════════════════════════════════════╝ │
│                                                                    │
│  Key insight from this data                               Source   │
└────────────────────────────────────────────────────────────────────┘

COORDINATES:
  Chart frame:
    x: 80px
    y: 200px
    width: 1760px
    height: min(560px, content-needs)
  
  Insight:
    x: 80px
    y: chart.bottom + 24px
```

### Multiple Charts (2×1 Grid)

```
┌────────────────────────────────────────────────────────────────────┐
│  HEADLINE                                                          │
├─────────────────────────────────┬──────────────────────────────────┤
│                                 │                                  │
│  ╔════════════════════════╗     │    ╔════════════════════════╗    │
│  ║                        ║     │    ║                        ║    │
│  ║    CHART A             ║     │    ║    CHART B             ║    │
│  ║    (848 × 480px)       ║     │    ║    (848 × 480px)       ║    │
│  ║                        ║     │    ║                        ║    │
│  ╚════════════════════════╝     │    ╚════════════════════════╝    │
│                                 │                                  │
│  Label A                        │    Label B                       │
│                                 │                                  │
└─────────────────────────────────┴──────────────────────────────────┘

COORDINATES:
  Gap: 64px
  Each chart width: (1760 - 64) / 2 = 848px
  Chart A: x:80
  Chart B: x:992
```

---

## CONSISTENCY RULES

### Cross-Slide Alignment

| Element | Fixed Position | Variation Allowed |
|---------|---------------|-------------------|
| Section labels | x:80, y:64 | Never |
| Headlines | x:80, y:variable | Only y changes |
| Body text left margin | x:80 | Never |
| Metrics strip | y: bottom - 160 | Never |
| Footer CTAs | y: bottom - 80 | Never |
| Centered content | x:50% | Never |

### Typography Consistency

| Level | Size | Weight | Always Applied |
|-------|------|--------|----------------|
| Section Label | 11px | 600 | Uppercase, letter-spacing: 0.12em |
| Headline | 48-72px | 700-800 | letter-spacing: -0.02em |
| Subheadline | 24-32px | 500-600 | letter-spacing: -0.01em |
| Body | 18-20px | 400 | line-height: 1.6 |
| Metrics | 42-120px | 700-800 | JetBrains Mono |
| Metric Labels | 13-14px | 400-500 | Muted color |

### Spacing Consistency

| Gap Type | Size | Usage |
|----------|------|-------|
| Label to headline | 24px | Always |
| Headline to body | 32px | Always |
| Body to bullets | 24px | Always |
| Bullet to bullet | 20px | Always |
| Metric to label | 8-16px | Always |
| Section to section | 48px | Always |
| Chart to caption | 24px | Always |

---

## ANTI-PATTERNS (NEVER DO)

### Layout Sins
- ❌ Charts that touch text
- ❌ Labels that overlap data
- ❌ Metrics at random positions
- ❌ Inconsistent left margins
- ❌ Headlines that wrap unpredictably
- ❌ Footer content above middle
- ❌ Charts without labels
- ❌ Multiple focal points

### Spacing Sins
- ❌ Spacing not divisible by 8
- ❌ Elements within 40px of edges
- ❌ Text lines longer than 75 chars
- ❌ Gaps that vary for same element type
- ❌ Cramped metric labels

---

## IMPLEMENTATION CHECKLIST

### Per Slide
- [ ] Template identified (A/B/C/D/E)
- [ ] Focal point positioned at golden ratio
- [ ] All elements on 8px grid
- [ ] Safe zones respected (64/80px)
- [ ] No element overlap
- [ ] Consistent margins with other slides
- [ ] Max 7 visual chunks
- [ ] 60%+ empty space

### Per Chart
- [ ] Chart has title
- [ ] Chart has axis labels (if applicable)
- [ ] Chart has 24px padding internally
- [ ] Chart positioned per template rules
- [ ] Insight/caption positioned below
- [ ] Legend positioned top-right (if needed)

### Per Deck
- [ ] All headlines at consistent y-position per type
- [ ] All labels at x:80
- [ ] All metrics strips at same y
- [ ] Consistent typography scale
- [ ] Consistent spacing vocabulary

---

*This architecture is the law. Every pixel must follow these coordinates.*
*Consistency + precision = premium feel that investors can't look away from.*

**BARISE — Precision is persuasion.**
