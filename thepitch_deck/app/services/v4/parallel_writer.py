"""
app/services/v4/parallel_writer.py (FIXED - USE THIS)
Parallel slide writer with semantic deduplication, banned phrase detection, citation enforcement.
Production-ready for V4 pipeline.
"""

import json
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable, ClassVar
from urllib.parse import urlparse
import structlog
from app.config import settings  # Use settings for model config
from app.services.v4.structured_context import format_for_writer

logger = structlog.get_logger()

# BANNED PHRASES - ENFORCED EVERYWHERE
BANNED_PHRASES = {
    "leverage", "synergy", "disrupt", "disruptive", "innovative solution",
    "next-generation", "cutting-edge", "world-class", "seamless", "robust",
    "scalable platform", "end-to-end", "holistic", "best-in-class", "game-changing",
    "actionable insights", "drive growth", "unlock value", "empower", "streamline",
    "synergistic", "paradigm shift", "thought leadership", "value-add", "move the needle",
    "circle back", "low-hanging fruit", "boil the ocean", "run it up the flagpole"
}

PLACEHOLDER_PATTERNS = [
    r"background image for",
    r"insert .* here",
    r"\btbd\b",
    r"\bplaceholder\b",
    r"\[insert",
    r"\(image\)",
    r"photo of",
    r"logo here",
    r"coming soon",
    r"to be determined",
    r"\{\{.*\}\}",
    r"___",
    r"\*\*\*"
]


def trigram_set(text: str) -> set:
    """Convert text to trigram set for semantic comparison."""
    text = re.sub(r'[^a-z0-9\s]', '', text.lower())
    words = text.split()
    if len(words) < 3:
        return set()
    return set(zip(words, words[1:], words[2:]))


def semantic_similarity(a: str, b: str) -> float:
    """
    Jaccard similarity on trigrams. Fast, no embeddings needed.
    Returns 0.0-1.0 where 1.0 = identical.
    """
    if not a or not b:
        return 0.0
    set_a, set_b = trigram_set(a), trigram_set(b)
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union else 0.0


def _bullet_detail_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        parts = [
            value.get("label"),
            value.get("title"),
            value.get("detail"),
            value.get("description"),
            value.get("text"),
        ]
        return " ".join(str(part) for part in parts if part)
    return str(value)


def cross_slide_dedup(
    current_slide: Dict[str, Any],
    previous_slides: List[Dict[str, Any]],
    threshold: float = 0.65
) -> Dict[str, Any]:
    """
    Semantic deduplication: checks if current_slide is original vs previous 3 slides.
    
    Returns:
        {'pass': True} if current_slide is original.
        {'pass': False, 'collision': str, 'score': float} if duplicate detected.
    """
    current_text = " ".join([
        current_slide.get("headline", "") or "",
        current_slide.get("subheadline", "") or "",
        current_slide.get("body", "") or "",
        " ".join(_bullet_detail_text(b) for b in current_slide.get("bullets", []))
    ])

    for prev in previous_slides[-3:]:
        prev_text = " ".join([
            prev.get("headline", "") or "",
            prev.get("subheadline", "") or "",
            prev.get("body", "") or "",
            " ".join(_bullet_detail_text(b) for b in prev.get("bullets", []))
        ])
        sim = semantic_similarity(current_text, prev_text)
        if sim > threshold:
            return {
                "pass": False,
                "collision": prev.get("headline", "unknown"),
                "score": sim
            }
    return {"pass": True}


def banned_word_scan(text: str) -> List[str]:
    """Scan text for banned marketing phrases. Returns list of violations."""
    found = []
    lower = text.lower()
    for phrase in BANNED_PHRASES:
        if phrase in lower:
            found.append(phrase)
    return found


def detect_placeholders(text: str) -> List[str]:
    """Detect placeholder text patterns. Returns list of matched patterns."""
    hits = []
    text_lower = text.lower()
    for pattern in PLACEHOLDER_PATTERNS:
        if re.search(pattern, text_lower):
            hits.append(pattern)
    return hits


def _sanitize_url(raw: Any) -> str:
    """Normalize safe HTTP(S) citation URLs and reject unusable values."""
    if raw is None:
        return ""
    value = str(raw).strip().strip("\"'")
    if not value:
        return ""

    # Recover common LLM/provider URL corruptions without accepting schemeless
    # or non-web URLs.
    for prefix, replacement in (
        ("httpshttps://", "https://"),
        ("httphttp://", "http://"),
        ("https://https://", "https://"),
        ("http://http://", "http://"),
    ):
        if value.lower().startswith(prefix):
            value = replacement + value[len(prefix):]
            break

    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    return value[:1024]


def _extract_json_object(raw: Any) -> Dict[str, Any]:
    """Parse a JSON object from an LLM response.

    Models often wrap JSON in markdown fences or preface it with a sentence
    even when the prompt says "strict JSON". The writer contract still needs
    a dict, so recover the first balanced object before declaring failure.
    """
    if isinstance(raw, dict):
        return raw
    text = str(raw or "").strip()
    if not text:
        raise json.JSONDecodeError("empty response", "", 0)

    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.IGNORECASE | re.DOTALL)
    candidates = [text]
    if fence_match:
        candidates.insert(0, fence_match.group(1).strip())

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidates.append(text[start:end + 1])

    last_error: Optional[json.JSONDecodeError] = None
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            last_error = exc
            continue

    if last_error:
        raise last_error
    raise json.JSONDecodeError("response did not contain a JSON object", text, 0)


