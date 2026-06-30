"""V4 Investor Variant Engine — Phase 2, Task 8.

Derives investor-specific deck variants from a single master narrative WITHOUT
re-running content generation. A variant only **reorders** and **re-emphasizes**
the master's existing slides for a target investor type; it never writes new
copy and never introduces a hard fact that is not already in the master Fact
Ledger.

Design posture (mirrors the trust layer):
  * Deterministic. No LLM. Emphasis + ordering come from a fixed profile table.
  * Additive. Consumes the master slides + Fact Ledger via duck typing; persists
    to a new ``deck_variants`` collection; never mutates the master.
  * Provable invariant (Property 5 / Req 6.3): the set of hard facts referenced
    by a variant is a subset of the master Fact Ledger's facts. Enforced by a
    post-build assertion AND a property test.

Investor emphasis (from design.md §Group 2):
    seed_vc        → market size, team pedigree, early traction
    growth_equity  → unit economics, CAC/LTV, expansion revenue
    angel          → founder story, personal conviction, demo
    corporate_vc   → strategic fit, partnership potential, adjacencies
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import structlog

from app.services.v4.fact_ledger import FactLedger

logger = structlog.get_logger(__name__)


# Investor types we support. Anything else → ValueError (caller decides).
INVESTOR_TYPES = ("seed_vc", "growth_equity", "angel", "corporate_vc")


@dataclass(frozen=True)
class _InvestorProfile:
    """Ordering + emphasis profile for one investor type."""
    # Intents this investor cares about most, in the order they should lead.
    lead_intents: tuple[str, ...]
    # intent -> emphasis multiplier (1.0 = neutral). Surfaced to the frontend
    # so kits can size/foreground emphasized slides.
    emphasis: dict[str, float]
    # Human label for the auto-generated "why this matters" framing.
    label: str


# Intents that are structurally pinned regardless of investor type.
_PINNED_FIRST = ("title", "cover", "intro")
_PINNED_LAST = ("ask", "closing", "thanks", "thank_you", "contact")


_INVESTOR_PROFILES: dict[str, _InvestorProfile] = {
    "seed_vc": _InvestorProfile(
        lead_intents=("market", "team", "traction", "problem", "solution"),
        emphasis={"market": 1.5, "team": 1.4, "traction": 1.3, "problem": 1.1},
        label="Seed VC — why this market is inevitable",
    ),
    "growth_equity": _InvestorProfile(
        lead_intents=("traction", "financials", "business_model", "market", "competition"),
        emphasis={"financials": 1.6, "traction": 1.4, "business_model": 1.4, "competition": 1.1},
        label="Growth Equity — capital efficiency & payback",
    ),
    "angel": _InvestorProfile(
        lead_intents=("problem", "solution", "team", "vision", "traction"),
        emphasis={"team": 1.5, "vision": 1.4, "problem": 1.3, "solution": 1.2},
        label="Angel — the moment we knew this had to exist",
    ),
    "corporate_vc": _InvestorProfile(
        lead_intents=("solution", "business_model", "market", "competition", "product"),
        emphasis={"business_model": 1.5, "solution": 1.4, "competition": 1.3, "market": 1.2},
        label="Corporate VC — strategic fit & adjacencies",
    ),
}


@dataclass(frozen=True)
class DeckVariant:
    investor_type: str
    label: str
    slide_order: tuple[int, ...]          # master slide indices, variant order
    emphasis: dict[str, float]            # intent -> multiplier (applied set only)
    fact_refs: tuple[str, ...]            # fact_ids referenced (⊆ master ledger)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_doc(self) -> dict[str, Any]:
        return {
            "investor_type": self.investor_type,
            "label": self.label,
            "slide_order": list(self.slide_order),
            "emphasis": dict(self.emphasis),
            "fact_refs": list(self.fact_refs),
            "created_at": self.created_at,
        }

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> "DeckVariant":
        return cls(
            investor_type=str(doc.get("investor_type") or ""),
            label=str(doc.get("label") or ""),
            slide_order=tuple(int(i) for i in (doc.get("slide_order") or [])),
            emphasis={str(k): float(v) for k, v in (doc.get("emphasis") or {}).items()},
            fact_refs=tuple(str(f) for f in (doc.get("fact_refs") or [])),
            created_at=str(doc.get("created_at") or ""),
        )


def _intent_of(slide: Any) -> str:
    if isinstance(slide, dict):
        return str(slide.get("intent", "") or "").lower().strip()
    return str(getattr(slide, "intent", "") or "").lower().strip()


def _index_of(slide: Any, fallback: int) -> int:
    raw = slide.get("index", fallback) if isinstance(slide, dict) else getattr(slide, "index", fallback)
    try:
        return int(raw if raw is not None else fallback)
    except (TypeError, ValueError):
        return fallback


def build_variant(
    master_slides: list[Any],
    fact_ledger: Optional[FactLedger],
    investor_type: str,
) -> DeckVariant:
    """Build a reordered/re-emphasized variant for ``investor_type``.

    Raises ``ValueError`` for an unknown investor type. The returned variant
    references only master slide indices and only master fact_ids (Property 5).
    """
    profile = _INVESTOR_PROFILES.get(investor_type)
    if profile is None:
        raise ValueError(
            f"unknown investor_type {investor_type!r}; expected one of {INVESTOR_TYPES}"
        )

    # Partition slides into pinned-first / body / pinned-last while preserving
    # each slide's master index.
    indexed = [(_index_of(s, i), _intent_of(s)) for i, s in enumerate(master_slides)]
    first: list[int] = []
    last: list[int] = []
    body: list[tuple[int, str]] = []
    for idx, intent in indexed:
        if intent in _PINNED_FIRST:
            first.append(idx)
        elif intent in _PINNED_LAST:
            last.append(idx)
        else:
            body.append((idx, intent))

    # Body ordering: lead_intents first (in profile order), then everything
    # else in original order. Stable so two slides of the same intent keep
    # their master sequence.
    lead_rank = {intent: rank for rank, intent in enumerate(profile.lead_intents)}
    big = len(profile.lead_intents) + 1

    def _key(item: tuple[int, str]) -> tuple[int, int]:
        idx, intent = item
        return (lead_rank.get(intent, big), idx)

    body_sorted = [idx for idx, _ in sorted(body, key=_key)]
    slide_order = tuple(first + body_sorted + last)

    # Emphasis: only keep entries for intents actually present in the deck.
    present_intents = {intent for _, intent in indexed}
    emphasis = {
        intent: mult
        for intent, mult in profile.emphasis.items()
        if intent in present_intents
    }

    # Fact refs: harvest the master ledger's fact_ids for the included slides.
    # By construction these are a subset of the master ledger (Property 5).
    fact_refs: list[str] = []
    master_fact_ids: set[str] = set()
    if fact_ledger is not None:
        master_fact_ids = {e.fact_id for e in fact_ledger.entries()}
        order_set = set(slide_order)
        for entry in fact_ledger.entries():
            if entry.slide_index in order_set:
                fact_refs.append(entry.fact_id)

    variant = DeckVariant(
        investor_type=investor_type,
        label=profile.label,
        slide_order=slide_order,
        emphasis=emphasis,
        fact_refs=tuple(fact_refs),
    )

    # Property 5 invariant — assert no fabricated fact slipped in.
    if master_fact_ids and not set(variant.fact_refs).issubset(master_fact_ids):
        leaked = set(variant.fact_refs) - master_fact_ids
        logger.error("variant_fact_subset_violation", investor_type=investor_type, leaked=list(leaked)[:5])
        # Degrade safely: drop any non-master refs rather than emit a bad variant.
        variant = DeckVariant(
            investor_type=investor_type,
            label=profile.label,
            slide_order=slide_order,
            emphasis=emphasis,
            fact_refs=tuple(f for f in variant.fact_refs if f in master_fact_ids),
            created_at=variant.created_at,
        )

    logger.info(
        "investor_variant_built",
        investor_type=investor_type,
        n_slides=len(slide_order),
        n_facts=len(variant.fact_refs),
        emphasized=list(emphasis.keys()),
    )
    return variant


def build_all_variants(
    master_slides: list[Any],
    fact_ledger: Optional[FactLedger],
) -> dict[str, DeckVariant]:
    """Build every supported investor variant. Failures are isolated per type."""
    out: dict[str, DeckVariant] = {}
    for itype in INVESTOR_TYPES:
        try:
            out[itype] = build_variant(master_slides, fact_ledger, itype)
        except Exception as exc:  # pragma: no cover - isolation guard
            logger.warning("variant_build_failed", investor_type=itype, error=str(exc)[:200])
    return out


__all__ = [
    "INVESTOR_TYPES",
    "DeckVariant",
    "build_variant",
    "build_all_variants",
]
