"""Deterministic visual contract for Server4 slide rendering.

The contract is the boundary between content generation, Kimi design direction,
image generation, frontend rendering, and export QA. It prevents invalid mixes
such as generated foreground images plus code diagrams on the same slide.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from app.services.v4.design_contract_v3 import resolve_design_contract_v3
from app.services.v4.image_prompt_policy import is_text_or_diagram_prompt_risk

STRUCTURED_FIELDS = ("diagram", "chart", "table", "timeline", "comparison")
CODE_KIND_BY_FIELD = {
    "diagram": "diagram_code",
    "chart": "chart_code",
    "table": "table_code",
    "timeline": "timeline_code",
    "comparison": "comparison_code",
}

PRIMARY_KINDS = {
    "none",
    "generated_background",
    "generated_foreground",
    "diagram_code",
    "chart_code",
    "table_code",
    "timeline_code",
    "comparison_code",
    "screenshot_asset",
    "user_asset",
}
SECONDARY_KINDS = {"none", "background_atmosphere", "decorative_pattern", "icon_set"}
IMAGE_POLICIES = {"none", "background_only", "foreground_contain", "foreground_cover", "user_asset_only"}
OPTIONAL_IMAGE_ROLES = {
    "ambient",
    "atmosphere",
    "atmospheric_support",
    "background",
    "decorative_background",
    "hero_background",
    "texture",
}
IMAGE_REQUIREMENTS = {"none", "optional", "required"}
DIAGRAM_STYLES = {
    "none",
    "pipeline",
    "radial_map",
    "swimlane",
    "matrix",
    "layered_architecture",
    "network_graph",
    "bento_flow",
}
BACKGROUND_TREATMENTS = {
    "solid",
    "mesh",
    "grid",
    "image_atmosphere",
    "duotone",
    "editorial_surface",
    "brand_hero",
}


@dataclass
class VisualContract:
    schema_version: str = "visual-contract.v2"
    primary_visual_kind: str = "none"
    secondary_visual_kind: str = "decorative_pattern"
    image_policy: str = "none"
    diagram_style: str = "none"
    background_treatment: str = "editorial_surface"
    layout_balance: str = "split"
    safe_text_region: str = "left"
    forbidden_combinations: list[str] = field(default_factory=list)
    status: str = "valid"
    errors: list[str] = field(default_factory=list)
    source: str = "deterministic"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "primary_visual_kind": self.primary_visual_kind,
            "secondary_visual_kind": self.secondary_visual_kind,
            "image_policy": self.image_policy,
            "diagram_style": self.diagram_style,
            "background_treatment": self.background_treatment,
            "layout_balance": self.layout_balance,
            "safe_text_region": self.safe_text_region,
            "forbidden_combinations": list(self.forbidden_combinations),
            "status": self.status,
            "errors": list(self.errors),
            "source": self.source,
        }


def _get(slide: Any, name: str, default: Any = None) -> Any:
    if isinstance(slide, dict):
        return slide.get(name, default)
    return getattr(slide, name, default)


def _layout_params(slide: Any) -> dict[str, Any]:
    value = _get(slide, "layout_params", {})
    return value if isinstance(value, dict) else {}


def _first_structured_field(slide: Any) -> str | None:
    for field_name in STRUCTURED_FIELDS:
        value = _get(slide, field_name)
        if isinstance(value, dict) and value:
            if field_name == "diagram":
                nodes = value.get("nodes") if isinstance(value.get("nodes"), list) else []
                if nodes:
                    return field_name
            else:
                return field_name
    return None


def _coerce(value: Any, allowed: Iterable[str], default: str) -> str:
    text = str(value or "").strip().lower().replace("-", "_")
    return text if text in allowed else default


def _style_to_background_treatment(style: Any) -> str:
    text = str(style or "").strip().lower().replace("-", "_")
    if text in {"mesh_gradient", "brand_hero"}:
        return "mesh" if text == "mesh_gradient" else "brand_hero"
    if text in {"cyber_grid", "data_surface"}:
        return "grid"
    if text in {"image_led"}:
        return "image_atmosphere"
    if text in {"duotone", "luxury_metallic"}:
        return "duotone"
    if text in BACKGROUND_TREATMENTS:
        return text
    return "editorial_surface"


def _normalized_image_role(*candidates: Any) -> str:
    for candidate in candidates:
        text = str(candidate or "").strip().lower().replace("-", "_")
        if not text or text == "none":
            continue
        if text in {
            "hero_background",
            "atmospheric_support",
            "background",
            "decorative_background",
            "ambient",
            "atmosphere",
            "texture",
            "split_visual",
            "supporting_visual",
            "product_proof",
        }:
            return text
    return ""


def _diagram_style(slide: Any, lp: dict[str, Any]) -> str:
    requested = _coerce(
        lp.get("diagram_style")
        or (lp.get("visual_plan") if isinstance(lp.get("visual_plan"), dict) else {}).get("diagram_style"),
        DIAGRAM_STYLES,
        "none",
    )
    if requested != "none":
        return requested
    intent_layout = f"{_get(slide, 'intent', '')} {_get(slide, 'layout', '')}".lower()
    if "architecture" in intent_layout:
        return "layered_architecture"
    if "network" in intent_layout or "ecosystem" in intent_layout:
        return "network_graph"
    if "matrix" in intent_layout or "comparison" in intent_layout:
        return "matrix"
    if "lane" in intent_layout:
        return "swimlane"
    return "pipeline"


def build_visual_contract(slide: Any, *, source: str = "deterministic") -> dict[str, Any]:
    lp = _layout_params(slide)
    visual_plan = lp.get("visual_plan") if isinstance(lp.get("visual_plan"), dict) else {}
    rd = _get(slide, "render_decision", {}) if isinstance(_get(slide, "render_decision", {}), dict) else {}
    structured = _first_structured_field(slide)
    image_url = bool(_get(slide, "image_url") or _get(slide, "imageUrl"))
    image_prompt = str(_get(slide, "image_prompt", "") or lp.get("image_prompt") or "")
    image_role = _normalized_image_role(lp.get("image_role"), visual_plan.get("image_role"))
    modality = str(rd.get("modality") or "").lower()

    contract = VisualContract(source=source)
    contract.background_treatment = _style_to_background_treatment(lp.get("background_style"))
    contract.safe_text_region = str(
        lp.get("safe_text_region")
        or visual_plan.get("safe_text_region")
        or "left"
    )

    if structured:
        contract.primary_visual_kind = CODE_KIND_BY_FIELD[structured]
        contract.secondary_visual_kind = "background_atmosphere"
        contract.image_policy = "background_only" if image_url or image_prompt else "none"
        if structured == "diagram":
            contract.diagram_style = _diagram_style(slide, lp)
        contract.forbidden_combinations.append("generated_foreground_with_structured_visual")
    elif image_url or image_prompt or modality == "image":
        if image_role in {"hero_background", "atmospheric_support"} or image_role == "background":
            contract.primary_visual_kind = "generated_background"
            contract.secondary_visual_kind = "none"
            contract.image_policy = "background_only"
            contract.background_treatment = "image_atmosphere"
        else:
            contract.primary_visual_kind = "generated_foreground"
            contract.secondary_visual_kind = "decorative_pattern"
            contract.image_policy = "foreground_contain"
    else:
        contract.primary_visual_kind = "none"
        contract.secondary_visual_kind = "decorative_pattern"
        contract.image_policy = "none"

    if is_text_or_diagram_prompt_risk(image_prompt) and contract.primary_visual_kind == "generated_foreground":
        contract.errors.append("image_prompt_text_or_diagram_risk")
        contract.primary_visual_kind = "none"
        contract.image_policy = "none"

    if contract.primary_visual_kind not in PRIMARY_KINDS:
        contract.errors.append("invalid_primary_visual_kind")
        contract.primary_visual_kind = "none"
    if contract.secondary_visual_kind not in SECONDARY_KINDS:
        contract.errors.append("invalid_secondary_visual_kind")
        contract.secondary_visual_kind = "none"
    if contract.image_policy not in IMAGE_POLICIES:
        contract.errors.append("invalid_image_policy")
        contract.image_policy = "none"
    if contract.diagram_style not in DIAGRAM_STYLES:
        contract.errors.append("invalid_diagram_style")
        contract.diagram_style = "pipeline" if contract.primary_visual_kind == "diagram_code" else "none"

    severe = [e for e in contract.errors if e.startswith("invalid_")]
    contract.status = "repaired" if contract.errors and not severe else "invalid" if severe else "valid"
    return contract.to_dict()


def image_requirement_from_contract(
    *,
    layout_params: dict[str, Any] | None = None,
    render_decision: dict[str, Any] | None = None,
) -> str:
    """Classify unresolved imagery as none, optional, or required.

    Semantic/user-facing foreground assets are export blockers until resolved.
    Code-rendered slides can treat atmospheric support as optional. Slides
    whose primary visual is a generated background cannot: without a resolved
    image, the renderer shows the exact missing-background defects that visual
    QA blocks before export.
    """
    lp = layout_params if isinstance(layout_params, dict) else {}
    rd = render_decision if isinstance(render_decision, dict) else {}
    design_contract = lp.get("design_contract_v3") if isinstance(lp.get("design_contract_v3"), dict) else {}
    if not design_contract and isinstance(lp.get("design_contract"), dict):
        design_contract = lp.get("design_contract") or {}
    image_req_v3 = design_contract.get("image_requirement") if isinstance(design_contract, dict) else {}
    if isinstance(image_req_v3, dict):
        if image_req_v3.get("required") is True:
            return "required"
        if image_req_v3.get("optional") is True:
            return "optional"
    contract = lp.get("visual_contract") if isinstance(lp.get("visual_contract"), dict) else {}
    visual_plan = lp.get("visual_plan") if isinstance(lp.get("visual_plan"), dict) else {}
    image_policy = str(contract.get("image_policy") or lp.get("image_policy") or "").lower()
    primary_kind = str(contract.get("primary_visual_kind") or "").lower()
    image_role = _normalized_image_role(lp.get("image_role"), visual_plan.get("image_role"))
    modality = str(rd.get("modality") or "").lower()

    if image_policy == "none":
        return "none"
    if image_policy in {"foreground_contain", "foreground_cover", "user_asset_only"}:
        return "required"
    if image_policy == "background_only":
        if primary_kind.endswith("_code"):
            return "optional"
        if primary_kind == "generated_background":
            return "required"
        if image_role in OPTIONAL_IMAGE_ROLES:
            return "optional"
        return "required"
    if primary_kind.endswith("_code"):
        return "none"
    if image_role in OPTIONAL_IMAGE_ROLES:
        return "optional"
    if bool(lp.get("needs_image")) or visual_plan.get("needs_image") is True:
        return "required"
    if modality == "image":
        return "required"
    return "none"


def image_requirement_for_slide(slide: Any) -> str:
    rd = _get(slide, "render_decision", {})
    return image_requirement_from_contract(
        layout_params=_layout_params(slide),
        render_decision=rd if isinstance(rd, dict) else {},
    )


def apply_visual_contract(slide: Any, *, source: str = "deterministic") -> dict[str, Any]:
    contract = build_visual_contract(slide, source=source)
    lp = dict(_layout_params(slide))
    lp["visual_contract"] = contract
    lp["visual_contract_status"] = contract["status"]
    lp["visual_contract_errors"] = contract["errors"]
    lp["diagram_style"] = contract["diagram_style"]
    lp["background_treatment"] = contract["background_treatment"]
    lp["image_policy"] = contract["image_policy"]
    if contract["primary_visual_kind"].endswith("_code"):
        lp["needs_image"] = contract["image_policy"] == "background_only"
        lp["image_role"] = "atmospheric_support" if lp["needs_image"] else "none"
        if contract["image_policy"] == "none":
            if not _get(slide, "image_url"):
                setattr(slide, "image_prompt", None)
    elif contract["image_policy"] == "foreground_contain":
        setattr(slide, "image_fit", "contain")
    elif contract["image_policy"] == "background_only":
        lp["needs_image"] = True
        lp["image_role"] = _normalized_image_role(lp.get("image_role"), "atmospheric_support") or "atmospheric_support"
        setattr(slide, "image_fit", "cover")
        if _get(slide, "image_url") or _get(slide, "image_prompt"):
            setattr(slide, "image_position", "background")

    lp["image_requirement"] = image_requirement_from_contract(
        layout_params=lp,
        render_decision=_get(slide, "render_decision", {}) if isinstance(_get(slide, "render_decision", {}), dict) else {},
    )
    setattr(slide, "layout_params", lp)
    design_contract = resolve_design_contract_v3(slide, source=source)
    image_requirement_v3 = design_contract.get("image_requirement") if isinstance(design_contract, dict) else {}
    if isinstance(image_requirement_v3, dict):
        if image_requirement_v3.get("required") is True:
            lp["image_requirement"] = "required"
        elif image_requirement_v3.get("optional") is True:
            lp["image_requirement"] = "optional"
    lp["design_contract_v3"] = design_contract
    lp["design_contract"] = design_contract
    lp["visual_owner"] = design_contract.get("visual_owner")
    lp["background_signature"] = design_contract.get("background_signature")
    contract["design_contract_v3"] = design_contract

    setattr(slide, "layout_params", lp)
    setattr(slide, "visual_contract", contract)
    setattr(slide, "design_contract_v3", design_contract)
    return contract
