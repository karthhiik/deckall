"""Deck export round-trip property test (Phase 8, Task 22.1).

Property 7 / Req 16.4: exporting a deck to JSON and restoring it yields an
equivalent deck, including Fact-Ledger references and per-field provenance
labels. ``hypothesis`` is not installed in this environment, so we drive the
property with a deterministic generator covering varied deck shapes (charts,
tables, provenance labels, fact refs, trust artifacts, design tokens).
"""

from __future__ import annotations

from app.services.v4.deck_serialization import (
    build_deck_export,
    deck_from_json,
    deck_to_json,
    restore_deck,
    roundtrip,
)


def _slide_dto(idx: int, *, provenance=None, chart=None, table=None) -> dict:
    return {
        "id": f"slide-{idx}",
        "project_id": "p1",
        "index": idx,
        "intent": "market" if idx % 2 else "title",
        "layout": "auto",
        "headline": f"Headline {idx}",
        "subheadline": "",
        "bullets": [f"b{idx}-1", f"b{idx}-2"],
        "body": "",
        "stat_blocks": [{"value": "$1M", "label": "ARR"}] if idx % 2 else [],
        "chart": chart,
        "table": table,
        "citations": [{"title": "src", "url": "https://e.com", "source": "tavily"}] if idx % 2 else [],
        "provenance": provenance or {"labels": {"headline": "founder_narrative"}, "fact_refs": {}},
        "version": 1,
    }


def _project(*, with_trust=True) -> dict:
    return {
        "_id": "p1",
        "project_id": "p1",
        "title": "Acme Deck",
        "company_name": "Acme",
        "purpose": "seed_round",
        "narrative_arc": "investor_pitch",
        "industry": "ai",
        "design_tokens": {"palette": {"primary": "#0043CE", "background": "#0B0D12"}},
        "design_verdict": {"passed": True, "overall_score": 7.5, "per_dimension_scores": {"color": 8.0}},
        "trust_data": {
            "fact_ledger": {"entries": [
                {"fact_id": "abc123", "slide_index": 1, "field": "stat_blocks[0].value",
                 "claim_text": "$1M ARR", "normalized_value": "1m", "fact_kind": "funding",
                 "citations": [], "confidence": 0.95, "source_descriptor": "research_url",
                 "status": "verified", "last_verified_at": "2026-01-01T00:00:00Z"},
            ]},
            "provenance_summary": {"verified_data_count": 1, "founder_narrative_count": 3},
            "citation_verdict": {"export_ready_trust": True, "verified_count": 1,
                                 "blocking_count": 0, "blockers": []},
        } if with_trust else None,
    }


def _decks():
    yield build_deck_export(
        project=_project(with_trust=True),
        slide_dtos=[
            _slide_dto(0),
            _slide_dto(1, provenance={"labels": {"stat_blocks": "verified_data"},
                                      "fact_refs": {"stat_blocks": "abc123"}}),
        ],
    )
    yield build_deck_export(
        project=_project(with_trust=False),
        slide_dtos=[
            _slide_dto(0, chart={"type": "bar", "data": [{"label": "25", "value": 1}]}),
            _slide_dto(1, table={"headers": ["a", "b"], "rows": [["1", "2"]]}),
            _slide_dto(2),
        ],
    )
    # Empty-ish deck.
    yield build_deck_export(project=_project(with_trust=False), slide_dtos=[_slide_dto(0)])


def test_export_json_round_trips_identity() -> None:
    for payload in _decks():
        restored = roundtrip(payload)
        assert restored == restore_deck(payload)


def test_provenance_labels_and_fact_refs_survive() -> None:
    payload = build_deck_export(
        project=_project(with_trust=True),
        slide_dtos=[_slide_dto(1, provenance={
            "labels": {"stat_blocks": "verified_data", "headline": "founder_narrative"},
            "fact_refs": {"stat_blocks": "abc123"},
        })],
    )
    restored = roundtrip(payload)
    prov = restored["slides"][0]["provenance"]
    assert prov["labels"]["stat_blocks"] == "verified_data"
    assert prov["fact_refs"]["stat_blocks"] == "abc123"


def test_fact_ledger_refs_survive_in_trust() -> None:
    payload = build_deck_export(project=_project(with_trust=True), slide_dtos=[_slide_dto(1)])
    restored = roundtrip(payload)
    entries = restored["trust"]["fact_ledger"]["entries"]
    assert entries[0]["fact_id"] == "abc123"
    assert entries[0]["status"] == "verified"


def test_design_tokens_and_verdict_survive() -> None:
    payload = build_deck_export(project=_project(), slide_dtos=[_slide_dto(0)])
    restored = roundtrip(payload)
    assert restored["design_tokens"]["palette"]["primary"] == "#0043CE"
    assert restored["design_verdict"]["passed"] is True


def test_json_string_is_stable_and_parseable() -> None:
    payload = build_deck_export(project=_project(), slide_dtos=[_slide_dto(0), _slide_dto(1)])
    s1 = deck_to_json(payload)
    s2 = deck_to_json(deck_from_json(s1))
    # Stable key order → byte-identical re-serialization.
    assert s1 == s2
