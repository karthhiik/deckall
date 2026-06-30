"""V4 Grounded Research Merge (Part A3) — engine evidence as a HELPER.

Merges the shared AI search engine's grounded output (A1 ``GroundedResult``:
citations + REAL scraped passages + scraped media) INTO the existing
``ResearchPacket`` produced by the built-in ``research_collector``.

Strict posture (carried from the whole project):
  * ADDITIVE only — the engine NEVER replaces the collector's citations; new
    items are appended and deduped by URL. Existing data is preserved verbatim.
  * No fabrication — only items with a real http(s) ``source_url`` become
    citations; scraped media is stored under ``packet.raw`` keyed by source.
  * Pure + deterministic given inputs (network lives in the A1 client), so the
    merge is fully unit-testable offline.
"""

from __future__ import annotations

import asyncio
from typing import Any, Iterable, Optional

import structlog

from app.config import settings

from app.services.v4.grounded_research_client import (
    GroundedResearchClient,
    GroundedResult,
)
from app.services.v4.research_collector import Citation, ResearchPacket, _score_authority

logger = structlog.get_logger(__name__)

# Cap how many engine items we fold in per request (keeps prompt context bounded;
# the collector's own citations remain first-class). Real items only.
_MAX_ENGINE_CITATIONS = 24
_MAX_ENGINE_PASSAGES = 24
_MAX_ENGINE_MEDIA = 16


def _existing_urls(packet: ResearchPacket) -> set[str]:
    urls: set[str] = set()
    for c in list(packet.citations) + list(packet.news_citations):
        u = getattr(c, "url", "") or ""
        if u:
            urls.add(u)
    return urls


def engine_result_to_citations(result: GroundedResult) -> list[Citation]:
    """Convert one engine result's citations + scraped passages into Citations.

    Each carries a real source URL and is tagged by source so downstream ranking/
    provenance can tell engine evidence apart. Deduped by URL within the result.
    """
    out: list[Citation] = []
    seen: set[str] = set()

    for c in (result.citations or [])[:_MAX_ENGINE_CITATIONS]:
        url = c.source_url
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(
            Citation(
                title=c.title or "(source)",
                url=url,
                snippet=c.snippet or "",
                source=f"engine:{result.source}",
                source_authority=_score_authority(url),
                published_at=c.published_at,
                raw={"engine_confidence": c.confidence, "engine_source": result.source},
            )
        )

    # Scraped passages → citations carrying the actual fetched text (the user's
    # explicit ask: use the scraping information, not just compressed evidence).
    for p in (result.passages or [])[:_MAX_ENGINE_PASSAGES]:
        url = p.source_url
        if not url or url in seen:
            continue
        seen.add(url)
        text = (p.text or "").strip()
        if not text:
            continue
        out.append(
            Citation(
                title=p.title or "Scraped passage",
                url=url,
                snippet=text[:400],
                source="engine_scrape",
                source_authority=_score_authority(url),
                raw={"scraped": True, "score": p.score, "engine_source": result.source},
            )
        )
    return out


def merge_grounded_into_packet(
    packet: ResearchPacket,
    results: Iterable[Optional[GroundedResult]],
    entities: Optional[Iterable[Any]] = None,
) -> ResearchPacket:
    """Append engine citations + stash scraped media/entities on the packet (ADDITIVE).

    Returns the SAME packet (mutated additively). Engine citations that duplicate a
    URL already present in the packet are skipped — the collector's own citations
    are NEVER demoted or replaced (Plan gate G3). Scraped media, server5 entities,
    and engine provenance are stored under ``packet.raw['grounded_engine']``.
    """
    existing = _existing_urls(packet)
    added = 0
    media_items: list[dict] = []
    sources: list[str] = []
    providers: set[str] = set()

    for result in results:
        if result is None or result.is_empty:
            continue
        sources.append(result.source)
        providers.update(result.providers_used or [])
        for cit in engine_result_to_citations(result):
            if cit.url in existing:
                continue
            existing.add(cit.url)
            packet.citations.append(cit)
            added += 1
        for m in (result.media or [])[:_MAX_ENGINE_MEDIA]:
            media_items.append(
                {
                    "media_type": m.media_type,
                    "source_url": m.source_url,
                    "caption": m.caption,
                    "extracted_data": m.extracted_data,
                    "display_hint": m.display_hint,
                    "confidence": m.confidence,
                    "engine_source": result.source,
                }
            )

    # server5 entity-graph signals (company/investor). Real, named entities only;
    # stored as additive context (never fabricated, never overwrite collector data).
    entity_items: list[dict] = []
    for ent in entities or []:
        name = (getattr(ent, "name", "") or "").strip()
        if not name:
            continue
        entity_items.append(
            {
                "name": name,
                "source_url": getattr(ent, "source_url", "") or "",
                "entity_type": getattr(ent, "entity_type", "") or "",
                "fields": dict(getattr(ent, "fields", {}) or {}),
            }
        )

    if added or media_items or entity_items:
        grounded_meta = packet.raw.setdefault("grounded_engine", {})
        grounded_meta["citations_added"] = grounded_meta.get("citations_added", 0) + added
        if media_items:
            grounded_meta.setdefault("media", []).extend(media_items)
        if entity_items:
            grounded_meta.setdefault("entities", []).extend(entity_items)
        if sources:
            grounded_meta.setdefault("sources", []).extend(sources)
        if providers:
            grounded_meta["providers"] = sorted(
                set(grounded_meta.get("providers", [])) | providers
            )
        logger.info(
            "grounded_merge_applied",
            citations_added=added,
            media_added=len(media_items),
            entities_added=len(entity_items),
            engine_sources=sources,
        )
    return packet


