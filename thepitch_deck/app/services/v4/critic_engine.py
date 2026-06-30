"""
app/services/v4/critic_engine.py (REPLACE - NOT NEW FILE)
Auto-reject gates for redundancy, substance, specificity, investor persuasion, visual fit.
Replaces existing evaluation logic. Use this instead of critic_engine_v2_gates.py.
"""

import json
import re
import difflib
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
import structlog

logger = structlog.get_logger()

# Reuse banned phrase list from parallel_writer
BANNED_PHRASES = {
    "leverage", "synergy", "disrupt", "disruptive", "innovative solution",
    "next-generation", "cutting-edge", "world-class", "seamless", "robust",
    "scalable platform", "end-to-end", "holistic", "best-in-class", "game-changing",
    "actionable insights", "drive growth", "unlock value", "empower", "streamline",
    "synergistic", "paradigm shift", "thought leadership", "value-add", "move the needle",
    "circle back", "low-hanging fruit", "boil the ocean", "run it up the flagpole"
}

PLACEHOLDER_PATTERNS = [
    r"background image for", r"insert .* here", r"\btbd\b",
    r"\bplaceholder\b", r"\[insert", r"\(image\)",
    r"photo of", r"logo here", r"coming soon", r"to be determined",
    r"\{\{.*\}\}", r"___", r"\*\*\*"
]


@dataclass
class SlideScore:
    index: int
    score: float
    status: str
    reasons: List[str] = field(default_factory=list)
    rewrite_strategy: Optional[str] = None
    specific_feedback: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "score": self.score,
            "status": self.status,
            "reasons": self.reasons,
            "rewrite_strategy": self.rewrite_strategy,
            "specific_feedback": self.specific_feedback,
        }


@dataclass
class CriticReport:
    overall: float
    passed: int
    failed: int
    threshold: float
    slide_reports: Dict[int, Dict[str, Any]] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall": self.overall,
            "passed": self.passed,
            "failed": self.failed,
            "threshold": self.threshold,
            "slide_reports": self.slide_reports,
            "recommendations": self.recommendations,
        }


def detect_placeholders(slide: Dict[str, Any]) -> List[str]:
    """Detect placeholder text patterns."""
    hits = []
    text = json.dumps(slide).lower()
    for pattern in PLACEHOLDER_PATTERNS:
        if re.search(pattern, text):
            hits.append(pattern)
    return hits


def detect_banned_words(slide: Dict[str, Any]) -> List[str]:
    """Detect banned marketing phrases."""
    found = []
    lower = json.dumps(slide).lower()
    for phrase in BANNED_PHRASES:
        if phrase in lower:
            found.append(phrase)
    return found


def char_overlap(a: str, b: str) -> float:
    """
    Compute character-level sequence similarity (not set overlap).
    Uses difflib SequenceMatcher for proper sequence alignment.
    """
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def check_body_repetition(slide: Dict[str, Any]) -> bool:
    """Check if body is >60% identical to headline or subheadline."""
    body = slide.get("body", "").lower()
    headline = slide.get("headline", "").lower()
    subheadline = slide.get("subheadline", "").lower()

    if char_overlap(body, headline) > 0.6:
        return True
    if char_overlap(body, subheadline) > 0.6:
        return True
    return False


def _slide_prose(slide: Dict[str, Any]) -> str:
    """Concatenate the human-readable PROSE of a slide (never the JSON structure),
    so loop/placeholder checks don't false-positive on repeated JSON keys."""
    parts = [str(slide.get("headline") or ""), str(slide.get("subheadline") or ""),
             str(slide.get("body") or "")]
    for b in (slide.get("bullets") or []):
        if isinstance(b, dict):
            parts.append(str(b.get("label") or b.get("text") or ""))
            parts.append(str(b.get("detail") or b.get("desc") or ""))
        else:
            parts.append(str(b))
    return " ".join(p for p in parts if p).strip()


