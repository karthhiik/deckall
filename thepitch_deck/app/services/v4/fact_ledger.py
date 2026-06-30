"""V4 Fact Ledger — per-deck store of grounded hard facts (Trust layer, Group 1).

The Fact Ledger is the trust backbone of the pitch generator. It does NOT
re-scan slides for numbers and it never asks an LLM whether a claim is true —
it *harvests* the tokens already classified by :mod:`numeric_grounder` plus the
field-level provenance already set by :mod:`provenance_guard`, and records each
hard fact with a citation set, a confidence, a source descriptor, a status, and
a last-verified timestamp.

Design posture (mirrors the existing deterministic guards):
  * Determinism over LLM judgement. Status is derived from grounding + citation
    presence, never from a model's opinion.
  * No fabrication. A fact with no citation and no user-provided source is
    recorded as ``unverified`` with confidence 0.0 — it is never invented and
    never silently upgraded.
  * Additive. Consumes existing slide attributes via duck-typing exactly as
    ``provenance_guard`` does; introduces no new requirement on slide classes.

Correctness properties (see design.md):
  * Property 1 — round-trip: ``FactLedger.from_doc(L.to_doc())`` ≡ ``L``.
  * Property 2 — no uncited hard fact is verified.
  * Property 8 — non-fabrication: entries are only ever harvested, never minted.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

import structlog

from app.services.v4.numeric_grounder import classify_slide_tokens
from app.services.v4.provenance_guard import evidence_text as _build_evidence_text

logger = structlog.get_logger(__name__)


# Status vocabulary (subset of the evidence confidence levels used across the
# trust stack). The Fact Ledger only emits the four it can derive deterministically.
STATUS_VERIFIED = "verified"          # grounded in evidence AND carries a citation
STATUS_CORROBORATED = "corroborated"  # grounded in evidence/user-query, no explicit citation
STATUS_UNVERIFIED = "unverified"      # ungrounded and uncited
STATUS_STALE = "stale"               # last-verified older than threshold (set by re-verifier)
STATUS_INFERRED = "inferred"         # transparently derived from a grounded base (e.g. a projection)

_VERIFIED_STATUSES = frozenset({STATUS_VERIFIED, STATUS_CORROBORATED})

# Source descriptors mirror provenance_guard._field_categories outputs.
SOURCE_UPLOADED = "uploaded_doc"
SOURCE_RESEARCH = "research_url"
SOURCE_USER = "user_input"
SOURCE_MODEL = "model_inferred"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Citation:
    """A citation as stored on a ledger entry (decoupled from the research
    Citation dataclass so the ledger doc is self-contained and round-trips)."""
    title: str = ""
    url: str = ""
    source: str = ""

    def to_doc(self) -> dict[str, str]:
        return {"title": self.title, "url": self.url, "source": self.source}

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> "Citation":
        return cls(
            title=str(doc.get("title") or ""),
            url=str(doc.get("url") or ""),
            source=str(doc.get("source") or ""),
        )


@dataclass(frozen=True)
class FactEntry:
    fact_id: str
    slide_index: int
    field: str
    claim_text: str
    normalized_value: str
    fact_kind: str
    citations: tuple[Citation, ...]
    confidence: float
    source_descriptor: str
    status: str
    last_verified_at: str

    @property
    def is_verified(self) -> bool:
        return self.status in _VERIFIED_STATUSES

    def to_doc(self) -> dict[str, Any]:
        return {
            "fact_id": self.fact_id,
            "slide_index": self.slide_index,
            "field": self.field,
            "claim_text": self.claim_text,
            "normalized_value": self.normalized_value,
            "fact_kind": self.fact_kind,
            "citations": [c.to_doc() for c in self.citations],
            "confidence": self.confidence,
            "source_descriptor": self.source_descriptor,
            "status": self.status,
            "last_verified_at": self.last_verified_at,
        }

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> "FactEntry":
        return cls(
            fact_id=str(doc.get("fact_id") or ""),
            slide_index=int(doc.get("slide_index") or 0),
            field=str(doc.get("field") or ""),
            claim_text=str(doc.get("claim_text") or ""),
            normalized_value=str(doc.get("normalized_value") or ""),
            fact_kind=str(doc.get("fact_kind") or "number"),
            citations=tuple(Citation.from_doc(c) for c in (doc.get("citations") or [])),
            confidence=float(doc.get("confidence") or 0.0),
            source_descriptor=str(doc.get("source_descriptor") or SOURCE_MODEL),
            status=str(doc.get("status") or STATUS_UNVERIFIED),
            last_verified_at=str(doc.get("last_verified_at") or ""),
        )


def _stable_fact_id(slide_index: int, field_label: str, normalized_value: str) -> str:
    raw = f"{slide_index}|{field_label}|{normalized_value}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _classify_fact_kind(normalized_value: str, claim_text: str) -> str:
    text = (claim_text or "").lower()
    if "$" in claim_text or normalized_value.rstrip("kmbt").replace(".", "").isdigit() and normalized_value.endswith(("k", "m", "b", "t")):
        if any(w in text for w in ("tam", "market", "sam", "som")):
            return "market_size"
        if any(w in text for w in ("raised", "funding", "round", "seed", "series")):
            return "funding"
        return "funding" if "$" in claim_text else "number"
    if normalized_value.endswith("%"):
        return "number"
    return "number"


def _slide_citations(slide: Any) -> tuple[Citation, ...]:
    raw = getattr(slide, "citations", None) or []
    out: list[Citation] = []
    for c in raw:
        if isinstance(c, dict):
            out.append(Citation(
                title=str(c.get("title") or ""),
                url=str(c.get("url") or ""),
                source=str(c.get("source") or ""),
            ))
        else:  # research Citation dataclass or similar duck type
            out.append(Citation(
                title=str(getattr(c, "title", "") or ""),
                url=str(getattr(c, "url", "") or ""),
                source=str(getattr(c, "source", "") or ""),
            ))
    return tuple(out)


def _source_descriptor_for_slide(slide: Any) -> str:
    """Read the descriptor provenance_guard already computed, if present."""
    raw = getattr(slide, "raw", None)
    if isinstance(raw, dict):
        cats = (raw.get("provenance") or {}).get("field_categories") or {}
        # Prefer the strongest source seen on the slide.
        values = set(cats.values())
        if SOURCE_UPLOADED in values:
            return SOURCE_UPLOADED
        if "user_provided_or_verified_source" in values:
            return SOURCE_USER
        if SOURCE_RESEARCH in values:
            return SOURCE_RESEARCH
    return SOURCE_MODEL


def _slide_dict(slide: Any) -> dict[str, Any]:
    """Duck-typed projection matching numeric_grounder's expected fields."""
    return {
        "headline": getattr(slide, "headline", None),
        "subheadline": getattr(slide, "subheadline", None),
        "body": getattr(slide, "body", None),
        "speaker_notes": getattr(slide, "speaker_notes", None),
        "bullets": getattr(slide, "bullets", None) or [],
        "stat_blocks": getattr(slide, "stat_blocks", None) or [],
        "quote": getattr(slide, "quote", None),
        "chart": getattr(slide, "chart", None),
    }