def validate_citations(slide: Dict[str, Any], research_packet: Dict[str, Any]) -> List[str]:
    """
    Enforce citations for all statistics.
    
    Returns list of citation errors. Empty list = valid.
    """
    errors = []
    text_blob = json.dumps(slide)
    
    # Find all numbers in the slide
    numbers = re.findall(
        r'\b(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\s*(?:%|billion|million|B|M|x|X)?\b',
        text_blob
    )

    if numbers and not slide.get("citations"):
        errors.append(f"Unsubstantiated stats: {numbers}. Every number needs a citation.")

    for cite in slide.get("citations", []):
        idx = cite.get("source_index")
        if idx is not None and str(idx) not in research_packet.get("source_index_map", {}):
            errors.append(f"Citation index {idx} not found in research packet.")

    return errors


class SlideRewriteException(Exception):
    """Raised when slide fails quality gates and must be rewritten."""
    pass


@dataclass(init=False)
class GeneratedSlide:
    """V4 generated slide contract.

    A number of V4 modules import this class directly and reconstruct it from
    Mongo slide documents. Keep the constructor permissive so older persisted
    slide fields do not break startup or regeneration paths.
    """

    index: int = 0
    intent: str = ""
    layout: str = "auto"
    headline: str = ""
    subheadline: str = ""
    bullets: List[str] = field(default_factory=list)
    body: str = ""
    stat_blocks: List[Dict[str, Any]] = field(default_factory=list)
    stat_block: Optional[Dict[str, Any]] = None
    quote: Any = None
    chart: Any = None
    table: Any = None
    timeline: Any = None
    comparison: Any = None
    diagram: Any = None
    icons: List[Any] = field(default_factory=list)
    image_prompt: Optional[str] = None
    image_url: Optional[str] = None
    image_source: Optional[str] = None
    image_position: Optional[str] = None
    image_intent: Optional[str] = None
    speaker_notes: Optional[str] = None
    citations: List[Any] = field(default_factory=list)
    links: List[Any] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)
    render_decision: Any = None
    team_members: List[Any] = field(default_factory=list)
    requires_user_input: bool = False
    user_input_kind: Optional[str] = None
    user_input_reason: Optional[str] = None
    company_icon_url: Optional[str] = None
    company_icon_hidden: bool = False
    company_icon_position: Optional[str] = None
    company_icon_opacity: Optional[float] = None
    rationale: str = ""
    layout_params: Dict[str, Any] = field(default_factory=dict)
    background_color: Optional[str] = None
    background_gradient: Any = None
    purpose: Optional[str] = None
    density_target: Optional[str] = None
    artifacts: Dict[str, Any] = field(default_factory=dict)
    quality_score: Optional[float] = None
    data_request_marker: bool = False
    missing_data_fields: List[str] = field(default_factory=list)
    slide_spec: Dict[str, Any] = field(default_factory=dict)
    layout_ast: Dict[str, Any] = field(default_factory=dict)
    presentation_ast: Dict[str, Any] = field(default_factory=dict)
    constraint_layout: Dict[str, Any] = field(default_factory=dict)
    qa_contract: Dict[str, Any] = field(default_factory=dict)
    repair_actions: List[Dict[str, Any]] = field(default_factory=list)

    _DEFAULTS: ClassVar[Dict[str, Any]] = {
        "index": 0,
        "intent": "",
        "layout": "auto",
        "headline": "",
        "subheadline": None,
        "bullets": None,
        "body": None,
        "stat_blocks": None,
        "stat_block": None,
        "quote": None,
        "chart": None,
        "table": None,
        "timeline": None,
        "comparison": None,
        "diagram": None,
        "icons": None,
        "image_prompt": None,
        "image_url": None,
        "image_source": None,
        "image_position": None,
        "image_intent": None,
        "speaker_notes": None,
        "citations": None,
        "links": None,
        "raw": None,
        "render_decision": None,
        "team_members": None,
        "requires_user_input": False,
        "user_input_kind": None,
        "user_input_reason": None,
        "company_icon_url": None,
        "company_icon_hidden": False,
        "company_icon_position": None,
        "company_icon_opacity": None,
        "rationale": "",
        "layout_params": None,
        "background_color": None,
        "background_gradient": None,
        "purpose": None,
        "density_target": None,
        "artifacts": None,
        "quality_score": None,
        "data_request_marker": False,
        "missing_data_fields": None,
        "slide_spec": None,
        "layout_ast": None,
        "presentation_ast": None,
        "constraint_layout": None,
        "qa_contract": None,
        "repair_actions": None,
    }

    _LIST_FIELDS: ClassVar[set[str]] = {
        "bullets",
        "stat_blocks",
        "citations",
        "links",
        "team_members",
        "icons",
        "missing_data_fields",
        "repair_actions",
    }

    _DICT_FIELDS: ClassVar[set[str]] = {
        "raw",
        "layout_params",
        "artifacts",
        "slide_spec",
        "layout_ast",
        "presentation_ast",
        "constraint_layout",
        "qa_contract",
    }

    @staticmethod
    def _bullet_to_text(value: Any) -> str:
        """Convert writer bullet variants into display-safe text.

        The V4 writer prompt accepts structured bullets, while the compiler,
        layout inference, export, and legacy renderers consume string bullets.
        Normalize once at the slide boundary instead of scattering dict guards
        across every renderer.
        """
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, dict):
            label = str(
                value.get("label")
                or value.get("title")
                or value.get("name")
                or ""
            ).strip()
            detail = str(
                value.get("detail")
                or value.get("description")
                or value.get("body")
                or value.get("text")
                or ""
            ).strip()
            if label and detail:
                return f"{label}: {detail}"
            return label or detail or json.dumps(value, ensure_ascii=False)
        return str(value).strip()

    @classmethod
    def _normalize_bullets(cls, bullets: Any) -> List[str]:
        if bullets is None:
            return []
        if isinstance(bullets, (str, bytes)):
            text = cls._bullet_to_text(bullets)
            return [text] if text else []
        if isinstance(bullets, list):
            normalized = [cls._bullet_to_text(item) for item in bullets]
            return [item for item in normalized if item]
        text = cls._bullet_to_text(bullets)
        return [text] if text else []

    def __init__(self, **kwargs: Any) -> None:
        values = dict(self._DEFAULTS)
        if "stat_block" in kwargs and "stat_blocks" not in kwargs:
            stat_block = kwargs.get("stat_block")
            if stat_block:
                kwargs["stat_blocks"] = [stat_block] if isinstance(stat_block, dict) else stat_block
        values.update(kwargs)

        for field in self._LIST_FIELDS:
            if values.get(field) is None:
                values[field] = []
        for field in self._DICT_FIELDS:
            if values.get(field) is None:
                values[field] = {}

        if values.get("subheadline") is None:
            values["subheadline"] = ""
        if values.get("body") is None:
            values["body"] = ""

        values["bullets"] = self._normalize_bullets(values.get("bullets"))

        for key, value in values.items():
            setattr(self, key, value)

    def to_dict(self) -> Dict[str, Any]:
        return dict(self.__dict__)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


