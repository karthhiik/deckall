"""V4 Design Quality Gate — Phase 8, Task 21.

Composes the existing deterministic design scorers (`aesthetic_scorer`, which in
turn uses `composition_engine` + the typography/color heuristics) into a single
deck-level visual verdict with per-dimension scores and design blockers.

This is the design analogue of the trust-layer Citation Guard: it does not
re-implement scoring, it aggregates the per-slide `AestheticScore` into a deck
decision (Req 15.1–15.4).

Rules:
  * Per-slide aesthetic score (0–10) across typography/color/composition/
    complexity/motion.
  * A slide whose overall aesthetic score is 0 → hard design blocker (Req 15.2).
  * Deck per-dimension average strictly below the warning floor → recorded as a
    design warning (non-blocking).
  * Deck passes when there are no hard blockers.

Degradation-safe: a scoring error never blocks export — the gate degrades to a
passing verdict and records the reason (design quality is advisory, not a trust
gate). Genuine zero-score slides still block (that is real signal, not an error).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Optional, Sequence

import structlog

logger = structlog.get_logger(__name__)

_DIMENSIONS = ("typography", "color", "composition", "complexity", "motion")
_WARNING_FLOOR = 6.0      # deck-average below this → warning
_DECK_PASS_FLOOR = 5.0    # deck overall below this → not "passed" (still no hard block)
_BLOCKER_LIMIT = 24


@dataclass(frozen=True)
class DesignBlocker:
    slide_index: int
    dimension: str
    severity: str            # blocker | warning
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DesignVerdict:
    passed: bool
    overall_score: float
    per_dimension_scores: dict[str, float] = field(default_factory=dict)
    design_blockers: list[DesignBlocker] = field(default_factory=list)
    slides_scored: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "overall_score": self.overall_score,
            "per_dimension_scores": dict(self.per_dimension_scores),
            "design_blockers": [b.to_dict() for b in self.design_blockers],
            "slides_scored": self.slides_scored,
            "blocking_count": sum(1 for b in self.design_blockers if b.severity == "blocker"),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DesignVerdict":
        return cls(
            passed=bool(d.get("passed", True)),
            overall_score=float(d.get("overall_score") or 0.0),
            per_dimension_scores={k: float(v) for k, v in (d.get("per_dimension_scores") or {}).items()},
            design_blockers=[
                DesignBlocker(
                    slide_index=int(b.get("slide_index") or 0),
                    dimension=str(b.get("dimension") or ""),
                    severity=str(b.get("severity") or "warning"),
                    message=str(b.get("message") or ""),
                )
                for b in (d.get("design_blockers") or [])
            ],
            slides_scored=int(d.get("slides_scored") or 0),
        )


def _kit_id(compiled: Mapping[str, Any]) -> str:
    kit = compiled.get("kit_component")
    if isinstance(kit, str) and kit:
        return kit
    li = compiled.get("layout_intent")
    if isinstance(li, Mapping):
        return str(li.get("resolved_kit") or li.get("kit_id") or "")
    return ""


def _variant(compiled: Mapping[str, Any]) -> str:
    li = compiled.get("layout_intent")
    if isinstance(li, Mapping):
        return str(li.get("layout_variant") or li.get("key") or "")
    return ""


def _slide_content(compiled: Mapping[str, Any]) -> dict[str, Any]:
    src = compiled.get("source_slide")
    if isinstance(src, Mapping):
        return dict(src)
    arts = compiled.get("artifacts")
    if isinstance(arts, Mapping):
        kit = arts.get("kit_jsx")
        if isinstance(kit, Mapping) and isinstance(kit.get("props_json"), Mapping):
            return dict(kit["props_json"])
    return {}


def _element_count(content: Mapping[str, Any]) -> int:
    n = 0
    for f in ("headline", "subheadline", "body", "quote"):
        if content.get(f):
            n += 1
    for f in ("bullets", "stat_blocks"):
        v = content.get(f)
        if isinstance(v, (list, tuple)):
            n += len(v)
    for f in ("chart", "table", "timeline", "comparison", "diagram"):
        if content.get(f):
            n += 1
    return n


def _slide_index(compiled: Mapping[str, Any], fallback: int) -> int:
    try:
        return int(compiled.get("slide_index", fallback) if compiled.get("slide_index") is not None else fallback)
    except (TypeError, ValueError):
        return fallback


def evaluate_design_quality(
    compiled_slides: Sequence[Mapping[str, Any]],
    design_tokens: Optional[dict[str, Any]] = None,
) -> DesignVerdict:
    """Aggregate per-slide aesthetic scores into a deck-level design verdict."""
    tokens = design_tokens or {}
    blockers: list[DesignBlocker] = []
    dim_totals: dict[str, float] = {d: 0.0 for d in _DIMENSIONS}
    overall_total = 0.0
    scored = 0

    try:
        from app.services.v4.aesthetic_scorer import score_slide_aesthetic

        for position, compiled in enumerate(compiled_slides):
            if not isinstance(compiled, Mapping):
                continue
            idx = _slide_index(compiled, position)
            content = _slide_content(compiled)
            try:
                score = score_slide_aesthetic(
                    slide=content,
                    design_tokens=tokens,
                    kit_id=_kit_id(compiled),
                    variant=_variant(compiled),
                    element_count=_element_count(content),
                )
            except Exception as se:  # per-slide scoring failure → skip, don't block
                logger.warning("design_score_slide_failed", slide_index=idx, error=str(se)[:160])
                continue

            scored += 1
            overall_total += score.overall
            for d in _DIMENSIONS:
                dim_totals[d] += float(getattr(score, d, 0.0) or 0.0)

            # Hard blocker: a genuinely zero-scored slide (Req 15.2).
            if score.overall <= 0.0:
                blockers.append(DesignBlocker(
                    slide_index=idx,
                    dimension="overall",
                    severity="blocker",
                    message="Slide failed all design checks (zero aesthetic score).",
                ))

        if scored == 0:
            # Nothing to score → vacuously pass (no design signal available).
            return DesignVerdict(passed=True, overall_score=0.0, per_dimension_scores={}, slides_scored=0)

        per_dim = {d: round(dim_totals[d] / scored, 2) for d in _DIMENSIONS}
        overall = round(overall_total / scored, 2)

        # Deck-average warnings (non-blocking).
        for d, avg in per_dim.items():
            if avg < _WARNING_FLOOR and len(blockers) < _BLOCKER_LIMIT:
                blockers.append(DesignBlocker(
                    slide_index=-1,
                    dimension=d,
                    severity="warning",
                    message=f"Deck {d} averages {avg}/10 — below the {_WARNING_FLOOR} quality floor.",
                ))

        has_hard_block = any(b.severity == "blocker" for b in blockers)
        passed = (not has_hard_block) and overall >= _DECK_PASS_FLOOR
        verdict = DesignVerdict(
            passed=passed,
            overall_score=overall,
            per_dimension_scores=per_dim,
            design_blockers=blockers[:_BLOCKER_LIMIT],
            slides_scored=scored,
        )
        logger.info(
            "design_quality_evaluated",
            overall=overall, passed=passed,
            blockers=sum(1 for b in blockers if b.severity == "blocker"),
            warnings=sum(1 for b in blockers if b.severity == "warning"),
        )
        return verdict
    except Exception as exc:  # degradation safety — design gate never blocks export on error
        logger.error("design_quality_gate_failed_open", error=str(exc)[:200])
        return DesignVerdict(passed=True, overall_score=0.0, per_dimension_scores={}, slides_scored=scored)


__all__ = ["DesignBlocker", "DesignVerdict", "evaluate_design_quality"]
