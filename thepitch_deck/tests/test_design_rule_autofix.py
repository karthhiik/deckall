"""Tests for the Design-Rule Auto-Fix engine (Issue #8)."""

from __future__ import annotations

from app.services.v4.design_rule_autofix import autofix_deck, autofix_slide


def test_trims_bullets_to_five() -> None:
    slide = {"index": 0, "headline": "Why we win",
             "bullets": ["one", "two", "three", "four", "five", "six", "seven"]}
    fixes = autofix_slide(slide)
    assert len(slide["bullets"]) == 5
    assert any(f.rule == "too_many_bullets" for f in fixes)


def test_dedupes_bullets() -> None:
    slide = {"index": 0, "headline": "X", "bullets": ["same", "same", "different"]}
    autofix_slide(slide)
    texts = [b for b in slide["bullets"]]
    assert texts.count("same") == 1


def test_strips_banned_language() -> None:
    slide = {"index": 0, "headline": "Our world-class synergy platform"}
    fixes = autofix_slide(slide)
    assert "world-class" not in slide["headline"].lower()
    assert "synergy" not in slide["headline"].lower()
    assert any(f.rule == "banned_language" for f in fixes)


def test_strips_placeholder() -> None:
    slide = {"index": 0, "headline": "TAM is $X", "body": "Revenue TBD next year"}
    autofix_slide(slide)
    assert "$X" not in slide["headline"]
    assert "TBD" not in slide["body"]


def test_never_blanks_a_field() -> None:
    # A field that is ONLY a banned phrase must not be emptied.
    slide = {"index": 0, "headline": "synergy"}
    autofix_slide(slide)
    assert slide["headline"]  # still has content (fix skipped to avoid blanking)


def test_idempotent() -> None:
    slide = {"index": 0, "headline": "World-class platform", "bullets": ["a", "a", "b", "c", "d", "e", "f"]}
    autofix_slide(slide)
    first = {"headline": slide["headline"], "bullets": list(slide["bullets"])}
    autofix_slide(slide)
    assert slide["headline"] == first["headline"]
    assert slide["bullets"] == first["bullets"]


def test_clean_slide_no_fixes() -> None:
    slide = {"index": 0, "headline": "Revenue grew 3x in two quarters", "bullets": ["fast", "cheap"]}
    fixes = autofix_slide(slide)
    assert fixes == []


def test_deck_reports_changed_count() -> None:
    slides = [
        {"index": 0, "headline": "World-class thing"},
        {"index": 1, "headline": "Clean headline here", "bullets": ["a", "b"]},
    ]
    result = autofix_deck(slides)
    assert result.slides_changed == 1
    assert result.fix_count if hasattr(result, "fix_count") else len(result.fixes) >= 1
