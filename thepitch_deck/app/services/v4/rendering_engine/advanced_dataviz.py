"""
Advanced Data Visualization Engine — Pitch-deck grade visualizations.

Not bar charts. Not pie charts. STORYTELLING visualizations that
communicate the MEANING of data, not just the numbers.

The philosophy:
  - A bar chart says "here are numbers"
  - A waterfall says "here's HOW we got from A to B"
  - A bump chart says "here's WHO is winning the race"
  - A radial gauge says "here's how CLOSE we are to the goal"
  - A slope chart says "here's what CHANGED"

This module generates self-contained SVG+CSS that requires ZERO
JavaScript libraries. Each visualization is:
  1. Animated (CSS keyframes baked in)
  2. Responsive (viewBox-based SVG)
  3. Branded (accepts color palette)
  4. Accessible (proper text labels, not just shapes)

DATA STORY TYPES:
  MAGNITUDE    → How big? → Bubble scale, proportional circles
  CHANGE       → What shifted? → Slope chart, delta indicators
  RANKING      → Who's winning? → Bump chart, horizontal bars
  FLOW         → Where does it go? → Sankey, funnel
  COMPOSITION  → What's the mix? → Waffle, treemap, donut
  CORRELATION  → How related? → Scatter, bubble plot
  PROGRESS     → How close? → Radial gauge, thermometer
  TIMELINE     → When? → Milestone path, event stream
  COMPARISON   → A vs B? → Lollipop, dumbbell, before/after
  DISTRIBUTION → How spread? → Violin, box, histogram
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Optional
import math


@dataclass
class VizData:
    """Input data for visualization generation."""
    items: list[dict]          # [{label, value, ...}]
    title: str = ""
    subtitle: str = ""
    unit: str = ""             # "$", "%", "K", etc.
    story_type: str = ""       # magnitude, change, ranking, flow, composition, etc.


@dataclass
class VizConfig:
    """Visual configuration for chart generation."""
    accent: str = "#F97316"
    accent_muted: str = "#EA580C"
    text_color: str = "#ffffff"
    text_muted: str = "rgba(255,255,255,.4)"
    bg: str = "transparent"
    grid_color: str = "rgba(255,255,255,.04)"
    width: int = 560
    height: int = 280
    animate: bool = True
    dark_mode: bool = True
    # ── Editorial treatment (the "alive" look) ──────────────────────────────
    accent_bright: str = ""   # luminous hero tint; defaults to a lightened accent
    glow: bool = True         # soft glow halo on the hero series/point (data-ink)
    # ── Semantic gain/loss tones (NEVER hard-code green/red in a chart) ──────
    # Doctrine (DATA_VIZ_RESEARCH.md §6): the accent is the only saturated color,
    # and color must pair with a second channel (position + label). So "gain"
    # defaults to the brand accent and "loss" to one restrained, overridable tone
    # — not alarm-green/red, which fail colourblind viewers and break brand.
    positive: str = ""        # gain / improvement / up; defaults to accent
    negative: str = ""        # loss / decline / down; defaults to a restrained rose


# ═══════════════════════════════════════════════════════════════════
# EDITORIAL TREATMENT PRIMITIVES
# Shared helpers that give every chart the approved "alive" look:
#   • glow used as data-ink on the ONE hero element (never everywhere)
#   • a pulsing halo ring to draw the eye preattentively
#   • a luminous hero tint derived perceptually from the deck accent
# Grounded in DATA_VIZ_RESEARCH.md (preattentive pop-out + restraint).
# ═══════════════════════════════════════════════════════════════════

def _bright(config: "VizConfig") -> str:
    """Luminous hero tint. Uses an explicit accent_bright when supplied,
    otherwise lightens the accent perceptually (OKLab) so it reads as 'lit'."""
    if config.accent_bright:
        return config.accent_bright
    try:
        from app.services.v4.rendering_engine import color_science as _cs
        return _cs.lighten(config.accent, 0.14)
    except Exception:
        return config.accent


def _pos(config: "VizConfig") -> str:
    """Gain/up tone. The brand accent unless explicitly overridden — keeps the
    deck mono-accent (no hard-coded green)."""
    return config.positive or config.accent


def _neg(config: "VizConfig") -> str:
    """Loss/down tone. One restrained, overridable rose — NOT alarm-red. Always
    paired with a second channel (position below a baseline + a text label)."""
    return config.negative or "#ff8a8a"


def _glow_defs(fid: str, std: float = 4.0) -> str:
    """A reusable SVG blur-merge filter for hero glow. `fid` must be unique
    within the document to avoid filter collisions across stacked charts."""
    return (
        f'<filter id="{fid}" x="-50%" y="-50%" width="200%" height="200%">'
        f'<feGaussianBlur stdDeviation="{std}" result="b"/>'
        f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
        f'</filter>'
    )


def _halo_ring(cx: float, cy: float, r: float, color: str) -> str:
    """Pulsing enclosure ring around the hero point — preattentive 'look here'."""
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
        f'stroke-opacity=".4" stroke-width="2">'
        f'<animate attributeName="r" values="{r};{r*1.5:.1f};{r}" dur="2.4s" repeatCount="indefinite"/>'
        f'<animate attributeName="stroke-opacity" values=".5;0;.5" dur="2.4s" repeatCount="indefinite"/>'
        f'</circle>'
    )


_VIZ_UID = [0]

def _uid(prefix: str) -> str:
    """Process-local unique id so filter/gradient ids never collide on a deck."""
    _VIZ_UID[0] += 1
    return f"{prefix}{_VIZ_UID[0]}"


# ═══════════════════════════════════════════════════════════════════
# SLOPE CHART — Shows change between two time periods
# Best for: Before/After, Year-over-Year comparisons
# ═══════════════════════════════════════════════════════════════════

def slope_chart(
    data: list[dict],
    config: VizConfig,
    left_label: str = "Before",
    right_label: str = "After",
) -> str:
    """Generate a slope chart showing change between two states.
    
    data: [{"label": "Metric", "before": 45, "after": 12, "display_before": "45%", "display_after": "12%"}]
    """
    w, h = config.width, config.height
    margin_x = 120
    chart_w = w - margin_x * 2
    margin_y = 40
    chart_h = h - margin_y * 2
    bright = _bright(config)
    glow_id = _uid("slglow")
    glow_def = _glow_defs(glow_id, std=3.0) if config.glow else ""
    hero_filter = f' filter="url(#{glow_id})"' if config.glow else ""
    
    # Find value range
    all_vals = [d["before"] for d in data] + [d["after"] for d in data]
    v_min = min(all_vals) * 0.8
    v_max = max(all_vals) * 1.1
    v_range = v_max - v_min if v_max != v_min else 1
    
    def y_pos(val):
        return margin_y + chart_h - ((val - v_min) / v_range * chart_h)
    
    lines = []
    for i, d in enumerate(data):
        y1 = y_pos(d["before"])
        y2 = y_pos(d["after"])
        # Color: accent if improved (e.g. failure rate fell), restrained rose if
        # worse. Paired with the "lower/higher is better" note below (2nd channel).
        improved = d["after"] < d["before"]
        color = _pos(config) if improved else _neg(config)
        delay = i * 0.1
        
        # Line
        line_len = math.sqrt(chart_w**2 + (y2-y1)**2)
        lines.append(f'''<line x1="{margin_x}" y1="{y1}" x2="{w - margin_x}" y2="{y2}" 
          stroke="{color}" stroke-width="2" opacity=".7"
          stroke-dasharray="{line_len}" stroke-dashoffset="{line_len}">
          <animate attributeName="stroke-dashoffset" from="{line_len}" to="0" 
            dur="0.8s" begin="{delay}s" fill="freeze" calcMode="spline" 
            keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
        </line>''')
        
        # Left dot + label
        lines.append(f'''<circle cx="{margin_x}" cy="{y1}" r="4" fill="{color}" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay}s" fill="freeze"/>
        </circle>''')
        lines.append(f'''<text x="{margin_x - 10}" y="{y1}" fill="{config.text_color}" 
          font-size="11" font-family="Inter,sans-serif" font-weight="600" 
          text-anchor="end" dominant-baseline="middle">{d.get("display_before", d["before"])}</text>''')
        lines.append(f'''<text x="{margin_x - 10}" y="{y1 + 14}" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" 
          text-anchor="end" dominant-baseline="middle">{d["label"]}</text>''')
        
        # Right dot + label
        lines.append(f'''<circle cx="{w - margin_x}" cy="{y2}" r="5" fill="{color if not config.glow else bright}"{hero_filter} opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.6}s" fill="freeze"/>
        </circle>''')
        lines.append(f'''<text x="{w - margin_x + 10}" y="{y2}" fill="{config.text_color}" 
          font-size="11" font-family="Inter,sans-serif" font-weight="600" 
          dominant-baseline="middle">{d.get("display_after", d["after"])}</text>''')
    
    # Column headers
    header = f'''<text x="{margin_x}" y="{margin_y - 16}" fill="{config.text_muted}" 
      font-size="10" font-family="Inter,sans-serif" font-weight="600" 
      letter-spacing=".1em" text-anchor="middle">{left_label.upper()}</text>
    <text x="{w - margin_x}" y="{margin_y - 16}" fill="{config.text_muted}" 
      font-size="10" font-family="Inter,sans-serif" font-weight="600" 
      letter-spacing=".1em" text-anchor="middle">{right_label.upper()}</text>'''
    
    # Vertical reference lines
    refs = f'''<line x1="{margin_x}" y1="{margin_y}" x2="{margin_x}" y2="{margin_y + chart_h}" 
      stroke="{config.grid_color}" stroke-width="1"/>
    <line x1="{w - margin_x}" y1="{margin_y}" x2="{w - margin_x}" y2="{margin_y + chart_h}" 
      stroke="{config.grid_color}" stroke-width="1"/>'''
    
    title_el = ""
    if config.accent and data:
        title_el = f'''<text x="{w/2}" y="{h - 8}" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" text-anchor="middle">
          {"↓ Lower is better" if data[0].get("after",0) < data[0].get("before",0) else "↑ Higher is better"}</text>'''
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      <defs>{glow_def}</defs>{refs}{header}{"".join(lines)}{title_el}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# WATERFALL CHART — Shows how a value builds up or breaks down
# Best for: Revenue bridges, cost breakdowns, "how we got from X to Y"
# ═══════════════════════════════════════════════════════════════════

def waterfall_chart(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate a waterfall/bridge chart.
    
    data: [{"label": "Starting ARR", "value": 180, "type": "start"},
           {"label": "New Customers", "value": 420, "type": "add"},
           {"label": "Churn", "value": -60, "type": "subtract"},
           {"label": "Ending ARR", "value": 540, "type": "total"}]
    """
    w, h = config.width, config.height
    n = len(data)
    margin_l = 12
    margin_r = 12
    margin_t = 24
    margin_b = 40
    chart_w = w - margin_l - margin_r
    chart_h = h - margin_t - margin_b
    bar_w = min(chart_w / n * 0.6, 48)
    gap = chart_w / n
    
    # Calculate running total for positioning
    running = 0
    positions = []
    for d in data:
        if d.get("type") == "start" or d.get("type") == "total":
            positions.append({"bottom": 0, "top": d["value"], "val": d["value"]})
            running = d["value"]
        elif d.get("type") == "add":
            positions.append({"bottom": running, "top": running + d["value"], "val": d["value"]})
            running += d["value"]
        elif d.get("type") == "subtract":
            positions.append({"bottom": running + d["value"], "top": running, "val": d["value"]})
            running += d["value"]
        else:
            positions.append({"bottom": running, "top": running + d["value"], "val": d["value"]})
            running += d["value"]
    
    # Scale
    max_val = max(p["top"] for p in positions)
    scale = chart_h / max_val if max_val > 0 else 1
    
    bars = []
    connectors = []
    for i, (d, pos) in enumerate(zip(data, positions)):
        x = margin_l + gap * i + (gap - bar_w) / 2
        y_top = margin_t + chart_h - pos["top"] * scale
        y_bottom = margin_t + chart_h - pos["bottom"] * scale
        bar_height = y_bottom - y_top
        
        # Color (palette-driven, not hard-coded green/red)
        if d.get("type") in ("start", "total"):
            color = config.accent
        elif d.get("type") == "subtract":
            color = _neg(config)
        else:
            color = _pos(config)
        
        delay = i * 0.12
        
        # Bar (animated)
        bars.append(f'''<rect x="{x}" y="{y_bottom}" width="{bar_w}" height="0" rx="3" fill="{color}">
          <animate attributeName="y" from="{y_bottom}" to="{y_top}" dur="0.5s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
          <animate attributeName="height" from="0" to="{bar_height}" dur="0.5s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
        </rect>''')
        
        # Value label
        display = d.get("display", f"{d['value']}")
        bars.append(f'''<text x="{x + bar_w/2}" y="{y_top - 8}" fill="{config.text_color}" 
          font-size="11" font-family="Inter,sans-serif" font-weight="700" 
          text-anchor="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
          {display}
        </text>''')
        
        # Bottom label
        bars.append(f'''<text x="{x + bar_w/2}" y="{margin_t + chart_h + 16}" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" font-weight="500" 
          text-anchor="middle">{d["label"]}</text>''')
        
        # Connector line to next bar
        if i < n - 1:
            next_pos = positions[i + 1]
            conn_y = margin_t + chart_h - pos["top"] * scale
            if d.get("type") == "subtract":
                conn_y = margin_t + chart_h - pos["bottom"] * scale
            connectors.append(f'''<line x1="{x + bar_w}" y1="{conn_y}" 
              x2="{margin_l + gap * (i+1) + (gap - bar_w)/2}" y2="{conn_y}" 
              stroke="{config.grid_color}" stroke-width="1" stroke-dasharray="3,3"/>''')
    
    # Baseline
    baseline = f'''<line x1="{margin_l}" y1="{margin_t + chart_h}" 
      x2="{w - margin_r}" y2="{margin_t + chart_h}" 
      stroke="{config.grid_color}" stroke-width="1"/>'''
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {baseline}{"".join(connectors)}{"".join(bars)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# RADIAL GAUGE — Shows progress toward a goal
# Best for: KPIs, completion rates, scores
# ═══════════════════════════════════════════════════════════════════

def radial_gauge(
    value: float,
    max_value: float,
    config: VizConfig,
    label: str = "",
    display: str = "",
    size: int = 160,
    ring_width: int = 12,
) -> str:
    """Generate an animated radial gauge.
    
    value: Current value (e.g., 72)
    max_value: Maximum value (e.g., 100)
    """
    pct = min(value / max_value, 1.0) if max_value > 0 else 0
    radius = (size - ring_width) / 2
    cx = cy = size / 2
    circumference = 2 * math.pi * radius
    filled = circumference * pct
    
    display_text = display or f"{int(value)}"
    
    # Track + filled arc
    return f'''<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">
      <circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" 
        stroke="{config.grid_color}" stroke-width="{ring_width}"/>
      <circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" 
        stroke="{config.accent}" stroke-width="{ring_width}"
        stroke-linecap="round"
        stroke-dasharray="0 {circumference}"
        transform="rotate(-90 {cx} {cy})">
        <animate attributeName="stroke-dasharray" 
          from="0 {circumference}" to="{filled} {circumference - filled}" 
          dur="1s" begin="0.2s" fill="freeze" 
          calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
      </circle>
      <text x="{cx}" y="{cy - 4}" fill="{config.text_color}" 
        font-size="{size * 0.18}" font-family="Inter,sans-serif" font-weight="800" 
        text-anchor="middle" dominant-baseline="middle">{display_text}</text>
      <text x="{cx}" y="{cy + size * 0.12}" fill="{config.text_muted}" 
        font-size="{size * 0.07}" font-family="Inter,sans-serif" font-weight="500" 
        text-anchor="middle" letter-spacing=".08em">{label.upper()}</text>
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# LOLLIPOP CHART — Elegant alternative to bar charts
# Best for: Rankings, comparisons where exact values matter
# ═══════════════════════════════════════════════════════════════════

def lollipop_chart(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate a horizontal lollipop chart.
    
    data: [{"label": "Us", "value": 95, "display": "95%", "highlight": True}]
    """
    w, h = config.width, config.height
    n = len(data)
    margin_l = 100
    margin_r = 60
    margin_t = 24
    margin_b = 16
    chart_w = w - margin_l - margin_r
    row_h = (h - margin_t - margin_b) / n
    
    max_val = max(d["value"] for d in data) if data else 1
    
    elements = []
    for i, d in enumerate(data):
        y = margin_t + row_h * i + row_h / 2
        x_end = margin_l + (d["value"] / max_val) * chart_w
        is_highlight = d.get("highlight", False)
        color = config.accent if is_highlight else config.text_muted
        dot_r = 6 if is_highlight else 4
        delay = i * 0.08
        
        # Label
        elements.append(f'''<text x="{margin_l - 12}" y="{y}" fill="{config.text_color if is_highlight else config.text_muted}" 
          font-size="11" font-family="Inter,sans-serif" font-weight="{'600' if is_highlight else '400'}" 
          text-anchor="end" dominant-baseline="middle">{d["label"]}</text>''')
        
        # Line (stem)
        elements.append(f'''<line x1="{margin_l}" y1="{y}" x2="{margin_l}" y2="{y}" 
          stroke="{color}" stroke-width="{'2' if is_highlight else '1'}" opacity=".6">
          <animate attributeName="x2" from="{margin_l}" to="{x_end}" 
            dur="0.6s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
        </line>''')
        
        # Dot (lollipop head)
        elements.append(f'''<circle cx="{margin_l}" cy="{y}" r="{dot_r}" fill="{color}" opacity="0">
          <animate attributeName="cx" from="{margin_l}" to="{x_end}" 
            dur="0.6s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay}s" fill="freeze"/>
        </circle>''')
        
        # Value
        display = d.get("display", str(d["value"]))
        elements.append(f'''<text x="{margin_l}" y="{y}" fill="{config.text_color}" 
          font-size="11" font-family="Inter,sans-serif" font-weight="700" 
          dominant-baseline="middle" opacity="0">
          <animate attributeName="x" from="{margin_l}" to="{x_end + 12}" 
            dur="0.6s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
          {display}
        </text>''')
        
        # Baseline dot
        elements.append(f'''<circle cx="{margin_l}" cy="{y}" r="2" fill="{config.grid_color}"/>''')
    
    # Vertical baseline
    elements.insert(0, f'''<line x1="{margin_l}" y1="{margin_t}" x2="{margin_l}" y2="{h - margin_b}" 
      stroke="{config.grid_color}" stroke-width="1"/>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# WAFFLE CHART — Parts of whole as a grid of squares
# Best for: Showing percentages in a tangible, countable way
# ═══════════════════════════════════════════════════════════════════

def waffle_chart(
    data: list[dict],
    config: VizConfig,
    grid_size: int = 10,
    cell_size: int = 16,
    gap: int = 3,
) -> str:
    """Generate a waffle chart (10x10 grid of squares representing 100%).
    
    data: [{"label": "Product", "value": 60, "color": "#F97316"},
           {"label": "Market", "value": 25, "color": "#EA580C"},
           {"label": "Ops", "value": 15, "color": "#7C2D12"}]
    """
    total_cells = grid_size * grid_size
    total_w = grid_size * (cell_size + gap) - gap
    total_h = total_w  # Square
    
    # Assign cells to categories
    cells = []
    cell_idx = 0
    for d in data:
        count = round(d["value"] / 100 * total_cells)
        for _ in range(count):
            if cell_idx < total_cells:
                cells.append(d.get("color", config.accent))
                cell_idx += 1
    # Fill remaining with background
    while len(cells) < total_cells:
        cells.append(config.grid_color)
    
    elements = []
    for i, color in enumerate(cells):
        row = i // grid_size
        col = i % grid_size
        x = col * (cell_size + gap)
        y = row * (cell_size + gap)
        delay = i * 0.01
        
        elements.append(f'''<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" 
          rx="2" fill="{color}" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.2s" begin="{delay}s" fill="freeze"/>
        </rect>''')
    
    # Legend
    legend_y = total_h + 20
    legend_items = []
    lx = 0
    for d in data:
        legend_items.append(f'''<rect x="{lx}" y="{legend_y}" width="10" height="10" rx="2" fill="{d.get('color', config.accent)}"/>
        <text x="{lx + 14}" y="{legend_y + 9}" fill="{config.text_muted}" font-size="9" font-family="Inter,sans-serif">{d["label"]} ({d["value"]}%)</text>''')
        lx += len(d["label"]) * 6 + 60
    
    svg_h = total_h + 40
    return f'''<svg viewBox="0 0 {total_w} {svg_h}" width="{total_w}" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}{"".join(legend_items)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# FUNNEL CHART — Conversion/pipeline visualization
# Best for: Sales funnel, user activation stages
# ═══════════════════════════════════════════════════════════════════

def funnel_chart(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate an animated funnel chart.
    
    data: [{"label": "Visitors", "value": 10000, "display": "10K"},
           {"label": "Signups", "value": 3200, "display": "3.2K"},
           {"label": "Active", "value": 1800, "display": "1.8K"},
           {"label": "Paid", "value": 800, "display": "800"}]
    """
    w, h = config.width, config.height
    n = len(data)
    margin_t = 16
    margin_b = 8
    chart_h = h - margin_t - margin_b
    row_h = chart_h / n
    max_val = data[0]["value"] if data else 1
    center_x = w / 2
    max_width = w * 0.8
    
    elements = []
    for i, d in enumerate(data):
        pct = d["value"] / max_val
        bar_w = max_width * pct
        y = margin_t + row_h * i
        x = center_x - bar_w / 2
        delay = i * 0.15
        
        # Slightly rounded trapezoid shape
        if i < n - 1:
            next_pct = data[i + 1]["value"] / max_val
            next_w = max_width * next_pct
            # Trapezoid using polygon
            x1 = center_x - bar_w / 2
            x2 = center_x + bar_w / 2
            x3 = center_x + next_w / 2
            x4 = center_x - next_w / 2
            
            elements.append(f'''<polygon points="{x1},{y} {x2},{y} {x3},{y + row_h} {x4},{y + row_h}" 
              fill="{config.accent}" opacity="0">
              <animate attributeName="opacity" from="0" to="{0.9 - i * 0.15}" 
                dur="0.5s" begin="{delay}s" fill="freeze"/>
            </polygon>''')
        else:
            elements.append(f'''<rect x="{x}" y="{y}" width="{bar_w}" height="{row_h * 0.9}" 
              rx="4" fill="{config.accent}" opacity="0">
              <animate attributeName="opacity" from="0" to="{0.9 - i * 0.15}" 
                dur="0.5s" begin="{delay}s" fill="freeze"/>
            </rect>''')
        
        # Label + value
        display = d.get("display", str(d["value"]))
        elements.append(f'''<text x="{center_x}" y="{y + row_h/2 - 4}" fill="{config.text_color}" 
          font-size="13" font-family="Inter,sans-serif" font-weight="700" 
          text-anchor="middle" dominant-baseline="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
          {display}
        </text>''')
        elements.append(f'''<text x="{center_x}" y="{y + row_h/2 + 12}" fill="rgba(255,255,255,.6)" 
          font-size="10" font-family="Inter,sans-serif" 
          text-anchor="middle" dominant-baseline="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
          {d["label"]}
        </text>''')
        
        # Conversion rate between stages
        if i > 0:
            rate = d["value"] / data[i-1]["value"] * 100
            elements.append(f'''<text x="{w - 20}" y="{y + 4}" fill="{config.text_muted}" 
              font-size="9" font-family="Inter,sans-serif" text-anchor="end" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.4}s" fill="freeze"/>
              {rate:.0f}%
            </text>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# MULTI-GAUGE DASHBOARD — Multiple radial gauges in a row
