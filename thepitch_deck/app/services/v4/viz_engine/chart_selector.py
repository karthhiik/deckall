"""Rule-based chart selection for V4 structured data.

Selects the optimal chart type based on slide intent, data shape, and
content keywords. Expanded to support all 10 chart types:
  bar, stacked_bar, line, area, pie, donut, funnel, waterfall, scatter, radar
"""

from __future__ import annotations


CHART_SELECTION_RULES: dict[str, str] = {
    "growth_over_time": "line",
    "volume_over_time": "area",
    "category_comparison": "bar",
    "market_share": "stacked_bar",
    "composition": "pie",
    "distribution": "donut",
    "unit_economics": "waterfall",
    "revenue_bridge": "waterfall",
    "cost_breakdown": "waterfall",
    "conversion_funnel": "funnel",
    "pipeline": "funnel",
    "correlation": "scatter",
    "positioning": "scatter",
    "multi_score": "radar",
    "customer_journey": "funnel",
}


def select_chart_type(
    intent: str,
    labels: list[str] | None = None,
    values: list[float] | None = None,
    datasets_count: int = 1,
) -> str:
    """Select the best chart type for the given intent and data shape.

    Args:
        intent: Slide intent or chart topic description.
        labels: Category/axis labels (if available).
        values: First dataset values (if available).
        datasets_count: Number of data series.

    Returns:
        Chart type string (bar, line, pie, funnel, waterfall, scatter, radar, etc.)
    """
    text = (intent or "").lower()
    labels = labels or []
    values = values or []

    # Funnel patterns (conversion, pipeline, stages)
    if any(word in text for word in ("funnel", "conversion", "pipeline", "activation", "stages", "drop-off", "dropoff")):
        return CHART_SELECTION_RULES["conversion_funnel"]

    # Waterfall patterns (bridge, breakdown, buildup)
    if any(word in text for word in ("waterfall", "bridge", "buildup", "build-up", "breakdown", "walk")):
        return CHART_SELECTION_RULES["unit_economics"]

    # Revenue/cost bridge specifically
    if ("revenue" in text or "cost" in text or "arr" in text) and ("how" in text or "from" in text or "to" in text):
        return CHART_SELECTION_RULES["revenue_bridge"]

    # Scatter patterns (correlation, positioning, vs)
    if any(word in text for word in ("scatter", "correlation", "positioning", "quadrant", "bubble", "plot")):
        return CHART_SELECTION_RULES["correlation"]

    # Radar patterns (multi-dimensional scoring)
    if any(word in text for word in ("radar", "spider", "dimension", "score across", "multi-criteria", "capability")):
        return CHART_SELECTION_RULES["multi_score"]

    # Growth/time patterns
    if any(word in text for word in ("growth", "traction", "trend", "over time", "forecast", "trajectory", "mrr", "arr")):
        # Area if showing volume/cumulative, line otherwise
        if any(word in text for word in ("cumulative", "total", "volume", "stack")):
            return CHART_SELECTION_RULES["volume_over_time"]
        return CHART_SELECTION_RULES["growth_over_time"]

    # Composition patterns
    if any(word in text for word in ("share", "composition", "mix", "split", "allocation", "percent")):
        if datasets_count > 1:
            return CHART_SELECTION_RULES["market_share"]  # stacked_bar for multi-series
        return CHART_SELECTION_RULES["composition"]

    # Distribution patterns
    if any(word in text for word in ("distribution", "breakdown", "segment")):
        return CHART_SELECTION_RULES["distribution"]

    # Unit economics / cost patterns
    if any(word in text for word in ("unit", "economics", "margin", "cac", "ltv", "payback")):
        return CHART_SELECTION_RULES["unit_economics"]

    # Default by data shape
    if values and _is_decreasing(values):
        return CHART_SELECTION_RULES["conversion_funnel"]

    if len(labels) >= 2:
        return CHART_SELECTION_RULES["category_comparison"]

    return "bar"


def _is_decreasing(values: list[float]) -> bool:
    """Check if values are monotonically decreasing (funnel shape)."""
    if len(values) < 3:
        return False
    for i in range(1, len(values)):
        if values[i] > values[i - 1]:
            return False
    return True
