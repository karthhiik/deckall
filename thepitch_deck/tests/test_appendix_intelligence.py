"""Tests for the Appendix Intelligence Engine (Phase 7, Task 18 / 18.1).

Covers Req 13.1–13.5 + 19.1/19.2:
  * financial model derives 3 scenarios from a grounded base; omits numbers when
    no base (no fabrication, Property 8)
  * cap-table only from founder-provided fundraising input
  * >= 1 section guaranteed via the pre-mortem diligence fallback (Req 13.3)
  * quantitative claims register into the Fact Ledger as `inferred` (never
    verified) and never block the main-deck Citation Guard
  * round-trip
"""

from __future__ import annotations

from app.services.v4.appendix_intelligence_engine import (
    AppendixReport,
    build_appendix,
    register_claims_in_ledger,
)
from app.services.v4.citation_guard import evaluate_citation_guard
from app.services.v4.fact_ledger import FactLedger, STATUS_INFERRED, STATUS_UNVERIFIED
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.research_collector import Citation, ResearchPacket


def _packet(snippet: str = "") -> ResearchPacket:
    cits = [Citation(title="e", url="https://e.com", snippet=snippet, source="tavily")] if snippet else []
    return ResearchPacket(
        query="deck", industry=None, company_name=None,
        citations=cits, news_citations=[], financial_data={}, social_signals={}, duration_ms=0,
    )


def _slides() -> list[GeneratedSlide]:
    return [
        GeneratedSlide(index=0, intent="title", headline="Acme"),
        GeneratedSlide(index=1, intent="solution", headline="How it works",
                       diagram={"nodes": [{"id": "a", "label": "Edge"}], "edges": []}),
        GeneratedSlide(index=2, intent="market", headline="Big market"),
    ]


def test_financial_model_derives_scenarios_from_grounded_base() -> None:
    ctx = {"financials": {"arr": 1_200_000, "revenue_growth_pct": 30}}
    report = build_appendix(_slides(), FactLedger(), ctx)
    fin = next((s for s in report.sections if s.section_id == "financial_model"), None)
    assert fin is not None
    scenarios = fin.content.get("scenarios") or []
    assert len(scenarios) == 3
    names = {s["scenario"] for s in scenarios}
    assert names == {"conservative", "base", "aggressive"}
    # Claims are produced for ledger registration.
    assert len(report.quantitative_claims) == 3


def test_no_base_means_no_fabricated_numbers() -> None:
    # No financials provided → the section must NOT invent numbers.
    report = build_appendix(_slides(), FactLedger(), {})
    fin = next((s for s in report.sections if s.section_id == "financial_model"), None)
    assert fin is not None
    assert fin.needs_founder_input is True
    assert not fin.content.get("scenarios")
    assert report.quantitative_claims == ()


def test_cap_table_only_from_founder_input() -> None:
    ctx = {"fundraising": {"amount": 3_000_000, "use_of_funds": ["hiring", "GTM"]}}
    report = build_appendix(_slides(), FactLedger(), ctx)
    cap = next((s for s in report.sections if s.section_id == "cap_table"), None)
    assert cap is not None
    assert cap.content.get("rows")


def test_guarantees_at_least_one_section_via_premortem() -> None:
    # No structured input, no diagram-bearing solution → fall back to diligence Q&A.
    slides = [GeneratedSlide(index=0, intent="title", headline="Acme")]
    pre_mortem = {"questions": [{"rank": 1, "text": "How big is the market?", "needs_founder_input": True}]}
    report = build_appendix(slides, FactLedger(), {}, pre_mortem=pre_mortem)
    data_sections = [s for s in report.sections if not s.needs_founder_input]
    assert any(s.section_id == "diligence_questions" for s in data_sections)


def test_claims_register_as_inferred_and_do_not_block_export() -> None:
    ctx = {"financials": {"mrr": 100_000}}
    ledger = FactLedger()
    report = build_appendix(_slides(), ledger, ctx)
    n = register_claims_in_ledger(ledger, report.quantitative_claims)
    assert n == 3
    # Registered appendix facts are `inferred`, never `unverified`.
    appendix_entries = [e for e in ledger.entries() if e.field.startswith("appendix.")]
    assert appendix_entries
    assert all(e.status == STATUS_INFERRED for e in appendix_entries)
    # They must NOT show up as unverified blockers for the main deck.
    assert all(e.status != STATUS_UNVERIFIED for e in appendix_entries)
    verdict = evaluate_citation_guard(_slides(), ledger)
    # No appendix-induced unverified_hard_fact blocker.
    assert all(b.code != "unverified_hard_fact" or b.slide_index >= 0 for b in verdict.blockers)


def test_appendix_round_trips() -> None:
    ctx = {"financials": {"arr": 500_000}, "fundraising": {"amount": 2_000_000}}
    report = build_appendix(_slides(), FactLedger(), ctx)
    restored = AppendixReport.from_dict(report.to_dict())
    assert restored.to_dict() == report.to_dict()
