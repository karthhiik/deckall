"""Dynamic data-to-visualization compiler for V4 slides.

M4 of the slide architecture turns grounded slide data into a strict
visual-communication contract. This module is deliberately deterministic:
it classifies and reshapes data that already exists on the slide, but never
creates new numbers, labels, sources, competitors, dates, or categories.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Literal, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DATA_VISUALIZATION_SCHEMA_VERSION = 1
DATA_VISUALIZATION_KIND = "barise.v4.data_visualization_spec"
DATA_VISUALIZATION_PROTOCOL = "barise.visualization.v1"

DataShape = Literal[
    "none",
    "temporal",
    "categorical",
    "part_to_whole",
    "single_metric",
    "tabular",
    "timeline",
    "diagram",
]
CommunicationIntent = Literal[
    "none",
    "trend",
    "part_to_whole",
    "proof",
    "comparison",
    "table",
    "timeline",
    "diagram",
]
RenderStrategy = Literal[
    "none",
    "line_chart",
    "area_chart",
    "bar_chart",
    "stacked_bar_chart",
    "donut_chart",
    "funnel_chart",
    "waterfall_chart",
    "scatter_chart",
    "radar_chart",
    "metric_cards",
    "data_table",
    "timeline",
    "diagram",
]
VisualizationStatus = Literal["ready", "degraded", "empty"]


class StrictVizModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


class DataPoint(StrictVizModel):
    label: str = Field(min_length=1, max_length=120)
    value: float
    raw_value: str | int | float | None = Field(default=None)

    @field_validator("value")
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(float(value)):
            raise ValueError("data point value must be finite")
        return float(value)


class VisualAnnotation(StrictVizModel):
    target_label: str = Field(min_length=1, max_length=120)
    target_index: int = Field(ge=0, le=256)
    label: str = Field(min_length=1, max_length=180)
    reason: str = Field(min_length=1, max_length=120)


class ChartSpec(StrictVizModel):
    type: Literal["line", "area", "bar", "donut"]
    title: str | None = Field(default=None, max_length=180)
    data: list[DataPoint] = Field(min_length=3, max_length=64)
    x_key: Literal["label"] = "label"
    value_key: Literal["value"] = "value"
    unit: str | None = Field(default=None, max_length=48)
    source: str | None = Field(default=None, max_length=512)
    highlight_index: int | None = Field(default=None, ge=0, le=256)
    highlight_label: str | None = Field(default=None, max_length=120)
    annotations: list[VisualAnnotation] = Field(default_factory=list, max_length=6)


class MetricCardSpec(StrictVizModel):
    value: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=160)
    numeric_value: float | None = None
    caption: str | None = Field(default=None, max_length=240)
    source: str | None = Field(default=None, max_length=512)
    emphasis: Literal["giant", "standard"] = "standard"

    @field_validator("numeric_value")
    @classmethod
    def _finite_optional(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(float(value)):
            raise ValueError("metric numeric_value must be finite")
        return float(value) if value is not None else None


class TableSpec(StrictVizModel):
    headers: list[str] = Field(min_length=1, max_length=12)
    rows: list[list[str]] = Field(min_length=1, max_length=32)
    highlight_column: int | None = Field(default=None, ge=0, le=11)

    @model_validator(mode="after")
    def _row_widths_match(self) -> "TableSpec":
        header_count = len(self.headers)
        for row in self.rows:
            if len(row) != header_count:
                raise ValueError("table row width must match headers")
        if self.highlight_column is not None and self.highlight_column >= header_count:
            raise ValueError("highlight_column must reference an existing header")
        return self


class DataIntegrity(StrictVizModel):
    source_fields: list[str] = Field(default_factory=list, max_length=16)
    row_count: int = Field(default=0, ge=0, le=256)
    numeric_count: int = Field(default=0, ge=0, le=256)
    has_source: bool = False
    sparse_input: bool = False
    degradation_applied: bool = False
    no_generated_values: bool = True
    output_value_count: int = Field(default=0, ge=0, le=256)


class DataVisualizationSpec(StrictVizModel):
    schema_version: int = Field(default=DATA_VISUALIZATION_SCHEMA_VERSION, ge=1)
    kind: Literal["barise.v4.data_visualization_spec"] = DATA_VISUALIZATION_KIND
    protocol: Literal["barise.visualization.v1"] = DATA_VISUALIZATION_PROTOCOL
    source: Literal["grounded_slide_visual_fields"] = "grounded_slide_visual_fields"
    slide_index: int = Field(ge=0)
    intent: str = Field(default="", max_length=120)
    headline: str = Field(default="", max_length=240)
    data_shape: DataShape = "none"
    communication_intent: CommunicationIntent = "none"
    render_strategy: RenderStrategy = "none"
    status: VisualizationStatus = "empty"
    degradation_reason: str | None = Field(default=None, max_length=180)
    chart: ChartSpec | None = None
    metrics: list[MetricCardSpec] = Field(default_factory=list, max_length=8)
    table: TableSpec | None = None
    integrity: DataIntegrity
    qa: dict[str, bool | int | str] = Field(default_factory=dict)
    css_variables: dict[str, str] = Field(default_factory=dict)
    fingerprint: str = Field(default="", max_length=40)


def build_data_visualization_spec(
    *,
    slide: Any,
    props: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile grounded slide data into a strict visualization spec."""

    props = props if isinstance(props, Mapping) else {}
    slide_index = _int(_get(slide, "index"), 0)
    intent = _text(_get(slide, "intent") or props.get("intent"))
    headline = _text(_get(slide, "headline") or props.get("headline"))
    citations = _list(_get(slide, "citations"))

    chart = _chart_mapping(slide, props)
    chart_points = _chart_points(chart)
    table = _table_spec(slide, props)
    metric_cards = _metric_cards(slide, props, citations=citations)

    source_fields: list[str] = []
    if chart:
        source_fields.append("chart")
    if table:
        source_fields.append("table")
    if metric_cards:
        source_fields.append("stat_blocks")

    if chart and chart_points:
        return _from_chart(
            slide_index=slide_index,
            intent=intent,
            headline=headline,
            chart=chart,
            points=chart_points,
            metric_cards=metric_cards,
            citations=citations,
        ).to_dict()

    if table:
        return _finalize(DataVisualizationSpec(
            slide_index=slide_index,
            intent=intent,
            headline=headline,
            data_shape="tabular",
            communication_intent="table",
            render_strategy="data_table",
            status="ready",
            table=table,
            integrity=DataIntegrity(
                source_fields=["table"],
                row_count=len(table.rows),
                numeric_count=_numeric_cells(table.rows),
                has_source=bool(citations),
                sparse_input=False,
                degradation_applied=False,
                output_value_count=len(table.rows),
            ),
            qa={
                "data_visualization_compiled": True,
                "data_integrity_checked": True,
                "no_empty_visual": True,
                "generated_without_new_facts": True,
                "table_rows_match_headers": True,
            },
            css_variables=_css_variables("tabular", "data_table", len(table.rows)),
        )).to_dict()

    if metric_cards:
        return _finalize(DataVisualizationSpec(
            slide_index=slide_index,
            intent=intent,
            headline=headline,
            data_shape="single_metric" if len(metric_cards) == 1 else "categorical",
            communication_intent="proof",
            render_strategy="metric_cards",
            status="ready",
            metrics=metric_cards,
            integrity=DataIntegrity(
                source_fields=["stat_blocks"],
                row_count=len(metric_cards),
                numeric_count=sum(1 for metric in metric_cards if metric.numeric_value is not None),
                has_source=bool(citations or any(metric.source for metric in metric_cards)),
                sparse_input=len(metric_cards) < 2,
                degradation_applied=False,
                output_value_count=len(metric_cards),
            ),
            qa={
                "data_visualization_compiled": True,
                "data_integrity_checked": True,
                "no_empty_visual": True,
                "generated_without_new_facts": True,
                "metric_card_count": len(metric_cards),
            },
            css_variables=_css_variables("single_metric", "metric_cards", len(metric_cards)),
        )).to_dict()

    return _finalize(DataVisualizationSpec(
        slide_index=slide_index,
        intent=intent,
        headline=headline,
        integrity=DataIntegrity(
            source_fields=source_fields,
            row_count=0,
            numeric_count=0,
            has_source=bool(citations),
            sparse_input=True,
            degradation_applied=False,
            output_value_count=0,
        ),
        qa={
            "data_visualization_compiled": True,
            "data_integrity_checked": True,
            "no_empty_visual": False,
            "generated_without_new_facts": True,
        },
        css_variables=_css_variables("none", "none", 0),
    )).to_dict()