@dataclass
class FactLedger:
    entries_by_id: dict[str, FactEntry] = field(default_factory=dict)

    # ── Construction ────────────────────────────────────────────────
    @classmethod
    def build_from_deck(
        cls,
        slides: list[Any],
        *,
        research: Any,
        user_query: str = "",
        structured_context: Optional[dict[str, Any]] = None,
    ) -> "FactLedger":
        evidence = _build_evidence_text(
            research=research,
            user_query=user_query,
            structured_context=structured_context,
        )
        user_query_norm = (user_query or "").lower().replace("$", "").replace(",", "")
        ledger = cls()
        for slide in slides:
            ledger._harvest_slide(slide, evidence=evidence, user_query_norm=user_query_norm)
        logger.info("fact_ledger_built", n_entries=len(ledger.entries_by_id))
        return ledger

    def _harvest_slide(self, slide: Any, *, evidence: str, user_query_norm: str) -> None:
        slide_index = int(getattr(slide, "index", 0) or 0)
        citations = _slide_citations(slide)
        source_descriptor = _source_descriptor_for_slide(slide)
        has_citation = bool(citations) or source_descriptor in (SOURCE_UPLOADED, SOURCE_USER)

        for tok in classify_slide_tokens(_slide_dict(slide), evidence_text=evidence):
            if tok.whitelisted:
                # tiny ints / years are not defensible hard facts
                continue
            status, confidence = self._status_for_token(
                grounded=tok.grounded,
                has_citation=has_citation,
                normalised=tok.normalised,
                user_query_norm=user_query_norm,
            )
            fact_id = _stable_fact_id(slide_index, tok.field, tok.normalised)
            self.entries_by_id[fact_id] = FactEntry(
                fact_id=fact_id,
                slide_index=slide_index,
                field=tok.field,
                claim_text=tok.token,
                normalized_value=tok.normalised,
                fact_kind=_classify_fact_kind(tok.normalised, tok.token),
                citations=citations if status in _VERIFIED_STATUSES else (),
                confidence=confidence,
                source_descriptor=source_descriptor if status in _VERIFIED_STATUSES else SOURCE_MODEL,
                status=status,
                last_verified_at=_now_iso() if status in _VERIFIED_STATUSES else "",
            )

    @staticmethod
    def _status_for_token(
        *,
        grounded: bool,
        has_citation: bool,
        normalised: str,
        user_query_norm: str,
    ) -> tuple[str, float]:
        bare = normalised.rstrip("%")
        in_user_query = bool(bare and bare in user_query_norm)
        if grounded and has_citation:
            return STATUS_VERIFIED, 0.95
        if grounded or in_user_query:
            # Grounded in evidence or directly stated by the user, but without
            # an explicit citation attached to the slide.
            return STATUS_CORROBORATED, 0.7
        # Ungrounded and uncited → never verified (Property 2 / Req 1.2, 5.3).
        return STATUS_UNVERIFIED, 0.0

    # ── Access ──────────────────────────────────────────────────────
    def entries(self) -> list[FactEntry]:
        return sorted(
            self.entries_by_id.values(),
            key=lambda e: (e.slide_index, e.field, e.normalized_value),
        )

    def for_slide(self, slide_index: int) -> list[FactEntry]:
        return [e for e in self.entries() if e.slide_index == slide_index]

    def unverified(self) -> list[FactEntry]:
        return [e for e in self.entries() if e.status == STATUS_UNVERIFIED]

    def verified_count(self) -> int:
        return sum(1 for e in self.entries_by_id.values() if e.is_verified)

    def add_entry(self, entry: "FactEntry") -> None:
        """Insert or replace a single entry, keyed by fact_id (round-trip safe).

        Used by the Appendix Intelligence Engine to register derived/quantitative
        appendix claims into the ledger (Req 13.4) without re-harvesting slides.
        """
        self.entries_by_id[entry.fact_id] = entry

    def replace_slide_entries(self, slide_index: int, other: "FactLedger") -> None:
        """Single-slide regen support (Req 1.5): swap only this slide's entries,
        leaving every other slide's entries untouched."""
        self.entries_by_id = {
            fid: e for fid, e in self.entries_by_id.items() if e.slide_index != slide_index
        }
        for e in other.for_slide(slide_index):
            self.entries_by_id[e.fact_id] = e

    # ── Serialization (Property 1 round-trip) ───────────────────────
    def to_doc(self) -> dict[str, Any]:
        return {"entries": [e.to_doc() for e in self.entries()]}

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> "FactLedger":
        ledger = cls()
        for entry_doc in (doc.get("entries") or []):
            entry = FactEntry.from_doc(entry_doc)
            ledger.entries_by_id[entry.fact_id] = entry
        return ledger


__all__ = [
    "Citation",
    "FactEntry",
    "FactLedger",
    "STATUS_VERIFIED",
    "STATUS_CORROBORATED",
    "STATUS_UNVERIFIED",
    "STATUS_STALE",
    "STATUS_INFERRED",
    "SOURCE_UPLOADED",
    "SOURCE_RESEARCH",
    "SOURCE_USER",
    "SOURCE_MODEL",
]
