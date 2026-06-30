"""Tests for the Narrative Stress-Tester + Pre-Mortem Generator (Phase 3, Task 11.1).

Covers Req 8.1–8.4 and 9.1–9.5:
  * weakness typing (unsupported_claim / missing_evidence / weak_logic)
  * stress test never mutates slides (Req 8.4)
  * pre-mortem ranks questions, grounds answers, flags needs_founder_input
  * zero-question deck → insufficient_research meta-indicator (Req 9.5)
  * round-trips for both reports
"""

from __future__ import annotations

import copy

from app.services.v4.fact_ledger import FactLedger
from app.services.v4.narrative_stress_tester import (
    StressTestReport,
    WEAKNESS_MISSING_EVIDENCE,
    WEAKNESS_UNSUPPORTED_CLAIM,
    stress_test_deck,
)
from app.services.v4.pre_mortem_generator import (
    ANSWER_SOURCE_FACT,
    PreMortemReport,
    generate_pre_mortem,
)
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.research_collector import Citation, ResearchPacket


def _packet(snippet: str = "") -> ResearchPacket:
    cits = [Citation(title="e", url="https://e.com", snippet=snippet, source="tavily")] if snippet else []
    return ResearchPacket(
        query="deck", industry=None, company_name=None,
        citations=cits, news_citations=[], financial_data={}, social_signals={}, duration_ms=0,
    )


def test_unsupported_fact_becomes_weakness() -> None:
    slide = GeneratedSlide(index=1, intent="market", headline="TAM is $99B", citations=[])
    ledger = FactLedger.build_from_deck([slide], research=_packet(""))  # no evidence
    report = stress_test_deck([slide], ledger)
    assert any(w.weakness_type == WEAKNESS_UNSUPPORTED_CLAIM for w in report.weaknesses)
    # The weakness references the fact ledger entry.
    assert any(w.fact_id and w.fact_status for w in report.weaknesses)


def test_missing_evidence_on_critical_slide() -> None:
    slide = GeneratedSlide(index=2, intent="team", headline="World-class team", citations=[])
    ledger = FactLedger.build_from_deck([slide], research=_packet(""))
    report = stress_test_deck([slide], ledger)
    assert any(w.weakness_type == WEAKNESS_MISSING_EVIDENCE for w in report.weaknesses)


def test_stress_test_does_not_mutate_slides() -> None:
    slide = GeneratedSlide(index=1, intent="market", headline="TAM is $99B", bullets=["a", "b"], citations=[])
    before = copy.deepcopy({
        "headline": slide.headline, "bullets": list(slide.bullets), "citations": list(slide.citations),
    })
    ledger = FactLedger.build_from_deck([slide], research=_packet(""))
    stress_test_deck([slide], ledger)
    assert slide.headline == before["headline"]
    assert slide.bullets == before["bullets"]
    assert slide.citations == before["citations"]


def test_clean_grounded_deck_has_no_unsupported_weakness() -> None:
    slide = GeneratedSlide(
        index=1, intent="market", headline="Market grew 85% per analysts",
        citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}],
    )
    ledger = FactLedger.build_from_deck([slide], research=_packet("market grew 85% per analysts"))
    report = stress_test_deck([slide], ledger)
    assert not report.by_type(WEAKNESS_UNSUPPORTED_CLAIM)


def test_pre_mortem_ranks_and_grounds() -> None:
    slides = [
        GeneratedSlide(index=0, intent="title", headline="Acme"),
        GeneratedSlide(index=1, intent="market", headline="Market grew 85% per analysts",
                       citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}]),
        GeneratedSlide(index=2, intent="team", headline="Founders", citations=[]),
    ]
    ledger = FactLedger.build_from_deck(slides, research=_packet("market grew 85% per analysts"))
    stress = stress_test_deck(slides, ledger)
    report = generate_pre_mortem(slides, ledger, stress)
    assert len(report.questions) >= 1
    # Ranks are sequential starting at 1.
    assert [q.rank for q in report.questions] == list(range(1, len(report.questions) + 1))
    # The market slide has a verified fact → at least one fact-grounded answer.
    assert any(q.answer_source == ANSWER_SOURCE_FACT for q in report.questions)


def test_pre_mortem_flags_founder_input_when_no_evidence() -> None:
    slides = [GeneratedSlide(index=0, intent="solution", headline="Our approach", citations=[])]
    ledger = FactLedger.build_from_deck(slides, research=_packet(""))
    report = generate_pre_mortem(slides, ledger, stress_test_deck(slides, ledger))
    assert any(q.needs_founder_input for q in report.questions)


def test_empty_deck_is_insufficient_research() -> None:
    report = generate_pre_mortem([], None, None)
    assert report.insufficient_research is True
    assert len(report.questions) == 0


def test_reports_round_trip() -> None:
    slides = [GeneratedSlide(index=1, intent="market", headline="TAM $99B", citations=[])]
    ledger = FactLedger.build_from_deck(slides, research=_packet(""))
    stress = stress_test_deck(slides, ledger)
    assert StressTestReport.from_dict(stress.to_dict()).to_dict() == stress.to_dict()
    pm = generate_pre_mortem(slides, ledger, stress)
    assert PreMortemReport.from_dict(pm.to_dict()).to_dict() == pm.to_dict()
