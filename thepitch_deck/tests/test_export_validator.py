"""Tests for the Export Validator (Issue #9 — export fidelity audit)."""

from __future__ import annotations

from app.services.v4.export_validator import validate_export
from app.services.v4.parallel_writer import GeneratedSlide


def _good_deck():
    return [
        GeneratedSlide(index=0, intent="title", headline="Acme automates ops", body="We save 12h/wk"),
        GeneratedSlide(index=1, intent="market", headline="Market hits $40B by 2027",
                       stat_blocks=[{"value": "$40B", "label": "TAM"}]),
    ]


_TOKENS = {"fonts": {"heading": "Inter", "body": "Inter"}}


def test_clean_deck_is_export_ok() -> None:
    report = validate_export(_good_deck(), design_tokens=_TOKENS, company_icon_url="https://x/logo.png")
    assert report.export_ok is True
    assert report.fonts_present is True
    assert report.branding_present is True
    assert report.blank_slides == 0


def test_empty_slide_blocks_export() -> None:
    deck = [GeneratedSlide(index=0, intent="title", headline="")]
    report = validate_export(deck)
    assert report.export_ok is False
    assert any(i.code == "empty_slide" for i in report.issues)


def test_missing_title_flagged() -> None:
    deck = [GeneratedSlide(index=0, intent="market", headline="", body="some content here")]
    report = validate_export(deck)
    assert any(i.code == "missing_title" for i in report.issues)
    assert report.export_ok is False


def test_placeholder_text_blocks_export() -> None:
    deck = [GeneratedSlide(index=0, intent="market", headline="TAM is $X by TBD")]
    report = validate_export(deck)
    assert any(i.code == "placeholder_text" for i in report.issues)
    assert report.export_ok is False


def test_unresolvable_image_is_warning_not_block() -> None:
    deck = [GeneratedSlide(index=0, intent="title", headline="Acme", image_url="ftp://bad/x.png")]
    deck[0].image_url = "ftp://bad/x.png"
    report = validate_export(deck)
    assert any(i.code == "unresolvable_image" and i.severity == "warning" for i in report.issues)
    # A bad image is a warning, not a hard block.
    assert report.export_ok is True


def test_fonts_absent_reported() -> None:
    report = validate_export(_good_deck())
    assert report.fonts_present is False


def test_report_round_trips() -> None:
    report = validate_export(_good_deck(), design_tokens=_TOKENS)
    d = report.to_dict()
    assert "issues" in d and "export_ok" in d
