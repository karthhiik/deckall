"""V4 Pre-Mortem Generator — Phase 3, Task 11.

Turns the deck + Fact Ledger + Narrative Stress-Test into a ranked list of the
toughest questions an investor will ask, each with a *grounded* suggested answer
or an explicit ``needs_founder_input`` flag. It never fabricates an answer: if
the deck has no evidence for a question, the answer is "provide X", not an
invented metric (Req 9.1–9.5, Property 8).

Sources of questions (ranked):
  1. Stress-test weaknesses (highest priority — these are concrete gaps).
  2. A standard investor question bank, mapped to the slide intents present.

Output:
  * up to 20 ranked questions
  * each: rank, text, suggested_answer, answer_source, slide_index, needs_founder_input
  * ``insufficient_research`` meta-flag when zero questions are produced (Req 9.5).

Deterministic + degradation-safe: no LLM call; any error yields an empty,
insufficient-research report rather than raising.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import structlog

from app.services.v4.fact_ledger import FactLedger
from app.services.v4.narrative_stress_tester import (
    StressTestReport,
    WEAKNESS_MISSING_EVIDENCE,
    WEAKNESS_UNSUPPORTED_CLAIM,
    WEAKNESS_WEAK_LOGIC,
)

logger = structlog.get_logger(__name__)

_MAX_QUESTIONS = 20

ANSWER_SOURCE_FACT = "fact_ledger"
ANSWER_SOURCE_STRESS = "stress_test"
ANSWER_SOURCE_FOUNDER = "founder_input"

# Standard tough investor questions, keyed by slide intent. Deliberately
# generic + checkable — the suggested answer is grounded per-deck below.
_QUESTION_BANK: dict[str, str] = {
    "market": "How did you size this market bottom-up, and why is your share assumption credible?",
    "traction": "What is actually driving your growth, and is it durable or one-off?",
    "competition": "What stops a well-funded incumbent from copying you in 12 months?",
    "team": "Why is this specific team uniquely able to win this market?",
    "financials": "What are your unit economics — CAC, LTV, and payback period?",
    "ask": "How many months of runway does this round buy, and to which milestones?",
    "business_model": "What is your path to durable gross margins at scale?",
    "problem": "Who feels this pain most acutely, and how are they solving it today?",
    "solution": "Why is your approach a 10x improvement rather than incremental?",
    "product": "What is defensible about the product beyond the current feature set?",
    "vision": "What has to be true about the world for this vision to pay off?",
}

# Severity → rank weight (lower = asked earlier).
_SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class PreMortemQuestion:
    rank: int
    text: str
    suggested_answer: str
    answer_source: str
    slide_index: Optional[int]
    needs_founder_input: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "text": self.text,
            "suggested_answer": self.suggested_answer,
            "answer_source": self.answer_source,
            "slide_index": self.slide_index,
            "needs_founder_input": self.needs_founder_input,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PreMortemQuestion":
        return cls(
            rank=int(d.get("rank") or 0),
            text=str(d.get("text") or ""),
            suggested_answer=str(d.get("suggested_answer") or ""),
            answer_source=str(d.get("answer_source") or ANSWER_SOURCE_FOUNDER),
            slide_index=d.get("slide_index"),
            needs_founder_input=bool(d.get("needs_founder_input", False)),
        )


@dataclass(frozen=True)
class PreMortemReport:
    questions: tuple[PreMortemQuestion, ...] = field(default_factory=tuple)
    insufficient_research: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "questions": [q.to_dict() for q in self.questions],
            "insufficient_research": self.insufficient_research,
            "question_count": len(self.questions),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PreMortemReport":
        return cls(
            questions=tuple(PreMortemQuestion.from_dict(q) for q in (d.get("questions") or [])),
            insufficient_research=bool(d.get("insufficient_research", False)),
        )


def _intent_of(slide: Any) -> str:
    return str(getattr(slide, "intent", "") or "").lower().strip()


def _index_of(slide: Any, fallback: int) -> int:
    try:
        return int(getattr(slide, "index", fallback) if getattr(slide, "index", None) is not None else fallback)
    except (TypeError, ValueError):
        return fallback


def generate_pre_mortem(
    slides: list[Any],
    fact_ledger: Optional[FactLedger],
    stress_report: Optional[StressTestReport],
) -> PreMortemReport:
    """Produce a ranked pre-mortem Q&A document. Deterministic, never raises."""
    try:
        # ── (rank_weight, secondary, question) tuples for stable sort ──
        scored: list[tuple[int, int, PreMortemQuestion]] = []
        secondary = 0

        # 1) Weakness-derived questions (concrete, highest priority).
        if stress_report is not None:
            for w in stress_report.weaknesses:
                text, answer = _question_for_weakness(w)
                scored.append((
                    _SEVERITY_RANK.get(w.severity, 1),
                    secondary,
                    PreMortemQuestion(
                        rank=0,  # assigned after sort
                        text=text,
                        suggested_answer=answer,
                        answer_source=ANSWER_SOURCE_STRESS,
                        slide_index=w.slide_index,
                        needs_founder_input=(w.weakness_type != WEAKNESS_WEAK_LOGIC),
                    ),
                ))
                secondary += 1

        # 2) Intent-bank questions for intents present in the deck.
        seen_intents: set[str] = set()
        for position, slide in enumerate(slides):
            intent = _intent_of(slide)
            if intent in seen_intents or intent not in _QUESTION_BANK:
                continue
            seen_intents.add(intent)
            idx = _index_of(slide, position)
            answer, source, needs_input = _grounded_answer_for_intent(intent, idx, fact_ledger)
            scored.append((
                3,  # after all weakness-derived questions
                secondary,
                PreMortemQuestion(
                    rank=0,
                    text=_QUESTION_BANK[intent],
                    suggested_answer=answer,
                    answer_source=source,
                    slide_index=idx,
                    needs_founder_input=needs_input,
                ),
            ))
            secondary += 1

        scored.sort(key=lambda t: (t[0], t[1]))
        questions: list[PreMortemQuestion] = []
        for rank, (_, _, q) in enumerate(scored[:_MAX_QUESTIONS], start=1):
            questions.append(PreMortemQuestion(
                rank=rank,
                text=q.text,
                suggested_answer=q.suggested_answer,
                answer_source=q.answer_source,
                slide_index=q.slide_index,
                needs_founder_input=q.needs_founder_input,
            ))

        report = PreMortemReport(
            questions=tuple(questions),
            insufficient_research=(len(questions) == 0),
        )
        logger.info(
            "pre_mortem_generated",
            questions=len(questions),
            insufficient=report.insufficient_research,
        )
        return report
    except Exception as exc:  # pragma: no cover - degradation safety
        logger.error("pre_mortem_failed", error=str(exc)[:200])
        return PreMortemReport(questions=(), insufficient_research=True)


def _question_for_weakness(w: Any) -> tuple[str, str]:
    """Map a stress-test weakness to a (question, grounded suggested answer)."""
    if w.weakness_type == WEAKNESS_UNSUPPORTED_CLAIM:
        return (
            f"Can you substantiate the claim flagged on slide {w.slide_index + 1}?",
            "Add a citation/source for this number, or remove it. Do not present "
            "an unsourced figure to investors.",
        )
    if w.weakness_type == WEAKNESS_MISSING_EVIDENCE:
        return (
            f"What evidence backs the claims on slide {w.slide_index + 1}?",
            "Attach at least one credible source, or mark the slide for founder "
            "input so it isn't presented as verified.",
        )
    # weak_logic
    return (
        f"How do you defend the reasoning on slide {w.slide_index + 1}?",
        w.message,
    )


def _grounded_answer_for_intent(
    intent: str,
    slide_index: int,
    fact_ledger: Optional[FactLedger],
) -> tuple[str, str, bool]:
    """Return (suggested_answer, answer_source, needs_founder_input).

    Grounded only: if the slide carries a verified/corroborated fact, point the
    founder at it. Otherwise flag needs_founder_input — never invent a metric.
    """
    if fact_ledger is not None:
        verified = [e for e in fact_ledger.for_slide(slide_index) if e.is_verified]
        if verified:
            claim = verified[0].claim_text or verified[0].normalized_value
            return (
                f"Lead with your grounded proof: '{claim}'. Reinforce it with the "
                f"cited source already in your deck.",
                ANSWER_SOURCE_FACT,
                False,
            )
    return (
        "No grounded evidence for this in your current deck — prepare a concrete, "
        "sourced answer before the meeting.",
        ANSWER_SOURCE_FOUNDER,
        True,
    )


__all__ = [
    "PreMortemQuestion",
    "PreMortemReport",
    "generate_pre_mortem",
    "ANSWER_SOURCE_FACT",
    "ANSWER_SOURCE_STRESS",
    "ANSWER_SOURCE_FOUNDER",
]
