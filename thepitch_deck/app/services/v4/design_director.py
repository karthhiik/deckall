"""
V4 Design Director — LLM-powered visual treatment for every slide.
Runs AFTER parallel_writer (content) and BEFORE slide_compiler (assembly).
NEVER modifies slide content — only adds visual treatment (layoutParams).
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import structlog

from app.services.llm.model_router import (
    ModelRouter,
    TaskType,
    V4_TASK_WALL_CLOCK_BUDGET,
    get_model_router,
)
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.json_repair import safe_json_loads
from app.services.v4.llm_safe import safe_complete
from app.services.v4.style_families import (
    style_family_background_layers,
    style_family_from_tokens,
    style_family_palette,
)

logger = structlog.get_logger(__name__)


@dataclass
class VisualTreatment:
    """Rich visual instructions for a single slide. Content is NEVER modified."""
    headline_alignment: str = "left"
    headline_max_width_pct: int = 65
    vertical_position: str = "center"
    density_level: str = "balanced"
    emphasis: str = "typography"
    variant: str = "solid"
    image_treatment: str = "gradient-scrim"
    needs_image: bool = False
    image_role: str = "none"
    image_prompt: Optional[str] = None
    decorative_style: str = "minimal"
    background_pattern: Optional[str] = None
    background_style: str = "editorial-clean"
    background_layers: list[dict[str, Any]] = field(default_factory=list)
    style_family_id: str = "minimal_saas"
    style_family: dict[str, Any] = field(default_factory=dict)
    accent_placement: str = "top-left"
    icon_style: str = "lucide"
    icon_map: list[str] = field(default_factory=list)
    accent_color_use: str = "subtle"
    gradient_angle: int = 135
    overlay_opacity: float = 0.15
    entry_animation: str = "fade-up"
    stagger_children: bool = True
    emphasis_animation: Optional[str] = None
    section_gap_multiplier: float = 1.0
    content_padding_multiplier: float = 1.0
    design_model_attempted: str = "deterministic"
    design_model_used: str = "deterministic"
    design_provider_used: Optional[str] = None
    director_status: str = "success"
    director_latency_ms: int = 0
    design_tokens_used: int = 0
    design_adapter_refs: list[str] = field(default_factory=list)
    director_error: Optional[str] = None
    design_fallback_reason: Optional[str] = None
    visual_plan: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline_alignment": self.headline_alignment,
            "headline_max_width_pct": self.headline_max_width_pct,
            "vertical_position": self.vertical_position,
            "density_level": self.density_level,
            "emphasis": self.emphasis,
            "variant": self.variant,
            "image_treatment": self.image_treatment,
            "needs_image": self.needs_image,
            "image_role": self.image_role,
            "image_prompt": self.image_prompt,
            "decorative_style": self.decorative_style,
            "background_pattern": self.background_pattern,
            "background_style": self.background_style,
            "background_layers": self.background_layers,
            "style_family_id": self.style_family_id,
            "style_family": self.style_family,
            "accent_placement": self.accent_placement,
            "icon_style": self.icon_style,
            "icon_map": self.icon_map,
            "accent_color_use": self.accent_color_use,
            "gradient_angle": self.gradient_angle,
            "overlay_opacity": self.overlay_opacity,
            "entry_animation": self.entry_animation,
            "stagger_children": self.stagger_children,
            "emphasis_animation": self.emphasis_animation,
            "section_gap_multiplier": self.section_gap_multiplier,
            "content_padding_multiplier": self.content_padding_multiplier,
            "design_model_attempted": self.design_model_attempted,
            "design_model_used": self.design_model_used,
            "design_provider_used": self.design_provider_used,
            "director_status": self.director_status,
            "director_latency_ms": self.director_latency_ms,
            "design_tokens_used": self.design_tokens_used,
            "design_adapter_refs": self.design_adapter_refs,
            "director_error": self.director_error,
            "design_fallback_reason": self.design_fallback_reason,
            "visual_plan": self.visual_plan,
        }


def _safe_default_treatment() -> VisualTreatment:
    return VisualTreatment()


def _render_decision(slide: GeneratedSlide) -> dict[str, Any]:
    return slide.render_decision if isinstance(slide.render_decision, dict) else {}


def _slide_wants_image(slide: GeneratedSlide) -> bool:
    rd = _render_decision(slide)
    if str(rd.get("modality") or "").lower() == "image":
        return True
    if getattr(slide, "image_prompt", None):
        return True
    if getattr(slide, "image_url", None) or getattr(slide, "imageUrl", None):
        return True
    return False


def _image_role_for_slide(slide: GeneratedSlide) -> str:
    intent = (slide.intent or "").lower()
    layout = (slide.layout or "").lower()
    if intent in {"title", "cover", "closing", "ask", "vision"} or layout in {"image-full", "full-bleed", "hero", "cover"}:
        return "hero_background"
    if layout in {"image-left", "image-right", "split_50_50", "hero_split"}:
        return "split_visual"
    return "atmospheric_support"


def _image_prompt_for_slide(slide: GeneratedSlide) -> str:
    raw = str(getattr(slide, "image_prompt", "") or "").strip()
    if raw:
        return raw
    headline = str(getattr(slide, "headline", "") or getattr(slide, "subheadline", "") or "").strip()
    return f"{slide.intent or 'presentation'} visual supporting: {headline or 'the slide'}"


def _dynamic_background_layers(
    *,
    background_style: str,
    style_family: dict[str, Any],
    gradient_angle: int,
    needs_image: bool,
) -> list[dict[str, Any]]:
    palette = style_family_palette(style_family)
    colors = style_family.get("colors") if isinstance(style_family.get("colors"), dict) else palette
    primary = str(colors.get("primary") or colors.get("brand") or "#3B82F6")
    accent = str(colors.get("accent") or "#F59E0B")
    background = str(colors.get("background") or "#0F172A")
    surface = str(colors.get("surface") or "#111827")
    if needs_image:
        return [
            {"type": "image", "role": "generated_visual", "fit": "cover", "opacity": 1.0},
            {"type": "linear-gradient", "angle": 90, "from": f"{background}E6", "to": f"{background}33", "opacity": 0.88},
            {"type": "scrim", "target": "text-region", "color": background, "opacity": 0.42},
        ]
    if background_style in {"brand-hero", "mesh-gradient", "image-led"}:
        return [
            {"type": "radial-gradient", "at": "18% 24%", "color": primary, "opacity": 0.34},
            {"type": "radial-gradient", "at": "82% 18%", "color": accent, "opacity": 0.22},
            {"type": "linear-gradient", "angle": gradient_angle, "from": background, "to": surface, "opacity": 1.0},
        ]
    if background_style in {"data-surface", "contrast-surface", "cyber-grid"}:
        return [
            {"type": "linear-gradient", "angle": gradient_angle, "from": background, "to": surface, "opacity": 1.0},
            {"type": "grid", "color": primary, "opacity": 0.065, "size": 48},
            {"type": "radial-gradient", "at": "82% 80%", "color": accent, "opacity": 0.18},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.14},
        ]
    return style_family_background_layers(style_family)


def _director_llm_timeouts(mode: str) -> tuple[float, float]:
    """Return safe_complete budgets for the premium design-director chain.

    The router already bounds each V4 provider attempt. The outer
    safe_complete budget must be long enough for the router to walk past a
    failed or skipped Kimi 2.6 attempt into the remaining premium design chain.
    """
    if (mode or "").strip().lower() == "premium":
        primary_budget = float(V4_TASK_WALL_CLOCK_BUDGET.get(TaskType.DESIGNER_LAYOUT, 35.0))
        fallback_budget = float(V4_TASK_WALL_CLOCK_BUDGET.get(TaskType.LAYOUT_OPTIMIZATION, 25.0))
        return (max(primary_budget, 170.0), max(fallback_budget, 120.0))
    return (6.0, 8.0)


def _director_concurrency(mode: str) -> int:
    """Bound premium visual-director fan-out so Azure Kimi is not flooded.

    The Kimi validation harness is a single OpenAI-compatible request. Premium
    deck generation previously launched every slide's design request at once,
    which could turn a 10-slide deck into 10 simultaneous Kimi attempts. Keep
    enough parallelism for throughput while preserving provider stability.
    """
    if (mode or "").strip().lower() == "premium":
        return 1
    return 4


def _deterministic_treatment(
    slide: GeneratedSlide, position: int, total: int, design_tokens: dict[str, Any]
) -> VisualTreatment:
    """Fast deterministic visual treatment — no LLM call needed.
    Uses slide intent, content type, and position to derive smart defaults.
    Runs in <1ms per slide."""
    intent = (slide.intent or "").lower()
    has_image = _slide_wants_image(slide)
    has_chart = bool(slide.chart and slide.chart.get("data"))
    has_table = bool(slide.table and slide.table.get("rows"))
    has_timeline = bool(slide.timeline and slide.timeline.get("events"))
    has_comparison = bool(slide.comparison and slide.comparison.get("columns"))
    has_diagram = bool(slide.diagram and slide.diagram.get("nodes"))
    has_stats = bool(slide.stat_blocks)
    has_bullets = bool(slide.bullets)
    is_first = position == 0
    is_last = position == total - 1
    style_family = style_family_from_tokens(design_tokens)
    style_palette = style_family_palette(style_family)
    style_family_id = str(style_family.get("id") or design_tokens.get("style_family") or "minimal_saas")

    # Determine variant based on content. Keep it deterministic, but vary
    # treatment enough that the deck feels directed instead of stamped.
    variant = "solid"
    if has_image:
        variant = "image"
    elif intent in {"title", "cover", "closing", "thanks"}:
        variant = "gradient"
    elif has_table or has_comparison or has_diagram:
        variant = "glass" if position % 2 else "solid"
    elif has_stats or has_chart:
        variant = "duotone" if position % 2 else "glass"
    elif position % 5 == 2:
        variant = "duotone"

    # Per-slide contrast flip (Apple keynote technique): one slide in a
    # dark deck can flip to light for emphasis, or vice versa. Applied
    # sparingly — only on "proof" or "data" slides at specific positions.
    # This creates visual punctuation that draws attention to key evidence.
    contrast_flip = False
    is_dark_deck = style_palette.get("background", "#ffffff").startswith("#0")
    if is_dark_deck and intent in {"traction", "market", "proof"} and position % 7 == 3:
        contrast_flip = True
    elif not is_dark_deck and intent in {"title", "closing", "ask"} and position in (0, total - 1):
        contrast_flip = True

    # Alignment: title/cover centered, rest left
    alignment = "center" if intent in {"title", "cover", "closing", "thanks"} else "left"

    # Density
    density = "balanced"
    if has_stats or has_chart:
        density = "sparse"
    elif has_table or has_comparison or has_timeline or has_diagram:
        density = "balanced"
    elif has_bullets and len(slide.bullets) > 4:
        density = "dense"

    # Emphasis
    emphasis = "typography"
    if has_stats:
        emphasis = "stats"
    elif has_image:
        emphasis = "image"
    elif has_chart:
        emphasis = "mixed"
    elif has_table or has_timeline or has_comparison or has_diagram:
        emphasis = "mixed"

    # Decorative style from visual direction
    visual_dir = design_tokens.get("visual_direction", "")
    decorative = "minimal"
    family_background_style = str(style_family.get("default_background_style") or "")
    if "cyber" in visual_dir or "tech" in visual_dir or has_diagram or "cyber" in family_background_style:
        decorative = "tech"
    elif "luxury" in visual_dir or "gold" in visual_dir or "luxury" in family_background_style:
        decorative = "luxury"
    elif "bold" in visual_dir or "expressive" in visual_dir:
        decorative = "bold"

    background_style = family_background_style or "editorial-clean"
    if has_image:
        background_style = "image-led"
    elif intent in {"title", "cover", "closing", "thanks"}:
        background_style = "brand-hero"
    elif has_chart or has_table or has_stats:
        background_style = "data-surface"
    elif has_comparison or has_diagram:
        background_style = "contrast-surface"

    pattern_cycle = ["grid", "dots", "gradient-mesh", "waves", "noise"]
    background_pattern: Optional[str] = pattern_cycle[position % len(pattern_cycle)]
    if has_chart or has_stats:
        background_pattern = "gradient-mesh"
    elif has_diagram:
        background_pattern = "grid"
    elif has_table or has_comparison:
        background_pattern = "dots"
    elif intent in {"title", "cover"}:
        background_pattern = "waves"

    # Icon map for feature slides
    icon_map: list[str] = []
    if has_bullets:
        icon_sets = [
            ["Target", "Zap", "Shield", "TrendingUp", "Layers", "Star"],
            ["Database", "Rocket", "Gauge", "Workflow", "BarChart3", "Lock"],
            ["SearchCheck", "Network", "DollarSign", "Boxes", "Repeat2", "Sparkles"],
        ]
        default_icons = icon_sets[position % len(icon_sets)]
        icon_map = [default_icons[i % len(default_icons)] for i in range(len(slide.bullets))]

    # Image treatment
    image_treatment = "gradient-scrim" if has_image else "none"
    image_role = _image_role_for_slide(slide) if has_image else "none"
    gradient_angle = (120 + position * 23) % 360
    style_background_layers = _dynamic_background_layers(
        background_style=background_style,
        style_family=style_family,
        gradient_angle=gradient_angle,
        needs_image=has_image,
    )
    visual_plan = {
        "needs_image": has_image,
        "image_role": image_role,
        "image_prompt": _image_prompt_for_slide(slide) if has_image else None,
        "safe_text_region": "left" if image_role in {"hero_background", "atmospheric_support"} else "opposite-image",
        "scrim_strategy": "targeted-text-region" if has_image else "none",
        "background_strategy": background_style,
        "primary_visual_kind": "diagram_code" if has_diagram else "chart_code" if has_chart else "table_code" if has_table else "timeline_code" if has_timeline else "comparison_code" if has_comparison else "generated_background" if image_role in {"hero_background", "atmospheric_support"} else "generated_foreground" if has_image else "none",
        "secondary_visual_kind": "background_atmosphere" if has_diagram or has_chart or has_table or has_timeline or has_comparison else "decorative_pattern",
        "image_policy": "background_only" if has_diagram or has_chart or has_table or has_timeline or has_comparison or image_role in {"hero_background", "atmospheric_support"} else "foreground_contain" if has_image else "none",
        "diagram_style": "layered_architecture" if "architecture" in intent else "pipeline" if has_diagram else "none",
        "background_treatment": "grid" if has_diagram else "image_atmosphere" if has_image else "editorial_surface",
        "layout_balance": "split" if has_diagram or has_image else "left_heavy",
        "contrast_flip": contrast_flip,
    }

    return VisualTreatment(
        headline_alignment=alignment,
        headline_max_width_pct=72 if alignment == "center" else (58 + ((position % 3) * 6)),
        vertical_position="center" if is_first else ("top" if has_table or has_timeline or has_comparison or has_diagram else "center"),
        density_level=density,
        emphasis=emphasis,
        variant=variant,
        image_treatment=image_treatment,
        needs_image=has_image,
        image_role=image_role,
        image_prompt=visual_plan["image_prompt"],
        decorative_style=decorative,
        background_pattern=background_pattern,
        background_style=background_style,
        background_layers=style_background_layers,
        style_family_id=style_family_id,
        style_family={
            "id": style_family_id,
            "use_case": style_family.get("use_case"),
            "palette": style_family.get("palette"),
            "density": style_family.get("density"),
            "motion": style_family.get("motion"),
            "colors": style_palette,
            "default_grid_gap": style_family.get("default_grid_gap"),
            "texture": style_family.get("texture"),
        },
        accent_placement=(["top-right", "bottom-left", "top-left", "bottom-right"][position % 4] if alignment == "left" else "none"),
        icon_style="lucide" if has_bullets else "none",
        icon_map=icon_map,
        accent_color_use="moderate" if position % 3 == 1 else "subtle",
        gradient_angle=gradient_angle,
        overlay_opacity=0.14 if has_image else 0.08,
        entry_animation=["fade-up", "slide-in", "zoom"][position % 3],
        stagger_children=has_bullets,
        emphasis_animation="pulse" if has_stats else None,
        section_gap_multiplier=1.0,
        content_padding_multiplier=1.0,
        director_status="deterministic",
        design_adapter_refs=list(style_family.get("adapter_refs") or []),
        visual_plan=visual_plan,
    )


class DesignDirector:
    """LLM-powered visual design stage using DESIGNER_LAYOUT models."""

    def __init__(self) -> None:
        self.router: ModelRouter = get_model_router()

    async def direct_slides(
        self,
        slides: list[GeneratedSlide],
        design_tokens: dict[str, Any],
        deck_purpose: str = "",
        deck_title: str = "",
        template_id: Optional[str] = None,
        mode: str = "standard",
        project_id: Optional[str] = None,
    ) -> list[GeneratedSlide]:
        if not slides:
            return slides

        start = time.monotonic()

        # ── Standard mode: fast deterministic design (NO LLM calls) ──
        # Standard mode must be fast (<30s total). LLM design calls per
        # slide add 2-4s each, which is unacceptable. Use smart defaults
        # derived from slide intent and content type instead.
        if mode == "standard":
            for i, s in enumerate(slides):
                treatment = _deterministic_treatment(s, i, len(slides), design_tokens)
                treatment.director_status = "deterministic_standard"
                treatment.director_latency_ms = int((time.monotonic() - start) * 1000)
                s.layout_params = treatment.to_dict()
            self._enforce_rhythm(slides)
            elapsed = int((time.monotonic() - start) * 1000)
            logger.info(
                "design_director_standard_fast",
                slide_count=len(slides),
                duration_ms=elapsed,
                style_family_id=(slides[0].layout_params or {}).get("style_family_id"),
            )
            return slides

        # ── Premium mode: full LLM design treatment ──────────────────
        semaphore = asyncio.Semaphore(_director_concurrency(mode))

        async def run_directed(
            s: GeneratedSlide,
            i: int,
        ) -> VisualTreatment:
            async with semaphore:
                return await self._direct_one(
                    s,
                    design_tokens,
                    deck_purpose,
                    deck_title,
                    template_id,
                    i,
                    len(slides),
                    mode,
                    project_id,
                )

        tasks = [run_directed(s, i) for i, s in enumerate(slides)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning("design_director_slide_failed", slide_index=i, error=str(result)[:200])
                fallback = _deterministic_treatment(
                    slides[i], i, len(slides), design_tokens
                )
                fallback.director_status = "fallback_deterministic"
                fallback.design_model_attempted = TaskType.DESIGNER_LAYOUT.value
                fallback.design_fallback_reason = type(result).__name__
                fallback.director_error = str(result)[:240]
                fallback.director_latency_ms = int((time.monotonic() - start) * 1000)
                slides[i].layout_params = fallback.to_dict()
            else:
                slides[i].layout_params = result.to_dict()
        self._enforce_rhythm(slides)

        elapsed = int((time.monotonic() - start) * 1000)
        logger.info("design_director_complete", slide_count=len(slides), duration_ms=elapsed)
        return slides

    @staticmethod
    def _enforce_rhythm(slides: list[GeneratedSlide]) -> None:
        """Avoid consecutive slides sharing the same treatment signature."""
        placements = ["top-right", "bottom-left", "top-left", "bottom-right"]
        variants = ["solid", "glass", "duotone", "gradient"]
        previous = ""
        for i, slide in enumerate(slides):
            lp = slide.layout_params or {}
            signature = "|".join(str(lp.get(k, "")) for k in ("variant", "accent_placement", "emphasis"))
            if i > 0 and signature == previous:
                lp["accent_placement"] = placements[i % len(placements)]
                lp["variant"] = variants[i % len(variants)]
                lp["gradient_angle"] = (int(lp.get("gradient_angle") or 135) + 37) % 360
                slide.layout_params = lp
                signature = "|".join(str(lp.get(k, "")) for k in ("variant", "accent_placement", "emphasis"))
            previous = signature

    async def _direct_one(
        self, slide: GeneratedSlide, design_tokens: dict[str, Any],
        deck_purpose: str, deck_title: str, template_id: Optional[str],
        position: int, total: int, mode: str, project_id: Optional[str],
    ) -> VisualTreatment:
        prompt = _build_design_prompt(slide, design_tokens, deck_purpose, deck_title, template_id, position, total)
        call_start = time.monotonic()
        timeout_s, fallback_timeout_s = _director_llm_timeouts(mode)
        try:
            response = await safe_complete(
                router=self.router,
                primary_task=TaskType.DESIGNER_LAYOUT,
                fallback_task=TaskType.LAYOUT_OPTIMIZATION,
                messages=[{"role": "user", "content": prompt}],
                presentation_id=project_id,
                response_format={"type": "json_object"},
                mode=mode,
                max_tokens=800,
                temperature=0.7,
                phase=f"v4_design_director_{mode}_{slide.index}",
                timeout_s=timeout_s,
                fallback_timeout_s=fallback_timeout_s,
            )
            content = response.content if hasattr(response, 'content') else str(response)
            data = safe_json_loads(content)
            fallback_family = _deterministic_treatment(slide, position, total, design_tokens)
            model_used = str(getattr(response, "model", "") or "unknown")
            provider_used = getattr(response, "provider", None)
            latency_ms = int(getattr(response, "latency_ms", 0) or ((time.monotonic() - call_start) * 1000))
            needs_image = bool(data.get("needs_image", fallback_family.needs_image))
            image_role = str(data.get("image_role") or fallback_family.image_role or "none")
            image_prompt = str(data.get("image_prompt") or fallback_family.image_prompt or "").strip() or None
            gradient_angle = int(data.get("gradient_angle", fallback_family.gradient_angle) or fallback_family.gradient_angle)
            background_style = data.get("background_style") or fallback_family.background_style
            background_layers = (
                data.get("background_layers")
                if isinstance(data.get("background_layers"), list) and data.get("background_layers")
                else _dynamic_background_layers(
                    background_style=background_style,
                    style_family=fallback_family.style_family,
                    gradient_angle=gradient_angle,
                    needs_image=needs_image,
                )
            )
            visual_plan = {
                **fallback_family.visual_plan,
                **(data.get("visual_plan") if isinstance(data.get("visual_plan"), dict) else {}),
                "needs_image": needs_image,
                "image_role": image_role,
                "image_prompt": image_prompt,
                "safe_text_region": data.get("safe_text_region") or fallback_family.visual_plan.get("safe_text_region"),
                "scrim_strategy": data.get("scrim_strategy") or fallback_family.visual_plan.get("scrim_strategy"),
                "background_strategy": background_style,
                "primary_visual_kind": data.get("primary_visual_kind") or fallback_family.visual_plan.get("primary_visual_kind"),
                "secondary_visual_kind": data.get("secondary_visual_kind") or fallback_family.visual_plan.get("secondary_visual_kind"),
                "image_policy": data.get("image_policy") or fallback_family.visual_plan.get("image_policy"),
                "diagram_style": data.get("diagram_style") or fallback_family.visual_plan.get("diagram_style"),
                "background_treatment": data.get("background_treatment") or fallback_family.visual_plan.get("background_treatment"),
                "layout_balance": data.get("layout_balance") or fallback_family.visual_plan.get("layout_balance"),
            }
            return VisualTreatment(
                headline_alignment=data.get("headline_alignment", "left"),
                headline_max_width_pct=data.get("headline_max_width_pct", 65),
                vertical_position=data.get("vertical_position", "center"),
                density_level=data.get("density_level", "balanced"),
                emphasis=data.get("emphasis", "typography"),
                variant=data.get("variant", "solid"),
                image_treatment=data.get("image_treatment", "gradient-scrim"),
                needs_image=needs_image,
                image_role=image_role,
                image_prompt=image_prompt,
                decorative_style=data.get("decorative_style", "minimal"),
                background_pattern=data.get("background_pattern"),
                background_style=background_style,
                background_layers=background_layers,
                style_family_id=fallback_family.style_family_id,
                style_family=fallback_family.style_family,
                accent_placement=data.get("accent_placement", "top-left"),
                icon_style=data.get("icon_style", "lucide"),
                icon_map=data.get("icon_map", []),
                accent_color_use=data.get("accent_color_use", "subtle"),
                gradient_angle=gradient_angle,
                overlay_opacity=data.get("overlay_opacity", 0.15),
                entry_animation=data.get("entry_animation", "fade-up"),
                stagger_children=data.get("stagger_children", True),
                emphasis_animation=data.get("emphasis_animation"),
                section_gap_multiplier=data.get("section_gap_multiplier", 1.0),
                content_padding_multiplier=data.get("content_padding_multiplier", 1.0),
                design_model_attempted=TaskType.DESIGNER_LAYOUT.value,
                design_model_used=model_used,
                design_provider_used=str(provider_used) if provider_used else None,
                director_status="llm_success",
                director_latency_ms=latency_ms,
                design_tokens_used=int(getattr(response, "tokens_used", 0) or 0),
                design_adapter_refs=fallback_family.design_adapter_refs,
                visual_plan=visual_plan,
            )
        except Exception as e:
            logger.warning("design_director_llm_failed", slide_index=slide.index, error=str(e)[:200])
            fallback = _deterministic_treatment(slide, position, total, design_tokens)
            fallback.director_status = "fallback_deterministic"
            fallback.design_model_attempted = TaskType.DESIGNER_LAYOUT.value
            fallback.design_fallback_reason = type(e).__name__
            fallback.director_error = str(e)[:240]
            fallback.director_latency_ms = int((time.monotonic() - call_start) * 1000)
            return fallback


def _build_design_prompt(
    slide: GeneratedSlide, design_tokens: dict[str, Any],
    deck_purpose: str, deck_title: str, template_id: Optional[str],
    position: int, total: int,
) -> str:
    palette = design_tokens.get("palette", {})
    typography = design_tokens.get("typography", {})
    visual_direction = design_tokens.get("visual_direction", "minimal_dark")
    style_family = design_tokens.get("style_family", "modern_professional")
    style_family_contract = style_family_from_tokens(design_tokens)
    heading_cfg = typography.get("heading", "Inter") if isinstance(typography, dict) else "Inter"
    body_cfg = typography.get("body", "Inter") if isinstance(typography, dict) else "Inter"
    heading_font = heading_cfg.get("family", "Inter") if isinstance(heading_cfg, dict) else str(heading_cfg or "Inter")
    body_font = body_cfg.get("family", "Inter") if isinstance(body_cfg, dict) else str(body_cfg or "Inter")

    has_image = _slide_wants_image(slide)
    image_role = _image_role_for_slide(slide) if has_image else "none"
    image_prompt = _image_prompt_for_slide(slide) if has_image else ""
    has_chart = bool(slide.chart and slide.chart.get("data"))
    has_stats = bool(slide.stat_blocks)
    has_bullets = bool(slide.bullets)
    has_quote = bool(slide.quote and slide.quote.get("text"))
    has_team = bool(slide.team_members)
    has_timeline = bool(slide.timeline)
    has_comparison = bool(slide.comparison)
    has_diagram = bool(slide.diagram)
    has_table = bool(slide.table)

    content_type = "text"
    if has_chart: content_type = "chart"
    elif has_table: content_type = "table"
    elif has_timeline: content_type = "timeline"
    elif has_comparison: content_type = "comparison"
    elif has_diagram: content_type = "diagram"
    elif has_stats: content_type = "stats"
    elif has_image: content_type = "image_text"
    elif has_quote: content_type = "quote"
    elif has_team: content_type = "team"
    elif has_bullets: content_type = "features"

    template_context = ""
    if template_id:
        try:
            from app.services.v4.template_engine import TemplateEngine

            template = TemplateEngine().get(template_id)
            if template:
                kit_sequence = [
                    str(z.get("kit_component") or "")
                    for z in template.layout_structure.get("zones", [])
                    if isinstance(z, dict) and z.get("kit_component")
                ]
                template_context = (
                    f"\nTEMPLATE: {template.name} ({template.category})\n"
                    f"Selected zone: {getattr(slide, 'template_zone_id', None) or 'auto'}; "
                    f"preferred kit: {getattr(slide, 'template_kit_component', None) or 'auto'}\n"
                    f"Deck rhythm kits: {', '.join(kit_sequence[:12])}\n"
                    "Use this as visual rhythm guidance. Do not display template labels.\n"
                )
        except Exception:
            template_context = f"\nTEMPLATE: {template_id}\n"

    is_first = position == 0
    is_last = position == total - 1

    return f"""You are a world-class presentation designer at a top agency. Design visual treatment for ONE slide.

