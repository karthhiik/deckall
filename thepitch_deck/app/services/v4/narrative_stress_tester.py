"""V4 Narrative Stress-Tester — Phase 3, Task 10.

A deterministic "cynical partner" pass over a compiled deck. It roleplays the
skeptical investor by interrogating the deck's *grounding*, not by asking an LLM
to invent objections (which would risk hallucinated weaknesses). Every weakness
it raises is traceable to either a Fact-Ledger entry's status or a concrete,
checkable structural signal.

Design posture (Req 8 / Property 8/9):
  * Deterministic + no fabrication. Weaknesses derive from the Fact Ledger
    (unverified facts) and structural checks (missing citations, TAM-without-
    traction, unsupported superlatives). No new claim is ever invented.
  * Non-mutating (Req 8.4). It reads slides; it never edits them.
  * Degradation-safe (Property 9). Any internal error yields an empty report
    rather than raising into the request path.

Weakness taxonomy (Req 8.2):
  * ``unsupported_claim`` — a hard fact the Fact Ledger marks ``unverified``.
  * ``missing_evidence``  — a critical-intent slide with content but no citation.
  * ``weak_logic``        — a checkable narrative gap (e.g. a large market-size
    claim with no traction proof anywhere in the deck; an unsupported superlative).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

import structlog

from app.services.v4.fact_ledger import FactLedger, STATUS_UNVERIFIED
from app.services.v4.provenance_guard import CRITICAL_INTENTS

logger = structlog.get_logger(__name__)

WEAKNESS_UNSUPPORTED_CLAIM = "unsupported_claim"
WEAKNESS_MISSING_EVIDENCE = "missing_evidence"
WEAKNESS_WEAK_LOGIC = "weak_logic"

_WEAKNESS_LIMIT = 40

# Superlative / absolute claims a skeptic always challenges when uncited.
_SUPERLATIVE_RE = re.compile(
    r"\b(only|first|best|fastest|cheapest|largest|leading|#1|number one|no\.?\s*1|"
    r"unique|revolutionary|unmatched|guaranteed)\b",
    re.IGNORECASE,
)

# fact_kind values that represent a market-size / TAM claim.
_MARKET_KINDS = frozenset({"market_size", "tam"})


@dataclass(frozen=True)
class SlideWeakness:
    slide_index: int
    weakness_type: str
    severity: str            # high | medium | low
    message: str
    fact_id: str = ""
    fact_status: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "slide_index": self.slide_index,
            "weakness_type": self.weakness_type,
            "severity": self.severity,
            "message": self.message,
            "fact_id": self.fact_id,
            "fact_status": self.fact_status,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SlideWeakness":
        return cls(
            slide_index=int(d.get("slide_index") or 0),
            weakness_type=str(d.get("weakness_type") or ""),
            severity=str(d.get("severity") or "medium"),
            message=str(d.get("message") or ""),
            fact_id=str(d.get("fact_id") or ""),
            fact_status=str(d.get("fact_status") or ""),
        )


@dataclass(frozen=True)
class StressTestReport:
    weaknesses: tuple[SlideWeakness, ...] = field(default_factory=tuple)
    slides_tested: int = 0

    @property
    def is_clean(self) -> bool:
        return len(self.weaknesses) == 0

    def by_type(self, weakness_type: str) -> list[SlideWeakness]:
        return [w for w in self.weaknesses if w.weakness_type == weakness_type]

    def to_dict(self) -> dict[str, Any]:
        return {
            "weaknesses": [w.to_dict() for w in self.weaknesses],
            "slides_tested": self.slides_tested,
            "weakness_count": len(self.weaknesses),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "StressTestReport":
        return cls(
            weaknesses=tuple(SlideWeakness.from_dict(w) for w in (d.get("weaknesses") or [])),
            slides_tested=int(d.get("slides_tested") or 0),
        )


def _intent_of(slide: Any) -> str:
    return str(getattr(slide, "intent", "") or "").lower().strip()


def _index_of(slide: Any, fallback: int) -> int:
    try:
        return int(getattr(slide, "index", fallback) if getattr(slide, "index", None) is not None else fallback)
    except (TypeError, ValueError):
        return fallback


def _slide_has_citation(slide: Any) -> bool:
    return bool(getattr(slide, "citations", None) or getattr(slide, "links", None))


def _slide_has_content(slide: Any) -> bool:
    for f in ("headline", "subheadline", "body", "bullets", "stat_blocks", "chart", "table"):
        v = getattr(slide, f, None)
        if v not in (None, "", [], {}):
            return True
    return False


def _slide_text(slide: Any) -> str:
    parts = [str(getattr(slide, "headline", "") or ""), str(getattr(slide, "subheadline", "") or "")]
    for b in getattr(slide, "bullets", None) or []:
        parts.append(str(b))
    return " ".join(parts)


def stress_test_deck(
    slides: list[Any],
    fact_ledger: Optional[FactLedger] = None,
    *,
    critical_intents: Optional[set[str]] = None,
) -> StressTestReport:
    """Run the deterministic skeptic pass. Never mutates slides (Req 8.4)."""
    critical = critical_intents if critical_intents is not None else CRITICAL_INTENTS
    weaknesses: list[SlideWeakness] = []
    try:
        # ── 1. Unsupported hard facts (from the Fact Ledger) ──
        if fact_ledger is not None:
            for entry in fact_ledger.unverified():
                weaknesses.append(SlideWeakness(
                    slide_index=entry.slide_index,
                    weakness_type=WEAKNESS_UNSUPPORTED_CLAIM,
                    severity="high",
                    message=(
                        f"A skeptic will challenge '{entry.claim_text}' — it has no "
                        f"citation and is not grounded in your evidence."
                    ),
                    fact_id=entry.fact_id,
                    fact_status=entry.status,
                ))

        # Determine whether the deck has ANY grounded traction proof — used by
        # the classic "big TAM, no traction" logic check.
        has_grounded_traction = _deck_has_grounded_traction(slides, fact_ledger)

        # ── 2/3. Per-slide structural checks ──
        for position, slide in enumerate(slides):
            idx = _index_of(slide, position)
            intent = _intent_of(slide)

            # missing_evidence: critical slide with content but no citation.
            if (
                intent in critical
                and _slide_has_content(slide)
                and not _slide_has_citation(slide)
                and not bool(getattr(slide, "requires_user_input", False))
            ):
                weaknesses.append(SlideWeakness(
                    slide_index=idx,
                    weakness_type=WEAKNESS_MISSING_EVIDENCE,
                    severity="medium",
                    message=(
                        f"The '{intent}' slide makes claims an investor will probe "
                        f"but cites no source. Add evidence or mark it for review."
                    ),
                ))

            # weak_logic: uncited superlative/absolute claim.
            text = _slide_text(slide)
            if text and not _slide_has_citation(slide):
                m = _SUPERLATIVE_RE.search(text)
                if m:
                    weaknesses.append(SlideWeakness(
                        slide_index=idx,
                        weakness_type=WEAKNESS_WEAK_LOGIC,
                        severity="low",
                        message=(
                            f"Absolute claim '{m.group(0)}' is unsupported — a partner "
                            f"will ask you to prove it."
                        ),
                    ))

            # weak_logic: large market-size claim with no traction anywhere.
            if intent in {"market", "financials"} and fact_ledger is not None and not has_grounded_traction:
                market_facts = [
                    e for e in fact_ledger.for_slide(idx)
                    if e.fact_kind in _MARKET_KINDS
                ]
                if market_facts:
                    weaknesses.append(SlideWeakness(
                        slide_index=idx,
                        weakness_type=WEAKNESS_WEAK_LOGIC,
                        severity="high",
                        message=(
                            "You claim a large market but show no grounded traction. "
                            "Expect: 'why should I believe you can capture it?'"
                        ),
                        fact_id=market_facts[0].fact_id,
                        fact_status=market_facts[0].status,
                    ))

        # De-duplicate (slide_index, type, fact_id) and cap.
        seen: set[tuple[int, str, str]] = set()
        deduped: list[SlideWeakness] = []
        for w in weaknesses:
            key = (w.slide_index, w.weakness_type, w.fact_id)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(w)
            if len(deduped) >= _WEAKNESS_LIMIT:
                break

        report = StressTestReport(weaknesses=tuple(deduped), slides_tested=len(slides))
        logger.info(
            "narrative_stress_test_complete",
            slides=len(slides),
            weaknesses=len(deduped),
            unsupported=len(report.by_type(WEAKNESS_UNSUPPORTED_CLAIM)),
            missing=len(report.by_type(WEAKNESS_MISSING_EVIDENCE)),
            weak_logic=len(report.by_type(WEAKNESS_WEAK_LOGIC)),
        )
        return report
    except Exception as exc:  # pragma: no cover - degradation safety
        logger.error("narrative_stress_test_failed", error=str(exc)[:200])
        return StressTestReport(weaknesses=(), slides_tested=len(slides))


def _deck_has_grounded_traction(slides: list[Any], fact_ledger: Optional[FactLedger]) -> bool:
    """True if any traction-style slide carries a verified/corroborated fact."""
    if fact_ledger is None:
        return False
    traction_indices = {
        _index_of(s, i) for i, s in enumerate(slides)
        if _intent_of(s) in {"traction", "milestones", "growth"}
    }
    for entry in fact_ledger.entries():
        if entry.slide_index in traction_indices and entry.is_verified:
            return True
    return False


__all__ = [
    "WEAKNESS_UNSUPPORTED_CLAIM",
    "WEAKNESS_MISSING_EVIDENCE",
    "WEAKNESS_WEAK_LOGIC",
    "SlideWeakness",
    "StressTestReport",
    "stress_test_deck",
]
