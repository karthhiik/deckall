"""Tests for the A2 engine-backed live-data source (async).

Verifies the additive `EngineLiveDataSource` + async refresh helpers that enrich
live slides (market/traction/competition/pipeline) with REAL cited + scraped data
from the shared AI search engine:
  * query templating uses only provided context (no invented facts),
  * a real GroundedResult → normalized live payload with citations/passages/media,
  * high-value intents take the deep path; the rest use HOT grounded search,
  * disabled/empty/miss all degrade safely (None) and retain last values,
  * the deck-level refresh touches only live slides and is OFF by default.

Offline + deterministic: a fake GroundedResearchClient is injected (no network).
"""
from __future__ import annotations

import asyncio

from app.services.v4.grounded_research_client import (
    GroundedCitation,
    GroundedMedia,
    GroundedPassage,
    GroundedResult,
)
from app.services.v4.live_data_slide_service import (
    EngineLiveDataSource,
    arefresh_deck_live_slides,
    build_intent_query,
)


def _result(source: str = "engine_search") -> GroundedResult:
    return GroundedResult(
        query="q",
        source=source,
        answer="The market is $12B in 2025, growing 18% YoY.",
        citations=[GroundedCitation(source_url="https://ex.com/m", title="Mkt", snippet="$12B", confidence=0.9)],
        passages=[GroundedPassage(source_url="https://ex.com/m", text="The market reached $12B in 2025.", score=0.8)],
        media=[GroundedMedia(media_type="table", source_url="https://ex.com/m", caption="Revenue", extracted_data={"rows": [["2025", "12"]]})],
        providers_used=["tavily"],
        confidence=0.85,
        source_count=4,
    )


class _FakeClient:
    def __init__(self, *, enabled=True, search_result=None, deep_result=None):
        self.enabled = enabled
        self._search = search_result
        self._deep = deep_result
        self.calls: list[tuple[str, str]] = []

    async def search(self, query, **k):
        self.calls.append(("search", query))
        return self._search

    async def deep_research(self, query, **k):
        self.calls.append(("deep", query))
        return self._deep


def test_build_intent_query_uses_context_only():
    q = build_intent_query("market_size", {"company_name": "Acme", "industry": "Fintech", "year": "2026"})
    assert "Acme" in q and "Fintech" in q and "market size" in q.lower()
    # No template + no company/industry/intent → falls back to user_query, never invents.
    assert build_intent_query("", {"user_query": "payments deck"}) == "payments deck"


def test_afetch_normalizes_real_scraped_payload():
    client = _FakeClient(search_result=_result())
    src = EngineLiveDataSource(client=client)
    data = asyncio.run(src.afetch("traction", {"company_name": "Acme", "industry": "Fintech"}))
    assert data is not None
    assert data["source"] == "shared_research_engine"
    assert data["citations"] and data["passages"] and data["media"]
    assert data["media"][0]["extracted_data"] == {"rows": [["2025", "12"]]}
    assert data["fetched_at"]  # stamped
    assert client.calls == [("search", build_intent_query("traction", {"company_name": "Acme", "industry": "Fintech"}))]


def test_high_value_intent_takes_deep_path_first():
    client = _FakeClient(deep_result=_result("engine_deep"), search_result=_result())
    src = EngineLiveDataSource(client=client)
    data = asyncio.run(src.afetch("market", {"company_name": "Acme", "industry": "Fintech"}))
    assert data is not None and data["engine_source"] == "engine_deep"
    assert client.calls and client.calls[0][0] == "deep"  # deep tried first


def test_deep_miss_falls_back_to_search_helper():
    client = _FakeClient(deep_result=None, search_result=_result())
    src = EngineLiveDataSource(client=client)
    data = asyncio.run(src.afetch("competition", {"company_name": "Acme", "industry": "Fintech"}))
    assert data is not None and data["engine_source"] == "engine_search"
    assert [c[0] for c in client.calls] == ["deep", "search"]


def test_disabled_client_returns_none():
    src = EngineLiveDataSource(client=_FakeClient(enabled=False, search_result=_result()))
    assert asyncio.run(src.afetch("traction", {"company_name": "Acme"})) is None


def test_empty_result_returns_none():
    src = EngineLiveDataSource(client=_FakeClient(search_result=None))
    assert asyncio.run(src.afetch("pipeline", {"company_name": "Acme"})) is None


def test_arefresh_deck_touches_only_live_slides():
    slides = [
        {"index": 0, "intent": "title"},        # not live
        {"index": 1, "intent": "traction"},     # live
        {"index": 2, "intent": "market_size"},  # live
    ]
    src = EngineLiveDataSource(client=_FakeClient(search_result=_result(), deep_result=_result("engine_deep")))
    out = asyncio.run(arefresh_deck_live_slides(slides, {"company_name": "Acme", "industry": "Fintech"}, source=src, enabled=True))
    assert out["enabled"] is True
    assert sorted(out["live_slide_indices"]) == [1, 2]
    assert set(out["refreshed_data"].keys()) == {1, 2}
    assert all(o["refreshed"] for o in out["outcomes"])


def test_arefresh_deck_disabled_is_noop():
    slides = [{"index": 1, "intent": "traction"}]
    out = asyncio.run(arefresh_deck_live_slides(slides, {"company_name": "Acme"}, source=None, enabled=False))
    assert out["enabled"] is False and out["refreshed_data"] == {} and out["live_slide_indices"] == [1]


def test_arefresh_retains_last_values_on_miss():
    slides = [{"index": 1, "intent": "traction", "last_verified_at": "2026-06-01T00:00:00+00:00"}]
    src = EngineLiveDataSource(client=_FakeClient(search_result=None))  # miss
    out = asyncio.run(arefresh_deck_live_slides(slides, {"company_name": "Acme"}, source=src, enabled=True))
    assert out["refreshed_data"] == {}
    assert out["outcomes"][0]["refreshed"] is False