# Best for: KPI dashboards, scoring multiple metrics at once
# ═══════════════════════════════════════════════════════════════════

def gauge_dashboard(
    data: list[dict],
    config: VizConfig,
    size: int = 100,
) -> str:
    """Generate a row of radial gauges.
    
    data: [{"label": "NPS", "value": 72, "max": 100, "display": "72"},
           {"label": "Retention", "value": 97, "max": 100, "display": "97%"},
           {"label": "Growth", "value": 312, "max": 400, "display": "312%"}]
    """
    gauges = []
    for d in data:
        gauge = radial_gauge(
            value=d["value"],
            max_value=d.get("max", 100),
            config=config,
            label=d["label"],
            display=d.get("display", str(d["value"])),
            size=size,
            ring_width=max(8, size // 12),
        )
        gauges.append(f'<div style="text-align:center">{gauge}</div>')
    
    return f'<div style="display:flex;gap:24px;align-items:center;justify-content:center">{"".join(gauges)}</div>'


# ═══════════════════════════════════════════════════════════════════
# PROPORTIONAL CIRCLES — Shows relative magnitude
# Best for: TAM/SAM/SOM, comparing sizes of things
# ═══════════════════════════════════════════════════════════════════

def proportional_circles(
    data: list[dict],
    config: VizConfig,
    benchmark: dict | None = None,
) -> str:
    """Generate proportional circles where AREA represents value.
    
    data: [{"label": "TAM", "value": 840, "display": "$840B"},
           {"label": "SAM", "value": 120, "display": "$120B"},
           {"label": "SOM", "value": 12, "display": "$12B"}]
    benchmark: optional ghosted ring at a comparison value
        {"value": <number>, "label": "Reachable today"} — drawn as a dashed
        outline so relative size is FELT (DATA_VIZ_RESEARCH.md §4a).
    """
    w, h = config.width, config.height
    max_val = max(d["value"] for d in data) if data else 1
    max_radius = min(w, h) * 0.35
    
    # Sort by value descending (largest behind)
    sorted_data = sorted(data, key=lambda x: x["value"], reverse=True)
    
    elements = []
    center_x = w / 2
    center_y = h / 2
    
    for i, d in enumerate(sorted_data):
        # Area proportional: radius = max_r * sqrt(value/max_value)
        ratio = d["value"] / max_val
        r = max_radius * math.sqrt(ratio)
        delay = i * 0.2
        
        # Opacity decreases for inner circles (they overlay)
        opacity = 0.15 + (i * 0.15)
        
        elements.append(f'''<circle cx="{center_x}" cy="{center_y}" r="0" 
          fill="{config.accent}" opacity="{opacity}">
          <animate attributeName="r" from="0" to="{r}" 
            dur="0.8s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
        </circle>''')
        
        # Labels
        label_y = center_y + r + 16 if i == 0 else center_y - 2
        display = d.get("display", str(d["value"]))
        
        if i == len(sorted_data) - 1:  # Innermost (smallest, most important)
            elements.append(f'''<text x="{center_x}" y="{center_y - 8}" fill="{config.text_color}" 
              font-size="20" font-family="Inter,sans-serif" font-weight="800" 
              text-anchor="middle" dominant-baseline="middle" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.5}s" fill="freeze"/>
              {display}
            </text>''')
            elements.append(f'''<text x="{center_x}" y="{center_y + 12}" fill="{config.text_muted}" 
              font-size="9" font-family="Inter,sans-serif" font-weight="600" 
              text-anchor="middle" letter-spacing=".1em" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.5}s" fill="freeze"/>
              {d["label"].upper()}
            </text>''')
        else:
            # Label at the top of the circle
            elements.append(f'''<text x="{center_x}" y="{center_y - r + 16}" fill="{config.text_muted}" 
              font-size="10" font-family="Inter,sans-serif" 
              text-anchor="middle" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.5}s" fill="freeze"/>
              {d["label"]} · {display}
            </text>''')
    
    # Ghosted benchmark ring (DATA_VIZ_RESEARCH.md §4a): a dashed outline at a
    # comparison value so the magnitudes are FELT against a reference.
    if isinstance(benchmark, dict) and isinstance(benchmark.get("value"), (int, float)) and max_val:
        bv = max(float(benchmark["value"]), 0.0)
        br = max_radius * math.sqrt(bv / max_val)
        blabel = _esc_txt(benchmark.get("label") or "Benchmark")
        elements.append(
            f'<circle cx="{center_x}" cy="{center_y}" r="{br:.1f}" fill="none" '
            f'stroke="{config.text_muted}" stroke-width="1.5" stroke-dasharray="4 4" opacity=".6"/>'
        )
        elements.append(
            f'<text x="{center_x}" y="{center_y - br - 8:.1f}" fill="{config.text_muted}" '
            f'font-size="9" font-family="Inter,sans-serif" text-anchor="middle">{blabel}</text>'
        )
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# DATA STORY DETECTOR — Picks the right viz for the data
# ═══════════════════════════════════════════════════════════════════

def detect_data_story(
    intent: str,
    data: list[dict],
    headline: str = "",
) -> str:
    """Analyze data and determine what STORY it tells.
    
    Returns the story type: magnitude, change, ranking, flow, 
    composition, progress, timeline, comparison
    """
    text = f"{intent} {headline}".lower()
    
    # Check data structure
    has_before_after = any("before" in d and "after" in d for d in data)
    has_type_field = any("type" in d for d in data)
    all_have_max = all("max" in d for d in data)
    values_sum_to_100 = abs(sum(d.get("value", 0) for d in data) - 100) < 5
    
    if has_before_after:
        return "change"
    if has_type_field and any(d.get("type") in ("add", "subtract") for d in data):
        return "flow"
    if values_sum_to_100 or "allocation" in text or "mix" in text or "split" in text:
        return "composition"
    if all_have_max or "progress" in text or "score" in text or "goal" in text:
        return "progress"
    if "funnel" in text or "conversion" in text or "pipeline" in text:
        return "flow"
    if "tam" in text or "sam" in text or "market size" in text or "billion" in text:
        return "magnitude"
    if "rank" in text or "vs" in text or "competitor" in text or "compare" in text:
        return "ranking"
    if "growth" in text or "revenue" in text or "arr" in text:
        return "change"
    
    # Default based on data count
    if len(data) <= 3:
        return "magnitude"
    return "ranking"


def auto_visualize(
    intent: str,
    data: list[dict],
    config: VizConfig,
    headline: str = "",
) -> str:
    """Automatically pick and generate the best visualization.
    
    This is the main entry point — give it data, it picks the story type
    and generates the most impactful visualization.
    """
    story = detect_data_story(intent, data, headline)
    
    if story == "change":
        if any("before" in d and "after" in d for d in data):
            return slope_chart(data, config)
        else:
            return waterfall_chart(data, config)
    
    elif story == "flow":
        if any(d.get("type") in ("add", "subtract", "start", "total") for d in data):
            return waterfall_chart(data, config)
        else:
            return funnel_chart(data, config)
    
    elif story == "composition":
        return waffle_chart(data, config)
    
    elif story == "progress":
        return gauge_dashboard(data, config)
    
    elif story == "magnitude":
        return proportional_circles(data, config)
    
    elif story == "ranking":
        return lollipop_chart(data, config)
    
    else:
        return lollipop_chart(data, config)



# ═══════════════════════════════════════════════════════════════════
# SPARKLINE METRIC ROW — Inline charts beside numbers
# Best for: KPI strips with trend context
# ═══════════════════════════════════════════════════════════════════

def sparkline_metrics(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate a row of metrics each with an inline sparkline.
    
    data: [{"label": "MRR", "value": "$1.05M", "trend": [180,280,420,580,780,1050], "direction": "up"}]
    """
    items = []
    for d in data:
        trend = d.get("trend", [])
        direction = d.get("direction", "up")
        
        # Generate sparkline path
        spark_svg = ""
        if trend and len(trend) >= 3:
            spark_w, spark_h = 64, 24
            min_v = min(trend)
            max_v = max(trend)
            v_range = max_v - min_v if max_v != min_v else 1
            
            points = []
            for i, v in enumerate(trend):
                x = (i / (len(trend) - 1)) * spark_w
                y = spark_h - ((v - min_v) / v_range * (spark_h - 4)) - 2
                points.append(f"{x},{y}")
            
            path = "M " + " L ".join(points)
            color = _pos(config) if direction == "up" else _neg(config)
            
            # Area fill
            area_path = path + f" L {spark_w},{spark_h} L 0,{spark_h} Z"
            
            spark_svg = f'''<svg viewBox="0 0 {spark_w} {spark_h}" width="{spark_w}" height="{spark_h}" style="display:block;margin-top:8px" xmlns="http://www.w3.org/2000/svg">
              <path d="{area_path}" fill="{color}" opacity=".1"/>
              <path d="{path}" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
              <circle cx="{spark_w}" cy="{points[-1].split(',')[1]}" r="2.5" fill="{color}"/>
            </svg>'''
        
        items.append(f'''<div style="min-width:120px">
          <div style="font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:{config.text_muted};margin-bottom:4px">{d["label"]}</div>
          <div style="font-size:24px;font-weight:800;color:{config.text_color};font-variant-numeric:tabular-nums">{d["value"]}</div>
          {spark_svg}
        </div>''')
    
    return f'<div style="display:flex;gap:32px;align-items:flex-start">{"".join(items)}</div>'


# ═══════════════════════════════════════════════════════════════════
# DUMBBELL CHART — Shows gap between two values per category
# Best for: Before/after, competitor comparison, gap analysis
# ═══════════════════════════════════════════════════════════════════

def dumbbell_chart(
    data: list[dict],
    config: VizConfig,
    after_label: str = "After",
) -> str:
    """Generate a dumbbell chart showing gaps between pairs.
    
    data: [{"label": "Mobile Money", "start": 72, "end": 24, 
            "start_label": "72%", "end_label": "24%"}]
    after_label: legend label for the "after" series (e.g. the company name).
    """
    w, h = config.width, config.height
    n = len(data)
    margin_l = 110
    margin_r = 50
    margin_t = 32
    margin_b = 24
    chart_w = w - margin_l - margin_r
    row_h = (h - margin_t - margin_b) / n
    
    # Find value range
    all_vals = []
    for d in data:
        all_vals.extend([d["start"], d["end"]])
    v_min = 0
    v_max = max(all_vals) * 1.1
    v_range = v_max - v_min if v_max != v_min else 1
    
    def x_pos(val):
        return margin_l + (val - v_min) / v_range * chart_w
    
    elements = []
    
    # Grid lines
    for tick in range(0, int(v_max) + 1, 20):
        x = x_pos(tick)
        elements.append(f'''<line x1="{x}" y1="{margin_t}" x2="{x}" y2="{h - margin_b}" stroke="{config.grid_color}" stroke-width="1"/>''')
        elements.append(f'''<text x="{x}" y="{h - margin_b + 14}" fill="{config.text_muted}" font-size="9" font-family="Inter,sans-serif" text-anchor="middle">{tick}%</text>''')
    
    for i, d in enumerate(data):
        y = margin_t + row_h * i + row_h / 2
        x1 = x_pos(d["start"])
        x2 = x_pos(d["end"])
        delay = i * 0.12
        
        # Label
        elements.append(f'''<text x="{margin_l - 12}" y="{y}" fill="{config.text_color}" 
          font-size="11" font-family="Inter,sans-serif" font-weight="500" 
          text-anchor="end" dominant-baseline="middle" opacity=".7">{d["label"]}</text>''')
        
        # Connecting line (the "dumbbell bar")
        elements.append(f'''<line x1="{x1}" y1="{y}" x2="{x1}" y2="{y}" 
          stroke="{config.accent}" stroke-width="2" opacity=".3">
          <animate attributeName="x2" from="{x1}" to="{x2}" 
            dur="0.6s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
        </line>''')
        
        # Start dot (problem — larger, muted)
        elements.append(f'''<circle cx="{x1}" cy="{y}" r="5" fill="{config.text_muted}" opacity="0">
          <animate attributeName="opacity" to=".6" dur="0.3s" begin="{delay}s" fill="freeze"/>
        </circle>''')
        
        # End dot (solution — accent, prominent)
        elements.append(f'''<circle cx="{x1}" cy="{y}" r="5" fill="{config.accent}" opacity="0">
          <animate attributeName="cx" from="{x1}" to="{x2}" 
            dur="0.6s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay}s" fill="freeze"/>
        </circle>''')
        
        # Value labels
        elements.append(f'''<text x="{x1}" y="{y - 12}" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" text-anchor="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.1}s" fill="freeze"/>
          {d.get("start_label", str(d["start"]))}
        </text>''')
        elements.append(f'''<text x="{x1}" y="{y - 12}" fill="{config.text_color}" 
          font-size="9" font-family="Inter,sans-serif" font-weight="600" text-anchor="middle" opacity="0">
          <animate attributeName="x" from="{x1}" to="{x2}" 
            dur="0.6s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
          {d.get("end_label", str(d["end"]))}
        </text>''')
    
    # Legend
    elements.append(f'''<circle cx="{margin_l}" cy="{margin_t - 12}" r="4" fill="{config.text_muted}" opacity=".5"/>
    <text x="{margin_l + 10}" y="{margin_t - 9}" fill="{config.text_muted}" font-size="9" font-family="Inter,sans-serif">Before</text>
    <circle cx="{margin_l + 70}" cy="{margin_t - 12}" r="4" fill="{config.accent}"/>
    <text x="{margin_l + 80}" y="{margin_t - 9}" fill="{config.text_muted}" font-size="9" font-family="Inter,sans-serif">{_esc_txt(after_label)}</text>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# ANNOTATED AREA CURVE — Growth line with milestone callouts
# Best for: Revenue trajectory with key events annotated
# ═══════════════════════════════════════════════════════════════════

def annotated_growth_curve(
    data: list[dict],
    config: VizConfig,
    annotations: list[dict] | None = None,
    benchmark: dict | None = None,
) -> str:
    """Growth curve with milestone annotations.
    
    data: [{"label": "Jul", "value": 180}, {"label": "Aug", "value": 280}, ...]
    annotations: [{"index": 3, "text": "Launched Nigeria", "side": "top"}]
    benchmark: optional ghosted comparison so the hero curve is FELT as fast, not
        just shown (DATA_VIZ_RESEARCH.md §4a). Either:
          {"series": [..same length as data..], "label": "Industry pace"}  or
          {"value": <number>, "label": "Target"}
    """
    annotations = annotations or []
    w, h = config.width, config.height
    n = len(data)
    margin_l = 48
    margin_r = 24
    margin_t = 32
    margin_b = 32
    chart_w = w - margin_l - margin_r
    chart_h = h - margin_t - margin_b
    
    values = [d["value"] for d in data]
    v_min = 0
    # Include benchmark in the scale so both the hero curve and the ghost fit.
    _bseries = benchmark.get("series") if isinstance(benchmark, dict) else None
    _bvalue = benchmark.get("value") if isinstance(benchmark, dict) else None
    _scale_vals = list(values)
    if isinstance(_bseries, (list, tuple)) and _bseries:
        _scale_vals += [float(x) for x in _bseries if isinstance(x, (int, float))]
    if isinstance(_bvalue, (int, float)):
        _scale_vals.append(float(_bvalue))
    v_max = (max(_scale_vals) if _scale_vals else 1) * 1.15
    v_range = v_max - v_min if v_max != v_min else 1
    
    # Generate smooth curve points
    points = []
    for i, v in enumerate(values):
        x = margin_l + (i / (n - 1)) * chart_w
        y = margin_t + chart_h - ((v - v_min) / v_range * chart_h)
        points.append((x, y))
    
    # Build SVG path with smooth bezier curves
    path_parts = [f"M {points[0][0]} {points[0][1]}"]
    for i in range(1, len(points)):
        px, py = points[i-1]
        cx, cy = points[i]
        # Control points for smooth curve
        cp1x = px + (cx - px) * 0.4
        cp2x = px + (cx - px) * 0.6
        path_parts.append(f"C {cp1x} {py} {cp2x} {cy} {cx} {cy}")
    
    line_path = " ".join(path_parts)
    
    # Area path (close to bottom)
    area_path = line_path + f" L {points[-1][0]} {margin_t + chart_h} L {points[0][0]} {margin_t + chart_h} Z"
    
    # Calculate path length for animation
    total_len = sum(
        math.sqrt((points[i][0]-points[i-1][0])**2 + (points[i][1]-points[i-1][1])**2)
        for i in range(1, len(points))
    )
    
    elements = []
    
    # Gradient + hero-glow defs (unique ids avoid collisions across stacked charts)
    gid = _uid("ag")
    glow_id = _uid("agglow")
    bright = _bright(config)
    line_filter = f' filter="url(#{glow_id})"' if config.glow else ""
    glow_def = _glow_defs(glow_id, std=3.0) if config.glow else ""
    elements.append(f'''<defs>
      <linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="{config.accent}" stop-opacity="0.18"/>
        <stop offset="100%" stop-color="{config.accent}" stop-opacity="0.01"/>
      </linearGradient>{glow_def}
    </defs>''')
    
    # Horizontal grid lines (subtle)
    for i in range(5):
        gy = margin_t + (chart_h / 4) * i
        gval = v_max - (v_range / 4) * i
        elements.append(f'''<line x1="{margin_l}" y1="{gy}" x2="{w - margin_r}" y2="{gy}" stroke="{config.grid_color}" stroke-width="1"/>''')
        elements.append(f'''<text x="{margin_l - 8}" y="{gy + 3}" fill="{config.text_muted}" font-size="9" font-family="Inter,sans-serif" text-anchor="end">{int(gval)}</text>''')
    
    # Ghosted benchmark (DATA_VIZ_RESEARCH.md §4a): a muted comparison drawn
    # behind the hero line so the growth is FELT as fast/winning, not just shown.
    if isinstance(_bseries, (list, tuple)) and len(_bseries) == n:
        gpts = []
        for i, bv in enumerate(_bseries):
            gx = margin_l + (i / (n - 1)) * chart_w
            gy = margin_t + chart_h - ((float(bv) - v_min) / v_range * chart_h)
            gpts.append(f"{gx:.1f},{gy:.1f}")
        blabel = _esc_txt(benchmark.get("label") or "Benchmark")
        last_x, last_y = gpts[-1].split(",")
        elements.append(
            f'<polyline points="{" ".join(gpts)}" fill="none" stroke="{config.text_muted}" '
            f'stroke-width="2" stroke-dasharray="5 5" opacity=".5"/>'
        )
        elements.append(
            f'<text x="{float(last_x):.1f}" y="{float(last_y) - 8:.1f}" fill="{config.text_muted}" '
            f'font-size="9" font-family="Inter,sans-serif" text-anchor="end">{blabel}</text>'
        )
    elif isinstance(_bvalue, (int, float)):
        by = margin_t + chart_h - ((float(_bvalue) - v_min) / v_range * chart_h)
        blabel = _esc_txt(benchmark.get("label") or "Benchmark")
        elements.append(
            f'<line x1="{margin_l}" y1="{by:.1f}" x2="{w - margin_r}" y2="{by:.1f}" '
            f'stroke="{config.text_muted}" stroke-width="1.5" stroke-dasharray="5 5" opacity=".5"/>'
        )
        elements.append(
            f'<text x="{w - margin_r}" y="{by - 6:.1f}" fill="{config.text_muted}" '
            f'font-size="9" font-family="Inter,sans-serif" text-anchor="end">{blabel}</text>'
        )
    
    # Area fill
    elements.append(f'''<path d="{area_path}" fill="url(#{gid})" opacity="0">
      <animate attributeName="opacity" to="1" dur="0.8s" begin="0.3s" fill="freeze"/>
    </path>''')
    
    # Line (animated draw) — hero glow as data-ink
    elements.append(f'''<path d="{line_path}" fill="none" stroke="{config.accent}" stroke-width="2.8" 
      stroke-linecap="round" stroke-linejoin="round"{line_filter}
      stroke-dasharray="{total_len}" stroke-dashoffset="{total_len}">
      <animate attributeName="stroke-dashoffset" from="{total_len}" to="0" 
        dur="1.2s" begin="0.2s" fill="freeze" 
        calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
    </path>''')
    
    # Data points + labels
    for i, (d, (px, py)) in enumerate(zip(data, points)):
        is_last = (i == len(points) - 1)
        # Hero (final) point: luminous + pulsing halo. Others stay muted.
        if is_last and config.glow:
            elements.append(_halo_ring(px, py, 8, config.accent))
            elements.append(f'''<circle cx="{px}" cy="{py}" r="5" fill="{bright}" filter="url(#{glow_id})" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{0.4 + i*0.1}s" fill="freeze"/>
            </circle>''')
        else:
            elements.append(f'''<circle cx="{px}" cy="{py}" r="3.5" fill="#fff" stroke="{config.accent}" stroke-width="2" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{0.4 + i*0.1}s" fill="freeze"/>
            </circle>''')
        
        # Value (only show for first, last, and annotated points)
        if i == 0 or i == len(data) - 1 or any(a.get("index") == i for a in annotations):
            display = d.get("display", f"${d['value']}K" if d['value'] < 1000 else f"${d['value']/1000:.1f}M")
            elements.append(f'''<text x="{px}" y="{py - 12}" fill="{config.text_color}" 
              font-size="10" font-family="Inter,sans-serif" font-weight="600" 
              text-anchor="middle" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{0.5 + i*0.1}s" fill="freeze"/>
              {display}
            </text>''')
        
        # X-axis label
        elements.append(f'''<text x="{px}" y="{margin_t + chart_h + 16}" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" text-anchor="middle">{d["label"]}</text>''')
    
    # Annotations (callout lines + labels)
    for ann in annotations:
        idx = ann.get("index", 0)
        if idx < len(points):
            ax, ay = points[idx]
            side = ann.get("side", "top")
            text = ann.get("text", "")
            ty = ay - 28 if side == "top" else ay + 28
            
            elements.append(f'''<line x1="{ax}" y1="{ay - 6}" x2="{ax}" y2="{ty + 4}" 
              stroke="{config.text_muted}" stroke-width="1" stroke-dasharray="2,2" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{0.8 + idx*0.1}s" fill="freeze"/>
            </line>''')
            elements.append(f'''<text x="{ax}" y="{ty}" fill="{config.text_muted}" 
              font-size="8" font-family="Inter,sans-serif" text-anchor="middle" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{0.9 + idx*0.1}s" fill="freeze"/>
              {text}
            </text>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# PAYBACK / LTV CURVE — the business-model hero
# Cumulative contribution per customer: starts in the CAC hole, crosses
# breakeven at the payback month, compounds to LTV. Anchored against a
# ghosted industry-payback benchmark. (See DATA_VIZ_RESEARCH.md §4a.)
# ═══════════════════════════════════════════════════════════════════

def payback_curve(
    config: VizConfig,
    *,
    payback_months: float = 4,
    ltv_cac: float = 8.2,
    horizon_months: float = 36,
    benchmark_months: float = 18,
    ltv_display: str = "",
    cac_display: str = "",
) -> str:
    """Self-contained SVG. Derives a clean convex curve from just the payback
    month and the LTV:CAC ratio — no cohort series required."""
    w, h = config.width, config.height
    ml, mr, mt, mb = 84, 60, 28, 42
    bright = _bright(config)
    tmut = config.text_muted
    warn = _neg(config)
    horizon = max(horizon_months, payback_months + 1)
    ratio = max(ltv_cac, 1.2)

    x0, x1 = ml, w - mr
    zero_y = mt + (h - mt - mb) * 0.60
    top_y = mt + 8
    bot_y = h - mb - 8

    def fx(m: float) -> float:
        return x0 + (x1 - x0) * (min(m, horizon) / horizon)

    def fy(v: float) -> float:
        if v >= 0:
            return zero_y - (v / ratio) * (zero_y - top_y)
        return zero_y + (-v) * (bot_y - zero_y)

    # Sample the curve
    months = [0, payback_months * 0.5, payback_months]
    rest = payback_months + (horizon - payback_months) * 0.34
    months += [rest, payback_months + (horizon - payback_months) * 0.66, horizon]
    pts = []
    for m in months:
        if m <= payback_months:
            v = -1.0 * (1 - (m / payback_months if payback_months else 1))
        else:
            frac = (m - payback_months) / (horizon - payback_months)
            v = ratio * (frac ** 0.82)
        pts.append((fx(m), fy(v)))

    line_path = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    total_len = sum(
        math.sqrt((pts[i][0] - pts[i-1][0])**2 + (pts[i][1] - pts[i-1][1])**2)
        for i in range(1, len(pts))
    )
    pay_x = fx(payback_months)
    glow_id = _uid("pbglow")
    grad_id = _uid("pbgrad")

    # CAC-hole area (below zero, before payback)
    hole = (f'<path d="M{x0},{zero_y:.1f} L{x0},{fy(-1):.1f} '
            f'L{pay_x:.1f},{zero_y:.1f} Z" fill="{warn}" fill-opacity=".15"/>')
    # Profit area (above zero, after payback)
    above_pts = [p for p in pts if p[0] >= pay_x - 0.5]
    area_path = (f'M{pay_x:.1f},{zero_y:.1f} '
                 + " ".join(f"L{x:.1f},{y:.1f}" for x, y in above_pts)
                 + f" L{x1},{zero_y:.1f} Z")

    bench_label = f"Typical payback ~{int(benchmark_months)} mo"
    ltv_txt = ltv_display or f"{ratio:.1f}× CAC"
    cac_txt = cac_display or "−1× CAC"

    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible;font-family:inherit">
  <defs>
    <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{config.accent}" stop-opacity=".30"/>
      <stop offset="1" stop-color="{config.accent}" stop-opacity="0"/>
    </linearGradient>{_glow_defs(glow_id, 3.4)}
  </defs>
  <line x1="{x0}" y1="{zero_y:.1f}" x2="{x1}" y2="{zero_y:.1f}" stroke="rgba(255,255,255,.22)" stroke-width="1.5"/>
  <text x="{x0}" y="{zero_y-6:.1f}" fill="{tmut}" font-size="11">break-even</text>
  <g stroke="rgba(255,255,255,.05)"><line x1="{x0}" y1="{top_y+12}" x2="{x1}" y2="{top_y+12}"/></g>
  {hole}
  <path d="{area_path}" fill="url(#{grad_id})" opacity="0"><animate attributeName="opacity" to="1" dur="0.8s" begin="0.5s" fill="freeze"/></path>
  <line x1="{x0}" y1="{bot_y:.1f}" x2="{fx(benchmark_months):.1f}" y2="{zero_y:.1f}" stroke="rgba(255,255,255,.22)" stroke-width="1.5" stroke-dasharray="5 5"/>
  <text x="{x1}" y="{fy(ratio*0.5):.1f}" text-anchor="end" fill="{tmut}" font-size="11">{bench_label}</text>
  <path d="{line_path}" fill="none" stroke="{config.accent}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#{glow_id})"
    stroke-dasharray="{total_len:.0f}" stroke-dashoffset="{total_len:.0f}">
    <animate attributeName="stroke-dashoffset" from="{total_len:.0f}" to="0" dur="1.3s" begin="0.2s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
  </path>
  <line x1="{pay_x:.1f}" y1="{top_y+12}" x2="{pay_x:.1f}" y2="{zero_y+22:.1f}" stroke="{bright}" stroke-width="1.5" stroke-dasharray="3 3"/>
  <circle cx="{pay_x:.1f}" cy="{zero_y:.1f}" r="6" fill="{bright}" filter="url(#{glow_id})"/>
  <text x="{pay_x+12:.1f}" y="{zero_y+24:.1f}" fill="{bright}" font-size="12" font-weight="600">payback · month {int(payback_months)}</text>
  <circle cx="{x0}" cy="{bot_y:.1f}" r="4" fill="{warn}"/>
  <text x="{x0+10}" y="{bot_y+18:.1f}" fill="{warn}" font-size="11">{cac_txt}</text>
  {_halo_ring(x1, top_y, 9, config.accent)}
  <circle cx="{x1}" cy="{top_y}" r="6" fill="{bright}" filter="url(#{glow_id})"/>
  <text x="{x1}" y="{top_y-12}" text-anchor="end" fill="{bright}" font-size="20" font-weight="700">{ltv_txt} LTV</text>
  <g fill="{tmut}" font-size="11" text-anchor="middle">
    <text x="{x0}" y="{h-12}">M0</text>
    <text x="{pay_x:.1f}" y="{h-12}">M{int(payback_months)}</text>
    <text x="{x1}" y="{h-12}">M{int(horizon)}</text>
  </g>
</svg>'''


# ═══════════════════════════════════════════════════════════════════
# CAPABILITY MATRIX — the competition slide, done honestly
# One hero (us) column glows; dots use shape (not just color) so the read
# survives colourblindness; decisive rows are highlighted; concede where
# honest. (See DATA_VIZ_RESEARCH.md §9 — kill the all-green table.)
# ═══════════════════════════════════════════════════════════════════

def capability_matrix(
    config: VizConfig,
    columns: list[dict],
    rows: list[dict],
) -> str:
    """columns: [{'name': str, 'hero': bool}]  rows: [{'label': str,
    'decisive': bool, 'values': [int]}] where int is 2=full, 1=partial, 0=none.
    Self-contained SVG; inherits the deck font."""
    if not columns or not rows:
        return ""
    w = config.width
    bright = _bright(config)
    acc = config.accent
    tmut = config.text_muted
    y0, rh = 56, 40
    n = len(rows)
    h = y0 + n * rh + 40
    glow_id = _uid("matglow")

    # Column x positions across the right ~half
    ncol = len(columns)
    span_l, span_r = w * 0.50, w * 0.92
    if ncol == 1:
        xs = [w * 0.72]
    else:
        xs = [span_l + (span_r - span_l) * (i / (ncol - 1)) for i in range(ncol)]
    for c, x in zip(columns, xs):
        c["_x"] = x

    def dot(cx: float, cy: float, state: int, hero: bool) -> str:
        if state == 0:
            return (f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="9" fill="none" stroke="rgba(255,255,255,.22)" stroke-width="2"/>'
                    f'<line x1="{cx-5:.0f}" y1="{cy:.0f}" x2="{cx+5:.0f}" y2="{cy:.0f}" stroke="rgba(255,255,255,.3)" stroke-width="2"/>')
        if state == 1:
            col = acc if hero else "rgba(255,255,255,.5)"
            return (f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="9" fill="none" stroke="{col}" stroke-width="2"/>'
                    f'<path d="M{cx:.0f},{cy-9:.0f} A9,9 0 0,1 {cx:.0f},{cy+9:.0f} Z" fill="{col}" opacity=".85"/>')
        fill = bright if hero else "rgba(255,255,255,.55)"
        flt = f' filter="url(#{glow_id})"' if hero else ""
        return (f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="10" fill="{fill}"{flt}/>'
                f'<path d="M{cx-4.5:.1f},{cy:.0f} l3,3 l6,-6.5" fill="none" stroke="#06121f" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')

    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible;font-family:inherit">',
             f'<defs>{_glow_defs(glow_id, 3.0)}</defs>']
    # headers
    for c in columns:
        hero = bool(c.get("hero"))
        col = bright if hero else "rgba(255,255,255,.6)"
        sh = f' style="text-shadow:0 0 14px {acc}"' if hero else ""
        parts.append(f'<text x="{c["_x"]:.0f}" y="36" text-anchor="middle" fill="{col}" '
                     f'font-size="{14 if hero else 12}" font-weight="{700 if hero else 500}"{sh}>{c.get("name","")}</text>')
    # rows
    for ri, r in enumerate(rows):
        y = y0 + ri * rh
        decisive = bool(r.get("decisive"))
        if decisive:
            parts.append(f'<rect x="20" y="{y-20}" width="{w-40}" height="36" rx="8" fill="{acc}" fill-opacity=".06"/>')
        lab_col = "#fff" if decisive else "rgba(255,255,255,.6)"
        parts.append(f'<text x="40" y="{y+5}" fill="{lab_col}" font-size="13" font-weight="{600 if decisive else 400}">{r.get("label","")}</text>')
        vals = r.get("values", [])
        for ci, c in enumerate(columns):
            st = vals[ci] if ci < len(vals) else 0
            parts.append(dot(c["_x"], y, st, bool(c.get("hero")) and st == 2 and decisive))
    # legend
    ly = y0 + n * rh + 14
    parts.append(f'<circle cx="46" cy="{ly}" r="7" fill="{acc}"/><text x="60" y="{ly+4}" fill="{tmut}" font-size="10">Full</text>')
    parts.append(f'<path d="M150,{ly-7} A7,7 0 0,1 150,{ly+7} Z" fill="rgba(255,255,255,.5)"/><circle cx="150" cy="{ly}" r="7" fill="none" stroke="rgba(255,255,255,.5)" stroke-width="1.5"/><text x="164" y="{ly+4}" fill="{tmut}" font-size="10">Partial</text>')
    parts.append(f'<circle cx="264" cy="{ly}" r="7" fill="none" stroke="rgba(255,255,255,.22)" stroke-width="2"/><text x="278" y="{ly+4}" fill="{tmut}" font-size="10">None</text>')
    parts.append('</svg>')
    return "".join(parts)


# ═══════════════════════════════════════════════════════════════════
# GROWTH — SLOT VARIANTS for the editorial Traction frame
# Same data (a value-over-time series), three interchangeable forms so
# decks vary: the area curve (annotated_growth_curve), a dramatic
# two-point slope, and gradient columns with step deltas. All glow the
# final/hero point and inherit the deck font + accent.
# ═══════════════════════════════════════════════════════════════════

def _disp(d: dict) -> str:
    return str(d.get("display") or d.get("value") or "")


def growth_slope(data: list[dict], config: VizConfig) -> str:
    """Dramatic two-point slope: first value → last value, with the multiple
    named. Best when the story is 'we grew Nx'. Self-contained SVG."""
    if len(data) < 2:
        return ""
    w, h = config.width, config.height
    bright = _bright(config)
    gid = _uid("gsl")
    glow = _glow_defs(gid, 3.4) if config.glow else ""
    flt = f' filter="url(#{gid})"' if config.glow else ""
    first, last = data[0], data[-1]
    fv = float(first.get("value") or 0)
    lv = float(last.get("value") or 0)
    vals = [float(d.get("value") or 0) for d in data]
    vmax, vmin = max(vals), min(vals)
    rng = (vmax - vmin) or 1
    mt, mb = 44, h - 52
    lx, rx = w * 0.22, w * 0.82

    def y(v: float) -> float:
        return mb - (v - vmin) / rng * (mb - mt)

    y1, y2 = y(fv), y(lv)
    mult = (lv / fv) if fv else 0
    mult_txt = f"{mult:.0f}\u00d7" if mult >= 2 and abs(mult - round(mult)) < 0.15 else (f"{mult:.1f}\u00d7" if mult >= 1.5 else "")
    note = f'<text x="{(lx+rx)/2:.0f}" y="{(y1+y2)/2 - 22:.0f}" text-anchor="middle" fill="{bright}" font-size="16" font-weight="600" font-family="inherit">{mult_txt} growth</text>' if mult_txt else ""
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible;font-family:inherit"><defs>{glow}</defs>
  <line x1="{lx:.0f}" y1="{mt}" x2="{lx:.0f}" y2="{mb}" stroke="rgba(255,255,255,.1)"/>
  <line x1="{rx:.0f}" y1="{mt}" x2="{rx:.0f}" y2="{mb}" stroke="rgba(255,255,255,.1)"/>
  <line x1="{lx:.0f}" y1="{y1:.0f}" x2="{rx:.0f}" y2="{y2:.0f}" stroke="{config.accent}" stroke-width="3.4" stroke-linecap="round"{flt}/>
  <circle cx="{lx:.0f}" cy="{y1:.0f}" r="6" fill="rgba(255,255,255,.45)"/>
  {_halo_ring(rx, y2, 10, config.accent) if config.glow else ""}
  <circle cx="{rx:.0f}" cy="{y2:.0f}" r="7" fill="{bright}"{flt}/>
  <text x="{lx:.0f}" y="{y1-16:.0f}" text-anchor="middle" font-size="18" font-weight="700" fill="rgba(255,255,255,.6)" font-family="inherit">{_disp(first)}</text>
  <text x="{rx:.0f}" y="{y2-16:.0f}" text-anchor="middle" font-size="22" font-weight="700" fill="{bright}" font-family="inherit">{_disp(last)}</text>
  <text x="{lx:.0f}" y="{mb+24:.0f}" text-anchor="middle" font-size="12" fill="{config.text_muted}" font-family="inherit">{_esc_txt(first.get("label"))}</text>
  <text x="{rx:.0f}" y="{mb+24:.0f}" text-anchor="middle" font-size="12" fill="{bright}" font-family="inherit">{_esc_txt(last.get("label"))}</text>
  {note}
</svg>'''


def growth_columns(data: list[dict], config: VizConfig) -> str:
    """Gradient columns with step-over-step delta %, last column glowing.
    A reinvented bar chart — one hero, deltas annotated, no chartjunk."""
    if not data:
        return ""
    w, h = config.width, config.height
    bright = _bright(config)
    gid = _uid("gco")
    grad = _uid("gcg")
    glow = _glow_defs(gid, 3.2) if config.glow else ""
    n = len(data)
    ml, mr, mt, mb = 20, 20, 56, h - 30
    chart_w = w - ml - mr
    slot = chart_w / n
    bw = min(slot * 0.5, 80)
    vals = [float(d.get("value") or 0) for d in data]
    vmax = max(vals) or 1
    base = mb

    def y(v: float) -> float:
        return base - (v / vmax) * (base - mt)

    cols, deltas, labels = [], [], []
    for i, d in enumerate(data):
        cx = ml + slot * i + slot / 2
        x = cx - bw / 2
        v = vals[i]
        yt = y(v)
        hero = (i == n - 1)
        fill = f"url(#{grad})" if hero else "rgba(255,255,255,.18)"
        flt = f' filter="url(#{gid})"' if hero and config.glow else ""
        cols.append(f'<rect x="{x:.1f}" y="{base:.0f}" width="{bw:.0f}" height="0" rx="4" fill="{fill}"{flt}>'
                    f'<animate attributeName="y" to="{yt:.0f}" dur="0.6s" begin="{0.1+i*0.08:.2f}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>'
                    f'<animate attributeName="height" to="{base-yt:.0f}" dur="0.6s" begin="{0.1+i*0.08:.2f}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/></rect>')
        if hero:
            cols.append(f'<text x="{cx:.0f}" y="{yt-12:.0f}" text-anchor="middle" font-size="18" font-weight="700" fill="{bright}" font-family="inherit">{_disp(d)}</text>')
        if i > 0 and vals[i-1] > 0:
            dlt = (v - vals[i-1]) / vals[i-1] * 100
            mxh = (y(vals[i-1]) + yt) / 2 - 8
            deltas.append(f'<text x="{ml+slot*i:.0f}" y="{mxh:.0f}" text-anchor="middle" font-size="12" font-weight="600" fill="{bright}" font-family="inherit">+{dlt:.0f}%</text>')
        labels.append(f'<text x="{cx:.0f}" y="{mb+20:.0f}" text-anchor="middle" font-size="11" fill="{config.text_muted}" font-family="inherit">{_esc_txt(d.get("label"))}</text>')
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible;font-family:inherit"><defs>{glow}
  <linearGradient id="{grad}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{bright}"/><stop offset="1" stop-color="{config.accent_muted or config.accent}"/></linearGradient></defs>
  <line x1="{ml}" y1="{mb:.0f}" x2="{w-mr}" y2="{mb:.0f}" stroke="rgba(255,255,255,.12)"/>
  {"".join(cols)}{"".join(deltas)}{"".join(labels)}
</svg>'''


def _esc_txt(t: Any) -> str:
    import html as _h
    return _h.escape(str(t)) if t is not None else ""


# Registry of interchangeable forms per slide slot → used by the selector.
GROWTH_VARIANTS = ("area_curve", "slope", "columns")


def render_growth(variant: str, data: list[dict], config: VizConfig,
                  annotations: list[dict] | None = None,
                  benchmark: dict | None = None) -> str:
    """Render one growth form by name (the slot the selector fills)."""
    if variant == "slope":
        return growth_slope(data, config)
    if variant == "columns":
        return growth_columns(data, config)
    return annotated_growth_curve(data, config, annotations or [], benchmark=benchmark)


# ═══════════════════════════════════════════════════════════════════
# INSIGHT TITLE SLOT — the message layer (the #1 effectiveness lever)
# Research: a chart only "lands" when it carries a declarative CONCLUSION
# in words, with the key metric highlighted (the "focus"). Kellogg/Franconeri
# (IEEE 2021): declutter+focus → 2.5× more likely to capture the takeaway.
# Zelazny/McKinsey: "the title is your sermon" — state the conclusion, not the
# topic ("ARR tripled to $1.28M", not "Revenue over time").
# This wraps ANY chart (SVG or HTML) with a properly designed title block.
# ═══════════════════════════════════════════════════════════════════

import re as _re

# Matches the first metric-like token to auto-highlight: $1.28M, 312%, 8.2×,
# 20%, 11s, 3.4x, €840B, 5,200 — number with optional currency + unit.
_METRIC_RE = _re.compile(
    r"[$€£]?\d[\d,\.]*\s?(?:%|×|x|bn|mn|[KMBkmb]|hrs?|mins?|s|mo|months?|days?|×)?\+?"
)


def _highlight_metric(insight: str, color: str, accent_word: str = "") -> str:
    """Escape `insight`, then wrap the focus keyword (an explicit `accent_word`,
    else the first metric token) in a bold accent span so it pops preattentively."""
    safe = _esc_txt(insight)
    target = ""
    if accent_word:
        target = _esc_txt(accent_word)
        if target not in safe:
            target = ""
    if not target:
        m = _METRIC_RE.search(insight)
        if m:
            target = _esc_txt(m.group(0).strip())
    if not target:
        return safe
    span = f'<span style="color:{color};font-weight:800">{target}</span>'
    return safe.replace(target, span, 1)


def titled_viz(
    chart: str,
    config: VizConfig,
    *,
    insight: str = "",
    sub: str = "",
    accent_word: str = "",
    align: str = "left",
) -> str:
    """Wrap a chart with a declarative INSIGHT title (the conclusion in words).

    chart:       any chart HTML/SVG from this module.
    insight:     the takeaway sentence, e.g. "ARR tripled to $1.28M in 18 months".
                 Keep it short (Zelazny: <12 words); state the conclusion.
    sub:         optional muted context/source line, e.g. "Q1'23–Q1'26 · GAAP".
    accent_word: substring of `insight` to highlight; defaults to the first
                 metric token (auto-focus).
    """
    if not insight:
        return chart  # no message → render the chart bare (no empty title bar)

    bright = _bright(config)
    title_html = _highlight_metric(insight, bright, accent_word)
    text_align = "center" if align == "center" else "left"
    rule_margin = "0 auto 14px" if align == "center" else "0 0 14px"
    sub_html = ""
    if sub:
        sub_html = (
            f'<div style="margin-top:8px;font-size:13px;line-height:1.4;'
            f'color:{config.text_muted};letter-spacing:.01em">{_esc_txt(sub)}</div>'
        )
    # The accent rule: a short brand gesture that anchors the title block.
    rule = (
        f'<div style="width:34px;height:3px;border-radius:3px;'
        f'background:{config.accent};margin:{rule_margin}"></div>'
    )
    return (
        f'<div style="font-family:inherit;display:flex;flex-direction:column;'
        f'gap:18px;width:100%;text-align:{text_align}">'
        f'<div>{rule}'
        f'<div style="font-size:25px;font-weight:750;line-height:1.22;'
        f'letter-spacing:-.01em;color:{config.text_color};'
        f'font-variant-numeric:tabular-nums;max-width:42ch'
        f'{";margin:0 auto" if align == "center" else ""}">{title_html}</div>'
        f'{sub_html}</div>'
        f'<div style="flex:1;min-height:0">{chart}</div>'
        f'</div>'
    )


def growth_multiple(data: list[dict]) -> str:
    """Numeric fallback for an insight title when the pipeline gives none:
    returns e.g. "3.2×" or "+186%" from a value-over-time series. The pipeline
    should prefer a real authored sentence; this is a safe last resort."""
    vals = [float(d.get("value") or 0) for d in data if isinstance(d, dict)]
    vals = [v for v in vals if v]
    if len(vals) < 2 or vals[0] <= 0:
        return ""
    mult = vals[-1] / vals[0]
    if mult >= 2:
        return f"{mult:.0f}×" if abs(mult - round(mult)) < 0.15 else f"{mult:.1f}×"
    return f"+{(mult - 1) * 100:.0f}%"
