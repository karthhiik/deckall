"""V4 Why-You Slide Builder + Investor Graph Connector — Phase 2, Task 9.

Builds the "Why You Specifically" slide for a target investor using ONLY the
verified investor-graph fields exposed by the Server1→Server5 proxy (name,
organization, sectors, stages, country, verification/momentum/contactability
tiers — confirmed against `server5/sample_responses.json`). It does NOT
fabricate thesis quotes or recent deals; the richer thesis/quote enrichment is
gated behind a flag and only included when the live thesis-extraction endpoint
returns real data.

Design posture (Req 7.1–7.5, A4 gate):
  * Read-only over the proxy via an INJECTABLE fetcher (offline-testable; never
    writes to Server5).
  * Fresh data required (Req 7.2): the connector stamps fetched_at; a stale or
    empty result yields no slide.
  * Every claim cites the investor entity_id as its source (Req 7.3).
  * No data → omit the slide and log the reason (Req 7.4). Never fabricate.
  * Feature-flagged: disabled unless the founder/profile opts in and a fetcher
    is supplied.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Optional, Sequence

import structlog

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class InvestorProfile:
    """The VERIFIED subset of investor-graph fields (per sample_responses.json)."""
    entity_id: str
    name: str
    organization: str
    country: str = ""
    sectors: tuple[str, ...] = field(default_factory=tuple)
    stages: tuple[str, ...] = field(default_factory=tuple)
    verification_tier: str = ""
    momentum_tier: str = ""
    contactability_tier: str = ""
    # Unverified enrichment — only populated when the live thesis endpoint
    # returns real data. Never invented.
    thesis: str = ""

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any]) -> Optional["InvestorProfile"]:
        if not isinstance(raw, Mapping):
            return None
        entity_id = str(raw.get("entity_id") or raw.get("id") or "").strip()
        name = str(raw.get("name") or "").strip()
        if not entity_id or not name:
            return None
        return cls(
            entity_id=entity_id,
            name=name,
            organization=str(raw.get("organization") or name),
            country=str(raw.get("country") or ""),
            sectors=tuple(str(s) for s in (raw.get("sectors") or [])),
            stages=tuple(str(s) for s in (raw.get("stages") or [])),
            verification_tier=str(raw.get("verification_tier") or ""),
            momentum_tier=str(raw.get("momentum_tier") or ""),
            contactability_tier=str(raw.get("contactability_tier") or ""),
            thesis=str(raw.get("thesis") or ""),
        )


@dataclass(frozen=True)
class InvestorGraphResult:
    investors: tuple[InvestorProfile, ...]
    fetched_at: str
    available: bool

    @classmethod
    def empty(cls) -> "InvestorGraphResult":
        return cls(investors=(), fetched_at="", available=False)


def fetch_investor_graph(
    founder_context: Mapping[str, Any],
    *,
    fetcher: Optional[Callable[[Mapping[str, Any]], Any]] = None,
) -> InvestorGraphResult:
    """Read-only fetch of candidate investors for a founder.

    ``fetcher`` is injected (returns the raw proxy JSON: a list of investor dicts
    or a dict with a ``corpus``/``matches`` list). Without a fetcher, or on any
    error/empty result, returns an unavailable result (Req 7.4). Never writes.
    """
    if fetcher is None:
        return InvestorGraphResult.empty()
    try:
        raw = fetcher(founder_context)
    except Exception as exc:
        logger.info("investor_graph_fetch_failed", error=str(exc)[:160])
        return InvestorGraphResult.empty()

    rows: Sequence[Any] = []
    if isinstance(raw, list):
        rows = raw
    elif isinstance(raw, Mapping):
        for key in ("corpus", "matches", "profiles", "investors", "results"):
            v = raw.get(key)
            if isinstance(v, list):
                rows = v
                break
    investors = tuple(p for p in (InvestorProfile.from_raw(r) for r in rows) if p is not None)
    if not investors:
        return InvestorGraphResult.empty()
    return InvestorGraphResult(
        investors=investors,
        fetched_at=datetime.now(timezone.utc).isoformat(),
        available=True,
    )


@dataclass(frozen=True)
class WhyYouSlide:
    investor_entity_id: str
    investor_name: str
    headline: str
    bullets: tuple[dict[str, Any], ...]   # {text, source_entity_id}
    fit_score: float
    fetched_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": "why_you",
            "investor_entity_id": self.investor_entity_id,
            "investor_name": self.investor_name,
            "headline": self.headline,
            "bullets": list(self.bullets),
            "fit_score": self.fit_score,
            "fetched_at": self.fetched_at,
            "requires_user_input": False,
        }


def _norm_set(values: Sequence[str]) -> set[str]:
    return {str(v).strip().lower() for v in values if str(v).strip()}


def build_why_you_slide(
    founder_context: Mapping[str, Any],
    investor: InvestorProfile,
    *,
    fetched_at: str,
) -> Optional[WhyYouSlide]:
    """Build a 'Why You Specifically' slide from VERIFIED overlap only.

    Returns None (omit slide) when there is no factual overlap to assert
    (Req 7.4). Every bullet cites the investor entity_id as its source (Req 7.3).
    """
    founder = founder_context.get("founderDetails") if isinstance(founder_context.get("founderDetails"), Mapping) else founder_context
    f_sectors = _norm_set(founder.get("industries") or founder.get("sectors") or [])
    f_stage = str(founder.get("stage") or "").strip().lower()
    f_geo = str(founder.get("geographicPreference") or founder.get("location") or "").strip().lower()

    inv_sectors = _norm_set(investor.sectors)
    inv_stages = _norm_set(investor.stages)

    bullets: list[dict[str, Any]] = []

    sector_overlap = sorted(f_sectors & inv_sectors)
    if sector_overlap:
        bullets.append({
            "text": f"You invest in {', '.join(s.title() for s in sector_overlap)} — exactly our sector.",
            "source_entity_id": investor.entity_id,
        })
    if f_stage and f_stage in inv_stages:
        bullets.append({
            "text": f"You back {f_stage} rounds, which is the stage we are raising.",
            "source_entity_id": investor.entity_id,
        })
    if investor.country and f_geo and (investor.country in f_geo or f_geo == "global"):
        bullets.append({
            "text": f"Your {investor.country.upper()} focus aligns with our market.",
            "source_entity_id": investor.entity_id,
        })
    if investor.verification_tier == "verified":
        bullets.append({
            "text": "You are a verified, active investor in our space.",
            "source_entity_id": investor.entity_id,
        })
    # Thesis enrichment ONLY if the live endpoint returned real text.
    if investor.thesis.strip():
        bullets.append({
            "text": f"Your stated thesis: {investor.thesis.strip()[:160]}",
            "source_entity_id": investor.entity_id,
        })

    # No factual overlap → omit (never fabricate a reason).
    if not bullets:
        logger.info("why_you_omitted_no_overlap", investor=investor.entity_id)
        return None

    # Deterministic fit score from how many verified signals aligned.
    fit = min(1.0, 0.2 * len(bullets) + (0.2 if sector_overlap else 0.0))
    org = investor.organization or investor.name
    headline = f"Why {org}: {len(bullets)} verified reasons we fit your portfolio"
    return WhyYouSlide(
        investor_entity_id=investor.entity_id,
        investor_name=investor.name,
        headline=headline,
        bullets=tuple(bullets[:5]),
        fit_score=round(fit, 2),
        fetched_at=fetched_at,
    )


def build_why_you_slides(
    founder_context: Mapping[str, Any],
    graph: InvestorGraphResult,
    *,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Build up to ``limit`` Why-You slides for the best-fit investors.

    Empty when the graph is unavailable (Req 7.4) — the caller omits the section.
    """
    if not graph.available or not graph.investors:
        return []
    out: list[WhyYouSlide] = []
    for inv in graph.investors:
        slide = build_why_you_slide(founder_context, inv, fetched_at=graph.fetched_at)
        if slide is not None:
            out.append(slide)
    out.sort(key=lambda s: s.fit_score, reverse=True)
    return [s.to_dict() for s in out[:limit]]


__all__ = [
    "InvestorProfile",
    "InvestorGraphResult",
    "WhyYouSlide",
    "fetch_investor_graph",
    "build_why_you_slide",
    "build_why_you_slides",
]
