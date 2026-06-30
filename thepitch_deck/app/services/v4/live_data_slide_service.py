"""V4 Live Data Slide Service — Phase 5, Task 15 (feature-flagged; A1/A2 gate).

Designates market-map / traction / pipeline slides as "live" and refreshes
their underlying data from a PLUGGABLE source. The default source is the
already-available `research_collector`; optional Port-8010 / War-Room adapters
stay behind a disabled flag until their contracts are probed (A1/A2 gate). No
code path assumes those services exist.

Honest-data posture (Req 11.1–11.6, Property 8/9):
  * A live slide retains its last verified values when the source is
    unavailable; it is only marked stale once `last_verified_at` exceeds the
    configured threshold (never blanked, never fabricated).
  * A successful refresh updates `last_verified_at`; the Fact-Ledger timestamps
    follow on the next ledger rebuild.
  * Deterministic + degradation-safe: any source error → keep last values, log.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping, Optional, Protocol

import structlog

logger = structlog.get_logger(__name__)

# Intents whose data is time-sensitive and eligible to be "live".
LIVE_INTENTS = frozenset({"market", "market_size", "traction", "competition", "pipeline"})

_DEFAULT_STALE_AFTER_HOURS = 168  # 7 days


class LiveDataSource(Protocol):
    """Pluggable source contract. Implementations must be safe + degrade-able."""
    name: str

    def fetch(self, intent: str, context: Mapping[str, Any]) -> Optional[dict[str, Any]]:
        ...


@dataclass
class StaticResearchSource:
    """Default source backed by an injected research callable (e.g. the existing
    `research_collector`). No network assumptions baked in here."""
    name: str = "research_collector"
    research_fn: Optional[Callable[[str, Mapping[str, Any]], Optional[dict[str, Any]]]] = None

    def fetch(self, intent: str, context: Mapping[str, Any]) -> Optional[dict[str, Any]]:
        if self.research_fn is None:
            return None
        try:
            return self.research_fn(intent, context)
        except Exception as exc:  # degradation safety
            logger.info("live_source_fetch_failed", source=self.name, error=str(exc)[:160])
            return None


@dataclass(frozen=True)
class LiveRefreshOutcome:
    intent: str
    refreshed: bool
    stale: bool
    last_verified_at: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "refreshed": self.refreshed,
            "stale": self.stale,
            "last_verified_at": self.last_verified_at,
            "reason": self.reason,
        }


def is_live_slide(slide: Any) -> bool:
    intent = str(getattr(slide, "intent", "") if not isinstance(slide, Mapping) else slide.get("intent", "") or "").lower().strip()
    return intent in LIVE_INTENTS


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(value: Any) -> Optional[datetime]:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def is_stale(last_verified_at: Any, *, stale_after_hours: int = _DEFAULT_STALE_AFTER_HOURS) -> bool:
    """Stale only once the last-verified timestamp exceeds the threshold (Req 11.4/11.6)."""
    dt = _parse_iso(last_verified_at)
    if dt is None:
        return False  # unknown age → not stale (don't fabricate staleness)
    return (_now() - dt) > timedelta(hours=stale_after_hours)


def refresh_live_slide(
    intent: str,
    context: Mapping[str, Any],
    *,
    source: LiveDataSource,
    current_last_verified_at: Any = None,
    stale_after_hours: int = _DEFAULT_STALE_AFTER_HOURS,
) -> tuple[Optional[dict[str, Any]], LiveRefreshOutcome]:
    """Refresh one live slide's data from the source.

    Returns (new_data | None, outcome). On source failure the data is None
    (caller keeps existing values) and staleness is computed from the current
    timestamp — values are never blanked or invented.
    """
    try:
        data = source.fetch(intent, context)
    except Exception as exc:  # pragma: no cover - source guards already catch
        logger.info("live_refresh_source_error", intent=intent, error=str(exc)[:160])
        data = None

    if data:
        now_iso = _now().isoformat()
        return data, LiveRefreshOutcome(
            intent=intent, refreshed=True, stale=False,
            last_verified_at=now_iso, reason="refreshed",
        )

    # No new data → retain last values; mark stale only past threshold.
    stale = is_stale(current_last_verified_at, stale_after_hours=stale_after_hours)
    return None, LiveRefreshOutcome(
        intent=intent, refreshed=False, stale=stale,
        last_verified_at=str(current_last_verified_at or ""),
        reason="source_unavailable_retained_last_values",
    )


def refresh_deck_live_slides(
    slides: list[Any],
    context: Mapping[str, Any],
    *,
    source: Optional[LiveDataSource] = None,
    enabled: bool = False,
    stale_after_hours: int = _DEFAULT_STALE_AFTER_HOURS,
) -> dict[str, Any]:
    """Refresh every live slide in a deck. Feature-flagged OFF by default.

    When ``enabled`` is False (default, A1/A2 not yet probed) this is a no-op
    that only reports which slides ARE live — it never touches data.
    """
    live_indices = [
        int(getattr(s, "index", i) if not isinstance(s, Mapping) else s.get("index", i) or i)
        for i, s in enumerate(slides) if is_live_slide(s)
    ]
    if not enabled or source is None:
        return {
            "enabled": False,
            "live_slide_indices": live_indices,
            "outcomes": [],
            "reason": "live_data_disabled_or_no_source",
        }

    outcomes: list[dict[str, Any]] = []
    for s in slides:
        if not is_live_slide(s):
            continue
        intent = str(getattr(s, "intent", "") if not isinstance(s, Mapping) else s.get("intent", "") or "").lower()
        lva = getattr(s, "last_verified_at", None) if not isinstance(s, Mapping) else s.get("last_verified_at")
        _data, outcome = refresh_live_slide(
            intent, context, source=source,
            current_last_verified_at=lva, stale_after_hours=stale_after_hours,
        )
        outcomes.append(outcome.to_dict())
    return {
        "enabled": True,
        "source": source.name,
        "live_slide_indices": live_indices,
        "outcomes": outcomes,
    }


__all__ = [
    "LIVE_INTENTS",
    "LiveDataSource",
    "StaticResearchSource",
    "EngineLiveDataSource",
    "LiveRefreshOutcome",
    "is_live_slide",
    "is_stale",
    "refresh_live_slide",
    "refresh_deck_live_slides",
    "build_intent_query",
    "arefresh_live_slide",
    "arefresh_deck_live_slides",
]


# ───────────────────────── A2: engine-backed live source (async) ─────────────────────────
# Additive helper tier on top of the default StaticResearchSource. Uses the shared
# AI search engine (via GroundedResearchClient) to refresh live slides with REAL,
# cited, freshly-scraped data (passages + media). Never fabricates; returns None on
# any miss so the caller keeps the slide's last verified values. The existing sync
# API above is unchanged — this is a parallel async path the (async) content pipeline
# opts into.

# High-value intents get a deep multi-agent pass; the rest use HOT grounded search.
_DEEP_INTENTS = frozenset({"market", "market_size", "competition"})

# Per-intent query templates (grounded query phrasing per slide type).
_INTENT_QUERY_TEMPLATES: dict[str, str] = {
    "market": "{company} {industry} market size TAM growth rate forecast {year}",
    "market_size": "{company} {industry} market size TAM SAM growth rate forecast {year}",
    "traction": "{company} traction growth users revenue customers metrics {year}",
    "competition": "{company} {industry} top competitors comparison market share {year}",
    "pipeline": "{company} {industry} sales pipeline funnel conversion benchmarks {year}",
}


def build_intent_query(intent: str, context: Mapping[str, Any]) -> str:
    """Compose a grounded research query for a live-slide intent from real context.

    Uses only caller-provided context (company/industry/user query) — never invents
    facts. Falls back to the raw intent + company/industry when no template matches.
    """
    company = str(context.get("company_name") or context.get("company") or "").strip()
    industry = str(context.get("industry") or "").strip()
    year = str(context.get("year") or datetime.now(timezone.utc).year)
    template = _INTENT_QUERY_TEMPLATES.get((intent or "").lower())
    if template:
        q = template.format(company=company, industry=industry, year=year)
    else:
        q = " ".join(p for p in [company, industry, (intent or "").replace("_", " ")] if p)
    # Collapse whitespace from empty template slots.
    q = " ".join(q.split())
    if not q:
        # Last resort: the user's own query, if provided.
        q = str(context.get("user_query") or "").strip()
    return q


@dataclass
class EngineLiveDataSource:
    """Async live-data source backed by the shared AI search engine (A1 client).

    ``client`` is a ``GroundedResearchClient``; injected for testability. When the
    client is disabled/unreachable or returns nothing, ``afetch`` returns ``None``
    (degrade-safe) and the caller retains the slide's last verified values.
    """
    name: str = "shared_research_engine"
    client: Any = None
    deep_intents: frozenset[str] = field(default_factory=lambda: _DEEP_INTENTS)

    def _get_client(self) -> Any:
        if self.client is not None:
            return self.client
        from app.services.v4.grounded_research_client import get_grounded_research_client

        self.client = get_grounded_research_client()
        return self.client

    async def afetch(self, intent: str, context: Mapping[str, Any]) -> Optional[dict[str, Any]]:
        """Fetch fresh, cited live data for one slide intent. ``None`` on any miss."""
        query = build_intent_query(intent, context)
        if not query:
            return None
        client = self._get_client()
        if client is None or not getattr(client, "enabled", False):
            return None
        try:
            result = None
            if (intent or "").lower() in self.deep_intents:
                result = await client.deep_research(query, mode="deep")
            if result is None:
                result = await client.search(query, mode="standard", depth="research")
        except Exception as exc:  # degradation safety (client already guards, belt-and-suspenders)
            logger.info("engine_live_source_failed", intent=intent, error=str(exc)[:160])
            return None
        if result is None or result.is_empty:
            return None
        # Normalize into a live-data payload of REAL signal only (no fabrication).
        return {
            "intent": intent,
            "source": self.name,
            "engine_source": result.source,
            "answer": result.answer,
            "citations": [
                {"source_url": c.source_url, "title": c.title, "snippet": c.snippet,
                 "source_type": c.source_type, "confidence": c.confidence}
                for c in result.citations
            ],
            "passages": [
                {"source_url": p.source_url, "title": p.title, "text": p.text,
                 "source_type": p.source_type, "score": p.score}
                for p in result.passages
            ],
            "media": [
                {"media_type": m.media_type, "source_url": m.source_url, "caption": m.caption,
                 "extracted_data": m.extracted_data, "display_hint": m.display_hint,
                 "confidence": m.confidence}
                for m in result.media
            ],
            "providers_used": list(result.providers_used),
            "confidence": result.confidence,
            "source_count": result.source_count,
            "fetched_at": _now().isoformat(),
        }


async def arefresh_live_slide(
    intent: str,
    context: Mapping[str, Any],
    *,
    source: "EngineLiveDataSource",
    current_last_verified_at: Any = None,
    stale_after_hours: int = _DEFAULT_STALE_AFTER_HOURS,
) -> tuple[Optional[dict[str, Any]], LiveRefreshOutcome]:
    """Async sibling of ``refresh_live_slide`` for the engine source.

    On a successful fetch the slide's data is refreshed + ``last_verified_at`` is
    stamped now. On any miss the data is ``None`` (caller keeps existing values)
    and staleness is computed from the current timestamp — never blanked/invented.
    """
    try:
        data = await source.afetch(intent, context)
    except Exception as exc:  # pragma: no cover — afetch already guards
        logger.info("arefresh_source_error", intent=intent, error=str(exc)[:160])
        data = None

    if data:
        return data, LiveRefreshOutcome(
            intent=intent, refreshed=True, stale=False,
            last_verified_at=_now().isoformat(), reason="refreshed",
        )
    stale = is_stale(current_last_verified_at, stale_after_hours=stale_after_hours)
    return None, LiveRefreshOutcome(
        intent=intent, refreshed=False, stale=stale,
        last_verified_at=str(current_last_verified_at or ""),
        reason="source_unavailable_retained_last_values",
    )


async def arefresh_deck_live_slides(
    slides: list[Any],
    context: Mapping[str, Any],
    *,
    source: Optional["EngineLiveDataSource"] = None,
    enabled: bool = False,
    stale_after_hours: int = _DEFAULT_STALE_AFTER_HOURS,
) -> dict[str, Any]:
    """Async refresh of every live slide via the engine source. OFF by default.

    Returns the per-slide fresh data keyed by slide index (only for slides that
    actually refreshed) plus the outcome report. When disabled / no source it is a
    no-op that only reports which slides ARE live.
    """
    live_indices = [
        int(getattr(s, "index", i) if not isinstance(s, Mapping) else s.get("index", i) or i)
        for i, s in enumerate(slides) if is_live_slide(s)
    ]
    if not enabled or source is None:
        return {
            "enabled": False,
            "live_slide_indices": live_indices,
            "outcomes": [],
            "refreshed_data": {},
            "reason": "live_data_disabled_or_no_source",
        }

    outcomes: list[dict[str, Any]] = []
    refreshed_data: dict[int, dict[str, Any]] = {}
    for i, s in enumerate(slides):
        if not is_live_slide(s):
            continue
        idx = int(getattr(s, "index", i) if not isinstance(s, Mapping) else s.get("index", i) or i)
        intent = str(getattr(s, "intent", "") if not isinstance(s, Mapping) else s.get("intent", "") or "").lower()
        lva = getattr(s, "last_verified_at", None) if not isinstance(s, Mapping) else s.get("last_verified_at")
        data, outcome = await arefresh_live_slide(
            intent, context, source=source,
            current_last_verified_at=lva, stale_after_hours=stale_after_hours,
        )
        outcomes.append(outcome.to_dict())
        if data:
            refreshed_data[idx] = data
    return {
        "enabled": True,
        "source": source.name,
        "live_slide_indices": live_indices,
        "outcomes": outcomes,
        "refreshed_data": refreshed_data,
    }
