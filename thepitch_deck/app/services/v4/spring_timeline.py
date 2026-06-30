"""Spring-physics animation timeline for V4 slides.

M3 of the slide architecture lowers the existing deterministic AnimationIR
into a stricter AIR timeline with explicit spring constants. The timeline is
JSON-only and is safe to store on compiled slides, motion specs, and frontend
runtime artifacts.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Literal, Mapping

from pydantic import BaseModel, ConfigDict, Field, field_validator


SPRING_TIMELINE_SCHEMA_VERSION = 1
SPRING_TIMELINE_KIND = "barise.v4.spring_timeline"
SPRING_TIMELINE_PROTOCOL = "barise.motion.spring.v1"

TransitionType = Literal[
    "fade",
    "fade-up",
    "fade-down",
    "slide-in",
    "slide-in-right",
    "scale-in",
    "zoom-in",
    "mask-reveal",
    "stagger",
    "pop",
    "blur-in",
    "ken-burns",
    "draw",
    "count-up",
    "pulse",
    "highlight-peak",
    "lift",
]

TriggerType = Literal[
    "on_mount",
    "on_scroll",
    "on_step",
    "on_visible",
    "on_enter",
    "on_hover",
]

_DEFAULT_PHYSICS = {"stiffness": 170.0, "damping": 26.0, "mass": 1.0}
_EFFECT_PHYSICS: dict[str, dict[str, float]] = {
    "fade": {"stiffness": 150.0, "damping": 28.0, "mass": 1.0},
    "fade-up": {"stiffness": 170.0, "damping": 24.0, "mass": 1.0},
    "fade-down": {"stiffness": 170.0, "damping": 24.0, "mass": 1.0},
    "slide-in": {"stiffness": 185.0, "damping": 24.0, "mass": 1.0},
    "slide-in-right": {"stiffness": 185.0, "damping": 24.0, "mass": 1.0},
    "scale-in": {"stiffness": 210.0, "damping": 22.0, "mass": 0.9},
    "zoom-in": {"stiffness": 210.0, "damping": 22.0, "mass": 0.9},
    "pop": {"stiffness": 260.0, "damping": 18.0, "mass": 0.85},
    "blur-in": {"stiffness": 145.0, "damping": 26.0, "mass": 1.05},
    "ken-burns": {"stiffness": 70.0, "damping": 18.0, "mass": 1.8},
    "draw": {"stiffness": 120.0, "damping": 22.0, "mass": 1.1},
    "count-up": {"stiffness": 140.0, "damping": 24.0, "mass": 1.2},
    "pulse": {"stiffness": 230.0, "damping": 20.0, "mass": 0.8},
    "highlight-peak": {"stiffness": 190.0, "damping": 22.0, "mass": 0.9},
    "lift": {"stiffness": 190.0, "damping": 22.0, "mass": 0.9},
    "mask-reveal": {"stiffness": 160.0, "damping": 24.0, "mass": 1.0},
    "stagger": {"stiffness": 170.0, "damping": 24.0, "mass": 1.0},
}
_VALID_TRANSITIONS = set(_EFFECT_PHYSICS.keys())
_TRIGGER_BY_PHASE = {
    "entry": "on_mount",
    "emphasis": "on_visible",
    "hover": "on_hover",
    "exit": "on_step",
}
_TRIGGER_ALIASES = {
    "on-enter": "on_enter",
    "on_enter": "on_enter",
    "on-visible": "on_visible",
    "on_visible": "on_visible",
    "on-hover": "on_hover",
    "on_hover": "on_hover",
    "on-scroll": "on_scroll",
    "on_scroll": "on_scroll",
    "on-step": "on_step",
    "on_step": "on_step",
    "on-mount": "on_mount",
    "on_mount": "on_mount",
}
_TARGET_COUNT_ALIASES: dict[str, tuple[str, ...]] = {
    "features": ("features", "bullets", "items", "cards"),
    "bullets": ("bullets", "features", "items", "cards"),
    "stats": ("stats", "stat-blocks", "stat_blocks", "metrics"),
    "members": ("members", "team-members", "team_members", "team"),
    "columns": ("columns", "comparison-columns", "comparison_columns", "comparison"),
    "milestones": ("milestones", "timeline", "events"),
    "nodes": ("nodes", "diagram-nodes", "diagram_nodes", "diagram"),
}


class _StrictSpringModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


class SpringPhysics(_StrictSpringModel):
    stiffness: float = Field(default=170.0, ge=1.0, le=1000.0)
    damping: float = Field(default=26.0, ge=0.1, le=140.0)
    mass: float = Field(default=1.0, ge=0.1, le=10.0)


class AnimationNode(_StrictSpringModel):
    id: str = Field(min_length=3, max_length=128, pattern=r"^[a-z0-9][a-z0-9._:-]*$")
    element_id: str = Field(min_length=1, max_length=128, pattern=r"^[a-z0-9][a-z0-9._:-]*$")
    target: str = Field(min_length=1, max_length=128, pattern=r"^[a-z0-9][a-z0-9._:-]*$")
    aliases: list[str] = Field(default_factory=list, max_length=16)
    phase: Literal["entry", "emphasis", "hover", "exit"] = "entry"
    transition_type: TransitionType = "fade"
    delay_ms: int = Field(default=0, ge=0, le=120_000)
    duration_ms: int = Field(default=600, ge=0, le=120_000)
    source_duration_ms: int = Field(default=600, ge=0, le=120_000)
    settle_duration_ms: int = Field(default=600, ge=0, le=120_000)
    physics: SpringPhysics = Field(default_factory=SpringPhysics)
    trigger: TriggerType = "on_mount"
    easing: str = Field(default="ease-out", max_length=32)
    stagger_index: int | None = Field(default=None, ge=0, le=256)
    stagger_ms: int | None = Field(default=None, ge=0, le=5_000)
    motion_props: dict[str, Any] = Field(default_factory=dict)
    css_variables: dict[str, str] = Field(default_factory=dict)

    @field_validator("aliases")
    @classmethod
    def _clean_aliases(cls, values: list[str]) -> list[str]:
        clean: list[str] = []
        for value in values:
            text = _slug(value)
            if text and text not in clean:
                clean.append(text)
        return clean


def build_spring_timeline(
    *,
    animation_ir: Mapping[str, Any] | None,
    motion_spec: Mapping[str, Any] | None = None,
    target_counts: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a strict spring timeline from existing AnimationIR.

    ``target_counts`` lets the compiler expand consumer-side stagger groups
    such as ``features`` or ``stats`` into real child nodes when the slide
    payload already knows how many children exist.
    """

    ir = animation_ir if isinstance(animation_ir, Mapping) else {}
    counts = _normalize_target_counts(target_counts)
    intensity = _motion_intensity(motion_spec)

    source_entries: list[Mapping[str, Any]] = []
    for phase, ir_key in (
        ("entry", "entries"),
        ("emphasis", "emphasis"),
        ("hover", "hover"),
        ("exit", "exit"),
    ):
        for entry in ir.get(ir_key) or []:
            if isinstance(entry, Mapping):
                source_entries.append({**entry, "phase": str(entry.get("phase") or phase)})

    nodes: list[dict[str, Any]] = []
    for source in source_entries:
        for expanded in _expand_for_known_children(source, counts):
            node = _build_node(expanded, intensity=intensity)
            nodes.append(node.to_dict())

    nodes.sort(key=lambda item: (
        item.get("delay_ms", 0),
        item.get("stagger_index", -1) if item.get("stagger_index") is not None else -1,
        item.get("element_id", ""),
    ))

    total_duration_ms = max(
        (int(node.get("delay_ms") or 0) + int(node.get("duration_ms") or 0) for node in nodes),
        default=0,
    )
    entry_duration_ms = max(
        (
            int(node.get("delay_ms") or 0) + int(node.get("duration_ms") or 0)
            for node in nodes
            if node.get("phase") == "entry"
        ),
        default=0,
    )
    max_gap = max(
        (
            int(node.get("stagger_ms") or 0)
            for node in nodes
            if node.get("stagger_ms") is not None
        ),
        default=0,
    )

    timeline: dict[str, Any] = {
        "schema_version": SPRING_TIMELINE_SCHEMA_VERSION,
        "version": SPRING_TIMELINE_SCHEMA_VERSION,
        "kind": SPRING_TIMELINE_KIND,
        "protocol": SPRING_TIMELINE_PROTOCOL,
        "source": "animation_ir",
        "animation_ir_fingerprint": str(ir.get("fingerprint") or ""),
        "coordinate_space": "normalized_16_9",
        "spring_defaults": dict(_DEFAULT_PHYSICS),
        "stagger_policy": {
            "delay_gap_multiplier": max_gap,
            "delay_gap_ms": max_gap,
            "formula": "delay_ms = base_delay_ms + index * delay_gap_multiplier",
            "expanded_known_children": True,
        },
        "node_count": len(nodes),
        "nodes": nodes,
        "total_duration_ms": total_duration_ms,
        "entry_duration_ms": entry_duration_ms,
        "css_variables": {
            "--barise-spring-active": "1",
            "--barise-spring-default-stiffness": _num(_DEFAULT_PHYSICS["stiffness"]),
            "--barise-spring-default-damping": _num(_DEFAULT_PHYSICS["damping"]),
            "--barise-spring-default-mass": _num(_DEFAULT_PHYSICS["mass"]),
            "--barise-spring-total-duration": f"{total_duration_ms}ms",
            "--barise-spring-entry-duration": f"{entry_duration_ms}ms",
        },
        "qa": {
            "required": True,
            "checks": [
                "spring_physics_present",
                "sequential_stagger_delays",
                "css_variables_sanitized",
                "motion_props_spring_transition",
            ],
            "stagger_delay_formula": "delay_ms = base_delay_ms + index * delay_gap_multiplier",
            "sequential_stagger_delays": _sequential_stagger_ok(nodes),
        },
    }
    timeline["fingerprint"] = _fingerprint(timeline)
    return timeline