async def enrich_packet_with_engine(
    packet: ResearchPacket,
    *,
    query: str,
    company_name: Optional[str] = None,
    industry: Optional[str] = None,
    client: Optional[GroundedResearchClient] = None,
    deep: bool = False,
) -> ResearchPacket:
    """Fetch grounded engine evidence from THREE sources in PARALLEL + merge it.

    Sources (run concurrently, each independently degrade-safe):
      1. shared_research HOT search (scraped passages + media),
      2. shared_research deep multi-agent research (premium / ``deep=True``),
      3. server5 entity-graph intel (company/investor signals).

    All under one wall-clock budget; whichever sources finish in time are merged,
    the rest are cancelled (degrade-safe — the collector packet always stands).
    A process-level circuit breaker skips the engine for a cooldown after repeated
    misses so a down engine never keeps adding latency (Plan gate G1/G2). The
    collector's own citations are never replaced (G3).

    Never raises into the pipeline.
    """
    if client is None:
        from app.services.v4.grounded_research_client import get_grounded_research_client

        client = get_grounded_research_client()
    if not getattr(client, "enabled", False):
        return packet
    if not _engine_circuit_ok():
        return packet

    # Compose a focused, real query from the deck topic + company/industry context.
    q = " ".join(
        p
        for p in [str(query or "").strip(), str(company_name or "").strip(), str(industry or "").strip()]
        if p
    ).strip()
    q = " ".join(q.split())
    if not q:
        return packet

    entity_q = (str(company_name or "").strip() or q)
    budget = float(getattr(settings, "GROUNDED_OVERALL_BUDGET_S", 75.0))

    # Build the parallel task set. Each coroutine is independently degrade-safe.
    labeled: list[tuple[str, Any]] = [
        ("search", client.search(q, mode="standard", depth="research")),
    ]
    if deep:
        labeled.append(("deep", client.deep_research(q, mode="deep")))
    if hasattr(client, "entity_intel"):
        labeled.append(("entity", client.entity_intel(entity_q, max_results=10)))

    tasks = {asyncio.ensure_future(coro): label for label, coro in labeled}
    results: list[Optional[GroundedResult]] = []
    entities: list[Any] = []
    try:
        done, pending = await asyncio.wait(tasks.keys(), timeout=max(5.0, budget))
        for fut in pending:
            fut.cancel()
        # Drain cancellations so no "task was destroyed" warnings leak.
        for fut in pending:
            try:
                await fut
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        for fut in done:
            label = tasks[fut]
            try:
                value = fut.result()
            except Exception as exc:  # noqa: BLE001 — per-source failure is non-fatal
                logger.info("grounded_enrich_source_failed", source=label, error=type(exc).__name__)
                continue
            if label == "entity":
                if value:
                    entities.extend(value)
            elif value is not None:
                results.append(value)
    except Exception as exc:  # belt-and-suspenders
        logger.info("grounded_enrich_failed", error=type(exc).__name__)
        return packet

    got_signal = any(r is not None and not r.is_empty for r in results) or bool(entities)
    _engine_circuit_record(hit=got_signal)
    if not got_signal:
        return packet
    return merge_grounded_into_packet(packet, results, entities=entities)


# ── Process-level circuit breaker (Plan gate G1: don't keep paying latency for a
# down/keyless engine). Pure in-process counters; resets on cooldown. ──
_CIRCUIT: dict[str, float] = {"misses": 0.0, "open_until": 0.0}
_CIRCUIT_MISS_THRESHOLD = 3
_CIRCUIT_COOLDOWN_S = 120.0


def _engine_circuit_ok() -> bool:
    import time as _time

    if _CIRCUIT["open_until"] and _time.monotonic() < _CIRCUIT["open_until"]:
        return False
    return True


def _engine_circuit_record(*, hit: bool) -> None:
    import time as _time

    if hit:
        _CIRCUIT["misses"] = 0.0
        _CIRCUIT["open_until"] = 0.0
        return
    _CIRCUIT["misses"] = _CIRCUIT.get("misses", 0.0) + 1
    if _CIRCUIT["misses"] >= _CIRCUIT_MISS_THRESHOLD:
        _CIRCUIT["open_until"] = _time.monotonic() + _CIRCUIT_COOLDOWN_S
        _CIRCUIT["misses"] = 0.0
        logger.info("grounded_engine_circuit_open", cooldown_s=_CIRCUIT_COOLDOWN_S)


__all__ = [
    "engine_result_to_citations",
    "merge_grounded_into_packet",
    "enrich_packet_with_engine",
]