def should_degrade_chart_to_metric_cards(spec: Mapping[str, Any] | None) -> bool:
    if not isinstance(spec, Mapping):
        return False
    return (
        spec.get("status") == "degraded"
        and spec.get("render_strategy") == "metric_cards"
        and isinstance(spec.get("metrics"), list)
        and bool(spec.get("metrics"))
    )


def metric_props_from_data_visualization(
    *,
    slide: Any,
    data_visualization: Mapping[str, Any],
) -> dict[str, Any]:
    """Build StatHero-compatible props from a degraded chart spec."""

    metrics = data_visualization.get("metrics") if isinstance(data_visualization, Mapping) else []
    stats = []
    for metric in metrics if isinstance(metrics, list) else []:
        if not isinstance(metric, Mapping):
            continue
        value = _text(metric.get("value"))
        label = _text(metric.get("label"))
        if value and label:
            item: dict[str, Any] = {"value": value, "label": label}
            caption = _text(metric.get("caption"))
            if caption:
                item["caption"] = caption
            stats.append(item)
    props: dict[str, Any] = {
        "headline": _text(_get(slide, "headline")),
        "stats": stats[:4],
        "dataVisualization": dict(data_visualization),
        "data_visualization": dict(data_visualization),
    }
    subheadline = _text(_get(slide, "subheadline"))
    if subheadline:
        props["subheadline"] = subheadline
    return props