def attach_spring_timeline_to_motion_spec(
    motion_spec: Mapping[str, Any] | None,
    spring_timeline: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Return a new MotionSpec dict with the M3 timeline attached."""

    spec = dict(motion_spec or {})
    timeline = dict(spring_timeline or {})
    if not timeline:
        return spec

    total_ms = _coerce_int(timeline.get("total_duration_ms"), 0)
    duration_ms = _coerce_int(spec.get("duration_ms"), 0)
    if total_ms > duration_ms:
        spec["duration_ms"] = total_ms

    adapters = list(spec.get("allowed_adapters") or [])
    if "spring-css" not in adapters:
        adapters.append("spring-css")
    if "framer-motion-spring" not in adapters:
        adapters.append("framer-motion-spring")

    spec.update({
        "spring_timeline": timeline,
        "timeline_protocol": timeline.get("protocol") or SPRING_TIMELINE_PROTOCOL,
        "spring_timeline_fingerprint": timeline.get("fingerprint") or "",
        "spring_runtime": {
            "adapter": "css-variable-spring",
            "deterministic": True,
            "node_count": timeline.get("node_count") or 0,
            "frontend_contract": "motion-layer data targets consume normalized spring nodes",
        },
        "allowed_adapters": adapters,
    })
    spec["fingerprint"] = _fingerprint(spec)
    return spec


def _expand_for_known_children(
    entry: Mapping[str, Any],
    target_counts: Mapping[str, int],
) -> list[dict[str, Any]]:
    target = _slug(str(entry.get("target") or "el"))
    stagger_ms = _coerce_int(entry.get("stagger_ms"), 0, hi=5_000)
    has_explicit_stagger = entry.get("stagger_index") is not None or re.search(r"\.\d+$", target)
    count = _count_for_target(target, target_counts)
    if stagger_ms <= 0 or has_explicit_stagger or count <= 1:
        return [dict(entry, target=target)]

    out: list[dict[str, Any]] = []
    base_delay = _coerce_int(entry.get("delay_ms"), 0)
    for index in range(min(count, 64)):
        child = dict(entry)
        child["target"] = f"{target}.{index}"
        child["id"] = f"{entry.get('id') or _slug(str(entry.get('phase') or 'entry')) + '-' + target}-{index}"
        child["delay_ms"] = base_delay + (index * stagger_ms)
        child["stagger_index"] = index
        child["stagger_ms"] = stagger_ms
        out.append(child)
    return out


def _build_node(entry: Mapping[str, Any], *, intensity: str) -> AnimationNode:
    target = _slug(str(entry.get("target") or "el"))
    effect = _transition_type(str(entry.get("effect") or "fade"))
    phase = _phase(str(entry.get("phase") or "entry"))
    physics = SpringPhysics(**_physics_for(effect, intensity=intensity))
    source_duration_ms = _coerce_int(entry.get("duration_ms"), 600, hi=120_000)
    settle_duration_ms = _settling_duration_ms(physics)
    duration_ms = max(source_duration_ms, settle_duration_ms)
    delay_ms = _coerce_int(entry.get("delay_ms"), 0, hi=120_000)
    stagger_ms = (
        _coerce_int(entry.get("stagger_ms"), 0, hi=5_000)
        if entry.get("stagger_ms") is not None
        else None
    )
    stagger_index = (
        _coerce_int(entry.get("stagger_index"), 0, hi=256)
        if entry.get("stagger_index") is not None
        else _index_from_target(target)
    )
    trigger = _trigger(str(entry.get("trigger") or ""), phase=phase)
    css_variables = _node_css_variables(
        effect=effect,
        delay_ms=delay_ms,
        duration_ms=duration_ms,
        physics=physics,
    )
    motion = _node_motion_props(
        effect=effect,
        delay_ms=delay_ms,
        duration_ms=duration_ms,
        physics=physics,
    )
    return AnimationNode(
        id=_slug(str(entry.get("id") or f"{phase}-{target}")),
        element_id=target,
        target=target,
        aliases=_target_aliases(target),
        phase=phase,
        transition_type=effect,
        delay_ms=delay_ms,
        duration_ms=duration_ms,
        source_duration_ms=source_duration_ms,
        settle_duration_ms=settle_duration_ms,
        physics=physics,
        trigger=trigger,
        easing=str(entry.get("easing") or "ease-out"),
        stagger_index=stagger_index,
        stagger_ms=stagger_ms,
        motion_props=motion,
        css_variables=css_variables,
    )


def _node_motion_props(
    *,
    effect: str,
    delay_ms: int,
    duration_ms: int,
    physics: SpringPhysics,
) -> dict[str, Any]:
    vector = _motion_vector(effect)
    return {
        "initial": vector["initial"],
        "animate": vector["animate"],
        "transition": {
            "type": "spring",
            "stiffness": physics.stiffness,
            "damping": physics.damping,
            "mass": physics.mass,
            "delay": round(delay_ms / 1000.0, 3),
            "duration": round(duration_ms / 1000.0, 3),
        },
    }


def _node_css_variables(
    *,
    effect: str,
    delay_ms: int,
    duration_ms: int,
    physics: SpringPhysics,
) -> dict[str, str]:
    vector = _motion_vector(effect)
    return {
        "--barise-layer-delay": f"{delay_ms}ms",
        "--barise-layer-duration": f"{duration_ms}ms",
        "--barise-layer-stiffness": _num(physics.stiffness),
        "--barise-layer-damping": _num(physics.damping),
        "--barise-layer-mass": _num(physics.mass),
        "--barise-layer-easing": _spring_bezier(physics),
        "--barise-layer-x": vector["css"]["x"],
        "--barise-layer-y": vector["css"]["y"],
        "--barise-layer-scale-from": vector["css"]["scale_from"],
        "--barise-layer-scale-overshoot": vector["css"]["scale_overshoot"],
        "--barise-layer-opacity-from": vector["css"]["opacity_from"],
    }


def _motion_vector(effect: str) -> dict[str, Any]:
    if effect == "fade-up":
        return _vector({"opacity": 0, "y": 16}, {"opacity": 1, "y": 0}, y="16px")
    if effect == "fade-down":
        return _vector({"opacity": 0, "y": -16}, {"opacity": 1, "y": 0}, y="-16px")
    if effect == "slide-in":
        return _vector({"opacity": 0, "x": -24}, {"opacity": 1, "x": 0}, x="-24px")
    if effect == "slide-in-right":
        return _vector({"opacity": 0, "x": 24}, {"opacity": 1, "x": 0}, x="24px")
    if effect in {"scale-in", "zoom-in"}:
        return _vector({"opacity": 0, "scale": 0.94}, {"opacity": 1, "scale": 1}, scale_from="0.94")
    if effect == "pop":
        return _vector(
            {"opacity": 0, "scale": 0.85},
            {"opacity": 1, "scale": 1},
            scale_from="0.85",
            scale_overshoot="1.035",
        )
    if effect == "draw":
        return _vector({"opacity": 0, "x": -8}, {"opacity": 1, "x": 0}, x="-8px")
    if effect == "count-up":
        return _vector({"opacity": 0.82}, {"opacity": 1}, opacity_from="0.82")
    if effect == "lift":
        return _vector({"y": 0}, {"y": -3}, y="3px")
    if effect == "ken-burns":
        return _vector({"scale": 1.0}, {"scale": 1.08}, opacity_from="1", scale_overshoot="1.02")
    return _vector({"opacity": 0}, {"opacity": 1})


def _vector(
    initial: dict[str, Any],
    animate: dict[str, Any],
    *,
    x: str = "0px",
    y: str = "0px",
    scale_from: str = "1",
    scale_overshoot: str = "1.012",
    opacity_from: str = "0",
) -> dict[str, Any]:
    return {
        "initial": initial,
        "animate": animate,
        "css": {
            "x": x,
            "y": y,
            "scale_from": scale_from,
            "scale_overshoot": scale_overshoot,
            "opacity_from": opacity_from,
        },
    }


def _physics_for(effect: str, *, intensity: str) -> dict[str, float]:
    values = dict(_EFFECT_PHYSICS.get(effect) or _DEFAULT_PHYSICS)
    if intensity == "high":
        values["stiffness"] *= 1.12
        values["damping"] *= 0.94
    elif intensity == "low":
        values["stiffness"] *= 0.94
        values["damping"] *= 1.04
    return {key: round(value, 3) for key, value in values.items()}


def _settling_duration_ms(physics: SpringPhysics) -> int:
    omega = math.sqrt(physics.stiffness / physics.mass)
    zeta = physics.damping / (2.0 * math.sqrt(physics.stiffness * physics.mass))
    if zeta <= 0:
        seconds = 0.6
    else:
        seconds = 4.0 / (zeta * omega)
    return _coerce_int(round(seconds * 1000), 600, lo=240, hi=1400)


def _spring_bezier(physics: SpringPhysics) -> str:
    zeta = physics.damping / (2.0 * math.sqrt(physics.stiffness * physics.mass))
    if zeta < 0.72:
        return "cubic-bezier(0.17, 0.89, 0.32, 1.18)"
    if zeta < 0.95:
        return "cubic-bezier(0.16, 1, 0.32, 1)"
    return "cubic-bezier(0.22, 1, 0.36, 1)"


def _target_aliases(target: str) -> list[str]:
    aliases = [target]
    parent, index = _split_indexed_target(target)
    family_aliases = {
        "features": ("bullets", "bullet", "items", "item", "cards", "card"),
        "bullets": ("features", "bullet", "items", "item"),
        "stats": ("stat", "metric", "chart"),
        "members": ("team", "member", "team_members"),
        "columns": ("column", "comparison"),
        "milestones": ("timeline", "event"),
        "nodes": ("node", "diagram"),
        "image": ("visual", "background"),
        "chart": ("visual", "stats"),
        "body": ("copy",),
        "subheadline": ("copy",),
    }.get(parent, ())
    for alias in family_aliases:
        aliases.append(f"{alias}.{index}" if index is not None else alias)
    return aliases


def _normalize_target_counts(value: Mapping[str, Any] | None) -> dict[str, int]:
    out: dict[str, int] = {}
    if not isinstance(value, Mapping):
        return out
    for key, raw in value.items():
        text = _slug(str(key))
        if not text:
            continue
        out[text] = _coerce_int(raw, 0, hi=64)
    return out


def _count_for_target(target: str, counts: Mapping[str, int]) -> int:
    parent = _split_indexed_target(target)[0]
    keys = (parent,) + _TARGET_COUNT_ALIASES.get(parent, ())
    return max((_coerce_int(counts.get(key), 0, hi=64) for key in keys), default=0)


def _sequential_stagger_ok(nodes: list[Mapping[str, Any]]) -> bool:
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for node in nodes:
        if node.get("stagger_index") is None or node.get("stagger_ms") is None:
            continue
        parent = _split_indexed_target(str(node.get("element_id") or ""))[0]
        groups.setdefault(parent, []).append(node)
    for group_nodes in groups.values():
        ordered = sorted(group_nodes, key=lambda item: int(item.get("stagger_index") or 0))
        if not ordered:
            continue
        base_delay = int(ordered[0].get("delay_ms") or 0)
        gap = int(ordered[0].get("stagger_ms") or 0)
        for node in ordered:
            index = int(node.get("stagger_index") or 0)
            if int(node.get("delay_ms") or 0) != base_delay + (index * gap):
                return False
    return True


def _motion_intensity(motion_spec: Mapping[str, Any] | None) -> str:
    effects = motion_spec.get("effects") if isinstance(motion_spec, Mapping) else None
    if isinstance(effects, Mapping):
        text = str(effects.get("intensity") or "").strip().lower()
        if text in {"low", "medium", "high"}:
            return text
    return "medium"


def _transition_type(value: str) -> TransitionType:
    effect = _slug(value)
    if effect not in _VALID_TRANSITIONS:
        return "fade"
    return effect  # type: ignore[return-value]


def _trigger(value: str, *, phase: str) -> TriggerType:
    text = _TRIGGER_ALIASES.get(value.strip().lower(), "")
    if text:
        return text  # type: ignore[return-value]
    return _TRIGGER_BY_PHASE.get(phase, "on_mount")  # type: ignore[return-value]


def _phase(value: str) -> Literal["entry", "emphasis", "hover", "exit"]:
    text = value.strip().lower()
    if text in {"entry", "emphasis", "hover", "exit"}:
        return text  # type: ignore[return-value]
    return "entry"


def _split_indexed_target(target: str) -> tuple[str, int | None]:
    match = re.match(r"^(?P<parent>[a-z0-9][a-z0-9._:-]*?)\.(?P<index>\d+)$", target)
    if not match:
        return target, None
    return match.group("parent"), int(match.group("index"))


def _index_from_target(target: str) -> int | None:
    return _split_indexed_target(target)[1]


def _coerce_int(value: Any, default: int, *, lo: int = 0, hi: int = 120_000) -> int:
    try:
        out = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, out))


def _slug(value: str) -> str:
    text = (value or "").strip().lower().replace("_", "-")
    text = re.sub(r"[^a-z0-9.:-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text or "el"


def _num(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _fingerprint(payload: Mapping[str, Any]) -> str:
    clean = {key: value for key, value in payload.items() if key != "fingerprint"}
    serialized = json.dumps(clean, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha1(serialized.encode("utf-8")).hexdigest()[:12]
