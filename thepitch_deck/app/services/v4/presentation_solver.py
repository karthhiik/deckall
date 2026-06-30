"""PAST-to-constraint-layout lowering for the V4 slide runtime.

M2 of the slide architecture turns the strict Presentation AST into the
normalized frames consumed by the frontend canvas. This module is local and
deterministic. It only positions already generated AST nodes; it never creates
new content, metrics, citations, or visual claims.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.services.v4.presentation_ast import (
    SlidePresentationAst,
    validate_slide_presentation_ast,
)

try:  # pragma: no cover - fallback behavior is covered through outputs.
    import kiwisolver as kiwi
except Exception:  # noqa: BLE001
    kiwi = None  # type: ignore[assignment]


CONSTRAINT_LAYOUT_SCHEMA_VERSION = 3
CONSTRAINT_LAYOUT_KIND = "barise.v4.past_constraint_layout"
DEFAULT_SAFE_AREA = {"x": 0.06, "y": 0.08, "w": 0.88, "h": 0.84}


@dataclass(frozen=True)
class _NodeRecord:
    id: str
    type: str
    role: str
    text_units: int
    visual_weight: float
    path: str


def solve_presentation_ast_to_constraint_layout(
    *,
    presentation_ast: Mapping[str, Any] | SlidePresentationAst,
    slide_spec: Mapping[str, Any] | None = None,
    layout_ast: Mapping[str, Any] | None = None,
    design_tokens: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Lower one slide PAST into frontend-safe normalized layout frames."""

    ast = (
        presentation_ast
        if isinstance(presentation_ast, SlidePresentationAst)
        else validate_slide_presentation_ast(presentation_ast)
    )
    safe_area = _frame_dict(ast.root.frame) or _frame_dict((layout_ast or {}).get("safe_area")) or dict(DEFAULT_SAFE_AREA)
    nodes = _collect_leaf_nodes(ast.root.to_dict())
    if not nodes:
        raise ValueError(f"slide {ast.slide_index} has no leaf nodes to solve")

    layout_family = _layout_family(ast=ast, nodes=nodes)
    role_frames, engine, solver_meta = _solve_role_frames(
        nodes=nodes,
        safe_area=safe_area,
        layout_family=layout_family,
        density=ast.density_target,
    )
    node_frames = _solve_node_frames(nodes=nodes, role_frames=role_frames)
    frames = _compose_runtime_frames(role_frames=role_frames, node_frames=node_frames)
    checks = _checks(role_frames=role_frames, node_frames=node_frames, safe_area=safe_area)
    css_variables = _frame_css_variables(frames)
    css_variables.update({
        "--barise-solver-source": "presentation_ast",
        "--barise-solver-engine": engine,
    })

    density_budget = (
        dict(slide_spec.get("density_budget") or {})
        if isinstance(slide_spec, Mapping) and isinstance(slide_spec.get("density_budget"), Mapping)
        else {}
    )
    asset_requirements = (
        dict(slide_spec.get("asset_requirements") or {})
        if isinstance(slide_spec, Mapping) and isinstance(slide_spec.get("asset_requirements"), Mapping)
        else {}
    )
    return {
        "schema_version": CONSTRAINT_LAYOUT_SCHEMA_VERSION,
        "kind": CONSTRAINT_LAYOUT_KIND,
        "source": "presentation_ast",
        "slide_index": ast.slide_index,
        "layout": ast.layout_type,
        "layout_family": layout_family,
        "solver": {
            "engine": engine,
            "algorithm": "cassowary" if engine == "kiwisolver" else "deterministic_fallback",
            "coordinate_space": "normalized_16_9",
            "hard_constraints": [
                "all_frames_inside_safe_area",
                "positive_frame_dimensions",
                "no_semantic_group_overlap",
                "ordered_text_stack",
            ],
            "soft_constraints": [
                "golden_ratio_text_visual_balance",
                "preserve_negative_space",
                "center_visual_mass",
            ],
            **solver_meta,
        },
        "safe_area": safe_area,
        "frames": frames,
        "role_frames": role_frames,
        "node_frames": node_frames,
        "roles": list(role_frames.keys()),
        "node_order": [node.id for node in nodes],
        "css_variables": css_variables,
        "content_budget": density_budget,
        "asset_requirements": asset_requirements,
        "design_token_fingerprint": _fingerprint_hint(design_tokens or {}),
        "checks": checks,
    }


