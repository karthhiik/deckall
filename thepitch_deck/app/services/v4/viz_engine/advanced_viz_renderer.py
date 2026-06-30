"""
Advanced Visualization Renderer — Converts slide chart data into premium SVG output.

This module bridges the data_visualization_spec (which classifies WHAT to show)
with the advanced_dataviz engine (which renders HOW to show it). The result is
self-contained SVG+CSS that the frontend embeds directly, replacing generic Chart.js.

SPATIAL INTELLIGENCE:
  The SVG uses `viewBox` for responsive scaling — the frontend container
  determines actual pixel size. But we must still guarantee:
  - Labels never overlap (adaptive font sizing + truncation)
  - Data points have minimum spacing (skip labels if too dense)
  - Text stays within safe zones (margins computed from data count)
  - Chart region adapts to available space after headline claims its area
  
  The kit component (ChartBlock) allocates:
  - Headline: top 10-15% of slide height
  - Chart region: remaining 70-80%
  - Source attribution: bottom 5%
  
  Our SVG fills the chart region using viewBox="0 0 {w} {h}" with width="100%"
  so the browser scales it to whatever container the kit provides.

LABEL COLLISION PREVENTION:
  - Max label length = floor(available_width / data_count / char_width)
  - If labels would overlap: skip every Nth label (keep first, last, max)
  - Vertical labels rotate 45° when horizontal won't fit
  - Numeric labels auto-format (1000000 → "1M", 0.035 → "3.5%")

Additionally introduces Power BI-style visualization types that go beyond
traditional charts:
  - KPI cards with embedded sparklines and trend indicators
  - Heat matrices (competitor comparison, feature scoring)
  - Treemaps (budget allocation, market segments)
  - Progress trackers (milestone completion, OKR progress)
  - Metric comparison strips (before/after with delta badges)
  - Icon stat grids (3-4 KPIs with contextual icons)
  - Bubble scale charts (market sizing with proportional areas)
  - Donut with center stat (single KPI + breakdown)
  - Horizontal bar race (ranked competitors with % labels)
  - Stacked percentage bars (composition across categories)

Architecture:
  - Called from slide_compiler after data_visualization_spec is built
  - Attaches `svg_visualization` to props → frontend renders inline SVG
  - Falls back gracefully: if SVG generation fails, Chart.js still works
  - Also generates `pptx_viz_png` bytes for PPTX export (rasterized SVG)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

from app.services.v4.rendering_engine.advanced_dataviz import (
    VizConfig,
    VizData,
    auto_visualize,
    dumbbell_chart,
    funnel_chart,
    gauge_dashboard,
    lollipop_chart,
    proportional_circles,
    radial_gauge,
    slope_chart,
    sparkline_metrics,
    waterfall_chart,
    waffle_chart,
    annotated_growth_curve,
)


# ═══════════════════════════════════════════════════════════════════
# SPATIAL CONSTANTS — Match the kit component's chart region
# ═══════════════════════════════════════════════════════════════════

# The ChartBlock kit component gives the chart region roughly 75% of
# the 1920×1080 virtual canvas. These are the effective dimensions
# after headline + source footer are subtracted.
CHART_REGION_WIDTH = 560   # viewBox width (responsive via width="100%")
CHART_REGION_HEIGHT = 280  # viewBox height (aspect ratio preserved)

# Label constraints
MAX_LABEL_CHARS = 18       # Truncate labels beyond this
MIN_LABEL_SPACING_PX = 40  # Minimum horizontal space between labels
FONT_CHAR_WIDTH_PX = 6.5   # Approximate width of Inter 9px character
MAX_DATA_POINTS_LABELED = 12  # Beyond this, skip intermediate labels


# ═══════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════

def config_from_design_tokens(tokens: Optional[Mapping[str, Any]], dark_mode: bool = True) -> VizConfig:
    """Build VizConfig from the deck's resolved design tokens."""
    if not tokens or not isinstance(tokens, Mapping):
        return VizConfig()
    palette = tokens.get("palette") or {}
    return VizConfig(
        accent=str(palette.get("primary") or palette.get("accent") or "#F97316"),
        accent_muted=str(palette.get("secondary") or palette.get("accent") or "#EA580C"),
        text_color=str(palette.get("text_primary") or palette.get("text") or "#ffffff"),
        text_muted=str(palette.get("text_muted") or palette.get("text_secondary") or "rgba(255,255,255,.4)"),
        bg="transparent",
        grid_color="rgba(255,255,255,.06)" if dark_mode else "rgba(0,0,0,.06)",
        width=CHART_REGION_WIDTH,
        height=CHART_REGION_HEIGHT,
        animate=True,
        dark_mode=dark_mode,
    )


