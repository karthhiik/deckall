"""Deck-level visual rhythm enforcement for Server4 slides."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Optional

from app.services.v4.design_contract_v3 import background_signature_for_layers, resolve_design_contract_v3
from app.services.v4.style_families import style_family_palette
from app.services.v4.visual_contract import apply_visual_contract

_CATALOG_AVOID_PROMPTS = (
    "avoid AI-purple/pink gradients",
    "avoid neon color accents",
    "avoid harsh shadows",
    "avoid generic emoji icon language",
)

_BACKGROUND_ROTATION = (
    "editorial_surface",
    "grid",
    "mesh",
    "duotone",
    "brand_hero",
)
_BACKGROUND_STRATEGY_ROTATION = (
    "title_hero_image",
    "evidence_dark",
    "evidence_light",
    "process_blueprint",
    "data_room",
    "minimal_executive",
    "material_gradient",
    "premium_dark",
)
_STRATEGY_TO_TREATMENT = {
    "title_hero_image": "image_atmosphere",
    "evidence_dark": "editorial_surface",
    "evidence_light": "editorial_surface",
    "process_blueprint": "grid",
    "data_room": "grid",
    "minimal_executive": "solid",
    "material_gradient": "mesh",
    "premium_dark": "duotone",
}


class VisualDensity(Enum):
    """Visual density levels for slides."""

    SPARSE = "sparse"
    BALANCED = "balanced"
    DENSE = "dense"
    MAXIMAL = "maximal"


class LayoutPattern(Enum):
    """Layout pattern archetypes for rhythm planning."""

    HERO = "hero"
    SPLIT_LEFT = "split_left"
    SPLIT_RIGHT = "split_right"
    CENTERED = "centered"
    GRID = "grid"
    FULL_BLEED = "full_bleed"
    TYPOGRAPHY = "typography"
    DATA = "data"


@dataclass
class SlideRhythmProfile:
    """Visual rhythm profile for a single slide."""

    index: int
    density: VisualDensity
    pattern: LayoutPattern
    spacing_level: float
    visual_weight: float
    has_image: bool
    has_chart: bool
    has_data: bool


@dataclass
class DeckRhythmPlan:
    """Visual rhythm plan for the entire deck."""

    slides: list[SlideRhythmProfile] = field(default_factory=list)
    spacing_scale: list[float] = field(default_factory=list)
    pattern_sequence: list[LayoutPattern] = field(default_factory=list)
    density_curve: list[VisualDensity] = field(default_factory=list)

    def get_slide_profile(self, index: int) -> Optional[SlideRhythmProfile]:
        for profile in self.slides:
            if profile.index == index:
                return profile
        return None

    def get_recommended_pattern(self, index: int, slide_intent: str) -> LayoutPattern:
        if index < len(self.pattern_sequence):
            return self.pattern_sequence[index]
        return VisualRhythmEngine()._select_pattern(
            intent=slide_intent,
            index=index,
            total_slides=max(index + 1, len(self.pattern_sequence)),
            previous_profiles=self.slides,
        )


class VisualRhythmEngine:
    """Plans and validates visual rhythm across slides."""

    def __init__(self) -> None:
        self._spacing_scale = [1.0, 0.8, 1.2, 1.0, 0.9, 1.1, 1.0]

    def plan_deck_rhythm(self, slide_intents: list[str], total_slides: int) -> DeckRhythmPlan:
        plan = DeckRhythmPlan()
        for index, intent in enumerate(slide_intents):
            profile = self._plan_slide_rhythm(
                index=index,
                intent=intent,
                total_slides=total_slides,
                previous_profiles=plan.slides,
            )
            plan.slides.append(profile)
            plan.pattern_sequence.append(profile.pattern)
            plan.density_curve.append(profile.density)
        plan.spacing_scale = self._calculate_spacing_scale(plan.density_curve)
        return plan

    def _plan_slide_rhythm(
        self,
        *,
        index: int,
        intent: str,
        total_slides: int,
        previous_profiles: list[SlideRhythmProfile],
    ) -> SlideRhythmProfile:
        density = self._infer_density_from_intent(intent)
        pattern = self._select_pattern(intent, index, total_slides, previous_profiles)
        spacing_level = self._calculate_spacing_level(index, density)
        visual_weight = self._calculate_visual_weight(density, pattern)
        intent_lower = intent.lower()
        has_chart = any(term in intent_lower for term in ("chart", "data", "metric", "number"))
        return SlideRhythmProfile(
            index=index,
            density=density,
            pattern=pattern,
            spacing_level=spacing_level,
            visual_weight=visual_weight,
            has_image="image" in intent_lower or index == 0,
            has_chart=has_chart,
            has_data=has_chart,
        )

    def _infer_density_from_intent(self, intent: str) -> VisualDensity:
        intent_lower = intent.lower()
        if any(term in intent_lower for term in ("cover", "hero")):
            return VisualDensity.SPARSE
        if any(term in intent_lower for term in ("financial", "projection")):
            return VisualDensity.MAXIMAL
        if any(term in intent_lower for term in ("chart", "data", "table")):
            return VisualDensity.DENSE
        return VisualDensity.BALANCED

    def _select_pattern(
        self,
        intent: str,
        index: int,
        total_slides: int,
        previous_profiles: list[SlideRhythmProfile],
    ) -> LayoutPattern:
        intent_lower = intent.lower()
        if any(term in intent_lower for term in ("cover", "hero")):
            return LayoutPattern.HERO
        if any(term in intent_lower for term in ("chart", "data", "metric")):
            return LayoutPattern.DATA
        if any(term in intent_lower for term in ("grid", "feature")):
            return LayoutPattern.GRID
        if "image" in intent_lower:
            return LayoutPattern.FULL_BLEED
        if any(term in intent_lower for term in ("quote", "testimonial")):
            return LayoutPattern.CENTERED
        if any(term in intent_lower for term in ("typography", "mission")):
            return LayoutPattern.TYPOGRAPHY
        return LayoutPattern.SPLIT_LEFT if index % 2 == 0 else LayoutPattern.SPLIT_RIGHT

    def _calculate_spacing_level(self, index: int, density: VisualDensity) -> float:
        density_spacing = {
            VisualDensity.SPARSE: 1.2,
            VisualDensity.BALANCED: 1.0,
            VisualDensity.DENSE: 0.8,
            VisualDensity.MAXIMAL: 0.6,
        }
        return density_spacing.get(density, 1.0) * self._spacing_scale[index % len(self._spacing_scale)]

    def _calculate_visual_weight(self, density: VisualDensity, pattern: LayoutPattern) -> float:
        density_weight = {
            VisualDensity.SPARSE: 0.3,
            VisualDensity.BALANCED: 0.5,
            VisualDensity.DENSE: 0.7,
            VisualDensity.MAXIMAL: 0.9,
        }
        pattern_weight = {
            LayoutPattern.HERO: 0.8,
            LayoutPattern.FULL_BLEED: 0.9,
            LayoutPattern.DATA: 0.7,
            LayoutPattern.GRID: 0.6,
            LayoutPattern.SPLIT_LEFT: 0.5,
            LayoutPattern.SPLIT_RIGHT: 0.5,
            LayoutPattern.CENTERED: 0.4,
            LayoutPattern.TYPOGRAPHY: 0.3,
        }
        return min(1.0, density_weight.get(density, 0.5) + pattern_weight.get(pattern, 0.0) * 0.2)

    def _calculate_spacing_scale(self, density_curve: list[VisualDensity]) -> list[float]:
        return [
            {
                VisualDensity.SPARSE: 1.2,
                VisualDensity.BALANCED: 1.0,
                VisualDensity.DENSE: 0.8,
                VisualDensity.MAXIMAL: 0.6,
            }.get(density, 1.0)
            for density in density_curve
        ]

    def validate_rhythm(self, plan: DeckRhythmPlan) -> dict[str, Any]:
        warnings: list[str] = []
        if plan.pattern_sequence:
            pattern_counts: dict[LayoutPattern, int] = {}
            for pattern in plan.pattern_sequence:
                pattern_counts[pattern] = pattern_counts.get(pattern, 0) + 1
            for pattern, count in pattern_counts.items():
                if count > len(plan.pattern_sequence) * 0.5:
                    warnings.append(f"Pattern {pattern.value} used in {count}/{len(plan.pattern_sequence)} slides")
        density_values = [density.value for density in plan.density_curve]
        if density_values and len(set(density_values)) == 1:
            warnings.append("All slides have same density - consider varying for visual interest")
        pattern_diversity = len(set(plan.pattern_sequence)) / len(plan.pattern_sequence) if plan.pattern_sequence else 1
        density_diversity = len(set(density_values)) / len(density_values) if density_values else 1
        return {
            "valid": True,
            "issues": [],
            "warnings": warnings,
            "pattern_diversity": pattern_diversity,
            "density_diversity": density_diversity,
        }


def plan_deck_visual_rhythm(slide_intents: list[str]) -> DeckRhythmPlan:
    """Convenience function to plan visual rhythm for a deck."""

    engine = VisualRhythmEngine()
    return engine.plan_deck_rhythm(slide_intents, len(slide_intents))


def get_slide_spacing_multiplier(
    slide_index: int,
    rhythm_plan: Optional[DeckRhythmPlan] = None,
) -> float:
    """Get spacing multiplier for a specific slide."""

    if rhythm_plan and slide_index < len(rhythm_plan.spacing_scale):
        return rhythm_plan.spacing_scale[slide_index]
    engine = VisualRhythmEngine()
    return engine._spacing_scale[slide_index % len(engine._spacing_scale)]


def catalog_anti_pattern_prompt_suffix(design_tokens: Optional[dict[str, Any]] = None) -> str:
    """Return image prompt avoid-list guidance from the active style catalog.

    This is kept as a compatibility API for the image generator. The newer
    rhythm pass below handles deck-level variation, while this suffix prevents
    generated imagery from drifting back into known weak visual tropes.
    """

    tokens = design_tokens if isinstance(design_tokens, dict) else {}
    recommendation = tokens.get("catalog_recommendation")
    style = recommendation.get("style_family") if isinstance(recommendation, dict) else {}
    anti_patterns = style.get("anti_patterns") if isinstance(style, dict) else None
    avoid = list(_CATALOG_AVOID_PROMPTS)
    if isinstance(anti_patterns, list):
        avoid.extend(str(item).strip() for item in anti_patterns if str(item).strip())
    return "; ".join(dict.fromkeys(avoid))


def _style_palette(lp: Mapping[str, Any]) -> dict[str, str]:
    style_family = lp.get("style_family") if isinstance(lp.get("style_family"), Mapping) else {}
    palette = style_family_palette(style_family)
    style_palette = lp.get("style_family_palette") if isinstance(lp.get("style_family_palette"), Mapping) else {}
    return {
        **palette,
        **{str(k): str(v) for k, v in style_palette.items() if str(v).strip()},
    }


def _strategy_for_slide(slide: Any, index: int, total: int, lp: Mapping[str, Any]) -> str:
    intent = str(getattr(slide, "intent", "") or "").lower()
    layout = str(getattr(slide, "layout", "") or "").lower()
    if index == 0 or any(term in intent for term in ("title", "cover", "hero", "vision")):
        return "title_hero_image"
    if any(term in intent for term in ("process", "how", "workflow", "architecture")) or layout in {"diagram", "process"}:
        return "process_blueprint"
    if any(term in intent for term in ("comparison", "compet")) or layout == "comparison":
        return "evidence_light"
    if any(term in intent for term in ("data", "metric", "traction", "financial", "market")) or getattr(slide, "chart", None):
        return "data_room"
    if index == total - 1 or any(term in intent for term in ("ask", "closing", "next")):
        return "minimal_executive"
    if index % 4 == 1:
        return "material_gradient"
    if index % 4 == 2:
        return "premium_dark"
    return "evidence_dark"


def _layers_for_strategy(strategy: str, index: int, lp: Mapping[str, Any]) -> list[dict[str, Any]]:
    palette = _style_palette(lp)
    background = palette.get("background") or "#0B1020"
    surface = palette.get("surface") or "#111827"
    primary = palette.get("primary") or "#38BDF8"
    accent = palette.get("accent") or "#A3E635"
    angle = 110 + ((index * 23) % 120)
    if strategy == "title_hero_image":
        return [
            {"type": "radial-gradient", "at": "18% 24%", "color": primary, "opacity": 0.26 + (index % 2) * 0.06},
            {"type": "radial-gradient", "at": "82% 78%", "color": accent, "opacity": 0.16},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.18},
            {"type": "linear-gradient", "angle": angle, "from": background, "to": surface, "opacity": 1.0},
        ]
    if strategy == "process_blueprint":
        return [
            {"type": "linear-gradient", "angle": angle, "from": background, "to": surface, "opacity": 1.0},
            {"type": "grid", "color": primary, "opacity": 0.045, "size": 56 + (index % 3) * 8},
        ]
    if strategy == "evidence_light":
        return [
            {"type": "linear-gradient", "angle": angle, "from": "#F8FAFC", "to": "#E8EEF7", "opacity": 1.0},
            {"type": "grid", "color": "#94A3B8", "opacity": 0.035, "size": 64},
        ]
    if strategy == "data_room":
        return [
            {"type": "linear-gradient", "angle": angle, "from": background, "to": surface, "opacity": 1.0},
            {"type": "grid", "color": accent, "opacity": 0.05, "size": 44},
            {"type": "radial-gradient", "at": "82% 80%", "color": accent, "opacity": 0.14},
        ]
    if strategy == "minimal_executive":
        return [
            {"type": "linear-gradient", "angle": angle, "from": surface, "to": background, "opacity": 1.0},
        ]
    if strategy == "material_gradient":
        return [
            {"type": "radial-gradient", "at": "24% 22%", "color": primary, "opacity": 0.28},
            {"type": "radial-gradient", "at": "82% 78%", "color": accent, "opacity": 0.18},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.15},
            {"type": "linear-gradient", "angle": angle, "from": background, "to": surface, "opacity": 1.0},
        ]
    if strategy == "premium_dark":
        return [
            {"type": "linear-gradient", "angle": angle, "from": "#050914", "to": background, "opacity": 1.0},
            {"type": "radial-gradient", "at": "78% 18%", "color": primary, "opacity": 0.2},
            {"type": "edge-vignette", "color": "#000000", "opacity": 0.16},
        ]
    return [
        {"type": "linear-gradient", "angle": angle, "from": background, "to": surface, "opacity": 1.0},
    ]


def apply_visual_rhythm(slides: list[Any]) -> dict[str, Any]:
    """Avoid monotonous deck styling while preserving each slide contract."""

    treatment_counts: dict[str, int] = {}
    strategy_counts: dict[str, int] = {}
    layout_counts: dict[str, int] = {}
    repeated_repairs = 0
    previous = ""
    previous_signature = ""
    signature_streak = 0
    streak = 0

    for index, slide in enumerate(slides):
        lp = getattr(slide, "layout_params", None)
        if not isinstance(lp, dict) or not isinstance(lp.get("visual_contract"), dict):
            apply_visual_contract(slide, source="rhythm_prepass")
            lp = getattr(slide, "layout_params", {}) if isinstance(getattr(slide, "layout_params", {}), dict) else {}
        contract = dict(lp.get("visual_contract") or {})
        total = len(slides)
        strategy = str(lp.get("deck_background_strategy") or _strategy_for_slide(slide, index, total, lp))
        if strategy_counts.get(strategy, 0) >= 4:
            strategy = _BACKGROUND_STRATEGY_ROTATION[index % len(_BACKGROUND_STRATEGY_ROTATION)]
        treatment = _STRATEGY_TO_TREATMENT.get(strategy, str(contract.get("background_treatment") or "editorial_surface"))
        layers = _layers_for_strategy(strategy, index, lp)
        signature = background_signature_for_layers(
            layers,
            style_family_id=str(lp.get("style_family_id") or ""),
            palette_id=str(lp.get("palette_id") or ""),
        )
        if signature and signature == previous_signature:
            signature_streak += 1
        else:
            signature_streak = 1
        if signature_streak > 2:
            strategy = _BACKGROUND_STRATEGY_ROTATION[(index + repeated_repairs + 1) % len(_BACKGROUND_STRATEGY_ROTATION)]
            treatment = _STRATEGY_TO_TREATMENT.get(strategy, treatment)
            layers = _layers_for_strategy(strategy, index + repeated_repairs + 1, lp)
            signature = background_signature_for_layers(
                layers,
                style_family_id=str(lp.get("style_family_id") or ""),
                palette_id=str(lp.get("palette_id") or ""),
            )
            repeated_repairs += 1
            signature_streak = 1
        if treatment == previous:
            streak += 1
        else:
            streak = 1
        if streak > 2:
            treatment = _BACKGROUND_ROTATION[index % len(_BACKGROUND_ROTATION)]
            strategy = _BACKGROUND_STRATEGY_ROTATION[index % len(_BACKGROUND_STRATEGY_ROTATION)]
            layers = _layers_for_strategy(strategy, index, lp)
            signature = background_signature_for_layers(
                layers,
                style_family_id=str(lp.get("style_family_id") or ""),
                palette_id=str(lp.get("palette_id") or ""),
            )
            contract["background_treatment"] = treatment
            contract["rhythm_repair"] = "rotated_repeated_background_treatment"
            lp["background_treatment"] = treatment
            lp["visual_contract"] = contract
            repeated_repairs += 1
            streak = 1
        contract["background_treatment"] = treatment
        lp["background_treatment"] = treatment
        lp["background_style"] = treatment
        lp["background_layers"] = layers
        lp["deck_background_strategy"] = strategy
        lp["background_signature"] = signature
        lp["visual_contract"] = contract
        setattr(slide, "layout_params", lp)
        design_contract = resolve_design_contract_v3(slide, source="visual_rhythm")
        design_contract["deck_background_strategy"] = strategy
        lp["design_contract_v3"] = design_contract
        lp["design_contract"] = design_contract
        lp["visual_owner"] = design_contract.get("visual_owner")
        setattr(slide, "layout_params", lp)
        previous = treatment
        previous_signature = signature
        treatment_counts[treatment] = treatment_counts.get(treatment, 0) + 1
        strategy_counts[strategy] = strategy_counts.get(strategy, 0) + 1
        layout = str(getattr(slide, "layout", "") or "auto")
        layout_counts[layout] = layout_counts.get(layout, 0) + 1

    return {
        "schema_version": "deck-visual-rhythm.v2",
        "slide_count": len(slides),
        "background_treatments": treatment_counts,
        "background_strategies": strategy_counts,
        "layout_families": layout_counts,
        "repeated_background_repairs": repeated_repairs,
        "status": "valid" if repeated_repairs == 0 else "repaired",
    }
