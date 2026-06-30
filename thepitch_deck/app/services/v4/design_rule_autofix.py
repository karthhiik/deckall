"""V4 Design-Rule Auto-Fix — Issue #8.

Applies SAFE, deterministic design-rule corrections to generated slides. It
complements `design_quality_gate` (which scores/flags) by actually repairing the
mechanical violations that don't require an LLM:

  * too_many_bullets   → trim to the 5 strongest (longest-signal) bullets
  * duplicate_bullets  → drop exact/near-duplicate bullets
  * banned_language    → strip banned marketing phrases from text fields
  * placeholder_text   → remove leftover $X / TBD / [placeholder] tokens
  * whitespace         → collapse runs of whitespace

It NEVER fabricates replacement copy (rewriting a weak headline needs the LLM and
is left to the regeneration path). It NEVER removes a slide's only content. Each
change is recorded so the UI can show exactly what was auto-fixed.

Operates on plain slide dicts (the DTO/source shape) so it works in the editor,
the pipeline, and tests. Pure + idempotent: re-running yields no further changes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

import structlog

from app.services.v4.parallel_writer import BANNED_PHRASES

logger = structlog.get_logger(__name__)

_MAX_BULLETS = 5
_PLACEHOLDER_RE = re.compile(
    r"(\$[XYZ]\b|\b[XYZ]%|\bTBD\b|\bN/?A\b|\[[^\]]*placeholder[^\]]*\]|\blorem ipsum\b)",
    re.IGNORECASE,
)
_WS_RE = re.compile(r"\s+")
_TEXT_FIELDS = ("headline", "subheadline", "body")
# Sort banned phrases longest-first so multi-word phrases strip before substrings.
_BANNED_SORTED = sorted(BANNED_PHRASES, key=len, reverse=True)


@dataclass(frozen=True)
class AutoFix:
    slide_index: int
    rule: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {"slide_index": self.slide_index, "rule": self.rule, "detail": self.detail}


@dataclass
class AutoFixResult:
    fixes: list[AutoFix] = field(default_factory=list)
    slides_changed: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "fixes": [f.to_dict() for f in self.fixes],
            "slides_changed": self.slides_changed,
            "fix_count": len(self.fixes),
        }


def _bullet_text(b: Any) -> str:
    if isinstance(b, Mapping):
        return f"{b.get('label', '')} {b.get('detail', '')}".strip()
    return str(b or "").strip()


def _strip_banned(text: str) -> tuple[str, list[str]]:
    found: list[str] = []
    out = text
    lower = out.lower()
    for phrase in _BANNED_SORTED:
        if phrase in lower:
            found.append(phrase)
            out = re.sub(re.escape(phrase), "", out, flags=re.IGNORECASE)
            lower = out.lower()
    if found:
        out = _WS_RE.sub(" ", out).strip(" ,.-")
    return out, found


def _clean_text(text: str) -> tuple[str, list[str]]:
    """Returns (clean_text, rules_applied)."""
    rules: list[str] = []
    original = text
    cleaned, banned = _strip_banned(text)
    if banned:
        rules.append("banned_language")
    if _PLACEHOLDER_RE.search(cleaned):
        cleaned = _PLACEHOLDER_RE.sub("", cleaned)
        rules.append("placeholder_text")
    collapsed = _WS_RE.sub(" ", cleaned).strip()
    if collapsed != original.strip() and "whitespace" not in rules and not rules:
        rules.append("whitespace")
    return collapsed, rules


def autofix_slide(slide: dict[str, Any]) -> list[AutoFix]:
    """Mutate one slide dict in place with safe fixes; return the fixes applied."""
    idx = int(slide.get("index", 0) or 0)
    fixes: list[AutoFix] = []

    # 1) Clean text fields (banned phrases / placeholders / whitespace).
    for fld in _TEXT_FIELDS:
        val = slide.get(fld)
        if isinstance(val, str) and val.strip():
            cleaned, rules = _clean_text(val)
            if cleaned != val and cleaned:  # never blank a field to fix it
                slide[fld] = cleaned
                for r in rules:
                    fixes.append(AutoFix(idx, r, f"{fld}: cleaned"))

    # 2) Bullets: dedupe + cap at 5.
    bullets = slide.get("bullets")
    if isinstance(bullets, list) and bullets:
        seen: set[str] = set()
        deduped: list[Any] = []
        dropped_dupes = 0
        for b in bullets:
            key = _WS_RE.sub(" ", _bullet_text(b).lower()).strip()
            if not key:
                continue
            if key in seen:
                dropped_dupes += 1
                continue
            seen.add(key)
            deduped.append(b)
        if dropped_dupes:
            fixes.append(AutoFix(idx, "duplicate_bullets", f"removed {dropped_dupes} duplicate bullet(s)"))
        if len(deduped) > _MAX_BULLETS:
            # Keep the 5 with the most informational signal (longest text).
            ranked = sorted(deduped, key=lambda b: len(_bullet_text(b)), reverse=True)
            kept = ranked[:_MAX_BULLETS]
            # Preserve original order among the kept set.
            kept_set = {id(b) for b in kept}
            deduped = [b for b in deduped if id(b) in kept_set]
            fixes.append(AutoFix(idx, "too_many_bullets", f"trimmed to {_MAX_BULLETS} bullets"))
        if deduped != bullets:
            slide["bullets"] = deduped

    return fixes


def autofix_deck(slides: Sequence[dict[str, Any]]) -> AutoFixResult:
    """Apply safe design-rule fixes across a deck. Mutates the slide dicts.

    Deterministic + idempotent. Never raises into the request path.
    """
    result = AutoFixResult()
    try:
        changed_indices: set[int] = set()
        for slide in slides:
            if not isinstance(slide, dict):
                continue
            slide_fixes = autofix_slide(slide)
            if slide_fixes:
                changed_indices.add(int(slide.get("index", 0) or 0))
                result.fixes.extend(slide_fixes)
        result.slides_changed = len(changed_indices)
        logger.info("design_rule_autofix_complete",
                    slides_changed=result.slides_changed, fixes=len(result.fixes))
        return result
    except Exception as exc:  # pragma: no cover - degradation safety
        logger.error("design_rule_autofix_failed", error=str(exc)[:200])
        return AutoFixResult()


__all__ = ["AutoFix", "AutoFixResult", "autofix_slide", "autofix_deck"]
