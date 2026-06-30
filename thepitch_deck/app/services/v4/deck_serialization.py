"""V4 Deck Serialization — Phase 8, Task 22 / 22.1.

A single, lossless JSON contract for exporting and restoring a V4 deck. It
guarantees Property 7 (Req 16.4): exporting a deck to JSON and restoring it
yields an equivalent deck, INCLUDING Fact-Ledger references and per-field
provenance labels.

The export endpoint and the property test both go through these functions so the
round-trip contract cannot drift between them.

Schema (``schema_version`` = 2):
  {
    "schema_version": 2,
    "project_id", "title", "company_name", "purpose", "narrative_arc",
    "industry", "design_tokens",
    "trust": { "fact_ledger", "provenance_summary", "citation_verdict" } | null,
    "slide_count",
    "slides": [ <slide DTO incl. "provenance": {labels, fact_refs} > ]
  }

Everything is JSON-native (str/int/float/bool/list/dict/None). Datetimes must
already be ISO strings in the DTOs (the v4_editor DTO builder enforces this).
"""

from __future__ import annotations

import json
from typing import Any, Mapping, Optional, Sequence

DECK_EXPORT_SCHEMA_VERSION = 2


def build_deck_export(
    *,
    project: Mapping[str, Any],
    slide_dtos: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Assemble the lossless export payload from a presentation doc + slide DTOs.

    ``project`` is the Mongo presentation document (or a projection of it);
    ``slide_dtos`` are the public slide DTOs (which already carry ``provenance``).
    Trust artifacts (fact ledger + provenance summary + citation verdict) are
    included so a restore is faithful (Req 16.4).
    """
    trust_raw = project.get("trust_data") if isinstance(project, Mapping) else None
    trust: Optional[dict[str, Any]] = None
    if isinstance(trust_raw, Mapping):
        trust = {
            "fact_ledger": trust_raw.get("fact_ledger"),
            "provenance_summary": trust_raw.get("provenance_summary"),
            "citation_verdict": trust_raw.get("citation_verdict"),
        }

    slides = [dict(s) for s in slide_dtos]
    return {
        "schema_version": DECK_EXPORT_SCHEMA_VERSION,
        "project_id": str(project.get("project_id") or project.get("_id") or ""),
        "title": str(project.get("title") or ""),
        "company_name": str(project.get("company_name") or ""),
        "purpose": str(project.get("purpose") or ""),
        "narrative_arc": str(project.get("narrative_arc") or ""),
        "industry": str(project.get("industry") or ""),
        "design_tokens": project.get("design_tokens") or {},
        "design_verdict": project.get("design_verdict"),
        "trust": trust,
        "slide_count": len(slides),
        "slides": slides,
    }


def deck_to_json(payload: Mapping[str, Any]) -> str:
    """Serialize a deck export payload to a JSON string (stable key order)."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)


def deck_from_json(json_str: str) -> dict[str, Any]:
    """Parse a deck export JSON string back into a payload dict."""
    data = json.loads(json_str)
    if not isinstance(data, dict):
        raise ValueError("deck export root must be a JSON object")
    return data


def restore_deck(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize an export payload into a canonical restored deck form.

    Idempotent: ``restore_deck(restore_deck(x)) == restore_deck(x)``. Used by the
    round-trip property test to compare pre/post export equivalence regardless of
    key ordering or transport encoding.
    """
    slides = []
    for s in payload.get("slides") or []:
        if isinstance(s, Mapping):
            slides.append(dict(s))
    return {
        "schema_version": int(payload.get("schema_version") or DECK_EXPORT_SCHEMA_VERSION),
        "project_id": str(payload.get("project_id") or ""),
        "title": str(payload.get("title") or ""),
        "company_name": str(payload.get("company_name") or ""),
        "purpose": str(payload.get("purpose") or ""),
        "narrative_arc": str(payload.get("narrative_arc") or ""),
        "industry": str(payload.get("industry") or ""),
        "design_tokens": payload.get("design_tokens") or {},
        "design_verdict": payload.get("design_verdict"),
        "trust": payload.get("trust"),
        "slide_count": int(payload.get("slide_count") or len(slides)),
        "slides": slides,
    }


def roundtrip(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Convenience: serialize → parse → restore. The result must equal
    ``restore_deck(payload)`` for any valid payload (Property 7)."""
    return restore_deck(deck_from_json(deck_to_json(payload)))


__all__ = [
    "DECK_EXPORT_SCHEMA_VERSION",
    "build_deck_export",
    "deck_to_json",
    "deck_from_json",
    "restore_deck",
    "roundtrip",
]
