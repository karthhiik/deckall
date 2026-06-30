"""Strict presentation design contract for Server4 slide rendering.

The contract is intentionally renderer-facing: it records who owns the visual
area, which image/background behavior is allowed, and which unresolved states
must block export instead of silently rendering broken/default slides.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from app.services.v4.image_prompt_policy import is_text_or_diagram_prompt_risk


CONTRACT_VERSION = "design-contract-v3"

STRUCTURED_FIELDS: tuple[str, ...] = (
    "diagram",
    "chart",
    "table",
    "comparison",
    "comparison_table",
    "timeline",
    "process_diagram",
    "metrics",
    "chart_spec",
)

STRUCTURED_OWNER_BY_FIELD = {
    "diagram": "diagram",
    "chart": "chart",
    "table": "table",
    "comparison": "comparison",
    "comparison_table": "comparison",
    "timeline": "timeline",
    "process_diagram": "diagram",
    "metrics": "metric",
    "chart_spec": "chart",
}

IMAGE_PRIMARY_KINDS = {"generated_background", "generated_foreground", "user_asset", "screenshot_asset"}
BACKGROUND_POLICIES = {"background_only", "background_support"}
FOREGROUND_POLICIES = {"foreground_contain", "foreground_masked", "foreground_support"}


def _as_dict(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _truthy_text(value: Any) -> str:
    return str(value or "").strip()


def _get(slide: Any, name: str, default: Any = None) -> Any:
    if isinstance(slide, Mapping):
        return slide.get(name, default)
    return getattr(slide, name, default)


def _layout_params(slide: Any) -> dict[str, Any]:
    return _as_dict(_get(slide, "layout_params", {}) or {})


def _visual_plan(layout_params: Mapping[str, Any]) -> dict[str, Any]:
    plan = _as_dict(layout_params.get("visual_plan"))
    if not plan:
        plan = _as_dict(layout_params.get("visualPlan"))
    return plan


def _slide_id(slide: Any, layout_params: Mapping[str, Any]) -> str:
    explicit = _truthy_text(layout_params.get("slide_id") or layout_params.get("id") or _get(slide, "id"))
    if explicit:
        return explicit
    index = _get(slide, "index", None)
    if isinstance(index, int):
        return f"slide-{index:03d}"
    return "slide-unknown"


def _slide_index(slide: Any) -> int:
    index = _get(slide, "index", 0)
    try:
        return int(index)
    except Exception:
        return 0


# Title / cover / section / closing slides carry their meaning in the headline
# and always render faithfully on the theme background. A missing image on such
# a slide is decorative, not content-bearing, so it must NEVER hard-block export
# — it degrades to an optional asset, mirroring the ``generated_background``
# exemption. (Regression guard for the export 409 where a title-slide hero image
# that image-generation never resolved blocked PDF/PPTX/DOCX export.)
TITLE_LIKE_INTENTS = {
    "title",
    "title_slide",
    "cover",
    "hero",
    "section",
    "section_break",
    "divider",
    "agenda",
    "closing",
    "close",
    "thank_you",
    "thanks",
    "end",
}

TITLE_LIKE_LAYOUTS = {"hero", "cover", "title", "section", "divider"}


def _is_title_like(slide: Any) -> bool:
    intent = _truthy_text(_get(slide, "intent")).lower()
    if intent in TITLE_LIKE_INTENTS:
        return True
    layout = _truthy_text(_get(slide, "layout")).lower()
    return layout in TITLE_LIKE_LAYOUTS


def _first_structured_field(slide: Any) -> str | None:
    for field in STRUCTURED_FIELDS:
        value = _get(slide, field)
        if value:
            return field
    return None


def _primary_kind(slide: Any, layout_params: Mapping[str, Any], visual_contract: Mapping[str, Any], visual_plan: Mapping[str, Any]) -> str:
    for candidate in (
        visual_contract.get("primary_visual_kind"),
        visual_plan.get("primary_visual_kind"),
        layout_params.get("primary_visual_kind"),
    ):
        text = _truthy_text(candidate)
        if text:
            return text

    structured_field = _first_structured_field(slide)
    if structured_field:
        return f"{structured_field}_code"

    render_decision = _as_dict(_get(slide, "render_decision"))
    if _truthy_text(_get(slide, "image_url") or _get(slide, "image_prompt")) or _truthy_text(render_decision.get("modality")).lower() == "image":
        role = _truthy_text(_get(slide, "image_role") or visual_plan.get("image_role")).lower()
        if role in {"background", "hero_background", "atmospheric_support", "decorative_background", "ambient", "atmosphere", "texture"}:
            return "generated_background"
        return "generated_foreground"

    return "none"


def _visual_owner(slide: Any, primary_kind: str) -> str:
    structured_field = _first_structured_field(slide)
    if structured_field:
        return STRUCTURED_OWNER_BY_FIELD.get(structured_field, "structured")
    if primary_kind in IMAGE_PRIMARY_KINDS:
        return "image"
    if primary_kind.endswith("_code"):
        stem = primary_kind[:-5]
        return STRUCTURED_OWNER_BY_FIELD.get(stem, stem or "structured")
    if primary_kind and primary_kind != "none":
        return primary_kind
    return "none"


def _image_policy(primary_kind: str, visual_contract: Mapping[str, Any], visual_plan: Mapping[str, Any], slide: Any) -> str:
    for candidate in (
        visual_contract.get("image_policy"),
        visual_plan.get("image_policy"),
        _get(slide, "image_policy"),
    ):
        text = _truthy_text(candidate).lower()
        if text:
            return text
    if primary_kind == "generated_background":
        return "background_only"
    if primary_kind in {"generated_foreground", "user_asset", "screenshot_asset"}:
        return "foreground_contain"
    return "none"


def _background_layers(slide: Any, layout_params: Mapping[str, Any], visual_plan: Mapping[str, Any]) -> list[dict[str, Any]]:
    layers = layout_params.get("background_layers")
    if not isinstance(layers, list):
        layers = visual_plan.get("background_layers")
    if not isinstance(layers, list):
        layers = _get(slide, "background_layers")
    if not isinstance(layers, list):
        return []
    return [dict(layer) for layer in layers if isinstance(layer, Mapping)]


def background_signature_for_layers(layers: list[Mapping[str, Any]], *, style_family_id: str = "", palette_id: str = "") -> str:
    compact_layers: list[dict[str, Any]] = []
    for layer in layers:
        compact_layers.append(
            {
                "type": _truthy_text(layer.get("type")),
                "variant": _truthy_text(layer.get("variant")),
                "value": _truthy_text(layer.get("value"))[:96],
                "blend": _truthy_text(layer.get("blendMode") or layer.get("blend_mode")),
            }
        )
    payload = {
        "layers": compact_layers,
        "style_family_id": style_family_id,
        "palette_id": palette_id,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _background_strategy(primary_kind: str, image_policy: str, layers: list[Mapping[str, Any]]) -> str:
    if primary_kind == "generated_background" or image_policy in BACKGROUND_POLICIES:
        return "image_background"
    if any(_truthy_text(layer.get("type")).lower() == "image" for layer in layers):
        return "image_layered"
    if layers:
        return "procedural_layers"
    return "solid_token"


def _layout_intent(slide: Any, layout_params: Mapping[str, Any], visual_owner: str) -> str:
    explicit = _truthy_text(layout_params.get("layout_intent") or layout_params.get("layout_key"))
    if explicit:
        return explicit
    layout = _truthy_text(_get(slide, "layout")).lower()
    intent = _truthy_text(_get(slide, "intent")).lower()
    if visual_owner == "comparison" or "comparison" in intent or layout == "comparison":
        return "matrix"
    if visual_owner in {"diagram", "timeline"} or any(token in intent for token in ("process", "workflow", "architecture")):
        return "process"
    if visual_owner in {"chart", "metric"} or any(token in intent for token in ("data", "traction", "market", "financial")):
        return "dashboard"
    if layout in {"title-only", "hero", "cover", "image-full"} or any(token in intent for token in ("title", "cover", "hero")):
        return "hero"
    if layout in {"split", "two-column", "image-left", "image-right"}:
        return "split"
    return "editorial"


def _safe_regions(slide: Any, layout_params: Mapping[str, Any]) -> list[dict[str, float | str]]:
    regions = layout_params.get("safe_text_regions")
    if isinstance(regions, list) and regions:
        normalized: list[dict[str, float | str]] = []
        for idx, region in enumerate(regions):
            if not isinstance(region, Mapping):
                continue
            try:
                normalized.append(
                    {
                        "id": _truthy_text(region.get("id")) or f"text-region-{idx + 1}",
                        "x": float(region.get("x", 0)),
                        "y": float(region.get("y", 0)),
                        "w": float(region.get("w", region.get("width", 1))),
                        "h": float(region.get("h", region.get("height", 1))),
                    }
                )
            except Exception:
                continue
        if normalized:
            return normalized

    layout = _truthy_text(_get(slide, "layout") or layout_params.get("layout")).lower()
    if layout in {"split", "two_column", "image_right", "comparison"}:
        return [{"id": "primary-copy", "x": 0.05, "y": 0.12, "w": 0.42, "h": 0.76}]
    return [{"id": "primary-copy", "x": 0.08, "y": 0.12, "w": 0.58, "h": 0.76}]


def _contract_primary_kind(primary_kind: str, visual_owner: str) -> str:
    if primary_kind == "diagram_code":
        return "diagram"
    if primary_kind == "comparison_code":
        return "comparison_matrix"
    if primary_kind == "timeline_code":
        return "timeline"
    if primary_kind == "chart_code":
        return "data_chart"
    if primary_kind == "table_code":
        return "table"
    if visual_owner == "chart":
        return "data_chart"
    return primary_kind or "none"


def _image_requirement(slide: Any, primary_kind: str, image_policy: str, visual_plan: Mapping[str, Any]) -> dict[str, Any]:
    image_url = _truthy_text(_get(slide, "image_url"))
    image_prompt = _truthy_text(_get(slide, "image_prompt") or visual_plan.get("image_prompt"))
    role = _truthy_text(_get(slide, "image_role") or visual_plan.get("image_role"))
    prompt_risk = bool(is_text_or_diagram_prompt_risk(image_prompt)) if image_prompt else False

    required = False
    if visual_plan.get("image_required") is True or visual_plan.get("requires_image") is True:
        required = True
    # A decorative / atmospheric background image (``generated_background`` →
    # ``background_only`` policy) must NOT hard-require a resolved asset: when it
    # is missing the slide still renders faithfully on its theme background, so
    # blocking the export would reject a perfectly valid deck (the 409 users hit
    # on text/gradient decks). Only content-bearing imagery — where the slide's
    # meaning depends on the picture (foreground, uploaded asset, screenshot) —
    # genuinely requires a resolved image before release export. A missing
    # background degrades to an optional warning below (handled by ``optional``).
    if primary_kind in {"generated_foreground", "user_asset", "screenshot_asset"}:
        required = True
    if image_policy in FOREGROUND_POLICIES:
        required = True

    # Title/cover/section/closing slides render meaningfully on the theme
    # background — a missing image there is decorative, never a hard blocker.
    # Downgrade an unresolved requirement to optional so a perfectly valid deck
    # (text/gradient title slide whose hero image was never generated) still
    # exports. A resolved image is still honored; this only relaxes the
    # *missing* case.
    if required and not image_url and _is_title_like(slide):
        required = False

    optional = primary_kind == "generated_background" or image_policy in BACKGROUND_POLICIES or bool(image_prompt)
    status = "resolved" if image_url else ("missing_required" if required else "missing_optional" if optional else "not_applicable")

    return {
        "required": required,
        "optional": optional and not required,
        "status": status,
        "role": role or ("background" if image_policy in BACKGROUND_POLICIES else "foreground" if required else "none"),
        "policy": image_policy,
        "url": image_url or None,
        "prompt": image_prompt or None,
        "must_not_contain_text": prompt_risk,
        "fallback_allowed": not required,
    }


def _structured_payload(slide: Any, owner: str) -> dict[str, Any]:
    if owner == "diagram":
        diagram = _get(slide, "process_diagram") or _get(slide, "diagram")
        if isinstance(diagram, Mapping):
            nodes = diagram.get("nodes")
        else:
            nodes = diagram
        return {"kind": "process_diagram", "node_count": len(nodes) if isinstance(nodes, list) else 0}
    if owner == "comparison":
        table = _get(slide, "comparison_table") or _get(slide, "comparison") or {}
        rows = table.get("rows") if isinstance(table, Mapping) else None
        columns = table.get("columns") if isinstance(table, Mapping) else None
        return {
            "kind": "comparison_table",
            "row_count": len(rows) if isinstance(rows, list) else 0,
            "column_count": len(columns) if isinstance(columns, list) else 0,
        }
    if owner == "timeline":
        items = _get(slide, "timeline")
        return {"kind": "timeline", "item_count": len(items) if isinstance(items, list) else 0}
    if owner in {"chart", "metric"}:
        metrics = _get(slide, "metrics") or _get(slide, "stat_blocks")
        chart = _get(slide, "chart_spec") or _get(slide, "chart")
        return {
            "kind": "chart" if chart else "metrics",
            "metric_count": len(metrics) if isinstance(metrics, list) else 0,
            "has_chart_spec": bool(chart),
        }
    return {"kind": owner}


def _diagram_layout_style(slide: Any, node_count: int) -> str:
    intent_layout = f"{_get(slide, 'intent', '')} {_get(slide, 'layout', '')}".lower()
    if "architecture" in intent_layout:
        return "layered_architecture"
    if "network" in intent_layout or "relationship" in intent_layout:
        return "network_graph"
    if "matrix" in intent_layout:
        return "matrix_flow"
    if "timeline" in intent_layout:
        return "timeline_process"
    if node_count >= 6:
        return "bento_flow"
    if node_count >= 4:
        return "pipeline"
    return "pipeline"


def _visual_contracts(slide: Any, owner: str, structured_payload: Mapping[str, Any]) -> dict[str, Any]:
    diagram_contract = None
    comparison_contract = None
    data_viz_contract = None

    if owner == "diagram":
        node_count = int(structured_payload.get("node_count") or 0)
        diagram_contract = {
            "kind": "process_map",
            "layout_style": _diagram_layout_style(slide, node_count),
            "node_count": node_count,
            "edge_count": len((_get(slide, "diagram") or {}).get("edges") or [])
            if isinstance(_get(slide, "diagram"), Mapping)
            else 0,
            "label_policy": "wrap_or_truncate",
            "fallback_policy": "block_if_under_two_nodes",
            "density": "balanced" if node_count <= 5 else "dense",
        }
    elif owner == "comparison":
        comparison_contract = {
            "kind": "comparison_matrix",
            "layout_style": "matrix",
            "row_count": int(structured_payload.get("row_count") or 0),
            "column_count": int(structured_payload.get("column_count") or 0),
            "label_policy": "wrap_cells",
            "fallback_policy": "convert_to_bullet_comparison_or_block",
            "density": "balanced",
        }
    elif owner in {"chart", "metric"}:
        data_viz_contract = {
            "kind": structured_payload.get("kind") or "data_visualization",
            "layout_style": "dashboard",
            "metric_count": int(structured_payload.get("metric_count") or 0),
            "has_chart_spec": bool(structured_payload.get("has_chart_spec")),
            "label_policy": "short_labels",
            "fallback_policy": "metric_cards_or_block",
            "density": "dense",
        }

    return {
        "diagram_contract": diagram_contract,
        "comparison_contract": comparison_contract,
        "data_viz_contract": data_viz_contract,
    }


def _qa_state(
    *,
    slide: Any,
    visual_owner: str,
    primary_kind: str,
    image_requirement: Mapping[str, Any],
    structured_payload: Mapping[str, Any],
) -> dict[str, Any]:
    blockers: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    if image_requirement.get("required") and image_requirement.get("status") != "resolved":
        blockers.append(
            {
                "code": "design_contract_required_image_missing",
                "message": "The selected slide design requires a resolved image asset before export.",
                "target": "image_requirement",
            }
        )
    elif image_requirement.get("optional") and image_requirement.get("status") != "resolved":
        warnings.append(
            {
                "code": "design_contract_optional_image_missing",
                "message": "The slide requested a background/support image but no asset was resolved.",
                "target": "image_requirement",
            }
        )

    if image_requirement.get("must_not_contain_text"):
        warnings.append(
            {
                "code": "design_contract_prompt_text_risk",
                "message": "The image prompt appears to request text, UI, or diagram content inside a generated image.",
                "target": "image_requirement.prompt",
            }
        )

    if visual_owner == "diagram" and int(structured_payload.get("node_count") or 0) < 2:
        blockers.append(
            {
                "code": "design_contract_diagram_data_missing",
                "message": "The slide is assigned to a diagram renderer but has fewer than two diagram nodes.",
                "target": "process_diagram",
            }
        )

    if visual_owner == "comparison" and (
        int(structured_payload.get("row_count") or 0) < 1 or int(structured_payload.get("column_count") or 0) < 2
    ):
        blockers.append(
            {
                "code": "design_contract_comparison_data_missing",
                "message": "The slide is assigned to a comparison renderer but lacks usable rows or columns.",
                "target": "comparison_table",
            }
        )

    if visual_owner in {"image", "diagram", "comparison", "timeline", "chart", "metric"} and primary_kind == "none":
        warnings.append(
            {
                "code": "design_contract_visual_owner_without_kind",
                "message": "The slide has visual ownership metadata without a primary visual kind.",
                "target": "primary_visual_kind",
            }
        )

    return {
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "blockers": blockers,
        "warnings": warnings,
    }


def resolve_design_contract_v3(slide: Any, *, source: str = "resolver") -> dict[str, Any]:
    layout_params = _layout_params(slide)
    visual_contract = _as_dict(layout_params.get("visual_contract"))
    visual_plan = _visual_plan(layout_params)
    primary_kind = _primary_kind(slide, layout_params, visual_contract, visual_plan)
    owner = _visual_owner(slide, primary_kind)
    image_policy = _image_policy(primary_kind, visual_contract, visual_plan, slide)
    layers = _background_layers(slide, layout_params, visual_plan)
    style_family_id = _truthy_text(
        _get(slide, "style_family_id")
        or layout_params.get("style_family_id")
        or visual_plan.get("style_family_id")
        or visual_contract.get("style_family_id")
    )
    palette_id = _truthy_text(layout_params.get("palette_id") or visual_plan.get("palette_id") or visual_contract.get("palette_id"))
    background_signature = background_signature_for_layers(layers, style_family_id=style_family_id, palette_id=palette_id)
    image_requirement = _image_requirement(slide, primary_kind, image_policy, visual_plan)
    structured_payload = _structured_payload(slide, owner)
    visual_contracts = _visual_contracts(slide, owner, structured_payload)
    qa_state = _qa_state(
        slide=slide,
        visual_owner=owner,
        primary_kind=primary_kind,
        image_requirement=image_requirement,
        structured_payload=structured_payload,
    )

    return {
        "version": CONTRACT_VERSION,
        "source": source,
        "slide_id": _slide_id(slide, layout_params),
        "slide_index": _slide_index(slide),
        "slide_type": _truthy_text(_get(slide, "slide_type") or layout_params.get("slide_type")),
        "slide_role": _truthy_text(layout_params.get("slide_role") or visual_plan.get("slide_role") or _get(slide, "layout")) or "content",
        "style_family_id": style_family_id,
        "palette_id": palette_id,
        "primary_visual_kind": _contract_primary_kind(primary_kind, owner),
        "legacy_primary_visual_kind": primary_kind,
        "visual_owner": owner,
        "image_policy": image_policy,
        "background_strategy": _background_strategy(primary_kind, image_policy, layers),
        "background_signature": background_signature,
        "layout_intent": _layout_intent(slide, layout_params, owner),
        "safe_text_regions": _safe_regions(slide, layout_params),
        "image_requirement": image_requirement,
        "structured_visual": structured_payload,
        "diagram_contract": visual_contracts["diagram_contract"],
        "comparison_contract": visual_contracts["comparison_contract"],
        "data_viz_contract": visual_contracts["data_viz_contract"],
        "render_contract": {
            "foreground_image_fit": "contain" if image_policy in FOREGROUND_POLICIES else "cover" if image_policy in BACKGROUND_POLICIES else "none",
            "allow_visual_miniature": owner in {"diagram", "comparison", "timeline", "chart", "metric"},
            "allow_broken_image_placeholder": False,
            "allow_duplicate_visual_renderers": False,
        },
        "qa_state": qa_state,
        "repair_history": [],
    }


def design_contract_blockers(contract: Mapping[str, Any]) -> list[dict[str, str]]:
    qa_state = _as_dict(contract.get("qa_state"))
    blockers = qa_state.get("blockers")
    if not isinstance(blockers, list):
        return []
    normalized: list[dict[str, str]] = []
    for blocker in blockers:
        if not isinstance(blocker, Mapping):
            continue
        normalized.append(
            {
                "code": _truthy_text(blocker.get("code")) or "design_contract_blocker",
                "message": _truthy_text(blocker.get("message")) or "Design contract blocked this slide.",
                "target": _truthy_text(blocker.get("target")) or "design_contract",
            }
        )
    return normalized
