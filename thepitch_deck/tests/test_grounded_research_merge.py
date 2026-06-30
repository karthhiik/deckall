"""Tests for A3 — merging engine grounded evidence into the ResearchPacket.

Verifies the HELPER merge is strictly ADDITIVE (never drops collector citations),
deduped by URL, folds REAL scraped passages + media, and that the async enrich is
degrade-safe + a no-op when the flag/client is disabled or returns nothing.

Offline + deterministic: a fake GroundedResearchClient is injected (no network).
"""
from __future__ import annotations

import asyncio

import pytest

from app.services.v4.grounded_research_client import (
    GroundedCitation,
    GroundedEntity,
    GroundedMedia,
    GroundedPassage,
    GroundedResult,
)
from app.services.v4.grounded_research_merge import (
    engine_result_to_citations,
    enrich_packet_with_engine,
    merge_grounded_into_packet,
)
from app.services.v4.research_collector import Citation, ResearchPacket
import app.services.v4.grounded_research_merge as _merge_mod


@pytest.fixture(autouse=True)
def _reset_engine_circuit():
    """The grounded enrich uses a process-level circuit breaker; reset it between
    tests so accumulated 'miss' state never leaks across cases."""
    _merge_mod._CIRCUIT.update({"misses": 0.0, "open_until": 0.0})
    yield
    _merge_mod._CIRCUIT.update({"misses": 0.0, "open_until": 0.0})


def _packet(*urls: str) -> ResearchPacket:
    cits = [Citation(title=f"C{i}", url=u, snippet="existing", source="tavily") for i, u in enumerate(urls)]
    return ResearchPacket(
        query="market", industry="Fintech", company_name="Acme",
        citations=cits, news_citations=[], financial_data={}, social_signals={}, duration_ms=10,
    )


def _result() -> GroundedResult:
    return GroundedResult(
        query="q", source="engine_search", answer="ans",
        citations=[
            GroundedCitation(source_url="https://new.com/a", title="New A", snippet="snip", confidence=0.8),
            GroundedCitation(source_url="https://dup.com/x", title="Dup", snippet="dup"),  # collides w/ existing
        ],
        passages=[GroundedPassage(source_url="https://scrape.com/p", text="Scraped real passage about $12B.", score=0.7)],
        media=[GroundedMedia(media_type="table", source_url="https://new.com/a", caption="Rev", extracted_data={"rows": [[1]]})],
        providers_used=["tavily", "exa"],
        confidence=0.8,
        source_count=3,
    )


class _FakeClient:
    def __init__(self, *, enabled=True, search_result=None, deep_result=None, entities=None):
        self.enabled = enabled
        self._search = search_result
        self._deep = deep_result
        self._entities = entities or []
        self.calls = []

    async def search(self, query, **k):
        self.calls.append("search")
        return self._search

    async def deep_research(self, query, **k):
        self.calls.append("deep")
        return self._deep

    async def entity_intel(self, query, **k):
        self.calls.append("entity")
        return list(self._entities)


# ─────────────────────────── pure merge (sync) ───────────────────────────


def test_engine_result_to_citations_includes_scraped_passages():
    cits = engine_result_to_citations(_result())
    urls = {c.url for c in cits}
    assert "https://new.com/a" in urls
    assert "https://scrape.com/p" in urls  # scraped passage became a citation
    scraped = [c for c in cits if c.url == "https://scrape.com/p"][0]
    assert scraped.source == "engine_scrape"
    assert "Scraped real passage" in scraped.snippet


def test_merge_is_additive_and_dedups():
    packet = _packet("https://dup.com/x")  # existing citation
    before = len(packet.citations)
    out = merge_grounded_into_packet(packet, [_result()])
    urls = {c.url for c in out.citations}
    # existing kept, new + scraped added, duplicate skipped
    assert "https://dup.com/x" in urls
    assert "https://new.com/a" in urls and "https://scrape.com/p" in urls
    assert len(out.citations) == before + 2  # only the 2 non-duplicate engine items
    # scraped media stashed for downstream visuals
    media = out.raw["grounded_engine"]["media"]
    assert media and media[0]["media_type"] == "table"
    assert set(out.raw["grounded_engine"]["providers"]) == {"tavily", "exa"}


def test_merge_empty_results_is_noop():
    packet = _packet("https://a.com")
    out = merge_grounded_into_packet(packet, [None, GroundedResult(query="q", source="engine_search")])
    assert len(out.citations) == 1 and "grounded_engine" not in out.raw


