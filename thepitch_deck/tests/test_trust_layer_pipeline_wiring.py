"""Tests for the Trust Layer wiring into the V4 content pipeline (Group 1, Task 4).

These verify the contract between the pipeline's trust stage and the
generation_v4 router persistence, without invoking the LLM/research stages:

  * The trust_data dict produced by the pipeline has the exact keys the
    router reads (fact_ledger / provenance_labels / provenance_summary /
    citation_verdict), each JSON-serialisable.
  * The fact_ledger sub-doc round-trips (Property 1).
  * The citation_verdict sub-doc exposes export_ready_trust / verified_count /
    blocking_count for the router's GET projection.
  * An ungrounded hard fact propagates a block all the way to the verdict
    (Property 3 / no silent ready).
"""

from __future__ import annotations

import json

from app.services.v4.citation_guard import evaluate_citation_guard
from app.services.v4.fact_ledger import FactLedger
from app.services.v4.provenance_classifier import classify_deck, summarize as classify_summarize
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.research_collector import Citation, ResearchPacket


def _packet(snippet: str = "") -> ResearchPacket:
    cits = (
        [Citation(title="e", url="https://e.com", snippet=snippet, source="tavily")]
        if snippet
        else []
    )
    return ResearchPacket(
        query="deck",
        industry=None,
        company_name=None,
        citations=cits,
        news_citations=[],
        financial_data={},
        social_signals={},
        duration_ms=0,
    )


def _build_trust_data(slides, research, user_query="", structured_context=None) -> dict:
    """Mirror exactly what V4ContentPipeline.generate attaches as result.trust_data."""
    fact_ledger = FactLedger.build_from_deck(
        slides=slides,
        research=research,
        user_query=user_query,
        structured_context=structured_context,
    )
    provenance_labels = classify_deck(slides, fact_ledger)
    provenance_summary = classify_summarize(slides)
    citation_verdict = evaluate_citation_guard(slides, fact_ledger)
    return {
        "fact_ledger": fact_ledger.to_doc(),
        "provenance_labels": provenance_labels,
        "provenance_summary": provenance_summary,
        "citation_verdict": citation_verdict.to_dict(),
    }


def test_trust_data_has_router_contract_keys() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="market",
        headline="Market grew 85% last year",
        citations=[{"title": "src", "url": "https://example.com", "source": "tavily"}],
    )
    trust = _build_trust_data([slide], _packet("market grew 85% last year"), user_query="pitch")

    # Exactly the keys the router persists and projects.
    assert set(trust.keys()) == {
        "fact_ledger",
        "provenance_labels",
        "provenance_summary",
        "citation_verdict",
    }
    # citation_verdict exposes the fields the GET projection reads.
    for key in ("export_ready_trust", "verified_count", "blocking_count"):
        assert key in trust["citation_verdict"]


def test_trust_data_is_json_serialisable() -> None:
    slides = [
        GeneratedSlide(index=0, intent="title", headline="Acme", citations=[]),
        GeneratedSlide(
            index=1,
            intent="market",
            headline="TAM is $5B per analysts",
            citations=[{"title": "rep", "url": "https://r.com", "source": "exa"}],
        ),
    ]
    trust = _build_trust_data(slides, _packet("TAM is $5B per analysts"), user_query="raise")
    # Must survive the same json.dumps the Mongo driver / API layer applies.
    encoded = json.dumps(trust, default=str)
    assert isinstance(encoded, str) and len(encoded) > 2


def test_fact_ledger_subdoc_round_trips_in_trust_data() -> None:
    slide = GeneratedSlide(
        index=2,
        intent="traction",
        headline="Revenue reached $1.2M",
        citations=[{"title": "rep", "url": "https://r.com", "source": "exa"}],
    )
    trust = _build_trust_data([slide], _packet("revenue reached $1.2M"), user_query="growth")
    restored = FactLedger.from_doc(trust["fact_ledger"])
    rebuilt = FactLedger.from_doc(restored.to_doc())
    assert rebuilt.entries() == restored.entries()


def test_ungrounded_fact_blocks_through_verdict() -> None:
    # No evidence, no citation -> unverified -> block, never silently ready.
    slide = GeneratedSlide(index=1, intent="market", headline="TAM is $99B", citations=[])
    trust = _build_trust_data([slide], _packet(""), user_query="x")
    verdict = trust["citation_verdict"]
    assert verdict["export_ready_trust"] is False
    assert verdict["blocking_count"] >= 1


def test_grounded_cited_fact_is_export_ready() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="market",
        headline="Market grew 85% per analysts",
        citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}],
    )
    trust = _build_trust_data([slide], _packet("market grew 85% per analysts"))
    verdict = trust["citation_verdict"]
    assert verdict["export_ready_trust"] is True
    assert verdict["verified_count"] >= 1


