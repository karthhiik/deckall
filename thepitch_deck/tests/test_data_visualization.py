from __future__ import annotations

from app.services.v4.data_visualization import (
    DATA_VISUALIZATION_PROTOCOL,
    build_data_visualization_spec,
)
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.slide_compiler import compile_slide


def test_data_visualization_selects_trend_chart_from_grounded_chart_data() -> None:
    slide = GeneratedSlide(
        index=2,
        intent="traction",
        layout="chart-focus",
        headline="Revenue grew sharply in Q3",
        chart={
            "type": "bar",
            "title": "Quarterly revenue",
            "unit": "$",
            "source": "Founder CRM export",
            "data": [
                {"label": "Q1", "value": 4},
                {"label": "Q2", "value": 8},
                {"label": "Q3", "value": 13},
                {"label": "Q4", "value": 16},
            ],
        },
    )

    spec = build_data_visualization_spec(slide=slide)

    assert spec["protocol"] == DATA_VISUALIZATION_PROTOCOL
    assert spec["status"] == "ready"
    assert spec["communication_intent"] == "trend"
    assert spec["render_strategy"] == "line_chart"
    assert spec["chart"]["type"] == "line"
    assert spec["chart"]["highlight_label"] == "Q3"
    assert spec["integrity"]["no_generated_values"] is True
    assert spec["qa"]["generated_without_new_facts"] is True


def test_sparse_chart_degrades_to_metric_cards_in_compiled_slide() -> None:
    slide = GeneratedSlide(
        index=3,
        intent="market",
        layout="chart-focus",
        headline="Two pilots show early pull",
        chart={
            "type": "bar",
            "title": "Early demand",
            "unit": "customers",
            "source": "Founder pipeline",
            "data": [
                {"label": "Pilot", "value": 2},
                {"label": "Paid", "value": 1},
            ],
        },
    )

    compiled = compile_slide(slide=slide, deck_title="M4 Test Deck")
    spec = compiled["data_visualization_spec"]
    kit_props = compiled["artifacts"]["kit_jsx"]["props_json"]

    assert compiled["kit_component"] == "StatHero"
    assert spec["status"] == "degraded"
    assert spec["render_strategy"] == "metric_cards"
    assert spec["degradation_reason"] == "chart_requires_at_least_3_numeric_values"
    assert spec["integrity"]["degradation_applied"] is True
    assert kit_props["stats"][0]["label"] == "Pilot"
    assert kit_props["stats"][0]["value"] == "2 customers"
    assert kit_props["dataVisualization"]["fingerprint"] == spec["fingerprint"]
    assert compiled["artifacts"]["kit_jsx"]["data_visualization_spec"]["fingerprint"] == spec["fingerprint"]
    assert compiled["render_qa"]["data_visualization_fingerprint"] == spec["fingerprint"]
    assert any(
        "data_visualization_compiled" in snapshot["checks"]
        for snapshot in compiled["render_qa"]["snapshots"]
    )
