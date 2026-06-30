"""Find Kimi-K2.6's working prompt length limit."""
from openai import OpenAI

client = OpenAI(
    base_url="https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1",
    api_key="REDACTED_AZURE_KEY",
)

# Test with a medium-length design prompt (stripped down)
COMPACT_PROMPT = """You produce HTML for one presentation slide. The parent has a dark WebGL background.

RULES:
- Return ONLY inner HTML with inline styles. No explanation.
- Use ONLY: #fff for headlines, rgba(255,255,255,.4) for body, rgba(255,255,255,.25) for labels
- Accent color: #0ea5e9 (use on section labels and ONE highlight)
- Cards: background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.04);border-radius:12px;padding:22px
- Fonts: 'Inter',sans-serif for text. 'JetBrains Mono' for numbers.
- 60% empty space. Grid layout. height:100%.
- No background on root div. No serif fonts. No <style> tags."""

slide_data = """{
  "intent": "problem",
  "headline": "Carbon accounting is broken.",
  "subheadline": "Manual processes take months and cost millions.",
  "stat_blocks": [
    {"value": "6mo", "label": "Average audit time"},
    {"value": "$2.4M", "label": "Compliance penalty"},
    {"value": "73%", "label": "Inaccurate baselines"}
  ]
}"""

user_msg = f"""{COMPACT_PROMPT}

SLIDE DATA:
{slide_data}

Layout: 2 rows — headline top, 3-column stat cards bottom. Each card has label (uppercase 10px) and mono number (28px).
Return HTML only. Start with <div>."""

print(f"Prompt length: {len(COMPACT_PROMPT + user_msg)} chars")

completion = client.chat.completions.create(
    model="Kimi-K2.6",
    messages=[
        {"role": "system", "content": COMPACT_PROMPT},
        {"role": "user", "content": f"SLIDE DATA:\n{slide_data}\n\nLayout: 2 rows - headline top, 3-column stat cards bottom. Each card has uppercase label (10px) and mono number (28px colored). Return HTML only."}
    ],
    max_tokens=3000,
    temperature=0.7,
)
content = completion.choices[0].message.content
print(f"Response length: {len(content or '')}")
print(f"First 500 chars:\n{(content or 'EMPTY')[:500]}")
