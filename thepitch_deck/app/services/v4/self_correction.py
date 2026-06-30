"""
Self-Correction Loop — closes the quality loop so decks converge to 10/10.
═══════════════════════════════════════════════════════════════════════════════

The deck_grader MEASURES quality. This module ACTS on it: it finds the weakest
slides, regenerates them with the grader's own fixes as targeted instructions,
re-grades the result, and keeps the rewrite ONLY if it scored higher. A slide
can never get worse than it started — the loop is monotonic by construction.

Design principles:
  • Targeted, not wholesale. Only slides below threshold are touched, worst
    first, capped so latency/cost stay bounded.
  • Monotonic. Re-grade after each rewrite; keep the better of {old, new}.
  • Deterministic selection. Same grades → same slides chosen.
  • Decoupled from the LLM. It depends only on an injected `regenerate_slide`
    callable, so it is unit-testable offline with a fake regenerator.

This integrates with content_pipeline's existing `_regen_slide(index, instruction)`
closure (the same one HalfGenerationRecovery uses), so it reuses the writer
machinery rather than duplicating it.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional

import structlog

from app.services.v4.deck_grader import grade_slide, SlideGrade

logger = structlog.get_logger(__name__)

# A regenerator takes (slide_index, instruction) and returns a new slide or None.
RegenerateSlide = Callable[[int, Optional[str]], Awaitable[Any]]

DEFAULT_THRESHOLD = 78      # slides scoring below this are candidates
DEFAULT_MAX_SLIDES = 6      # cap regenerations per deck (latency/cost guard)
DEFAULT_MIN_GAIN = 3        # require at least this many points to accept a rewrite
_REGEN_TIMEOUT_S = 45.0


@dataclass
class SlideCorrection:
    index: int
    intent: str
    before: int
    after: int
    accepted: bool
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index, "intent": self.intent,
            "before": self.before, "after": self.after,
            "accepted": self.accepted, "reason": self.reason,
        }


@dataclass
class SelfCorrectionReport:
    attempted: int = 0
    accepted: int = 0
    avg_before: float = 0.0
    avg_after: float = 0.0
    threshold: int = DEFAULT_THRESHOLD
    corrections: list[SlideCorrection] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "attempted": self.attempted,
            "accepted": self.accepted,
            "avg_slide_before": round(self.avg_before, 1),
            "avg_slide_after": round(self.avg_after, 1),
            "threshold": self.threshold,
            "corrections": [c.to_dict() for c in self.corrections],
        }


def _slide_index(slide: Any, fallback: int) -> int:
    idx = getattr(slide, "index", None)
    if isinstance(idx, int):
        return idx
    if isinstance(slide, dict) and isinstance(slide.get("index"), int):
        return slide["index"]
    return fallback


async def self_correct_deck(
    slides: list[Any],
    regenerate_slide: RegenerateSlide,
    *,
    threshold: int = DEFAULT_THRESHOLD,
    max_slides: int = DEFAULT_MAX_SLIDES,
    min_gain: int = DEFAULT_MIN_GAIN,
    emit: Optional[Callable[[str, dict], Awaitable[None]]] = None,
) -> tuple[list[Any], SelfCorrectionReport]:
    """Regenerate the weakest slides with grader-driven feedback, keeping only
    improvements. Returns (possibly-updated slides, report).

    `slides` is mutated in place AND returned. `regenerate_slide` must accept
    (index, instruction) and return a new slide object (GeneratedSlide-like) or
    None. Any failure for one slide is isolated — it never breaks the deck.
    """
    if not slides:
        return slides, SelfCorrectionReport(threshold=threshold)

    # Grade every slide once.
    grades: list[SlideGrade] = [
        grade_slide(s, index=_slide_index(s, i)) for i, s in enumerate(slides)
    ]
    before_scores = [g.score for g in grades]
    avg_before = sum(before_scores) / len(before_scores)

    # Candidates: below threshold, with actionable fixes, worst first, capped.
    candidates = sorted(
        [g for g in grades if g.score < threshold and g.fixes],
        key=lambda g: g.score,
    )[:max_slides]

    report = SelfCorrectionReport(
        attempted=len(candidates), threshold=threshold, avg_before=avg_before,
    )

    # Map slide index → position in the list for in-place replacement.
    pos_by_index = {_slide_index(s, i): i for i, s in enumerate(slides)}
    final_scores = dict(zip([_slide_index(s, i) for i, s in enumerate(slides)], before_scores))

    for g in candidates:
        instruction = g.instruction()
        if not instruction:
            continue
        if emit:
            try:
                await emit("self_correct_slide", {"index": g.index, "before": g.score})
            except Exception:
                pass
        try:
            new_slide = await asyncio.wait_for(
                regenerate_slide(g.index, instruction), timeout=_REGEN_TIMEOUT_S
            )
        except Exception as exc:
            logger.warning("self_correct_regen_failed", index=g.index, error=str(exc)[:160])
            report.corrections.append(
                SlideCorrection(g.index, g.intent, g.score, g.score, False, "regen error")
            )
            continue

        if new_slide is None:
            report.corrections.append(
                SlideCorrection(g.index, g.intent, g.score, g.score, False, "no slide returned")
            )
            continue

        new_grade = grade_slide(new_slide, index=g.index)
        if new_grade.score >= g.score + min_gain:
            pos = pos_by_index.get(g.index)
            if pos is not None:
                slides[pos] = new_slide
            final_scores[g.index] = new_grade.score
            report.accepted += 1
            report.corrections.append(
                SlideCorrection(g.index, g.intent, g.score, new_grade.score, True, "improved")
            )
            logger.info("self_correct_accepted", index=g.index,
                        before=g.score, after=new_grade.score)
        else:
            report.corrections.append(
                SlideCorrection(g.index, g.intent, g.score, new_grade.score, False,
                                "no meaningful gain")
            )

    report.avg_after = sum(final_scores.values()) / len(final_scores)
    logger.info("self_correct_complete", attempted=report.attempted,
                accepted=report.accepted,
                avg_before=round(report.avg_before, 1),
                avg_after=round(report.avg_after, 1))
    return slides, report


__all__ = ["self_correct_deck", "SelfCorrectionReport", "SlideCorrection", "RegenerateSlide"]
