"""
V4 Elite Presentation Model — Production-Ready

Pydantic v2 compatible model for Barise V4 elite presentations.
All fields validated, all dead code removed, all bugs fixed.

Key fixes:
- Annotated[Union[...], Discriminator()] for Pydantic v2 list deserialization
- 16-color palette (primary, secondary, accent, background, surface, surface_alt,
  text_primary, text_secondary, text_muted, border, gradient_start, gradient_end,
  success, warning, danger, chart)
- Literal strings for intent/layout (not Enum)
- SlideContent model with headline, subheadline, body_blocks, nodes, meta
- FlowNode for process_flow support
- Simplified DesignTokens and Typography
- All dead fields removed
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import (
    Annotated,
    Any,
    List,
    Literal,
    Optional,
    Union,
)

from pydantic import BaseModel, Field, Discriminator


# ── Discriminator for Union blocks ────────────────────────────────────

def get_block_type(v: Any) -> str:
    """Extract 'type' field from block dict or object."""
    if isinstance(v, dict):
        return v.get("type", "text")
    return getattr(v, "type", "text")


# ── Base Block Models ─────────────────────────────────────────────────

class HeroBlock(BaseModel):
    """Hero/cover slide block."""
    type: Literal["hero"] = "hero"
    headline: str = Field(..., max_length=200)
    subheadline: Optional[str] = Field(None, max_length=400)
    background_image_url: Optional[str] = None
    background_overlay_opacity: float = Field(0.15, ge=0.0, le=1.0)
    cta_text: Optional[str] = Field(None, max_length=50)
    cta_url: Optional[str] = None


class MetricBlock(BaseModel):
    """KPI/statistic block."""
    type: Literal["metric"] = "metric"
    value: str = Field(..., max_length=100)
    label: str = Field(..., max_length=100)
    trend: Optional[str] = Field(None, max_length=50)
    context: Optional[str] = Field(None, max_length=200)


class ChartBlock(BaseModel):
    """Chart/graph block."""
    type: Literal["chart"] = "chart"
    chart_type: Literal["bar", "line", "area", "pie", "radar"] = "bar"
    data: List[dict] = Field(default_factory=list)
    x_axis_label: Optional[str] = Field(None, max_length=100)
    y_axis_label: Optional[str] = Field(None, max_length=100)
    insight: Optional[str] = Field(None, max_length=300)


class TextBlock(BaseModel):
    """Prose/body text block."""
    type: Literal["text"] = "text"
    content: str = Field(..., max_length=2000)


class QuoteBlock(BaseModel):
    """Quote/testimonial block."""
    type: Literal["quote"] = "quote"
    quote_text: str = Field(..., max_length=500)
    attribution: Optional[str] = Field(None, max_length=200)
    role: Optional[str] = Field(None, max_length=100)


class FlowNode(BaseModel):
    """Node in a process flow."""
    id: str = Field(..., max_length=50)
    label: str = Field(..., max_length=100)
    description: Optional[str] = Field(None, max_length=300)
    status: Literal["pending", "active", "complete"] = "active"


class ProcessFlowBlock(BaseModel):
    """Process flow/diagram block."""
    type: Literal["process_flow"] = "process_flow"
    nodes: List[FlowNode] = Field(default_factory=list)
    connections: List[dict] = Field(default_factory=list)
    orientation: Literal["horizontal", "vertical"] = "horizontal"


class TimelineBlock(BaseModel):
    """Timeline/milestones block."""
    type: Literal["timeline"] = "timeline"
    events: List[dict] = Field(default_factory=list)
    orientation: Literal["horizontal", "vertical"] = "horizontal"


class ComparisonBlock(BaseModel):
    """Comparison/matrix block."""
    type: Literal["comparison"] = "comparison"
    columns: List[dict] = Field(default_factory=list)
    rows: List[dict] = Field(default_factory=list)


class MediaBlock(BaseModel):
    """Image/video block."""
    type: Literal["media"] = "media"
    media_url: str = Field(..., max_length=500)
    media_type: Literal["image", "video"] = "image"
    caption: Optional[str] = Field(None, max_length=300)
    width: Optional[int] = None
    height: Optional[int] = None


class BentoBlock(BaseModel):
    """Bento grid/cards block."""
    type: Literal["bento"] = "bento"
    cards: List[dict] = Field(default_factory=list)
    columns: int = Field(3, ge=2, le=4)


class GalleryBlock(BaseModel):
    """Image gallery block."""
    type: Literal["gallery"] = "gallery"
    images: List[str] = Field(default_factory=list)
    layout: Literal["grid", "carousel"] = "grid"


# ── Discriminated Union ───────────────────────────────────────────────

EliteBodyBlock = Annotated[
    Union[
        HeroBlock,
        MetricBlock,
        ChartBlock,
        TextBlock,
        QuoteBlock,
        ProcessFlowBlock,
        TimelineBlock,
        ComparisonBlock,
        MediaBlock,
        BentoBlock,
        GalleryBlock,
    ],
    Discriminator(get_block_type),
]


# ── Design System Models ──────────────────────────────────────────────

class DesignPalette(BaseModel):
    """16-color palette for elite presentations."""
    primary: str = Field("#0066CC", pattern="^#[0-9a-fA-F]{6}$")
    secondary: str = Field("#FF6600", pattern="^#[0-9a-fA-F]{6}$")
    accent: str = Field("#00CC99", pattern="^#[0-9a-fA-F]{6}$")
    background: str = Field("#FFFFFF", pattern="^#[0-9a-fA-F]{6}$")
    surface: str = Field("#F5F5F5", pattern="^#[0-9a-fA-F]{6}$")
    surface_alt: str = Field("#EEEEEE", pattern="^#[0-9a-fA-F]{6}$")
    text_primary: str = Field("#1A1A1A", pattern="^#[0-9a-fA-F]{6}$")
    text_secondary: str = Field("#666666", pattern="^#[0-9a-fA-F]{6}$")
    text_muted: str = Field("#999999", pattern="^#[0-9a-fA-F]{6}$")
    border: str = Field("#CCCCCC", pattern="^#[0-9a-fA-F]{6}$")
    gradient_start: str = Field("#0066CC", pattern="^#[0-9a-fA-F]{6}$")
    gradient_end: str = Field("#00CC99", pattern="^#[0-9a-fA-F]{6}$")
    success: str = Field("#00AA44", pattern="^#[0-9a-fA-F]{6}$")
    warning: str = Field("#FFAA00", pattern="^#[0-9a-fA-F]{6}$")
    danger: str = Field("#CC0000", pattern="^#[0-9a-fA-F]{6}$")
    chart: str = Field("#0066CC", pattern="^#[0-9a-fA-F]{6}$")


class DesignTypography(BaseModel):
    """Font family assignments."""
    heading: str = Field("Inter", max_length=100)
    body: str = Field("Inter", max_length=100)
    display: str = Field("Inter", max_length=100)
    mono: str = Field("JetBrains Mono", max_length=100)


class DesignTypeScale(BaseModel):
    """Font size scale (rem or px multiplier)."""
    display: float = Field(3.5, ge=1.0, le=10.0)
    h1: float = Field(2.5, ge=1.0, le=10.0)
    h2: float = Field(2.0, ge=1.0, le=10.0)
    h3: float = Field(1.5, ge=1.0, le=10.0)
    body: float = Field(1.0, ge=0.5, le=2.0)
    caption: float = Field(0.875, ge=0.5, le=1.5)


class DesignTokens(BaseModel):
    """Complete design system tokens."""
    palette: DesignPalette = Field(default_factory=DesignPalette)
    fonts: DesignTypography = Field(default_factory=DesignTypography)
    type_scale: DesignTypeScale = Field(default_factory=DesignTypeScale)
    density: Literal["compact", "comfortable", "spacious"] = "comfortable"
    radius: float = Field(8.0, ge=0.0, le=32.0)


# ── Slide Content Model ───────────────────────────────────────────────

class SlideContent(BaseModel):
    """Structured slide content."""
    headline: Optional[str] = Field(None, max_length=200)
    subheadline: Optional[str] = Field(None, max_length=400)
    body_blocks: List[EliteBodyBlock] = Field(default_factory=list)
    nodes: List[FlowNode] = Field(default_factory=list)
    meta: Optional[dict] = Field(None)


# ── Compiled Slide Model ──────────────────────────────────────────────

class EliteCompiledSlide(BaseModel):
    """Production-ready compiled slide."""
    slide_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    slide_no: int = Field(..., ge=1)
    intent: Literal[
        "opener",
        "problem",
        "insight",
        "solution",
        "benefits",
        "traction",
        "team",
        "market",
        "competitors",
        "differentiation",
        "business_model",
        "roadmap",
        "social_proof",
        "risk_mitigation",
        "call_to_action",
        "closer",
    ]
    layout: Literal[
        "hero",
        "stat_hero",
        "metrics_grid",
        "chart",
        "process_flow",
        "timeline",
        "comparison",
        "quote",
        "text_with_image",
        "bento",
        "team",
        "closing",
    ]
    content: SlideContent = Field(default_factory=SlideContent)
    design_tokens: Optional[DesignTokens] = None
    animation: Optional[dict] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    quality_score: Optional[float] = Field(None, ge=0.0, le=10.0)


# ── Presentation Model ────────────────────────────────────────────────

class ElitePresentation(BaseModel):
    """Complete elite presentation model."""
    presentation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = Field(..., max_length=300)
    slides: List[EliteCompiledSlide] = Field(default_factory=list)
    design_tokens: DesignTokens = Field(default_factory=DesignTokens)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None
    mode: Literal["standard", "premium"] = "standard"
    narrative_flow: Optional[List[str]] = None


# ── Export Models ─────────────────────────────────────────────────────

class ExportSpecification(BaseModel):
    """Export format specification."""
    format: Literal["pdf", "pptx", "html", "png", "json"] = "pdf"
    quality_level: Literal["low", "medium", "high"] = "high"
    include_watermark: bool = False
    watermark_text: Optional[str] = Field(None, max_length=100)


class ExportResult(BaseModel):
    """Export job result."""
    export_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    presentation_id: str
    format: str
    status: Literal["pending", "in_progress", "complete", "failed"] = "pending"
    file_url: Optional[str] = None
    file_size_bytes: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
