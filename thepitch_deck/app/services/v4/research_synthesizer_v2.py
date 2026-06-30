"""
app/services/v4/research_synthesizer_v2.py (FIXED)
McKinsey-grade research synthesis layer.
Converts raw SERP results into investor-grade intelligence.
Production-ready.
"""

import json
from typing import Dict, List, Any, Optional
import structlog
from app.config import settings  # Use settings, not hardcoded model

logger = structlog.get_logger()


async def synthesize_research(
    raw_serp_results: List[Dict[str, Any]],
    llm_client: Any
) -> Dict[str, Any]:
    """
    Synthesize raw SERP results into investor-grade intelligence.
    
    Args:
        raw_serp_results: List of {title, content, url, source, date} from SERP
        llm_client: LLM provider for synthesis
        
    Returns:
        {
            'market_intelligence': {...},
            'competitive_landscape': [...],
            'traction_signals': {...},
            'risk_flags': [...],
            'source_index_map': {...}
        }
    """
    
    # Build source map (numbered references for citations)
    source_index_map = {}
    for i, result in enumerate(raw_serp_results):
        source_index_map[str(i + 1)] = {
            "url": result.get("url", ""),
            "title": result.get("title", ""),
            "date": result.get("date", ""),
            "publisher": result.get("source", "")
        }

    # Use config model for research synthesis (T0 preferred)
    synthesis_model = getattr(settings, "V4_RESEARCH_MODEL", "gpt-4o-mini")
    
    # Prepare synthesis prompt
    synthesis_prompt = f"""
You are a McKinsey research analyst. Do NOT summarize web snippets. SYNTHESIZE primary signals.

Raw sources ({len(raw_serp_results)} sources):
{json.dumps(raw_serp_results[:10], indent=2)}

Output JSON (STRICT):
{{
  "market_intelligence": {{
    "tam": {{"value": "$X billion", "year": 2026, "source": "Gartner/IDC/etc", "url": "", "confidence": "high|medium|low", "methodology_note": ""}},
    "sam": {{"value": "$X billion", "year": 2026, "source": "", "url": "", "confidence": "high|medium|low"}},
    "som": {{"value": "$X million", "year": 2026, "source": "", "url": "", "confidence": "high|medium|low"}},
    "growth_rate": {{"value": "X% CAGR", "cagr_years": "2024-2030", "source": "", "url": ""}},
    "regulatory_tailwinds": ["EU Cyber Resilience Act (2026)", "..."]
  }},
  "competitive_landscape": [
    {{
      "company": "CompetitorX",
      "funding": "$50M Series B",
      "last_round_date": "2025-Q2",
      "weakness": "Specific failure mode (not generic)",
      "differentiator_for_us": "How we exploit this"
    }}
  ],
  "traction_signals": {{
    "customer_wins": ["Named pilot with $X value", "..."],
    "patents": ["Patent US12345678: Title"],
    "press_mentions": ["TechCrunch article URL", "..."],
    "partnerships": ["Integration with X", "..."]
  }},
  "risk_flags": [
    "What investors will diligence and how to address it in deck"
  ]
}}
"""

    response = await llm_client.chat.completions.create(
        model=synthesis_model,
        messages=[
            {
                "role": "system",
                "content": "You are a McKinsey research analyst synthesizing market intelligence. Output ONLY valid JSON."
            },
            {
                "role": "user",
                "content": synthesis_prompt
            }
        ],
        temperature=0.5,
        max_tokens=2000
    )

    try:
        synthesis = json.loads(response.choices[0].message.content)
    except json.JSONDecodeError as e:
        logger.error("synthesis_json_invalid", error=str(e), model=synthesis_model)
        synthesis = {
            "market_intelligence": {},
            "competitive_landscape": [],
            "traction_signals": {},
            "risk_flags": []
        }

    synthesis["source_index_map"] = source_index_map

    logger.info(
        "research_synthesized",
        model=synthesis_model,
        sources_count=len(raw_serp_results),
        tam=synthesis.get("market_intelligence", {}).get("tam", {}).get("value"),
        competitors_found=len(synthesis.get("competitive_landscape", []))
    )

    return synthesis