def constraint_layout_to_render_hints(
    *,
    constraint_layout: Mapping[str, Any] | None,
    slide_spec: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Translate solved PAST frames into the existing kit layoutParams shape."""

    if not isinstance(constraint_layout, Mapping):
        return {}
    frames = {
        str(role): frame
        for role, frame in (constraint_layout.get("frames") or {}).items()
        if isinstance(frame, Mapping)
    }
    if not frames:
        return {}

    solver = constraint_layout.get("solver") if isinstance(constraint_layout.get("solver"), Mapping) else {}
    spec = slide_spec if isinstance(slide_spec, Mapping) else {}
    density_budget = (
        spec.get("density_budget") if isinstance(spec.get("density_budget"), Mapping) else {}
    )
    asset_requirements = (
        spec.get("asset_requirements") if isinstance(spec.get("asset_requirements"), Mapping) else {}
    )
    headline_frame = _frame_dict(frames.get("headline"))
    visual_frame = _frame_dict(frames.get("visual"))
    hints: dict[str, Any] = {
        "constraint_layout_schema_version": int(
            constraint_layout.get("schema_version") or CONSTRAINT_LAYOUT_SCHEMA_VERSION
        ),
        "constraint_solver": _text(solver.get("engine") or "unknown"),
        "constraint_layout": dict(constraint_layout),
        "solver_source": _text(constraint_layout.get("source") or "presentation_ast"),
    }
    if headline_frame:
        hints["headline_alignment"] = _alignment_from_frame(headline_frame)
        hints["headline_max_width_pct"] = _headline_width_from_frame(headline_frame)
        hints["vertical_position"] = _vertical_position_from_frame(headline_frame)
    density_level = _density_level_from_budget(density_budget)
    if density_level:
        hints["density_level"] = density_level
    hints["emphasis"] = _emphasis_from_frames(frames=frames, asset_requirements=asset_requirements)
    hints["image_treatment"] = _image_treatment_from_contract(
        layout=_text(constraint_layout.get("layout")),
        has_visual=visual_frame is not None,
        asset_requirements=asset_requirements,
    )
    return hints


def _solve_role_frames(
    *,
    nodes: Sequence[_NodeRecord],
    safe_area: Mapping[str, float],
    layout_family: str,
    density: str,
) -> tuple[dict[str, dict[str, float]], str, dict[str, Any]]:
    has_visual = any(node.role == "visual" for node in nodes)
    has_stats = any(node.role == "stats" for node in nodes)
    has_text = any(node.role in {"headline", "subheadline", "body"} for node in nodes)
    has_footer = any(node.role == "footer" for node in nodes)
    if kiwi is not None:
        try:
            if layout_family == "split" and has_visual and has_text:
                return _solve_split(nodes=nodes, safe=safe_area, has_footer=has_footer)
            return _solve_stack(nodes=nodes, safe=safe_area, has_visual=has_visual, has_stats=has_stats, density=density)
        except Exception:  # noqa: BLE001
            pass
    return _fallback_role_frames(
        nodes=nodes,
        safe=safe_area,
        layout_family=layout_family,
        has_visual=has_visual,
        has_stats=has_stats,
        has_footer=has_footer,
    ), "deterministic_fallback", {"fallback_reason": "kiwisolver_unavailable_or_failed"}


def _solve_split(
    *,
    nodes: Sequence[_NodeRecord],
    safe: Mapping[str, float],
    has_footer: bool,
) -> tuple[dict[str, dict[str, float]], str, dict[str, Any]]:
    assert kiwi is not None
    solver = kiwi.Solver()
    sx, sy, sw, sh = _safe_tuple(safe)
    gap = 0.055
    text_x = kiwi.Variable("content_x")
    text_y = kiwi.Variable("content_y")
    text_w = kiwi.Variable("content_w")
    text_h = kiwi.Variable("content_h")
    visual_x = kiwi.Variable("visual_x")
    visual_y = kiwi.Variable("visual_y")
    visual_w = kiwi.Variable("visual_w")
    visual_h = kiwi.Variable("visual_h")
    footer_h = 0.055 if has_footer else 0.0

    for constraint in (
        text_x == sx,
        text_y == sy,
        text_h == sh - footer_h,
        visual_x == text_x + text_w + gap,
        visual_y == sy + 0.04,
        visual_h == sh - 0.08 - footer_h,
        visual_x + visual_w == sx + sw,
        text_w == visual_w * 1.618,
        text_w >= 0.36,
        visual_w >= 0.26,
        text_x >= sx,
        visual_x >= sx,
        text_y >= sy,
        visual_y >= sy,
        text_x + text_w <= sx + sw,
        visual_x + visual_w <= sx + sw,
        visual_y + visual_h <= sy + sh,
    ):
        solver.addConstraint(constraint)
    solver.updateVariables()

    content = _box(text_x, text_y, text_w, text_h)
    visual = _box(visual_x, visual_y, visual_w, visual_h)
    frames = _stack_text_roles(nodes=nodes, content=content)
    frames["content"] = content
    frames["text"] = content
    frames["visual"] = visual
    if any(node.role == "stats" for node in nodes):
        frames["stats"] = _relative_box(content, y=0.54, h=0.18)
    if has_footer:
        frames["footer"] = {
            "x": sx,
            "y": round(sy + sh - 0.05, 4),
            "w": sw,
            "h": 0.05,
        }
    return _normalize_frame_map(frames), "kiwisolver", {
        "golden_ratio": 1.618,
        "region_count": len(frames),
        "strategy": "split_text_visual",
    }


def _solve_stack(
    *,
    nodes: Sequence[_NodeRecord],
    safe: Mapping[str, float],
    has_visual: bool,
    has_stats: bool,
    density: str,
) -> tuple[dict[str, dict[str, float]], str, dict[str, Any]]:
    assert kiwi is not None
    sx, sy, sw, sh = _safe_tuple(safe)
    headline_h = 0.15 if density != "dense" else 0.12
    subheadline_h = 0.09
    footer_h = 0.05 if any(node.role == "footer" for node in nodes) else 0.0
    bottom = sy + sh - footer_h
    gap = 0.025
    current_y = sy
    frames: dict[str, dict[str, float]] = {}

    def remaining() -> float:
        return max(0.0, bottom - current_y)

    def reserve(
        role: str,
        preferred_h: float,
        *,
        x_pad: float = 0.0,
        min_h: float = 0.055,
    ) -> None:
        nonlocal current_y
        if remaining() < min_h:
            return
        solver = kiwi.Solver()
        y = kiwi.Variable("headline_y")
        h = kiwi.Variable("headline_h")
        solver.addConstraint(y == float(current_y))
        solver.addConstraint(h >= min_h)
        solver.addConstraint(h <= max(min_h, remaining()))
        solver.addEditVariable(h, kiwi.strength.strong)
        solver.suggestValue(h, min(preferred_h, remaining()))
        solver.updateVariables()
        role_h = max(min_h, min(float(h.value()), remaining()))
        frames[role] = {
            "x": sx + x_pad,
            "y": round(float(y.value()), 4),
            "w": max(0.02, sw - (x_pad * 2)),
            "h": round(role_h, 4),
        }
        current_y += role_h + gap

    if any(node.role == "headline" for node in nodes):
        reserve("headline", headline_h)
    if any(node.role == "subheadline" for node in nodes):
        reserve("subheadline", subheadline_h, x_pad=0.02)
    if any(node.role == "body" for node in nodes):
        body_h = 0.20 if density == "dense" else 0.24
        reserve("body", body_h, x_pad=0.04, min_h=0.08)

    if has_stats and has_visual:
        stats_h = min(0.24, max(0.10, remaining() * 0.36))
        reserve("stats", stats_h, min_h=0.08)
        reserve("visual", remaining(), x_pad=0.02, min_h=0.12)
    elif has_visual:
        reserve("visual", remaining(), x_pad=0.02, min_h=0.12)
    elif has_stats:
        reserve("stats", min(0.30, remaining()), x_pad=0.04, min_h=0.08)
    elif "body" not in frames:
        reserve("body", remaining(), x_pad=0.08, min_h=0.10)

    if footer_h:
        frames["footer"] = {"x": sx, "y": round(sy + sh - footer_h, 4), "w": sw, "h": footer_h}
    text_union = _union_frames([frames.get(role) for role in ("headline", "subheadline", "body") if frames.get(role)])
    if text_union:
        frames["content"] = text_union
        frames["text"] = text_union
    return _normalize_frame_map(frames), "kiwisolver", {
        "region_count": len(frames),
        "strategy": "vertical_stack",
    }


def _fallback_role_frames(
    *,
    nodes: Sequence[_NodeRecord],
    safe: Mapping[str, float],
    layout_family: str,
    has_visual: bool,
    has_stats: bool,
    has_footer: bool,
) -> dict[str, dict[str, float]]:
    sx, sy, sw, sh = _safe_tuple(safe)
    if layout_family == "split" and has_visual:
        content = {"x": sx, "y": sy, "w": sw * 0.58, "h": sh - (0.055 if has_footer else 0)}
        visual = {"x": sx + sw * 0.64, "y": sy + 0.04, "w": sw * 0.36, "h": sh - 0.08}
        frames = _stack_text_roles(nodes=nodes, content=content)
        frames.update({"content": content, "text": content, "visual": visual})
    else:
        frames = {"headline": {"x": sx, "y": sy, "w": sw, "h": 0.15}}
        if has_stats:
            frames["stats"] = {"x": sx + 0.02, "y": sy + 0.20, "w": sw - 0.04, "h": 0.22}
        if has_visual:
            frames["visual"] = {"x": sx + 0.02, "y": sy + 0.45, "w": sw - 0.04, "h": max(0.20, sh - 0.48)}
        if any(node.role == "body" for node in nodes):
            frames["body"] = {"x": sx + 0.04, "y": sy + 0.22, "w": sw - 0.08, "h": 0.24}
        text_union = _union_frames([frames.get(role) for role in ("headline", "subheadline", "body") if frames.get(role)])
        if text_union:
            frames["content"] = text_union
            frames["text"] = text_union
    if has_footer:
        frames["footer"] = {"x": sx, "y": sy + sh - 0.05, "w": sw, "h": 0.05}
    return _normalize_frame_map(frames)


def _stack_text_roles(*, nodes: Sequence[_NodeRecord], content: Mapping[str, float]) -> dict[str, dict[str, float]]:
    frames: dict[str, dict[str, float]] = {}
    x, y, w, h = _safe_tuple(content)
    weights: list[tuple[str, float]] = []
    if any(node.role == "headline" for node in nodes):
        weights.append(("headline", 0.22))
    if any(node.role == "subheadline" for node in nodes):
        weights.append(("subheadline", 0.13))
    if any(node.role == "body" for node in nodes):
        body_weight = 0.42 if any(node.text_units > 220 for node in nodes if node.role == "body") else 0.30
        weights.append(("body", body_weight))
    gap = 0.025
    cursor = y + 0.02
    available = max(0.12, h - 0.04 - (gap * max(0, len(weights) - 1)))
    total = sum(weight for _, weight in weights) or 1.0
    for role, weight in weights:
        role_h = max(0.06, available * (weight / total))
        frames[role] = {"x": x, "y": cursor, "w": w, "h": role_h}
        cursor += role_h + gap
    return frames


def _solve_node_frames(
    *,
    nodes: Sequence[_NodeRecord],
    role_frames: Mapping[str, Mapping[str, float]],
) -> dict[str, dict[str, float]]:
    grouped: dict[str, list[_NodeRecord]] = {}
    for node in nodes:
        grouped.setdefault(node.role, []).append(node)

    node_frames: dict[str, dict[str, float]] = {}
    for role, group_nodes in grouped.items():
        base = _frame_dict(role_frames.get(role))
        if base is None and role == "footer":
            base = _frame_dict(role_frames.get("footer"))
        if base is None and role in {"image", "chart", "table", "timeline", "diagram"}:
            base = _frame_dict(role_frames.get("visual"))
        if base is None:
            base = _frame_dict(role_frames.get("content") or role_frames.get("text"))
        if base is None:
            continue
        split = _split_frame(base, len(group_nodes), horizontal=(role == "stats"))
        for node, frame in zip(group_nodes, split):
            node_frames[node.id] = frame
    return node_frames


def _compose_runtime_frames(
    *,
    role_frames: Mapping[str, Mapping[str, float]],
    node_frames: Mapping[str, Mapping[str, float]],
) -> dict[str, dict[str, float]]:
    frames = {role: _normalize_frame(frame) for role, frame in role_frames.items() if _frame_dict(frame)}
    frames.update({node_id: _normalize_frame(frame) for node_id, frame in node_frames.items() if _frame_dict(frame)})
    return frames


def _collect_leaf_nodes(root: Mapping[str, Any]) -> list[_NodeRecord]:
    nodes: list[_NodeRecord] = []

    def walk(node: Mapping[str, Any], path: str) -> None:
        node_type = _text(node.get("type"))
        node_id = _text(node.get("id")) or path.replace("/", ".")
        if node_type == "container":
            for pos, child in enumerate(node.get("children") or []):
                if isinstance(child, Mapping):
                    walk(child, f"{path}/children/{pos}")
            return
        if node_type == "column_group":
            for pos, column in enumerate(node.get("columns") or []):
                if isinstance(column, Mapping):
                    walk(column, f"{path}/columns/{pos}")
            return
        nodes.append(_NodeRecord(
            id=node_id,
            type=node_type,
            role=_semantic_role(node),
            text_units=_text_units(node),
            visual_weight=_visual_weight(node),
            path=path,
        ))

    walk(root, "root")
    return nodes


def _semantic_role(node: Mapping[str, Any]) -> str:
    node_type = _text(node.get("type"))
    if node_type == "text_block":
        role = _text(node.get("role"))
        if role in {"headline", "subheadline"}:
            return role
        if role == "caption":
            return "footer"
        return "body"
    if node_type == "list_block":
        return "body"
    if node_type == "metric_block":
        return "stats"
    if node_type in {"chart_block", "image_block", "table_block", "timeline_block", "diagram_block"}:
        return "visual"
    return "body"


def _layout_family(*, ast: SlidePresentationAst, nodes: Sequence[_NodeRecord]) -> str:
    layout = (ast.layout_type or "").lower().replace("_", "-")
    has_visual = any(node.role == "visual" for node in nodes)
    has_text = any(node.role in {"headline", "subheadline", "body"} for node in nodes)
    root = ast.root.to_dict()
    has_column_group = any(
        isinstance(child, Mapping) and child.get("type") == "column_group"
        for child in root.get("children") or []
    )
    if has_visual and has_text and (has_column_group or any(token in layout for token in ("split", "two-column", "image-left", "image-right"))):
        return "split"
    if any(token in layout for token in ("grid", "comparison", "timeline", "table", "diagram", "process")):
        return "structured"
    if has_visual:
        return "visual_stack"
    return "text_stack"


def _checks(
    *,
    role_frames: Mapping[str, Mapping[str, float]],
    node_frames: Mapping[str, Mapping[str, float]],
    safe_area: Mapping[str, float],
) -> dict[str, bool | int | str]:
    semantic = {
        role: _frame_dict(frame)
        for role, frame in role_frames.items()
        if role not in {"content", "text"} and _frame_dict(frame)
    }
    overlaps = _overlaps([frame for frame in semantic.values() if frame])
    inside = all(_inside(frame, safe_area) for frame in node_frames.values())
    return {
        "inside_safe_area": inside,
        "positive_frame_dimensions": all(_positive(frame) for frame in node_frames.values()),
        "semantic_group_overlap_count": overlaps,
        "no_semantic_group_overlap": overlaps == 0,
        "node_count": len(node_frames),
    }


def _split_frame(frame: Mapping[str, float], count: int, *, horizontal: bool) -> list[dict[str, float]]:
    if count <= 1:
        return [_normalize_frame(frame)]
    x, y, w, h = _safe_tuple(frame)
    gap = 0.012
    boxes: list[dict[str, float]] = []
    if horizontal:
        cell_w = max(0.02, (w - gap * (count - 1)) / count)
        for pos in range(count):
            boxes.append(_normalize_frame({"x": x + pos * (cell_w + gap), "y": y, "w": cell_w, "h": h}))
        return boxes
    cell_h = max(0.02, (h - gap * (count - 1)) / count)
    for pos in range(count):
        boxes.append(_normalize_frame({"x": x, "y": y + pos * (cell_h + gap), "w": w, "h": cell_h}))
    return boxes


def _relative_box(frame: Mapping[str, float], *, y: float, h: float) -> dict[str, float]:
    x0, y0, w0, h0 = _safe_tuple(frame)
    return _normalize_frame({"x": x0, "y": y0 + h0 * y, "w": w0, "h": h0 * h})


def _union_frames(frames: Sequence[Mapping[str, float] | None]) -> dict[str, float] | None:
    valid = [_frame_dict(frame) for frame in frames if _frame_dict(frame)]
    if not valid:
        return None
    left = min(frame["x"] for frame in valid)
    top = min(frame["y"] for frame in valid)
    right = max(frame["x"] + frame["w"] for frame in valid)
    bottom = max(frame["y"] + frame["h"] for frame in valid)
    return _normalize_frame({"x": left, "y": top, "w": right - left, "h": bottom - top})


def _overlaps(frames: Sequence[Mapping[str, float]]) -> int:
    count = 0
    for idx, a in enumerate(frames):
        for b in frames[idx + 1:]:
            if _overlap_area(a, b) > 0.0004:
                count += 1
    return count


def _overlap_area(a: Mapping[str, float], b: Mapping[str, float]) -> float:
    left = max(float(a["x"]), float(b["x"]))
    top = max(float(a["y"]), float(b["y"]))
    right = min(float(a["x"]) + float(a["w"]), float(b["x"]) + float(b["w"]))
    bottom = min(float(a["y"]) + float(a["h"]), float(b["y"]) + float(b["h"]))
    return max(0.0, right - left) * max(0.0, bottom - top)


def _inside(frame: Mapping[str, float], safe: Mapping[str, float]) -> bool:
    return (
        float(frame["x"]) >= float(safe["x"]) - 0.001
        and float(frame["y"]) >= float(safe["y"]) - 0.001
        and float(frame["x"]) + float(frame["w"]) <= float(safe["x"]) + float(safe["w"]) + 0.001
        and float(frame["y"]) + float(frame["h"]) <= float(safe["y"]) + float(safe["h"]) + 0.001
    )


def _positive(frame: Mapping[str, float]) -> bool:
    return float(frame.get("w", 0)) > 0 and float(frame.get("h", 0)) > 0


def _box(x: Any, y: Any, w: Any, h: Any) -> dict[str, float]:
    return _normalize_frame({
        "x": float(x.value()),
        "y": float(y.value()),
        "w": float(w.value()),
        "h": float(h.value()),
    })


def _safe_tuple(frame: Mapping[str, float]) -> tuple[float, float, float, float]:
    return (
        float(frame.get("x", 0.0)),
        float(frame.get("y", 0.0)),
        float(frame.get("w", 1.0)),
        float(frame.get("h", 1.0)),
    )


def _frame_dict(value: Any) -> dict[str, float] | None:
    if value is None:
        return None
    if hasattr(value, "to_dict"):
        value = value.to_dict()
    if not isinstance(value, Mapping):
        return None
    try:
        return _normalize_frame({
            "x": float(value.get("x")),
            "y": float(value.get("y")),
            "w": float(value.get("w")),
            "h": float(value.get("h")),
        })
    except Exception:  # noqa: BLE001
        return None


def _normalize_frame(frame: Mapping[str, float]) -> dict[str, float]:
    x = _clamp(float(frame["x"]), 0.0, 0.98)
    y = _clamp(float(frame["y"]), 0.0, 0.98)
    w = _clamp(float(frame["w"]), 0.02, 1.0 - x)
    h = _clamp(float(frame["h"]), 0.02, 1.0 - y)
    return {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}


def _normalize_frame_map(frames: Mapping[str, Mapping[str, float]]) -> dict[str, dict[str, float]]:
    return {key: _normalize_frame(value) for key, value in frames.items()}


def _frame_css_variables(frames: Mapping[str, Mapping[str, float]]) -> dict[str, str]:
    variables: dict[str, str] = {}
    for role, frame in frames.items():
        safe_role = re.sub(r"[^a-z0-9_-]+", "-", str(role).lower()).strip("-")
        if not safe_role:
            continue
        for axis in ("x", "y", "w", "h"):
            variables[f"--barise-frame-{safe_role}-{axis}"] = f"{float(frame[axis]):.4f}"
    return variables


def _text_units(node: Mapping[str, Any]) -> int:
    node_type = _text(node.get("type"))
    if node_type == "text_block":
        return len(_text(node.get("content")))
    if node_type == "list_block":
        return sum(len(_text(item)) for item in node.get("items") or [])
    if node_type == "metric_block":
        return len(_text(node.get("value"))) + len(_text(node.get("label")))
    return 80


def _visual_weight(node: Mapping[str, Any]) -> float:
    node_type = _text(node.get("type"))
    if node_type in {"image_block", "chart_block", "table_block", "timeline_block", "diagram_block"}:
        return 1.0
    if node_type == "metric_block":
        return 0.7
    return 0.35


def _alignment_from_frame(frame: Mapping[str, float]) -> str:
    center = float(frame.get("x", 0.0)) + (float(frame.get("w", 0.0)) / 2.0)
    width = float(frame.get("w", 0.0))
    if center < 0.42:
        return "left"
    if center > 0.58:
        return "right"
    return "center" if width >= 0.58 else "left"


def _headline_width_from_frame(frame: Mapping[str, float]) -> int:
    return int(_clamp(round(float(frame.get("w", 0.68)) * 100), 50, 90))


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
    if "full-bleed" in key or "cinematic" in key:
        return "full-bleed"
    if bool(asset_requirements.get("needs_image")):
        return "gradient-scrim"
    return "masked" if has_visual else "none"


def _fingerprint_hint(value: Mapping[str, Any]) -> str:
    if not value:
        return "none"
    keys = sorted(str(key) for key in value.keys())[:12]
    return f"keys:{','.join(keys)}"


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return " ".join(str(value).split())
