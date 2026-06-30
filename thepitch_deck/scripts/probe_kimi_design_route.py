"""Live probe for the Server4 premium design-director model route.

Run from ``server4``:
    python scripts/probe_kimi_design_route.py

The probe uses the production ModelRouter path for ``TaskType.DESIGNER_LAYOUT``
and prints the actual attempt trace, including Kimi/Kimi-2.6 skips, failures,
fallbacks, and the final model used. It does not generate or persist a deck.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.llm.model_router import ModelRouter, TaskType  # noqa: E402


SYSTEM = (
    "You are a presentation design director. Return strict JSON only. "
    "Do not invent URLs or image assets."
)

USER = """Create one premium slide design plan for:
Slide: Barise Match Intelligence
Intent: title
Layout: title-only
Need: choose background strategy, typography direction, visual plan, and image intent.

Return JSON with keys:
{
  "background_style": "string",
  "variant": "string",
  "visual_plan": {
    "primary_visual_kind": "string",
    "image_policy": "string",
    "image_role": "string",
    "image_required": false,
    "must_not_contain_text": true
  }
}
"""


async def main() -> int:
    router = ModelRouter()
    presentation_id = "kimi-design-route-probe"
    phase = "probe_designer_layout_json"
    router.start_trace(presentation_id)
    try:
        response = await router.complete(
            TaskType.DESIGNER_LAYOUT,
            messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": USER},
            ],
            temperature=0.2,
            max_tokens=1600,
            response_format={"type": "json_object"},
            presentation_id=presentation_id,
            phase=phase,
            mode="premium",
        )
        trace = router.consume_trace(presentation_id)
        payload = {
            "ok": True,
            "model": response.model,
            "provider": response.provider,
            "tokens_used": response.tokens_used,
            "latency_ms": response.latency_ms,
            "content_excerpt": response.content[:1200],
            "trace": trace,
            "trace_summary": router.summarize_trace(trace),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:  # noqa: BLE001
        trace = router.consume_trace(presentation_id)
        payload = {
            "ok": False,
            "error": type(exc).__name__,
            "message": str(exc),
            "trace": trace,
            "trace_summary": router.summarize_trace(trace),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