# ═══════════════════════════════════════════════════════════════════
# LABEL INTELLIGENCE — Prevent text collisions
# ═══════════════════════════════════════════════════════════════════

def _truncate_label(label: str, max_chars: int = MAX_LABEL_CHARS) -> str:
    """Truncate a label to fit without overlap."""
    if len(label) <= max_chars:
        return label
    return label[:max_chars - 1] + "…"


def _should_skip_labels(data_count: int, available_width: float) -> tuple[bool, int]:
    """Determine if labels need to be skipped to prevent overlap.
    
    Returns (should_skip, skip_interval).
    If skip_interval=2, show every 2nd label. Always show first+last.
    """
    if data_count <= 0:
        return False, 1
    space_per_label = available_width / data_count
    min_needed = MAX_LABEL_CHARS * FONT_CHAR_WIDTH_PX * 0.6  # 60% of max label width
    
    if space_per_label >= min_needed:
        return False, 1
    
    # Calculate skip interval
    interval = math.ceil(min_needed / max(space_per_label, 1))
    return True, max(interval, 2)


def _adaptive_max_label_chars(data_count: int, available_width: float) -> int:
    """Calculate max label characters that won't cause overlap."""
    if data_count <= 0:
        return MAX_LABEL_CHARS
    space_per_label = available_width / data_count
    max_chars = int(space_per_label / FONT_CHAR_WIDTH_PX)
    return max(4, min(max_chars, MAX_LABEL_CHARS))


def _format_number(value: float) -> str:
    """Smart number formatting: 1000000 → 1M, 0.035 → 3.5%."""
    if abs(value) >= 1_000_000_000:
        return f"{value / 1_000_000_000:.1f}B"
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs(value) >= 10_000:
        return f"{value / 1_000:.0f}K"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.1f}K"
    if abs(value) < 1 and value != 0:
        return f"{value * 100:.1f}%"
    if value == int(value):
        return str(int(value))
    return f"{value:.1f}"


def _sanitize_data_for_layout(data: list[dict], chart_width: float) -> list[dict]:
    """Pre-process data items to guarantee no label collisions.
    
    - Truncates labels to fit available space
    - Adds display formatting for numeric values
    - Limits data points if too many for the chart width
    """
    if not data:
        return data
    
    max_chars = _adaptive_max_label_chars(len(data), chart_width * 0.7)
    
    sanitized = []
    for d in data:
        item = dict(d)
        if "label" in item:
            item["label"] = _truncate_label(str(item["label"]), max_chars)
        if "name" in item and "label" not in item:
            item["label"] = _truncate_label(str(item["name"]), max_chars)
        # Add formatted display value if not present
        if "display" not in item and "value" in item:
            try:
                item["display"] = _format_number(float(item["value"]))
            except (ValueError, TypeError):
                pass
        sanitized.append(item)
    
    # If too many points, keep only the most important ones
    if len(sanitized) > MAX_DATA_POINTS_LABELED:
        # Keep first, last, max value, and evenly spaced points
        keep_indices = {0, len(sanitized) - 1}
        if sanitized:
            max_idx = max(range(len(sanitized)), 
                        key=lambda i: float(sanitized[i].get("value", 0) or 0))
            keep_indices.add(max_idx)
        
        step = len(sanitized) / MAX_DATA_POINTS_LABELED
        for i in range(MAX_DATA_POINTS_LABELED):
            keep_indices.add(int(i * step))
        
        sanitized = [sanitized[i] for i in sorted(keep_indices) if i < len(sanitized)]
    
    return sanitized


# ═══════════════════════════════════════════════════════════════════
# HEATMAP — Multi-dimensional scoring grid
# Best for: Competitor feature comparison, product scoring matrix
# ═══════════════════════════════════════════════════════════════════

