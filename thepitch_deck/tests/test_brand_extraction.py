"""Tests for the Brand Extraction Service (Phase 8, Task 20).

Covers Req 14.1–14.5:
  * theme-color meta → primary brand color
  * frequency-ranked hex colors when no theme-color, neutrals down-weighted
  * Google Font link → typography hint
  * og:image / favicon → logo url (absolutized)
  * empty/garbage HTML → default profile (no fabrication)
  * URL fetch failure → default profile (Req 14.5)
  * to_design_profile shape feeds resolve_design_tokens
"""

from __future__ import annotations

from app.services.v4.brand_extraction_service import (
    BrandProfile,
    default_profile,
    extract_from_html,
    extract_from_url,
)


def test_theme_color_becomes_primary() -> None:
    html = '<html><head><meta name="theme-color" content="#1A73E8"></head></html>'
    profile = extract_from_html(html, base_url="https://acme.com")
    assert profile.primary_color == "#1a73e8"
    assert profile.source == "url"
    assert profile.confidence > 0


def test_hex_frequency_ranking_skips_neutrals() -> None:
    html = """
    <style>
      .a { color: #ffffff; } .b { color: #ff5733; } .c { background: #ff5733; }
      .d { border: #2ecc71; }
    </style>
    """
    profile = extract_from_html(html, base_url="https://acme.com")
    # Most frequent non-neutral color wins; white is ignored.
    assert profile.primary_color == "#ff5733"
    assert "#ffffff" not in profile.palette


def test_google_font_detected() -> None:
    html = '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;700">'
    profile = extract_from_html(html, base_url="https://acme.com")
    assert profile.heading_font == "Inter"


def test_logo_from_og_image_absolutized() -> None:
    html = '<meta property="og:image" content="/static/logo.png">'
    profile = extract_from_html(html, base_url="https://acme.com/about")
    assert profile.logo_url == "https://acme.com/static/logo.png"


def test_empty_html_returns_default() -> None:
    assert extract_from_html("", base_url="").source == "default"
    assert extract_from_html("<html><body>no brand here</body></html>").source == "default"


def test_url_fetch_failure_degrades_to_default() -> None:
    def boom(_url: str) -> str:
        raise RuntimeError("network down")

    profile = extract_from_url("https://acme.com", fetcher=boom)
    assert profile.source == "default"
    assert profile.confidence == 0.0


def test_url_uses_injected_fetcher() -> None:
    html = '<meta name="theme-color" content="#7C3AED">'
    profile = extract_from_url("https://acme.com", fetcher=lambda _u: html)
    assert profile.primary_color == "#7c3aed"


def test_to_design_profile_shape() -> None:
    profile = BrandProfile(
        primary_color="#1a73e8", accent_color="#fbbc05",
        heading_font="Inter", source="url", confidence=0.7,
    )
    dp = profile.to_design_profile()
    assert dp["brand"]["primary_color"] == "#1a73e8"
    assert dp["brand"]["accent_color"] == "#fbbc05"
    assert dp["brand"]["font_heading"] == "Inter"
    assert dp["user_provided"] is True


def test_default_profile_does_not_fabricate() -> None:
    d = default_profile()
    assert d.primary_color is None and d.palette == []
    assert d.to_design_profile()["user_provided"] is False
