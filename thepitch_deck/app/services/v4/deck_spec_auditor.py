"""V4 Deck Specification Auditor — TASK-2 (McKinsey pitch-deck QA).

Audits an ALREADY-GENERATED deck against the institutional pitch-deck
specification (the McKinsey/VC checklist the founder supplied). It does NOT
generate or rewrite content — it verifies compliance and reports failures, so
the deck either meets investor-grade standards or the gaps are explicit.

Deterministic + grounded (no LLM, no fabrication). Composes existing enforcers:
  * `parallel_writer.banned_word_scan` for banned marketing language,
  * the essential-slides checklist (critical/important) mapped to our intents,
  * headline-assertion heuristics (complete sentence, quantified, not a topic),
  * one-message / bullet-count and evidence checks per slide.

Output mirrors the auditor prompt: per-slide PASS/FAIL + issues, missing
critical/important slides, weak slides, and category scores (0–10).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

import structlog

from app.services.v4.parallel_writer import banned_word_scan

logger = structlog.get_logger(__name__)

# Essential slides → the intents that satisfy them. Critical slides are
# fundraising-blocking if missing; important slides are strong recommendations.
_CRITICAL_SLIDES: dict[str, tuple[str, ...]] = {
    "problem": ("problem",),
    "solution": ("solution",),
    "market": ("market", "market_size"),
    "product": ("product", "solution", "how_it_works"),
    "business_model": ("business_model", "revenue_model"),
    "traction": ("traction", "milestones", "growth"),
    "team": ("team",),
    "ask": ("ask", "use_of_funds", "funding"),
}
_IMPORTANT_SLIDES: dict[str, tuple[str, ...]] = {
    "why_now": ("why_now", "timing"),
    "go_to_market": ("go_to_market", "gtm", "distribution"),
    "competition": ("competition", "competitive_landscape"),
    "unit_economics": ("unit_economics", "financials"),
    "roadmap": ("roadmap", "product_roadmap"),
}

# A headline that is a bare topic label (no assertion) — major weakness.
_TOPIC_LABELS = {
    "problem", "solution", "market", "market size", "market opportunity",
    "product", "business model", "revenue model", "traction", "team",
    "our team", "competition", "competitive landscape", "go-to-market",
    "go to market", "ask", "use of funds", "why now", "roadmap", "vision",
    "unit economics", "financials", "overview", "agenda", "introduction",
}

_NUMERIC_RE = re.compile(r"\d")
# Light verb signal: a complete-sentence headline usually contains a verb.
_VERB_HINT_RE = re.compile(
    r"\b(is|are|was|were|has|have|will|drives?|grows?|grew|proves?|reduces?|"
    r"cuts?|saves?|builds?|wins?|raises?|reaches?|hit|hits|delivers?|powers?|"
    r"enables?|generates?|captures?|scales?|makes?|costs?|leads?|owns?|beats?|"
    r"turns?|replaces?|automates?|unlocks?|doubled?|tripled?)\b",
    re.IGNORECASE,
)

_DATA_INTENTS = {"market", "market_size", "traction", "financials", "unit_economics", "business_model"}


@dataclass(frozen=True)
class SlideAuditIssue:
    code: str
    severity: str   # critical | major | minor
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "severity": self.severity, "message": self.message}


@dataclass(frozen=True)
class SlideAuditResult:
    slide_index: int
    intent: str
    headline: str
    passed: bool
    issues: tuple[SlideAuditIssue, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slide_index": self.slide_index,
            "intent": self.intent,
            "headline": self.headline,
            "passed": self.passed,
            "issues": [i.to_dict() for i in self.issues],
        }


@dataclass(frozen=True)
class DeckAuditReport:
    ready_for_investors: bool
    overall_score: float
    scores: dict[str, float]
    missing_critical: tuple[str, ...]
    missing_important: tuple[str, ...]
    weak_slides: tuple[int, ...]
    slide_results: tuple[SlideAuditResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ready_for_investors": self.ready_for_investors,
            "overall_score": self.overall_score,
            "scores": dict(self.scores),
            "missing_critical": list(self.missing_critical),
            "missing_important": list(self.missing_important),
            "weak_slides": list(self.weak_slides),
            "slide_results": [s.to_dict() for s in self.slide_results],
            "critical_issue_count": sum(
                1 for s in self.slide_results for i in s.issues if i.severity == "critical"
            ),
            "major_issue_count": sum(
                1 for s in self.slide_results for i in s.issues if i.severity == "major"
            ),
        }


def _g(slide: Any, field_name: str, default: Any = None) -> Any:
    if isinstance(slide, Mapping):
        return slide.get(field_name, default)
    return getattr(slide, field_name, default)


def _intent(slide: Any) -> str:
    return str(_g(slide, "intent", "") or "").lower().strip()


# Maps the writer/skeleton's verbose intents (e.g. "highlight_the_problem",
# "present_acme's_solution", "demonstrate_traction") to the canonical vocabulary
# the critical-slide checklist uses. Ordered: most specific / title-ish first so
# "introduce_the_opportunity" resolves to title, not market.
_CANON_INTENT_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("title", ("introduc", "cover", "hook", "opening", "welcome", "agenda", "title")),
    ("closing", ("thank", "closing", "cta", "contact", "lets_build", "let's_build")),
    ("problem", ("problem", "pain", "challenge", "broken", "friction", "gap")),
    ("solution", ("solution", "solve", "how_it_works", "how_we", "approach")),
    ("product", ("product", "feature", "capabilit")),
    ("business_model", ("business_model", "revenue_model", "monetiz", "pricing")),
    ("market", ("market", "tam", "sam", "som", "opportunity", "industry")),
    ("traction", ("traction", "growth", "momentum", "milestone", "demonstrate", "adoption", "retention")),
    ("competition", ("competition", "competitor", "competitive", "landscape", "why_we_win", "moat", "differentiat")),
    ("team", ("team", "founder", "leadership", "advisor")),
    ("ask", ("ask", "raise", "raising", "use_of_funds", "funding", "invest", "series_")),
    ("why_now", ("why_now", "timing")),
    ("roadmap", ("roadmap", "timeline", "future", "next_steps", "vision")),
    ("financials", ("financ", "projection", "forecast")),
    ("unit_economics", ("unit_economics",)),
    ("go_to_market", ("go_to_market", "gtm", "distribution")),
)


def _canonical_intent(raw: str) -> str:
    """Normalize a verbose/descriptive intent to the canonical vocabulary."""
    r = str(raw or "").lower().strip().replace("-", "_").replace(" ", "_").replace("'", "")
    if not r:
        return ""
    for canon, keywords in _CANON_INTENT_RULES:
        for kw in keywords:
            if kw in r:
                return canon
    return r


def _headline(slide: Any) -> str:
    return str(_g(slide, "headline", "") or "").strip()


def _bullets(slide: Any) -> list[Any]:
    b = _g(slide, "bullets", None) or []
    return list(b) if isinstance(b, (list, tuple)) else []


def _has_evidence(slide: Any) -> bool:
    if _g(slide, "citations", None):
        return True
    stats = _g(slide, "stat_blocks", None) or []
    if isinstance(stats, (list, tuple)) and any(
        isinstance(s, Mapping) and str(s.get("value") or "").strip() for s in stats
    ):
        return True
    for vis in ("chart", "table", "timeline", "comparison"):
        if _g(slide, vis, None):
            return True
    return False


def _slide_text(slide: Any) -> str:
    parts = [_headline(slide), str(_g(slide, "subheadline", "") or ""), str(_g(slide, "body", "") or "")]
    for b in _bullets(slide):
        if isinstance(b, Mapping):
            parts.append(f"{b.get('label', '')} {b.get('detail', '')}")
        else:
            parts.append(str(b))
    return " ".join(parts)


def _audit_headline(headline: str) -> list[SlideAuditIssue]:
    issues: list[SlideAuditIssue] = []
    if not headline:
        issues.append(SlideAuditIssue("headline_missing", "critical", "Slide has no headline."))
        return issues
    norm = headline.lower().strip().rstrip(".")
    if norm in _TOPIC_LABELS:
        issues.append(SlideAuditIssue(
            "headline_topic_label", "major",
            f"Headline '{headline}' is a topic label, not an assertion. Make it a complete claim.",
        ))
    elif not _VERB_HINT_RE.search(headline):
        issues.append(SlideAuditIssue(
            "headline_not_assertion", "minor",
            f"Headline '{headline}' may not be a complete-sentence assertion (no clear verb).",
        ))
    word_count = len(headline.split())
    if word_count > 16:
        issues.append(SlideAuditIssue(
            "headline_too_long", "minor",
            f"Headline is {word_count} words — tighten to two lines or fewer.",
        ))
    return issues


def audit_slide(slide: Any) -> SlideAuditResult:
    intent = _intent(slide)
    headline = _headline(slide)
    issues: list[SlideAuditIssue] = list(_audit_headline(headline))

    # One message: bullet count <= 5.
    bullets = _bullets(slide)
    if len(bullets) > 5:
        issues.append(SlideAuditIssue(
            "too_many_bullets", "major",
            f"{len(bullets)} bullets — investor slides carry one message in <= 5 bullets.",
        ))

    # Banned marketing language.
    banned = banned_word_scan(_slide_text(slide))
    if banned:
        issues.append(SlideAuditIssue(
            "banned_language", "major",
            f"Banned/filler language: {', '.join(sorted(set(banned))[:6])}.",
        ))

    # Evidence on data-heavy slides.
    if intent in _DATA_INTENTS and not _has_evidence(slide):
        issues.append(SlideAuditIssue(
            "missing_evidence", "major",
            f"'{intent}' slide makes claims with no citation, stat, or chart to back them.",
        ))

    passed = not any(i.severity in {"critical", "major"} for i in issues)
    return SlideAuditResult(
        slide_index=int(_g(slide, "index", 0) or 0),
        intent=intent,
        headline=headline,
        passed=passed,
        issues=tuple(issues),
    )


def _present_intents(slides: Sequence[Any]) -> set[str]:
    # Include both the raw and the canonicalized intent so the critical-slide
    # checklist matches verbose writer intents (highlight_the_problem → problem).
    present: set[str] = set()
    for s in slides:
        raw = _intent(s)
        if raw:
            present.add(raw)
            present.add(_canonical_intent(raw))
    return present


def _missing(checklist: dict[str, tuple[str, ...]], present: set[str]) -> tuple[str, ...]:
    missing: list[str] = []
    for slide_name, intents in checklist.items():
        if not any(i in present for i in intents):
            missing.append(slide_name)
    return tuple(missing)


def audit_deck(slides: Sequence[Any]) -> DeckAuditReport:
    """Audit a generated deck against the institutional pitch-deck spec."""
    try:
        slide_results = [audit_slide(s) for s in slides]
        present = _present_intents(slides)
        missing_critical = _missing(_CRITICAL_SLIDES, present)
        missing_important = _missing(_IMPORTANT_SLIDES, present)
        weak = tuple(r.slide_index for r in slide_results if not r.passed)

        n = max(len(slide_results), 1)
        passed_n = sum(1 for r in slide_results if r.passed)
        # Category scores (0-10), deterministic.
        structure = max(0.0, 10.0 - 2.0 * len(missing_critical) - 0.75 * len(missing_important))
        headlines = round(10.0 * (1 - sum(
            1 for r in slide_results for i in r.issues
            if i.code.startswith("headline")
        ) / max(2 * n, 1)), 1)
        content = round(10.0 * passed_n / n, 1)
        evidence = round(10.0 * (1 - sum(
            1 for r in slide_results for i in r.issues if i.code == "missing_evidence"
        ) / n), 1)
        scores = {
            "structure": round(max(0.0, min(10.0, structure)), 1),
            "headlines": max(0.0, min(10.0, headlines)),
            "content": max(0.0, min(10.0, content)),
            "evidence": max(0.0, min(10.0, evidence)),
        }
        overall = round(sum(scores.values()) / len(scores), 2)

        ready = (
            not missing_critical
            and not any(
                i.severity == "critical" for r in slide_results for i in r.issues
            )
            and overall >= 8.0
        )
        report = DeckAuditReport(
            ready_for_investors=ready,
            overall_score=overall,
            scores=scores,
            missing_critical=missing_critical,
            missing_important=missing_important,
            weak_slides=weak,
            slide_results=tuple(slide_results),
        )
        logger.info(
            "deck_spec_audit_complete",
            ready=ready, overall=overall,
            missing_critical=list(missing_critical), weak=len(weak),
        )
        return report
    except Exception as exc:  # pragma: no cover - degradation safety
        logger.error("deck_spec_audit_failed", error=str(exc)[:200])
        return DeckAuditReport(
            ready_for_investors=False, overall_score=0.0,
            scores={}, missing_critical=(), missing_important=(),
            weak_slides=(), slide_results=(),
        )


__all__ = [
    "SlideAuditIssue",
    "SlideAuditResult",
    "DeckAuditReport",
    "audit_slide",
    "audit_deck",
]
