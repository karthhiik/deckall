"""V4 Citation Guard — deck-level export gate for hard facts.

Trust layer, Group 1, Task 3. Composes the Fact Ledger (which already folds in
``numeric_grounder`` + ``provenance_guard`` output) into a single deck-level
decision about whether the deck's hard facts are sufficiently grounded to export
(Req 3, Req 4.4, Property 3).

Deterministic and never raises into the request path: on any internal error it
degrades to the safest verdict (block export) and records the reason
(Property 9).

Verdict rules:
  * Block when any referenced hard fact has status ``unverified`` (Req 3.2).
  * Block a critical-intent slide that has content but lacks BOTH a citation and a
    ``requires_user_input`` flag (Req 4.4).
  * An empty hard-fact set is vacuously ready for the trust dimension (Req 3.4).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Optional

import structlog

from app.services.v4.fact_ledger import FactLedger, STATUS_UNVERIFIED
from app.services.v4.provenance_guard import CRITICAL_INTENTS

logger = structlog.get_logger(__name__)

_BLOCKER_LIMIT = 24


@dataclass(frozen=True)
class CitationBlocker:
    slide_index: int
    code: str
    message: str
    fact_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CitationVerdict:
    export_ready_trust: bool
    verified_count: int
    blocking_count: int
    blockers: list[CitationBlocker] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "export_ready_trust": self.export_ready_trust,
            "verified_count": self.verified_count,
            "blocking_count": self.blocking_count,
            "blockers": [b.to_dict() for b in self.blockers],
        }


def _slide_has_citation(slide: Any) -> bool:
    cits = getattr(slide, "citations", None) or []
    links = getattr(slide, "links", None) or []
    return bool(cits) or bool(links)


def _slide_has_content(slide: Any) -> bool:
    for field_name in ("headline", "subheadline", "body", "bullets", "stat_blocks",
                        "chart", "table", "timeline", "comparison", "quote"):
        value = getattr(slide, field_name, None)
        if value not in (None, "", [], {}):
            return True
    return False


def evaluate_citation_guard(
    slides: Iterable[Any],
    fact_ledger: FactLedger,
    *,
    critical_intents: Optional[set[str]] = None,
) -> CitationVerdict:
    """Produce the deck-level trust verdict.

    ``slides`` is the source slide set (carries intent / citations /
    requires_user_input). ``fact_ledger`` is the built ledger for the deck.
    """
    critical = critical_intents if critical_intents is not None else CRITICAL_INTENTS
    blockers: list[CitationBlocker] = []
    try:
        # Rule 1: any unverified referenced hard fact blocks export.
        for entry in fact_ledger.unverified():
            blockers.append(CitationBlocker(
                slide_index=entry.slide_index,
                code="unverified_hard_fact",
                message=(
                    f"Unsupported {entry.fact_kind.replace('_', ' ')} "
                    f"'{entry.claim_text}' has no citation."
                ),
                fact_id=entry.fact_id,
            ))

        # Rule 2: critical-intent slides need a citation or a requires_user_input flag.
        for slide in slides:
            intent = str(getattr(slide, "intent", "") or "").lower().strip()
            if intent not in critical:
                continue
            if not _slide_has_content(slide):
                continue
            if _slide_has_citation(slide):
                continue
            if bool(getattr(slide, "requires_user_input", False)):
                continue
            blockers.append(CitationBlocker(
                slide_index=int(getattr(slide, "index", 0) or 0),
                code="critical_slide_unsourced",
                message=(
                    f"Critical-intent slide '{intent}' has neither a citation "
                    f"nor a request-for-evidence flag."
                ),
            ))

        verified = fact_ledger.verified_count()
        export_ready = len(blockers) == 0
        verdict = CitationVerdict(
            export_ready_trust=export_ready,
            verified_count=verified,
            blocking_count=len(blockers),
            blockers=blockers[:_BLOCKER_LIMIT],
        )
        logger.info(
            "citation_guard_evaluated",
            export_ready_trust=export_ready,
            verified=verified,
            blocking=len(blockers),
        )
        return verdict
    except Exception as exc:  # pragma: no cover - degradation safety (Property 9)
        logger.error("citation_guard_failed_closed", error=str(exc))
        return CitationVerdict(
            export_ready_trust=False,
            verified_count=0,
            blocking_count=1,
            blockers=[CitationBlocker(
                slide_index=-1,
                code="citation_guard_error",
                message="Citation guard could not complete; export blocked for safety.",
            )],
        )


__all__ = ["CitationBlocker", "CitationVerdict", "evaluate_citation_guard"]
