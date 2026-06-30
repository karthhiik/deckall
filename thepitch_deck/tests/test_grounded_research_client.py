"""Tests for the V4 Grounded Research Client (Part A1).

Verifies the HELPER client that enriches deck content with the shared AI search
engine (scraped passages + media + citations + evidence) and server5 entities:
  * pure parsers keep only REAL http(s)-sourced items (no fabrication),
  * scraped ``snippets`` → passages and ``media`` → media are first-class,
  * the flag gate + every failure mode degrade safely (None / []),
  * disabled = no network call at all.

Offline + deterministic: the network method ``_post_json`` is stubbed; no live
service is contacted.
"""
from __future__ import annotations

import asyncio

from app.services.v4.grounded_research_client import (
    GroundedResearchClient,
    _parse_citations,
    _parse_entities,
    _parse_evidence,
    _parse_media,
    _parse_passages,
    _result_from_payload,
)


# A realistic SearchResponse-shaped payload (matches the engine contract).
_SEARCH_PAYLOAD = {
    "answer": "The global market reached $12B in 2025, growing 18% YoY.",
    "citations": [
        {"source_url": "https://example.com/market", "title": "Market Report", "snippet": "…$12B…", "confidence": 0.9, "source_type": "web"},
        {"source_url": "not-a-url", "title": "dropped"},  # dropped: no http(s)
    ],
    "evidence": [
        {"claim": "Market is $12B", "evidence": "Report states $12B in 2025", "source_url": "https://example.com/market", "source_type": "web", "confidence": 0.9},
        {"claim": "bad", "evidence": "x", "source_url": "ftp://nope"},  # dropped
    ],
    "snippets": [
        {"source_url": "https://example.com/market", "title": "Market Report", "text": "The market reached $12B in 2025.", "source_type": "web", "score": 0.8},
        {"source_url": "https://example.com/empty", "title": "Empty", "text": "   "},  # dropped: blank text
    ],
    "media": [
        {"media_type": "table", "source_url": "https://example.com/market", "caption": "Revenue by year", "extracted_data": {"rows": [["2025", "12"]]}, "display_hint": "inline", "confidence": 0.7},
        {"media_type": "", "source_url": "https://example.com/x"},  # dropped: no media_type
    ],
    "providers_used": ["tavily", "newsapi"],
    "confidence": 0.85,
    "source_count": 5,
    "status": "ok",
}


# ─────────────────────────── pure parser tests (sync) ───────────────────────────


def test_parsers_keep_only_real_http_sources():
    cits = _parse_citations(_SEARCH_PAYLOAD["citations"])
    assert len(cits) == 1 and cits[0].source_url == "https://example.com/market"
    ev = _parse_evidence(_SEARCH_PAYLOAD["evidence"])
    assert len(ev) == 1 and all(e.source_url.startswith("https://") for e in ev)


def test_scraped_passages_and_media_are_parsed():
    passages = _parse_passages(_SEARCH_PAYLOAD["snippets"])
    assert len(passages) == 1  # blank-text one dropped
    assert passages[0].text == "The market reached $12B in 2025."
    media = _parse_media(_SEARCH_PAYLOAD["media"])
    assert len(media) == 1  # empty media_type dropped
    assert media[0].media_type == "table"
    assert media[0].extracted_data == {"rows": [["2025", "12"]]}


def test_result_from_payload_aggregates_scraped_signal():
    res = _result_from_payload("market size", "engine_search", _SEARCH_PAYLOAD)
    assert res.answer.startswith("The global market")
    assert len(res.citations) == 1
    assert len(res.passages) == 1   # SCRAPED text present
    assert len(res.media) == 1      # SCRAPED visual present
    assert res.providers_used == ["tavily", "newsapi"]
    assert res.is_empty is False


def test_empty_payload_is_empty():
    res = _result_from_payload("q", "engine_search", {"answer": "", "citations": [], "evidence": [], "snippets": [], "media": []})
    assert res.is_empty is True


def test_entities_require_name():
    ents = _parse_entities([
        {"name": "Acme Inc", "source_url": "https://acme.com", "type": "company"},
        {"title": ""},  # dropped: no name
    ])
    assert len(ents) == 1 and ents[0].name == "Acme Inc"


# ─────────────────────────── client tests (asyncio.run) ───────────────────────────


def _client(enabled: bool = True) -> GroundedResearchClient:
    return GroundedResearchClient(
        engine_base_url="http://engine.test",
        server5_base_url="http://server5.test",
        engine_token="",
        server5_token="t",
        enabled=enabled,
    )


def test_search_disabled_makes_no_call_and_returns_none():
    c = _client(enabled=False)
    called = {"n": 0}

    async def _fake(*a, **k):
        called["n"] += 1
        return _SEARCH_PAYLOAD

    c._post_json = _fake  # type: ignore[assignment]
    out = asyncio.run(c.search("market size"))
    assert out is None and called["n"] == 0


def test_search_returns_grounded_result_with_scraped_content():
    c = _client()

    async def _fake(url, payload, *, token, timeout, label):
        assert url.endswith("/api/research/search")
        assert payload["depth"] == "research"  # scraped passages + media requested
        return _SEARCH_PAYLOAD

    c._post_json = _fake  # type: ignore[assignment]
    out = asyncio.run(c.search("market size"))
    assert out is not None
    assert out.source == "engine_search"
    assert out.passages and out.media and out.citations


def test_search_empty_result_returns_none():
    c = _client()

    async def _fake(*a, **k):
        return {"answer": "", "citations": [], "evidence": [], "snippets": [], "media": []}

    c._post_json = _fake  # type: ignore[assignment]
    assert asyncio.run(c.search("q")) is None


def test_search_degrades_to_none_on_transport_failure():
    c = _client()

    async def _fake(*a, **k):
        return None  # simulates >=400 / timeout / unreachable

    c._post_json = _fake  # type: ignore[assignment]
    assert asyncio.run(c.search("q")) is None


def test_deep_research_uses_deep_endpoint():
    c = _client()
    seen = {}

    async def _fake(url, payload, *, token, timeout, label):
        seen["url"] = url
        return _SEARCH_PAYLOAD

    c._post_json = _fake  # type: ignore[assignment]
    out = asyncio.run(c.deep_research("market size"))
    assert out is not None and out.source == "engine_deep"
    assert seen["url"].endswith("/api/research/deep")


def test_entity_intel_parses_results_and_degrades():
    c = _client()

    async def _fake(url, payload, *, token, timeout, label):
        assert url.endswith("/api/server5/search/entity")
        return {"results": [{"name": "Acme Inc", "source_url": "https://acme.com"}], "degraded": False}

    c._post_json = _fake  # type: ignore[assignment]
    ents = asyncio.run(c.entity_intel("payments startups", role="company"))
    assert len(ents) == 1 and ents[0].name == "Acme Inc"

    # disabled → [] without a call
    c2 = _client(enabled=False)
    assert asyncio.run(c2.entity_intel("x")) == []