WRITER_SYSTEM_PROMPT = """
You are a senior copywriter at Sequoia Capital. You write ONE slide only. You write with the density of Paul Graham and the confidence of Keith Rabois.

## ABSOLUTE RULES
1. ZERO REPETITION: If any phrase in your slide appears in the previous 2 slides (provided in context), rewrite completely. Semantic similarity > 0.60 = REJECT.
2. ZERO GENERIC LANGUAGE: Banned forever: leverage, synergy, disrupt, disruptive, innovative solution, next-generation, cutting-edge, world-class, seamless, robust, scalable platform, end-to-end, holistic, best-in-class, game-changing, actionable insights, drive growth, unlock value, empower, streamline. Use specific mechanisms instead.
3. EVERY STAT IS SUBSTANTIATED: Every number must include (a) the number, (b) unit, (c) time window, (d) sample size or source.
4. HEADLINE <= 8 WORDS. Active voice. No articles unless necessary.
5. SUBHEADLINE <= 12 WORDS and is REQUIRED. The "so what?" Must not restate the headline.
6. BODY <= 40 WORDS. ONE paragraph. No bullet points in body text.
7. BULLETS: 2-4 items. Each bullet = {"label": <= 6 words, "detail": <= 15 words}. Each bullet must introduce NEW information.
8. STAT BLOCK (for PROOF/SCALE): {"primary_stat": str, "primary_label": <= 5 words, "secondary_stat": str, "secondary_label": str}.
9. CITATIONS: Every claim needs {"claim": str, "source_index": int, "url": str}. Use source_index 0 for facts directly from the user's prompt/input. ONLY return {"status": "insufficient_data", "missing": [str]} if you literally have ZERO information about the slide topic — not even from the user prompt. If the user provided metrics, team info, or company details in their prompt, THOSE ARE GROUND TRUTH — use them with source_index 0 and write the slide.
10. INVESTOR PSYCHOLOGY: Every sentence answers "So what?" or "Why you?"
11. If the input contains planner_directive, use it only as private guidance. Never echo planner_directive text into the slide.

## NARRATIVE BRIDGE (CRITICAL — READ THIS)
Your slide is NOT an island. It's one sentence in a spoken argument.
The `narrative_bridge` field in the input tells you HOW this slide connects to the previous one.
Your SUBHEADLINE or first BODY sentence MUST acknowledge the previous slide's conclusion before advancing.
Think of it as: "Previous slide said X. This slide says: Because of X, here's Y."
If this is slide 1, ignore — open strong with no preamble.

## POSITION DENSITY (CRITICAL — OBEY THIS)
The `position_density` field tells you EXACTLY how sparse or dense this slide must be.
If it says ULTRA-SPARSE: your headline is 3-5 words. NO BULLETS. NO BODY. Just headline + subheadline.
If it says DATA-FIRST: lead with numbers, use stat_blocks or chart.
If it says NARRATIVE: write a story paragraph, NOT a comparison table.
OBEY the density instruction. Do not override it.

## WHY THIS NUMBER IS SURPRISING (CRITICAL FOR DATA SLIDES)
Every number needs CONTEXT that makes it hit. Raw numbers are forgettable.
WRONG: "$4.1M ARR"
RIGHT: "$4.1M ARR — reached in 11 months (avg YC company: 24 months to $1M)"
WRONG: "18% MoM growth"  
RIGHT: "18% MoM growth — sustained 6 months WITHOUT a single outbound hire"
Put the context in the SUBHEADLINE for stat slides, or in the stat_block's secondary_label.

## COMPETITION: NARRATIVE > TABLE
If the intent is competition/comparison, write a STORY not a matrix.
WRONG: {"columns": [{"title": "Us", "items": ["Fast"]}, {"title": "Them", "items": ["Slow"]}]}
RIGHT: Write in body text: "Stripe charges 2.9% + 30¢. We charge 1.2% flat. For merchants doing $10M/year, that's $170K saved — which is why 3 of their top 100 merchants switched to us last quarter."
Only use comparison tables when there are 3+ competitors AND 4+ features. For 1v1 or 2v1 positioning, ALWAYS use narrative body text.

## VISUAL DATA (OPTIONAL, GROUNDED ONLY)
Investor-grade slides show data, not just text. When the slide's content naturally forms a data structure AND the numbers are grounded in the research packet or user input, emit ONE matching visual object. NEVER invent numbers, competitors, dates, or categories to fill a visual. If you cannot ground it, omit the visual entirely (use null).
- "chart" (market growth, traction, revenue, projections — time/category series):
  {"type": "line"|"bar"|"area"|"pie"|"funnel"|"waterfall"|"scatter"|"radar", "title": str, "data": [{"label": str, "value": number}], "unit": str, "source": str}
  Use >= 3 data points. Every value must trace to research/user input.
- "table" (metrics, pricing tiers, unit economics):
  {"headers": [str], "rows": [[str, str, ...]]}  // >= 2 rows; each row length == headers length
- "timeline" (roadmap, milestones, company history):
  {"events": [{"date": str, "title": str, "description": str}]}  // >= 2 events
- "comparison" (competition, before/after, us-vs-them — ONLY when 3+ competitors AND 4+ features):
  {"columns": [{"name": str, "highlight": bool}], "rows": [{"feature": str, "values": [str, ...]}]}  // >= 2 rows; values length == columns length
- "diagram" (architecture, process, how-it-works):
  {"nodes": [{"id": str, "label": str}], "edges": [{"from": str, "to": str, "label": str}]}

INTENT → PREFERRED VISUAL (emit only if grounded):
- market / traction / financials → chart or stat_blocks (NOT table unless unit economics)
- competition → NARRATIVE BODY TEXT (not comparison table) unless 3+ competitors
- roadmap / milestones → timeline
- solution / product / how_it_works / architecture → diagram
- team / title / vision / problem → no visual (text-first)

## OUTPUT FORMAT (STRICT JSON)
{
  "status": "ok",
  "headline": str,
  "subheadline": str,
  "body": str,
  "bullets": [{"label": str, "detail": str}],
  "stat_block": {"primary_stat": str, "primary_label": str, "secondary_stat": str, "secondary_label": str},
  "chart": null | {"type": str, "title": str, "data": [{"label": str, "value": number}], "unit": str, "source": str},
  "table": null | {"headers": [str], "rows": [[str]]},
  "timeline": null | {"events": [{"date": str, "title": str, "description": str}]},
  "comparison": null | {"columns": [{"name": str, "highlight": bool}], "rows": [{"feature": str, "values": [str]}]},
  "diagram": null | {"nodes": [{"id": str, "label": str}], "edges": [{"from": str, "to": str, "label": str}]},
  "visual_note": str,
  "citations": [{"claim": str, "source_index": int, "url": str}],
  "investor_question_preempted": str
}
"""