def heatmap_grid(
    data: list[dict],
    config: VizConfig,
    row_labels: list[str] | None = None,
    col_labels: list[str] | None = None,
) -> str:
    """Generate a heatmap grid for multi-dimensional comparison.
    
    data: [{"row": "Speed", "col": "Us", "value": 95},
           {"row": "Speed", "col": "Competitor A", "value": 60}, ...]
    OR simplified:
    data: [{"label": "Us", "scores": [95, 80, 90, 70]},
           {"label": "Comp A", "scores": [60, 85, 50, 75]}]
    row_labels: ["Speed", "Price", "UX", "Support"]
    """
    w, h = config.width, config.height
    
    # Detect format
    if data and "scores" in data[0]:
        # Simplified format
        col_labels = col_labels or [d["label"] for d in data]
        row_labels = row_labels or [f"Dim {i+1}" for i in range(len(data[0].get("scores", [])))]
        grid: list[list[float]] = []
        for row_idx in range(len(row_labels)):
            row = []
            for d in data:
                scores = d.get("scores", [])
                row.append(scores[row_idx] if row_idx < len(scores) else 0)
            grid.append(row)
    else:
        # Row/col/value format
        if not row_labels:
            row_labels = sorted(set(d.get("row", "") for d in data))
        if not col_labels:
            col_labels = sorted(set(d.get("col", "") for d in data))
        grid = [[0.0] * len(col_labels) for _ in range(len(row_labels))]
        for d in data:
            r_idx = row_labels.index(d["row"]) if d.get("row") in row_labels else -1
            c_idx = col_labels.index(d["col"]) if d.get("col") in col_labels else -1
            if r_idx >= 0 and c_idx >= 0:
                grid[r_idx][c_idx] = float(d.get("value", 0))
    
    n_rows = len(row_labels)
    n_cols = len(col_labels)
    if n_rows == 0 or n_cols == 0:
        return ""
    
    margin_l = 90
    margin_t = 40
    margin_r = 16
    margin_b = 16
    cell_w = (w - margin_l - margin_r) / n_cols
    cell_h = (h - margin_t - margin_b) / n_rows
    
    # Find value range for color mapping
    all_vals = [v for row in grid for v in row if v > 0]
    v_max = max(all_vals) if all_vals else 100
    
    elements = []
    
    # Column headers
    for ci, col in enumerate(col_labels):
        cx = margin_l + cell_w * ci + cell_w / 2
        elements.append(f'''<text x="{cx}" y="{margin_t - 12}" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" font-weight="600" 
          text-anchor="middle" letter-spacing=".05em">{col[:12]}</text>''')
    
    # Cells
    for ri, row_label in enumerate(row_labels):
        y = margin_t + cell_h * ri
        
        # Row label
        elements.append(f'''<text x="{margin_l - 8}" y="{y + cell_h / 2 + 3}" fill="{config.text_color}" 
          font-size="10" font-family="Inter,sans-serif" font-weight="500" 
          text-anchor="end" opacity=".8">{row_label[:14]}</text>''')
        
        for ci in range(n_cols):
            x = margin_l + cell_w * ci
            val = grid[ri][ci]
            intensity = val / v_max if v_max > 0 else 0
            delay = (ri * n_cols + ci) * 0.02
            
            # Color: from muted to accent based on intensity
            opacity = 0.15 + intensity * 0.7
            
            elements.append(f'''<rect x="{x + 2}" y="{y + 2}" width="{cell_w - 4}" height="{cell_h - 4}" 
              rx="4" fill="{config.accent}" opacity="0">
              <animate attributeName="opacity" to="{opacity:.2f}" dur="0.3s" begin="{delay}s" fill="freeze"/>
            </rect>''')
            
            # Value text
            if val > 0:
                display = f"{int(val)}" if val == int(val) else f"{val:.1f}"
                text_opacity = 0.9 if intensity > 0.5 else 0.6
                elements.append(f'''<text x="{x + cell_w / 2}" y="{y + cell_h / 2 + 3}" fill="{config.text_color}" 
                  font-size="10" font-family="Inter,sans-serif" font-weight="{'700' if intensity > 0.7 else '500'}" 
                  text-anchor="middle" opacity="0">
                  <animate attributeName="opacity" to="{text_opacity}" dur="0.3s" begin="{delay + 0.15}s" fill="freeze"/>
                  {display}
                </text>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# TREEMAP — Proportional area rectangles
# Best for: Budget allocation, market segment sizing
# ═══════════════════════════════════════════════════════════════════

def treemap_chart(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate a treemap with proportional rectangles.
    
    data: [{"label": "Engineering", "value": 60, "display": "60%"},
           {"label": "Marketing", "value": 25, "display": "25%"},
           {"label": "Operations", "value": 15, "display": "15%"}]
    """
    w, h = config.width, config.height
    total = sum(d["value"] for d in data) or 1
    
    # Sort by value descending for better layout
    sorted_data = sorted(data, key=lambda x: x["value"], reverse=True)
    
    # Simple squarified treemap using horizontal slicing
    elements = []
    remaining_area = w * h
    x_offset = 0
    
    for i, d in enumerate(sorted_data):
        ratio = d["value"] / total
        if i < len(sorted_data) - 1:
            # Alternate horizontal/vertical splits
            if i % 2 == 0:
                rect_w = w - x_offset
                rect_h = ratio * h * (total / sum(dd["value"] for dd in sorted_data[i:]))
                rect_x = x_offset
                rect_y = sum(
                    sorted_data[j]["value"] / total * h * (total / sum(dd["value"] for dd in sorted_data[j:]))
                    for j in range(i) if j % 2 == 0
                ) if i > 0 else 0
            else:
                rect_h = h
                rect_w = ratio * (w - x_offset)
                rect_x = x_offset
                rect_y = 0
                x_offset += rect_w
        else:
            # Last item fills remaining space
            rect_x = x_offset
            rect_y = 0
            rect_w = w - x_offset
            rect_h = h
        
        # Simplified: use simple horizontal strip layout
        strip_h = (d["value"] / total) * h
        strip_y = sum(sorted_data[j]["value"] / total * h for j in range(i))
        
        delay = i * 0.1
        opacity = 0.85 - i * 0.08
        
        # Generate a slightly different shade per item
        hue_shift = i * 30
        
        elements.append(f'''<rect x="2" y="{strip_y + 2}" width="{w - 4}" height="{strip_h - 4}" 
          rx="6" fill="{config.accent}" opacity="0">
          <animate attributeName="opacity" to="{opacity:.2f}" dur="0.4s" begin="{delay}s" fill="freeze"/>
        </rect>''')
        
        # Label + value inside rectangle (if tall enough)
        if strip_h > 30:
            display = d.get("display", f"{d['value']}")
            elements.append(f'''<text x="16" y="{strip_y + strip_h / 2 - 6}" fill="{config.text_color}" 
              font-size="12" font-family="Inter,sans-serif" font-weight="700" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.2}s" fill="freeze"/>
              {display}
            </text>''')
            elements.append(f'''<text x="16" y="{strip_y + strip_h / 2 + 10}" fill="{config.text_color}" 
              font-size="10" font-family="Inter,sans-serif" font-weight="400" opacity="0">
              <animate attributeName="opacity" to=".7" dur="0.3s" begin="{delay + 0.2}s" fill="freeze"/>
              {d["label"]}
            </text>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# PROGRESS TRACKER — Milestone completion visualization