# ─────────────────────────── async enrich (asyncio.run) ───────────────────────────


def test_enrich_disabled_returns_packet_unchanged():
    packet = _packet("https://a.com")
    client = _FakeClient(enabled=False, search_result=_result())
    out = asyncio.run(enrich_packet_with_engine(packet, query="market", client=client))
    assert len(out.citations) == 1 and client.calls == []


def test_enrich_merges_when_enabled():
    packet = _packet("https://a.com")
    client = _FakeClient(search_result=_result())
    out = asyncio.run(enrich_packet_with_engine(packet, query="market size", company_name="Acme", industry="Fintech", client=client))
    urls = {c.url for c in out.citations}
    assert "https://new.com/a" in urls and "https://scrape.com/p" in urls
    # Parallel multi-source: search + entity both run (order non-deterministic).
    assert "search" in client.calls and "entity" in client.calls
    assert "deep" not in client.calls  # deep only when deep=True


def test_enrich_deep_uses_deep_path():
    packet = _packet()
    client = _FakeClient(deep_result=_result())
    out = asyncio.run(enrich_packet_with_engine(packet, query="market", client=client, deep=True))
    # deep=True runs search + deep + entity in parallel; deep supplied the result.
    assert "deep" in client.calls and "search" in client.calls
    assert any(c.url == "https://new.com/a" for c in out.citations)


def test_enrich_degrades_to_unchanged_on_empty():
    packet = _packet("https://a.com")
    client = _FakeClient(search_result=None)  # miss, no entities
    out = asyncio.run(enrich_packet_with_engine(packet, query="market", client=client))
    assert len(out.citations) == 1 and "grounded_engine" not in out.raw


# ─────────────────── Release 2: parallel multi-source enrich ───────────────────


def test_enrich_folds_server5_entities():
    packet = _packet("https://a.com")
    client = _FakeClient(
        search_result=_result(),
        entities=[
            GroundedEntity(name="Sequoia Capital", source_url="https://sequoiacap.com", entity_type="investor"),
            GroundedEntity(name="", source_url="https://x.com"),  # nameless → dropped
        ],
    )
    out = asyncio.run(
        enrich_packet_with_engine(packet, query="market", company_name="Acme", client=client)
    )
    ents = out.raw["grounded_engine"]["entities"]
    assert len(ents) == 1
    assert ents[0]["name"] == "Sequoia Capital"
    assert "search" in client.calls and "entity" in client.calls


def test_enrich_never_demotes_collector_citation_on_url_dup():
    # The collector already has the URL the engine also returns → the collector's
    # citation must remain (source preserved), engine dup skipped (Plan gate G3).
    packet = _packet("https://new.com/a")  # same URL the engine returns
    packet.citations[0].source = "tavily"  # collector/verified source
    out = asyncio.run(enrich_packet_with_engine(packet, query="market", client=_FakeClient(search_result=_result())))
    same_url = [c for c in out.citations if c.url == "https://new.com/a"]
    assert len(same_url) == 1
    assert same_url[0].source == "tavily"  # collector citation NOT replaced


def test_enrich_circuit_opens_after_repeated_misses():
    packet = _packet("https://a.com")
    client = _FakeClient(search_result=None)  # always misses
    # 3 misses trip the breaker.
    for _ in range(3):
        asyncio.run(enrich_packet_with_engine(packet, query="market", client=client))
    calls_before = len(client.calls)
    # 4th call short-circuits (circuit open) → client is not invoked again.
    asyncio.run(enrich_packet_with_engine(packet, query="market", client=client))
    assert len(client.calls) == calls_before


def test_enrich_partial_source_failure_still_merges_others():
    # search raises, entity succeeds → enrich still folds the entity (degrade-safe).
    class _PartialClient(_FakeClient):
        async def search(self, query, **k):
            self.calls.append("search")
            raise RuntimeError("provider 429")

    client = _PartialClient(
        entities=[GroundedEntity(name="Acme Corp", source_url="https://acme.com", entity_type="company")]
    )
    packet = _packet("https://a.com")
    out = asyncio.run(enrich_packet_with_engine(packet, query="market", company_name="Acme", client=client))
    assert out.raw["grounded_engine"]["entities"][0]["name"] == "Acme Corp"