DESIGN SYSTEM: direction={visual_direction}, style={style_family}
Colors: primary={palette.get('primary','#3B82F6')}, accent={palette.get('accent','#F59E0B')}, bg={palette.get('background','#0F172A')}
Fonts: heading={heading_font}, body={body_font}
STYLE FAMILY CONTRACT: id={style_family_contract.get('id')}, background_style={style_family_contract.get('default_background_style')}, texture={style_family_contract.get('texture')}
{template_context}

SLIDE: position={position+1}/{total} ({'opener' if is_first else 'closer' if is_last else 'body'}), intent={slide.intent}, content_type={content_type}, has_image={has_image}
IMAGE CONTRACT: needs_image={has_image}, image_role={image_role}, image_prompt="{image_prompt[:180]}"
Headline: "{slide.headline[:120]}"

DESIGN THIS SLIDE. Output JSON only. Think: what makes this slide feel CRAFTED, not templated?

{{
    "headline_alignment": "left|center|right",
    "headline_max_width_pct": 40-90,
    "vertical_position": "top|center|bottom",
    "density_level": "sparse|balanced|dense",
    "emphasis": "typography|image|stats|quote|mixed",
    "variant": "solid|gradient|image|glass|duotone",
    "image_treatment": "full-bleed|masked|duotone|gradient-scrim|none",
    "needs_image": true/false,
    "image_role": "hero_background|split_visual|atmospheric_support|none",
    "image_prompt": null or "visual prompt for the image generator",
    "primary_visual_kind": "none|generated_background|generated_foreground|diagram_code|chart_code|table_code|timeline_code|comparison_code|screenshot_asset|user_asset",
    "secondary_visual_kind": "none|background_atmosphere|decorative_pattern|icon_set",
    "image_policy": "none|background_only|foreground_contain|foreground_cover|user_asset_only",
    "diagram_style": "none|pipeline|radial_map|swimlane|matrix|layered_architecture|network_graph|bento_flow",
    "background_treatment": "solid|mesh|grid|image_atmosphere|duotone|editorial_surface|brand_hero",
    "layout_balance": "left_heavy|right_heavy|centered|split|visual_dominant",
    "decorative_style": "minimal|geometric|organic|tech|luxury|bold",
    "background_pattern": null or "dots|grid|waves|gradient-mesh|noise",
    "background_style": "brand-hero|data-surface|contrast-surface|editorial-clean|image-led|mesh-gradient|cyber-grid|luxury-metallic",
    "background_layers": [{{"type":"linear-gradient|radial-gradient|grid|scrim|image","opacity":0.0-1.0}}],
    "safe_text_region": "left|right|center|top|bottom|opposite-image",
    "scrim_strategy": "none|targeted-text-region|full-gradient|panel-behind-text",
    "accent_placement": "top-left|top-right|bottom-left|bottom-right|none",
    "icon_style": "lucide|custom|none",
    "icon_map": ["IconName1","IconName2",...],
    "accent_color_use": "subtle|moderate|bold|none",
    "gradient_angle": 0-360,
    "overlay_opacity": 0.0-0.5,
    "entry_animation": "fade-up|slide-in|zoom|none",
    "stagger_children": true/false,
    "emphasis_animation": null or "pulse|glow|float",
    "section_gap_multiplier": 0.7-1.5,
    "content_padding_multiplier": 0.8-1.3
}}

RULES:
- Title/cover slides: bold typography, centered or left-aligned, gradient or image variant
- Stats/metrics: big numbers, stat emphasis, sparse density
- Features/bullets: icon_map with relevant Lucide icons, glass or solid variant
- Team: centered, balanced density, subtle accents
- Chart/data: emphasis on the data, clean backgrounds
- Closing/thanks: bold, centered, image variant if image available
- NEVER use the same treatment for consecutive slides — vary rhythm
- Match decorative_style to the visual_direction mood
- If content_type is diagram/chart/table/timeline/comparison, use the matching *_code primary_visual_kind.
- Do NOT use generated_foreground together with diagram/chart/table/timeline/comparison.
- Generated images must never contain readable text, labels, dashboards, boxes, or diagram labels.
- For diagram content, choose a diagram_style and use image_policy=background_only or none."""
