from app.services.v4.citation_guard import evaluate_citation_guard
from app.services.v4.content_pipeline import _backfill_critical_slide_citations
from app.services.v4.fact_ledger import FactLedger
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.research_collector import Citation, ResearchPacket


def _packet(*citations: Citation) -> ResearchPacket:
    return ResearchPacket(
        query="Barise AI matchmaking investor deck",
        industry=None,
        company_name="Barise",
        citations=list(citations),
        news_citations=[],
        financial_data={},
        social_signals={},
        duration_ms=0,
    )


def test_backfills_matching_real_research_citation_for_critical_slide() -> None:
    slide = GeneratedSlide(
        index=2,
        intent="market",
        headline="AI matchmaking market expands",
        body="Founders need evidence-backed investor and mentor discovery.",
        citations=[],
    )
    research = _packet(
        Citation(
            title="AI matchmaking and founder discovery research",
            url="https://example.com/ai-matchmaking-research",
            snippet="Research about AI matchmaking, founder discovery, mentors, and investors.",
            source="tavily",
            source_authority=0.8,
        )
    )

    changed = _backfill_critical_slide_citations([slide], research)

    assert changed == 1
    assert slide.citations
    assert slide.citations[0]["url"] == "https://example.com/ai-matchmaking-research"
    assert slide.raw["provenance"]["citation_backfilled_from_research"] is True

    ledger = FactLedger.build_from_deck([slide], research=research)
    verdict = evaluate_citation_guard([slide], ledger)
    assert all(b.code != "critical_slide_unsourced" for b in verdict.blockers)


def test_does_not_backfill_unrelated_research_citation() -> None:
    slide = GeneratedSlide(
        index=3,
        intent="team",
        headline="Operators built the engine",
        body="The team runs discovery, scoring, and outreach systems.",
        citations=[],
    )
    research = _packet(
        Citation(
            title="Global coffee crop report",
            url="https://example.com/coffee-crop-report",
            snippet="Agriculture commodity production and weather conditions.",
            source="serper",
            source_authority=0.7,
        )
    )

    changed = _backfill_critical_slide_citations([slide], research)

    assert changed == 0
    assert slide.citations == []

    ledger = FactLedger.build_from_deck([slide], research=research)
    verdict = evaluate_citation_guard([slide], ledger)
    assert any(b.code == "critical_slide_unsourced" for b in verdict.blockers)
