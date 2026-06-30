#!/usr/bin/env python3
"""Adversarial robustness test for the core renderer. Throws malformed, empty,
oversized, wrong-typed, and hostile inputs at render_premium_deck to prove it
never crashes, never emits a render error, and never produces an empty slide.
Then runs the layout QA on the hardest deck.
"""
import sys, re, traceback
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

HUGE = "Scaling Autonomous Last-Mile Drone Delivery Infrastructure Across Rural Healthcare Networks " * 3
INJECT = '</script><script>alert(1)</script> & "quotes" <b>bold</b>'
EMOJI = "🚀 Médico — café déjà vu 日本語 العربية"

CASES = {
    "empty_slides_just_intent": [
        {"intent": "title"}, {"intent": "problem"}, {"intent": "solution"},
        {"intent": "market"}, {"intent": "traction"}, {"intent": "business_model"},
        {"intent": "competition"}, {"intent": "team"}, {"intent": "roadmap"},
        {"intent": "financials"}, {"intent": "ask"}, {"intent": "closing"},
    ],
    "all_none_values": [
        {"intent": "title", "headline": None, "subheadline": None, "tagline": None},
        {"intent": "problem", "headline": None, "bullets": None, "stat_blocks": None},
        {"intent": "traction", "stat_blocks": None, "stats": None},
        {"intent": "ask", "use_of_funds": None, "bullets": None},
    ],
    "huge_text_everywhere": [
        {"intent": "title", "headline": HUGE, "subheadline": HUGE},
        {"intent": "problem", "headline": HUGE,
         "bullets": [{"label": HUGE, "detail": HUGE} for _ in range(8)]},
        {"intent": "ask", "headline": HUGE,
         "bullets": [{"label": HUGE, "detail": HUGE} for _ in range(6)]},
    ],
    "html_injection": [
        {"intent": "title", "headline": INJECT, "subheadline": INJECT},
        {"intent": "problem", "headline": INJECT, "bullets": [INJECT, {"label": INJECT, "detail": INJECT}]},
        {"intent": "traction", "stat_blocks": [{"primary_stat": INJECT, "primary_label": INJECT}]},
    ],
    "wrong_types": [
        {"intent": "problem", "headline": 12345, "bullets": "not a list"},
        {"intent": "traction", "stat_blocks": {"not": "a list"}, "stats": "x"},
        {"intent": "market", "chart": [1, 2, 3]},
        {"intent": "competition", "comparison": "string instead of dict"},
        {"intent": "roadmap", "timeline": 42},
        {"intent": "team", "team_members": [None, "x", {"name": None}]},
    ],
    "unicode_rtl": [
        {"intent": "title", "headline": EMOJI, "subheadline": EMOJI},
        {"intent": "solution", "headline": EMOJI, "bullets": [{"label": EMOJI, "detail": EMOJI}]},
    ],
    "single_slide": [{"intent": "title", "headline": "Just One Slide"}],
    "unknown_intents": [
        {"intent": "blah_unknown", "headline": "Mystery", "bullets": ["a", "b"]},
        {"intent": "", "headline": "No intent"},
        {"intent": "gtm", "headline": "Go to market", "bullets": [{"label": "x", "detail": "y"}]},
        {"intent": "why_now", "headline": "Why now"},
    ],
    "numeric_weirdness": [
        {"intent": "traction", "stat_blocks": [
            {"primary_stat": "∞", "primary_label": "x", "secondary_stat": "N/A", "secondary_label": "y"}]},
        {"intent": "market", "chart": {"type": "bar", "data": [
            {"label": "a", "value": "not a number"}, {"label": "b", "value": None},
            {"label": "c", "value": 1e9}]}},
    ],
}


def check_html(name, slides):
    try:
        html = render_premium_deck(slides=slides, company_name="EdgeCo", industry="logistics",
                                   description="stress test")
    except Exception as exc:
        return f"CRASH: {exc}\n{traceback.format_exc()}", None
    issues = []
    if "render error" in html:
        issues.append(f"{html.count('render error')} render-error placeholder(s)")
    # every slide section must contain some visible text inside .si
    secs = re.split(r'<section class="s', html)[1:]
    for i, sec in enumerate(secs):
        m = re.search(r'<div class="si[^"]*">(.*?)</section>', sec, re.S)
        inner = m.group(1) if m else sec
        text = re.sub(r"<[^>]+>", "", inner)
        text = re.sub(r"\s+", "", text)
        if len(text) < 2:
            issues.append(f"slide {i+1} has empty .si")
    # raw <script> injection must not survive unescaped in content
    if "<script>alert(1)" in html:
        issues.append("XSS: unescaped <script> survived")
    return ("OK" if not issues else "; ".join(issues)), html


def main():
    out = ROOT / "qa_outputs"
    hardest_html = None
    fails = 0
    print("ROBUSTNESS TEST\n" + "=" * 64)
    for name, slides in CASES.items():
        status, html = check_html(name, slides)
        flag = "PASS" if status == "OK" else "FAIL"
        if status != "OK":
            fails += 1
        print(f"[{flag}] {name:26s} {status if status!='OK' else ''}")
        if name == "huge_text_everywhere" and html:
            hardest_html = html
    if hardest_html:
        (out / "robust_huge.html").write_text(hardest_html, encoding="utf-8")
        print("\nwrote qa_outputs/robust_huge.html (run layout/aesthetic QA on it)")
    print("=" * 64)
    print("ALL ROBUSTNESS CHECKS PASS" if fails == 0 else f"{fails} case(s) FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
