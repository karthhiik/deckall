from __future__ import annotations

from app.services.v4.pdf_export import V4PDFBuilder


def test_pdf_html_generation_escapes_title_and_slide_text() -> None:
    html = V4PDFBuilder()._generate_html(
        [
            {
                "headline": "Identity & edge security",
                "body": "Offline verification <without> central sessions.",
                "bullets": ["DID rotation", "Hardware-rooted credentials"],
            }
        ],
        {
            "palette": {
                "background": "#0B1020",
                "text_primary": "#F8FAFC",
                "text_secondary": "#CBD5E1",
                "accent": "#38BDF8",
            },
            "fonts": {"body": "Inter"},
        },
        {"title": "Barise Edge <Investor Deck>"},
    )

    assert "Barise Edge &lt;Investor Deck&gt;" in html
    assert "Identity &amp; edge security" in html
    assert "Offline verification &lt;without&gt; central sessions." in html


def test_pdf_html_generation_rewrites_local_image_urls_to_absolute(monkeypatch) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "")
    monkeypatch.setattr(settings, "API_HOST", "0.0.0.0")
    monkeypatch.setattr(settings, "API_PORT", 8003)

    html = V4PDFBuilder()._generate_html(
        [
            {
                "headline": "Partner review",
                "image_url": "/api/presentation/api/v4/images/project-1/slide-0.png",
            }
        ],
        {"palette": {}, "fonts": {}},
        {"title": "Deck"},
    )

    assert '<base href="http://127.0.0.1:8003/">' in html
    assert 'src="/api/presentation/api/v4/images' not in html
    assert 'src="http://127.0.0.1:8003/api/presentation/api/v4/images/project-1/slide-0.png"' in html
