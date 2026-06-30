from __future__ import annotations

from app.services.v4.animation_ir import build_animation_ir
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.slide_compiler import compile_slide
from app.services.v4.spring_timeline import (
    SPRING_TIMELINE_PROTOCOL,
    build_spring_timeline,
)


def test_spring_timeline_expands_known_stagger_children() -> None:
    plan = {
        "entry": [
            {
                "target": "features",
                "effect": "fade-up",
                "duration_ms": 420,
                "delay_ms": 200,
                "stagger_ms": 80,
                "easing": "ease-out",
            }
        ],
        "emphasis": [],
        "hover": [],
        "exit": [],
        "transition": "fade",
    }
    ir = build_animation_ir(plan)

    timeline = build_spring_timeline(
        animation_ir=ir,
        target_counts={"features": 4},
    )

    assert timeline["protocol"] == SPRING_TIMELINE_PROTOCOL
    assert timeline["node_count"] == 4
    assert [node["element_id"] for node in timeline["nodes"]] == [
        "features.0",
        "features.1",
        "features.2",
        "features.3",
    ]
    assert [node["delay_ms"] for node in timeline["nodes"]] == [200, 280, 360, 440]
    assert timeline["stagger_policy"]["formula"] == "delay_ms = base_delay_ms + index * delay_gap_multiplier"
    assert timeline["qa"]["sequential_stagger_delays"] is True
    first = timeline["nodes"][0]
    assert first["physics"]["stiffness"] > 0
    assert first["motion_props"]["transition"]["type"] == "spring"
    assert "bullet.0" in first["aliases"]


def test_compile_slide_attaches_spring_timeline_contract() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="solution",
        layout="grid-3",
        headline="Automated diligence saves operator time",
        bullets=[
            "Evidence is collected before the meeting.",
            "Risk notes stay tied to source material.",
            "Teams can review the same facts.",
        ],
    )

    compiled = compile_slide(slide=slide, deck_title="Spring Test Deck")

    timeline = compiled["spring_timeline"]
    assert timeline["protocol"] == SPRING_TIMELINE_PROTOCOL
    assert timeline["node_count"] >= 1
    assert compiled["motion_spec"]["spring_timeline"]["fingerprint"] == timeline["fingerprint"]
    assert compiled["motion_spec"]["spring_runtime"]["adapter"] == "css-variable-spring"
    assert compiled["artifacts"]["kit_jsx"]["spring_timeline"]["fingerprint"] == timeline["fingerprint"]
    assert compiled["artifacts"]["engine"]["spring_timeline"]["fingerprint"] == timeline["fingerprint"]
    assert compiled["artifacts"]["reveal_legacy"]["spring_timeline"]["fingerprint"] == timeline["fingerprint"]
    assert compiled["render_qa"]["spring_timeline_fingerprint"] == timeline["fingerprint"]
    assert any(
        "spring_timeline_resolved" in snapshot["checks"]
        for snapshot in compiled["render_qa"]["snapshots"]
    )
