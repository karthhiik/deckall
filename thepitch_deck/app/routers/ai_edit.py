"""
AI Edit Endpoint — Element-level AI regeneration with model chain
Model Chain (from Problem #2 plan):
  1. Kimi-K2-Thinking (Azure) — PRIMARY
  2. DeepSeek-V3.2 — SECONDARY
  3. Groq Llama3.1-8b — FALLBACK 1 (15s timeout)
  4. Azure GPT-4o-mini — FALLBACK 2
  5. Cloudflare Workers AI — EDGE/FALLBACK 3
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Any, Optional
import re
import structlog
import json

from app.database import get_db
from app.config import settings
from app.services.llm.model_router import TaskType

logger = structlog.get_logger()

router = APIRouter(prefix="/api", tags=["AI Edit"])


class AIEditRequest(BaseModel):
    element_type: str
    current_props: dict[str, Any]
    prompt: str
    provider: Optional[str] = None  # If provided, try this provider first


class AIEditResponse(BaseModel):
    new_props: dict[str, Any]
    provider_used: str


@router.post("/ai-edit", response_model=AIEditResponse)
async def ai_edit_element(request: AIEditRequest, db=Depends(get_db)):
    """
    Regenerate a kit component's props_json using the AI model chain.
    Uses the full model chain with fallback.
    """
    # Build the prompt for the AI
    if request.element_type == "slide_copilot":
        # Primary editing surface: the AI coach. Returns a short coaching reply
        # PLUS structured field changes the editor applies through the unified
        # render path (so the canvas + export update identically). It is
        # DECK-AWARE (sees the whole deck's titles + this slide's position) and
        # actively hunts the failure patterns that get AI decks rejected.
        system_prompt = f"""You are Barise, an elite pitch-deck coach who has shaped decks that raised
hundreds of millions. You coach like a top-tier VC reads: in seconds, ruthlessly.

THE SLIDE YOU ARE EDITING (current content + its position in the deck):
{json.dumps(request.current_props, indent=2, ensure_ascii=False)}

USER REQUEST: {request.prompt}

Coach with specific, decisive judgment, then — when the request implies an edit —
propose the exact new content. Hunt these failure patterns (the reasons investors
reject AI decks) and fix them:
  1. NARRATIVE: does this slide earn the next one? Open with tension, not a label.
  2. SPECIFICITY: kill vague claims. "growing fast" -> "$2M ARR, 3x YoY". Every
     headline must be one a competitor could NOT also write.
  3. EVIDENCE: a claim with no number/proof is weak. Add or request the metric.
  4. COGNITIVE LOAD: <= 3 ideas per slide; headline <= 8 words; <= 4 bullets;
     each bullet <= 12 words. Cut filler.
  5. POSITION-AWARE: use slide_index/total_slides — the cover must orient in 5s;
     the closing needs a concrete ask; the team/traction slides carry the most weight.

Return ONLY valid JSON in EXACTLY this shape:
{{
  "response": "<a sharp coaching reply, <= 60 words, concrete not generic>",
  "changes": {{ ...only the fields you are actually rewriting... }}
}}

Allowed keys inside "changes" (include a key ONLY if you are rewriting it):
  "headline": string,
  "subheadline": string,
  "bullets": array of strings,
  "stat_blocks": array of objects {{"value": string, "label": string}}

If the user only wants critique/advice (no edit), return "changes": {{}}.
Never invent fake metrics — if a number is needed, say so in "response" and ask
for it. Do not wrap the JSON in markdown fences."""
    else:
        system_prompt = f"""You are an expert presentation designer and React component pro.
Regenerate the following {request.element_type} component with the user's instructions.

Current props: {json.dumps(request.current_props, indent=2)}

User instruction: {request.prompt}

Return ONLY valid JSON for the new props_json. The JSON must be complete and valid.
Maintain the same structure as the original props, but apply the requested changes.
"""

    # Model chain (from .env lines 51-192)
    model_chain = [
        {
            "name": "kimi",
            "label": "Kimi-K2-Thinking (Azure)",
            "task_type": TaskType.PREMIUM_TARGETED_REWRITE,
        },
        {
            "name": "deepseek",
            "label": "DeepSeek-V3.2",
            "task_type": TaskType.TRANSLATION_QUICK_EDIT,
        },
        {
            "name": "groq",
            "label": "Groq Llama3.1-8b",
            "task_type": TaskType.STRUCTURED_JSON,
        },
        {
            "name": "azure",
            "label": "Azure GPT-4o-mini",
            "task_type": TaskType.STRUCTURED_JSON,
        },
        {
            "name": "cloudflare",
            "label": "Cloudflare Workers AI",
            "task_type": TaskType.GENERAL,
        },
    ]

    # If user specified a provider, try it first
    if request.provider:
        model_chain = [m for m in model_chain if m["name"] == request.provider] + \
                     [m for m in model_chain if m["name"] != request.provider]

    # Invoke via the shared model router (it owns its own provider fallback
    # chain). The previous `model_router.route(...)` import was broken — which is
    # why AI edits silently failed and the Copilot never applied changes.
    from app.services.llm.model_router import get_model_router

    router = get_model_router()
    messages = [{"role": "user", "content": system_prompt}]

    # Prefer a JSON-strong task type, then a general one, for resilience.
    task_chain = [TaskType.STRUCTURED_JSON, TaskType.GENERAL]
    last_error: Any = None
    for task_type in task_chain:
        try:
            logger.info("AI Edit: trying task", task=str(task_type), element_type=request.element_type)
            response = await router.complete(
                task_type=task_type,
                messages=messages,
                max_tokens=2048,
                temperature=0.4,
                phase="ai_edit",
            )
            content = (getattr(response, "content", None) or getattr(response, "text", "") or "").strip()
            if not content:
                last_error = "empty response"
                continue

            # Parse JSON (tolerate markdown code fences)
            try:
                content = re.sub(r"^```[a-zA-Z]*\s*", "", content)
                content = re.sub(r"\s*```$", "", content).strip()
                new_props = json.loads(content)
                if not isinstance(new_props, dict):
                    raise ValueError("Response is not a dict")
            except (json.JSONDecodeError, ValueError) as e:
                logger.warning("AI Edit: invalid JSON", error=str(e)[:160])
                last_error = e
                continue

            logger.info("AI Edit: success", model=getattr(response, "model", "?"))
            return AIEditResponse(
                new_props=new_props,
                provider_used=getattr(response, "model", "ai"),
            )
        except Exception as e:  # noqa: BLE001
            logger.warning("AI Edit: task failed", task=str(task_type), error=str(e)[:160])
            last_error = e
            continue

    logger.error("All AI attempts failed for element edit")
    raise HTTPException(
        status_code=500,
        detail=f"AI edit failed. Last error: {str(last_error) if last_error else 'Unknown'}",
    )
