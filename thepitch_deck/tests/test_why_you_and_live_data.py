"""Tests for Task 9 (Why-You slide) and Phase 5 (Live Data Slide Service).

Both are built on REAL/verified contracts with graceful degradation — these
tests assert the no-fabrication + omit-when-empty behavior.
"""

from __future__ import annotations

from app.services.v4.why_you_slide_builder import (
    InvestorProfile,
    build_why_you_slide,
    build_why_you_slides,
    fetch_investor_graph,
)
from app.services.v4.live_data_slide_service import (
    StaticResearchSource,
    is_live_slide,
    is_stale,
    refresh_deck_live_slides,
    refresh_live_slide,
)
from app.services.v4.parallel_writer import GeneratedSlide


# ── Task 9 — Why-You slide ──

_FOUNDER = {
    "founderDetails": {
        "stage": "seed",
        "industries": ["AI", "SaaS"],
        "geographicPreference": "global",
    }
}

# Shape copied verbatim from server5/sample_responses.json corpus.
_INVESTOR_RAW = {
    "entity_id": "ent_seed_2", "name": "Surge VC", "organization": "Surge VC",
    "country": "in", "stages": ["seed"], "sectors": ["AI", "SaaS"],
    "verification_tier": "verified", "momentum_tier": "hot",
    "contactability_tier": "public_form",
}


def test_no_fetcher_means_no_data() -> None:
    res = fetch_investor_graph(_FOUNDER, fetcher=None)
    assert res.available is False
    assert res.investors == ()


def test_fetch_parses_verified_corpus_shape() -> None:
    res = fetch_investor_graph(_FOUNDER, fetcher=lambda _ctx: {"corpus": [_INVESTOR_RAW]})
    assert res.available is True
    assert res.investors[0].name == "Surge VC"
    assert "ai" in {s.lower() for s in res.investors[0].sectors}


def test_fetch_degrades_on_error() -> None:
    def boom(_ctx):
        raise RuntimeError("proxy down")
    res = fetch_investor_graph(_FOUNDER, fetcher=boom)
    assert res.available is False


def test_why_you_uses_only_verified_overlap_and_cites() -> None:
    inv = InvestorProfile.from_raw(_INVESTOR_RAW)
    slide = build_why_you_slide(_FOUNDER, inv, fetched_at="2026-06-06T00:00:00Z")
    assert slide is not None
    # Every bullet cites the investor entity_id (no uncited claim).
    assert all(b["source_entity_id"] == "ent_seed_2" for b in slide.bullets)
    # Sector + stage overlap surfaced from verified fields.
    joined = " ".join(b["text"].lower() for b in slide.bullets)
    assert "ai" in joined or "saas" in joined
    assert "seed" in joined


def test_why_you_omitted_when_no_overlap() -> None:
    # An investor with no sector/stage/geo overlap → omit (never fabricate).
    mismatch = InvestorProfile.from_raw({
        "entity_id": "x", "name": "Mismatch Capital", "organization": "Mismatch",
        "country": "br", "stages": ["series c"], "sectors": ["biotech"],
        "verification_tier": "likely_legit",
    })
    founder = {"founderDetails": {"stage": "seed", "industries": ["AI"], "geographicPreference": "in"}}
    slide = build_why_you_slide(founder, mismatch, fetched_at="2026-06-06T00:00:00Z")
    assert slide is None


def test_build_why_you_slides_empty_when_graph_unavailable() -> None:
    res = fetch_investor_graph(_FOUNDER, fetcher=None)
    assert build_why_you_slides(_FOUNDER, res) == []


def test_thesis_only_included_when_present() -> None:
    raw = dict(_INVESTOR_RAW, thesis="Vertical AI agents in dev tools are undervalued.")
    inv = InvestorProfile.from_raw(raw)
    slide = build_why_you_slide(_FOUNDER, inv, fetched_at="2026-06-06T00:00:00Z")
    assert any("thesis" in b["text"].lower() for b in slide.bullets)


# ── Phase 5 — Live Data Slide Service ──

def test_live_intent_detection() -> None:
    assert is_live_slide(GeneratedSlide(index=0, intent="market", headline="x")) is True
    assert is_live_slide(GeneratedSlide(index=1, intent="team", headline="x")) is False


def test_disabled_by_default_is_noop() -> None:
    slides = [GeneratedSlide(index=0, intent="market", headline="x"),
              GeneratedSlide(index=1, intent="team", headline="y")]
    out = refresh_deck_live_slides(slides, {}, source=None, enabled=False)
    assert out["enabled"] is False
    assert out["live_slide_indices"] == [0]
    assert out["outcomes"] == []


def test_source_unavailable_retains_values_not_stale_when_recent() -> None:
    src = StaticResearchSource(research_fn=lambda i, c: None)  # always empty
    from datetime import datetime, timezone
    recent = datetime.now(timezone.utc).isoformat()
    data, outcome = refresh_live_slide("market", {}, source=src, current_last_verified_at=recent)
    assert data is None
    assert outcome.refreshed is False
    assert outcome.stale is False  # recent → not stale


def test_successful_refresh_updates_timestamp() -> None:
    src = StaticResearchSource(research_fn=lambda i, c: {"value": "$40B"})
    data, outcome = refresh_live_slide("market", {}, source=src, current_last_verified_at=None)
    assert data == {"value": "$40B"}
    assert outcome.refreshed is True
    assert outcome.last_verified_at


def test_old_timestamp_is_stale() -> None:
    assert is_stale("2000-01-01T00:00:00Z") is True
    assert is_stale(None) is False  # unknown age → not fabricated stale
