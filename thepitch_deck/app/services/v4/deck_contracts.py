"""Deterministic V4 presentation-generation contracts.

This module formalizes the first production slice of the advanced slide
architecture plan:

* deck-level Presentation AST / slide-spec contract
* normalized constraint-solved layout regions
* per-slide QA / repair policy
* deck health summary composed from existing gates

It intentionally does not call LLMs, search APIs, image APIs, or paid
services. Every value is derived from the already-generated slides,
skeleton, design tokens, trust data, and local quality gates.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from app.services.v4.presentation_ast import (
    PAST_SCHEMA_VERSION,
    build_deck_presentation_ast,
    build_slide_presentation_ast,
)
from app.services.v4.presentation_solver import (
    CONSTRAINT_LAYOUT_SCHEMA_VERSION,
    solve_presentation_ast_to_constraint_layout,
)

try:  # pragma: no cover - fallback is tested through behavior, not import state.
    import kiwisolver as kiwi
except Exception:  # noqa: BLE001
    kiwi = None  # type: ignore[assignment]


SCHEMA_VERSION = 2
CONTRACT_KIND = "barise.v4.presentation_generation_contract"


@dataclass(frozen=True)
class DensityBudget:
    tier: str
    headline_chars: int
    subheadline_chars: int
    body_chars: int
    bullet_count: int
    stat_count: int
    visual_slots: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AssetRequirements:
    needs_image: bool
    needs_chart: bool
    needs_table: bool
    needs_timeline: bool
    needs_diagram: bool
    needs_icon_set: bool
    saliency_policy: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RepairPolicy:
    allowed_actions: list[str]
    blocked_actions: list[str]
    escalation: str
    max_display_repairs: int
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SlideSpec:
    schema_version: int
    slide_index: int
    intent: str
    purpose: str
    layout_hint: str
    narrative_role: str
    density_budget: DensityBudget
    asset_requirements: AssetRequirements
    evidence_requirements: dict[str, Any]
    repair_policy: RepairPolicy

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["density_budget"] = self.density_budget.to_dict()
        data["asset_requirements"] = self.asset_requirements.to_dict()
        data["repair_policy"] = self.repair_policy.to_dict()
        return data


@dataclass(frozen=True)
class LayoutAstNode:
    id: str
    role: str
    source_field: str
    frame: dict[str, float]
    constraints: list[str]
    content_summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class LayoutAst:
    schema_version: int
    slide_index: int
    layout: str
    solver: dict[str, Any]
    safe_area: dict[str, float]
    nodes: list[LayoutAstNode]
    contrast_policy: dict[str, Any]
    motion_policy: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["nodes"] = [node.to_dict() for node in self.nodes]
        return data


def attach_generation_contract(
    *,
    slides: Sequence[Any],
    skeleton: Any | None,
    design_tokens: Mapping[str, Any] | None = None,
    purpose: str = "",
    mode: str = "standard",
    trust_data: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[int, dict[str, Any]]]:
    """Attach specs, ASTs, and QA contracts to GeneratedSlide objects."""

    skeleton_by_index = _skeleton_by_index(skeleton)
    slide_contracts: dict[int, dict[str, Any]] = {}
    slide_specs: list[dict[str, Any]] = []
    asts: list[dict[str, Any]] = []
    presentation_asts: list[dict[str, Any]] = []
    constraint_layouts: list[dict[str, Any]] = []

    for position, slide in enumerate(slides):
        index = _slide_index(slide, position)
        skeleton_slide = skeleton_by_index.get(index)
        spec = build_slide_spec(
            slide=slide,
            skeleton_slide=skeleton_slide,
            position=position,
            total=len(slides),
            purpose=purpose,
            mode=mode,
            trust_data=trust_data or {},
        )
        layout_ast = build_layout_ast(
            slide=slide,
            slide_spec=spec,
            design_tokens=design_tokens or {},
        )
        spec_doc = spec.to_dict()
        ast_doc = layout_ast.to_dict()
        presentation_ast = build_slide_presentation_ast(
            slide=slide,
            slide_spec=spec_doc,
            layout_ast=ast_doc,
            design_tokens=design_tokens or {},
        )
        presentation_ast_doc = presentation_ast.to_dict()
        constraint_layout = solve_presentation_ast_to_constraint_layout(
            presentation_ast=presentation_ast_doc,
            slide_spec=spec_doc,
            layout_ast=ast_doc,
            design_tokens=design_tokens or {},
        )
        qa_contract = build_slide_qa_contract(slide=slide, slide_spec=spec, layout_ast=layout_ast)
        contract_doc = {
            "schema_version": SCHEMA_VERSION,
            "slide_spec": spec_doc,
            "layout_ast": ast_doc,
            "presentation_ast": presentation_ast_doc,
            "constraint_layout": constraint_layout,
            "qa_contract": qa_contract,
        }
        slide_contracts[index] = contract_doc
        slide_specs.append(spec_doc)
        asts.append(ast_doc)
        presentation_asts.append(presentation_ast_doc)
        constraint_layouts.append(constraint_layout)

        setattr(slide, "slide_spec", spec_doc)
        setattr(slide, "layout_ast", ast_doc)
        setattr(slide, "presentation_ast", presentation_ast_doc)
        setattr(slide, "constraint_layout", constraint_layout)
        setattr(slide, "qa_contract", qa_contract)
        raw = getattr(slide, "raw", None)
        if isinstance(raw, dict):
            raw["generation_contract"] = {
                "schema_version": SCHEMA_VERSION,
                "contract_kind": CONTRACT_KIND,
                "slide_spec": spec_doc,
                "layout_ast": ast_doc,
                "presentation_ast": presentation_ast_doc,
                "constraint_layout": constraint_layout,
                "qa_contract": qa_contract,
            }

    deck_presentation_ast = build_deck_presentation_ast(
        title=_text(getattr(skeleton, "title", "")),
        purpose=_text(purpose),
        mode=_text(mode),
        slides=presentation_asts,
        design_tokens=design_tokens or {},
    ).to_dict()
    deck_spec = {
        "schema_version": SCHEMA_VERSION,
        "contract_kind": CONTRACT_KIND,
        "presentation_ast_schema_version": PAST_SCHEMA_VERSION,
        "constraint_layout_schema_version": CONSTRAINT_LAYOUT_SCHEMA_VERSION,
        "title": _text(getattr(skeleton, "title", "")),
        "purpose": _text(purpose),
        "mode": _text(mode),
        "narrative_arc": _text(getattr(skeleton, "narrative_arc", "")),
        "slide_count": len(slides),
        "design_token_fingerprint": _design_token_fingerprint(design_tokens or {}),
        "solver": {
            "engine": "kiwisolver" if kiwi is not None else "deterministic_fallback",
            "coordinate_space": "normalized_16_9",
            "units": "ratio",
        },
        "slides": slide_specs,
        "layout_ast": asts,
        "presentation_ast": deck_presentation_ast,
        "constraint_layout": constraint_layouts,
    }
    return deck_spec, slide_contracts


def build_slide_spec(
    *,
    slide: Any,
    skeleton_slide: Any | None,
    position: int,
    total: int,
    purpose: str,
    mode: str,
    trust_data: Mapping[str, Any],
) -> SlideSpec:
    layout_hint = _text(
        _get(skeleton_slide, "layout_hint")
        or _get(slide, "layout")
        or "auto"
    )
    intent = _text(_get(slide, "intent") or _get(skeleton_slide, "intent"))
    density = _text(_get(slide, "density_target") or _get(skeleton_slide, "density_target") or "medium")
    citations = _list(_get(slide, "citations"))
    required_evidence = _list(_get(skeleton_slide, "evidence_refs"))
    role = _narrative_role(position=position, total=total, intent=intent)
    assets = AssetRequirements(
        needs_image=bool(_get(slide, "image_prompt") or _get(slide, "image_url") or "image" in layout_hint),
        needs_chart=bool(_get(slide, "chart") or "chart" in layout_hint or "stat" in layout_hint),
        needs_table=bool(_get(slide, "table") or "table" in layout_hint),
        needs_timeline=bool(_get(slide, "timeline") or "timeline" in layout_hint),
        needs_diagram=bool(_get(slide, "diagram") or "diagram" in layout_hint or "process" in layout_hint),
        needs_icon_set=bool(_list(_get(slide, "icons")) or "grid" in layout_hint),
        saliency_policy=_saliency_policy(slide=slide, layout_hint=layout_hint),
    )
    return SlideSpec(
        schema_version=SCHEMA_VERSION,
        slide_index=_slide_index(slide, position),
        intent=intent,
        purpose=_text(_get(slide, "purpose") or _get(skeleton_slide, "purpose") or purpose),
        layout_hint=layout_hint,
        narrative_role=role,
        density_budget=_density_budget(density=density, slide=slide, layout_hint=layout_hint),
        asset_requirements=assets,
        evidence_requirements={
            "required_refs": required_evidence,
            "citation_count": len(citations),
            "has_verified_citations": _has_verified_citations(slide, trust_data),
            "numeric_claim_policy": "cite_or_mark_founder_narrative",
        },
        repair_policy=_repair_policy(slide=slide, assets=assets, mode=mode),
    )


def build_layout_ast(
    *,
    slide: Any,
    slide_spec: SlideSpec,
    design_tokens: Mapping[str, Any],
) -> LayoutAst:
    layout = slide_spec.layout_hint or _text(_get(slide, "layout") or "auto")
    roles = _node_roles(slide=slide, spec=slide_spec)
    frames, solved_by = _solve_normalized_regions(layout=layout, roles=roles)
    nodes: list[LayoutAstNode] = []
    for role in roles:
        source_field = _role_source_field(role)
        content = _get(slide, source_field)
        nodes.append(
            LayoutAstNode(
                id=f"slide-{slide_spec.slide_index:03d}-{role}",
                role=role,
                source_field=source_field,
                frame=frames.get(role) or _fallback_frame(role),
                constraints=_role_constraints(role=role, layout=layout),
                content_summary=_content_summary(content),
            )
        )

    return LayoutAst(
        schema_version=SCHEMA_VERSION,
        slide_index=slide_spec.slide_index,
        layout=layout,
        solver={
            "engine": solved_by,
            "coordinate_space": "normalized_16_9",
            "hard_constraints": [
                "all_nodes_inside_safe_area",
                "headline_precedes_body",
                "footer_sources_do_not_overlap_content",
            ],
            "soft_constraints": [
                "preserve_negative_space",
                "avoid_identical_adjacent_layouts",
                "prefer_visual_balance",
            ],
        },
        safe_area={"x": 0.06, "y": 0.08, "w": 0.88, "h": 0.84},
        nodes=nodes,
        contrast_policy=_contrast_policy(design_tokens=design_tokens, slide=slide),
        motion_policy={
            "timeline": "content_hierarchy",
            "reduced_motion_safe": True,
            "max_animated_layers": min(5, len(nodes)),
        },
    )


def build_slide_qa_contract(
    *,
    slide: Any,
    slide_spec: SlideSpec,
    layout_ast: LayoutAst,
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "slide_index": slide_spec.slide_index,
        "required_checks": [
            "compiled_contract",
            "text_overflow",
            "contrast_minimum",
            "safe_area_bounds",
            "asset_presence",
            "source_footer_bounds",
        ],
        "pixel_qa_issue_map": {
            "near_blank_render": "recompile_or_regenerate",
            "possible_content_cropped_at_edge": "increase_safe_area_padding",
            "possible_right_edge_artifact": "rebuild_artifacts",
            "possible_low_text_contrast": "add_scrim_or_shift_text",
            "capture_size_mismatch": "rerun_full_hd_capture",
            "low_capture_resolution": "rerun_full_hd_capture",
            "too_dark_low_detail": "add_scrim_or_increase_contrast",
            "too_light_low_detail": "increase_text_contrast",
        },
        "repair_policy": slide_spec.repair_policy.to_dict(),
        "layout_node_count": len(layout_ast.nodes),
        "content_budget": slide_spec.density_budget.to_dict(),
        "has_required_visual_asset": _has_required_visual_asset(slide=slide, spec=slide_spec),
    }


def build_deck_health(
    *,
    deck_spec: Mapping[str, Any] | None,
    slides: Sequence[Any] | None = None,
    compiled_slides: Sequence[Mapping[str, Any]] | None = None,
    design_verdict: Mapping[str, Any] | None = None,
    production_quality_gate: Mapping[str, Any] | None = None,
    trust_data: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Compose a frontend-safe health summary from existing local gates."""

    slide_count = int((deck_spec or {}).get("slide_count") or len(slides or []) or len(compiled_slides or []) or 0)
    ast_count = len((deck_spec or {}).get("layout_ast") or [])
    spec_count = len((deck_spec or {}).get("slides") or [])
    constraint_count = len((deck_spec or {}).get("constraint_layout") or [])
    presentation_ast = (deck_spec or {}).get("presentation_ast")
    past_count = len(presentation_ast.get("slides") or []) if isinstance(presentation_ast, Mapping) else 0
    production_score = _numeric((production_quality_gate or {}).get("score"))
    design_score = _numeric(
        (design_verdict or {}).get("overall_score")
        or (design_verdict or {}).get("score")
    )
    citation_verdict = (trust_data or {}).get("citation_verdict") if isinstance(trust_data, Mapping) else None
    trust_ready = (citation_verdict or {}).get("export_ready_trust") if isinstance(citation_verdict, Mapping) else None
    scores = [value for value in (production_score, design_score) if value is not None]
    score = round(sum(scores) / len(scores), 2) if scores else None

    issues = []
    issues.extend(_gate_issues("production", production_quality_gate))
    issues.extend(_gate_issues("design", design_verdict))
    blocked = any(issue.get("severity") == "blocker" for issue in issues)
    if slide_count and (
        ast_count != slide_count
        or spec_count != slide_count
        or past_count != slide_count
        or constraint_count != slide_count
    ):
        blocked = True
        issues.append({
            "source": "contract",
            "code": "contract_coverage_mismatch",
            "severity": "blocker",
            "message": "Not every slide has a generated slide spec, layout AST, Presentation AST, and solved constraint layout.",
        })

    if blocked:
        status = "blocked"
    elif score is not None and score < 75:
        status = "warnings"
    elif (
        slide_count
        and ast_count == slide_count
        and spec_count == slide_count
        and past_count == slide_count
        and constraint_count == slide_count
    ):
        status = "ready"
    else:
        status = "unknown"

    return {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "score": score,
        "checks": {
            "slide_spec_coverage": bool(slide_count and spec_count == slide_count),
            "layout_ast_coverage": bool(slide_count and ast_count == slide_count),
            "presentation_ast_coverage": bool(slide_count and past_count == slide_count),
            "constraint_layout_coverage": bool(slide_count and constraint_count == slide_count),
            "design_gate_passed": (design_verdict or {}).get("passed"),
            "production_gate_passed": (production_quality_gate or {}).get("passed"),
            "trust_gate_ready": trust_ready,
        },
        "summary": _health_summary(status=status, score=score, issue_count=len(issues)),
        "issues": issues[:50],
    }


