"""Tests for the Deck Specification Auditor (TASK-2 — McKinsey pitch-deck QA)."""

from __future__ import annotations

from app.services.v4.deck_spec_auditor import audit_deck, audit_slide
from app.services.v4.parallel_writer import GeneratedSlide


def _investor_grade_deck() -> list[GeneratedSlide]:
    return [
        GeneratedSlide(index=0, intent="title", headline="Foundryloop automates founder busywork"),
        GeneratedSlide(index=1, intent="problem", headline="Founders lose 12 hours a week to manual ops"),
        GeneratedSlide(index=2, intent="solution", headline="Our copilot cuts that to under 1 hour"),
        GeneratedSlide(index=3, intent="market", headline="The dev-tools market reaches $40B by 2027",
                       citations=[{"title": "Gartner", "url": "https://g.com", "source": "gartner"}]),
        GeneratedSlide(index=4, intent="product", headline="The product ships as a one-click IDE plugin"),
        GeneratedSlide(index=5, intent="business_model", headline="We charge $40 per seat monthly",
                       stat_blocks=[{"value": "$40", "label": "per seat"}]),
        GeneratedSlide(index=6, intent="traction", headline="Revenue grew 3x in two quarters",
                       stat_blocks=[{"value": "3x", "label": "QoQ"}]),
        GeneratedSlide(index=7, intent="team", headline="Our founders built developer tools at Stripe"),
        GeneratedSlide(index=8, intent="ask", headline="We raise $1.5M to reach $2M ARR"),
        GeneratedSlide(index=9, intent="competition", headline="We win on latency versus incumbents"),
    ]


def test_complete_deck_passes() -> None:
    report = audit_deck(_investor_grade_deck())
    assert report.missing_critical == ()
    assert report.overall_score >= 7.0
    assert isinstance(report.ready_for_investors, bool)


def test_missing_critical_slides_flagged() -> None:
    deck = [
        GeneratedSlide(index=0, intent="title", headline="Acme does X resulting in Y"),
        GeneratedSlide(index=1, intent="problem", headline="Customers waste money on Z"),
    ]
    report = audit_deck(deck)
    # team, ask, market, solution, etc. are missing.
    assert "team" in report.missing_critical
    assert "ask" in report.missing_critical
    assert report.ready_for_investors is False


def test_topic_label_headline_is_weak() -> None:
    slide = GeneratedSlide(index=1, intent="market", headline="Market Size")
    result = audit_slide(slide)
    assert any(i.code == "headline_topic_label" for i in result.issues)
    assert result.passed is False


def test_banned_language_flagged() -> None:
    slide = GeneratedSlide(
        index=1, intent="solution",
        headline="Our platform delivers a result",
        bullets=["A world-class, cutting-edge synergy engine"],
    )
    result = audit_slide(slide)
    assert any(i.code == "banned_language" for i in result.issues)


def test_too_many_bullets_flagged() -> None:
    slide = GeneratedSlide(
        index=1, intent="solution", headline="Our approach cuts cost sharply",
        bullets=["a", "b", "c", "d", "e", "f", "g"],
    )
    result = audit_slide(slide)
    assert any(i.code == "too_many_bullets" for i in result.issues)


def test_data_slide_without_evidence_flagged() -> None:
    slide = GeneratedSlide(index=1, intent="market", headline="The market hits $40B by 2027", citations=[])
    result = audit_slide(slide)
    assert any(i.code == "missing_evidence" for i in result.issues)


def test_data_slide_with_citation_has_no_evidence_issue() -> None:
    slide = GeneratedSlide(
        index=1, intent="market", headline="The market hits $40B by 2027",
        citations=[{"title": "Gartner", "url": "https://g.com", "source": "gartner"}],
    )
    result = audit_slide(slide)
    assert all(i.code != "missing_evidence" for i in result.issues)


def test_report_round_trips_to_dict() -> None:
    report = audit_deck(_investor_grade_deck())
    d = report.to_dict()
    assert "scores" in d and "slide_results" in d
    assert d["overall_score"] == report.overall_score


def test_empty_deck_is_not_ready() -> None:
    report = audit_deck([])
    assert report.ready_for_investors is False
    assert "problem" in report.missing_critical
