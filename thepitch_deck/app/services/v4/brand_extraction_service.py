"""V4 Brand Extraction Service — Phase 8, Task 20.

Extracts a brand profile from a company's website HTML (or a logo/brand URL),
feeding the existing `design_resolver` / `brand_dna_engine` token pipeline. It
reads only real, on-page brand signals — theme-color, frequency-ranked CSS
colors, Google Font links, and og:image/favicon logos — and NEVER fabricates a
brand. When nothing is found (or a fetch fails), it returns a neutral default
profile with no invented colors (Req 14.5, Property 8).

Deterministic + dependency-light (regex over the HTML, no headless browser). The
URL path takes an injectable ``fetcher`` so it is unit-testable offline and so
network access stays optional and degradation-safe.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Optional
from urllib.parse import urljoin

import structlog

logger = structlog.get_logger(__name__)

_HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_THEME_COLOR_RE = re.compile(
    r"<meta[^>]+name=[\"']theme-color[\"'][^>]*content=[\"'](#[0-9a-fA-F]{3,6})[\"']",
    re.IGNORECASE,
)
_THEME_COLOR_RE_ALT = re.compile(
    r"<meta[^>]+content=[\"'](#[0-9a-fA-F]{3,6})[\"'][^>]*name=[\"']theme-color[\"']",
    re.IGNORECASE,
)
_OG_IMAGE_RE = re.compile(
    r"<meta[^>]+property=[\"']og:image[\"'][^>]*content=[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)
_FAVICON_RE = re.compile(
    r"<link[^>]+rel=[\"'][^\"']*icon[^\"']*[\"'][^>]*href=[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)
_GFONT_RE = re.compile(
    r"fonts\.googleapis\.com/css2?\?[^\"']*family=([^:&\"']+)",
    re.IGNORECASE,
)


@dataclass
class BrandProfile:
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    accent_color: Optional[str] = None
    heading_font: Optional[str] = None
    body_font: Optional[str] = None
    logo_url: Optional[str] = None
    palette: list[str] = field(default_factory=list)
    source: str = "default"        # "url" | "default"
    confidence: float = 0.0

    def to_design_profile(self) -> dict:
        """Shape into the ``design_profile`` consumed by `resolve_design_tokens`."""
        brand: dict = {}
        if self.primary_color:
            brand["primary_color"] = self.primary_color
        if self.secondary_color:
            brand["secondary_color"] = self.secondary_color
        if self.accent_color:
            brand["accent_color"] = self.accent_color
        if self.heading_font:
            brand["font_heading"] = self.heading_font
        if self.body_font:
            brand["font_body"] = self.body_font
        return {
            "brand": brand,
            "logo_url": self.logo_url,
            "user_provided": self.source != "default",
            "brand_extraction": {
                "source": self.source,
                "confidence": self.confidence,
                "palette": list(self.palette),
            },
        }


def default_profile() -> BrandProfile:
    """A neutral profile with NO invented colors (no fabrication, Req 14.5)."""
    return BrandProfile(source="default", confidence=0.0)


def _normalize_hex(hex_str: str) -> str:
    h = hex_str.lower()
    if len(h) == 4:  # #rgb → #rrggbb
        h = "#" + "".join(c * 2 for c in h[1:])
    return h


def _is_neutral(hex_str: str) -> bool:
    """White/black/low-saturation grays are not brand colors."""
    h = _normalize_hex(hex_str).lstrip("#")
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return True
    mx, mn = max(r, g, b), min(r, g, b)
    if mx >= 245 and mn >= 245:  # near-white
        return True
    if mx <= 18:                  # near-black
        return True
    if (mx - mn) <= 16:           # gray (low saturation)
        return True
    return False


def _detect_font(html: str) -> Optional[str]:
    m = _GFONT_RE.search(html)
    if not m:
        return None
    family = m.group(1).split(":")[0].replace("+", " ").strip()
    return family or None


def _detect_logo(html: str, base_url: str) -> Optional[str]:
    m = _OG_IMAGE_RE.search(html) or _FAVICON_RE.search(html)
    if not m:
        return None
    raw = m.group(1).strip()
    if not raw:
        return None
    if base_url and not raw.lower().startswith(("http://", "https://", "data:")):
        # urljoin correctly resolves root-relative (/x), relative (x), and
        # protocol-relative (//host/x) paths against the page URL.
        return urljoin(base_url, raw)
    return raw


def extract_from_html(html: str, base_url: str = "") -> BrandProfile:
    """Parse on-page brand signals from raw HTML. Never raises; never fabricates."""
    try:
        if not html or not html.strip():
            return default_profile()

        primary: Optional[str] = None
        accent: Optional[str] = None
        confidence = 0.0

        # 1) theme-color meta is the strongest signal.
        tc = _THEME_COLOR_RE.search(html) or _THEME_COLOR_RE_ALT.search(html)
        if tc:
            primary = _normalize_hex(tc.group(1))
            confidence = max(confidence, 0.8)

        # 2) frequency-ranked non-neutral hex colors.
        counts: Counter[str] = Counter()
        for m in _HEX_RE.finditer(html):
            hx = _normalize_hex(m.group(0))
            if not _is_neutral(hx):
                counts[hx] += 1
        ranked = [hx for hx, _ in counts.most_common()]
        if primary is None and ranked:
            primary = ranked[0]
            confidence = max(confidence, 0.5)
        # Accent = next distinct non-primary color.
        for hx in ranked:
            if hx != primary:
                accent = hx
                break

        heading_font = _detect_font(html)
        if heading_font:
            confidence = max(confidence, confidence + 0.1, 0.4)
        logo_url = _detect_logo(html, base_url)
        if logo_url:
            confidence = max(confidence, confidence + 0.05)

        # Nothing brand-like found → honest default (no fabrication).
        if primary is None and heading_font is None and logo_url is None:
            return default_profile()

        palette = ([primary] if primary else []) + [c for c in ranked if c != primary][:4]
        return BrandProfile(
            primary_color=primary,
            accent_color=accent,
            heading_font=heading_font,
            logo_url=logo_url,
            palette=palette,
            source="url",
            confidence=round(min(confidence, 1.0), 2),
        )
    except Exception as exc:  # degradation safety
        logger.warning("brand_extract_html_failed", error=str(exc)[:200])
        return default_profile()


def extract_from_url(
    url: str,
    fetcher: Optional[Callable[[str], str]] = None,
) -> BrandProfile:
    """Fetch a brand/website URL and extract its profile.

    ``fetcher`` is injectable (defaults to a guarded https fetch) so the path is
    unit-testable offline and network access stays optional. Any fetch error →
    default profile (Req 14.5).
    """
    try:
        fetch = fetcher or _default_fetcher
        html = fetch(url)
    except Exception as exc:
        logger.info("brand_extract_url_fetch_failed", error=str(exc)[:160])
        return default_profile()
    if not isinstance(html, str):
        return default_profile()
    return extract_from_html(html, base_url=url)


def _default_fetcher(url: str) -> str:
    """Guarded https-only fetch (best-effort). Raises on any problem so the
    caller degrades to the default profile."""
    if not url.lower().startswith("https://"):
        raise ValueError("https_only")
    import httpx

    with httpx.Client(timeout=8.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        ctype = (resp.headers.get("content-type") or "").lower()
        if "html" not in ctype and "text" not in ctype:
            raise ValueError("not_html")
        return resp.text[: 2 * 1024 * 1024]  # cap parsed HTML at 2 MB


__all__ = [
    "BrandProfile",
    "default_profile",
    "extract_from_html",
    "extract_from_url",
]
