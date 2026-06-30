"""V4 Appendix Intelligence Engine — Phase 7, Task 18.

Assembles post-meeting appendix material from REAL inputs only — the Fact
Ledger, the founder's structured input, and the deck's own slides. It never
fabricates a financial number, a cap-table entry, or a customer quote. Sections
with no grounding are omitted; a deck always gets at least one section via a
grounded diligence-questions fallback (Req 13.3).

Sections (Req 13.1):
  * financial_model       — 3 scenarios (conservative/base/aggressive) derived
                            from a grounded base metric (ARR/MRR/revenue). The
                            multipliers are explicit, labeled assumptions; the
                            base must be real or the section is omitted.
  * cap_table             — only from founder-provided fundraising/cap-table input.
  * tech_architecture     — from a solution/product slide's diagram or body.
  * customer_synthesis    — from quote slides / research testimonials present.
  * diligence_questions   — fallback, grounded in the pre-mortem (always available
                            when there are slides).

Quantitative claims are returned as ledger-ready records (Req 13.4); the caller
registers them into the Fact Ledger. Projections are status ``inferred`` and
reference the grounded base — they are never marked ``verified``.

Deterministic + degradation-safe: no LLM; any error yields an empty report.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import structlog

from app.services.v4.fact_ledger import (
    Citation,
    FactEntry,
    FactLedger,
    STATUS_CORROBORATED,
    STATUS_INFERRED,
    SOURCE_USER,
)

logger = structlog.get_logger(__name__)

# Sentinel slide index for appendix-origin facts (not a real slide).
APPENDIX_SLIDE_INDEX = -1

# Scenario multipliers applied to a grounded base metric. Explicit + labeled.
_SCENARIOS = (
    ("conservative", 0.7),
    ("base", 1.0),
    ("aggressive", 1.5),
)


@dataclass(frozen=True)
class AppendixSection:
    section_id: str
    title: str
    kind: str
    content: dict[str, Any]
    needs_founder_input: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "section_id": self.section_id,
            "title": self.title,
            "kind": self.kind,
            "content": self.content,
            "needs_founder_input": self.needs_founder_input,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AppendixSection":
        return cls(
            section_id=str(d.get("section_id") or ""),
            title=str(d.get("title") or ""),
            kind=str(d.get("kind") or ""),
            content=dict(d.get("content") or {}),
            needs_founder_input=bool(d.get("needs_founder_input", False)),
        )


@dataclass(frozen=True)
class AppendixReport:
    sections: tuple[AppendixSection, ...] = field(default_factory=tuple)
    # Ledger-ready quantitative claims (registered by the caller).
    quantitative_claims: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sections": [s.to_dict() for s in self.sections],
            "section_count": len(self.sections),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AppendixReport":
        return cls(
            sections=tuple(AppendixSection.from_dict(s) for s in (d.get("sections") or [])),
        )


def _num(value: Any) -> Optional[float]:
    try:
        f = float(value)
        return f if f == f else None  # reject NaN
    except (TypeError, ValueError):
        return None


def _fmt_money(n: float) -> str:
    if n >= 1_000_000_000:
        return f"${n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"${n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"${n / 1_000:.1f}K"
    return f"${n:,.0f}"


def _appendix_fact(label: str, value: str, *, status: str, base_source: str) -> FactEntry:
    fact_id = hashlib.sha1(f"appendix|{label}|{value}".encode("utf-8")).hexdigest()[:16]
    return FactEntry(
        fact_id=fact_id,
        slide_index=APPENDIX_SLIDE_INDEX,
        field=f"appendix.{label}",
        claim_text=f"{label}: {value}",
        normalized_value=value,
        fact_kind="projection",
        citations=(Citation(title=base_source, url="", source="founder_input"),) if base_source else (),
        confidence=0.6 if status == STATUS_INFERRED else 0.7,
        source_descriptor=SOURCE_USER,
        status=status,
        last_verified_at=datetime.now(timezone.utc).isoformat(),
    )


def _financials_ctx(structured_context: Optional[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(structured_context, dict):
        return {}
    fin = structured_context.get("financials")
    return fin if isinstance(fin, dict) else {}


def _build_financial_model(structured_context: Optional[dict[str, Any]]) -> tuple[Optional[AppendixSection], list[dict[str, Any]]]:
    """3-scenario model from a grounded base metric. Omitted if no real base."""
    fin = _financials_ctx(structured_context)
    base = None
    base_label = ""
    for key, label in (("arr", "ARR"), ("mrr", "MRR"), ("revenue", "Revenue")):
        v = _num(fin.get(key))
        if v and v > 0:
            base, base_label = v, label
            break
    if base is None:
        # No grounded base → do NOT invent numbers.
        return (
            AppendixSection(
                section_id="financial_model",
                title="Financial Model",
                kind="financial_model",
                content={"note": "Provide ARR/MRR/revenue to generate scenario projections."},
                needs_founder_input=True,
            ),
            [],
        )
    # MRR → annualize for a comparable base.
    annual_base = base * 12 if base_label == "MRR" else base
    growth = _num(fin.get("revenue_growth_pct"))
    scenarios = []
    claims: list[dict[str, Any]] = []
    for name, mult in _SCENARIOS:
        projected = annual_base * mult
        value_str = _fmt_money(projected)
        scenarios.append({
            "scenario": name,
            "multiplier": mult,
            "year1_revenue": value_str,
            "assumption": f"{int(mult * 100)}% of base {base_label} ({_fmt_money(annual_base)})",
        })
        claims.append({
            "label": f"y1_revenue_{name}",
            "value": value_str,
            "status": STATUS_INFERRED,
            "base_source": f"founder-provided {base_label}",
        })
    content = {
        "base_metric": base_label,
        "base_value": _fmt_money(annual_base),
        "growth_pct": growth,
        "scenarios": scenarios,
        "disclaimer": "Scenarios are modeled from your stated base via fixed multipliers, not forecasts.",
    }
    return AppendixSection(
        section_id="financial_model", title="Financial Model (3 Scenarios)",
        kind="financial_model", content=content,
    ), claims


def _build_cap_table(structured_context: Optional[dict[str, Any]]) -> tuple[Optional[AppendixSection], list[dict[str, Any]]]:
    if not isinstance(structured_context, dict):
        return None, []
    fund = structured_context.get("fundraising")
    if not isinstance(fund, dict) or not fund:
        return None, []
    amount = _num(fund.get("amount"))
    rows = []
    claims: list[dict[str, Any]] = []
    if amount and amount > 0:
        rows.append({"item": "Round size", "value": _fmt_money(amount)})
        claims.append({
            "label": "round_size", "value": _fmt_money(amount),
            "status": STATUS_CORROBORATED, "base_source": "founder-provided fundraising",
        })
    use = fund.get("use_of_funds")
    if isinstance(use, list) and use:
        rows.append({"item": "Use of funds", "value": ", ".join(str(u) for u in use[:8])})
    valuation = _num(fund.get("valuation") or fund.get("pre_money_valuation"))
    if valuation and valuation > 0:
        rows.append({"item": "Pre-money valuation", "value": _fmt_money(valuation)})
        if amount:
            dilution = amount / (valuation + amount) * 100
            rows.append({"item": "Implied new-investor stake", "value": f"~{dilution:.1f}%"})
    if not rows:
        return None, []
    return AppendixSection(
        section_id="cap_table", title="Round & Cap-Table Summary",
        kind="cap_table", content={"rows": rows},
    ), claims


def _build_tech_architecture(slides: list[Any]) -> Optional[AppendixSection]:
    for s in slides:
        intent = str(getattr(s, "intent", "") or "").lower()
        diagram = getattr(s, "diagram", None)
        if intent in {"solution", "product", "how_it_works", "architecture"} and isinstance(diagram, dict) and diagram.get("nodes"):
            return AppendixSection(
                section_id="tech_architecture", title="Technical Architecture",
                kind="tech_architecture",
                content={"diagram": diagram, "source_slide_index": int(getattr(s, "index", 0) or 0)},
            )
    # Fallback to a solution slide's body text if no diagram.
    for s in slides:
        intent = str(getattr(s, "intent", "") or "").lower()
        body = str(getattr(s, "body", "") or "")
        if intent in {"solution", "product", "how_it_works"} and body.strip():
            return AppendixSection(
                section_id="tech_architecture", title="Technical Deep-Dive",
                kind="tech_architecture",
                content={"summary": body[:600], "source_slide_index": int(getattr(s, "index", 0) or 0)},
            )
    return None


def _build_customer_synthesis(slides: list[Any]) -> Optional[AppendixSection]:
    quotes = []
    for s in slides:
        q = getattr(s, "quote", None)
        if isinstance(q, dict) and str(q.get("text") or "").strip():
            quotes.append({"text": q.get("text"), "author": q.get("author") or ""})
    if not quotes:
        return None
    return AppendixSection(
        section_id="customer_synthesis", title="Customer Voice",
        kind="customer_synthesis", content={"quotes": quotes[:6]},
    )


def _build_diligence_questions(pre_mortem: Optional[dict[str, Any]]) -> Optional[AppendixSection]:
    if not isinstance(pre_mortem, dict):
        return None
    questions = pre_mortem.get("questions") or []
    if not questions:
        return None
    return AppendixSection(
        section_id="diligence_questions", title="Diligence Q&A (Pre-Mortem)",
        kind="diligence_questions",
        content={"questions": questions[:20]},
    )


def build_appendix(
    slides: list[Any],
    fact_ledger: Optional[FactLedger],
    structured_context: Optional[dict[str, Any]] = None,
    *,
    pre_mortem: Optional[dict[str, Any]] = None,
) -> AppendixReport:
    """Assemble the appendix from real inputs only. Guarantees >= 1 section."""
    try:
        sections: list[AppendixSection] = []
        claims: list[dict[str, Any]] = []

        fin_section, fin_claims = _build_financial_model(structured_context)
        # Only include the financial section if it has real scenarios OR is an
        # explicit founder-input prompt (still useful, clearly labeled).
        if fin_section is not None:
            sections.append(fin_section)
            claims.extend(fin_claims)

        cap_section, cap_claims = _build_cap_table(structured_context)
        if cap_section is not None:
            sections.append(cap_section)
            claims.extend(cap_claims)

        tech = _build_tech_architecture(slides)
        if tech is not None:
            sections.append(tech)

        cust = _build_customer_synthesis(slides)
        if cust is not None:
            sections.append(cust)

        # Guarantee >= 1 grounded section via the pre-mortem diligence fallback.
        data_sections = [s for s in sections if not s.needs_founder_input]
        if not data_sections:
            dq = _build_diligence_questions(pre_mortem)
            if dq is not None:
                sections.append(dq)

        report = AppendixReport(
            sections=tuple(sections),
            quantitative_claims=tuple(claims),
        )
        logger.info(
            "appendix_built",
            sections=[s.section_id for s in sections],
            claims=len(claims),
        )
        return report
    except Exception as exc:  # pragma: no cover - degradation safety
        logger.error("appendix_build_failed", error=str(exc)[:200])
        return AppendixReport(sections=(), quantitative_claims=())


def register_claims_in_ledger(
    fact_ledger: FactLedger,
    claims: list[dict[str, Any]] | tuple[dict[str, Any], ...],
) -> int:
    """Register appendix quantitative claims into the Fact Ledger (Req 13.4).

    Projections land as ``inferred`` (never ``verified``) and reference their
    grounded base, so they are tracked without ever blocking the main-deck
    Citation Guard (which only blocks on ``unverified``).
    """
    n = 0
    for c in claims:
        try:
            entry = _appendix_fact(
                label=str(c.get("label") or "claim"),
                value=str(c.get("value") or ""),
                status=str(c.get("status") or STATUS_INFERRED),
                base_source=str(c.get("base_source") or ""),
            )
            fact_ledger.add_entry(entry)
            n += 1
        except Exception:  # pragma: no cover
            continue
    return n


__all__ = [
    "APPENDIX_SLIDE_INDEX",
    "AppendixSection",
    "AppendixReport",
    "build_appendix",
    "register_claims_in_ledger",
]