def check_looped_sentence(slide: Dict[str, Any]) -> bool:
    """Check for a genuinely repeated phrase in the slide's PROSE (not its JSON
    structure). Uses a 5-word window so normal repeated short words don't trip it."""
    text = _slide_prose(slide)
    words = text.split()
    if len(words) < 6:
        return False
    seen: set = set()
    for i in range(len(words) - 4):
        chunk = " ".join(words[i:i + 5]).lower()
        if chunk in seen:
            return True
        seen.add(chunk)
    return False


def evaluate_slide(
    slide: Dict[str, Any],
    deck_context: List[Dict[str, Any]],
    research_packet: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Critic Engine: Comprehensive slide evaluation.
    
    Scoring: 0-10. Passes only if >= 9.0 for standard, >= 9.2 for premium.
    
    Returns:
        {
            'status': 'passed' | 'rejected',
            'score': float,
            'reasons': [str],
            'rewrite_strategy': str,
            'specific_feedback': str
        }
    """
    score = 10.0
    reasons = []

    # ===== AUTO-REJECT CONDITIONS (Score = 0) =====

    # 1. Placeholder text
    placeholders = detect_placeholders(slide)
    if placeholders:
        reasons.append(f"Placeholder text detected: {placeholders}")
        return {
            "status": "rejected",
            "score": 0,
            "reasons": reasons,
            "rewrite_strategy": "tighten_copy",
            "specific_feedback": "Remove all placeholder text before regenerating slide."
        }

    # 2. Banned words
    banned = detect_banned_words(slide)
    if banned:
        reasons.append(f"Banned words detected: {banned}")
        return {
            "status": "rejected",
            "score": 0,
            "reasons": reasons,
            "rewrite_strategy": "tighten_copy",
            "specific_feedback": f"Replace banned marketing phrases: {', '.join(banned)}"
        }

    # 3. Body is >60% identical to headline
    if check_body_repetition(slide):
        reasons.append("Body text is >60% identical to headline or subheadline")
        return {
            "status": "rejected",
            "score": 0,
            "reasons": reasons,
            "rewrite_strategy": "tighten_copy",
            "specific_feedback": "Body must introduce NEW information, not restate headline/subheadline."
        }

    # 4. Looped/repeated sentences
    if check_looped_sentence(slide):
        reasons.append("Looped or repeated sentence detected")
        return {
            "status": "rejected",
            "score": 0,
            "reasons": reasons,
            "rewrite_strategy": "tighten_copy",
            "specific_feedback": "Remove duplicate phrases and sentences."
        }

    # 5. Too many bullets (>4)
    bullets = slide.get("bullets", [])
    if len(bullets) > 4:
        reasons.append(f"Too many bullets: {len(bullets)} (max 4)")
        return {
            "status": "rejected",
            "score": 0,
            "reasons": reasons,
            "rewrite_strategy": "tighten_copy",
            "specific_feedback": "Reduce bullets to maximum 4 items."
        }

    # 6. Too many colors (>4)
    colors_used = set()
    for key in ["primary", "secondary", "accent", "background", "surface", "text_primary"]:
        if slide.get(key):
            colors_used.add(key)
    if len(colors_used) > 4:
        reasons.append(f"Too many distinct colors: {len(colors_used)} (max 4)")
        return {
            "status": "rejected",
            "score": 0,
            "reasons": reasons,
            "rewrite_strategy": "fix_tokens_or_relayout",
            "specific_feedback": "Limit colors to 4: background, text, accent, surface."
        }

    # ===== WEIGHTED SCORING =====

    # Redundancy (Weight 3x)
    body_text = slide.get("body", "") + " " + json.dumps(slide.get("bullets", []))
    similar_slides = 0
    for other in deck_context[-3:]:
        other_text = other.get("body", "") + " " + json.dumps(other.get("bullets", []))
        words_a = set(body_text.lower().split())
        words_b = set(other_text.lower().split())
        if words_a and words_b:
            jaccard = len(words_a & words_b) / len(words_a | words_b)
            if jaccard > 0.65:
                similar_slides += 1
    if similar_slides > 0:
        score -= 3 * similar_slides
        reasons.append(f"Semantic similarity with {similar_slides} previous slide(s)")

    # Substance (Weight 2x) - every claim needs mechanism or number
    if not re.search(r'\d+', json.dumps(slide)) and "mechanism" not in json.dumps(slide).lower():
        score -= 2
        reasons.append("Lacks substantive claims with mechanisms or numbers")

    # Specificity (Weight 2x)
    if "legacy vendors" in json.dumps(slide).lower() or "competitors" not in json.dumps(slide).lower():
        score -= 1
        reasons.append("Competitors must be NAMED, not generic")
    if not re.search(r'(Q\d|202[0-9]|20[0-9]{2}|month|week|day)', json.dumps(slide)):
        score -= 1
        reasons.append("Missing specific timeframes (Q1 2026, 90 days, etc.)")

    # Investor Persuasion (Weight 2x)
    if not slide.get("investor_question_preempted"):
        score -= 2
        reasons.append("Missing investor_question_preempted field")

    # Visual Fit (Weight 1x)
    layout = slide.get("layout_kit", "")
    if layout == "StatHero" and not slide.get("stat_block"):
        score -= 1
        reasons.append("StatHero layout requires stat_block")
    if layout == "ComparisonBlock" and "competitor" not in json.dumps(slide).lower():
        score -= 1
        reasons.append("ComparisonBlock requires named competitors")

    # Floor score at 0
    score = max(0, score)

    if score < 9.0:
        return {
            "status": "rejected",
            "score": score,
            "reasons": reasons,
            "rewrite_strategy": "regenerate_with_critic_feedback",
            "specific_feedback": " ".join(reasons)
        }
    else:
        return {
            "status": "passed",
            "score": score,
            "strengths": ["Passed all quality gates"],
            "minor_tweaks": []
        }


def _slide_to_dict(slide: Any) -> Dict[str, Any]:
    if hasattr(slide, "to_dict"):
        return slide.to_dict()
    if hasattr(slide, "__dict__"):
        return dict(slide.__dict__)
    if isinstance(slide, dict):
        return dict(slide)
    return {}


def _research_to_dict(research: Any) -> Dict[str, Any]:
    if hasattr(research, "to_dict"):
        return research.to_dict()
    if hasattr(research, "__dict__"):
        return dict(research.__dict__)
    if isinstance(research, dict):
        return dict(research)
    return {}


class CriticEngine:
    """Class interface consumed by the V4 pipeline."""

    async def evaluate(
        self,
        *,
        slides: List[Any],
        skeleton: Any,
        research: Any,
        mode: str = "standard",
    ) -> CriticReport:
        threshold = 9.2 if mode == "premium" else 9.0
        research_packet = _research_to_dict(research)
        reports: Dict[int, Dict[str, Any]] = {}
        scores: List[float] = []
        passed = 0
        failed = 0
        recommendations: List[str] = []

        previous: List[Dict[str, Any]] = []
        for idx, slide in enumerate(slides):
            slide_dict = _slide_to_dict(slide)
            result = evaluate_slide(
                slide=slide_dict,
                deck_context=previous,
                research_packet=research_packet,
            )
            reports[idx] = result
            scores.append(float(result.get("score", 0.0) or 0.0))
            if result.get("status") == "passed" and float(result.get("score", 0.0) or 0.0) >= threshold:
                passed += 1
            else:
                failed += 1
                feedback = result.get("specific_feedback") or "; ".join(result.get("reasons") or [])
                if feedback:
                    recommendations.append(f"Slide {idx + 1}: {feedback}")
            previous.append(slide_dict)

        overall = sum(scores) / len(scores) if scores else 0.0
        logger.info(
            "critic_engine_complete",
            overall=overall,
            passed=passed,
            failed=failed,
            threshold=threshold,
            skeleton_title=getattr(skeleton, "title", None),
        )
        return CriticReport(
            overall=overall,
            passed=passed,
            failed=failed,
            threshold=threshold,
            slide_reports=reports,
            recommendations=recommendations,
        )


__all__ = [
    "CriticEngine",
    "CriticReport",
    "SlideScore",
    "evaluate_slide",
    "detect_placeholders",
    "detect_banned_words",
]
