"""Tests for the V4 Fact Ledger (Trust layer, Group 1, Task 1).

Covers:
  * status mapping (verified / corroborated / unverified)
  * confidence 0.0 for uncited hard facts (Property 2 / Req 1.2, 5.3)
  * whitelisted tokens (years / tiny ints) are not recorded as hard facts
  * slide-index isolation on single-slide regen (Req 1.5)
  * Fact Ledger round-trip: from_doc(to_doc(L)) ≡ L (Property 1 / Req 1.4)
  * the additive numeric_grounder.classify_slide_tokens helper
"""

from __future__ import annotations

from app.services.v4.fact_ledger import (
    FactLedger,
    STATUS_CORROBORATED,
    STATUS_UNVERIFIED,
    STATUS_VERIFIED,
)
from app.services.v4.numeric_grounder import classify_slide_tokens
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.research_collector import Citation, ResearchPacket


# ── Fixtures ─────────────────────────────────────────────────────


def _packet(snippet: str = "") -> ResearchPacket:
    citations = []
    if snippet:
        citations = [
            Citation(title="evidence", url="https://example.com/e", snippet=snippet, source="tavily")
        ]
    return ResearchPacket(
        query="pitch deck",
        industry=None,
        company_name=None,
        citations=citations,
        news_citations=[],
        financial_data={},
        social_signals={},
        duration_ms=0,
    )


def _empty_packet() -> ResearchPacket:
    return _packet("")


# ── classify_slide_tokens (additive numeric_grounder helper) ─────


def test_classify_tokens_marks_grounded_and_ungrounded() -> None:
    slide = {"headline": "Adoption hit 85% while churn was 13%"}
    # Evidence grounds 85% but not 13%.
    tokens = classify_slide_tokens(slide, evidence_text="Reports show 85% adoption this year")
    by_norm = {t.normalised: t for t in tokens}
    assert by_norm["85%"].grounded is True
    assert by_norm["13%"].grounded is False


def test_classify_tokens_whitelists_years() -> None:
    slide = {"headline": "Founded in 2021"}
    tokens = classify_slide_tokens(slide, evidence_text="")
    # 2021 is a year → whitelisted, reported grounded+whitelisted.
    assert all(t.whitelisted for t in tokens)


# ── Status mapping ───────────────────────────────────────────────


def test_grounded_with_citation_is_verified() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="market",
        headline="Market grew 85% last year",
        citations=[{"title": "src", "url": "https://example.com", "source": "tavily"}],
    )
    ledger = FactLedger.build_from_deck(
        [slide], research=_packet("market grew 85% last year"), user_query="pitch deck"
    )
    entries = ledger.for_slide(1)
    assert entries, "expected at least one harvested fact"
    fact = next(e for e in entries if e.normalized_value == "85%")
    assert fact.status == STATUS_VERIFIED
    assert fact.confidence > 0.9
    assert fact.citations  # citation carried onto a verified fact


def test_grounded_without_citation_is_corroborated() -> None:
    slide = GeneratedSlide(
        index=0,
        intent="market",
        headline="Adoption reached 72%",
        citations=[],  # no citation attached to the slide
    )
    ledger = FactLedger.build_from_deck(
        [slide], research=_packet("independent report: adoption reached 72%"), user_query="x"
    )
    fact = next(e for e in ledger.for_slide(0) if e.normalized_value == "72%")
    assert fact.status == STATUS_CORROBORATED
    assert 0.0 < fact.confidence < 0.95


def test_ungrounded_uncited_is_unverified_with_zero_confidence() -> None:
    # Property 2 / Req 1.2, 5.3: no uncited+ungrounded hard fact is verified.
    slide = GeneratedSlide(
        index=3,
        intent="market",
        headline="TAM is $99M",
        citations=[],
    )
    ledger = FactLedger.build_from_deck([slide], research=_empty_packet(), user_query="deck")
    fact = next(e for e in ledger.for_slide(3) if "99" in e.normalized_value)
    assert fact.status == STATUS_UNVERIFIED
    assert fact.confidence == 0.0
    assert fact.citations == ()


# ── Slide-index isolation on regen (Req 1.5) ─────────────────────


def test_replace_slide_entries_only_touches_target_slide() -> None:
    slide_a = GeneratedSlide(index=2, intent="market", headline="Share is 40%", citations=[])
    slide_b = GeneratedSlide(index=5, intent="traction", headline="Revenue up 60%", citations=[])
    ledger = FactLedger.build_from_deck([slide_a, slide_b], research=_empty_packet())
    assert ledger.for_slide(2)
    assert ledger.for_slide(5)

    # Regenerate slide 2 with a different number.
    regenerated = GeneratedSlide(index=2, intent="market", headline="Share is 55%", citations=[])
    new_ledger = FactLedger.build_from_deck([regenerated], research=_empty_packet())
    ledger.replace_slide_entries(2, new_ledger)

    norms_2 = {e.normalized_value for e in ledger.for_slide(2)}
    assert "55%" in norms_2 and "40%" not in norms_2  # slide 2 swapped
    assert {e.normalized_value for e in ledger.for_slide(5)} == {"60%"}  # slide 5 untouched


# ── Round-trip property (Property 1 / Req 1.4) ───────────────────


def test_fact_ledger_round_trips_through_doc() -> None:
    slides = [
        GeneratedSlide(
            index=1, intent="market", headline="Market grew 85%",
            citations=[{"title": "s", "url": "https://e.com", "source": "exa"}],
        ),
        GeneratedSlide(index=2, intent="traction", headline="Churn just 13% though", citations=[]),
        GeneratedSlide(index=3, intent="ask", headline="Raising $2.5M", citations=[]),
    ]
    ledger = FactLedger.build_from_deck(
        slides, research=_packet("market grew 85% per analysts"), user_query="raising round"
    )
    restored = FactLedger.from_doc(ledger.to_doc())

    assert restored.entries() == ledger.entries()
    assert restored.to_doc() == ledger.to_doc()
    assert restored.verified_count() == ledger.verified_count()