def test_provenance_summary_counts_are_present() -> None:
    slide = GeneratedSlide(
        index=1,
        intent="market",
        headline="Market grew 85%",
        body="A human framing of why this matters.",
        citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}],
    )
    trust = _build_trust_data([slide], _packet("market grew 85%"))
    summary = trust["provenance_summary"]
    assert "verified_data_count" in summary
    assert "founder_narrative_count" in summary


# ── compute_export_readiness merge with Citation verdict (Req 3.5) ──

from app.services.v4.production_quality_gate import compute_export_readiness


def _clean_gate(score: int = 90) -> dict:
    return {"blocked": False, "score": score, "summary": "ok", "slide_reports": [], "issues": []}


def test_export_readiness_without_verdict_is_unchanged() -> None:
    # Backward-compatible: omitting the verdict keeps the legacy contract.
    readiness = compute_export_readiness(_clean_gate(90))
    assert readiness["export_ready"] is True
    assert readiness["quality_state"] == "ready"
    assert readiness["export_blockers"] == []


def test_trust_blocker_forces_export_blocked() -> None:
    # A clean production gate but a trust blocker must block export (Req 3.5).
    verdict = {
        "export_ready_trust": False,
        "verified_count": 0,
        "blocking_count": 1,
        "blockers": [
            {"slide_index": 1, "code": "unverified_hard_fact",
             "message": "Unsupported number '$99B' has no citation.", "fact_id": "abc123"},
        ],
    }
    readiness = compute_export_readiness(_clean_gate(90), verdict)
    assert readiness["export_ready"] is False
    assert readiness["quality_state"] == "blocked"
    assert any(b["code"] == "unverified_hard_fact" for b in readiness["export_blockers"])
    assert readiness["trust_export_ready"] is False
    assert readiness["trust_blocking_count"] == 1


def test_trust_ready_verdict_keeps_export_ready() -> None:
    verdict = {
        "export_ready_trust": True,
        "verified_count": 3,
        "blocking_count": 0,
        "blockers": [],
    }
    readiness = compute_export_readiness(_clean_gate(90), verdict)
    assert readiness["export_ready"] is True
    assert readiness["trust_export_ready"] is True
    assert readiness["trust_verified_count"] == 3


def test_malformed_verdict_is_noop() -> None:
    # Degradation safety: a malformed verdict must never raise or flip readiness.
    readiness = compute_export_readiness(_clean_gate(90), {"unexpected": "shape"})
    assert readiness["export_ready"] is True


def test_production_blocker_and_trust_blocker_both_listed() -> None:
    gate = {
        "blocked": True,
        "score": 40,
        "summary": "bad",
        "slide_reports": [],
        "issues": [
            {"severity": "blocker", "code": "placeholder", "message": "placeholder text",
             "slide_index": 2, "target": "", "recommendation": ""},
        ],
    }
    verdict = {
        "export_ready_trust": False,
        "verified_count": 0,
        "blocking_count": 1,
        "blockers": [
            {"slide_index": 3, "code": "critical_slide_unsourced",
             "message": "team slide unsourced", "fact_id": ""},
        ],
    }
    readiness = compute_export_readiness(gate, verdict)
    assert readiness["export_ready"] is False
    codes = {b["code"] for b in readiness["export_blockers"]}
    assert "placeholder" in codes
    assert "critical_slide_unsourced" in codes


# ── compute_export_readiness merge with Design verdict (Task 22) ──


def test_design_hard_blocker_blocks_export() -> None:
    gate = _clean_gate(90)
    design = {
        "passed": False,
        "overall_score": 0.0,
        "design_blockers": [
            {"slide_index": 2, "dimension": "overall", "severity": "blocker",
             "message": "Slide failed all design checks."},
        ],
    }
    readiness = compute_export_readiness(gate, None, design)
    assert readiness["export_ready"] is False
    assert readiness["quality_state"] == "blocked"
    assert any(b["code"].startswith("design_") for b in readiness["export_blockers"])


def test_design_warning_does_not_block() -> None:
    gate = _clean_gate(90)
    design = {
        "passed": True,
        "overall_score": 6.5,
        "design_blockers": [
            {"slide_index": -1, "dimension": "color", "severity": "warning",
             "message": "Deck color averages 5.5/10."},
        ],
    }
    readiness = compute_export_readiness(gate, None, design)
    assert readiness["export_ready"] is True
    assert readiness["design_score"] == 6.5


def test_no_design_verdict_is_noop() -> None:
    readiness = compute_export_readiness(_clean_gate(90), None, None)
    assert readiness["export_ready"] is True