def attach_data_visualization_to_render_qa(
    render_qa_plan: Mapping[str, Any],
    data_visualization: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Annotate render-QA snapshots with M4 checks."""

    out = json.loads(json.dumps(render_qa_plan, ensure_ascii=False))
    if not isinstance(data_visualization, Mapping):
        return out
    fingerprint = _text(data_visualization.get("fingerprint"))
    checks_to_add = ["data_visualization_compiled", "data_integrity_checked"]
    if data_visualization.get("status") != "empty":
        checks_to_add.append("data_visual_not_empty")
    for snapshot in out.get("snapshots") or []:
        if not isinstance(snapshot, dict):
            continue
        checks = list(snapshot.get("checks") or [])
        for check in checks_to_add:
            if check not in checks:
                checks.append(check)
        snapshot["checks"] = checks
    out["data_visualization_fingerprint"] = fingerprint or None
    out["data_visualization_status"] = data_visualization.get("status")
    out["data_visualization_strategy"] = data_visualization.get("render_strategy")
    return out


def _from_chart(
    *,
    slide_index: int,
    intent: str,
    headline: str,
    chart: Mapping[str, Any],
    points: list[DataPoint],
    metric_cards: list[MetricCardSpec],
    citations: Sequence[Any],
) -> DataVisualizationSpec:
    chart_type_hint = _text(chart.get("type")).lower()
    communication_intent = _communication_intent(
        headline=headline,
        intent=intent,
        chart_type=chart_type_hint,
    )
    shape = _data_shape(
        labels=[point.label for point in points],
        headline=headline,
        chart_type=chart_type_hint,
        intent=communication_intent,
    )
    unit = _text(chart.get("unit")) or None
    source = _text(chart.get("source")) or None
    has_source = bool(source or citations)

    if len(points) < 3:
        metrics = metric_cards or _metrics_from_points(points=points, unit=unit, source=source)
        return _finalize(DataVisualizationSpec(
            slide_index=slide_index,
            intent=intent,
            headline=headline,
            data_shape="single_metric" if len(points) == 1 else "categorical",
            communication_intent="proof",
            render_strategy="metric_cards",
            status="degraded",
            degradation_reason="chart_requires_at_least_3_numeric_values",
            metrics=metrics,
            integrity=DataIntegrity(
                source_fields=["chart"],
                row_count=len(points),
                numeric_count=len(points),
                has_source=has_source,
                sparse_input=True,
                degradation_applied=True,
                output_value_count=len(metrics),
            ),
            qa={
                "data_visualization_compiled": True,
                "data_integrity_checked": True,
                "chart_data_sufficient": False,
                "degraded_to_metric_cards": True,
                "no_empty_visual": bool(metrics),
                "generated_without_new_facts": True,
            },
            css_variables=_css_variables("categorical", "metric_cards", len(metrics)),
        ))

    render_strategy = _render_strategy(
        data_shape=shape,
        communication_intent=communication_intent,
        chart_type=chart_type_hint,
    )
    visual_chart_type: Literal["line", "area", "bar", "donut"]
    if render_strategy == "area_chart":
        visual_chart_type = "area"
    elif render_strategy == "line_chart":
        visual_chart_type = "line"
    elif render_strategy == "donut_chart":
        visual_chart_type = "donut"
    elif render_strategy in {"funnel_chart", "waterfall_chart", "stacked_bar_chart", "scatter_chart", "radar_chart"}:
        visual_chart_type = "bar"  # ChartSpec uses bar as base; frontend uses render_strategy for actual type
    else:
        visual_chart_type = "bar"
    highlight_index, reason = _highlight_index(points=points, headline=headline, intent=communication_intent)
    annotations = []
    if highlight_index is not None:
        point = points[highlight_index]
        annotations.append(VisualAnnotation(
            target_label=point.label,
            target_index=highlight_index,
            label=_annotation_label(point=point, unit=unit),
            reason=reason,
        ))

    return _finalize(DataVisualizationSpec(
        slide_index=slide_index,
        intent=intent,
        headline=headline,
        data_shape=shape,
        communication_intent=communication_intent,
        render_strategy=render_strategy,
        status="ready",
        chart=ChartSpec(
            type=visual_chart_type,
            title=_text(chart.get("title")) or None,
            data=points,
            unit=unit,
            source=source,
            highlight_index=highlight_index,
            highlight_label=points[highlight_index].label if highlight_index is not None else None,
            annotations=annotations,
        ),
        integrity=DataIntegrity(
            source_fields=["chart"],
            row_count=len(points),
            numeric_count=len(points),
            has_source=has_source,
            sparse_input=False,
            degradation_applied=False,
            output_value_count=len(points),
        ),
        qa={
            "data_visualization_compiled": True,
            "data_integrity_checked": True,
            "chart_data_sufficient": True,
            "takeaway_annotation": bool(annotations),
            "no_empty_visual": True,
            "generated_without_new_facts": True,
        },
        css_variables=_css_variables(shape, render_strategy, len(points)),
    ))


def _finalize(spec: DataVisualizationSpec) -> DataVisualizationSpec:
    data = spec.to_dict()
    data.pop("fingerprint", None)
    data["fingerprint"] = hashlib.sha1(
        json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:12]
    return DataVisualizationSpec.model_validate(data)


def _chart_mapping(slide: Any, props: Mapping[str, Any]) -> Mapping[str, Any] | None:
    chart = _get(slide, "chart")
    if isinstance(chart, Mapping):
        return chart
    prop_chart = props.get("chart") or props.get("chart_data")
    if isinstance(prop_chart, Mapping):
        return prop_chart
    if isinstance(props.get("data"), list):
        return {
            "type": props.get("type"),
            "title": props.get("title") or props.get("headline"),
            "data": props.get("data"),
            "unit": props.get("unit"),
            "source": props.get("source"),
        }
    return None


def _chart_points(chart: Mapping[str, Any] | None) -> list[DataPoint]:
    if not isinstance(chart, Mapping):
        return []
    points: list[DataPoint] = []
    for item in _list(chart.get("data") or chart.get("series")):
        raw_label: Any = None
        raw_value: Any = None
        if isinstance(item, Mapping):
            raw_label = (
                item.get("label")
                or item.get("name")
                or item.get("x")
                or item.get("date")
                or item.get("period")
                or item.get("category")
            )
            raw_value = (
                item.get("value")
                if item.get("value") is not None
                else item.get("y")
                if item.get("y") is not None
                else item.get("amount")
                if item.get("amount") is not None
                else item.get("score")
            )
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            raw_label, raw_value = item[0], item[1]
        label = _text(raw_label)
        value = _float(raw_value)
        if not label or value is None:
            continue
        points.append(DataPoint(label=label, value=value, raw_value=raw_value))
    return points[:64]


def _metric_cards(
    slide: Any,
    props: Mapping[str, Any],
    *,
    citations: Sequence[Any],
) -> list[MetricCardSpec]:
    raw_blocks = _list(_get(slide, "stat_blocks")) or _list(props.get("stats"))
    cards: list[MetricCardSpec] = []
    for index, raw in enumerate(raw_blocks[:8]):
        if not isinstance(raw, Mapping):
            continue
        pairs = [
            (
                raw.get("value") or raw.get("number") or raw.get("stat") or raw.get("primary_stat"),
                raw.get("label") or raw.get("caption") or raw.get("primary_label"),
                raw.get("caption"),
            ),
            (raw.get("secondary_stat"), raw.get("secondary_label"), None),
        ]
        for pair_index, (value, label, caption) in enumerate(pairs):
            value_text = _text(value)
            label_text = _text(label)
            if not value_text or not label_text:
                continue
            cards.append(MetricCardSpec(
                value=value_text,
                label=label_text,
                numeric_value=_float(value),
                caption=_text(caption) or None,
                source=_source_from_metric(raw, citations),
                emphasis="giant" if index == 0 and pair_index == 0 else "standard",
            ))
            if len(cards) >= 8:
                return cards
    return cards


def _metrics_from_points(
    *,
    points: Sequence[DataPoint],
    unit: str | None,
    source: str | None,
) -> list[MetricCardSpec]:
    cards: list[MetricCardSpec] = []
    for index, point in enumerate(points[:4]):
        cards.append(MetricCardSpec(
            value=_format_number(point.value, unit=unit),
            label=point.label,
            numeric_value=point.value,
            source=source,
            emphasis="giant" if index == 0 else "standard",
        ))
    return cards


def _table_spec(slide: Any, props: Mapping[str, Any]) -> TableSpec | None:
    raw = _get(slide, "table")
    if not isinstance(raw, Mapping):
        prop_table = props.get("table") or props.get("table_data")
        raw = prop_table if isinstance(prop_table, Mapping) else props
    if not isinstance(raw, Mapping):
        return None
    headers = [_text(item) for item in _list(raw.get("headers")) if _text(item)]
    rows: list[list[str]] = []
    for raw_row in _list(raw.get("rows")):
        if not isinstance(raw_row, (list, tuple)):
            continue
        row = [_text(cell) for cell in raw_row[: len(headers)]]
        if headers and len(row) == len(headers) and any(row):
            rows.append(row)
    if not headers or not rows:
        return None
    highlight = raw.get("highlightColumn") if raw.get("highlightColumn") is not None else raw.get("highlight_column")
    highlight_column = _int(highlight, -1)
    if highlight_column < 0 or highlight_column >= len(headers):
        highlight_column = None  # type: ignore[assignment]
    return TableSpec(headers=headers, rows=rows[:32], highlight_column=highlight_column)


def _communication_intent(*, headline: str, intent: str, chart_type: str) -> CommunicationIntent:
    text = f"{headline} {intent} {chart_type}".lower()
    if any(token in text for token in ("funnel", "conversion", "pipeline", "activation", "stages")):
        return "comparison"
    if any(token in text for token in ("waterfall", "bridge", "breakdown", "buildup")):
        return "comparison"
    if any(token in text for token in ("scatter", "correlation", "positioning", "quadrant")):
        return "comparison"
    if any(token in text for token in ("radar", "spider", "dimension", "multi-criteria")):
        return "comparison"
    if any(token in text for token in ("share", "mix", "split", "composition", "percent of", "% of")):
        return "part_to_whole"
    if any(token in text for token in ("grow", "grew", "growth", "trend", "trajectory", "q1", "q2", "q3", "q4", "month", "year", "yoy", "mrr", "arr", "revenue")):
        return "trend"
    if any(token in text for token in ("compare", "versus", "vs", "better", "less than", "more than")):
        return "comparison"
    return "proof"


def _data_shape(
    *,
    labels: Sequence[str],
    headline: str,
    chart_type: str,
    intent: CommunicationIntent,
) -> DataShape:
    if intent == "part_to_whole" or chart_type in {"pie", "donut"}:
        return "part_to_whole"
    if chart_type in {"line", "area"} or any(_looks_temporal(label) for label in labels) or _looks_temporal(headline):
        return "temporal"
    return "categorical"


def _render_strategy(
    *,
    data_shape: DataShape,
    communication_intent: CommunicationIntent,
    chart_type: str,
) -> RenderStrategy:
    if chart_type in {"funnel"}:
        return "funnel_chart"
    if chart_type in {"waterfall"}:
        return "waterfall_chart"
    if chart_type in {"scatter"}:
        return "scatter_chart"
    if chart_type in {"radar", "spider"}:
        return "radar_chart"
    if chart_type in {"stacked_bar"}:
        return "stacked_bar_chart"
    if communication_intent == "part_to_whole" or data_shape == "part_to_whole":
        return "donut_chart"
    if communication_intent == "trend" or data_shape == "temporal":
        return "area_chart" if chart_type == "area" else "line_chart"
    return "bar_chart"


def _highlight_index(
    *,
    points: Sequence[DataPoint],
    headline: str,
    intent: CommunicationIntent,
) -> tuple[int | None, str]:
    headline_norm = _normalized_words(headline)
    for index, point in enumerate(points):
        label_norm = _normalized_words(point.label)
        if label_norm and label_norm in headline_norm:
            return index, "headline_mentions_label"

    if not points:
        return None, ""
    if intent in {"trend", "proof", "part_to_whole"}:
        return max(range(len(points)), key=lambda idx: points[idx].value), "largest_value"
    return None, ""


def _annotation_label(*, point: DataPoint, unit: str | None) -> str:
    return f"{point.label}: {_format_number(point.value, unit=unit)}"


def _css_variables(data_shape: str, strategy: str, count: int) -> dict[str, str]:
    return {
        "--barise-viz-active": "1",
        "--barise-viz-shape": data_shape,
        "--barise-viz-strategy": strategy,
        "--barise-viz-count": str(max(0, int(count))),
    }


def _numeric_cells(rows: Sequence[Sequence[str]]) -> int:
    count = 0
    for row in rows:
        for cell in row:
            if _float(cell) is not None:
                count += 1
    return count


def _source_from_metric(raw: Mapping[str, Any], citations: Sequence[Any]) -> str | None:
    source = _text(raw.get("source") or raw.get("url"))
    if source:
        return source
    for citation in citations:
        if isinstance(citation, Mapping):
            url = _text(citation.get("url"))
            if url:
                return url
    return None


def _looks_temporal(value: str) -> bool:
    text = value.lower()
    if re.search(r"\b(?:19|20)\d{2}\b", text):
        return True
    if re.search(r"\bq[1-4]\b", text):
        return True
    if any(month in text for month in (
        "jan", "feb", "mar", "apr", "may", "jun",
        "jul", "aug", "sep", "oct", "nov", "dec",
    )):
        return True
    return False


def _normalized_words(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _format_number(value: float, *, unit: str | None) -> str:
    if abs(value - round(value)) < 0.00001:
        base = str(int(round(value)))
    else:
        base = f"{value:.2f}".rstrip("0").rstrip(".")
    if unit and unit.strip() == "%":
        return f"{base}%"
    if unit:
        return f"{base} {unit.strip()}"
    return base


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return []


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _int(value: Any, default: int) -> int:
    try:
        if value is None or value == "":
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).strip()
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")
    cleaned = re.sub(r"[^0-9.\-]", "", text)
    if not cleaned or cleaned in {"-", ".", "-."}:
        return None
    try:
        number = float(cleaned)
        if negative:
            number *= -1
        return number if math.isfinite(number) else None
    except ValueError:
        return None
