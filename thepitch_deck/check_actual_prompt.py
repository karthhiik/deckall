"""
Measure the ACTUAL total prompt size that gets sent to Kimi-K2.6
This simulates what happens in llm_designer.design_slide()
"""
import json
import sys
sys.path.insert(0, '.')

# 1. The system prompt (already measured: ~1544 chars)
from app.services.v4.rendering_engine.llm_designer import (
    DESIGN_SYSTEM_PROMPT,
    SLIDE_PROMPT_TEMPLATE,
    _get_intent_direction,
    _format_design_tokens,
    _summarize_previous,
    _mode_description,
)
from app.services.v4.rendering_engine.themes import resolve_theme
from app.services.v4.rendering_engine.design_primitives.emotional_design_engine import (
    generate_design_brief,
    format_brief_for_llm,
)
from app.services.v4.rendering_engine.slide_compositor import (
    analyze_content,
    decide_layout,
    assign_colors,
    format_compositor_brief,
)

# Simulate a typical slide
test_slide = {
    "intent": "traction",
    "headline": "From 0 to $4.1M ARR in 11 Months",
    "subheadline": "Without a single outbound hire",
    "bullets": [
        {"label": "MRR Growth", "detail": "18% month-over-month sustained for 6 months"},
        {"label": "NRR", "detail": "147% net revenue retention"},
        {"label": "Payback", "detail": "4 month CAC payback period"},
    ],
    "stat_blocks": [
        {"value": "$4.1M", "label": "ARR"},
        {"value": "147%", "label": "NRR"},
        {"value": "4mo", "label": "Payback"},
    ],
    "body": "",
}

# Simulate theme/tokens
theme = resolve_theme(None, None)
tokens = _format_design_tokens(theme, "dark")

# Build emotional brief
emotional_brief_obj = generate_design_brief(
    intent=test_slide["intent"],
    headline=test_slide["headline"],
    subheadline=test_slide["subheadline"],
    bullets=test_slide["bullets"],
    stat_blocks=test_slide["stat_blocks"],
    body="",
    previous_emotions=[],
)
emotional_brief_text = format_brief_for_llm(emotional_brief_obj)

# Build compositor brief
content_types = analyze_content(test_slide)
layout_decision = decide_layout(
    content_types=content_types,
    intent="traction",
    has_chart=False,
    stat_count=3,
    bullet_count=3,
)
color_assignment = assign_colors(
    intent="traction",
    is_dark=True,
    accent="#F97316",
    stat_blocks=test_slide["stat_blocks"],
    headline=test_slide["headline"],
)
compositor_brief_text = format_compositor_brief(layout_decision, color_assignment)

# Previous summary
prev_summary = _summarize_previous([
    {"index": 0, "intent": "title", "mode": "gradient", "layout_desc": "hero-statement"},
    {"index": 1, "intent": "problem", "mode": "dark", "layout_desc": "asymmetric-split"},
])

# Build the final user prompt
prompt_data = {
    "intent": test_slide["intent"],
    "headline": test_slide["headline"],
    "subheadline": test_slide["subheadline"],
    "bullets": test_slide["bullets"][:6],
    "body": test_slide.get("body", ""),
    "stat_blocks": test_slide["stat_blocks"][:6],
    "company_name": "NovaPay",
}

user_prompt = SLIDE_PROMPT_TEMPLATE.format(
    slide_json=json.dumps(prompt_data, indent=2, default=str),
    design_tokens_json=json.dumps(tokens, indent=2),
    previous_summary=prev_summary,
    intent="traction",
    mode="dark",
    mode_description=_mode_description("dark"),
    index=3,
    total=12,
    intent_direction=_get_intent_direction("traction"),
    emotional_brief=emotional_brief_text + "\n\n" + compositor_brief_text,
)

print("=" * 60)
print("ACTUAL PROMPT SIZES SENT TO KIMI-K2.6")
print("=" * 60)
print()
print(f"1. SYSTEM PROMPT:")
print(f"   Characters: {len(DESIGN_SYSTEM_PROMPT)}")
print(f"   Words: {len(DESIGN_SYSTEM_PROMPT.split())}")
print(f"   Est tokens: ~{len(DESIGN_SYSTEM_PROMPT) // 4}")
print()
print(f"2. USER PROMPT (everything combined):")
print(f"   Characters: {len(user_prompt)}")
print(f"   Words: {len(user_prompt.split())}")
print(f"   Est tokens: ~{len(user_prompt) // 4}")
print()
print(f"3. BREAKDOWN:")
print(f"   - slide_json: {len(json.dumps(prompt_data, indent=2))} chars")
print(f"   - design_tokens_json: {len(json.dumps(tokens, indent=2))} chars")
print(f"   - previous_summary: {len(prev_summary)} chars")
print(f"   - intent_direction: {len(_get_intent_direction('traction'))} chars")
print(f"   - emotional_brief: {len(emotional_brief_text)} chars")
print(f"   - compositor_brief: {len(compositor_brief_text)} chars")
print()
print(f"4. TOTAL (system + user):")
total = len(DESIGN_SYSTEM_PROMPT) + len(user_prompt)
print(f"   Characters: {total}")
print(f"   Words: ~{len(DESIGN_SYSTEM_PROMPT.split()) + len(user_prompt.split())}")
print(f"   Est tokens: ~{total // 4}")
print()
print("=" * 60)
print("EMOTIONAL BRIEF CONTENT:")
print("=" * 60)
print(emotional_brief_text[:2000])
print("...")
