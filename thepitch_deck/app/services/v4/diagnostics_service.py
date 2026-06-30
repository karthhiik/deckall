"""V4 Diagnostics Service — Phase 9, Task 23.

A single read surface over the status fields the pipeline already persists, so
operators and the frontend can answer "why is this deck the way it is?" without
re-deriving anything. It NEVER computes new facts — it only projects existing
persisted state (request id, stage timings, model path, provider failures,
evidence density, trust verdict, design verdict, export readiness).

Deterministic + degradation-safe: tolerates missing/old fields (returns nulls,
never raises), so pre-Phase-9 decks still produce a valid diagnostics payload
(Req 18.1, 18.2, 18.5, 20.3, 20.4 / Req 19.4 backward-compat).
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

import structlog

logger = structlog.get_logger(__name__)


def _successful_attempt(attempts: list[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
    for attempt in attempts:
        if str(attempt.get("status") or "").lower() == "success":
            return attempt
    return None


def _model_path(deck_doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Summarize the model/provider path from the persisted LLM trace."""
    trace = deck_doc.get("llm_trace_summary")
    out: list[dict[str, Any]] = []
    if isinstance(trace, list):
        for entry in trace[:30]:
            if not isinstance(entry, Mapping):
                continue
            attempts = entry.get("attempts")
            if isinstance(attempts, list):
                normalized_attempts = [
                    a for a in attempts if isinstance(a, Mapping)
                ]
                success = _successful_attempt(normalized_attempts)
                failed_or_skipped = [
                    a for a in normalized_attempts
                    if str(a.get("status") or "").lower() in {"failed", "skipped"}
                ]
                terminal = success or (normalized_attempts[-1] if normalized_attempts else {})
                out.append({
                    "phase": entry.get("phase") or entry.get("stage"),
                    "task": entry.get("task"),
                    "model": terminal.get("model"),
                    "provider": terminal.get("provider"),
                    "status": terminal.get("status"),
                    "fallback_used": bool(failed_or_skipped),
                    "tokens": terminal.get("tokens"),
                    "attempt_count": len(normalized_attempts),
                    "failed_or_skipped_attempts": [
                        {
                            "model": a.get("model"),
                            "status": a.get("status"),
                            "error": a.get("error"),
                        }
                        for a in failed_or_skipped[:8]
                    ],
                })
            else:
                out.append({
                    "phase": entry.get("phase") or entry.get("stage"),
                    "task": entry.get("task"),
                    "model": entry.get("model"),
                    "provider": entry.get("provider"),
                    "status": entry.get("status"),
                    "fallback_used": bool(entry.get("fallback_used", False)),
                    "tokens": entry.get("tokens"),
                    "attempt_count": entry.get("attempt_count"),
                    "failed_or_skipped_attempts": entry.get("failed_or_skipped_attempts") or [],
                })
    return out


def _layout_params_from_compiled_slide(slide: Mapping[str, Any]) -> Mapping[str, Any]:
    params = slide.get("layout_params")
    if isinstance(params, Mapping):
        return params
    artifacts = slide.get("artifacts")
    if isinstance(artifacts, Mapping):
        kit = artifacts.get("kit_jsx")
        if isinstance(kit, Mapping):
            props = kit.get("props_json")
            if isinstance(props, Mapping):
                runtime_params = props.get("layoutParams")
                if isinstance(runtime_params, Mapping):
                    return runtime_params
    return {}