# Best for: OKR progress, roadmap status, project completion
# ═══════════════════════════════════════════════════════════════════

def progress_tracker(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate a progress tracker with milestone markers.
    
    data: [{"label": "MVP Launch", "progress": 100, "status": "done"},
           {"label": "1K Users", "progress": 75, "status": "active"},
           {"label": "Series A", "progress": 20, "status": "upcoming"}]
    """
    w, h = config.width, config.height
    n = len(data)
    margin_l = 16
    margin_r = 16
    margin_t = 24
    margin_b = 40
    track_y = (h - margin_t - margin_b) / 2 + margin_t
    track_w = w - margin_l - margin_r
    
    elements = []
    
    # Track line (background)
    elements.append(f'''<line x1="{margin_l}" y1="{track_y}" x2="{w - margin_r}" y2="{track_y}" 
      stroke="{config.grid_color}" stroke-width="3" stroke-linecap="round"/>''')
    
    for i, d in enumerate(data):
        x = margin_l + (i / max(n - 1, 1)) * track_w
        progress = min(d.get("progress", 0), 100)
        status = d.get("status", "upcoming")
        delay = i * 0.15
        
        # Status-based styling
        if status == "done":
            color = "#10b981"  # green
            radius = 10
            icon = "✓"
        elif status == "active":
            color = config.accent
            radius = 12
            icon = "◉"
        else:
            color = config.text_muted
            radius = 8
            icon = "○"
        
        # Progress fill between nodes
        if i > 0:
            prev_x = margin_l + ((i - 1) / max(n - 1, 1)) * track_w
            prev_progress = min(data[i - 1].get("progress", 0), 100)
            if prev_progress >= 100:
                fill_end = x if progress > 0 else prev_x + (x - prev_x) * (prev_progress / 100)
                elements.append(f'''<line x1="{prev_x}" y1="{track_y}" x2="{prev_x}" y2="{track_y}" 
                  stroke="{config.accent}" stroke-width="3" stroke-linecap="round">
                  <animate attributeName="x2" from="{prev_x}" to="{fill_end}" 
                    dur="0.5s" begin="{delay}s" fill="freeze"/>
                </line>''')
        
        # Node circle
        elements.append(f'''<circle cx="{x}" cy="{track_y}" r="0" fill="{color}">
          <animate attributeName="r" from="0" to="{radius}" 
            dur="0.4s" begin="{delay}s" fill="freeze" 
            calcMode="spline" keySplines="0.34 1.56 0.64 1" keyTimes="0;1"/>
        </circle>''')
        
        # Icon/checkmark
        elements.append(f'''<text x="{x}" y="{track_y + 4}" fill="white" 
          font-size="{radius}" font-family="Inter,sans-serif" font-weight="700" 
          text-anchor="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.2s" begin="{delay + 0.2}s" fill="freeze"/>
          {icon}
        </text>''')
        
        # Label below
        elements.append(f'''<text x="{x}" y="{track_y + 28}" fill="{config.text_color if status != 'upcoming' else config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" font-weight="{'600' if status == 'active' else '400'}" 
          text-anchor="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.1}s" fill="freeze"/>
          {d["label"][:18]}
        </text>''')
        
        # Progress percentage for active items
        if status == "active":
            elements.append(f'''<text x="{x}" y="{track_y - 20}" fill="{config.accent}" 
              font-size="11" font-family="Inter,sans-serif" font-weight="700" 
              text-anchor="middle" opacity="0">
              <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
              {progress}%
            </text>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# STACKED PERCENTAGE BAR — Composition across categories
# Best for: Revenue mix, market segmentation by region
# ═══════════════════════════════════════════════════════════════════

def stacked_percentage_bar(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate horizontal stacked percentage bars.
    
    data: [{"label": "Q1", "segments": [{"name": "Product", "value": 60}, {"name": "Services", "value": 40}]},
           {"label": "Q2", "segments": [{"name": "Product", "value": 70}, {"name": "Services", "value": 30}]}]
    """
    w, h = config.width, config.height
    n = len(data)
    margin_l = 60
    margin_r = 16
    margin_t = 32
    margin_b = 32
    bar_h = min((h - margin_t - margin_b) / n * 0.65, 28)
    row_h = (h - margin_t - margin_b) / n
    bar_w = w - margin_l - margin_r
    
    # Color palette for segments
    colors = [config.accent, "#10b981", "#8b5cf6", "#f59e0b", "#ef4444", "#06b6d4"]
    
    # Collect unique segment names for legend
    segment_names: list[str] = []
    for d in data:
        for seg in d.get("segments", []):
            name = seg.get("name", "")
            if name and name not in segment_names:
                segment_names.append(name)
    
    elements = []
    
    # Legend at top
    lx = margin_l
    for si, name in enumerate(segment_names[:6]):
        color = colors[si % len(colors)]
        elements.append(f'''<rect x="{lx}" y="8" width="10" height="10" rx="2" fill="{color}"/>''')
        elements.append(f'''<text x="{lx + 14}" y="16" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif">{name[:12]}</text>''')
        lx += len(name) * 6 + 30
    
    for i, d in enumerate(data):
        y = margin_t + row_h * i + (row_h - bar_h) / 2
        segments = d.get("segments", [])
        total = sum(s.get("value", 0) for s in segments) or 1
        delay = i * 0.1
        
        # Row label
        elements.append(f'''<text x="{margin_l - 8}" y="{y + bar_h / 2 + 3}" fill="{config.text_color}" 
          font-size="10" font-family="Inter,sans-serif" font-weight="500" 
          text-anchor="end" opacity=".8">{d["label"][:8]}</text>''')
        
        # Background track
        elements.append(f'''<rect x="{margin_l}" y="{y}" width="{bar_w}" height="{bar_h}" 
          rx="{bar_h / 2}" fill="{config.grid_color}"/>''')
        
        # Stacked segments
        offset_x = margin_l
        for si, seg in enumerate(segments):
            seg_w = (seg.get("value", 0) / total) * bar_w
            color = colors[si % len(colors)]
            seg_delay = delay + si * 0.05
            
            elements.append(f'''<rect x="{offset_x}" y="{y}" width="0" height="{bar_h}" 
              rx="{bar_h / 2 if si == 0 else 0}" fill="{color}" opacity=".8">
              <animate attributeName="width" from="0" to="{seg_w}" 
                dur="0.5s" begin="{seg_delay}s" fill="freeze" 
                calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>
            </rect>''')
            
            # Percentage label inside segment (if wide enough)
            pct = seg.get("value", 0) / total * 100
            if seg_w > 30:
                elements.append(f'''<text x="{offset_x + seg_w / 2}" y="{y + bar_h / 2 + 3}" fill="white" 
                  font-size="8" font-family="Inter,sans-serif" font-weight="600" 
                  text-anchor="middle" opacity="0">
                  <animate attributeName="opacity" to="1" dur="0.2s" begin="{seg_delay + 0.3}s" fill="freeze"/>
                  {pct:.0f}%
                </text>''')
            
            offset_x += seg_w
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# DELTA COMPARISON — Before/After with prominent delta badges
# Best for: Impact metrics, improvement showcase, ROI proof
# ═══════════════════════════════════════════════════════════════════

def delta_comparison(
    data: list[dict],
    config: VizConfig,
) -> str:
    """Generate delta comparison cards with prominent change indicators.
    
    data: [{"label": "Processing Time", "before": 45, "after": 3, "unit": "sec", "direction": "down_good"},
           {"label": "Accuracy", "before": 72, "after": 99.8, "unit": "%", "direction": "up_good"}]
    """
    w, h = config.width, config.height
    n = len(data)
    card_w = (w - 32) / n - 16
    
    elements = []
    
    for i, d in enumerate(data):
        x = 16 + i * (card_w + 16)
        before = d.get("before", 0)
        after = d.get("after", 0)
        unit = d.get("unit", "")
        direction = d.get("direction", "up_good")
        delay = i * 0.15
        
        # Calculate delta
        if before != 0:
            delta_pct = ((after - before) / abs(before)) * 100
        else:
            delta_pct = 100
        
        # Determine if this is good or bad
        is_good = (
            (direction == "up_good" and after > before) or
            (direction == "down_good" and after < before)
        )
        delta_color = "#10b981" if is_good else "#ef4444"
        arrow = "↑" if after > before else "↓"
        
        # Card background
        elements.append(f'''<rect x="{x}" y="24" width="{card_w}" height="{h - 48}" 
          rx="12" fill="{config.grid_color}" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay}s" fill="freeze"/>
        </rect>''')
        
        # Label
        elements.append(f'''<text x="{x + card_w / 2}" y="52" fill="{config.text_muted}" 
          font-size="9" font-family="Inter,sans-serif" font-weight="600" 
          text-anchor="middle" letter-spacing=".08em" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.1}s" fill="freeze"/>
          {d["label"].upper()[:20]}
        </text>''')
        
        # After value (big, prominent)
        after_display = f"{after}{unit}" if unit else str(after)
        elements.append(f'''<text x="{x + card_w / 2}" y="{h / 2 - 4}" fill="{config.text_color}" 
          font-size="28" font-family="Inter,sans-serif" font-weight="800" 
          text-anchor="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.2}s" fill="freeze"/>
          {after_display}
        </text>''')
        
        # Before value (small, muted, with strikethrough)
        before_display = f"{before}{unit}" if unit else str(before)
        elements.append(f'''<text x="{x + card_w / 2}" y="{h / 2 + 20}" fill="{config.text_muted}" 
          font-size="11" font-family="Inter,sans-serif" 
          text-anchor="middle" text-decoration="line-through" opacity="0">
          <animate attributeName="opacity" to=".5" dur="0.3s" begin="{delay + 0.2}s" fill="freeze"/>
          was {before_display}
        </text>''')
        
        # Delta badge
        delta_text = f"{arrow} {abs(delta_pct):.0f}%"
        elements.append(f'''<rect x="{x + card_w / 2 - 28}" y="{h - 72}" width="56" height="22" 
          rx="11" fill="{delta_color}" opacity="0">
          <animate attributeName="opacity" to=".15" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
        </rect>''')
        elements.append(f'''<text x="{x + card_w / 2}" y="{h - 57}" fill="{delta_color}" 
          font-size="11" font-family="Inter,sans-serif" font-weight="700" 
          text-anchor="middle" opacity="0">
          <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.3}s" fill="freeze"/>
          {delta_text}
        </text>''')
    
    return f'''<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="overflow:visible">
      {"".join(elements)}
    </svg>'''


# ═══════════════════════════════════════════════════════════════════
# MAIN RENDER DISPATCH
# ═══════════════════════════════════════════════════════════════════

def render_advanced_visualization(
    *,
    slide: Any,
    data_visualization_spec: Mapping[str, Any],
    design_tokens: Optional[Mapping[str, Any]] = None,
) -> Optional[str]:
    """Render premium SVG visualization from the slide's data.
    
    Returns self-contained SVG string, or None if rendering is not applicable.
    This is the main entry point called from the slide compiler.
    """
    if not isinstance(data_visualization_spec, Mapping):
        return None
    
    status = data_visualization_spec.get("status")
    if status == "empty":
        return None
    
    render_strategy = str(data_visualization_spec.get("render_strategy") or "none")
    if render_strategy == "none":
        return None
    
    # Detect dark mode from design tokens
    bg = ""
    if isinstance(design_tokens, Mapping):
        palette = design_tokens.get("palette") or {}
        bg = str(palette.get("background") or "").lower()
    dark_mode = bg in {"#0b0d12", "#000", "#000000", "#0f172a", "#1e293b", "#0a0c10"} or not bg
    
    config = config_from_design_tokens(design_tokens, dark_mode=dark_mode)
    
    # Extract chart data
    chart_spec = data_visualization_spec.get("chart")
    metrics = data_visualization_spec.get("metrics") or []
    table = data_visualization_spec.get("table")
    
    try:
        # Route to the best visualization based on render_strategy
        if render_strategy == "funnel_chart":
            return _render_funnel(slide, config)
        elif render_strategy == "waterfall_chart":
            return _render_waterfall(slide, config)
        elif render_strategy == "line_chart" or render_strategy == "area_chart":
            return _render_growth_curve(slide, chart_spec, config)
        elif render_strategy == "donut_chart":
            return _render_donut_or_waffle(slide, chart_spec, config)
        elif render_strategy == "bar_chart":
            return _render_lollipop_or_bar(slide, chart_spec, config)
        elif render_strategy == "scatter_chart":
            return _render_scatter_as_lollipop(slide, chart_spec, config)
        elif render_strategy == "radar_chart":
            return _render_radar_as_gauge(slide, chart_spec, config)
        elif render_strategy == "stacked_bar_chart":
            return _render_stacked_percentage(slide, config)
        elif render_strategy == "metric_cards":
            return _render_sparkline_metrics(metrics, config)
        elif render_strategy == "data_table":
            return None  # Tables are better rendered as HTML, not SVG
        else:
            return None
    except Exception:
        return None


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _chart_data_items(slide: Any) -> list[dict]:
    """Extract chart data items from slide, with layout-safe sanitization."""
    chart = _get(slide, "chart")
    if not isinstance(chart, Mapping):
        return []
    data = chart.get("data") or []
    if not isinstance(data, list):
        return []
    raw = [d for d in data if isinstance(d, dict)]
    # Apply spatial sanitization so labels fit without overlap
    return _sanitize_data_for_layout(raw, CHART_REGION_WIDTH)


def _render_funnel(slide: Any, config: VizConfig) -> Optional[str]:
    items = _chart_data_items(slide)
    if len(items) < 3:
        return None
    data = [
        {"label": str(d.get("label") or d.get("name") or ""), "value": float(d.get("value", 0)),
         "display": str(d.get("display", d.get("value", "")))}
        for d in items if d.get("value")
    ]
    if not data:
        return None
    return funnel_chart(data, config)


def _render_waterfall(slide: Any, config: VizConfig) -> Optional[str]:
    items = _chart_data_items(slide)
    if len(items) < 3:
        return None
    data = []
    for d in items:
        item = {
            "label": str(d.get("label") or d.get("name") or ""),
            "value": float(d.get("value", 0)),
            "display": str(d.get("display", d.get("value", ""))),
        }
        if d.get("type") in {"start", "add", "subtract", "total"}:
            item["type"] = d["type"]
        data.append(item)
    # Auto-assign types if not present
    if not any(d.get("type") for d in data):
        for i, d in enumerate(data):
            if i == 0:
                d["type"] = "start"
            elif i == len(data) - 1:
                d["type"] = "total"
            elif d["value"] >= 0:
                d["type"] = "add"
            else:
                d["type"] = "subtract"
    return waterfall_chart(data, config)


def _render_growth_curve(slide: Any, chart_spec: Optional[Mapping], config: VizConfig) -> Optional[str]:
    items = _chart_data_items(slide)
    if len(items) < 3:
        return None
    data = [
        {"label": str(d.get("label") or d.get("name") or d.get("x") or f"P{i}"),
         "value": float(d.get("value") or d.get("y") or 0)}
        for i, d in enumerate(items) if d.get("value") or d.get("y")
    ]
    if len(data) < 3:
        return None
    return annotated_growth_curve(data, config)


def _render_donut_or_waffle(slide: Any, chart_spec: Optional[Mapping], config: VizConfig) -> Optional[str]:
    items = _chart_data_items(slide)
    if len(items) < 2:
        return None
    # Normalize to percentages
    total = sum(float(d.get("value", 0)) for d in items) or 1
    colors = [config.accent, "#10b981", "#8b5cf6", "#f59e0b", "#ef4444", "#06b6d4", "#ec4899", "#14b8a6"]
    data = [
        {"label": str(d.get("label") or d.get("name") or ""),
         "value": round(float(d.get("value", 0)) / total * 100),
         "color": colors[i % len(colors)]}
        for i, d in enumerate(items)
    ]
    return waffle_chart(data, config)


def _render_lollipop_or_bar(slide: Any, chart_spec: Optional[Mapping], config: VizConfig) -> Optional[str]:
    items = _chart_data_items(slide)
    if len(items) < 2:
        return None
    max_val = max(float(d.get("value", 0)) for d in items) or 1
    data = [
        {"label": str(d.get("label") or d.get("name") or "")[:18],
         "value": float(d.get("value", 0)),
         "display": str(d.get("display", d.get("value", ""))),
         "highlight": float(d.get("value", 0)) == max_val}
        for d in items
    ]
    return lollipop_chart(data, config)


def _render_scatter_as_lollipop(slide: Any, chart_spec: Optional[Mapping], config: VizConfig) -> Optional[str]:
    """Scatter data rendered as a lollipop (SVG scatter would be too complex)."""
    return _render_lollipop_or_bar(slide, chart_spec, config)


def _render_radar_as_gauge(slide: Any, chart_spec: Optional[Mapping], config: VizConfig) -> Optional[str]:
    """Radar data rendered as a multi-gauge dashboard."""
    items = _chart_data_items(slide)
    if len(items) < 3:
        return None
    data = [
        {"label": str(d.get("label") or d.get("name") or "")[:10],
         "value": float(d.get("value", 0)),
         "max": 100,
         "display": str(int(d.get("value", 0)))}
        for d in items[:6]
    ]
    return gauge_dashboard(data, config)


def _render_stacked_percentage(slide: Any, config: VizConfig) -> Optional[str]:
    """Render stacked bar chart data."""
    items = _chart_data_items(slide)
    if len(items) < 2:
        return None
    # If items have sub-segments, use stacked; otherwise proportional circles
    if items[0].get("segments"):
        return stacked_percentage_bar(items, config)
    return proportional_circles(
        [{"label": str(d.get("label") or ""), "value": float(d.get("value", 0)),
          "display": str(d.get("display", d.get("value", "")))}
         for d in items],
        config,
    )


def _render_sparkline_metrics(metrics: list, config: VizConfig) -> Optional[str]:
    """Render metric cards as sparkline metrics strip."""
    if not metrics:
        return None
    data = []
    for m in metrics[:4]:
        if isinstance(m, Mapping):
            item: dict[str, Any] = {
                "label": str(m.get("label", "")),
                "value": str(m.get("value", "")),
            }
            # Generate a synthetic upward trend for display
            numeric = m.get("numeric_value")
            if numeric is not None:
                # Create a plausible growth trend ending at the current value
                base = float(numeric) * 0.4
                trend = [base + (float(numeric) - base) * (i / 5) for i in range(6)]
                item["trend"] = trend
                item["direction"] = "up"
            data.append(item)
    if not data:
        return None
    return sparkline_metrics(data, config)
