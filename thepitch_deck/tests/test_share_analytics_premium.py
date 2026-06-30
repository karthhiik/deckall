"""Tests for Issue #10/#11 — premium share gating + enriched analytics.

  * share/analytics/intel endpoints are premium-gated (backend-enforced 403).
  * aggregate_share_analytics computes device/geo/CTA breakdowns + a transparent
    fundraising-readiness score from REAL events only (empty when absent).
"""

from __future__ import annotations

import inspect
from datetime import datetime, timezone

from app.routers import v4_share
from app.services.v4.share_analytics import aggregate_share_analytics


def _ev(t: str, sid: str, **kw):
    base = {"event_type": t, "viewer_session_id": sid, "occurred_at": datetime.now(timezone.utc)}
    base.update(kw)
    return base


# ── #10 premium gating ──

def test_share_endpoints_are_premium_gated() -> None:
    src = inspect.getsource(v4_share)
    assert "share_premium_only" in src
    assert "analytics_premium_only" in src
    assert "intel_premium_only" in src
    # And the gate uses the backend premium check, not a frontend flag.
    assert "_is_premium_user" in src


# ── #11 enriched analytics from real events ──

def test_device_geo_cta_breakdowns_counted() -> None:
    events = [
        _ev("view_start", "s1", device="mobile", country="US"),
        _ev("slide_advance", "s1", slide_index=1, dwell_ms=5000, device="mobile", country="US"),
        _ev("slide_click", "s1", slide_index=2, is_cta=True),
        _ev("view_start", "s2", device="desktop", country="IN"),
        _ev("completed", "s2", slide_index=5, dwell_ms=70000),
    ]
    out = aggregate_share_analytics(events=events, total_slides=6)
    assert out["device_breakdown"].get("mobile", 0) >= 1
    assert out["device_breakdown"].get("desktop", 0) >= 1
    assert out["geo_breakdown"].get("US", 0) >= 1
    assert out["geo_breakdown"].get("IN", 0) >= 1
    assert out["cta_clicks"] == 1


def test_no_device_geo_events_means_empty_not_fabricated() -> None:
    events = [_ev("view_start", "s1"), _ev("slide_advance", "s1", slide_index=1, dwell_ms=1000)]
    out = aggregate_share_analytics(events=events, total_slides=4)
    assert out["device_breakdown"] == {}
    assert out["geo_breakdown"] == {}
    assert out["cta_clicks"] == 0


def test_readiness_score_only_with_sufficient_signal() -> None:
    # < 3 sessions → no score (no fabrication).
    out = aggregate_share_analytics(events=[_ev("view_start", "s1")], total_slides=6)
    assert out["fundraising_readiness_score"] is None
    # >= 3 sessions with engagement → numeric score in range.
    events = []
    for i in range(3):
        sid = f"s{i}"
        events += [
            _ev("view_start", sid),
            _ev("slide_advance", sid, slide_index=1, dwell_ms=30000),
            _ev("completed", sid, slide_index=5, dwell_ms=30000),
        ]
    out = aggregate_share_analytics(events=events, total_slides=6)
    assert out["fundraising_readiness_score"] is not None
    assert 0 <= out["fundraising_readiness_score"] <= 100