def _director_state(deck_doc: Mapping[str, Any]) -> dict[str, Any]:
    """Summarize persisted per-slide Design Director telemetry."""
    compiled = deck_doc.get("compiled_slides")
    slides = compiled if isinstance(compiled, list) else []
    status_counts: dict[str, int] = {}
    model_counts: dict[str, int] = {}
    fallback_slides: list[dict[str, Any]] = []
    slide_count = 0
    for i, item in enumerate(slides):
        if not isinstance(item, Mapping):
            continue
        params = _layout_params_from_compiled_slide(item)
        if not params:
            continue
        slide_count += 1
        status = str(params.get("director_status") or "unknown")
        model = str(params.get("design_model_used") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
        model_counts[model] = model_counts.get(model, 0) + 1
        if status == "fallback_deterministic" or params.get("design_fallback_reason"):
            fallback_slides.append({
                "slide_index": item.get("slide_index", item.get("index", i)),
                "intent": item.get("intent"),
                "design_model_attempted": params.get("design_model_attempted"),
                "design_model_used": params.get("design_model_used"),
                "design_fallback_reason": params.get("design_fallback_reason"),
                "director_error": params.get("director_error"),
            })
    return {
        "available": bool(slide_count),
        "slide_count": slide_count,
        "status_counts": status_counts,
        "model_counts": model_counts,
        "fallback_count": len(fallback_slides),
        "fallback_slides": fallback_slides,
    }


def _trust_state(deck_doc: Mapping[str, Any]) -> dict[str, Any]:
    trust = deck_doc.get("trust_data")
    if not isinstance(trust, Mapping):
        return {"available": False}
    verdict = trust.get("citation_verdict") if isinstance(trust.get("citation_verdict"), Mapping) else {}
    summary = trust.get("provenance_summary") if isinstance(trust.get("provenance_summary"), Mapping) else {}
    stress = trust.get("stress_test") if isinstance(trust.get("stress_test"), Mapping) else {}
    audit = trust.get("deck_spec_audit") if isinstance(trust.get("deck_spec_audit"), Mapping) else {}
    return {
        "available": True,
        "export_ready_trust": verdict.get("export_ready_trust"),
        "verified_count": verdict.get("verified_count"),
        "blocking_count": verdict.get("blocking_count"),
        "verified_data_count": summary.get("verified_data_count"),
        "founder_narrative_count": summary.get("founder_narrative_count"),
        "stress_weakness_count": stress.get("weakness_count"),
        "deck_spec_ready": audit.get("ready_for_investors"),
        "deck_spec_score": audit.get("overall_score"),
        "deck_spec_missing_critical": audit.get("missing_critical") or [],
    }


def _design_state(deck_doc: Mapping[str, Any]) -> dict[str, Any]:
    dv = deck_doc.get("design_verdict")
    if not isinstance(dv, Mapping):
        return {"available": False}
    return {
        "available": True,
        "passed": dv.get("passed"),
        "overall_score": dv.get("overall_score"),
        "per_dimension_scores": dv.get("per_dimension_scores") or {},
        "blocking_count": dv.get("blocking_count"),
    }


def build_diagnostics(deck_doc: Mapping[str, Any]) -> dict[str, Any]:
    """Project a complete, JSON-safe diagnostics payload from a deck document.

    All keys are always present; values are null/[]/{} when the underlying field
    was never persisted (older decks), so the contract is stable (Req 19.4).
    """
    if not isinstance(deck_doc, Mapping):
        deck_doc = {}
    try:
        evidence_density = deck_doc.get("evidence_density")
        degraded = deck_doc.get("degraded_evidence")
        return {
            "request_id": deck_doc.get("request_id"),
            "generation_state": deck_doc.get("generation_state"),
            "generation_error": deck_doc.get("generation_error"),
            "duration_ms": deck_doc.get("duration_ms"),
            "stage_timings": deck_doc.get("stage_timings") or [],
            "model_path": _model_path(deck_doc),
            "token_usage": deck_doc.get("token_usage"),
            "cost_estimate": deck_doc.get("cost_estimate"),
            # Provider / evidence diagnostics.
            "failed_providers": deck_doc.get("failed_providers") or [],
            "provider_summary": deck_doc.get("provider_summary") or {},
            "evidence_density": evidence_density,
            "degraded_evidence": degraded,
            # Trust + design + export readiness.
            "trust": _trust_state(deck_doc),
            "design": _design_state(deck_doc),
            "design_director": _director_state(deck_doc),
            "export_ready": deck_doc.get("export_ready"),
            "quality_state": deck_doc.get("quality_state"),
            "export_blockers": deck_doc.get("export_blockers") or [],
        }
    except Exception as exc:  # pragma: no cover - degradation safety
        logger.error("diagnostics_build_failed", error=str(exc)[:200])
        return {
            "request_id": None, "generation_state": None, "stage_timings": [],
            "model_path": [], "failed_providers": [], "provider_summary": {},
            "evidence_density": None, "degraded_evidence": None,
            "trust": {"available": False}, "design": {"available": False},
            "design_director": {"available": False, "slide_count": 0, "status_counts": {}, "model_counts": {}, "fallback_count": 0, "fallback_slides": []},
            "export_ready": None, "quality_state": None, "export_blockers": [],
        }


__all__ = ["build_diagnostics"]
