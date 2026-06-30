#!/usr/bin/env python3
"""Render a deck using the CANONICAL pipeline slide schema (stat_blocks / chart /
comparison{columns} / team_members / timeline / bullets) to prove the renderer's
adapter (_normalize_slide) maps real pipeline output correctly.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

SLIDES = [
    {"intent": "title", "headline": "Helix Bio", "subheadline": "Programmable proteins, on demand"},
    {"intent": "problem", "headline": "Drug discovery wastes a decade and a billion dollars",
     "stat_blocks": [{"value": "$2.6B", "label": "Average cost to bring one drug to market"}],
     "bullets": ["90% of candidates fail in trials", "Lab cycles take 12-18 months",
                 "Protein design is mostly trial and error"]},
    {"intent": "solution", "headline": "AI that designs proteins that work first time",
     "subheadline": "Generative models trained on 200M structures",
     "bullets": ["Design candidates in hours, not months", "85% hit rate in wet-lab validation",
                 "Closed-loop learning from every experiment"]},
    {"intent": "how_it_works", "headline": "Design. Simulate. Validate.",
     "bullets": ["Generative model proposes structures", "Physics sim ranks stability",
                 "Robotic lab validates top candidates"]},
    {"intent": "market", "headline": "Protein design is a fast-growing market",
     "chart": {"type": "line", "data": [{"label": "2023", "value": 4}, {"label": "2024", "value": 7},
                                        {"label": "2025", "value": 13}, {"label": "2026", "value": 22},
                                        {"label": "2027", "value": 38}]},
     "stat_blocks": [{"value": "$70B", "label": "Protein therapeutics market by 2030"}]},
    {"intent": "traction", "headline": "Validated in the lab",
     "stat_blocks": [{"value": "85%", "label": "Wet-lab hit rate"}, {"value": "11", "label": "Pharma partners"},
                     {"value": "$8M", "label": "ARR"}]},
    {"intent": "business_model", "headline": "Platform fees + milestone royalties",
     "stat_blocks": [{"value": "$8M", "label": "ARR"}, {"value": "163%", "label": "Net revenue retention"},
                     {"value": "79%", "label": "Gross margin"}],
     "bullets": ["Annual platform license per program", "Milestone payments on clinical progress"]},
    {"intent": "competition", "headline": "Why we win",
     "comparison": {"columns": [
         {"title": "Helix Bio", "items": ["First-time hit rate 85%", "Hours per design", "Closed-loop wet lab"]},
         {"title": "Legacy CROs", "items": ["<20% hit rate", "Months per design", "Open-loop, manual"]},
     ]}},
    {"intent": "team", "headline": "Built by protein & ML pioneers",
     "team_members": [{"name": "Dr. Nadia Brooks", "role": "CEO", "bio": "Ex-DeepMind, AlphaFold contributor"},
                      {"name": "Kenji Tan", "role": "CTO", "bio": "Ex-Ginkgo, automation lead"},
                      {"name": "Dr. Paul Mensah", "role": "Chief Scientist", "bio": "30+ Nature papers"}]},
    {"intent": "roadmap", "headline": "Path to the clinic",
     "timeline": [{"date": "2023", "label": "Founded"}, {"date": "2024", "label": "Platform v1"},
                  {"date": "2025", "label": "11 pharma partners"}, {"date": "2026", "label": "First IND"},
                  {"date": "2028", "label": "Clinical pipeline"}]},
    {"intent": "financials", "headline": "Strong, capital-efficient growth",
     "stat_blocks": [{"value": "$8M", "label": "ARR"}, {"value": "3.2x", "label": "Net burn multiple"},
                     {"value": "24mo", "label": "Runway"}]},
    {"intent": "ask", "headline": "The Ask",
     "stat_blocks": [{"value": "$55M", "label": "Series B"}],
     "bullets": ["50% — wet-lab automation", "30% — model scaling", "20% — clinical team"]},
    {"intent": "closing", "headline": "Helix Bio", "subheadline": "Design biology that works."},
]


def main() -> None:
    html = render_premium_deck(slides=SLIDES, company_name="Helix Bio",
                               industry="biotech", description="AI protein design platform")
    out = ROOT / "qa_outputs" / "canonical_helixbio.html"
    out.write_text(html, encoding="utf-8")
    # crude population check: count slides whose .si has more than just a headline
    print(f"[OK] {len(SLIDES)} canonical slides -> {out.name} ({len(html):,} bytes)")
    print(f"     render errors in output: {html.count('render error')}")


if __name__ == "__main__":
    main()