def layout_ast_to_render_hints(
    *,
    layout_ast: Mapping[str, Any] | None,
    slide_spec: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Translate the generated layout AST into bounded kit render hints.

    This is the compiler bridge for the advanced slide architecture plan:
    the AST remains the source contract, while existing kit components keep
    consuming the stable ``layoutParams`` surface they already understand.
    """

    if not isinstance(layout_ast, Mapping):
        return {}

    nodes = layout_ast.get("nodes")
    if not isinstance(nodes, Sequence) or isinstance(nodes, (str, bytes)):
        return {}

    frames: dict[str, dict[str, float]] = {}
    role_order: list[str] = []
    for node in nodes:
        if not isinstance(node, Mapping):
            continue
        role = _text(node.get("role"))
        frame = _coerce_normalized_frame(node.get("frame"))
        if not role or frame is None:
            continue
        frames[role] = frame
        role_order.append(role)

    if not frames:
        return {}

    safe_area = _coerce_normalized_frame(layout_ast.get("safe_area")) or {
        "x": 0.06,
        "y": 0.08,
        "w": 0.88,
        "h": 0.84,
    }
    spec = slide_spec if isinstance(slide_spec, Mapping) else {}
    density_budget = spec.get("density_budget") if isinstance(spec.get("density_budget"), Mapping) else {}
    asset_requirements = (
        spec.get("asset_requirements") if isinstance(spec.get("asset_requirements"), Mapping) else {}
    )
    solver = layout_ast.get("solver") if isinstance(layout_ast.get("solver"), Mapping) else {}
    headline_frame = frames.get("headline")
    visual_frame = frames.get("visual")

    hints: dict[str, Any] = {
        "layout_ast_schema_version": int(layout_ast.get("schema_version") or SCHEMA_VERSION),
        "constraint_solver": _text(solver.get("engine") or "unknown"),
        "constraint_layout": {
            "schema_version": int(layout_ast.get("schema_version") or SCHEMA_VERSION),
            "source": "layout_ast",
            "slide_index": layout_ast.get("slide_index"),
            "layout": _text(layout_ast.get("layout")),
            "solver": {
                "engine": _text(solver.get("engine") or "unknown"),
                "coordinate_space": _text(solver.get("coordinate_space") or "normalized_16_9"),
            },
            "safe_area": safe_area,
            "frames": frames,
            "roles": role_order,
            "css_variables": _frame_css_variables(frames),
            "content_budget": dict(density_budget),
            "asset_requirements": dict(asset_requirements),
        },
    }

    if headline_frame is not None:
        hints["headline_alignment"] = _alignment_from_frame(headline_frame)
        hints["headline_max_width_pct"] = _headline_width_from_frame(headline_frame)
        hints["vertical_position"] = _vertical_position_from_frame(headline_frame)

    density_level = _density_level_from_budget(density_budget)
    if density_level:
        hints["density_level"] = density_level

    hints["emphasis"] = _emphasis_from_frames(frames=frames, asset_requirements=asset_requirements)
    hints["image_treatment"] = _image_treatment_from_contract(
        layout=_text(layout_ast.get("layout")),
        has_visual=visual_frame is not None,
        asset_requirements=asset_requirements,
    )
    return hints


def _coerce_normalized_frame(value: Any) -> dict[str, float] | None:
    if not isinstance(value, Mapping):
        return None
    out: dict[str, float] = {}
    for key in ("x", "y", "w", "h"):
        number = _numeric(value.get(key))
        if number is None:
            return None
        out[key] = round(_clamp_float(number, 0.0, 1.0), 4)
    if out["w"] <= 0 or out["h"] <= 0:
        return None
    if out["x"] + out["w"] > 1.0:
        out["w"] = round(max(0.01, 1.0 - out["x"]), 4)
    if out["y"] + out["h"] > 1.0:
        out["h"] = round(max(0.01, 1.0 - out["y"]), 4)
    return out


def _alignment_from_frame(frame: Mapping[str, float]) -> str:
    center = float(frame.get("x", 0.0)) + (float(frame.get("w", 0.0)) / 2.0)
    width = float(frame.get("w", 0.0))
    if center < 0.42:
        return "left"
    if center > 0.58:
        return "right"
    return "center" if width >= 0.58 else "left"


def _headline_width_from_frame(frame: Mapping[str, float]) -> int:
    return _clamp_int(round(float(frame.get("w", 0.68)) * 100), 50, 85)


def _vertical_position_from_frame(frame: Mapping[str, float]) -> str:
    center = float(frame.get("y", 0.0)) + (float(frame.get("h", 0.0)) / 2.0)
    if center < 0.35:
        return "top"
    if center > 0.58:
        return "bottom"
    return "center"


def _density_level_from_budget(budget: Mapping[str, Any]) -> str:
    tier = _text(budget.get("tier")).lower()
    if tier in {"minimal", "low", "sparse"}:
        return "sparse"
    if tier in {"high", "dense"}:
        return "dense"
    return "balanced" if tier else ""


def _emphasis_from_frames(*, frames: Mapping[str, Any], asset_requirements: Mapping[str, Any]) -> str:
    if "stats" in frames:
        return "stats"
    if "visual" in frames and bool(asset_requirements.get("needs_image")):
        return "image"
    if "visual" in frames:
        return "mixed"
    return "typography"


def _image_treatment_from_contract(
    *,
    layout: str,
    has_visual: bool,
    asset_requirements: Mapping[str, Any],
) -> str:
    key = (layout or "").lower().replace("_", "-")
    if not has_visual and not bool(asset_requirements.get("needs_image")):
        return "none"
    if any(token in key for token in ("duotone",)):
        return "duotone"
    if any(token in key for token in ("full-bleed", "cinematic", "image", "hero")):
        return "gradient-scrim"
    return "masked" if has_visual else "none"


def _frame_css_variables(frames: Mapping[str, Mapping[str, float]]) -> dict[str, str]:
    variables: dict[str, str] = {}
    for role, frame in frames.items():
        safe_role = re.sub(r"[^a-z0-9-]+", "-", str(role).lower()).strip("-")
        if not safe_role:
            continue
        for axis in ("x", "y", "w", "h"):
            value = _numeric(frame.get(axis))
            if value is None:
                continue
            variables[f"--barise-frame-{safe_role}-{axis}"] = f"{round(value * 100, 2)}%"
    return variables


def _clamp_float(value: float, low: float, high: float) -> float:
    return min(high, max(low, float(value)))


def _clamp_int(value: Any, low: int, high: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = low
    return min(high, max(low, parsed))


def _skeleton_by_index(skeleton: Any | None) -> dict[int, Any]:
    slides = _get(skeleton, "slides") or []
    out: dict[int, Any] = {}
    for pos, slide in enumerate(slides):
        out[_slide_index(slide, pos)] = slide
    return out


def _solve_normalized_regions(*, layout: str, roles: Sequence[str]) -> tuple[dict[str, dict[str, float]], str]:
    target = _layout_targets(layout)
    frames: dict[str, dict[str, float]] = {}
    solved_by = "kiwisolver" if kiwi is not None else "deterministic_fallback"
    for role in roles:
        box = target.get(role) or _fallback_frame(role)
        if kiwi is None:
            frames[role] = box
            continue
        try:
            x = kiwi.Variable(f"{role}_x")
            y = kiwi.Variable(f"{role}_y")
            w = kiwi.Variable(f"{role}_w")
            h = kiwi.Variable(f"{role}_h")
            solver = kiwi.Solver()
            for variable, value in ((x, box["x"]), (y, box["y"]), (w, box["w"]), (h, box["h"])):
                solver.addConstraint(variable == float(value))
            solver.addConstraint(x >= 0.0)
            solver.addConstraint(y >= 0.0)
            solver.addConstraint(x + w <= 1.0)
            solver.addConstraint(y + h <= 1.0)
            solver.updateVariables()
            frames[role] = {
                "x": round(float(x.value()), 4),
                "y": round(float(y.value()), 4),
                "w": round(float(w.value()), 4),
                "h": round(float(h.value()), 4),
            }
        except Exception:  # noqa: BLE001
            solved_by = "deterministic_fallback"
            frames[role] = box
    return frames, solved_by


def _layout_targets(layout: str) -> dict[str, dict[str, float]]:
    key = (layout or "auto").lower().replace("_", "-")
    if "two-column" in key or "split" in key:
        return {
            "headline": {"x": 0.07, "y": 0.12, "w": 0.42, "h": 0.16},
            "subheadline": {"x": 0.07, "y": 0.29, "w": 0.42, "h": 0.11},
            "body": {"x": 0.07, "y": 0.42, "w": 0.42, "h": 0.36},
            "visual": {"x": 0.55, "y": 0.16, "w": 0.38, "h": 0.58},
            "footer": {"x": 0.07, "y": 0.86, "w": 0.86, "h": 0.06},
        }
    if any(token in key for token in ("chart", "stat", "metric", "data")):
        return {
            "headline": {"x": 0.08, "y": 0.10, "w": 0.84, "h": 0.14},
            "stats": {"x": 0.08, "y": 0.28, "w": 0.84, "h": 0.24},
            "visual": {"x": 0.10, "y": 0.55, "w": 0.80, "h": 0.25},
            "footer": {"x": 0.08, "y": 0.86, "w": 0.84, "h": 0.06},
        }
    if any(token in key for token in ("grid", "comparison", "timeline", "process", "diagram", "table")):
        return {
            "headline": {"x": 0.08, "y": 0.09, "w": 0.84, "h": 0.13},
            "body": {"x": 0.08, "y": 0.25, "w": 0.84, "h": 0.09},
            "visual": {"x": 0.08, "y": 0.38, "w": 0.84, "h": 0.40},
            "footer": {"x": 0.08, "y": 0.86, "w": 0.84, "h": 0.06},
        }
    if any(token in key for token in ("image", "full-bleed", "cinematic")):
        return {
            "visual": {"x": 0.00, "y": 0.00, "w": 1.00, "h": 1.00},
            "headline": {"x": 0.08, "y": 0.56, "w": 0.62, "h": 0.18},
            "subheadline": {"x": 0.08, "y": 0.75, "w": 0.56, "h": 0.10},
            "footer": {"x": 0.08, "y": 0.90, "w": 0.84, "h": 0.05},
        }
    return {
        "headline": {"x": 0.10, "y": 0.28, "w": 0.80, "h": 0.20},
        "subheadline": {"x": 0.14, "y": 0.51, "w": 0.72, "h": 0.11},
        "body": {"x": 0.16, "y": 0.64, "w": 0.68, "h": 0.16},
        "footer": {"x": 0.08, "y": 0.88, "w": 0.84, "h": 0.05},
    }


def _fallback_frame(role: str) -> dict[str, float]:
    return {
        "headline": {"x": 0.10, "y": 0.18, "w": 0.80, "h": 0.18},
        "subheadline": {"x": 0.12, "y": 0.38, "w": 0.76, "h": 0.10},
        "body": {"x": 0.12, "y": 0.50, "w": 0.76, "h": 0.28},
        "stats": {"x": 0.12, "y": 0.46, "w": 0.76, "h": 0.20},
        "visual": {"x": 0.12, "y": 0.38, "w": 0.76, "h": 0.38},
        "footer": {"x": 0.08, "y": 0.88, "w": 0.84, "h": 0.05},
    }.get(role, {"x": 0.10, "y": 0.10, "w": 0.80, "h": 0.20})


def _node_roles(*, slide: Any, spec: SlideSpec) -> list[str]:
    roles = ["headline"]
    if _text(_get(slide, "subheadline")):
        roles.append("subheadline")
    if _list(_get(slide, "stat_blocks")):
        roles.append("stats")
    if any(
        bool(_get(slide, field))
        for field in ("chart", "table", "timeline", "comparison", "diagram", "image_url", "image_prompt")
    ):
        roles.append("visual")
    if _text(_get(slide, "body")) or _list(_get(slide, "bullets")):
        roles.append("body")
    if _list(_get(slide, "citations")):
        roles.append("footer")
    return list(dict.fromkeys(roles))


def _role_source_field(role: str) -> str:
    return {
        "headline": "headline",
        "subheadline": "subheadline",
        "body": "body",
        "stats": "stat_blocks",
        "visual": "render_decision",
        "footer": "citations",
    }.get(role, role)


def _role_constraints(*, role: str, layout: str) -> list[str]:
    common = ["inside_safe_area", "no_negative_size"]
    if role == "headline":
        return common + ["highest_text_priority", "avoid_orphan_line"]
    if role == "visual":
        return common + ["preserve_aspect_ratio", "do_not_cover_sources"]
    if role == "footer":
        return ["inside_safe_area", "below_primary_content", "max_height_6_percent"]
    return common + [f"layout_family:{layout or 'auto'}"]


def _density_budget(*, density: str, slide: Any, layout_hint: str) -> DensityBudget:
    normalized = (density or "medium").lower()
    if normalized in {"minimal", "low", "sparse"} or "title" in (layout_hint or ""):
        return DensityBudget(normalized, 80, 130, 180, 2, 1, 1)
    if normalized in {"high", "dense"} or "table" in (layout_hint or ""):
        return DensityBudget(normalized, 95, 170, 420, 5, 5, 2)
    if _list(_get(slide, "stat_blocks")) or "stat" in (layout_hint or ""):
        return DensityBudget("metric", 90, 150, 240, 3, 4, 1)
    return DensityBudget("medium", 90, 150, 320, 4, 3, 1)


def _repair_policy(*, slide: Any, assets: AssetRequirements, mode: str) -> RepairPolicy:
    blocked = ["fabricate_missing_metrics", "invent_citations", "replace_user_uploaded_assets"]
    allowed = [
        "rebuild_compiled_artifacts",
        "adjust_spacing",
        "increase_contrast",
        "add_text_scrim",
        "recompute_motion_metadata",
    ]
    if assets.needs_image and not _get(slide, "image_url"):
        allowed.append("defer_until_asset_ready")
    return RepairPolicy(
        allowed_actions=allowed,
        blocked_actions=blocked,
        escalation="regenerate_slide" if str(mode).lower() == "premium" else "recompile_slide",
        max_display_repairs=1,
        notes=["Repair may alter layout mechanics only; it must not create unsupported facts."],
    )


def _saliency_policy(*, slide: Any, layout_hint: str) -> str:
    position = _text(_get(slide, "image_position"))
    if position in {"background", "full"} or "image" in (layout_hint or ""):
        return "preserve_subject_focus_with_safe_text_zone"
    if _get(slide, "image_prompt") or _get(slide, "image_url"):
        return "center_subject_fallback"
    return "not_required"


def _contrast_policy(*, design_tokens: Mapping[str, Any], slide: Any) -> dict[str, Any]:
    return {
        "min_text_contrast": 4.5,
        "large_text_contrast": 3.0,
        "repair_order": ["reposition_text", "add_scrim", "increase_token_contrast"],
        "has_background_image": bool(_get(slide, "image_url") and _text(_get(slide, "image_position")) in {"background", "full"}),
        "token_source": "deck_design_tokens" if design_tokens else "compiler_defaults",
    }


def _content_summary(content: Any) -> dict[str, Any]:
    if isinstance(content, list):
        text = " ".join(_text(item) for item in content)
        return {"kind": "list", "items": len(content), "chars": len(text)}
    if isinstance(content, Mapping):
        return {"kind": "object", "keys": sorted(str(k) for k in content.keys())[:20]}
    text = _text(content)
    return {"kind": "text", "chars": len(text), "empty": not bool(text)}


def _has_required_visual_asset(*, slide: Any, spec: SlideSpec) -> bool:
    assets = spec.asset_requirements
    if not any((assets.needs_image, assets.needs_chart, assets.needs_table, assets.needs_timeline, assets.needs_diagram)):
        return True
    return bool(
        _get(slide, "image_url")
        or _get(slide, "chart")
        or _get(slide, "table")
        or _get(slide, "timeline")
        or _get(slide, "diagram")
        or _get(slide, "comparison")
    )


def _has_verified_citations(slide: Any, trust_data: Mapping[str, Any]) -> bool:
    if not _list(_get(slide, "citations")):
        return False
    labels = trust_data.get("provenance_labels") if isinstance(trust_data, Mapping) else None
    if not isinstance(labels, Mapping):
        return True
    slide_labels = labels.get(str(_slide_index(slide, 0))) or labels.get(_slide_index(slide, 0))
    if not isinstance(slide_labels, Mapping):
        return True
    return any(value == "verified_data" for value in slide_labels.values())


def _gate_issues(source: str, gate: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(gate, Mapping):
        return []
    raw_issues = gate.get("issues") or []
    issues: list[dict[str, Any]] = []
    if isinstance(raw_issues, list):
        for item in raw_issues:
            if isinstance(item, Mapping):
                issue = dict(item)
                issue["source"] = source
                issues.append(issue)
    for report in gate.get("slide_reports") or []:
        if not isinstance(report, Mapping):
            continue
        for item in report.get("issues") or []:
            if isinstance(item, Mapping):
                issue = dict(item)
                issue["source"] = source
                issue.setdefault("slide_index", report.get("slide_index"))
                issues.append(issue)
    return issues


def _health_summary(*, status: str, score: float | None, issue_count: int) -> str:
    score_text = "unknown" if score is None else f"{score:.0f}/100"
    if status == "ready":
        return f"Generation contracts ready; deck health score {score_text}."
    if status == "blocked":
        return f"Deck has {issue_count} blocking or contract issues; score {score_text}."
    if status == "warnings":
        return f"Deck generated with repairable warnings; score {score_text}."
    return "Deck health is unknown because not all quality gates have reported."


def _design_token_fingerprint(tokens: Mapping[str, Any]) -> str:
    keys = sorted(str(k) for k in tokens.keys())
    return ":".join(keys[:20]) or "none"


def _narrative_role(*, position: int, total: int, intent: str) -> str:
    normalized = (intent or "").lower()
    if position == 0 or normalized in {"title", "cover"}:
        return "opening_hook"
    if position >= max(total - 2, 0) or normalized in {"ask", "thank_you", "closing"}:
        return "closing_action"
    if normalized in {"market", "traction", "financials", "competition"}:
        return "evidence"
    return "argument"


def _numeric(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _slide_index(slide: Any, fallback: int) -> int:
    raw = _get(slide, "index")
    if raw is None:
        raw = _get(slide, "slide_index")
    try:
        return int(raw)
    except Exception:  # noqa: BLE001
        return int(fallback)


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
    return [value]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return " ".join(str(value).split())
