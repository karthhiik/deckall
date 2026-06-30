"""Tests for the V4 Citation Guard (Trust layer, Group 1, Task 3.1).

Covers (Property 3 / Req 3.2, 3.4, 4.4):
  * an unverified hard fact blocks export
  * an empty fact set is export-ready
  * a critical-intent slide without citation or requires_user_input blocks
  * a critical-intent slide with requires_user_input does NOT block
"""

from __future__ import annotations

from app.services.v4.citation_guard import evaluate_citation_guard
from app.services.v4.fact_ledger import FactLedger
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.research_collector import Citation, ResearchPacket


def _packet(snippet: str = "") -> ResearchPacket:
    cits = [Citation(title="e", url="https://e.com", snippet=snippet, source="tavily")] if snippet else []
    return ResearchPacket(
        query="deck", industry=None, company_name=None,
        citations=cits, news_citations=[], financial_data={}, social_signals={},
        duration_ms=0,
    )


def test_unverified_fact_blocks_export() -> None:
    slide = GeneratedSlide(index=1, intent="market", headline="TAM is $99M", citations=[])
    ledger = FactLedger.build_from_deck([slide], research=_packet(""))  # no evidence
    verdict = evaluate_citation_guard([slide], ledger)
    assert verdict.export_ready_trust is False
    assert verdict.blocking_count >= 1
    assert any(b.code == "unverified_hard_fact" for b in verdict.blockers)


def test_empty_fact_set_is_ready() -> None:
    # A title slide with no hard facts and a non-critical intent.
    slide = GeneratedSlide(index=0, intent="title", headline="Acme", citations=[])
    ledger = FactLedger.build_from_deck([slide], research=_packet(""))
    verdict = evaluate_citation_guard([slide], ledger)
    assert verdict.export_ready_trust is True
    assert verdict.blocking_count == 0


def test_critical_slide_without_citation_or_flag_blocks() -> None:
    # Critical intent, has content, no numeric facts, no citation, no flag.
    slide = GeneratedSlide(index=2, intent="team", headline="World-class team", citations=[])
    ledger = FactLedger.build_from_deck([slide], research=_packet(""))
    verdict = evaluate_citation_guard([slide], ledger)
    assert verdict.export_ready_trust is False
    assert any(b.code == "critical_slide_unsourced" for b in verdict.blockers)


def test_critical_slide_with_requires_user_input_does_not_block() -> None:
    slide = GeneratedSlide(
        index=2, intent="team", headline="Team", citations=[], requires_user_input=True
    )
    ledger = FactLedger.build_from_deck([slide], research=_packet(""))
    verdict = evaluate_citation_guard([slide], ledger)
    assert all(b.code != "critical_slide_unsourced" for b in verdict.blockers)


def test_verified_fact_is_export_ready() -> None:
    slide = GeneratedSlide(
        index=1, intent="market", headline="Market grew 85%",
        citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}],
    )
    ledger = FactLedger.build_from_deck([slide], research=_packet("market grew 85% per analysts"))
    verdict = evaluate_citation_guard([slide], ledger)
    assert verdict.export_ready_trust is True
    assert verdict.verified_count >= 1
