#!/usr/bin/env python3
"""Verify the renderer consumes the LIVE pipeline schema (compiled slides whose
content lives under `source_slide`, using writer field shapes:
{label,detail} bullets, {primary_stat,...} stat_blocks, {events:[...]} timeline,
{columns,rows} comparison). No LLM calls — pure deterministic check."""
import sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck, _normalize_slide


def compiled(intent, source):
    """Mimic slide_compiler output: only `intent` top-level, content in source_slide."""
    return {"intent": intent, "slide_index": 0, "source_slide": dict(source, intent=intent)}


slides = [
    compiled("title", {"headline": "Aerwave", "subheadline": "Drone delivery for rural healthcare",
                       "tagline": "Medicine, where roads don't reach"}),
    compiled("problem", {"headline": "Clinics are hours from the nearest road",
                         "bullets": [{"label": "2.4B people", "detail": "live beyond reliable last-mile delivery"},
                                     {"label": "30% spoilage", "detail": "of vaccines lost in transit by road"}],
                         "stat_block": {"primary_stat": "6 hrs", "primary_label": "avg delivery time by road",
                                        "secondary_stat": "30%", "secondary_label": "vaccine spoilage"}}),
    compiled("solution", {"headline": "Autonomous drones, 18-minute delivery",
                          "subheadline": "Cold-chain payloads to any clinic",
                          "bullets": [{"label": "Beyond-line-of-sight", "detail": "regulatory-approved BVLOS corridors"},
                                      {"label": "Cold chain", "detail": "2-8°C maintained end to end"}]}),
    compiled("market", {"headline": "A $42B logistics gap",
                        "chart": {"type": "bar", "title": "TAM growth", "unit": "B",
                                  "data": [{"label": "2023", "value": "12"}, {"label": "2024", "value": "21"},
                                           {"label": "2025", "value": "31"}, {"label": "2026", "value": "42"}]}}),
    compiled("traction", {"headline": "Momentum that compounds",
                          "stat_block": {"primary_stat": "22,000", "primary_label": "deliveries completed",
                                         "secondary_stat": "$3.1M", "secondary_label": "ARR"}}),
    compiled("competition", {"headline": "Why we win",
                             "comparison": {"columns": [{"name": "Aerwave", "highlight": True},
                                                        {"name": "Road logistics", "highlight": False}],
                                            "rows": [{"feature": "Delivery time", "values": ["18 min", "6 hrs"]},
                                                     {"feature": "Cold chain", "values": ["Yes", "No"]},
                                                     {"feature": "Cost per drop", "values": ["$4", "$26"]}]}}),
    compiled("roadmap", {"headline": "Where we're headed",
                         "timeline": {"events": [{"date": "Q1", "title": "3-state launch", "description": "expand corridors"},
                                                 {"date": "Q3", "title": "100 clinics", "description": "network density"},
                                                 {"date": "Q4", "title": "Cold-chain v2", "description": "longer range"}]}}),
    compiled("ask", {"headline": "Join us", "subheadline": "Raising $18M Series A",
                     "bullets": [{"label": "Fleet expansion", "detail": "300 drones across 3 states"},
                                 {"label": "Regulatory", "detail": "BVLOS approvals in 5 regions"}]}),
]

html = render_premium_deck(slides=slides, company_name="Aerwave", industry="logistics",
                           description="drone delivery for rural healthcare")
out = ROOT / "qa_outputs" / "schema_test.html"
out.write_text(html, encoding="utf-8")
print(f"[OK] {len(html):,} bytes -> {out}")
print(f"     render errors: {html.count('render error')}")

# sanity: check normalized content actually populated
for sl in slides:
    n = _normalize_slide(sl)
    print(f"  {n.get('intent'):12s} headline={bool(n.get('headline'))} "
          f"stats={len(n.get('stats') or [])} chart={len(n.get('chart_data') or [])} "
          f"comparison={len(n.get('comparison') or [])} milestones={len(n.get('milestones') or [])} "
          f"bullets={len(n.get('bullets') or [])}")
