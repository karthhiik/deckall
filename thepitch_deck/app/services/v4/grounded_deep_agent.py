"""V4 Grounded Deep-Research Agent (Part A4) — per-intent deep researcher.

For high-value slides (market size, competition, traction, problem/why-now) this
agent fans out FOCUSED deep-research queries through the shared AI search engine
(A1 client) and returns per-intent grounded evidence — citations + REAL scraped
passages + scraped media — plus ready-to-inject prompt blocks for the writers.

Posture (carried from the whole project):
  * ADDITIVE + flag-gated (``NDS4_GROUNDED_RESEARCH_ENABLED``); premium-tier helper.
  * Latency-bounded: each intent runs under a per-intent timeout and the whole
    fan-out under an overall budget; anything that exceeds it is simply omitted
    (the deck still generates from the collector + A3 merge).
  * No fabrication: only non-empty, real-source results are returned.
  * Degrade-safe: any failure → that intent is skipped; never raises.
"""

from __future__ import annotations

import asyncio
from typing import Any, Mapping, Optional

import structlog

from app.config import settings
from app.services.v4.grounded_research_client import (
    GroundedResearchClient,
    GroundedResult,
    get_grounded_research_client,
)
from app.services.v4.live_data_slide_service import build_intent_query

logger = structlog.get_logger(__name__)

# Slide intents worth a dedicated deep pass (the expensive, high-value ones).
HIGH_VALUE_INTENTS: tuple[str, ...] = (
    "market_size",
    "market",
    "competition",
    "traction",
    "problem",
    "why_now",
)


class GroundedDeepAgent:
    """Runs bounded, concurrent deep research for a set of slide intents."""

    def __init__(
        self,
        client: Optional[GroundedResearchClient] = None,
        *,
        per_intent_budget_s: Optional[float] = None,
        overall_budget_s: Optional[float] = None,
        max_intents: int = 6,
    ) -> None:
        self._client = client
        self.per_intent_budget_s = float(
            per_intent_budget_s
            if per_intent_budget_s is not None
            else getattr(settings, "GROUNDED_DEEP_TIMEOUT_S", 60.0)
        )
        # Overall budget defaults to the per-intent budget + a small margin so a
        # batch of intents cannot stall generation unboundedly.
        self.overall_budget_s = float(
            overall_budget_s if overall_budget_s is not None else self.per_intent_budget_s + 15.0
        )
        self.max_intents = max(1, int(max_intents))

    def _get_client(self) -> Optional[GroundedResearchClient]:
        if self._client is None:
            self._client = get_grounded_research_client()
        return self._client

    @property
    def enabled(self) -> bool:
        client = self._get_client()
        return bool(client is not None and getattr(client, "enabled", False))

    async def _one(
        self, intent: str, context: Mapping[str, Any], timeout: float
    ) -> tuple[str, Optional[GroundedResult]]:
        """Deep-research one intent (deep → search fallback) under a timeout."""
        query = build_intent_query(intent, context)
        if not query:
            return intent, None
        client = self._get_client()
        if client is None:
            return intent, None
        try:
            result = await asyncio.wait_for(client.deep_research(query, mode="deep"), timeout=timeout)
            if result is None:
                result = await asyncio.wait_for(
                    client.search(query, mode="standard", depth="research"), timeout=timeout
                )
        except asyncio.TimeoutError:
            logger.info("deep_agent_intent_timeout", intent=intent)
            return intent, None
        except Exception as exc:  # noqa: BLE001 — client already guards
            logger.info("deep_agent_intent_failed", intent=intent, error=type(exc).__name__)
            return intent, None
        if result is None or result.is_empty:
            return intent, None
        return intent, result

    async def research_intents(
        self,
        intents: list[str],
        context: Mapping[str, Any],
        *,
        only_high_value: bool = True,
    ) -> dict[str, GroundedResult]:
        """Concurrently deep-research the given intents under the overall budget.

        Returns a mapping ``intent -> GroundedResult`` for intents that produced
        REAL grounded evidence. Empty when disabled / nothing found / budget blown.
        """
        if not self.enabled:
            return {}
        # Normalize + filter to the high-value set (dedup, preserve order).
        seen: set[str] = set()
        wanted: list[str] = []
        for raw in intents or []:
            i = str(raw or "").lower().strip()
            if not i or i in seen:
                continue
            if only_high_value and i not in HIGH_VALUE_INTENTS:
                continue
            seen.add(i)
            wanted.append(i)
            if len(wanted) >= self.max_intents:
                break
        if not wanted:
            return {}

        tasks = [self._one(i, context, self.per_intent_budget_s) for i in wanted]
        out: dict[str, GroundedResult] = {}
        try:
            pairs = await asyncio.wait_for(
                asyncio.gather(*tasks, return_exceptions=True), timeout=self.overall_budget_s
            )
        except asyncio.TimeoutError:
            logger.info("deep_agent_overall_timeout", intents=wanted)
            return {}
        for pair in pairs:
            if isinstance(pair, BaseException) or not isinstance(pair, tuple):
                continue
            intent, result = pair
            if result is not None:
                out[intent] = result
        return out


def grounded_blocks(results: Mapping[str, GroundedResult], *, max_chars: int = 1600) -> dict[str, str]:
    """Format per-intent grounded evidence into compact, cited prompt blocks.

    Each block lists the engine answer + the REAL scraped passages with their
    source URLs, so the writers cite verifiable facts (never invented). Returns
    ``{intent: block_text}`` for non-empty results only.
    """
    blocks: dict[str, str] = {}
    for intent, res in (results or {}).items():
        if res is None or res.is_empty:
            continue
        lines: list[str] = []
        if res.answer.strip():
            lines.append(res.answer.strip())
        for p in res.passages[:6]:
            text = (p.text or "").strip()
            if text and p.source_url:
                lines.append(f"- {text[:240]} ({p.source_url})")
        for c in res.citations[:6]:
            if c.snippet and c.source_url:
                lines.append(f"- {c.snippet[:200]} ({c.source_url})")
        block = "\n".join(lines).strip()
        if block:
            blocks[intent] = block[:max_chars]
    return blocks


def get_grounded_deep_agent() -> GroundedDeepAgent:
    """Construct the agent from settings (flag-gated via the underlying client)."""
    return GroundedDeepAgent()


__all__ = [
    "GroundedDeepAgent",
    "get_grounded_deep_agent",
    "grounded_blocks",
    "HIGH_VALUE_INTENTS",
]
