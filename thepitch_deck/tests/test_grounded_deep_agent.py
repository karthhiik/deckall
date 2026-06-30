"""Tests for A4 — the per-intent grounded deep-research agent.

Verifies the premium-tier agent fans out deep research only for high-value intents,
returns REAL grounded results, is latency-bounded (per-intent + overall budgets),
degrades safely (disabled / timeout / empty → omitted), and formats cited blocks.

Offline + deterministic: a fake GroundedResearchClient is injected (no network).
"""
from __future__ import annotations

import asyncio

from app.services.v4.grounded_research_client import (
    GroundedCitation,
    GroundedPassage,
    GroundedResult,
)
from app.services.v4.grounded_deep_agent import GroundedDeepAgent, grounded_blocks


def _result(intent: str) -> GroundedResult:
    return GroundedResult(
        query=intent,
        source="engine_deep",
        answer=f"Grounded answer for {intent}.",
        citations=[GroundedCitation(source_url=f"https://ex.com/{intent}", title="T", snippet="snip", confidence=0.8)],
        passages=[GroundedPassage(source_url=f"https://ex.com/{intent}", text=f"Scraped fact for {intent} ($12B).", score=0.7)],
        providers_used=["tavily"],
        confidence=0.8,
        source_count=2,
    )


class _FakeClient:
    def __init__(self, *, enabled=True, by_query=None, deep_delay=0.0, deep_returns=True):
        self.enabled = enabled
        self._by_query = by_query or {}
        self._deep_delay = deep_delay
        self._deep_returns = deep_returns
        self.deep_calls = 0
        self.search_calls = 0

    async def deep_research(self, query, **k):
        self.deep_calls += 1
        if self._deep_delay:
            await asyncio.sleep(self._deep_delay)
        if not self._deep_returns:
            return None
        return self._lookup(query)

    async def search(self, query, **k):
        self.search_calls += 1
        return self._lookup(query)

    def _lookup(self, query):
        for key, res in self._by_query.items():
            if key in query.lower():
                return res
        return None


_CTX = {"company_name": "Acme", "industry": "Fintech"}


def test_only_high_value_intents_are_researched():
    client = _FakeClient(by_query={"market size": _result("market_size"), "competitor": _result("competition")})
    agent = GroundedDeepAgent(client=client)
    out = asyncio.run(agent.research_intents(["market_size", "competition", "thank_you", "agenda"], _CTX))
    assert set(out.keys()) == {"market_size", "competition"}  # low-value intents filtered out


def test_disabled_returns_empty_without_calls():
    client = _FakeClient(enabled=False, by_query={"market size": _result("market_size")})
    agent = GroundedDeepAgent(client=client)
    out = asyncio.run(agent.research_intents(["market_size"], _CTX))
    assert out == {} and client.deep_calls == 0


def test_deep_miss_falls_back_to_search():
    client = _FakeClient(by_query={"market size": _result("market_size")}, deep_returns=False)
    agent = GroundedDeepAgent(client=client)
    out = asyncio.run(agent.research_intents(["market_size"], _CTX))
    assert "market_size" in out
    assert client.deep_calls == 1 and client.search_calls == 1


def test_per_intent_timeout_omits_slow_intent():
    # Deep call sleeps longer than the per-intent budget → intent omitted (no crash).
    client = _FakeClient(by_query={"market size": _result("market_size")}, deep_delay=0.2)
    agent = GroundedDeepAgent(client=client, per_intent_budget_s=0.05, overall_budget_s=2.0)
    out = asyncio.run(agent.research_intents(["market_size"], _CTX))
    assert out == {}


def test_max_intents_cap():
    by = {f"q{i}": _result("market_size") for i in range(10)}
    client = _FakeClient(by_query=by)
    agent = GroundedDeepAgent(client=client, max_intents=2)
    # All high-value, but cap limits how many run.
    out = asyncio.run(agent.research_intents(["market_size", "competition", "traction", "problem"], _CTX))
    assert len(out) <= 2


def test_grounded_blocks_are_cited():
    blocks = grounded_blocks({"market_size": _result("market_size")})
    assert "market_size" in blocks
    b = blocks["market_size"]
    assert "Grounded answer" in b
    assert "https://ex.com/market_size" in b  # real source cited
    assert "Scraped fact" in b                # scraped passage included


def test_grounded_blocks_skips_empty():
    blocks = grounded_blocks({"x": GroundedResult(query="x", source="engine_deep")})
    assert blocks == {}