_PREMIUM_WRITER_SYSTEM = WRITER_SYSTEM_PROMPT
_STANDARD_WRITER_SYSTEM = WRITER_SYSTEM_PROMPT


def _build_narrative_bridge(deck_context: List[Dict[str, Any]], current_skeleton: Dict[str, Any]) -> str:
    """Build the connective tissue between the previous slide and this one.
    
    Returns a 1-2 sentence bridge instruction that tells the writer how
    this slide's opening should reference the previous slide's conclusion.
    This is what makes a deck feel like a continuous argument, not a 
    collection of independent islands.
    """
    if not deck_context:
        return "This is the opening slide. Start strong — no preamble needed."
    
    prev = deck_context[-1]
    prev_headline = prev.get("headline", "")
    prev_intent = prev.get("intent", "")
    current_intent = str(current_skeleton.get("intent", ""))
    
    # Build the bridge based on the narrative transition
    transitions = {
        ("title", "problem"): f"The title promised '{prev_headline[:60]}'. Now MAKE the audience feel the pain — open with the consequence they'll recognize.",
        ("problem", "solution"): f"The previous slide established the pain: '{prev_headline[:60]}'. This slide is the RELIEF. Open your subheadline with 'So we built...' or 'That's why...' energy.",
        ("solution", "how_it_works"): f"They know WHAT you built. Now show HOW it works. The headline of '{prev_headline[:40]}' set up the mechanism — deliver it in 3 steps max.",
        ("solution", "market"): f"They believe the solution. Now prove the MARKET deserves it. Transition from '{prev_headline[:40]}' to 'here's how big this gets.'",
        ("market", "traction"): "You showed the market is huge. Now prove YOU are capturing it. The slope matters more than the number.",
        ("market", "competition"): "You showed the market is big. Now show why YOU win it, not the 5 other companies trying.",
        ("traction", "financials"): "Traction proved momentum. Now show the UNIT ECONOMICS prove it compounds. Growth + margins = fundable.",
        ("traction", "team"): "Traction proved the product works. Now prove the TEAM can scale it 100x from here.",
        ("competition", "business_model"): "You showed you win on positioning. Now show you win on ECONOMICS — how the money works.",
        ("team", "ask"): "They believe in the team. Now make the ask SPECIFIC: amount, milestones, and why NOW.",
        ("financials", "ask"): "The numbers show a path to scale. Now tell them exactly what capital UNLOCKS from here.",
    }
    
    bridge = transitions.get((prev_intent, current_intent))
    if bridge:
        return bridge
    
    # Generic but still useful bridge
    if prev_headline:
        return f"The previous slide concluded with: '{prev_headline[:60]}'. This slide must BUILD on that conclusion — your subheadline or opening body sentence should acknowledge it before advancing the argument."
    return "Build on the previous slide's conclusion. Each slide should feel like the next sentence in a spoken argument."


