"""Contract test: the writer prompt's documented visual shapes must compile
into the correct visual kits.

This locks the contract between the WRITER_SYSTEM_PROMPT OUTPUT FORMAT
(parallel_writer.py) and the slide compiler's data-visual gates
(slide_compiler.py). If either drifts, generated charts/tables/etc. silently
fall back to text kits — the exact "everything is default" bug this guards.

The shapes below are copied verbatim from the prompt's documented schema:
  chart:      {type, title, data:[{label,value}], unit, source}
  table:      {headers:[str], rows:[[str]]}
  timeline:   {events:[{date,title,description}]}
  comparison: {columns:[{name,highlight}], rows:[{feature,values:[str]}]}
  diagram:    {nodes:[{id,label}], edges:[{from,to,label}]}
"""

from __future__ import annotations

from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.slide_compiler import compile_slides


def _kit(compiled: dict) -> str:
    return compiled.get("kit_component") or (compiled.get("layout_intent") or {}).get("kit_id") or ""


def test_chart_shape_compiles_to_chart_block() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="market",
        headline="Market expands to $5B by 2027",
        chart={
            "type": "bar",
            "title": "TAM growth",
            "unit": "$B",
            "source": "Gartner 2026",
            "data": [
                {"label": "2025", "value": 2.1},
                {"label": "2026", "value": 3.4},
                {"label": "2027", "value": 5.0},
            ],
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Deck")
    assert _kit(compiled[0]) == "ChartBlock"


def test_table_shape_compiles_to_data_table() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="financials",
        headline="Unit economics",
        table={
            "headers": ["Metric", "Value"],
            "rows": [["CAC", "$120"], ["LTV", "$1,400"], ["Payback", "4 mo"]],
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Deck")
    assert _kit(compiled[0]) == "DataTable"


def test_timeline_shape_compiles_to_timeline_block() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="roadmap",
        headline="12-month roadmap",
        timeline={
            "events": [
                {"date": "Q1", "title": "Launch", "description": "GA release"},
                {"date": "Q2", "title": "Scale", "description": "10 enterprise logos"},
            ],
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Deck")
    assert _kit(compiled[0]) == "TimelineBlock"


def test_comparison_shape_compiles_to_comparison_block() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="competition",
        headline="Why we win",
        comparison={
            "columns": [{"name": "Us", "highlight": True}, {"name": "Incumbent", "highlight": False}],
            "rows": [
                {"feature": "Latency", "values": ["50ms", "400ms"]},
                {"feature": "Price", "values": ["$10", "$40"]},
            ],
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Deck")
    assert _kit(compiled[0]) == "ComparisonBlock"


def test_diagram_shape_compiles_to_diagram_block() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="solution",
        headline="How it works",
        diagram={
            "nodes": [
                {"id": "a", "label": "Device"},
                {"id": "b", "label": "Edge"},
                {"id": "c", "label": "Cloud"},
            ],
            "edges": [
                {"from": "a", "to": "b", "label": "stream"},
                {"from": "b", "to": "c", "label": "sync"},
            ],
        },
    )
    compiled = compile_slides(slides=[slide], deck_title="Deck")
    assert _kit(compiled[0]) == "DiagramBlock"
