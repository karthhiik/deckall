"""V4 Provenance Classifier — verified_data vs founder_narrative labeling.

Trust layer, Group 1, Task 2. Labels every slide content element as exactly one
of ``verified_data`` or ``founder_narrative`` so the deck stays both trustworthy
and human (Req 2). It does NOT strip or rewrite content — it only annotates.

Rules (Req 2.2 / 2.3, Property 6):
  * Data source wins over generation method. A field that traces to a verified /
    corroborated Fact-Ledger entry, OR to a user-provided / uploaded / research
    source, is ``verified_data`` even if a language model phrased it.
  * Framing, vision, problem statements, founder story, and narrative bridges
    that do not trace to a verified fact or user input are ``founder_narrative``.
  * Totality: every present content field receives exactly one label.

Reads the per-field source descriptors that ``provenance_guard`` already wrote to
``slide.raw["provenance"]["field_categories"]`` (uploaded_doc / research_url /
user_provided_or_verified_source / model_inferred). Writes labels + fact refs back
to ``slide.raw["provenance"]``.
"""

from __future__ import annotations

from typing import Any, Optional

import structlog

from app.services.v4.fact_ledger import (
    FactLedger,
    SOURCE_RESEARCH,
    SOURCE_UPLOADED,
)

logger = structlog.get_logger(__name__)

VERIFIED_DATA = "verified_data"
FOUNDER_NARRATIVE = "founder_narrative"

# Source descriptors (from provenance_guard._field_categories) that mean the
# field is backed by data rather than raw model generation.
_VERIFIED_SOURCES = {
    SOURCE_UPLOADED,                      # "uploaded_doc"
    SOURCE_RESEARCH,                      # "research_url"
    "user_provided_or_verified_source",  # team_members etc.
}

# Content fields a slide may carry (mirrors provenance_guard._field_categories).
_CONTENT_FIELDS = (
    "headline",
    "subheadline",
    "body",
    "bullets",
    "stat_blocks",
    "chart",
    "table",
    "timeline",
    "comparison",
    "quote",
    "team_members",
)


def _field_has_value(slide: Any, field: str) -> bool:
    value = getattr(slide, field, None)
    return value not in (None, "", [], {})


def classify_slide(slide: Any, fact_ledger: Optional[FactLedger] = None) -> dict[str, str]:
    """Return {field: 'verified_data'|'founder_narrative'} for one slide and
    persist the labels onto ``slide.raw['provenance']``.

    Deterministic and side-effect-light: only writes the ``labels`` and
    ``fact_refs`` keys under the existing provenance dict.
    """
    raw = getattr(slide, "raw", None)
    if not isinstance(raw, dict):
        raw = {}
        setattr(slide, "raw", raw)
    provenance = raw.setdefault("provenance", {})
    field_categories: dict[str, str] = provenance.get("field_categories") or {}

    slide_index = int(getattr(slide, "index", 0) or 0)
    fact_fields: set[str] = set()
    if fact_ledger is not None:
        for entry in fact_ledger.for_slide(slide_index):
            if entry.is_verified:
                # numeric_grounder field labels look like "stat_blocks[0].value";
                # map them back to the base content field.
                fact_fields.add(_base_field(entry.field))

    labels: dict[str, str] = {}
    fact_refs: dict[str, str] = {}
    for field in _CONTENT_FIELDS:
        if not _field_has_value(slide, field):
            continue
        source = field_categories.get(field)
        backed_by_fact = field in fact_fields
        if backed_by_fact or source in _VERIFIED_SOURCES:
            labels[field] = VERIFIED_DATA
        else:
            labels[field] = FOUNDER_NARRATIVE
        if backed_by_fact and fact_ledger is not None:
            ref = next(
                (e.fact_id for e in fact_ledger.for_slide(slide_index)
                 if e.is_verified and _base_field(e.field) == field),
                None,
            )
            if ref:
                fact_refs[field] = ref

    provenance["labels"] = labels
    if fact_refs:
        provenance["fact_refs"] = fact_refs

    logger.debug(
        "provenance_classified",
        slide_index=slide_index,
        verified=sum(1 for v in labels.values() if v == VERIFIED_DATA),
        narrative=sum(1 for v in labels.values() if v == FOUNDER_NARRATIVE),
    )
    return labels


def _base_field(field_label: str) -> str:
    """'stat_blocks[0].value' -> 'stat_blocks'; 'bullets[2]' -> 'bullets'."""
    for sep in ("[", "."):
        if sep in field_label:
            field_label = field_label.split(sep, 1)[0]
    return field_label


def classify_deck(slides: list[Any], fact_ledger: Optional[FactLedger] = None) -> dict[int, dict[str, str]]:
    """Classify every slide; returns {slide_index: {field: label}}."""
    out: dict[int, dict[str, str]] = {}
    for slide in slides:
        idx = int(getattr(slide, "index", 0) or 0)
        out[idx] = classify_slide(slide, fact_ledger)
    return out


def summarize(slides: list[Any]) -> dict[str, int]:
    """Deck-level counts for the presentation `provenance_summary` field."""
    verified = 0
    narrative = 0
    for slide in slides:
        raw = getattr(slide, "raw", None)
        labels = (raw or {}).get("provenance", {}).get("labels", {}) if isinstance(raw, dict) else {}
        for label in labels.values():
            if label == VERIFIED_DATA:
                verified += 1
            elif label == FOUNDER_NARRATIVE:
                narrative += 1
    return {"verified_data_count": verified, "founder_narrative_count": narrative}


__all__ = [
    "VERIFIED_DATA",
    "FOUNDER_NARRATIVE",
    "classify_slide",
    "classify_deck",
    "summarize",
]
