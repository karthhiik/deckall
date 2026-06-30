"""Policy helpers for safe presentation image prompts.

Generated slide images are background/illustration assets, not text renderers.
This module keeps readable words, diagrams, and UI labels out of image-model
prompts so Studio/PDF exports do not show pseudo-text artifacts.
"""

from __future__ import annotations

import re
from typing import Any

TEXT_FORBIDDEN_NEGATIVE = (
    "No on-image text, no text, no letters, no numerals, no captions, "
    "no UI labels, no logos, no watermark, no signs, no symbols that resemble "
    "writing, no pseudo-words, no chart labels, no dashboard text, no map labels."
)

_RISK_TERMS = {
    "diagram",
    "flowchart",
    "flow chart",
    "pipeline",
    "map",
    "mapping",
    "dashboard",
    "ui",
    "screen",
    "table",
    "chart",
    "graph",
    "label",
    "labels",
    "text",
    "words",
    "typography",
}

_TEXTY_CHARS = re.compile(r"[^a-zA-Z0-9\s\-_/]")
_MANY_WORDS = re.compile(r"\b[a-zA-Z][a-zA-Z0-9\-]{2,}\b")


def sanitize_prompt_subject(value: Any, *, fallback: str = "premium abstract business system") -> str:
    """Return a non-readable concept phrase for image prompts.

    We intentionally do not pass full slide headlines into image models. Long
    named phrases encourage generated text artifacts. Keep only broad concepts.
    """

    text = str(value or "").strip()
    if not text:
        return fallback
    text = _TEXTY_CHARS.sub(" ", text)
    words = [w.lower() for w in _MANY_WORDS.findall(text)]
    stop = {
        "the", "and", "for", "with", "from", "into", "that", "this", "every",
        "slide", "image", "visual", "data", "grounded", "diagram", "shows",
        "visualizes", "described", "provided", "directives", "points",
    }
    concepts = []
    for word in words:
        if word in stop or len(word) < 4:
            continue
        if word not in concepts:
            concepts.append(word)
        if len(concepts) >= 5:
            break
    if not concepts:
        return fallback
    return "abstract " + " ".join(concepts[:5]) + " system"


def is_text_or_diagram_prompt_risk(value: Any) -> bool:
    text = str(value or "").lower()
    if not text:
        return False
    return any(term in text for term in _RISK_TERMS)


def append_no_text_policy(prompt: str) -> str:
    text = str(prompt or "").strip()
    if not text:
        return TEXT_FORBIDDEN_NEGATIVE
    if "no pseudo-words" in text.lower() and "no ui labels" in text.lower():
        return text
    return f"{text} Avoid: {TEXT_FORBIDDEN_NEGATIVE}"
