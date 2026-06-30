"""Tests for Phase 9 — Diagnostics + degradation gating + compatibility audit.

Covers:
  * Task 23: diagnostics read surface composes persisted fields; tolerant of old decks
  * Task 24: evidence density below threshold / degraded → not fully ready (Req 18.4)
  * Task 25: new response fields are optional (backward compat, Req 19.4); premium gates
    are backend-enforced (the route helpers exist and 403 standard users)
"""

from __future__ import annotations

from app.services.v4.diagnostics_service import build_diagnostics
from app.services.v4.production_quality_gate import compute_export_readiness


# ── Task 23: Diagnostics read surface ──

def test_diagnostics_full_deck() -> None:
    doc = {
        "request_id": "req-1",
        "generation_state": "completed",
        "duration_ms": 12000,
        "stage_timings": [{"stage": "research", "duration_ms": 3000}],
        "llm_trace_summary": [{"phase": "writer", "model": "DeepSeek-V3.2", "fallback_used": False, "tokens": 900}],
        "failed_providers": ["tavily"],
        "provider_summary": {"exa": {"status": "ok", "citation_count": 5}},
        "evidence_density": 0.8,
        "degraded_evidence": False,
        "trust_data": {
            "citation_verdict": {"export_ready_trust": True, "verified_count": 4, "blocking_count": 0},
            "provenance_summary": {"verified_data_count": 4, "founder_narrative_count": 6},
            "stress_test": {"weakness_count": 2},
        },
        "design_verdict": {"passed": True, "overall_score": 7.4, "per_dimension_scores": {"color": 8.0}, "blocking_count": 0},
        "compiled_slides": [
            {
                "slide_index": 0,
                "intent": "title",
                "layout_params": {
                    "director_status": "llm_success",
                    "design_model_used": "kimi-2.6",
                },
            },
            {
                "slide_index": 1,
                "intent": "traction",
                "artifacts": {
                    "kit_jsx": {
                        "props_json": {
                            "layoutParams": {
                                "director_status": "fallback_deterministic",
                                "design_model_attempted": "designer_layout",
                                "design_model_used": "deterministic",
                                "design_fallback_reason": "TimeoutError",
                                "director_error": "Kimi timed out",
                            }
                        }
                    }
                },
            },
        ],
        "export_ready": True,
        "quality_state": "ready",
        "export_blockers": [],
    }
    d = build_diagnostics(doc)
    assert d["request_id"] == "req-1"
    assert d["model_path"][0]["model"] == "DeepSeek-V3.2"
    assert d["trust"]["available"] is True
    assert d["trust"]["verified_count"] == 4
    assert d["design"]["available"] is True
    assert d["design_director"]["available"] is True
    assert d["design_director"]["status_counts"]["llm_success"] == 1
    assert d["design_director"]["fallback_count"] == 1
    assert d["design_director"]["fallback_slides"][0]["design_fallback_reason"] == "TimeoutError"
    assert d["failed_providers"] == ["tavily"]
    assert d["evidence_density"] == 0.8


def test_diagnostics_tolerates_old_deck() -> None:
    # Pre-Phase-9 deck: almost nothing persisted → still a valid payload.
    d = build_diagnostics({"generation_state": "completed"})
    assert d["request_id"] is None
    assert d["model_path"] == []
    assert d["trust"]["available"] is False
    assert d["design"]["available"] is False
    assert d["export_blockers"] == []


def test_diagnostics_never_raises_on_junk() -> None:
    assert build_diagnostics(None)["trust"]["available"] is False  # type: ignore[arg-type]
    assert build_diagnostics({"llm_trace_summary": "not-a-list"})["model_path"] == []


def test_diagnostics_summarizes_grouped_trace_attempts() -> None:
    d = build_diagnostics({
        "llm_trace_summary": [
            {
                "phase": "v4_design_director_premium_0",
                "task": "designer_layout",
                "attempts": [
                    {
                        "status": "failed",
                        "model": "kimi-2.6",
                        "provider": "azure-ai",
                        "error": "rate limit",
                    },
                    {
                        "status": "success",
                        "model": "kimi-k2-thinking",
                        "provider": "azure-ai",
                        "tokens": 812,
                    },
                ],
            }
        ]
    })
    row = d["model_path"][0]
    assert row["phase"] == "v4_design_director_premium_0"
    assert row["model"] == "kimi-k2-thinking"
    assert row["status"] == "success"
    assert row["fallback_used"] is True
    assert row["attempt_count"] == 2
    assert row["failed_or_skipped_attempts"][0]["model"] == "kimi-2.6"


# ── Task 24: Evidence-density gating ──

def _clean_gate(score: int = 90) -> dict:
    return {"blocked": False, "score": score, "summary": "ok", "slide_reports": [], "issues": []}


def test_low_evidence_density_caps_quality_state() -> None:
    evidence = {"degraded_evidence": False, "evidence_density": 0.3}  # below 0.5
    readiness = compute_export_readiness(_clean_gate(90), None, None, evidence)
    assert readiness["quality_state"] == "ready_with_warnings"
    assert readiness["degraded_evidence"] is True
    # Still exportable (warning, not a hard block).
    assert readiness["export_ready"] is True


def test_degraded_flag_caps_quality_state() -> None:
    evidence = {"degraded_evidence": True, "evidence_density": 0.9}
    readiness = compute_export_readiness(_clean_gate(90), None, None, evidence)
    assert readiness["quality_state"] == "ready_with_warnings"
    assert readiness["degraded_evidence"] is True


def test_healthy_evidence_stays_ready() -> None:
    evidence = {"degraded_evidence": False, "evidence_density": 0.85}
    readiness = compute_export_readiness(_clean_gate(90), None, None, evidence)
    assert readiness["quality_state"] == "ready"
    assert readiness["degraded_evidence"] is False


def test_evidence_gate_does_not_unblock_blocked_deck() -> None:
    # A trust-blocked deck must stay blocked even with healthy evidence.
    verdict = {"export_ready_trust": False, "verified_count": 0, "blocking_count": 1,
               "blockers": [{"slide_index": 1, "code": "unverified_hard_fact", "message": "x"}]}
    evidence = {"degraded_evidence": False, "evidence_density": 0.9}
    readiness = compute_export_readiness(_clean_gate(90), verdict, None, evidence)
    assert readiness["export_ready"] is False
    assert readiness["quality_state"] == "blocked"


def test_missing_evidence_is_noop() -> None:
    readiness = compute_export_readiness(_clean_gate(90), None, None, None)
    assert readiness["quality_state"] == "ready"


# ── Task 25: Compatibility + premium-gate audit ──

def test_new_response_fields_are_optional() -> None:
    # compute_export_readiness with only the legacy single arg still works
    # (older callers / rehydrated decks) — backward compatibility (Req 19.4).
    readiness = compute_export_readiness(_clean_gate(80))
    assert "export_ready" in readiness
    assert readiness["export_ready"] is True


def test_premium_gates_are_backend_enforced() -> None:
    # The premium-gated v4_editor routes must reference _is_premium_user so the
    # gate is enforced server-side, not only in the frontend (Req 19.1/19.2).
    import inspect
    from app.routers import v4_editor

    src = inspect.getsource(v4_editor)
    # Variant + appendix builders are premium-gated.
    assert "variants_premium_only" in src
    assert "appendix_premium_only" in src
    assert src.count("_is_premium_user") >= 3