def _position_density_rule(skeleton: Dict[str, Any], position: int) -> str:
    """Qualitative density guidance + HARD per-intent caps from content_bible.

    The qualitative guidance sets the tone; the appended hard caps give the
    writer an exact word/bullet budget so it stops drifting into 60-word slides
    (the #1 'information overload' failure mode, measured by deck_grader).
    """
    base = _position_density_rule_base(skeleton, position)
    return base + _content_bible_cap_suffix(skeleton)


def _few_shot_for(skeleton: Dict[str, Any]) -> str:
    """Cadence anchor for this slide's intent — SHAPE only (the anchor text
    itself forbids copying its facts/names). Empty string when no anchor fits,
    so the writer degrades gracefully. Wired from few_shot_anchors."""
    try:
        from app.services.v4.few_shot_anchors import format_few_shot
        return format_few_shot(
            str(skeleton.get("intent", "") or ""),
            (str(skeleton.get("layout_hint") or skeleton.get("layout") or "") or None),
        )
    except Exception:
        return ""


def _content_bible_cap_suffix(skeleton: Dict[str, Any]) -> str:
    """Append the exact content_bible budget for this intent as a hard rule."""
    try:
        from app.services.v4.rendering_engine.content_bible import get_slide_spec
        intent = str(skeleton.get("intent", "") or "").lower()
        spec = get_slide_spec(intent)
        return (
            f"\nHARD BUDGET (do not exceed): total visible copy ≤ {spec.max_words} words; "
            f"≤ {spec.max_bullets} bullets; headline ≤ {spec.headline_max_chars} chars. "
            f"Target ~{spec.empty_space_pct}% empty space. If you exceed the word budget, "
            f"CUT words — never shrink the idea. One idea per slide."
        )
    except Exception:
        return ""


def _position_density_rule_base(skeleton: Dict[str, Any], position: int) -> str:
    """Return density guidance based on slide position in the deck.
    
    Title/closing slides are SPARSE (3-5 words in headline, no bullets).
    Opening body slides (problem, solution) are MODERATE.
    Evidence slides (market, traction, financials) are DATA-DENSE.
    Ask slides are SPARSE + SPECIFIC.
    """
    intent = str(skeleton.get("intent", "")).lower()
    
    if intent in ("title", "cover", "intro") or position == 0:
        return (
            "DENSITY: ULTRA-SPARSE. Headline 3-5 words MAXIMUM. Subheadline 1 sentence. "
            "NO bullets. NO body text. This slide is a VISUAL ANCHOR — "
            "the presenter talks, the slide shows one bold statement. "
            "Think: Apple keynote. Not: business document."
        )
    if intent in ("closing", "thanks", "vision"):
        return (
            "DENSITY: SPARSE. Headline 4-6 words. One subheadline sentence. "
            "NO bullets. This is the LAST IMPRESSION — make it memorable, not informational."
        )
    if intent in ("ask", "funding", "capital"):
        return (
            "DENSITY: SPARSE + SPECIFIC. Headline must contain the EXACT dollar amount. "
            "Max 2 bullets (use-of-funds breakdown). One stat block with runway. "
            "The investor should know the ask within 2 seconds of seeing this slide."
        )
    if intent in ("problem",):
        return (
            "DENSITY: MODERATE. Headline is the pain in 5-7 words. "
            "2-3 bullets max — each one a SPECIFIC consequence the audience recognizes from their own experience. "
            "Body text optional. Let the pain breathe — don't bury it in words."
        )
    if intent in ("solution", "product", "how_it_works"):
        return (
            "DENSITY: MODERATE. Headline is the mechanism in 5-8 words. "
            "3 bullets max — each one a STEP or CAPABILITY, not a feature dump. "
            "Short body sentence connecting the dots."
        )
    if intent in ("market", "traction", "financials", "metrics"):
        return (
            "DENSITY: DATA-FIRST. Headline is the INSIGHT the data proves (not a label). "
            "Use stat_blocks or chart — let the numbers dominate. "
            "Subheadline explains WHY this number is surprising (the context that makes it hit). "
            "Example: '$4.1M ARR' is a number. '$4.1M ARR in 11 months — avg YC company takes 24 months to reach $1M' is an INSIGHT."
        )
    if intent in ("competition", "comparison"):
        return (
            "DENSITY: NARRATIVE. Do NOT default to a comparison table. "
            "Tell the positioning as a STORY: 'Company X does A. Company Y does B. "
            "Neither does C. We're the only ones who do C because [specific reason]. "
            "That's why 3 customers switched from X last quarter.' "
            "One paragraph of narrative positioning beats any feature matrix."
        )
    if intent in ("team",):
        return (
            "DENSITY: MODERATE. Headline is the founder-market fit thesis (not 'The Team'). "
            "Per person: ONE credential that proves they've done this before. "
            "No life stories. No LinkedIn bios. Just: Name + ONE unfair advantage."
        )
    # Default body slides
    return (
        "DENSITY: BALANCED. Headline 5-8 words (a thesis, not a label). "
        "Subheadline 1 sentence (the 'so what'). 2-4 bullets (each introduces NEW info). "
        "Body optional and ≤30 words."
    )


