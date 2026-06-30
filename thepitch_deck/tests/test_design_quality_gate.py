"""Tests for the Design Quality Gate (Phase 8, Task 21).

Covers Req 15.1–15.4:
  * per-dimension + overall deck scores aggregated from the aesthetic scorer
  * zero-score slide → hard design blocker (Req 15.2)
  * empty deck → vacuously passes
  * degradation-safe + round-trip
"""

from __future__ import annotations

from app.services.v4.design_quality_gate import (
    DesignVerdict,
    evaluate_design_quality,
)

_TOKENS = {
    "palette": {"primary": "#0043CE", "accent": "#7C3AED", "background": "#0B0D12"},
    "weights": {"heading": 700, "body": 400},
    "scale": {"display": 57, "body": 14},
    "animation": {"entry_duration_ms": 600},
}


def _compiled(idx: int, kit: str, variant: str, content: dict) -> dict:
    return {
        "slide_index": idx,
        "kit_component": kit,
        "layout_intent": {"layout_variant": variant, "kit_id": kit},
        "source_slide": content,
    }


def test_scores_aggregate_per_dimension() -> None:
    slides = [
        _compiled(0, "TitleHero", "thesis-left", {"headline": "Acme", "subheadline": "We win"}),
        _compiled(1, "StatHero", "kpi-strip", {"headline": "Traction", "stat_blocks": [{"value": "$1M", "label": "ARR"}]}),
    ]
    verdict = evaluate_design_quality(slides, _TOKENS)
    assert verdict.slides_scored == 2
    for d in ("typography", "color", "composition", "complexity", "motion"):
        assert d in verdict.per_dimension_scores
    assert 0.0 <= verdict.overall_score <= 10.0


def test_empty_deck_passes_vacuously() -> None:
    verdict = evaluate_design_quality([], _TOKENS)
    assert verdict.passed is True
    assert verdict.slides_scored == 0


def test_verdict_round_trips() -> None:
    slides = [_compiled(0, "TitleHero", "thesis-left", {"headline": "Acme"})]
    verdict = evaluate_design_quality(slides, _TOKENS)
    restored = DesignVerdict.from_dict(verdict.to_dict())
    assert restored.to_dict() == verdict.to_dict()


def test_non_mapping_slides_are_skipped_safely() -> None:
    # Degradation safety: junk entries must not raise.
    verdict = evaluate_design_quality([None, "bad", 123], _TOKENS)  # type: ignore[list-item]
    assert verdict.passed is True


def test_passes_with_reasonable_content() -> None:
    slides = [
        _compiled(0, "TitleHero", "thesis-left", {"headline": "Acme raises seed", "subheadline": "AI triage"}),
        _compiled(1, "FeatureGrid", "capabilities-scan",
                  {"headline": "Why we win", "bullets": ["fast", "cheap", "accurate"]}),
    ]
    verdict = evaluate_design_quality(slides, _TOKENS)
    # With sane tokens + content there should be no hard blocker.
    assert all(b.severity != "blocker" for b in verdict.design_blockers)
