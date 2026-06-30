"""Tests for the Investor Variant Engine (Phase 2, Task 8 / 8.1).

Covers Req 6.1–6.7 and Property 5 (variant verified-fact set ⊆ master):
  * emphasis/order per investor type
  * title pinned first, ask/closing pinned last
  * fact-subset invariant (no new hard fact vs master)
  * DeckVariant serialize/deserialize round-trip
  * unknown investor type raises
"""

from __future__ import annotations

import pytest

from app.services.v4.fact_ledger import FactLedger
from app.services.v4.investor_variant_engine import (
    INVESTOR_TYPES,
    DeckVariant,
    build_all_variants,
    build_variant,
)
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.research_collector import Citation, ResearchPacket


def _packet(snippet: str = "") -> ResearchPacket:
    cits = [Citation(title="e", url="https://e.com", snippet=snippet, source="tavily")] if snippet else []
    return ResearchPacket(
        query="deck", industry=None, company_name=None,
        citations=cits, news_citations=[], financial_data={}, social_signals={}, duration_ms=0,
    )


def _master_deck() -> list[GeneratedSlide]:
    return [
        GeneratedSlide(index=0, intent="title", headline="Acme"),
        GeneratedSlide(index=1, intent="problem", headline="Support tickets pile up"),
        GeneratedSlide(index=2, intent="solution", headline="Automated triage"),
        GeneratedSlide(index=3, intent="market", headline="Market grew 85% per analysts",
                       citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}]),
        GeneratedSlide(index=4, intent="traction", headline="Revenue reached $1.2M",
                       citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}]),
        GeneratedSlide(index=5, intent="team", headline="Ex-Stripe founders"),
        GeneratedSlide(index=6, intent="ask", headline="Raising $3M"),
    ]


def _ledger(slides) -> FactLedger:
    return FactLedger.build_from_deck(
        slides, research=_packet("market grew 85% per analysts revenue reached $1.2M"),
        user_query="raising round",
    )


def test_seed_vc_leads_with_market_and_team() -> None:
    slides = _master_deck()
    variant = build_variant(slides, _ledger(slides), "seed_vc")
    # Title pinned first, ask pinned last.
    assert variant.slide_order[0] == 0
    assert variant.slide_order[-1] == 6
    # Body leads with market (3) then team (5) before problem/solution.
    body = [i for i in variant.slide_order if i not in (0, 6)]
    assert body.index(3) < body.index(1)  # market before problem
    assert "market" in variant.emphasis


def test_growth_equity_emphasizes_financial_intents() -> None:
    slides = _master_deck()
    variant = build_variant(slides, _ledger(slides), "growth_equity")
    body = [i for i in variant.slide_order if i not in (0, 6)]
    # traction (4) should lead for growth equity.
    assert body[0] == 4
    assert variant.emphasis.get("traction", 0) > 1.0


def test_all_investor_types_build() -> None:
    slides = _master_deck()
    variants = build_all_variants(slides, _ledger(slides))
    assert set(variants.keys()) == set(INVESTOR_TYPES)
    for v in variants.values():
        # Every slide index is preserved exactly once (reorder, not drop).
        assert sorted(v.slide_order) == [s.index for s in slides]


def test_fact_subset_invariant_holds() -> None:
    slides = _master_deck()
    ledger = _ledger(slides)
    master_ids = {e.fact_id for e in ledger.entries()}
    for itype in INVESTOR_TYPES:
        variant = build_variant(slides, ledger, itype)
        assert set(variant.fact_refs).issubset(master_ids)


def test_variant_round_trips_through_doc() -> None:
    slides = _master_deck()
    variant = build_variant(slides, _ledger(slides), "angel")
    restored = DeckVariant.from_doc(variant.to_doc())
    assert restored.investor_type == variant.investor_type
    assert restored.slide_order == variant.slide_order
    assert restored.emphasis == variant.emphasis
    assert restored.fact_refs == variant.fact_refs


def test_unknown_investor_type_raises() -> None:
    slides = _master_deck()
    with pytest.raises(ValueError):
        build_variant(slides, _ledger(slides), "hedge_fund")


def test_no_new_fact_introduced_vs_master() -> None:
    # A variant must never reference a fact_id absent from the master ledger.
    slides = _master_deck()
    ledger = _ledger(slides)
    variant = build_variant(slides, ledger, "corporate_vc")
    master_ids = {e.fact_id for e in ledger.entries()}
    new_facts = set(variant.fact_refs) - master_ids
    assert new_facts == set()