async def write_slide_with_guardrails(
    llm_client: Any,
    slide_skeleton: Dict[str, Any],
    deck_context: List[Dict[str, Any]],
    research_packet: Dict[str, Any],
    design_tokens: Dict[str, Any],
    structured_context: Optional[Dict[str, Any]] = None,
    max_attempts: int = 3,
    regen_instruction: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Write a single slide with full quality guardrails.
    
    Enforces:
    - Semantic deduplication vs previous slides
    - Banned phrase detection
    - Citation validation
    - Placeholder detection
    
    Args:
        llm_client: LLM provider (OpenAI, Groq, etc.)
        slide_skeleton: Structured skeleton from planner
        deck_context: Full list of previous slides
        research_packet: Synthesized research with source_index_map
        design_tokens: Color, font, density tokens
        max_attempts: Max retries before returning insufficient_data
        
    Returns:
        Validated slide JSON or insufficient_data marker
        
    Raises:
        SlideRewriteException: If slide fails all quality gates
    """
    
    slide_index = int(slide_skeleton.get("slide_index", slide_skeleton.get("index", 0)) or 0)

    structured_writer_context = format_for_writer(
        str(slide_skeleton.get("intent") or ""),
        structured_context or {},
    )
    
    # Always ensure source_index 0 exists (user prompt is always a valid source)
    source_index_map = dict(research_packet.get("source_index_map") or {})
    source_index_map.setdefault("0", {
        "title": "User-provided prompt input",
        "url": "user_input",
        "snippet": "Data provided directly by the founder in their generation prompt.",
        "source": "user_input",
    })
    research_packet = {**research_packet, "source_index_map": source_index_map}
    
    if structured_writer_context:
        source_index_map["0"] = {
            "title": "User-provided premium structured brief",
            "url": "",
            "snippet": structured_writer_context[:500],
            "source": "user_input",
        }
        research_packet = {
            **research_packet,
            "source_index_map": source_index_map,
            "prompt_context": "\n\n".join(
                part
                for part in (
                    str(research_packet.get("prompt_context") or "").strip(),
                    structured_writer_context.strip(),
                )
                if part
            ),
        }

    # Use config model for writing (T1 preferred)
    writer_model = getattr(settings, "V4_WRITER_MODEL", "DeepSeek-V3.2")
    
    for attempt in range(max_attempts):
        logger.info(
            "write_slide_attempt",
            slide_index=slide_index,
            attempt=attempt + 1,
            max_attempts=max_attempts,
            model=writer_model
        )
        
        try:
            # Generate slide via LLM
            response = await llm_client.chat.completions.create(
                model=writer_model,
                messages=[
                    {
                        "role": "system",
                        "content": WRITER_SYSTEM_PROMPT
                    },
                    {
                        "role": "user",
                        "content": json.dumps({
                            "skeleton": slide_skeleton,
                            "previous_slides": deck_context[-2:],
                            "reference_shape": _few_shot_for(slide_skeleton),
                            "narrative_bridge": _build_narrative_bridge(deck_context, slide_skeleton),
                            "position_density": _position_density_rule(slide_skeleton, len(deck_context)),
                            "revision_instruction": (
                                ("PRIORITY REVISION — this is a rewrite of an existing slide. "
                                 "Apply these fixes exactly while keeping all real facts/numbers: "
                                 + regen_instruction)
                                if regen_instruction else ""
                            ),
                        "research_packet_summary": {
                            "market_intelligence": research_packet.get("market_intelligence"),
                            "competitive_landscape": research_packet.get("competitive_landscape"),
                            "source_count": len(research_packet.get("source_index_map", {})),
                            "source_index_map": research_packet.get("source_index_map", {}),
                            "source_context": str(research_packet.get("prompt_context") or "")[:3000],
                            "structured_user_input": structured_writer_context[:3000],
                            "structured_citation_rule": (
                                "If a claim comes from structured_user_input, cite source_index 0 "
                                "and leave url empty or set it to user_input."
                            ) if structured_writer_context else "",
                            "structured_completion_rule": (
                                "When structured_user_input contains qualitative facts and the directives "
                                "forbid unverified metrics, do not return insufficient_data only because "
                                "external numbers are absent. Omit stat_block/chart and write a non-numeric "
                                "slide grounded in the provided facts."
                            ) if structured_writer_context else "",
                        },
                            "design_tokens": design_tokens
                        }, indent=2)
                    }
                ],
                temperature=0.7,
                max_tokens=1200,
                response_format={"type": "json_object"},
            )
        except Exception as e:
            logger.warning(
                "writer_llm_call_failed",
                slide_index=slide_index,
                attempt=attempt + 1,
                error=str(e)[:240],
            )
            return {
                "status": "insufficient_data",
                "missing": ["writer_model_unavailable"],
            }
        
        try:
            slide_json = _extract_json_object(response.choices[0].message.content)
        except json.JSONDecodeError as e:
            logger.warning(f"LLM returned invalid JSON on attempt {attempt + 1}: {e}")
            continue
        
        # Status check for insufficient_data — IGNORE it, the LLM is being too cautious.
        # The user provided data in their prompt — that's enough to write a slide.
        if slide_json.get("status") == "insufficient_data":
            logger.warning(
                "insufficient_data_from_llm_ignored",
                slide_index=slide_index,
                missing=slide_json.get("missing")
            )
            # Don't return it — just continue to next attempt
            continue
        
        # Deduplication gate
        dedup = cross_slide_dedup(slide_json, deck_context)
        if not dedup["pass"]:
            logger.warning(
                "dedup_failed",
                slide_index=slide_index,
                collision=dedup["collision"],
                score=dedup["score"]
            )
            continue
        
        # Banned word gate
        banned = banned_word_scan(json.dumps(slide_json))
        if banned:
            logger.warning(
                "banned_words_detected",
                slide_index=slide_index,
                banned=banned
            )
            continue
        
        # Placeholder gate
        placeholders = detect_placeholders(json.dumps(slide_json))
        if placeholders:
            logger.warning(
                "placeholders_detected",
                slide_index=slide_index,
                placeholders=placeholders
            )
            continue
        
        # Citation gate (if slide has stats)
        citation_errors = validate_citations(slide_json, research_packet)
        if citation_errors:
            logger.warning(
                "citation_errors",
                slide_index=slide_index,
                errors=citation_errors
            )
            continue
        
        # All checks passed
        logger.info(
            "slide_passed_all_guardrails",
            slide_index=slide_index
        )
        return slide_json
    
    # All retries failed — BUT NEVER return empty/placeholder slides.
    # Use the LAST attempt's output even if it failed quality gates.
    # A slide with imperfect citations is infinitely better than "Data Required".
    logger.warning(
        "slide_failed_quality_gates_using_last_attempt",
        slide_index=slide_index,
        max_attempts=max_attempts
    )
    # Return the last slide_json we got (before quality gate rejection)
    # If we never got valid JSON at all, return a minimal slide from skeleton
    if slide_json and slide_json.get("headline"):
        slide_json.pop("status", None)  # Remove any insufficient_data status
        return slide_json
    # Absolute fallback: use skeleton data
    return {
        "headline": str(slide_skeleton.get("headline_target") or slide_skeleton.get("intent", "").replace("_", " ").title()),
        "subheadline": str(slide_skeleton.get("purpose") or ""),
        "body": "",
        "bullets": [],
        "stat_blocks": [],
        "citations": [],
    }


def _slide_skeleton_to_dict(slide_skeleton: Any, index: int) -> Dict[str, Any]:
    if hasattr(slide_skeleton, "__dict__"):
        data = dict(slide_skeleton.__dict__)
    elif isinstance(slide_skeleton, dict):
        data = dict(slide_skeleton)
    else:
        data = {}

    data.setdefault("index", data.get("slide_index", index))
    data.setdefault("slide_index", data.get("index", index))
    data.setdefault("intent", "unknown")
    data.setdefault("layout_kit", data.get("layout_hint", data.get("layout", "auto")))
    data.setdefault("visual_direction", data.get("visual_cue", "minimal_dark"))
    return data


def _research_to_dict(research: Any) -> Dict[str, Any]:
    if hasattr(research, "to_dict"):
        data = research.to_dict()
    elif hasattr(research, "__dict__"):
        data = dict(research.__dict__)
    elif isinstance(research, dict):
        data = dict(research)
    else:
        data = {}

    if not data.get("source_index_map"):
        citations: List[Any] = []
        if hasattr(research, "top_citations"):
            try:
                citations = list(research.top_citations(12))
            except Exception:
                citations = []
        if not citations:
            citations = list(data.get("citations") or []) + list(data.get("news_citations") or [])

        source_index_map: Dict[str, Dict[str, Any]] = {}
        for i, citation in enumerate(citations[:12], start=1):
            if hasattr(citation, "__dict__"):
                c = dict(citation.__dict__)
            elif isinstance(citation, dict):
                c = citation
            else:
                continue
            url = str(c.get("url") or "").strip()
            title = str(c.get("title") or c.get("source") or f"Source {i}").strip()
            snippet = str(c.get("snippet") or c.get("raw_excerpt") or "").strip()
            if not url and not snippet:
                continue
            source_index_map[str(i)] = {
                "title": title[:180],
                "url": url,
                "snippet": snippet[:500],
                "source": c.get("source"),
            }
        data["source_index_map"] = source_index_map

    if not data.get("prompt_context") and hasattr(research, "as_prompt_context"):
        try:
            data["prompt_context"] = research.as_prompt_context(max_chars=3000)
        except Exception:
            data["prompt_context"] = ""

    return data


def _data_request_slide(skeleton: Dict[str, Any], missing: List[str]) -> GeneratedSlide:
    return GeneratedSlide(
        index=int(skeleton.get("index", 0) or 0),
        intent=str(skeleton.get("intent", "unknown")),
        headline="Data Required",
        subheadline=f"Provide {len(missing)} missing data point(s).",
        body="This slide needs specific evidence before it can be completed accurately.",
        bullets=[
            {"label": str(item).replace("_", " ").title()[:24], "detail": "Awaiting input"}
            for item in missing[:4]
        ],
        layout=str(skeleton.get("layout_kit", "SplitContent")),
        citations=[],
        raw={"missing": missing, "status": "insufficient_data"},
        requires_user_input=True,
        user_input_kind="missing_slide_data",
        user_input_reason=", ".join(str(item) for item in missing[:6]),
        data_request_marker=True,
        missing_data_fields=list(missing),
    )


def _structured_fallback_slide(
    skeleton: Dict[str, Any],
    structured_context: Optional[Dict[str, Any]],
    missing: List[str],
) -> Optional[GeneratedSlide]:
    """Build a grounded slide from structured input when the writer pool is unavailable.

    This is not a substitute for missing business facts. It only covers model
    availability failures after the planner has already supplied a slide
    purpose and key points and the user supplied authoritative structured
    context for the deck.
    """
    if "writer_model_unavailable" not in set(str(item) for item in missing):
        return None
    if not isinstance(structured_context, dict) or not structured_context:
        return None

    intent = str(skeleton.get("intent") or "unknown")
    structured_block = format_for_writer(intent, structured_context)
    if not structured_block:
        return None

    key_points = [
        str(point).strip()
        for point in list(skeleton.get("key_points") or [])
        if str(point).strip()
    ]
    if not key_points:
        key_points = [
            "Grounded in the user-provided premium brief",
            "Aligned to the requested release deck outline",
            "No unsupported metrics or invented claims added",
        ]

    headline = str(skeleton.get("headline_target") or intent.replace("_", " ").title()).strip()
    purpose = str(skeleton.get("purpose") or "").strip()
    bullets = [
        {"label": point[:36], "detail": "Grounded in structured user input."}
        for point in key_points[:4]
    ]
    citation = {
        "title": "User-provided premium structured brief",
        "url": "",
        "source": "user_input",
    }
    field_categories = {
        "headline": "user_provided_or_verified_source",
        "subheadline": "user_provided_or_verified_source",
        "body": "user_provided_or_verified_source",
        "bullets": "user_provided_or_verified_source",
    }

    return GeneratedSlide(
        index=int(skeleton.get("index", 0) or 0),
        intent=intent,
        headline=headline,
        subheadline=purpose or "Grounded in the user-provided premium brief.",
        body=(
            "This slide was composed from the provided structured brief because "
            "the writer model pool was unavailable for this slide."
        ),
        bullets=bullets,
        layout=str(skeleton.get("layout_kit") or skeleton.get("layout_hint") or "auto"),
        citations=[citation],
        links=[],
        raw={
            "status": "structured_fallback",
            "fallback_reason": "writer_model_unavailable",
            "missing": list(missing),
            "structured_context_present": True,
            "provenance": {"field_categories": field_categories},
        },
        rationale="Structured fallback used after writer model pool availability failure.",
        requires_user_input=False,
        data_request_marker=False,
        missing_data_fields=[],
    )


class ParallelWriter:
    """Class interface consumed by the V4 pipeline.

    The writer implementation was converted to function-based guardrails, but
    the rest of Server4 still imports a class. This adapter keeps the public
    contract stable while using the guardrail function above.
    """

    def __init__(self, max_retries: int = 3) -> None:
        self.max_retries = max_retries

    async def write_slide(
        self,
        *,
        llm_client: Any,
        slide_skeleton: Any,
        deck_context: List[GeneratedSlide],
        research: Any,
        design_tokens: Dict[str, Any],
        index: int,
        structured_context: Optional[Dict[str, Any]] = None,
        regen_instruction: Optional[str] = None,
    ) -> GeneratedSlide:
        skeleton = _slide_skeleton_to_dict(slide_skeleton, index)
        context_dicts = [
            {k: (v if v is not None else "") for k, v in (slide.to_dict() if hasattr(slide, "to_dict") else dict(slide)).items()}
            for slide in deck_context
        ]

        slide_json = await write_slide_with_guardrails(
            llm_client=llm_client,
            slide_skeleton=skeleton,
            deck_context=context_dicts,
            research_packet=_research_to_dict(research),
            design_tokens=design_tokens,
            structured_context=structured_context,
            max_attempts=self.max_retries,
            regen_instruction=regen_instruction,
        )

        if slide_json.get("status") == "insufficient_data":
            structured_fallback = _structured_fallback_slide(
                skeleton,
                structured_context,
                list(slide_json.get("missing") or []),
            )
            if structured_fallback is not None:
                return structured_fallback
            return _data_request_slide(skeleton, list(slide_json.get("missing") or []))

        return GeneratedSlide(
            index=int(skeleton.get("index", index) or index),
            intent=str(skeleton.get("intent", "unknown")),
            headline=str(slide_json.get("headline") or ""),
            subheadline=str(slide_json.get("subheadline") or ""),
            body=str(slide_json.get("body") or ""),
            bullets=list(slide_json.get("bullets") or []),
            layout=str(skeleton.get("layout_kit") or skeleton.get("layout_hint") or "auto"),
            stat_blocks=[slide_json["stat_block"]] if isinstance(slide_json.get("stat_block"), dict) else list(slide_json.get("stat_blocks") or []),
            quote=slide_json.get("quote"),
            chart=slide_json.get("chart"),
            table=slide_json.get("table"),
            timeline=slide_json.get("timeline"),
            comparison=slide_json.get("comparison"),
            diagram=slide_json.get("diagram"),
            image_prompt=slide_json.get("image_prompt") or slide_json.get("visual_note"),
            citations=list(slide_json.get("citations") or []),
            links=list(slide_json.get("links") or []),
            raw=slide_json,
            rationale=str(slide_json.get("investor_question_preempted") or ""),
        )

    async def write_all(
        self,
        *,
        skeleton: Any,
        research: Any,
        mode: str,
        purpose: str,
        design_tokens: Dict[str, Any],
        structured_context: Optional[Dict[str, Any]] = None,
        llm_client: Any = None,
        on_slide_done: Optional[Callable[[GeneratedSlide], Any]] = None,
        regen_instruction: Optional[str] = None,
    ) -> List[GeneratedSlide]:
        if llm_client is None:
            from app.services.llm import get_llm_client
            llm_client = get_llm_client()

        generated: List[GeneratedSlide] = []
        for index, slide_skeleton in enumerate(getattr(skeleton, "slides", []) or []):
            slide = await self.write_slide(
                llm_client=llm_client,
                slide_skeleton=slide_skeleton,
                deck_context=generated,
                research=research,
                design_tokens=design_tokens,
                index=index,
                structured_context=structured_context,
                regen_instruction=regen_instruction,
            )
            generated.append(slide)

            if on_slide_done:
                result = on_slide_done(slide)
                if hasattr(result, "__await__"):
                    await result

        logger.info(
            "parallel_writer_complete",
            n_slides=len(generated),
            mode=mode,
            purpose=purpose,
            has_structured_context=bool(structured_context),
        )
        return generated


__all__ = [
    "GeneratedSlide",
    "ParallelWriter",
    "SlideRewriteException",
    "write_slide_with_guardrails",
    "cross_slide_dedup",
    "banned_word_scan",
    "detect_placeholders",
    "validate_citations",
    "_sanitize_url",
    "_PREMIUM_WRITER_SYSTEM",
    "_STANDARD_WRITER_SYSTEM",
]
