"""
Deck Grader — evidence-based, deterministic deck quality scoring.
═══════════════════════════════════════════════════════════════════════════════

This is the MEASUREMENT BACKBONE for deck quality. It turns "is this deck good?"
from an eyeball judgment into a reproducible 0-100 score with a concrete,
actionable breakdown — so the pipeline can gate, regenerate, and report instead
of relying on a human squinting at a browser.

WHY THESE DIMENSIONS (every weight is backed by fundraising research, not taste):

  • First-3-slides carry ~70% of the investment decision, and investors now
    spend under ~2 minutes on a first read.  → first_impression is weighted
    heaviest.                                    (DocSend; whitepage.studio 2025)

  • "Specificity beats scale": "$12.4B (IBISWorld 2024, +8%/yr)" and "15% MoM"
    win; "$50B market" and "strong growth" lose.  → specificity gate.
                                                   (kapa99 / DocSend breakdown)

  • The #1 new 2026 red flag is "AI-generated decks with no founder voice" plus
    recycled jargon.  → voice/anti-generic gate.   (waveup, 500+ decks reviewed)

  • Investors spend the MOST time on financials and team slides — not product.
    → team & traction strength are scored explicitly.   (Capwave/DocSend 2024)

  • One idea per slide; ~60% whitespace / 40% content; cut copy, don't shrink
    type.  → clarity/discipline against per-intent caps.   (pitchgrade; kapa99)

  • A clear, specific ask (amount + use + milestone) is one of the four
    meeting-makers; a vague ask is a top-5 failure mode.   (waveup, nerdbot)

COGNITIVE-SCIENCE LAYER (the *why* behind the best-practice advice):

  • Serial-position effect — first AND last slides are recalled best, so the
    cover and the close are weighted and a throwaway "Thank you" is penalised.
                                          (serial position; Toastmasters 2025)
  • Peak-end rule — an experience is judged by its emotional peak and its end,
    so a deck needs one dominant "wow" metric and a strong close.  (Kahneman)
  • Cognitive load / working memory (7±2) — cap elements per slide; one idea
    per slide lowers extraneous load.            (Sweller; Cognitive Load Theory)
  • Dual coding / picture-superiority — words + visuals encode on two channels,
    so data slides must pair the number with a visual.    (Paivio; dual-coding)
  • Narrative transportation & processing fluency — stories persuade because
    they are processed more easily; problem must precede solution.
                                                   (Green & Brock; Frontiers 2021)
  • Investor biases — loss aversion (quantify the cost of inaction), social
    proof (logos / named backers), anchoring (lead market with the big number).
                                                   (Kahneman & Tversky; Cialdini)

This module is DETERMINISTIC and offline (no LLM, no network). It reuses the
jargon/placeholder detectors from critic_engine and the per-intent content caps
from content_bible, so it is a *consumer* of the existing law rather than a
fourth competing system.

Output: a DeckGrade with an overall 0-100, a letter band, per-dimension
sub-scores, and a flat list of concrete, slide-addressed fixes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

# Reuse the existing law instead of re-inventing it.
from app.services.v4.critic_engine import BANNED_PHRASES, PLACEHOLDER_PATTERNS
from app.services.v4.rendering_engine.content_bible import get_slide_spec, INTENT_ALIASES


# ═══════════════════════════════════════════════════════════════════
# VAGUE / FILLER LANGUAGE  (the "no founder voice" tells)
# ═══════════════════════════════════════════════════════════════════
# These read as generated/hand-wavy. They are NOT auto-reject (critic_engine
# already hard-rejects BANNED_PHRASES); they are scored down so a deck that
# leans on them loses points without crashing.
_VAGUE_TERMS = (
    "strong growth", "rapid growth", "significant", "substantial", "various",
    "numerous", "many", "several", "a lot of", "tremendous", "huge",
    "massive opportunity", "very large", "fast-growing", "rapidly growing",
    "industry-leading", "state-of-the-art", "revolutionary", "groundbreaking",
    "wide range", "cutting edge", "high quality", "user-friendly", "powerful",
    "more efficient", "better", "improved", "optimized", "enhanced",
)

# Phrases that signal generic AI filler / hedging.
_AI_FILLER = (
    "in today's world", "in the modern era", "it is important to note",
    "the future of", "imagine a world", "we believe that", "our mission is to",
    "at the end of the day", "needless to say", "first and foremost",
    "in conclusion", "as we all know", "the power of", "unlock the potential",
)

# A "real metric" reads as a number with a unit/scale, not a bare integer in prose.
_METRIC_RE = re.compile(
    r"(\$\s?\d[\d,.]*\s?(?:[kKmMbBtT]|trillion|billion|million|thousand)?)"
    r"|(\d[\d,.]*\s?%)"
    r"|(\d[\d,.]*\s?(?:x|bps|MoM|YoY|QoQ))"
    r"|(\b\d[\d,.]*\s?(?:customers|users|businesses|countries|clients|enterprises|months?|weeks?|days?)\b)",
    re.IGNORECASE,
)

# Timeframe / recency signal (credibility of roadmap & traction).
_TIMEFRAME_RE = re.compile(r"\b(Q[1-4]\s?20\d{2}|20\d{2}|\d+\s?(?:months?|weeks?|days?|years?))\b", re.IGNORECASE)

# A source citation (credibility of market/traction stats).
_SOURCE_RE = re.compile(
    r"\b(source|according to|per\b|gartner|idc|mckinsey|forrester|ibisworld|"
    r"statista|census|world bank|cb insights|pitchbook|crunchbase|\(20\d{2}\))",
    re.IGNORECASE,
)

_PLACEHOLDER_RES = [re.compile(p, re.IGNORECASE) for p in PLACEHOLDER_PATTERNS]


# ═══════════════════════════════════════════════════════════════════
# DATA SHAPES
# ═══════════════════════════════════════════════════════════════════

@dataclass
class DimensionScore:
    name: str
    score: float          # 0-100
    weight: float         # relative weight in the overall
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "score": round(self.score, 1),
                "weight": self.weight, "reasons": list(self.reasons)}


@dataclass
class SlideGrade:
    index: int
    intent: str
    score: int                       # 0-100 (writer-controllable dims)
    fixes: list[str] = field(default_factory=list)

    def instruction(self) -> str:
        """Turn the fixes into a single targeted rewrite instruction."""
        if not self.fixes:
            return ""
        cleaned = [f.split(": ", 1)[-1] if ": " in f else f for f in self.fixes]
        return (
            "Rewrite this slide to fix these specific issues, keeping all real "
            "facts/numbers but tightening the language: " + "; ".join(cleaned[:6]) + "."
        )


@dataclass
class DeckGrade:
    overall: int                       # 0-100
    band: str                          # World-class / Strong / Investable / Weak / Failing
    dimensions: list[DimensionScore] = field(default_factory=list)
    fixes: list[str] = field(default_factory=list)   # concrete, slide-addressed
    slide_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall": self.overall,
            "band": self.band,
            "slide_count": self.slide_count,
            "dimensions": [d.to_dict() for d in self.dimensions],
            "fixes": list(self.fixes),
        }

    def report(self) -> str:
        """Human-readable terminal report."""
        lines = [
            "═" * 64,
            f"  DECK GRADE: {self.overall}/100   ·   {self.band}   ·   {self.slide_count} slides",
            "═" * 64,
        ]
        for d in self.dimensions:
            bar = "█" * int(d.score / 5) + "░" * (20 - int(d.score / 5))
            lines.append(f"  {d.name:<22} {bar} {d.score:5.1f}  (w{d.weight:g})")
        if self.fixes:
            lines.append("")
            lines.append("  TOP FIXES:")
            for fx in self.fixes[:12]:
                lines.append(f"    • {fx}")
        lines.append("═" * 64)
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════
# TEXT EXTRACTION  (works on premium_renderer dicts AND GeneratedSlide-likes)
# ═══════════════════════════════════════════════════════════════════

def _as_text(value: Any) -> str:
    """Flatten a bullet/stat/dict/list into a plain string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, Mapping):
        return " ".join(_as_text(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return " ".join(_as_text(v) for v in value)
    return str(value)


def _slide_intent(slide: Mapping[str, Any]) -> str:
    raw = str(slide.get("intent") or slide.get("layout") or slide.get("kind") or "").lower().strip()
    raw = raw.replace(" ", "_")
    return INTENT_ALIASES.get(raw, raw)


def _slide_text(slide: Mapping[str, Any]) -> str:
    """All user-visible copy on a slide, concatenated."""
    parts: list[str] = []
    for key in ("headline", "subheadline", "tagline", "body", "kicker"):
        parts.append(_as_text(slide.get(key)))
    parts.append(_as_text(slide.get("bullets")))
    parts.append(_as_text(slide.get("stats") or slide.get("stat_blocks") or slide.get("stat")))
    parts.append(_as_text(slide.get("steps")))
    parts.append(_as_text(slide.get("members") or slide.get("team_members")))
    parts.append(_as_text(slide.get("milestones") or slide.get("timeline")))
    parts.append(_as_text(slide.get("comparison")))
    parts.append(_as_text(slide.get("metrics") or slide.get("pricing")))
    parts.append(_as_text(slide.get("use_of_funds")))
    return " ".join(p for p in parts if p).strip()


def _word_count(text: str) -> int:
    return len(text.split())


def _bullets(slide: Mapping[str, Any]) -> list[Any]:
    b = slide.get("bullets")
    return list(b) if isinstance(b, (list, tuple)) else []


def _has_metric(text: str) -> bool:
    return bool(_METRIC_RE.search(text))


def _count_hits(text: str, terms) -> list[str]:
    low = text.lower()
    return [t for t in terms if t in low]


# ═══════════════════════════════════════════════════════════════════
# PER-SLIDE SCORING
# ═══════════════════════════════════════════════════════════════════

def _score_clarity(slide: Mapping[str, Any], intent: str) -> tuple[float, list[str]]:
    """One idea per slide + within per-intent word/bullet caps (content_bible)."""
    spec = get_slide_spec(intent)
    text = _slide_text(slide)
    wc = _word_count(text)
    bullets = _bullets(slide)
    reasons: list[str] = []
    score = 100.0

    if spec.max_words and wc > spec.max_words:
        over = wc - spec.max_words
        penalty = min(45.0, (over / max(spec.max_words, 1)) * 60.0)
        score -= penalty
        reasons.append(f"{intent}: {wc} words (cap {spec.max_words}) — cut ~{over} words")
    if spec.max_bullets is not None and len(bullets) > spec.max_bullets:
        score -= min(30.0, (len(bullets) - spec.max_bullets) * 12.0)
        reasons.append(f"{intent}: {len(bullets)} bullets (cap {spec.max_bullets})")

    headline = _as_text(slide.get("headline"))
    if headline and len(headline) > spec.headline_max_chars:
        score -= 10.0
        reasons.append(f"{intent}: headline {len(headline)} chars (cap {spec.headline_max_chars})")
    if not headline.strip():
        score -= 25.0
        reasons.append(f"{intent}: no headline")
    return max(0.0, score), reasons


def _score_specificity(slide: Mapping[str, Any], intent: str) -> tuple[float, list[str]]:
    """Concrete numbers/timeframes win; vague language loses."""
    text = _slide_text(slide)
    reasons: list[str] = []
    score = 100.0

    # Data-bearing slide types MUST carry real metrics.
    data_intents = {"problem", "market", "traction", "business_model", "ask", "roadmap"}
    if intent in data_intents and not _has_metric(text):
        score -= 40.0
        reasons.append(f"{intent}: no concrete metric ($, %, x, count) — add a hard number")

    vague = _count_hits(text, _VAGUE_TERMS)
    if vague:
        score -= min(35.0, len(vague) * 12.0)
        reasons.append(f"{intent}: vague language {vague[:3]} — replace with numbers")

    if intent in {"traction", "roadmap"} and not _TIMEFRAME_RE.search(text):
        score -= 15.0
        reasons.append(f"{intent}: missing timeframe (Q1 2026 / MoM / 90 days)")

    if intent == "market" and not _SOURCE_RE.search(text):
        score -= 15.0
        reasons.append(f"{intent}: market size needs a cited source (e.g. 'Gartner 2025')")
    return max(0.0, score), reasons


def _score_voice(slide: Mapping[str, Any], intent: str) -> tuple[float, list[str]]:
    """Anti-generic / anti-AI-filler. Reuses critic_engine's banned list."""
    text = _slide_text(slide)
    reasons: list[str] = []
    score = 100.0

    banned = _count_hits(text, BANNED_PHRASES)
    if banned:
        score -= min(50.0, len(banned) * 18.0)
        reasons.append(f"{intent}: jargon {banned[:3]} — sounds generated, rewrite plainly")

    filler = _count_hits(text, _AI_FILLER)
    if filler:
        score -= min(40.0, len(filler) * 16.0)
        reasons.append(f"{intent}: AI-filler {filler[:2]} — say the specific thing instead")

    for rgx in _PLACEHOLDER_RES:
        if rgx.search(text):
            score -= 50.0
            reasons.append(f"{intent}: placeholder text detected")
            break
    return max(0.0, score), reasons


# ═══════════════════════════════════════════════════════════════════
# DECK-LEVEL SCORING
# ═══════════════════════════════════════════════════════════════════

def _score_first_impression(slides: list[Mapping[str, Any]]) -> tuple[float, list[str]]:
    """Slides 1-3 = ~70% of the decision. Hook + quantified problem + clear solution."""
    reasons: list[str] = []
    score = 100.0
    if not slides:
        return 0.0, ["empty deck"]

    # Slide 1 (cover): must say what it is, tight.
    s1 = slides[0]
    if not _as_text(s1.get("headline")).strip():
        score -= 20.0
        reasons.append("cover: no headline / company name")
    if not _as_text(s1.get("subheadline") or s1.get("tagline")).strip():
        score -= 12.0
        reasons.append("cover: no one-line description of what you do")

    # Among first 3 slides, expect a quantified problem.
    first3 = slides[:3]
    if not any(_has_metric(_slide_text(s)) for s in first3):
        score -= 30.0
        reasons.append("first 3 slides: no hard number — investors decide here, quantify the pain")

    # A problem-ish slide should exist early.
    intents3 = {_slide_intent(s) for s in first3}
    if "problem" not in intents3:
        score -= 18.0
        reasons.append("first 3 slides: no clear problem framing")
    return max(0.0, score), reasons


def _score_ask(slides: list[Mapping[str, Any]]) -> tuple[float, list[str]]:
    """Ask = amount + use-of-funds + milestone."""
    ask = next((s for s in slides if _slide_intent(s) == "ask"), None)
    if ask is None:
        return 40.0, ["no explicit ask slide — investors need a specific amount"]
    reasons: list[str] = []
    score = 100.0
    text = _slide_text(ask)
    if not re.search(r"\$\s?\d", text):
        score -= 45.0
        reasons.append("ask: no dollar amount")
    if not (ask.get("use_of_funds") or "%" in text):
        score -= 25.0
        reasons.append("ask: no use-of-funds breakdown")
    if not _TIMEFRAME_RE.search(text) and "milestone" not in text.lower() and "runway" not in text.lower():
        score -= 15.0
        reasons.append("ask: no milestone/runway the money buys")
    return max(0.0, score), reasons


def _score_structure(slides: list[Mapping[str, Any]]) -> tuple[float, list[str]]:
    """Canonical coverage + sane length (10-15 ideal)."""
    reasons: list[str] = []
    score = 100.0
    n = len(slides)
    intents = [_slide_intent(s) for s in slides]
    core = {"problem", "solution", "market", "traction", "team", "ask"}
    missing = [c for c in core if c not in intents]
    if missing:
        score -= min(40.0, len(missing) * 9.0)
        reasons.append(f"missing core slides: {missing}")
    if n < 8:
        score -= (8 - n) * 5.0
        reasons.append(f"only {n} slides — thin for a raise (10-12 ideal)")
    elif n > 18:
        score -= min(20.0, (n - 18) * 3.0)
        reasons.append(f"{n} slides — trim toward 12-15")
    return max(0.0, score), reasons


_LOSS_TERMS = ("lose", "lost", "loss", "cost", "costs", "waste", "wasted", "miss",
               "missed", "leak", "churn", "burn", "fail", "risk", "behind", "wrong")
_SOCIAL_PROOF_RE = re.compile(
    r"\b(\d[\d,.]*\+?\s?(?:customers|users|businesses|clients|enterprises|companies|teams|paying))"
    r"|(?:backed by|trusted by|customers include|partnered with|waitlist|logos?|"
    r"fortune\s?500|y combinator|techstars|sequoia|a16z)\b",
    re.IGNORECASE,
)


def _score_psychology(slides: list[Mapping[str, Any]]) -> tuple[float, list[str]]:
    """Cognitive-science / persuasion mechanics that make a deck stick.

    Scores the documented mechanisms:
      • Serial position (recency): a strong, non-throwaway closing slide.
      • Peak-end: at least one dominant single-metric "peak" moment.
      • Dual coding / picture superiority: data slides pair number + visual.
      • Loss aversion: the problem frames a quantified cost of inaction.
      • Social proof: customers / logos / named backers appear somewhere.
      • Narrative arc / transportation: problem precedes solution.
    """
    reasons: list[str] = []
    score = 100.0
    if not slides:
        return 0.0, ["empty deck"]

    intents = [_slide_intent(s) for s in slides]
    full_text = " ".join(_slide_text(s) for s in slides)

    # Recency: the last slide should be memorable, not a bare "Thank you".
    last = slides[-1]
    last_text = _slide_text(last).lower().strip()
    if _slide_intent(last) in {"closing", "thank_you"} and (
        len(last_text) < 14 or last_text in {"thank you", "thanks", "thank you.", "thanks."}
    ):
        score -= 15.0
        reasons.append("recency: closing slide is a throwaway — end on the vision/ask, not 'Thank you'")

    # Peak-end: at least one slide led by a single dominant metric.
    peak = any(
        _slide_intent(s) in {"market", "traction", "ask"} and _has_metric(_slide_text(s))
        for s in slides
    )
    if not peak:
        score -= 20.0
        reasons.append("peak-end: no dominant 'wow' metric — investors remember the emotional peak")

    # Dual coding: data slides should carry a visual/number block, not pure prose.
    for i, s in enumerate(slides):
        it = _slide_intent(s)
        if it in {"market", "traction", "financials"}:
            has_visual = bool(
                s.get("chart") or s.get("stats") or s.get("stat_blocks")
                or s.get("stat") or s.get("timeline") or s.get("metrics")
            )
            if not has_visual:
                score -= 10.0
                reasons.append(f"dual-coding: slide {i+1} ({it}) is prose-only — pair the number with a chart/stat")

    # Loss aversion: the problem should quantify the cost of doing nothing.
    problem = next((s for s in slides if _slide_intent(s) == "problem"), None)
    if problem is not None:
        ptext = _slide_text(problem).lower()
        if not (any(t in ptext for t in _LOSS_TERMS) and _has_metric(ptext)):
            score -= 12.0
            reasons.append("loss-aversion: problem doesn't quantify the cost of inaction (lose $X / waste Y hrs)")

    # Social proof: customers / logos / named backers anywhere.
    if not _SOCIAL_PROOF_RE.search(full_text):
        score -= 12.0
        reasons.append("social-proof: no customer counts, logos, or named backers — add proof others believe")

    # Narrative arc: problem must precede solution (transportation).
    if "problem" in intents and "solution" in intents:
        if intents.index("solution") < intents.index("problem"):
            score -= 10.0
            reasons.append("narrative: solution appears before the problem — set up the tension first")

    return max(0.0, score), reasons


def _score_team(slides: list[Mapping[str, Any]]) -> tuple[float, list[str]]:
    """Team gets the most investor time — credentials must be concrete."""
    team = next((s for s in slides if _slide_intent(s) == "team"), None)
    if team is None:
        return 50.0, ["no team slide — investors spend the most time here"]
    members = team.get("members") or team.get("team_members") or []
    if not members:
        return 55.0, ["team slide has no named members"]
    reasons: list[str] = []
    score = 100.0
    bios = " ".join(_as_text(m) for m in members)
    # Look for credibility signals: companies, roles, exits.
    if not re.search(r"\b(ex-|former|stanford|mit|google|stripe|goldman|paypal|amazon|meta|exit|founded|phd|sold)\b",
                      bios, re.IGNORECASE):
        score -= 30.0
        reasons.append("team: bios lack hard credentials (ex-Company, exits, degrees)")
    return max(0.0, score), reasons


# ═══════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════

def _band(score: int) -> str:
    if score >= 90:
        return "World-class"
    if score >= 78:
        return "Strong"
    if score >= 65:
        return "Investable"
    if score >= 50:
        return "Weak"
    return "Failing"


def grade_slide(slide: Any, index: int = 0) -> SlideGrade:
    """Grade ONE slide on the writer-controllable dimensions (clarity,
    specificity, voice). Deck-level dimensions (structure, team, ask) are not
    fixable by rewriting a single slide's copy, so they are excluded here.

    Returns a SlideGrade with a 0-100 score and concrete fixes — used by the
    self-correction loop to target regeneration."""
    m = _coerce_slide(slide)
    if m is None:
        return SlideGrade(index=index, intent="", score=0, fixes=["unreadable slide"])
    intent = _slide_intent(m)
    c, cr = _score_clarity(m, intent)
    sp, spr = _score_specificity(m, intent)
    v, vr = _score_voice(m, intent)
    # Voice is weighted hardest (jargon is the clearest "regenerate me" signal),
    # then specificity, then clarity.
    score = round((v * 1.0 + sp * 0.9 + c * 0.7) / 2.6)
    fixes = [r for r in (vr + spr + cr)]
    return SlideGrade(index=index, intent=intent, score=int(score), fixes=fixes)


def _coerce_slide(s: Any) -> Optional[Mapping[str, Any]]:
    """Accept a dict, a GeneratedSlide-like object (.to_dict()), or anything
    with a .get(); return a plain mapping or None.

    Compiled slides (from compile_slides) nest the real content under
    ``source_slide`` — unwrap that so we grade actual copy, not the render
    envelope."""
    if isinstance(s, Mapping):
        src = s.get("source_slide")
        if isinstance(src, Mapping) and (src.get("headline") or src.get("intent")):
            return src
        return s
    to_dict = getattr(s, "to_dict", None)
    if callable(to_dict):
        try:
            d = to_dict()
            if isinstance(d, Mapping):
                src = d.get("source_slide")
                if isinstance(src, Mapping) and (src.get("headline") or src.get("intent")):
                    return src
                return d
        except Exception:
            pass
    if callable(getattr(s, "get", None)):
        # Wrap a .get()-only object in a thin mapping view.
        return {k: s.get(k) for k in (
            "intent", "layout", "kind", "headline", "subheadline", "tagline",
            "body", "kicker", "bullets", "stats", "stat_blocks", "stat", "steps",
            "members", "team_members", "milestones", "timeline", "comparison",
            "metrics", "pricing", "use_of_funds",
        )}
    return None


def grade_deck(slides: list[Any]) -> DeckGrade:
    """Grade a full deck on the evidence-based rubric.

    Accepts a list of slide dicts (premium_renderer schema) or GeneratedSlide
    objects (live pipeline) — anything coercible to a mapping.
    """
    coerced = [c for c in (_coerce_slide(s) for s in slides) if c is not None]
    slides = coerced
    n = len(slides)
    if n == 0:
        return DeckGrade(overall=0, band="Failing", slide_count=0, fixes=["empty deck"])

    # ── Per-slide aggregates → deck averages ──
    clarity_scores: list[float] = []
    spec_scores: list[float] = []
    voice_scores: list[float] = []
    fixes: list[str] = []

    for i, s in enumerate(slides):
        intent = _slide_intent(s)
        c, cr = _score_clarity(s, intent)
        sp, spr = _score_specificity(s, intent)
        v, vr = _score_voice(s, intent)
        clarity_scores.append(c)
        spec_scores.append(sp)
        voice_scores.append(v)
        for r in (cr + spr + vr):
            fixes.append(f"slide {i+1} ({intent}): {r.split(': ',1)[-1]}")

    # Blend average with worst-case so a single catastrophic slide still drags
    # the deck (a slide drowning in jargon shouldn't be averaged into "fine").
    def _blend(scores: list[float]) -> float:
        return 0.6 * (sum(scores) / len(scores)) + 0.4 * min(scores)

    clarity = _blend(clarity_scores)
    specificity = _blend(spec_scores)
    voice = _blend(voice_scores)

    # ── Deck-level dimensions ──
    fi, fir = _score_first_impression(slides)
    ask, askr = _score_ask(slides)
    struct, structr = _score_structure(slides)
    team, teamr = _score_team(slides)
    psych, psychr = _score_psychology(slides)
    for r in fir:
        fixes.append(f"first-impression: {r}")
    for r in askr:
        fixes.append(f"ask: {r}")
    for r in structr:
        fixes.append(f"structure: {r}")
    for r in teamr:
        fixes.append(f"team: {r}")
    for r in psychr:
        fixes.append(f"psychology: {r}")

    # ── Weighted overall (weights reflect the research) ──
    dims = [
        DimensionScore("First impression", fi, 3.0, fir),       # 70% of decision
        DimensionScore("Specificity", specificity, 2.5, []),    # numbers > scale
        DimensionScore("Psychology / persuasion", psych, 2.0, psychr),  # peak-end, dual-coding, loss-aversion
        DimensionScore("Voice / anti-generic", voice, 2.0, []), # #1 2026 red flag
        DimensionScore("Clarity / one-idea", clarity, 1.5, []),
        DimensionScore("The ask", ask, 1.5, askr),
        DimensionScore("Team strength", team, 1.0, teamr),
        DimensionScore("Structure", struct, 1.0, structr),
    ]
    total_w = sum(d.weight for d in dims)
    overall = round(sum(d.score * d.weight for d in dims) / total_w)

    # De-duplicate fixes, keep order, worst dimensions first.
    seen: set[str] = set()
    ordered_fixes: list[str] = []
    for d in sorted(dims, key=lambda x: x.score):
        for r in d.reasons:
            key = f"{d.name}: {r}"
            if key not in seen:
                seen.add(key)
                ordered_fixes.append(key)
    for fx in fixes:
        if fx not in seen:
            seen.add(fx)
            ordered_fixes.append(fx)

    return DeckGrade(
        overall=int(overall),
        band=_band(int(overall)),
        dimensions=dims,
        fixes=ordered_fixes,
        slide_count=n,
    )


__all__ = ["DeckGrade", "DimensionScore", "SlideGrade", "grade_deck", "grade_slide"]


# ═══════════════════════════════════════════════════════════════════
# CLI  ·  python -m app.services.v4.deck_grader <deck.json>
# Grades a saved deck (a JSON list of slides, or {"slides": [...]},
# or {"compiled_slides": [...]}). Prints the evidence-based report.
# ═══════════════════════════════════════════════════════════════════

def _load_slides(path: str) -> list[Any]:
    import json
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("compiled_slides", "slides", "deck", "result"):
            v = data.get(key)
            if isinstance(v, list):
                return v
    return []


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("usage: python -m app.services.v4.deck_grader <deck.json>")
        raise SystemExit(2)
    slides = _load_slides(sys.argv[1])
    if not slides:
        print(f"No slides found in {sys.argv[1]}")
        raise SystemExit(1)
    print(grade_deck(slides).report())
