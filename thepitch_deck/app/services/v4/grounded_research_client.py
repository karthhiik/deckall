"""V4 Grounded Research Client (Part A1) — HELPER to the built-in research stack.

Calls the shared AI search engine (`shared_research_service`, :8010) and the
matchmaking/entity graph (`server5`, :8005) to ENRICH slide content generation
with live web search, deep multi-agent research, and REAL SCRAPED passages/media
(tables, charts, images) — not just compressed evidence.

Design contract (carried from the whole project):
  * ADDITIVE + flag-gated by ``NDS4_GROUNDED_RESEARCH_ENABLED`` (default OFF →
    every method is a no-op returning ``None``, so the deck pipeline is unchanged).
  * HELPER, never a fallback: callers MERGE this on top of the existing
    ``research_collector`` results; they never replace them.
  * Degrade-safe: any disabled feature / unreachable service / timeout / >=400 /
    transport error / parse error returns ``None`` (search/deep) or ``[]`` (entity).
    Never raises into the generation pipeline.
  * NO fabrication: every citation/passage/media item carries a real ``source_url``
    that the engine actually fetched; items without a usable URL are dropped.

Engine contracts (verified against the live code):
  * shared_research: ``POST {base}/api/research/search`` body
    ``{query, mode, depth, freshness?, domain?}`` → SearchResponse
    (answer, citations[], evidence[], snippets[], media[], providers_used[],
    confidence, source_count, status). ``depth="research"`` returns the scraped
    ``snippets`` (passages) + ``media`` (tables/charts/images).
  * shared_research: ``POST {base}/api/research/deep`` body ``{query, mode, depth}``
    → dict (answer, citations[], evidence[], snippets?, media?, providers_used[],
    source_count, confidence, status). Gated by SR_DEEP_ORCHESTRATOR_ENABLED on
    the engine (503 when off → we degrade to None).
  * server5: ``POST {base}/api/server5/search/entity`` body
    ``{query, role?, filters?, mode?, max_results, user_id?}`` (requires
    ``X-Internal-Token``) → {results[], degraded, reason, mode, latency_ms}.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

import httpx
import structlog

from app.config import settings

logger = structlog.get_logger(__name__)


# ─────────────────────────── structured result types ───────────────────────────


@dataclass
class GroundedCitation:
    """A clickable source the engine actually fetched."""
    source_url: str
    title: str = ""
    snippet: str = ""
    source_type: str = "web"
    confidence: float = 0.0
    published_at: Optional[str] = None


@dataclass
class GroundedEvidence:
    """A claim backed by a real fetched source."""
    claim: str
    evidence: str
    source_url: str
    source_type: str = "web"
    confidence: float = 0.0


@dataclass
class GroundedPassage:
    """A REAL scraped passage selected for synthesis (engine `GroundedSnippet`)."""
    source_url: str
    text: str
    title: str = ""
    source_type: str = "web"
    score: float = 0.0


@dataclass
class GroundedMedia:
    """A REAL scraped visual (table/chart/image/diagram) — engine `MediaItem`."""
    media_type: str
    source_url: str
    caption: str = ""
    extracted_data: Optional[dict[str, Any]] = None
    display_hint: str = "reference"
    confidence: float = 0.0


@dataclass
class GroundedEntity:
    """A server5 entity-graph result (person/company/investor)."""
    name: str
    source_url: str = ""
    entity_type: str = ""
    fields: dict[str, Any] = field(default_factory=dict)


@dataclass
class GroundedResult:
    """Aggregated grounded research for one query (engine search OR deep)."""
    query: str
    source: str  # "engine_search" | "engine_deep"
    answer: str = ""
    citations: list[GroundedCitation] = field(default_factory=list)
    evidence: list[GroundedEvidence] = field(default_factory=list)
    passages: list[GroundedPassage] = field(default_factory=list)  # SCRAPED text
    media: list[GroundedMedia] = field(default_factory=list)       # SCRAPED visuals
    providers_used: list[str] = field(default_factory=list)
    confidence: float = 0.0
    source_count: int = 0
    status: str = "ok"

    @property
    def is_empty(self) -> bool:
        """True when there is no usable grounded signal at all."""
        return not (
            self.answer.strip()
            or self.citations
            or self.evidence
            or self.passages
            or self.media
        )


def _s(value: Any, default: str = "") -> str:
    return value if isinstance(value, str) else default


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _is_http_url(value: Any) -> bool:
    return isinstance(value, str) and value.startswith(("http://", "https://"))


# ─────────────────────────── response parsers ───────────────────────────


def _parse_citations(raw: Any) -> list[GroundedCitation]:
    out: list[GroundedCitation] = []
    for c in raw or []:
        if not isinstance(c, Mapping):
            continue
        url = _s(c.get("source_url"))
        if not _is_http_url(url):
            continue
        out.append(
            GroundedCitation(
                source_url=url,
                title=_s(c.get("title")),
                snippet=_s(c.get("snippet")),
                source_type=_s(c.get("source_type"), "web"),
                confidence=_f(c.get("confidence")),
                published_at=_s(c.get("published_at")) or None,
            )
        )
    return out


def _parse_evidence(raw: Any) -> list[GroundedEvidence]:
    out: list[GroundedEvidence] = []
    for e in raw or []:
        if not isinstance(e, Mapping):
            continue
        url = _s(e.get("source_url"))
        claim = _s(e.get("claim"))
        body = _s(e.get("evidence"))
        if not _is_http_url(url) or not (claim or body):
            continue
        out.append(
            GroundedEvidence(
                claim=claim,
                evidence=body,
                source_url=url,
                source_type=_s(e.get("source_type"), "web"),
                confidence=_f(e.get("confidence")),
            )
        )
    return out


def _parse_passages(raw: Any) -> list[GroundedPassage]:
    """Engine `snippets` — the REAL scraped passages selected for synthesis."""
    out: list[GroundedPassage] = []
    for s in raw or []:
        if not isinstance(s, Mapping):
            continue
        url = _s(s.get("source_url"))
        text = _s(s.get("text"))
        if not _is_http_url(url) or not text.strip():
            continue
        out.append(
            GroundedPassage(
                source_url=url,
                text=text,
                title=_s(s.get("title")),
                source_type=_s(s.get("source_type"), "web"),
                score=_f(s.get("score")),
            )
        )
    return out


def _parse_media(raw: Any) -> list[GroundedMedia]:
    """Engine `media` — REAL scraped tables/charts/images traced to a source."""
    out: list[GroundedMedia] = []
    for m in raw or []:
        if not isinstance(m, Mapping):
            continue
        url = _s(m.get("source_url"))
        mtype = _s(m.get("media_type"))
        if not _is_http_url(url) or not mtype:
            continue
        ed = m.get("extracted_data")
        out.append(
            GroundedMedia(
                media_type=mtype,
                source_url=url,
                caption=_s(m.get("caption")),
                extracted_data=ed if isinstance(ed, Mapping) else None,
                display_hint=_s(m.get("display_hint"), "reference"),
                confidence=_f(m.get("confidence")),
            )
        )
    return out


def _result_from_payload(query: str, source: str, data: Mapping[str, Any]) -> GroundedResult:
    """Build a GroundedResult from a SearchResponse / deep-research dict (shared shape)."""
    providers = data.get("providers_used")
    return GroundedResult(
        query=query,
        source=source,
        answer=_s(data.get("answer")),
        citations=_parse_citations(data.get("citations")),
        evidence=_parse_evidence(data.get("evidence")),
        passages=_parse_passages(data.get("snippets")),
        media=_parse_media(data.get("media")),
        providers_used=[p for p in (providers or []) if isinstance(p, str)],
        confidence=_f(data.get("confidence")),
        source_count=int(data.get("source_count") or 0),
        status=_s(data.get("status"), "ok"),
    )


def _parse_entities(raw: Any) -> list[GroundedEntity]:
    out: list[GroundedEntity] = []
    for r in raw or []:
        if not isinstance(r, Mapping):
            continue
        name = _s(r.get("name") or r.get("title") or r.get("display_name"))
        if not name:
            continue
        url = _s(r.get("source_url") or r.get("url") or r.get("profile_url"))
        out.append(
            GroundedEntity(
                name=name,
                source_url=url if _is_http_url(url) else "",
                entity_type=_s(r.get("entity_type") or r.get("type") or r.get("role")),
                fields={k: v for k, v in r.items() if k not in {"name", "source_url"}},
            )
        )
    return out


# ─────────────────────────── client ───────────────────────────


class GroundedResearchClient:
    """Async client to the shared AI search engine + server5 entity graph.

    Stateless and cheap to construct; opens a short-lived ``httpx.AsyncClient``
    per call so it is safe to use from Celery tasks and the async pipeline alike.
    """

    def __init__(
        self,
        *,
        engine_base_url: Optional[str] = None,
        server5_base_url: Optional[str] = None,
        engine_token: Optional[str] = None,
        server5_token: Optional[str] = None,
        enabled: Optional[bool] = None,
    ) -> None:
        self.engine_base = (engine_base_url or settings.SHARED_RESEARCH_BASE_URL or "").rstrip("/")
        self.server5_base = (server5_base_url or settings.SERVER5_BASE_URL or "").rstrip("/")
        self.engine_token = engine_token if engine_token is not None else (settings.SHARED_RESEARCH_INTERNAL_TOKEN or "")
        self.server5_token = server5_token if server5_token is not None else (settings.SERVER5_INTERNAL_TOKEN or settings.SERVER1_INTERNAL_TOKEN or "")
        self._enabled = bool(getattr(settings, "NDS4_GROUNDED_RESEARCH_ENABLED", False)) if enabled is None else bool(enabled)

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _headers(self, token: str) -> dict[str, str]:
        headers = {"User-Agent": "newdeckserver4/1.0", "Content-Type": "application/json"}
        if token:
            headers["X-Internal-Token"] = token
        return headers

    async def search(
        self,
        query: str,
        *,
        mode: str = "standard",
        depth: str = "research",
        freshness: Optional[str] = None,
        domain: Optional[str] = None,
    ) -> Optional[GroundedResult]:
        """HOT grounded search. ``depth="research"`` returns scraped passages + media.

        Returns ``None`` when disabled, mis-configured, or on any failure.
        """
        q = (query or "").strip()
        if not self._enabled or not self.engine_base or not q:
            return None
        payload: dict[str, Any] = {
            "query": q,
            "mode": mode if mode in ("quick", "standard", "deep") else "standard",
            "depth": depth if depth in ("hot", "research") else "research",
        }
        if freshness:
            payload["freshness"] = freshness
        if domain:
            payload["domain"] = domain
        data = await self._post_json(
            f"{self.engine_base}/api/research/search",
            payload,
            token=self.engine_token,
            timeout=float(getattr(settings, "GROUNDED_SEARCH_TIMEOUT_S", 30.0)),
            label="engine_search",
        )
        if not isinstance(data, Mapping):
            return None
        result = _result_from_payload(q, "engine_search", data)
        return None if result.is_empty else result

    async def deep_research(
        self,
        query: str,
        *,
        mode: str = "deep",
        depth: str = "research",
    ) -> Optional[GroundedResult]:
        """Synchronous multi-agent deep research (engine SR_DEEP_ORCHESTRATOR_ENABLED)."""
        q = (query or "").strip()
        if not self._enabled or not self.engine_base or not q:
            return None
        payload = {
            "query": q,
            "mode": mode if mode in ("quick", "standard", "deep") else "deep",
            "depth": depth if depth in ("hot", "research") else "research",
        }
        data = await self._post_json(
            f"{self.engine_base}/api/research/deep",
            payload,
            token=self.engine_token,
            timeout=float(getattr(settings, "GROUNDED_DEEP_TIMEOUT_S", 60.0)),
            label="engine_deep",
        )
        if not isinstance(data, Mapping):
            return None
        result = _result_from_payload(q, "engine_deep", data)
        return None if result.is_empty else result

    async def entity_intel(
        self,
        query: str,
        *,
        role: Optional[str] = None,
        max_results: int = 10,
        user_id: Optional[str] = None,
    ) -> list[GroundedEntity]:
        """server5 entity-graph search (people/company/investor). ``[]`` on failure."""
        q = (query or "").strip()
        if not self._enabled or not self.server5_base or not q:
            return []
        payload: dict[str, Any] = {
            "query": q,
            "max_results": max(1, min(int(max_results or 10), 50)),
        }
        if role:
            payload["role"] = role
        if user_id:
            payload["user_id"] = user_id
        data = await self._post_json(
            f"{self.server5_base}/api/server5/search/entity",
            payload,
            token=self.server5_token,
            timeout=float(getattr(settings, "GROUNDED_ENTITY_TIMEOUT_S", 20.0)),
            label="server5_entity",
        )
        if not isinstance(data, Mapping):
            return []
        return _parse_entities(data.get("results"))

    async def _post_json(
        self,
        url: str,
        payload: Mapping[str, Any],
        *,
        token: str,
        timeout: float,
        label: str,
    ) -> Optional[Any]:
        """POST JSON and return the decoded body, or ``None`` on any failure."""
        try:
            async with httpx.AsyncClient(timeout=timeout, headers=self._headers(token)) as client:
                resp = await client.post(url, json=dict(payload))
            if resp.status_code >= 400:
                logger.info("grounded_research.request_failed", label=label, status=resp.status_code)
                return None
            return resp.json()
        except httpx.HTTPError as exc:
            logger.info("grounded_research.unreachable", label=label, error=type(exc).__name__)
            return None
        except (ValueError, TypeError) as exc:  # JSON decode / shape error
            logger.info("grounded_research.decode_failed", label=label, error=type(exc).__name__)
            return None


def get_grounded_research_client() -> GroundedResearchClient:
    """Construct a client from settings (flag-gated; cheap, stateless)."""
    return GroundedResearchClient()


__all__ = [
    "GroundedResearchClient",
    "get_grounded_research_client",
    "GroundedResult",
    "GroundedCitation",
    "GroundedEvidence",
    "GroundedPassage",
    "GroundedMedia",
    "GroundedEntity",
]
