"""
V4 Content Pipeline — Orchestrates the full slide generation process.

This is the single entry point called by the V4 generation router.
It orchestrates:
  1. Conversational Q&A pre-flight (standard mode, low-richness inputs)
  2. Company pre-flight signals extraction
  3. Deep research collection
  4. resolution
  5. Skeleton planning (Skeleton-of-Thought)
  6. Parallel slide writing
  7. Quality critic evaluation
  8. Slide compilation (JSX/design-token resolved)

Returns a PipelineResult dataclass consumed by the router for MongoDB
persistence and WebSocket progress emission.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

import structlog

from app.services.v4.skeleton_planner import SkeletonPlanner, DeckSkeleton, SlideSkeleton
from app.services.v4.parallel_writer import ParallelWriter, GeneratedSlide
from app.services.v4.slide_compiler import compile_slides
from app.services.v4.critic_engine import CriticEngine, CriticReport
from app.services.v4.research_collector import ResearchCollector, ResearchPacket
from app.services.v4.design_resolver import resolve_design_tokens
from app.services.v4.design_director import DesignDirector
from app.services.v4.deck_contracts import attach_generation_contract, build_deck_health
from app.services.v4.image_generator import generate_images as run_image_generation
from app.services.v4.production_quality_gate import attach_production_quality_gate
from app.services.v4.visual_decider import decide_visual
from app.services.v4.visual_contract import apply_visual_contract, image_requirement_for_slide
from app.services.v4.visual_rhythm import apply_visual_rhythm

logger = structlog.get_logger(__name__)

# Type alias for the progress callback
ProgressCallback = Callable[[str, Dict[str, Any]], Awaitable[None]]

# Keep realtime-side enrichment from blocking slide generation. Tests assert
# this budget stays below the UI progress threshold.
TEAM_RESOLUTION_TIMEOUT_S = 0.6


def _citation_attr(citation: Any, field: str, default: Any = "") -> Any:
    if isinstance(citation, dict):
        return citation.get(field, default)
    return getattr(citation, field, default)


def _keyword_set(*parts: Any) -> set[str]:
    import re

    stopwords = {
        "about", "above", "after", "again", "against", "being", "between",
        "could", "every", "from", "have", "into", "more", "only", "over",
        "that", "their", "there", "these", "this", "those", "through",
        "under", "with", "without", "your", "the", "and", "for", "are",
        "was", "were", "will", "can", "our", "out", "why", "how",
    }
    tokens: set[str] = set()
    for part in parts:
        if part is None:
            continue
        if isinstance(part, (list, tuple, set)):
            tokens.update(_keyword_set(*part))
            continue
        if isinstance(part, dict):
            tokens.update(_keyword_set(*part.values()))
            continue
        for token in re.findall(r"[a-zA-Z][a-zA-Z0-9_'-]{2,}", str(part).lower()):
            normalized = token.strip("_'-")
            if len(normalized) >= 4 and normalized not in stopwords:
                tokens.add(normalized)
    return tokens


def _slide_has_citation(slide: GeneratedSlide) -> bool:
    return bool(getattr(slide, "citations", None) or getattr(slide, "links", None))


def _slide_has_content(slide: GeneratedSlide) -> bool:
    fields = (
        "headline",
        "subheadline",
        "body",
        "bullets",
        "stat_blocks",
        "quote",
        "chart",
        "table",
        "timeline",
        "comparison",
        "diagram",
    )
    return any(getattr(slide, field_name, None) not in (None, "", [], {}) for field_name in fields)


def _citation_payload(citation: Any, *, slide: GeneratedSlide, rank: int) -> dict[str, Any]:
    title = str(_citation_attr(citation, "title", "") or "").strip()
    url = str(_citation_attr(citation, "url", "") or "").strip()
    source = str(_citation_attr(citation, "source", "") or "").strip()
    snippet = str(_citation_attr(citation, "snippet", "") or "").strip()
    return {
        "title": title[:240],
        "url": url[:500],
        "source": source[:120],
        "snippet": snippet[:360],
        "claim": f"Research source matched to {slide.intent or 'slide'} slide",
        "source_index": rank,
        "backfilled_from_research": True,
    }


def _rank_citations_for_slide(slide: GeneratedSlide, citations: list[Any]) -> list[dict[str, Any]]:
    slide_terms = _keyword_set(
        slide.intent,
        slide.headline,
        slide.subheadline,
        slide.body,
        slide.bullets,
        slide.stat_blocks,
        slide.chart,
        slide.table,
        slide.timeline,
        slide.comparison,
    )
    ranked: list[tuple[int, float, int, Any]] = []
    for index, citation in enumerate(citations):
        url = str(_citation_attr(citation, "url", "") or "").strip()
        if not url:
            continue
        haystack = " ".join(
            str(_citation_attr(citation, field, "") or "")
            for field in ("title", "snippet", "source", "url")
        ).lower()
        overlap = sum(1 for term in slide_terms if term in haystack)
        if overlap <= 0:
            continue
        authority = float(_citation_attr(citation, "rank_score", 0.0) or 0.0)
        if authority <= 0:
            authority = float(_citation_attr(citation, "source_authority", 0.0) or 0.0)
        ranked.append((overlap, authority, -index, citation))
    ranked.sort(reverse=True)
    return [
        _citation_payload(citation, slide=slide, rank=abs(index))
        for _, _, index, citation in ranked[:2]
    ]


def _backfill_critical_slide_citations(
    slides: list[GeneratedSlide],
    research: ResearchPacket,
) -> int:
    """Attach real collected citations to critical slides that lack sources.

    This does not invent evidence and it does not mark unsupported hard facts as
    verified. It only reuses citations already returned by the research stage
    when those citations share terms with the slide intent/content. If no
    relevant citation exists, the citation guard remains free to block export.
    """
    from app.services.v4.provenance_guard import CRITICAL_INTENTS

    try:
        candidates = list(research.top_citations(24))
    except Exception:
        candidates = list(getattr(research, "citations", []) or []) + list(getattr(research, "news_citations", []) or [])

    unique: list[Any] = []
    seen_urls: set[str] = set()
    for citation in candidates:
        url = str(_citation_attr(citation, "url", "") or "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        unique.append(citation)

    if not unique:
        return 0

    changed = 0
    for slide in slides:
        intent = str(getattr(slide, "intent", "") or "").lower().strip()
        if intent not in CRITICAL_INTENTS:
            continue
        if _slide_has_citation(slide) or not _slide_has_content(slide):
            continue
        if bool(getattr(slide, "requires_user_input", False)):
            continue
        matched = _rank_citations_for_slide(slide, unique)
        if not matched:
            continue
        slide.citations = list(getattr(slide, "citations", []) or []) + matched
        raw = slide.raw if isinstance(getattr(slide, "raw", None), dict) else {}
        provenance = raw.setdefault("provenance", {})
        provenance["citation_backfilled_from_research"] = True
        provenance["citation_backfill_count"] = len(matched)
        slide.raw = raw
        changed += 1
    return changed


# ── Pipeline Result ───────────────────────────────────────────────
@dataclass
class PipelineResult:
    """Result object returned by V4ContentPipeline.generate().

    The generation_v4 router accesses every field by attribute, so all
    fields must be present even when empty/default.

    Trust layer data (Group 1) is attached as trust_data after the trust
    layer stage runs. The structure is:
      - fact_ledger: dict (FactLedger.to_doc())
      - provenance_labels: dict[int, dict[str, str]] (slide_index -> {field: label})
      - provenance_summary: dict[str, int]
      - citation_verdict: dict (CitationVerdict.to_dict())
    """
    slides: list[GeneratedSlide]
    deck_title: str
    narrative_arc: str
    skeleton: DeckSkeleton
    research: ResearchPacket
    mode: str
    critic: CriticReport
    duration_ms: int
    generation_id: str
    design_tokens: dict[str, Any]
    compiled_slides: list[dict[str, Any]]
    design_system: Optional[dict[str, Any]] = None
    brand_kit: Optional[dict[str, Any]] = None
    trust_data: Optional[dict[str, Any]] = None
    design_verdict: Optional[dict[str, Any]] = None
    production_quality_gate: Optional[dict[str, Any]] = None
    deck_spec: Optional[dict[str, Any]] = None
    deck_health: Optional[dict[str, Any]] = None
    image_manifest: Optional[dict[str, Any]] = None
    count_contract: Optional[dict[str, Any]] = None
    deck_visual_rhythm: Optional[dict[str, Any]] = None
    deck_grade: Optional[dict[str, Any]] = None
    self_correction: Optional[dict[str, Any]] = None


# ── Redis Progress Emitter ────────────────────────────────────────

def make_redis_progress_emitter(project_id: str) -> ProgressCallback:
    """Create a progress callback that publishes to Redis pub/sub and
    appends to a progress log list for late-joining WebSocket clients.

    Matches the channel naming convention used by the v4_progress WebSocket
    handler: ``v4:progress:{project_id}``.
    """
    async def _emit(stage: str, payload: Dict[str, Any]) -> None:
        try:
            from app.utils.rate_limiter import get_redis
            r = await get_redis()
            if r is None:
                return
            event = {
                "stage": stage,
                "payload": payload,
                "ts": datetime.now(timezone.utc).isoformat(),
            }
            event_json = json.dumps(event, default=str)
            # Publish to the live channel (consumed by WS handler)
            await r.publish(f"v4:progress:{project_id}", event_json)
            # Append to the log list (consumed by polling fallback)
            await r.rpush(f"v4:progress_log:{project_id}", event_json)
            # Auto-expire the log after 2 hours
            await r.expire(f"v4:progress_log:{project_id}", 7200)
        except Exception as e:
            logger.warning("redis_progress_emit_failed", error=str(e)[:200])

    return _emit


# ── V4 Content Pipeline ──────────────────────────────────────────

class V4ContentPipeline:
    """Main content pipeline for V4 slide generation.

    Orchestrates: research → skeleton → parallel-write → critic → compile.
    Emits progress events at each stage via the provided callback.
    """

    def __init__(self) -> None:
        self.planner = SkeletonPlanner()
        self.writer = ParallelWriter()
        self.critic = CriticEngine()
        self.design_director = DesignDirector()

    async def generate(
        self,
        *,
        project_id: str,
        user_id: str,
        user_query: str,
        analysis: Dict[str, Any],
        mode: str,
        purpose: str,
        industry: Optional[str] = None,
        company_name: Optional[str] = None,
        user_slide_types: Optional[List[str]] = None,
        target_slide_count: Optional[int] = None,
        company_icon_url: Optional[str] = None,
        generate_images: bool = False,
        design_profile: Optional[Dict[str, Any]] = None,
        structured_context: Optional[Dict[str, Any]] = None,
        progress: Optional[ProgressCallback] = None,
    ) -> PipelineResult:
        """Run the full V4 generation pipeline.

        Args:
            project_id: Unique project identifier.
            user_id: Authenticated user ID.
            user_query: The user's presentation prompt.
            analysis: Serialized InputAnalysisResult dict.
            mode: 'standard' or 'premium'.
            purpose: Presentation purpose (pitch_deck, custom, etc.).
            industry: Detected or user-provided industry.
            company_name: Detected or user-provided company name.
            user_slide_types: Premium user-selected slide type order.
            target_slide_count: Desired number of slides.
            company_icon_url: URL of uploaded company icon (premium).
            generate_images: Whether to resolve image-required slides before compile.
            design_profile: User's design preferences (theme, brand).
            structured_context: Premium structured input data.
            progress: Async callback for emitting progress events.

        Returns:
            PipelineResult with all data the router needs.
        """
        start_time = time.monotonic()
        generation_id = str(uuid.uuid4())[:12]

        async def emit(stage: str, payload: Dict[str, Any]) -> None:
            if progress:
                try:
                    await progress(stage, payload)
                except Exception:
                    pass

        try:
            # ──────────────────────────────────────────────────────────
            # Stage 0.5: Conversational Q&A (standard mode only)
            # ──────────────────────────────────────────────────────────
            if mode == "standard":
                richness = analysis.get("input_richness_score", 1.0)
                if richness < 0.7:
                    await self._conversational_qa(
                        project_id=project_id,
                        analysis=analysis,
                        emit=emit,
                    )

            # ──────────────────────────────────────────────────────────
            # Stage 1: Company pre-flight (extract signals from website)
            # ──────────────────────────────────────────────────────────
            await emit("stage_start", {"stage": "company_preflight"})
            company_signals: Dict[str, Any] = {}
            try:
                from app.services.v4.company_preflight import extract_company_signals, run_preflight
                preflight_analysis = dict(analysis or {})
                if company_name:
                    preflight_analysis["detected_company_name"] = company_name
                entities = list(preflight_analysis.get("entities") or [])
                if isinstance(structured_context, dict):
                    company_ctx = structured_context.get("company")
                    if isinstance(company_ctx, dict):
                        for key in ("website", "website_url", "url", "company_url"):
                            value = company_ctx.get(key)
                            if value:
                                entities.append({"value": str(value)})
                    for key in ("website", "website_url", "url", "company_url"):
                        value = structured_context.get(key)
                        if value:
                            entities.append({"value": str(value)})
                if entities:
                    preflight_analysis["entities"] = entities
                preflight_name, preflight_url = extract_company_signals(
                    user_query=user_query,
                    analysis=preflight_analysis,
                )
                company_signals = await run_preflight(
                    name=preflight_name or company_name,
                    url=preflight_url,
                    mode=mode,
                    user_query=user_query,
                )
            except Exception as e:
                logger.warning("company_preflight_failed", error=str(e)[:200])
            await emit("stage_complete", {"stage": "company_preflight"})

            # ──────────────────────────────────────────────────────────
            # Stage 2: Research collection
            # ──────────────────────────────────────────────────────────
            await emit("stage_start", {"stage": "research"})
            collector = ResearchCollector()
            research = await collector.collect(
                query=user_query,
                industry=industry,
                company_name=company_name,
                mode=mode,
                purpose=purpose,
            )

            # A3 (additive, flag-gated): enrich the collector's packet with the shared
            # AI search engine as a HELPER — live web search + deep research + REAL
            # scraped passages/media, merged on top (never replacing). Flag OFF (default)
            # → no call, byte-identical behavior. Degrade-safe: any failure keeps the
            # collector's packet exactly as-is.
            try:
                from app.config import settings as _settings

                _grounded_on = bool(getattr(_settings, "NDS4_GROUNDED_RESEARCH_ENABLED", False))
            except Exception:
                _grounded_on = False
            if _grounded_on:
                try:
                    from app.services.v4.grounded_research_merge import enrich_packet_with_engine

                    research = await enrich_packet_with_engine(
                        research,
                        query=user_query,
                        company_name=company_name,
                        industry=industry,
                        deep=(mode == "premium"),
                    )
                except Exception as e:  # never block generation on the helper
                    logger.warning("grounded_enrich_skipped", error=str(e)[:200])

            await emit("stage_complete", {"stage": "research"})
            logger.info(
                "v4_research_complete",
                project_id=project_id,
                citations=len(research.citations),
                news=len(research.news_citations),
                duration_ms=research.duration_ms,
            )

            # ──────────────────────────────────────────────────────────
            # Stage 3: resolution
            # ──────────────────────────────────────────────────────────
            resolved_tokens = resolve_design_tokens(
                design_profile=design_profile,
                purpose=purpose,
                industry=industry,
                mode=mode,
            )
            design_tokens_dict = resolved_tokens.to_dict()

            # ──────────────────────────────────────────────────────────
            # Stage 4: Skeleton planning
            # ──────────────────────────────────────────────────────────
            await emit("stage_start", {"stage": "skeleton"})
            planner_template_id = None
            if isinstance(structured_context, dict):
                planner_template_id = structured_context.get("template_id")
            if isinstance(design_profile, dict):
                planner_template_id = planner_template_id or design_profile.get("template_id")
            skeleton = await self.planner.plan(
                project_id=project_id,
                user_query=user_query,
                research=research,
                slide_count=target_slide_count,
                narrative_arc=purpose if purpose != "custom" else "investor_pitch",
                structured_context=structured_context,
                template_id=planner_template_id,
            )

            # Apply user-selected slide types for premium mode
            if user_slide_types and skeleton:
                skeleton = self._reorder_skeleton(skeleton, user_slide_types)

            effective_target_count = int(
                target_slide_count
                or getattr(skeleton, "target_slide_count", None)
                or len(skeleton.slides)
                or 0
            )
            if effective_target_count and len(skeleton.slides) != effective_target_count:
                skeleton = self._normalize_skeleton_count(skeleton, effective_target_count)
            self._assert_slide_count(
                stage="skeleton",
                target_count=effective_target_count,
                actual_count=len(skeleton.slides),
            )

            await emit("skeleton_ready", {
                "slides": [
                    {
                        "index": s.index,
                        "intent": s.intent,
                        "headline_target": s.headline_target,
                    }
                    for s in skeleton.slides
                ],
            })
            await emit("stage_complete", {"stage": "skeleton"})
            logger.info(
                "v4_skeleton_complete",
                project_id=project_id,
                n_slides=len(skeleton.slides),
                title=skeleton.title[:80],
            )

            # ──────────────────────────────────────────────────────────
            # Stage 5: Parallel slide writing
            # ──────────────────────────────────────────────────────────
            await emit("stage_start", {
                "stage": "writers",
                "n_slides": len(skeleton.slides),
            })

            async def _on_slide_done(slide: GeneratedSlide) -> None:
                """Callback for each drafted slide — emit live progress.

                Quick Win #4: Streaming slide-by-slide rendering.
                Carries enough content for the frontend to render a live
                slide-by-slide stream (one card lights up per finished
                slide) instead of waiting for all slides to complete.
                Includes full text content so the frontend can show a
                real preview, not just a placeholder skeleton.
                """
                # Gather bullet text for preview
                bullet_texts = []
                for b in (getattr(slide, "bullets", []) or []):
                    if isinstance(b, str):
                        bullet_texts.append(b[:120])
                    elif isinstance(b, dict):
                        text = b.get("label") or b.get("title") or b.get("text") or ""
                        bullet_texts.append(str(text)[:120])

                await emit("slide_drafted", {
                    "index": slide.index,
                    "intent": slide.intent,
                    "headline": slide.headline,
                    "subheadline": getattr(slide, "subheadline", "") or "",
                    "body": (getattr(slide, "body", "") or "")[:300],
                    "bullets": bullet_texts[:6],
                    "layout": slide.layout,
                    "bullet_count": len(getattr(slide, "bullets", []) or []),
                    "has_chart": bool(getattr(slide, "chart", None)),
                    "has_image": bool(getattr(slide, "image_url", None)),
                    "has_stats": bool(getattr(slide, "stat_blocks", None)),
                    "speaker_notes_preview": (getattr(slide, "speaker_notes", "") or "")[:150],
                })

            slides = await self.writer.write_all(
                skeleton=skeleton,
                research=research,
                mode=mode,
                purpose=purpose,
                design_tokens=design_tokens_dict,
                structured_context=structured_context,
                on_slide_done=_on_slide_done,
            )
            self._assert_slide_count(
                stage="writers",
                target_count=effective_target_count,
                actual_count=len(slides),
            )
            self._ensure_visual_decisions(slides)
            await emit("visual_decisions_ready", {
                "slide_count": len(slides),
                "image_required": sum(
                    1
                    for s in slides
                    if isinstance(s.render_decision, dict)
                    and str(s.render_decision.get("modality") or "").lower() == "image"
                ),
            })

            # Stamp company icon on title and team slides
            if company_icon_url:
                for s in slides:
                    if s.intent in {"title", "team"}:
                        s.company_icon_url = company_icon_url

            await emit("stage_complete", {"stage": "writers"})
            logger.info(
                "v4_writers_complete",
                project_id=project_id,
                n_slides=len(slides),
            )

            # ──────────────────────────────────────────────────────────
            # Stage 5.2: Half-Generation Recovery — detect and fix broken
            # slides before they reach the critic/compiler. Targeted
            # regeneration of only unhealthy slides (up to 2 retries each).
            # ──────────────────────────────────────────────────────────
            async def _regen_slide(index: int, instruction: str | None) -> GeneratedSlide | None:
                """Regenerate a single slide using the parallel writer.

                Shared by Half-Generation Recovery (structural repair) and the
                Self-Correction loop (content-quality repair). The optional
                `instruction` is passed through as planner guidance so the
                writer knows exactly what to fix.
                """
                target_skeleton = None
                for sk in skeleton.slides:
                    if sk.index == index:
                        target_skeleton = sk
                        break
                if not target_skeleton:
                    return None
                from app.services.v4.skeleton_planner import DeckSkeleton
                mini_skeleton = DeckSkeleton(
                    project_id=project_id,
                    title=skeleton.title,
                    narrative_arc=skeleton.narrative_arc,
                    slides=[target_skeleton],
                    target_slide_count=1,
                )
                regen_results = await self.writer.write_all(
                    skeleton=mini_skeleton,
                    research=research,
                    mode=mode,
                    purpose=purpose,
                    design_tokens=design_tokens_dict,
                    structured_context=structured_context,
                    regen_instruction=instruction,
                )
                return regen_results[0] if regen_results else None

            try:
                from app.services.v4.half_generation_recovery import (
                    HalfGenerationRecovery,
                    create_fallback_slide,
                )

                recovery = HalfGenerationRecovery(regenerate_slide=_regen_slide)
                recovery_results = await recovery.recover_deck(
                    slides=slides,
                    project_id=project_id,
                    max_concurrent=3,
                )

                if recovery_results:
                    recovered_count = sum(1 for r in recovery_results if r.success)
                    failed_count = sum(1 for r in recovery_results if not r.success)

                    # Swap recovered slides into the main list
                    for result in recovery_results:
                        if result.success and result.recovered_slide:
                            slides[result.slide_index] = result.recovered_slide
                        elif not result.success:
                            # Use fallback slide for unrecoverable ones
                            original = slides[result.slide_index]
                            slides[result.slide_index] = create_fallback_slide(
                                index=result.slide_index,
                                intent=original.intent or "content",
                                headline=original.headline or "",
                            )

                    await emit("recovery_complete", {
                        "recovered": recovered_count,
                        "failed": failed_count,
                        "stats": recovery.get_recovery_stats(project_id),
                    })
                    logger.info(
                        "v4_recovery_complete",
                        project_id=project_id,
                        recovered=recovered_count,
                        failed=failed_count,
                    )
            except Exception as recovery_err:
                # Recovery is best-effort — never block the pipeline
                logger.warning(
                    "v4_recovery_failed",
                    project_id=project_id,
                    error=str(recovery_err)[:200],
                )

            # ──────────────────────────────────────────────────────────
            # Stage 5.2: Headline Quality Gate — reject template/generic/
            # contaminated headlines (the "Our Unique Value Proposition"
            # failure) and regenerate them with targeted fixes through the
            # existing writer. Best-effort; never blocks the pipeline.
            # ──────────────────────────────────────────────────────────
            try:
                from app.services.v4.headline_quality_gate import (
                    run_headline_gate, build_regeneration_instruction,
                )
                _failed_idx, _hl_results = run_headline_gate(
                    slides, company_name=company_name or "", industry=industry or "",
                )
                _hl_fixed = 0
                for _pos, _res in enumerate(_hl_results):
                    if getattr(_res, "must_regenerate", False):
                        _new = await _regen_slide(_pos, build_regeneration_instruction(_res))
                        if _new is not None:
                            slides[_pos] = _new
                            _hl_fixed += 1
                if _hl_fixed:
                    await emit("headline_gate_fixed", {"count": _hl_fixed})
                logger.info(
                    "v4_headline_gate", project_id=project_id,
                    flagged=len(_failed_idx), regenerated=_hl_fixed,
                )
            except Exception as _hl_err:
                logger.warning("v4_headline_gate_failed", project_id=project_id, error=str(_hl_err)[:200])

            # ──────────────────────────────────────────────────────────
            # Stage 5.25: Hallucination Guard — scan for fabricated stats,
            # placeholders ($X / TBD / [..]), and instruction leakage. Scan +
            # log (non-mutating); flags surface in telemetry. Best-effort.
            # ──────────────────────────────────────────────────────────
            try:
                from app.services.v4.hallucination_guard import scan_slide
                _halluc_flagged = 0
                for _sl in slides:
                    _sd = None
                    if hasattr(_sl, "to_dict"):
                        try:
                            _sd = _sl.to_dict()
                        except Exception:
                            _sd = None
                    if _sd is None:
                        _sd = {
                            "headline": getattr(_sl, "headline", "") or "",
                            "subheadline": getattr(_sl, "subheadline", "") or "",
                            "bullets": getattr(_sl, "bullets", None) or [],
                            "body": getattr(_sl, "body", "") or "",
                        }
                    try:
                        _gres = scan_slide(_sd, getattr(_sl, "intent", "") or "")
                        if not getattr(_gres, "clean", True):
                            _halluc_flagged += 1
                    except Exception:
                        continue
                if _halluc_flagged:
                    await emit("hallucination_flags", {"slides_flagged": _halluc_flagged})
                logger.info("v4_hallucination_guard", project_id=project_id, slides_flagged=_halluc_flagged)
            except Exception as _hz_err:
                logger.warning("v4_hallucination_guard_failed", project_id=project_id, error=str(_hz_err)[:200])

            # ──────────────────────────────────────────────────────────
            # Stage 5.3: Self-Correction — grade each slide on the
            # evidence-based content rubric and regenerate the weakest ones
            # with targeted, grader-driven fixes. Monotonic: a rewrite is kept
            # only if it scores higher. Best-effort; never blocks the pipeline.
            # ──────────────────────────────────────────────────────────
            self_correction_doc: Optional[Dict[str, Any]] = None
            try:
                from app.services.v4.self_correction import self_correct_deck
                slides, sc_report = await self_correct_deck(
                    slides, _regen_slide, emit=emit,
                )
                self_correction_doc = sc_report.to_dict()
                await emit("self_correction_complete", {
                    "attempted": sc_report.attempted,
                    "accepted": sc_report.accepted,
                    "avg_before": round(sc_report.avg_before, 1),
                    "avg_after": round(sc_report.avg_after, 1),
                })
                logger.info(
                    "v4_self_correction_complete",
                    project_id=project_id,
                    attempted=sc_report.attempted,
                    accepted=sc_report.accepted,
                    avg_before=round(sc_report.avg_before, 1),
                    avg_after=round(sc_report.avg_after, 1),
                )
            except Exception as sc_err:
                logger.warning("v4_self_correction_failed", project_id=project_id, error=str(sc_err)[:200])

            # ──────────────────────────────────────────────────────────
            # Stage 5.5: Visual design direction.
            # Writer output stays content-only; the director adds style family,
            # background layers, layout rhythm, animation hints, and model
            # telemetry before compiler/runtime rendering.
            await emit("stage_start", {"stage": "design_director"})
            _director_template_id = None
            if isinstance(structured_context, dict):
                _director_template_id = structured_context.get("template_id")
            if isinstance(design_profile, dict):
                _director_template_id = _director_template_id or design_profile.get("template_id")
            try:
                slides = await self.design_director.direct_slides(
                    slides=slides,
                    design_tokens=design_tokens_dict,
                    deck_purpose=purpose,
                    deck_title=skeleton.title,
                    template_id=_director_template_id,
                    mode=mode,
                    project_id=project_id,
                )
                status_counts: Dict[str, int] = {}
                model_counts: Dict[str, int] = {}
                for slide in slides:
                    params = slide.layout_params if isinstance(slide.layout_params, dict) else {}
                    status = str(params.get("director_status") or "unknown")
                    model = str(params.get("design_model_used") or "unknown")
                    status_counts[status] = status_counts.get(status, 0) + 1
                    model_counts[model] = model_counts.get(model, 0) + 1
                await emit("design_director_ready", {
                    "slide_count": len(slides),
                    "status_counts": status_counts,
                    "model_counts": model_counts,
                    "style_family_id": (
                        slides[0].layout_params.get("style_family_id")
                        if slides and isinstance(slides[0].layout_params, dict)
                        else None
                    ),
                })
                logger.info(
                    "v4_design_director_complete",
                    project_id=project_id,
                    slide_count=len(slides),
                    status_counts=status_counts,
                    model_counts=model_counts,
                )
            except Exception as de:
                logger.warning("v4_design_director_failed", project_id=project_id, error=str(de)[:200])
            await emit("stage_complete", {"stage": "design_director"})

            # Stage 5.6: Visual Contract v2.
            # This deterministic pass is the authority that prevents invalid
            # combinations such as generated foreground imagery stacked above
            # code-rendered diagrams. Kimi can suggest style; the contract
            # decides what is safe to render and export.
            deck_visual_rhythm_doc: Optional[Dict[str, Any]] = None
            try:
                contract_counts: Dict[str, int] = {}
                contract_errors = 0
                for slide in slides:
                    contract = apply_visual_contract(slide, source="post_design_director")
                    primary = str(contract.get("primary_visual_kind") or "none")
                    contract_counts[primary] = contract_counts.get(primary, 0) + 1
                    contract_errors += len(contract.get("errors") or [])
                deck_visual_rhythm_doc = apply_visual_rhythm(slides)
                await emit("visual_contract_ready", {
                    "slide_count": len(slides),
                    "primary_counts": contract_counts,
                    "contract_errors": contract_errors,
                    "rhythm_status": deck_visual_rhythm_doc.get("status"),
                })
            except Exception as ve:
                logger.warning("v4_visual_contract_failed", project_id=project_id, error=str(ve)[:200])
            await emit("stage_complete", {"stage": "visual_contract"})

            # Stage 6: Critic evaluation
            # ──────────────────────────────────────────────────────────
            await emit("stage_start", {"stage": "critic"})
            critic_report = await self.critic.evaluate(
                slides=slides,
                skeleton=skeleton,
                research=research,
                mode=mode,
            )
            await emit("stage_complete", {"stage": "critic"})
            logger.info(
                "v4_critic_complete",
                project_id=project_id,
                overall=critic_report.overall,
            )

            # ──────────────────────────────────────────────────────────
            # Stage 7: Trust Layer (Group 1 — Fact Ledger + Provenance +
            # Citation Guard). Deterministic, never raises into the request
            # path; degrades to the safest verdict on error (Property 9).
            # ──────────────────────────────────────────────────────────
            await emit("stage_start", {"stage": "trust_layer"})
            trust_data: Optional[Dict[str, Any]] = None
            try:
                from app.services.v4.provenance_guard import apply_provenance_guard
                from app.services.v4.fact_ledger import FactLedger
                from app.services.v4.provenance_classifier import (
                    classify_deck,
                    summarize as classify_summarize,
                )
                from app.services.v4.citation_guard import evaluate_citation_guard

                # Step 1: Field-level provenance + non-fabrication enforcement.
                # Sets raw["provenance"]["field_categories"] and removes/flags
                # unsupported numeric claims on critical-intent slides
                # (Req 4.1/4.2/4.5 — never fabricate, flag requires_user_input).
                citation_backfill_count = 0
                provenance_issues = apply_provenance_guard(
                    slides,
                    research=research,
                    user_query=user_query,
                    structured_context=structured_context,
                )
                if provenance_issues:
                    logger.info(
                        "v4_provenance_guard_flagged",
                        project_id=project_id,
                        n_issues=len(provenance_issues),
                    )

                citation_backfill_count = _backfill_critical_slide_citations(
                    slides,
                    research,
                )
                if citation_backfill_count:
                    await emit("citation_backfill_ready", {
                        "slide_count": citation_backfill_count,
                    })
                    logger.info(
                        "v4_citation_backfill_ready",
                        project_id=project_id,
                        slide_count=citation_backfill_count,
                    )

                # Step 2: Build Fact Ledger by harvesting grounded hard facts.
                fact_ledger = FactLedger.build_from_deck(
                    slides=slides,
                    research=research,
                    user_query=user_query,
                    structured_context=structured_context,
                )

                # Step 3: Label each element verified_data vs founder_narrative.
                provenance_labels = classify_deck(slides, fact_ledger)
                provenance_summary = classify_summarize(slides)

                # Step 4: Deck-level trust export verdict.
                citation_verdict = evaluate_citation_guard(slides, fact_ledger)

                # Step 5: Narrative stress-test + pre-mortem (Phase 3).
                # Deterministic skeptic pass + ranked investor Q&A, both grounded
                # in the Fact Ledger. Non-mutating; degradation-safe.
                stress_doc = None
                premortem_doc = None
                try:
                    from app.services.v4.narrative_stress_tester import stress_test_deck
                    from app.services.v4.pre_mortem_generator import generate_pre_mortem
                    stress_report = stress_test_deck(slides, fact_ledger)
                    premortem_report = generate_pre_mortem(slides, fact_ledger, stress_report)
                    stress_doc = stress_report.to_dict()
                    premortem_doc = premortem_report.to_dict()
                except Exception as se:
                    logger.warning("v4_stress_premortem_failed", project_id=project_id, error=str(se)[:200])

                trust_data = {
                    "fact_ledger": fact_ledger.to_doc(),
                    "provenance_labels": provenance_labels,
                    "provenance_summary": provenance_summary,
                    "citation_verdict": citation_verdict.to_dict(),
                    "stress_test": stress_doc,
                    "pre_mortem": premortem_doc,
                    "citation_backfill_count": citation_backfill_count,
                }

                # Deck-spec compliance audit (TASK-2): verify the generated deck
                # against the institutional pitch-deck checklist (essential slides,
                # headline assertions, banned language, evidence). Advisory; never
                # blocks generation. Stored for the editor/diagnostics surface.
                try:
                    from app.services.v4.deck_spec_auditor import audit_deck as _audit_deck
                    trust_data["deck_spec_audit"] = _audit_deck(slides).to_dict()
                except Exception as ae:
                    logger.warning("v4_deck_spec_audit_failed", project_id=project_id, error=str(ae)[:200])

                await emit("trust_complete", {
                    "verified_count": citation_verdict.verified_count,
                    "blocking_count": citation_verdict.blocking_count,
                    "export_ready_trust": citation_verdict.export_ready_trust,
                    "provenance_summary": provenance_summary,
                    "citation_backfill_count": citation_backfill_count,
                })
                logger.info(
                    "v4_trust_layer_complete",
                    project_id=project_id,
                    verified=fact_ledger.verified_count(),
                    unverified=len(fact_ledger.unverified()),
                    citation_blocked=citation_verdict.blocking_count > 0,
                )
            except Exception as trust_exc:  # degradation safety (Property 9)
                logger.error(
                    "v4_trust_layer_failed",
                    project_id=project_id,
                    error=str(trust_exc)[:300],
                )
                trust_data = None
            await emit("stage_complete", {"stage": "trust_layer"})

            # ──────────────────────────────────────────────────────────
            # Stage 7.5: Generation contracts
            # ──────────────────────────────────────────────────────────
            # Build the explicit Presentation AST / slide specification
            # contract demanded by the v2 architecture plan. This is a pure
            # deterministic pass over generated slides and already available
            # trust/design context; it never fabricates content.
            deck_spec_doc: Optional[Dict[str, Any]] = None
            try:
                deck_spec_doc, _slide_contracts = attach_generation_contract(
                    slides=slides,
                    skeleton=skeleton,
                    design_tokens=design_tokens_dict,
                    purpose=purpose or "",
                    mode=mode,
                    trust_data=trust_data or {},
                )
                await emit("generation_contract_ready", {
                    "schema_version": deck_spec_doc.get("schema_version"),
                    "slide_count": deck_spec_doc.get("slide_count"),
                    "solver": (deck_spec_doc.get("solver") or {}).get("engine"),
                })
            except Exception as ce:
                logger.warning("v4_generation_contract_failed", project_id=project_id, error=str(ce)[:200])
            await emit("stage_complete", {"stage": "generation_contract"})

            requested_images = bool(generate_images or (structured_context or {}).get("generate_images"))
            image_manifest_doc = self._build_image_manifest(
                project_id=project_id,
                mode=mode,
                generate_images_requested=requested_images,
                slides=slides,
            )
            if requested_images:
                await emit("stage_start", {
                    "stage": "image_generation",
                    "required": image_manifest_doc.get("required_count", 0),
                })
                try:
                    slides = await run_image_generation(
                        slides=slides,
                        tokens=resolved_tokens,
                        project_id=project_id,
                        mode=mode,
                        concurrency=4 if mode == "premium" else 2,
                        emit=emit,
                    )
                except Exception as ie:
                    logger.warning("v4_image_generation_failed", project_id=project_id, error=str(ie)[:200])
                image_manifest_doc = self._build_image_manifest(
                    project_id=project_id,
                    mode=mode,
                    generate_images_requested=True,
                    slides=slides,
                )
                await emit("image_manifest_ready", {
                    "required": image_manifest_doc.get("required_count", 0),
                    "resolved": image_manifest_doc.get("resolved_count", 0),
                    "missing": image_manifest_doc.get("missing_count", 0),
                })
                await emit("stage_complete", {"stage": "image_generation"})

            # ──────────────────────────────────────────────────────────
            # Stage 8: Compile slides (resolved JSX + design tokens)
            # ──────────────────────────────────────────────────────────
            # Thread the resolved design tokens, template id, and effects into
            # the compiler so per-slide background, template-driven layout
            # variety, and theme-aware kits are applied (previously these were
            # dropped, so every slide rendered with the default theme/layout).
            _template_id = None
            _effects = None
            if isinstance(structured_context, dict):
                _template_id = structured_context.get("template_id")
            if isinstance(design_profile, dict):
                _template_id = _template_id or design_profile.get("template_id")
                _effects = design_profile.get("effects")
            image_urls = {
                int(s.index): str(getattr(s, "image_url", "") or getattr(s, "imageUrl", ""))
                for s in slides
                if getattr(s, "image_url", None) or getattr(s, "imageUrl", None)
            }
            compiled_slides = compile_slides(
                slides=slides,
                image_urls=image_urls,
                deck_title=skeleton.title,
                company_icon_url=company_icon_url,
                design_tokens=design_tokens_dict,
                template_id=_template_id,
                effects=_effects,
            )

            # ──────────────────────────────────────────────────────────
            # Stage 8.1: Premium Render (WebGL shaders + LLM design)
            # ──────────────────────────────────────────────────────────
            # Produces the premium full-deck HTML with WebGL backgrounds,
            # particles, 3D transitions, emotional design — the path that
            # generated Synth AI quality output.
            premium_deck_html = None
            if mode == "premium":
                await emit("stage_start", {"stage": "premium_render"})
                slide_dicts = []
                for s in slides:
                    slide_dicts.append({
                        "index": s.index,
                        "intent": s.intent or "",
                        "layout": s.layout or "",
                        "headline": s.headline or "",
                        "subheadline": s.subheadline or "",
                        "body": s.body or "",
                        "bullets": list(s.bullets or []),
                        "stat_blocks": list(s.stat_blocks or []),
                        "quote": s.quote or None,
                        "chart": s.chart or None,
                        "table": s.table or None,
                        "timeline": s.timeline or None,
                        "comparison": s.comparison or None,
                        "diagram": s.diagram or None,
                        "team_members": list(s.team_members or []),
                        "image_url": s.image_url or "",
                        "speaker_notes": s.speaker_notes or "",
                        # Carry the Design Director's per-slide plan (VisualTreatment)
                        # through to the renderer. The renderer already consumes
                        # layout_params.{entry_animation, density_level,
                        # vertical_position}; without this projection it always
                        # received {} and fell back to kind-based defaults, silently
                        # discarding every upstream composition decision.
                        "layout_params": (s.layout_params if isinstance(s.layout_params, dict) else {}),
                    })
                # Primary: deterministic premium renderer — fast (~10ms), no API keys,
                # QA-verified (layout/aesthetic/shader/uniqueness gates). It normalises
                # the canonical slide schema internally (_normalize_slide).
                try:
                    from app.services.v4.rendering_engine.premium_renderer import render_premium_deck
                    premium_deck_html = render_premium_deck(
                        slides=slide_dicts,
                        company_name=company_name or "",
                        industry=industry or "",
                        description=user_query or "",
                    )
                    logger.info(
                        "v4_premium_render_complete",
                        project_id=project_id,
                        renderer="deterministic",
                        html_length=len(premium_deck_html) if premium_deck_html else 0,
                    )
                except Exception as pre:
                    logger.warning("v4_premium_render_failed", project_id=project_id, error=str(pre)[:200])
                    premium_deck_html = None
                await emit("stage_complete", {"stage": "premium_render"})
            self._assert_slide_count(
                stage="compile",
                target_count=effective_target_count,
                actual_count=len(compiled_slides),
            )
            count_contract_doc = self._build_count_contract(
                target_count=effective_target_count,
                skeleton=skeleton,
                slides=slides,
                compiled_slides=compiled_slides,
            )

            # ──────────────────────────────────────────────────────────
            # Stage 8.5: Design Quality Gate (Phase 8) — deck-level visual
            # verdict composed from the per-slide aesthetic scorer. Advisory
            # (never blocks export on error); zero-score slides are flagged.
            # ──────────────────────────────────────────────────────────
            design_verdict_doc = None
            try:
                from app.services.v4.design_quality_gate import evaluate_design_quality
                design_verdict = evaluate_design_quality(compiled_slides, design_tokens_dict)
                design_verdict_doc = design_verdict.to_dict()
                logger.info(
                    "v4_design_quality_complete",
                    project_id=project_id,
                    overall=design_verdict.overall_score,
                    passed=design_verdict.passed,
                )
            except Exception as de:
                logger.warning("v4_design_quality_failed", project_id=project_id, error=str(de)[:200])

            # ──────────────────────────────────────────────────────────
            # Stage 8.5b: Gestalt Grouping QA — deterministic perception score
            # (proximity / similarity / common-region / continuity / figure-
            # ground / single-focal). Advisory only: measures grouping quality,
            # never blocks export. Becomes the regression meter for any future
            # layout change driven by build_gestalt_plan.
            # ──────────────────────────────────────────────────────────
            gestalt_doc: Optional[Dict[str, Any]] = None
            try:
                from app.services.v4.gestalt_engine import audit_deck_gestalt
                gestalt_doc = audit_deck_gestalt(slides)
                logger.info(
                    "v4_gestalt_qa_complete",
                    project_id=project_id,
                    overall=gestalt_doc.get("overall"),
                    weakest_slide=gestalt_doc.get("weakest_slide"),
                    slides_scored=gestalt_doc.get("slides_scored"),
                )
                await emit("gestalt_qa_complete", {
                    "overall": gestalt_doc.get("overall"),
                    "weakest_slide": gestalt_doc.get("weakest_slide"),
                })
            except Exception as ge:
                logger.warning("v4_gestalt_qa_failed", project_id=project_id, error=str(ge)[:200])

            # Stage 8.6: Production Quality Gate. This must run before
            # persistence so export/share readiness is based on real per-slide
            # reports instead of the router's "not run" fallback summary.
            production_quality_gate_doc: Optional[Dict[str, Any]] = None
            try:
                production_quality_report = attach_production_quality_gate(
                    compiled_slides=compiled_slides,
                    source_slides=slides,
                    design_tokens=design_tokens_dict,
                    mode=mode,
                    user_query=user_query or "",
                )
                production_quality_gate_doc = production_quality_report.to_dict()
                logger.info(
                    "v4_production_quality_complete",
                    project_id=project_id,
                    blocked=production_quality_report.blocked,
                    score=production_quality_report.score,
                    issue_totals=production_quality_report.issue_totals,
                )
            except Exception as pe:
                logger.warning("v4_production_quality_failed", project_id=project_id, error=str(pe)[:200])

            deck_health_doc: Optional[Dict[str, Any]] = None
            try:
                deck_health_doc = build_deck_health(
                    deck_spec=deck_spec_doc,
                    slides=slides,
                    compiled_slides=compiled_slides,
                    design_verdict=design_verdict_doc,
                    production_quality_gate=production_quality_gate_doc,
                    trust_data=trust_data or {},
                )
            except Exception as he:
                logger.warning("v4_deck_health_failed", project_id=project_id, error=str(he)[:200])

            # ──────────────────────────────────────────────────────────
            # Stage 8.7: Content Quality Grade — evidence-based, deterministic
            # narrative/content rubric (first-impression, specificity, voice,
            # clarity, ask, team, structure). Complements the *visual* gates
            # above. Advisory: never blocks export. The fix list is fed back to
            # regeneration loops and surfaced to the user.
            # ──────────────────────────────────────────────────────────
            deck_grade_doc: Optional[Dict[str, Any]] = None
            try:
                from app.services.v4.deck_grader import grade_deck
                deck_grade = grade_deck(slides)
                deck_grade_doc = deck_grade.to_dict()
                await emit("deck_grade_ready", {
                    "overall": deck_grade.overall,
                    "band": deck_grade.band,
                    "top_fixes": deck_grade.fixes[:8],
                })
                logger.info(
                    "v4_deck_grade_complete",
                    project_id=project_id,
                    overall=deck_grade.overall,
                    band=deck_grade.band,
                    fix_count=len(deck_grade.fixes),
                )
            except Exception as ge:
                logger.warning("v4_deck_grade_failed", project_id=project_id, error=str(ge)[:200])

            # ──────────────────────────────────────────────────────────
            # Stage 9: Assemble result
            # ──────────────────────────────────────────────────────────
            duration_ms = int((time.monotonic() - start_time) * 1000)

            result = PipelineResult(
                slides=slides,
                deck_title=skeleton.title,
                narrative_arc=skeleton.narrative_arc,
                skeleton=skeleton,
                research=research,
                mode=mode,
                critic=critic_report,
                duration_ms=duration_ms,
                generation_id=generation_id,
                design_tokens=design_tokens_dict,
                compiled_slides=compiled_slides,
                design_system=None,  # Populated by Phase 2 (future)
                brand_kit=None,      # Populated by Phase 2.2 (future)
                trust_data=trust_data,
                design_verdict=design_verdict_doc,
                production_quality_gate=production_quality_gate_doc,
                deck_spec=deck_spec_doc,
                deck_health=deck_health_doc,
                image_manifest=image_manifest_doc,
                count_contract=count_contract_doc,
                deck_visual_rhythm=deck_visual_rhythm_doc,
                deck_grade=deck_grade_doc,
                self_correction=self_correction_doc,
            )

            await emit("complete", {
                "n_slides": len(slides),
                "overall_score": round(critic_report.overall, 2),
                "duration_ms": duration_ms,
                "count_contract": count_contract_doc,
                "image_manifest": {
                    "required": image_manifest_doc.get("required_count", 0),
                    "resolved": image_manifest_doc.get("resolved_count", 0),
                    "missing": image_manifest_doc.get("missing_count", 0),
                },
            })

            logger.info(
                "v4_pipeline_complete",
                project_id=project_id,
                mode=mode,
                n_slides=len(slides),
                overall_score=critic_report.overall,
                duration_ms=duration_ms,
            )

            return result

        except Exception as e:
            logger.error(
                "v4_pipeline_failed",
                project_id=project_id,
                error=str(e)[:500],
                exc_info=True,
            )
            await emit("error", {"error": str(e)[:500]})
            raise

    # ── Conversational Q&A pre-flight ─────────────────────────────

    async def _conversational_qa(
        self,
        *,
        project_id: str,
        analysis: Dict[str, Any],
        emit: ProgressCallback,
    ) -> None:
        """Standard mode only: generate clarifying questions if the input
        is too sparse. Uses the existing WebSocket awaiting_input mechanism.
        """
        try:
            from app.services.v4.question_generator import ConversationalQuestionGenerator
            from app.services.v4.interactive_prompt import ask
            from app.models.generation_input_v4 import InputAnalysisResult

            qg = ConversationalQuestionGenerator()
            # Reconstruct the analysis result for the question generator
            analysis_result = InputAnalysisResult(**analysis)
            questions = await qg.generate(analysis_result)

            if not questions:
                return

            await emit("stage_start", {"stage": "conversational_qa"})

            # Ask via the interactive prompt system (polls Redis for answer)
            answer = await ask(
                project_id=project_id,
                emit=emit,
                kind="conversational_qa",
                schema={"questions": questions},
                optional=True,
                timeout_s=300,
            )

            if answer:
                logger.info(
                    "v4_qa_answered",
                    project_id=project_id,
                    n_questions=len(questions),
                )

            await emit("stage_complete", {"stage": "conversational_qa"})

        except Exception as e:
            logger.warning("v4_conversational_qa_failed", error=str(e)[:200])

    # ── Skeleton reordering ───────────────────────────────────────

    @staticmethod
    def _reorder_skeleton(
        skeleton: DeckSkeleton,
        user_slide_types: List[str],
    ) -> DeckSkeleton:
        """Apply an explicit user outline to the planner skeleton.

        Premium structured decks may provide an exact slide list. Treat that
        list as an outline contract: retag reused planner slides to the
        requested intent and do not append unmatched pitch-deck defaults such
        as team/ask when the user did not request them.
        """

        def _canonical_intent(value: str) -> str:
            normalized = str(value or "").lower().strip().replace("-", "_").replace(" ", "_")
            aliases = {
                "businessmodel": "business_model",
                "business_model": "business_model",
                "go_to_market": "go_to_market",
                "gotomarket": "go_to_market",
                "how_it_works": "how_it_works",
                "howitworks": "how_it_works",
                "thank_you": "thank_you",
                "thanks": "thank_you",
                "closing": "thank_you",
                "technology": "technology",
                "technical_architecture": "technology",
            }
            return aliases.get(normalized, normalized)

        intent_defaults: Dict[str, Dict[str, Any]] = {
            "title": {
                "purpose": "Name the product and set the release-readiness frame.",
                "headline": skeleton.title or "Release Deck",
                "layout": "title-only",
                "points": ["Product name", "Audience", "Release context"],
            },
            "overview": {
                "purpose": "Summarize what the product is and why this deck exists.",
                "headline": "Release-Ready Match Intelligence",
                "layout": "bullet-points",
                "points": ["Core product definition", "User segments", "Release proof path"],
            },
            "problem": {
                "purpose": "Explain the user pain using only provided qualitative evidence.",
                "headline": "Relationship Discovery Is Still Too Manual",
                "layout": "two-column",
                "points": ["Static lists go stale", "One-sided fit wastes effort", "Evidence is rarely attached"],
            },
            "solution": {
                "purpose": "Describe the Barise matching system as the answer to the problem.",
                "headline": "A Reciprocal, Evidence-Backed Match Stream",
                "layout": "grid-3",
                "points": ["Reciprocal scoring", "Evidence-linked entities", "Async discovery with fast reads"],
            },
            "how_it_works": {
                "purpose": "Show the operational pipeline from profile to surfaced match card.",
                "headline": "From Profile Signal to Ranked Opportunity",
                "layout": "process",
                "points": ["Hybrid retrieval", "Reranking and reciprocal score", "Persist and stream to frontend"],
            },
            "technology": {
                "purpose": "Show the technical architecture and governance controls.",
                "headline": "Governed Discovery Architecture",
                "layout": "diagram",
                "points": ["Server5 discovery backend", "Server1 read/proxy layer", "Connector kill switches and tripwires"],
            },
            "traction": {
                "purpose": "Present release milestones and measurable operating targets from the structured brief.",
                "headline": "Release Milestones Are Instrumented",
                "layout": "stat-hero",
                "points": ["Daily surfaced-card target", "Expanded candidate-store target", "Read-path latency target"],
            },
            "go_to_market": {
                "purpose": "Explain who uses the system first and how adoption expands.",
                "headline": "Start With Operators Who Need Better Matches Now",
                "layout": "grid-3",
                "points": ["Founders", "Investors and mentors", "Startup ecosystem partners"],
            },
            "competition": {
                "purpose": "Compare Barise against manual lists, CRM workflows, and ad-hoc search.",
                "headline": "Built For Match Quality, Not Just Contact Storage",
                "layout": "comparison",
                "points": ["Static lead lists", "Generic CRM workflows", "Ad-hoc web search"],
            },
            "roadmap": {
                "purpose": "Show the release hardening path without inventing future commitments.",
                "headline": "Release Path: Proof, Governance, Scale",
                "layout": "timeline",
                "points": ["Real deck UAT", "Export and manifest audit", "Operational monitoring"],
            },
            "thank_you": {
                "purpose": "Close with the core promise and next conversation.",
                "headline": "Continuous Matches, Backed By Evidence",
                "layout": "title-only",
                "points": ["Reciprocal", "Source-linked", "Ready for partner review"],
            },
        }

        requested = [_canonical_intent(item) for item in user_slide_types if str(item or "").strip()]
        if not requested:
            return skeleton

        target_count = int(getattr(skeleton, "target_slide_count", 0) or len(skeleton.slides) or len(requested))
        remaining = list(skeleton.slides)
        ordered: List[SlideSkeleton] = []

        def _pick_slide(intent: str) -> Optional[SlideSkeleton]:
            for slide in list(remaining):
                slide_intent = _canonical_intent(getattr(slide, "intent", ""))
                if slide_intent == intent or intent in slide_intent or slide_intent in intent:
                    remaining.remove(slide)
                    return slide
            if remaining:
                return remaining.pop(0)
            return None

        for user_type in requested:
            defaults = intent_defaults.get(user_type, {})
            selected = _pick_slide(user_type)
            if selected is None:
                selected = SlideSkeleton(
                    index=len(ordered),
                    intent=user_type,
                    purpose=str(defaults.get("purpose") or f"Cover {user_type.replace('_', ' ')}."),
                    headline_target=str(defaults.get("headline") or user_type.replace("_", " ").title()),
                    key_points=list(defaults.get("points") or []),
                    density_target="medium",
                    layout_hint=str(defaults.get("layout") or "auto"),
                    evidence_refs=[],
                    visual_cue=None,
                )

            selected.intent = user_type
            selected.purpose = str(defaults.get("purpose") or selected.purpose)
            selected.headline_target = str(defaults.get("headline") or selected.headline_target)
            selected.key_points = list(defaults.get("points") or selected.key_points or [])
            selected.layout_hint = str(defaults.get("layout") or selected.layout_hint or "auto")
            selected.required_quant_signals = []
            selected.generic_risk = "low"
            selected.trace_inputs = list(selected.trace_inputs or [])
            ordered.append(selected)

        requested_set = set(requested)
        while len(ordered) < target_count:
            selected = None
            for candidate in list(remaining):
                candidate_intent = _canonical_intent(getattr(candidate, "intent", ""))
                if candidate_intent not in requested_set:
                    selected = candidate
                    remaining.remove(candidate)
                    break
            if selected is None and remaining:
                selected = remaining.pop(0)
            if selected is None:
                filler_intent = "overview" if not ordered else "roadmap"
                defaults = intent_defaults.get(filler_intent, {})
                selected = SlideSkeleton(
                    index=len(ordered),
                    intent=filler_intent,
                    purpose=str(defaults.get("purpose") or "Fill the requested deck length with a non-duplicative support slide."),
                    headline_target=str(defaults.get("headline") or "Release Proof Point"),
                    key_points=list(defaults.get("points") or []),
                    density_target="medium",
                    layout_hint=str(defaults.get("layout") or "bullet-points"),
                    evidence_refs=[],
                    visual_cue=None,
                )
            ordered.append(selected)

        if len(ordered) > target_count:
            ordered = ordered[:target_count]

        # Re-index
        for i, s in enumerate(ordered):
            s.index = i

        return DeckSkeleton(
            project_id=skeleton.project_id,
            title=skeleton.title,
            narrative_arc=skeleton.narrative_arc,
            slides=ordered,
            raw_planner_output=skeleton.raw_planner_output,
            target_slide_count=target_count,
            template_id=skeleton.template_id,
        )

    # ── Single-slide editing ──────────────────────────────────────

    @staticmethod
    def _assert_slide_count(*, stage: str, target_count: int, actual_count: int) -> None:
        if target_count <= 0:
            return
        if actual_count != target_count:
            raise ValueError(
                f"slide_count_contract_failed stage={stage} target={target_count} actual={actual_count}"
            )

    @staticmethod
    def _normalize_skeleton_count(skeleton: DeckSkeleton, target_count: int) -> DeckSkeleton:
        slides = list(skeleton.slides or [])
        if len(slides) > target_count:
            slides = slides[:target_count]
        while len(slides) < target_count:
            index = len(slides)
            slides.append(
                SlideSkeleton(
                    index=index,
                    intent="supporting_proof" if index % 2 else "overview",
                    purpose="Support the requested deck length without changing the user-specified story.",
                    headline_target="Additional Proof Point",
                    key_points=["Context", "Evidence", "Decision relevance"],
                    density_target="medium",
                    layout_hint="bullet-points",
                    evidence_refs=[],
                    visual_cue=None,
                )
            )
        for i, slide in enumerate(slides):
            slide.index = i
        return DeckSkeleton(
            project_id=skeleton.project_id,
            title=skeleton.title,
            narrative_arc=skeleton.narrative_arc,
            slides=slides,
            raw_planner_output=skeleton.raw_planner_output,
            target_slide_count=target_count,
            template_id=skeleton.template_id,
        )

    @staticmethod
    def _ensure_visual_decisions(slides: list[GeneratedSlide]) -> None:
        for slide in slides:
            existing = slide.render_decision if isinstance(slide.render_decision, dict) else {}
            if str(existing.get("modality") or "").strip():
                continue
            decision = decide_visual(slide.to_dict())
            slide.render_decision = {
                "modality": decision.modality,
                "reason": decision.reason,
                "code_block": decision.code_block,
                "renderer": decision.suggested_renderer,
                "suggested_renderer": decision.suggested_renderer,
            }
            if decision.modality == "image" and not slide.image_prompt:
                slide.image_prompt = (
                    f"{slide.intent or 'presentation'} visual for: "
                    f"{slide.headline or slide.subheadline or 'the slide'}"
                )

    @staticmethod
    def _build_image_manifest(
        *,
        project_id: str,
        mode: str,
        generate_images_requested: bool,
        slides: list[GeneratedSlide],
    ) -> dict[str, Any]:
        entries: list[dict[str, Any]] = []
        required = 0
        optional = 0
        resolved = 0
        missing_required = 0
        missing_optional = 0
        for slide in slides:
            rd = slide.render_decision if isinstance(slide.render_decision, dict) else {}
            requirement = image_requirement_for_slide(slide)
            needs_image = requirement in {"optional", "required"}
            image_url = str(getattr(slide, "image_url", "") or getattr(slide, "imageUrl", "") or "")
            if needs_image:
                if requirement == "required":
                    required += 1
                else:
                    optional += 1
                if image_url:
                    resolved += 1
                elif requirement == "required":
                    missing_required += 1
                else:
                    missing_optional += 1
            lp = slide.layout_params if isinstance(slide.layout_params, dict) else {}
            entries.append({
                "slide_index": int(slide.index),
                "intent": slide.intent or "",
                "needs_image": needs_image,
                "image_required": requirement == "required",
                "image_requirement": requirement,
                "requested": bool(generate_images_requested and needs_image),
                "status": (
                    "resolved"
                    if image_url
                    else ("required_missing" if requirement == "required" else "optional_missing" if requirement == "optional" else "not_required")
                ),
                "image_url": image_url or None,
                "image_source": getattr(slide, "image_source", None),
                "image_position": getattr(slide, "image_position", None) or lp.get("image_position"),
                "image_intent": getattr(slide, "image_intent", None) or lp.get("image_role"),
                "image_prompt": getattr(slide, "image_prompt", None),
                "render_decision": rd,
            })
        return {
            "schema_version": "image-manifest.v1",
            "project_id": project_id,
            "mode": mode,
            "generate_images_requested": bool(generate_images_requested),
            "required_count": required,
            "optional_count": optional,
            "resolved_count": resolved,
            "missing_count": missing_required,
            "missing_required_count": missing_required,
            "missing_optional_count": missing_optional,
            "entries": entries,
        }

    @staticmethod
    def _build_count_contract(
        *,
        target_count: int,
        skeleton: DeckSkeleton,
        slides: list[GeneratedSlide],
        compiled_slides: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "schema_version": "deck-count-contract.v1",
            "target_slide_count": int(target_count),
            "skeleton_count": len(skeleton.slides),
            "writer_count": len(slides),
            "compiled_count": len(compiled_slides),
            "status": (
                "satisfied"
                if target_count == len(skeleton.slides) == len(slides) == len(compiled_slides)
                else "mismatch"
            ),
        }

    async def edit_slide(
        self,
        project_id: str,
        slide_id: str,
        edits: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Edit a specific slide (delegated to regen_engine)."""
        try:
            from app.services.v4.regen_engine import edit_single_slide
            return await edit_single_slide(
                project_id=project_id,
                slide_id=slide_id,
                edits=edits,
                context=context,
            )
        except Exception as e:
            logger.error(f"Slide edit failed: {e}", exc_info=True)
            raise

    async def regenerate_slide(
        self,
        project_id: str,
        slide_id: str,
        reason: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Regenerate a specific slide (delegated to regen_engine)."""
        try:
            from app.services.v4.regen_engine import regenerate_single_slide
            return await regenerate_single_slide(
                project_id=project_id,
                slide_id=slide_id,
                reason=reason,
                context=context,
            )
        except Exception as e:
            logger.error(f"Slide regeneration failed: {e}", exc_info=True)
            raise
