"""Tests for the V4 Provenance Classifier (Trust layer, Group 1, Task 2.1).

Covers (Property 6 / Req 2.1, 2.2, 2.3, 2.5):
  * data source wins over generation method (LLM-phrased + research-backed → verified_data)
  * framing/vision with no trace → founder_narrative
  * totality: every present field gets exactly one label
  * classification never strips content
"""

from __future__ import annotations

from app.services.v4.fact_ledger import FactLedger
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.provenance_classifier import (
    FOUNDER_NARRATIVE,
    VERIFIED_DATA,
    classify_slide,
    summarize,
)
from app.services.v4.research_collector import Citation, ResearchPacket


def _packet(snippet: str) -> ResearchPacket:
    return ResearchPacket(
        query="deck", industry=None, company_name=None,
        citations=[Citation(title="e", url="https://e.com", snippet=snippet, source="tavily")],
        news_citations=[], financial_data={}, social_signals={}, duration_ms=0,
    )


def _set_field_categories(slide: GeneratedSlide, cats: dict[str, str]) -> None:
    raw = slide.raw if isinstance(slide.raw, dict) else {}
    raw.setdefault("provenance", {})["field_categories"] = cats
    slide.raw = raw


def test_research_backed_field_is_verified_even_if_llm_phrased() -> None:
    slide = GeneratedSlide(
        index=1, intent="market",
        headline="The market grew 85% last year",
        citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}],
    )
    _set_field_categories(slide, {"headline": "research_url"})
    ledger = FactLedger.build_from_deck([slide], research=_packet("market grew 85% last year"))

    labels = classify_slide(slide, ledger)
    assert labels["headline"] == VERIFIED_DATA


def test_framing_without_trace_is_founder_narrative() -> None:
    slide = GeneratedSlide(
        index=0, intent="vision",
        headline="We believe the future of work is autonomous",
        body="This is the moment we knew it had to exist.",
        citations=[],
    )
    _set_field_categories(slide, {"headline": "model_inferred", "body": "model_inferred"})
    ledger = FactLedger.build_from_deck([slide], research=_packet("unrelated evidence"))

    labels = classify_slide(slide, ledger)
    assert labels["headline"] == FOUNDER_NARRATIVE
    assert labels["body"] == FOUNDER_NARRATIVE


def test_every_present_field_gets_exactly_one_label() -> None:
    slide = GeneratedSlide(
        index=2, intent="solution",
        headline="A sharp claim",
        subheadline="A supporting line",
        bullets=["point one", "point two"],
        citations=[],
    )
    _set_field_categories(slide, {})
    labels = classify_slide(slide, FactLedger())

    for field in ("headline", "subheadline", "bullets"):
        assert field in labels
        assert labels[field] in (VERIFIED_DATA, FOUNDER_NARRATIVE)
    # absent field is not labeled
    assert "stat_blocks" not in labels


def test_classification_does_not_strip_content() -> None:
    slide = GeneratedSlide(
        index=1, intent="vision",
        headline="Our north star",
        body="A human story that should survive classification.",
        citations=[],
    )
    _set_field_categories(slide, {})
    classify_slide(slide, FactLedger())
    assert slide.headline == "Our north star"
    assert slide.body == "A human story that should survive classification."


def test_summarize_counts_labels_across_deck() -> None:
    s1 = GeneratedSlide(index=0, intent="vision", headline="Vision line", citations=[])
    _set_field_categories(s1, {})
    s2 = GeneratedSlide(
        index=1, intent="market", headline="Market grew 85%",
        citations=[{"title": "s", "url": "https://e.com", "source": "tavily"}],
    )
    _set_field_categories(s2, {"headline": "research_url"})
    ledger = FactLedger.build_from_deck([s1, s2], research=_packet("market grew 85%"))
    classify_slide(s1, ledger)
    classify_slide(s2, ledger)

    summary = summarize([s1, s2])
    assert summary["verified_data_count"] >= 1
    assert summary["founder_narrative_count"] >= 1
