"""Strict Presentation AST (PAST) contract for V4 deck generation.

M1 of the slide-generation architecture requires a real tree-shaped
Presentation AST, separate from the older flat ``layout_ast`` render hints.
This module is deterministic and local-only: it validates already generated
slide content and never creates facts, citations, or metrics.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Annotated, Any, Literal, Mapping, Sequence, TypeAlias, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


PAST_SCHEMA_VERSION = 1
PAST_KIND = "barise.v4.presentation_ast"

DensityTarget = Literal["sparse", "balanced", "dense"]
NodeType = Literal[
    "container",
    "column_group",
    "text_block",
    "list_block",
    "metric_block",
    "chart_block",
    "image_block",
    "table_block",
    "timeline_block",
    "diagram_block",
]


class StrictPastModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


class NormalizedFrame(StrictPastModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    w: float = Field(gt=0.0, le=1.0)
    h: float = Field(gt=0.0, le=1.0)

    @model_validator(mode="after")
    def _inside_canvas(self) -> "NormalizedFrame":
        if self.x + self.w > 1.0001:
            raise ValueError("frame x + w must stay inside normalized canvas")
        if self.y + self.h > 1.0001:
            raise ValueError("frame y + h must stay inside normalized canvas")
        return self


class FocalPoint(StrictPastModel):
    x: float = Field(default=0.5, ge=0.0, le=1.0)
    y: float = Field(default=0.5, ge=0.0, le=1.0)


class AstNodeBase(StrictPastModel):
    id: str = Field(min_length=3, max_length=96, pattern=r"^[a-z0-9][a-z0-9._:-]*$")
    type: NodeType
    flex_grow: int = Field(default=1, ge=0, le=12)
    min_width_px: int = Field(default=200, ge=0, le=1920)
    padding_multiplier: float = Field(default=1.0, ge=0.0, le=4.0)
    frame: NormalizedFrame | None = None
    constraints: list[str] = Field(default_factory=list, max_length=24)
    metadata: dict[str, str | int | float | bool] = Field(default_factory=dict)

    @field_validator("constraints")
    @classmethod
    def _clean_constraints(cls, values: list[str]) -> list[str]:
        clean: list[str] = []
        for value in values:
            text = _slug(value)
            if text:
                clean.append(text)
        return list(dict.fromkeys(clean))


class TextBlock(AstNodeBase):
    type: Literal["text_block"] = "text_block"
    role: Literal["headline", "subheadline", "body", "caption", "quote"]
    content: str = Field(min_length=1, max_length=1600)
    density_target: DensityTarget = "balanced"


class ListBlock(AstNodeBase):
    type: Literal["list_block"] = "list_block"
    role: Literal["bullets", "features", "steps"] = "bullets"
    items: list[str] = Field(min_length=1, max_length=12)
    density_target: DensityTarget = "balanced"

    @field_validator("items")
    @classmethod
    def _clean_items(cls, values: list[str]) -> list[str]:
        clean = [_text(value) for value in values if _text(value)]
        if not clean:
            raise ValueError("list_block requires at least one non-empty item")
        return clean


class MetricBlock(AstNodeBase):
    type: Literal["metric_block"] = "metric_block"
    value: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=160)
    caption: str | None = Field(default=None, max_length=240)
    emphasis: Literal["giant", "standard"] = "standard"


class ChartDatum(StrictPastModel):
    label: str = Field(min_length=1, max_length=120)
    value: float


class ChartBlock(AstNodeBase):
    type: Literal["chart_block"] = "chart_block"
    chart_type: Literal["line", "bar", "area", "pie", "donut", "scatter", "unknown"] = "unknown"
    title: str | None = Field(default=None, max_length=180)
    data: list[ChartDatum] = Field(min_length=1, max_length=64)
    unit: str | None = Field(default=None, max_length=48)
    source: str | None = Field(default=None, max_length=512)


class ImageBlock(AstNodeBase):
    type: Literal["image_block"] = "image_block"
    url: str | None = Field(default=None, max_length=2048)
    prompt: str | None = Field(default=None, max_length=1200)
    object_fit: Literal["cover", "contain", "fill"] = "cover"
    focal_point: FocalPoint = Field(default_factory=FocalPoint)
    aspect_ratio: str = Field(default="16:9", max_length=16)

    @model_validator(mode="after")
    def _has_source(self) -> "ImageBlock":
        if not _text(self.url) and not _text(self.prompt):
            raise ValueError("image_block requires url or prompt")
        return self


class TableBlock(AstNodeBase):
    type: Literal["table_block"] = "table_block"
    headers: list[str] = Field(min_length=1, max_length=12)
    rows: list[list[str]] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def _row_widths_match_headers(self) -> "TableBlock":
        header_count = len(self.headers)
        for row in self.rows:
            if len(row) != header_count:
                raise ValueError("table row width must match header count")
        return self


class TimelineEvent(StrictPastModel):
    date: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=360)


class TimelineBlock(AstNodeBase):
    type: Literal["timeline_block"] = "timeline_block"
    events: list[TimelineEvent] = Field(min_length=1, max_length=12)


class DiagramNode(StrictPastModel):
    id: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=160)


class DiagramEdge(StrictPastModel):
    source: str = Field(min_length=1, max_length=80)
    target: str = Field(min_length=1, max_length=80)
    label: str | None = Field(default=None, max_length=160)


class DiagramBlock(AstNodeBase):
    type: Literal["diagram_block"] = "diagram_block"
    nodes: list[DiagramNode] = Field(min_length=1, max_length=32)
    edges: list[DiagramEdge] = Field(default_factory=list, max_length=64)


class ContainerNode(AstNodeBase):
    type: Literal["container"] = "container"
    direction: Literal["row", "column"] = "column"
    align: Literal["start", "center", "end", "stretch"] = "stretch"
    gap_multiplier: float = Field(default=1.0, ge=0.0, le=4.0)
    children: list["PastNode"] = Field(min_length=1, max_length=32)


class ColumnGroupNode(AstNodeBase):
    type: Literal["column_group"] = "column_group"
    align: Literal["start", "center", "end", "stretch"] = "stretch"
    columns: list[ContainerNode] = Field(min_length=2, max_length=4)


PastNode: TypeAlias = Annotated[
    Union[
        ContainerNode,
        ColumnGroupNode,
        TextBlock,
        ListBlock,
        MetricBlock,
        ChartBlock,
        ImageBlock,
        TableBlock,
        TimelineBlock,
        DiagramBlock,
    ],
    Field(discriminator="type"),
]

ContainerNode.model_rebuild()
ColumnGroupNode.model_rebuild()


class SlidePresentationAst(StrictPastModel):
    schema_version: int = Field(default=PAST_SCHEMA_VERSION, ge=1)
    kind: Literal["barise.v4.slide_presentation_ast"] = "barise.v4.slide_presentation_ast"
    slide_index: int = Field(ge=0)
    intent: str = Field(min_length=1, max_length=120)
    layout_type: str = Field(min_length=1, max_length=120)
    narrative_role: str = Field(min_length=1, max_length=120)
    density_target: DensityTarget = "balanced"
    source_fields: list[str] = Field(default_factory=list, min_length=1, max_length=32)
    root: ContainerNode
    validation: dict[str, bool | int | str] = Field(default_factory=dict)


class DeckPresentationAst(StrictPastModel):
    schema_version: int = Field(default=PAST_SCHEMA_VERSION, ge=1)
    kind: Literal["barise.v4.presentation_ast"] = PAST_KIND
    title: str = Field(default="", max_length=240)
    purpose: str = Field(default="", max_length=120)
    mode: str = Field(default="standard", max_length=80)
    coordinate_space: Literal["normalized_16_9"] = "normalized_16_9"
    design_token_fingerprint: str = Field(default="none", max_length=80)
    slides: list[SlidePresentationAst] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_slide_indices(self) -> "DeckPresentationAst":
        indices = [slide.slide_index for slide in self.slides]
        if len(indices) != len(set(indices)):
            raise ValueError("presentation_ast slide indices must be unique")
        return self


def build_slide_presentation_ast(
    *,
    slide: Any,
    slide_spec: Mapping[str, Any],
    layout_ast: Mapping[str, Any],
    design_tokens: Mapping[str, Any] | None = None,
) -> SlidePresentationAst:
    """Build a validated tree-shaped AST from one already-generated slide."""

    slide_index = _int(_get(slide, "index"), _int(layout_ast.get("slide_index"), 0))
    intent = _text(_get(slide, "intent") or slide_spec.get("intent") or "slide")
    layout_type = _text(slide_spec.get("layout_hint") or _get(slide, "layout") or layout_ast.get("layout") or "auto")
    density_target = _density_target(
        _get(slide, "density_target")
        or (slide_spec.get("density_budget") or {}).get("tier")
        or "balanced"
    )
    frame_map = _frame_map(layout_ast)
    source_fields: list[str] = []
    text_nodes: list[PastNode] = []
    visual_nodes: list[PastNode] = []

    headline = _text(_get(slide, "headline"))
    if headline:
        text_nodes.append(TextBlock(
            id=_node_id(slide_index, "headline"),
            role="headline",
            content=headline,
            density_target=density_target,
            frame=frame_map.get("headline"),
            constraints=["highest_text_priority", "avoid_orphan_line"],
        ))
        source_fields.append("headline")

    subheadline = _text(_get(slide, "subheadline"))
    if subheadline:
        text_nodes.append(TextBlock(
            id=_node_id(slide_index, "subheadline"),
            role="subheadline",
            content=subheadline,
            density_target=density_target,
            frame=frame_map.get("subheadline"),
            constraints=["supports_headline"],
        ))
        source_fields.append("subheadline")

    body = _text(_get(slide, "body"))
    if body:
        text_nodes.append(TextBlock(
            id=_node_id(slide_index, "body"),
            role="body",
            content=body,
            density_target=density_target,
            frame=frame_map.get("body"),
            constraints=["readable_line_length", "inside_safe_area"],
        ))
        source_fields.append("body")

    bullets = [_text(item) for item in _list(_get(slide, "bullets")) if _text(item)]
    if bullets:
        text_nodes.append(ListBlock(
            id=_node_id(slide_index, "bullets"),
            items=bullets[:12],
            density_target=density_target,
            frame=frame_map.get("body"),
            constraints=["consistent_item_spacing", "inside_safe_area"],
        ))
        source_fields.append("bullets")

    quote = _quote_text(_get(slide, "quote"))
    if quote:
        text_nodes.append(TextBlock(
            id=_node_id(slide_index, "quote"),
            role="quote",
            content=quote,
            density_target=density_target,
            frame=frame_map.get("body"),
            constraints=["quote_visual_emphasis"],
        ))
        source_fields.append("quote")

    visual_nodes.extend(_metric_nodes(slide=slide, slide_index=slide_index, frame=frame_map.get("stats")))
    if visual_nodes:
        source_fields.append("stat_blocks")

    chart_node = _chart_node(slide=slide, slide_index=slide_index, frame=frame_map.get("visual"))
    if chart_node:
        visual_nodes.append(chart_node)
        source_fields.append("chart")

    table_node = _table_node(slide=slide, slide_index=slide_index, frame=frame_map.get("visual"))
    if table_node:
        visual_nodes.append(table_node)
        source_fields.append("table")

    timeline_node = _timeline_node(slide=slide, slide_index=slide_index, frame=frame_map.get("visual"))
    if timeline_node:
        visual_nodes.append(timeline_node)
        source_fields.append("timeline")

    diagram_node = _diagram_node(slide=slide, slide_index=slide_index, frame=frame_map.get("visual"))
    if diagram_node:
        visual_nodes.append(diagram_node)
        source_fields.append("diagram")

    image_node = _image_node(slide=slide, slide_index=slide_index, frame=frame_map.get("visual"))
    if image_node:
        visual_nodes.append(image_node)
        source_fields.append("image")

    citation_count = len(_list(_get(slide, "citations")))
    if citation_count:
        text_nodes.append(TextBlock(
            id=_node_id(slide_index, "sources"),
            role="caption",
            content=f"{citation_count} source{'s' if citation_count != 1 else ''}",
            density_target="sparse",
            frame=frame_map.get("footer"),
            constraints=["below_primary_content", "do_not_overlap_content"],
            metadata={"citation_count": citation_count},
        ))
        source_fields.append("citations")

    if not text_nodes and not visual_nodes:
        raise ValueError(f"slide {slide_index} has no content fields for Presentation AST")

    root = _root_container(
        slide_index=slide_index,
        layout_type=layout_type,
        text_nodes=text_nodes,
        visual_nodes=visual_nodes,
        safe_area=_frame(layout_ast.get("safe_area")),
    )
    return SlidePresentationAst(
        slide_index=slide_index,
        intent=intent,
        layout_type=layout_type,
        narrative_role=_text(slide_spec.get("narrative_role") or "argument"),
        density_target=density_target,
        source_fields=list(dict.fromkeys(source_fields)),
        root=root,
        validation={
            "strict_schema": True,
            "has_text": bool(text_nodes),
            "has_visual": bool(visual_nodes),
            "node_count": _count_nodes(root),
        },
    )


def build_deck_presentation_ast(
    *,
    title: str,
    purpose: str,
    mode: str,
    slides: Sequence[Mapping[str, Any] | SlidePresentationAst],
    design_tokens: Mapping[str, Any] | None = None,
) -> DeckPresentationAst:
    slide_models = [
        slide if isinstance(slide, SlidePresentationAst) else SlidePresentationAst.model_validate(slide)
        for slide in slides
    ]
    return DeckPresentationAst(
        title=_text(title),
        purpose=_text(purpose),
        mode=_text(mode) or "standard",
        design_token_fingerprint=_fingerprint(design_tokens or {}),
        slides=slide_models,
    )


def validate_presentation_ast(value: Mapping[str, Any]) -> DeckPresentationAst:
    return DeckPresentationAst.model_validate(value)


def validate_slide_presentation_ast(value: Mapping[str, Any]) -> SlidePresentationAst:
    return SlidePresentationAst.model_validate(value)


def _root_container(
    *,
    slide_index: int,
    layout_type: str,
    text_nodes: list[PastNode],
    visual_nodes: list[PastNode],
    safe_area: NormalizedFrame | None,
) -> ContainerNode:
    key = layout_type.lower().replace("_", "-")
    if visual_nodes and any(token in key for token in ("split", "two-column", "image-left", "image-right")):
        text_column = ContainerNode(
            id=_node_id(slide_index, "content-column"),
            direction="column",
            children=text_nodes,
            frame=None,
            constraints=["left_content_column", "inside_safe_area"],
        )
        visual_column = ContainerNode(
            id=_node_id(slide_index, "visual-column"),
            direction="column",
            children=visual_nodes,
            frame=None,
            constraints=["right_visual_column", "inside_safe_area"],
        )
        children: list[PastNode] = [
            ColumnGroupNode(
                id=_node_id(slide_index, "columns"),
                columns=[text_column, visual_column],
                constraints=["two_column_balance", "no_column_overlap"],
            )
        ]
    else:
        children = [*text_nodes, *visual_nodes]
    return ContainerNode(
        id=_node_id(slide_index, "root"),
        direction="column",
        align="stretch",
        frame=safe_area,
        constraints=["root_inside_canvas", "preserve_reading_order"],
        children=children,
    )


def _metric_nodes(*, slide: Any, slide_index: int, frame: NormalizedFrame | None) -> list[MetricBlock]:
    raw_blocks = _list(_get(slide, "stat_blocks"))
    if _get(slide, "stat_block"):
        raw_blocks.append(_get(slide, "stat_block"))
    nodes: list[MetricBlock] = []
    for pos, raw in enumerate(raw_blocks[:8]):
        if not isinstance(raw, Mapping):
            continue
        pairs = [
            (
                raw.get("value") or raw.get("stat") or raw.get("primary_stat"),
                raw.get("label") or raw.get("caption") or raw.get("primary_label"),
                raw.get("caption"),
            ),
            (raw.get("secondary_stat"), raw.get("secondary_label"), None),
        ]
        for pair_pos, (value, label, caption) in enumerate(pairs):
            value_text = _text(value)
            label_text = _text(label)
            if not value_text or not label_text:
                continue
            nodes.append(MetricBlock(
                id=_node_id(slide_index, f"metric-{pos}-{pair_pos}"),
                value=value_text,
                label=label_text,
                caption=_text(caption) or None,
                emphasis="giant" if pos == 0 and pair_pos == 0 else "standard",
                frame=frame,
                constraints=["metric_label_pair", "number_needs_source"],
            ))
    return nodes


def _chart_node(*, slide: Any, slide_index: int, frame: NormalizedFrame | None) -> ChartBlock | None:
    chart = _get(slide, "chart")
    if not isinstance(chart, Mapping):
        return None
    data: list[ChartDatum] = []
    for item in _list(chart.get("data")):
        if not isinstance(item, Mapping):
            continue
        label = _text(item.get("label") or item.get("name") or item.get("x"))
        value = _float(item.get("value") or item.get("y"))
        if label and value is not None:
            data.append(ChartDatum(label=label, value=value))
    if not data:
        return None
    chart_type = _text(chart.get("type")).lower()
    allowed = {"line", "bar", "area", "pie", "donut", "scatter"}
    return ChartBlock(
        id=_node_id(slide_index, "chart"),
        chart_type=chart_type if chart_type in allowed else "unknown",
        title=_text(chart.get("title")) or None,
        data=data,
        unit=_text(chart.get("unit")) or None,
        source=_text(chart.get("source")) or None,
        frame=frame,
        constraints=["chart_data_must_be_grounded", "axis_labels_readable"],
    )


def _table_node(*, slide: Any, slide_index: int, frame: NormalizedFrame | None) -> TableBlock | None:
    table = _get(slide, "table")
    if not isinstance(table, Mapping):
        return None
    headers = [_text(item) for item in _list(table.get("headers")) if _text(item)]
    rows: list[list[str]] = []
    for row in _list(table.get("rows")):
        cells = [_text(cell) for cell in _list(row)]
        if headers and len(cells) == len(headers) and any(cells):
            rows.append(cells)
    if not headers or not rows:
        return None
    return TableBlock(
        id=_node_id(slide_index, "table"),
        headers=headers,
        rows=rows,
        frame=frame,
        constraints=["table_rows_match_headers", "minimum_cell_readability"],
    )


def _timeline_node(*, slide: Any, slide_index: int, frame: NormalizedFrame | None) -> TimelineBlock | None:
    timeline = _get(slide, "timeline")
    if not isinstance(timeline, Mapping):
        return None
    events: list[TimelineEvent] = []
    for raw in _list(timeline.get("events")):
        if not isinstance(raw, Mapping):
            continue
        date = _text(raw.get("date") or raw.get("period") or raw.get("time"))
        title = _text(raw.get("title") or raw.get("label"))
        if date and title:
            events.append(TimelineEvent(
                date=date,
                title=title,
                description=_text(raw.get("description") or raw.get("detail")) or None,
            ))
    if not events:
        return None
    return TimelineBlock(
        id=_node_id(slide_index, "timeline"),
        events=events,
        frame=frame,
        constraints=["timeline_order_preserved", "event_labels_readable"],
    )


def _diagram_node(*, slide: Any, slide_index: int, frame: NormalizedFrame | None) -> DiagramBlock | None:
    raw_diagram = _get(slide, "diagram") or _get(slide, "comparison")
    if not isinstance(raw_diagram, Mapping):
        return None
    nodes: list[DiagramNode] = []
    edges: list[DiagramEdge] = []
    if isinstance(raw_diagram.get("nodes"), list):
        for raw in raw_diagram.get("nodes") or []:
            if isinstance(raw, Mapping):
                node_id = _text(raw.get("id") or raw.get("label") or raw.get("name"))
                label = _text(raw.get("label") or raw.get("name") or raw.get("id"))
                if node_id and label:
                    nodes.append(DiagramNode(id=node_id[:80], label=label))
    elif isinstance(raw_diagram.get("columns"), list):
        for raw in raw_diagram.get("columns") or []:
            if isinstance(raw, Mapping):
                label = _text(raw.get("name"))
                if label:
                    nodes.append(DiagramNode(id=_slug(label)[:80] or label[:80], label=label))
    for raw in raw_diagram.get("edges") or []:
        if isinstance(raw, Mapping):
            source = _text(raw.get("from") or raw.get("source"))
            target = _text(raw.get("to") or raw.get("target"))
            if source and target:
                edges.append(DiagramEdge(
                    source=source,
                    target=target,
                    label=_text(raw.get("label")) or None,
                ))
    if not nodes:
        return None
    return DiagramBlock(
        id=_node_id(slide_index, "diagram"),
        nodes=nodes,
        edges=edges,
        frame=frame,
        constraints=["diagram_nodes_readable", "edge_labels_optional"],
    )


def _image_node(*, slide: Any, slide_index: int, frame: NormalizedFrame | None) -> ImageBlock | None:
    url = _text(_get(slide, "image_url")) or None
    prompt = _text(_get(slide, "image_prompt")) or None
    if not url and not prompt:
        return None
    fit = _text(_get(slide, "image_fit") or "cover").lower()
    if fit not in {"cover", "contain", "fill"}:
        fit = "cover"
    return ImageBlock(
        id=_node_id(slide_index, "image"),
        url=url,
        prompt=prompt,
        object_fit=fit,  # type: ignore[arg-type]
        frame=frame,
        constraints=["preserve_focal_point", "do_not_cover_text"],
    )


def _frame_map(layout_ast: Mapping[str, Any]) -> dict[str, NormalizedFrame]:
    frames: dict[str, NormalizedFrame] = {}
    for node in layout_ast.get("nodes") or []:
        if not isinstance(node, Mapping):
            continue
        role = _text(node.get("role"))
        frame = _frame(node.get("frame"))
        if role and frame:
            frames[role] = frame
    return frames


def _frame(value: Any) -> NormalizedFrame | None:
    if not isinstance(value, Mapping):
        return None
    try:
        return NormalizedFrame(
            x=round(float(value.get("x")), 4),
            y=round(float(value.get("y")), 4),
            w=round(float(value.get("w")), 4),
            h=round(float(value.get("h")), 4),
        )
    except Exception:  # noqa: BLE001
        return None


def _density_target(value: Any) -> DensityTarget:
    text = _text(value).lower()
    if text in {"minimal", "low", "sparse"}:
        return "sparse"
    if text in {"high", "dense"}:
        return "dense"
    return "balanced"


def _quote_text(value: Any) -> str:
    if isinstance(value, Mapping):
        text = _text(value.get("text") or value.get("quote"))
        author = _text(value.get("author") or value.get("source"))
        return f"{text} - {author}" if text and author else text
    return _text(value)


def _count_nodes(node: PastNode) -> int:
    if isinstance(node, ContainerNode):
        return 1 + sum(_count_nodes(child) for child in node.children)
    if isinstance(node, ColumnGroupNode):
        return 1 + sum(_count_nodes(column) for column in node.columns)
    return 1


def _node_id(slide_index: int, name: str) -> str:
    return f"s{slide_index:03d}.{_slug(name) or 'node'}"


def _slug(value: Any) -> str:
    text = _text(value).lower().replace("_", "-")
    return re.sub(r"[^a-z0-9:-]+", "-", text).strip("-")


def _fingerprint(value: Mapping[str, Any]) -> str:
    if not value:
        return "none"
    payload = json.dumps(value, sort_keys=True, default=str, ensure_ascii=True)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if obj is None:
        return default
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
    if isinstance(value, (str, bytes)):
        return [value]
    try:
        return list(value)
    except TypeError:
        return [value]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return " ".join(str(value).split())


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except Exception:  # noqa: BLE001
        return int(default)


def _float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").strip())
        except ValueError:
            return None
    return None
