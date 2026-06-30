"""V4 Export Validator — Issue #9 (export fidelity audit).

A deterministic pre-export check that produces a per-slide + deck-level
validation report so the UI can warn before a user downloads a broken deck. It
inspects the REAL slide payloads (the same dicts the PPTX/PDF builders consume)
— it does not fabricate success. Findings only reflect what is actually present.

Checks per slide:
  * missing_title         — no headline (every exported slide needs a title)
  * empty_slide           — no title AND no body/bullets/stats/visual/image
  * placeholder_text      — leftover $X / TBD / [placeholder] / Lorem
  * unresolvable_image    — image_url present but not http(s)/data:/uploads
  * unknown_layout        — layout not in the builder's supported set

Deck-level:
  * fonts_present         — design tokens carry heading/body fonts
  * branding_present      — a company icon / logo is set somewhere
  * blank_slides          — count of empty slides

The report is advisory (never raises); ``export_ok`` is False only when a
fidelity-breaking issue (missing title / empty slide / placeholder) exists.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

import structlog

logger = structlog.get_logger(__name__)

_PLACEHOLDER_RE = re.compile(
    r"(\$[XYZ]\b|\b[XYZ]%|\bTBD\b|\bN/?A\b|\[[^\]]*placeholder[^\]]*\]|\blorem ipsum\b|coming soon)",
    re.IGNORECASE,
)
_SUPPORTED_LAYOUTS = {
    "title", "title-only", "two-column", "image-left", "image-right", "image-full",
    "stat-hero", "chart-focus", "table", "comparison", "timeline", "diagram",
    "grid-3", "quote", "team", "team-grid", "bullets", "auto", "",
}
_BREAKING_CODES = {"missing_title", "empty_slide", "placeholder_text"}


@dataclass(frozen=True)
class ExportIssue:
    slide_index: int
    code: str
    severity: str   # error | warning
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"slide_index": self.slide_index, "code": self.code,
                "severity": self.severity, "message": self.message}


@dataclass(frozen=True)
class ExportValidationReport:
    export_ok: bool
    slides_checked: int
    fonts_present: bool
    branding_present: bool
    blank_slides: int
    issues: tuple[ExportIssue, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "export_ok": self.export_ok,
            "slides_checked": self.slides_checked,
            "fonts_present": self.fonts_present,
            "branding_present": self.branding_present,
            "blank_slides": self.blank_slides,
            "error_count": sum(1 for i in self.issues if i.severity == "error"),
            "warning_count": sum(1 for i in self.issues if i.severity == "warning"),
            "issues": [i.to_dict() for i in self.issues],
        }


def _g(slide: Any, key: str, default: Any = None) -> Any:
    return slide.get(key, default) if isinstance(slide, Mapping) else getattr(slide, key, default)


def _text_of(slide: Any) -> str:
    parts = [str(_g(slide, "headline", "") or ""), str(_g(slide, "subheadline", "") or ""),
             str(_g(slide, "body", "") or "")]
    for b in _g(slide, "bullets", None) or []:
        if isinstance(b, Mapping):
            parts.append(f"{b.get('label', '')} {b.get('detail', '')}")
        else:
            parts.append(str(b))
    return " ".join(parts)


def _has_content(slide: Any) -> bool:
    for f in ("headline", "subheadline", "body", "bullets", "stat_blocks",
              "chart", "table", "timeline", "comparison", "diagram", "quote",
              "image_url", "team_members"):
        v = _g(slide, f, None)
        if v not in (None, "", [], {}):
            return True
    return False


def _image_resolvable(url: Any) -> bool:
    if not url or not isinstance(url, str):
        return True  # no image is fine
    u = url.strip().lower()
    return u.startswith(("http://", "https://", "data:image/", "/uploads/", "uploads/"))


def validate_export(
    slides: Sequence[Any],
    *,
    design_tokens: Optional[Mapping[str, Any]] = None,
    company_icon_url: Optional[str] = None,
) -> ExportValidationReport:
    """Produce a pre-export fidelity report. Deterministic; never raises."""
    issues: list[ExportIssue] = []
    blank = 0
    branding = bool(company_icon_url)
    try:
        for position, slide in enumerate(slides):
            idx = int(_g(slide, "index", position) if _g(slide, "index", None) is not None else position)
            headline = str(_g(slide, "headline", "") or "").strip()
            has_content = _has_content(slide)

            if not has_content:
                blank += 1
                issues.append(ExportIssue(idx, "empty_slide", "error",
                                          "Slide has no content and would export blank."))
                continue
            if not headline:
                issues.append(ExportIssue(idx, "missing_title", "error",
                                          "Slide has no title — exported slides need a headline."))

            text = _text_of(slide)
            m = _PLACEHOLDER_RE.search(text)
            if m:
                issues.append(ExportIssue(idx, "placeholder_text", "error",
                                          f"Placeholder text would export verbatim: '{m.group(0)}'."))

            img = _g(slide, "image_url", None)
            if img and not _image_resolvable(img):
                issues.append(ExportIssue(idx, "unresolvable_image", "warning",
                                          "Image URL is not http(s)/data/uploads — it may not embed."))

            layout = str(_g(slide, "layout", "") or "").lower()
            if layout and layout not in _SUPPORTED_LAYOUTS:
                issues.append(ExportIssue(idx, "unknown_layout", "warning",
                                          f"Layout '{layout}' is not a known builder layout; falls back to default."))

            if _g(slide, "company_icon_url", None):
                branding = True

        fonts = design_tokens.get("fonts") if isinstance(design_tokens, Mapping) else None
        fonts_present = bool(isinstance(fonts, Mapping) and (fonts.get("heading") or fonts.get("body")))

        export_ok = not any(i.code in _BREAKING_CODES for i in issues)
        report = ExportValidationReport(
            export_ok=export_ok,
            slides_checked=len(slides),
            fonts_present=fonts_present,
            branding_present=branding,
            blank_slides=blank,
            issues=tuple(issues),
        )
        logger.info("export_validation_complete", export_ok=export_ok,
                    slides=len(slides), errors=sum(1 for i in issues if i.severity == "error"))
        return report
    except Exception as exc:  # pragma: no cover - degradation safety
        logger.error("export_validation_failed", error=str(exc)[:200])
        return ExportValidationReport(False, len(slides), False, False, 0, ())


__all__ = ["ExportIssue", "ExportValidationReport", "validate_export"]
