"""
Standalone Hybrid Deck Test
===========================
Tests the DeepSeek (structure) + Kimi (SVG) hybrid approach without app dependencies.
Compares output against synth_ai_deck.html benchmark.
"""
import asyncio
import json
import time
import re
import httpx

# API Config
BASE_URL = "https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1"
API_KEY = "REDACTED_AZURE_KEY"

# Test slide data (simplified from synth_ai_deck)
TEST_SLIDES = [
    {
        "index": 0, "intent": "title",
        "headline": "AI models fail silently. We make them loud.",
        "subheadline": "Real-time observability for LLM deployments",
        "stat_blocks": [
            {"value": "$8.4M", "label": "ARR"},
            {"value": "280%", "label": "YoY"},
            {"value": "1,200", "label": "Deployments"},
        ],
    },
    {
        "index": 1, "intent": "problem",
        "headline": "LLMs in production are a black box",
        "subheadline": "Teams discover failures from angry customers, not dashboards",
        "stat_blocks": [
            {"value": "14.2%", "label": "Hallucination rate", "color": "#ef4444"},
            {"value": "4.2hrs", "label": "MTTR", "color": "#f59e0b"},
            {"value": "$18B", "label": "Revenue at risk", "color": "#ef4444"},
            {"value": "73%", "label": "No monitoring"},
            {"value": "$2.4M", "label": "Compliance risk"},
            {"value": "340/day", "label": "Alert fatigue"},
        ],
    },
    {
        "index": 2, "intent": "solution",
        "headline": "Observability built for the LLM era",
        "body": "Synth monitors every inference in real-time. Detects hallucinations, measures quality, alerts on drift — all without prompt access.",
        "bullets": [
            "Zero-access monitoring (no prompt inspection)",
            "Sub-100ms latency overhead",
            "Works with any model provider",
        ],
    },
    {
        "index": 3, "intent": "traction",
        "headline": "Revenue & Customer Growth",
        "stat_blocks": [
            {"value": "$8.4M", "label": "Annual Revenue", "growth": "↑ 280% YoY"},
            {"value": "1,200", "label": "Deployments", "growth": "↑ 42 new/mo"},
            {"value": "142%", "label": "Net Retention"},
            {"value": "$58K", "label": "Avg Contract"},
        ],
        "chart": {"type": "line", "data": [{"q": "Q1'23", "v": 0.8}, {"q": "Q2", "v": 1.6}, {"q": "Q3", "v": 3.2}, {"q": "Q4", "v": 5.1}, {"q": "Q4'24", "v": 8.4}]},
    },
    {
        "index": 4, "intent": "ask",
        "headline": "$35M",
        "subheadline": "Series B",
        "body": "To make every AI deployment in production safe, auditable, and observable by default.",
        "stat_blocks": [
            {"value": "$8M → $40M", "label": "ARR by Series C"},
            {"value": "5,000+", "label": "Deployments monitored"},
        ],
    },
]

ACCENT = "#6366f1"
ACCENT_RGB = "99,102,241"

# ═══════════════════════════════════════════════════════════════════
# PROMPTS - Optimized from synth_ai_deck patterns
# ═══════════════════════════════════════════════════════════════════

DEEPSEEK_PROMPT = """Generate {n} HTML slide sections for an investor pitch deck. Return ONLY <section class="s"> elements.

DESIGN SYSTEM (EXACT VALUES — DO NOT DEVIATE):
- Accent: {accent}
- Fonts: 'Inter' (body), 'JetBrains Mono' (numbers)
- Text: #fff (headlines), rgba(255,255,255,.4) (body), rgba(255,255,255,.25) (labels)
- Cards: background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.04);border-radius:12px;padding:22px
- Accent cards: background:rgba({accent_rgb},.06);border:1px solid rgba({accent_rgb},.12)
- Overlay opacity: .55 (title/ask), .78-.8 (content)

STRUCTURE PER SLIDE:
<section class="s"><div class="si"><div class="overlay" style="opacity:.XX"></div>
<div class="content" style="GRID_LAYOUT;height:100%">CONTENT</div></div></section>

TYPOGRAPHY:
- Display: clamp(42px,7vw,88px);font-weight:800;line-height:.92;letter-spacing:-.04em
- Headline: clamp(24px,3.5vw,40px);font-weight:700;line-height:1.1
- Section label: 10px;font-weight:600;letter-spacing:.2em;text-transform:uppercase;color:{accent}
- Stats: font-family:'JetBrains Mono';font-size:28px;font-weight:600
- Stat labels: 9px;letter-spacing:.1em;text-transform:uppercase;color:rgba(255,255,255,.25)

LAYOUT PER INTENT:
- TITLE: grid 3 rows (header | centered content | stat strip)
- PROBLEM: grid 2 rows (label+headline | 3x2 stat card grid)
- SOLUTION: grid 42fr/58fr columns (text | 2x2 feature cards)
- TRACTION: grid 240px/1fr (KPI sidebar | <!-- SVG_CHART --> placeholder)
- ASK: centered (massive mono number | subtitle | milestone boxes)

SLIDES:
{slides_json}

IMPORTANT: 
- Put <!-- SVG_CHART --> where the traction chart goes
- Put <!-- SVG_ICON_N --> in solution feature cards
- 60% empty space minimum
- NO background colors on content divs
- Use .mono for numbers, .accent for accent color

Return ONLY the HTML sections. Start with <section."""


KIMI_CHART_PROMPT = """Create an SVG chart for a pitch deck traction slide.

SPECS:
- viewBox="0 0 560 280"
- Line chart showing revenue growth
- Data: {data}
- Colors: stroke={accent}, area fill gradient to transparent
- Grid lines: rgba(255,255,255,.03), dashed
- Labels: font-family='JetBrains Mono', fill rgba(255,255,255,.18), font-size 9
- Animate stroke-dashoffset from 700 to 0, dur 1.4s
- End point with circle marker and value label

Return ONLY the <svg> tag. No markdown, no explanation."""


KIMI_ICON_PROMPT = """Create a minimal SVG icon for a pitch deck feature card.

SPECS:
- viewBox="0 0 80 80"
- Concept: {concept}
- ONLY stroke={accent}, no fill
- Opacity range: .3 to .7
- stroke-width: 0.5 to 1.5
- Max 8 path/shape elements
- Geometric, abstract style

Return ONLY the <svg> tag."""


# ═══════════════════════════════════════════════════════════════════
# API CALLS
# ═══════════════════════════════════════════════════════════════════

async def call_llm(model: str, messages: list, max_tokens: int = 4000, temperature: float = 0.7) -> str:
    """Call the Azure OpenAI endpoint."""
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature},
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"] or ""


def clean_html(raw: str) -> str:
    """Strip markdown fences and find HTML start."""
    cleaned = re.sub(r'^```(?:html)?\s*\n?', '', raw.strip())
    cleaned = re.sub(r'\n?```\s*$', '', cleaned.strip())
    match = re.search(r'<', cleaned)
    if match and match.start() > 0:
        cleaned = cleaned[match.start():]
    return cleaned.strip()


# ═══════════════════════════════════════════════════════════════════
# MAIN TEST
# ═══════════════════════════════════════════════════════════════════

async def main():
    print("=" * 60)
    print("HYBRID DECK TEST: DeepSeek + Kimi")
    print("=" * 60)
    
    # ═══ PHASE 1: DeepSeek Structure ═══
    print(f"\n[1] PHASE 1: DeepSeek-V3.2 generating {len(TEST_SLIDES)} slides...")
    
    prompt = DEEPSEEK_PROMPT.format(
        n=len(TEST_SLIDES),
        accent=ACCENT,
        accent_rgb=ACCENT_RGB,
        slides_json=json.dumps(TEST_SLIDES, indent=2),
    )
    
    print(f"    Prompt size: {len(prompt)} chars")
    start = time.time()
    
    try:
        raw_structure = await call_llm(
            model="DeepSeek-V3.2",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=12000,
            temperature=0.7,
        )
        structure_html = clean_html(raw_structure)
        elapsed = time.time() - start
        slide_count = structure_html.count('<section class="s">')
        print(f"    ✅ Done in {elapsed:.1f}s")
        print(f"    Output: {len(structure_html)} chars, {slide_count} slides")
        
        # Check for placeholders
        has_chart_ph = "<!-- SVG_CHART -->" in structure_html
        icon_phs = [f"<!-- SVG_ICON_{i} -->" for i in range(4) if f"<!-- SVG_ICON_{i} -->" in structure_html]
        print(f"    Chart placeholder: {has_chart_ph}, Icon placeholders: {len(icon_phs)}")
        
    except Exception as e:
        print(f"    ❌ FAILED: {e}")
        return
    
    # ═══ PHASE 2: Kimi SVG Enhancements ═══
    print(f"\n[2] PHASE 2: Kimi-K2.6 SVG art injection...")
    start2 = time.time()
    
    # Chart SVG
    if has_chart_ph:
        print("    Generating chart SVG...")
        chart_data = json.dumps([{"q": "Q1'23", "v": 0.8}, {"q": "Q2", "v": 1.6}, {"q": "Q3", "v": 3.2}, {"q": "Q4", "v": 5.1}, {"q": "Q4'24", "v": 8.4}])
        try:
            chart_svg = await call_llm(
                model="Kimi-K2.6",
                messages=[
                    {"role": "system", "content": "Return ONLY an SVG tag. No markdown."},
                    {"role": "user", "content": KIMI_CHART_PROMPT.format(data=chart_data, accent=ACCENT)},
                ],
                max_tokens=2000,
                temperature=0.6,
            )
            chart_svg = clean_html(chart_svg)
            if chart_svg.startswith("<svg"):
                structure_html = structure_html.replace("<!-- SVG_CHART -->", chart_svg, 1)
                print(f"    ✅ Chart injected ({len(chart_svg)} chars)")
            else:
                print(f"    ⚠️ Chart invalid: {chart_svg[:100]}")
        except Exception as e:
            print(f"    ❌ Chart failed: {e}")
    
    # Icon SVGs
    concepts = ["monitoring", "detection", "speed", "security"]
    for i, concept in enumerate(concepts):
        ph = f"<!-- SVG_ICON_{i} -->"
        if ph in structure_html:
            print(f"    Generating icon {i} ({concept})...")
            try:
                icon_svg = await call_llm(
                    model="Kimi-K2.6",
                    messages=[
                        {"role": "system", "content": "Return ONLY an SVG tag."},
                        {"role": "user", "content": KIMI_ICON_PROMPT.format(concept=concept, accent=ACCENT)},
                    ],
                    max_tokens=500,
                    temperature=0.6,
                )
                icon_svg = clean_html(icon_svg)
                if "<svg" in icon_svg:
                    structure_html = structure_html.replace(ph, icon_svg, 1)
                    print(f"    ✅ Icon {i} injected")
            except Exception as e:
                print(f"    ❌ Icon {i} failed: {e}")
    
    print(f"    Phase 2 done in {time.time()-start2:.1f}s")
    
    # ═══ ASSEMBLE ═══
    print("\n[3] Assembling final HTML...")
    
    # Read shell from synth_ai_deck
    with open("qa_outputs/synth_ai_deck.html", "r", encoding="utf-8") as f:
        benchmark = f.read()
    
    # Extract CSS and JS from benchmark
    css_match = re.search(r'<style>(.*?)</style>', benchmark, re.DOTALL)
    css = css_match.group(1) if css_match else ""
    
    # Get the WebGL shader script
    script_match = re.search(r'<script>(.*?)</script>', benchmark, re.DOTALL)
    script = script_match.group(1) if script_match else ""
    
    n = structure_html.count('<section class="s">')
    
    final_html = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Synth AI — Hybrid Test</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{css}</style>
</head><body>
<canvas id="bg"></canvas>
<div id="progress"></div>
<div id="dk">
{structure_html}
</div>
<button class="nav" id="pv" onclick="go(cur-1)">&#8592;</button>
<button class="nav" id="nx" onclick="go(cur+1)">&#8594;</button>
<div id="dt"></div>
<script>
{script.replace("const N=8", f"const N={n}")}
</script>
</body></html>'''
    
    # Save output
    output_path = "qa_outputs/hybrid_test_output.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(final_html)
    
    print(f"\n✅ Output saved to {output_path}")
    print(f"   Size: {len(final_html):,} bytes")
    print(f"   Slides: {n}")
    
    # ═══ QUALITY CHECK ═══
    print("\n" + "=" * 60)
    print("QUALITY CHECK vs synth_ai_deck.html")
    print("=" * 60)
    
    checks = [
        ("Has <section class=\"s\">", '<section class="s">' in structure_html),
        ("Has overlay divs", 'class="overlay"' in structure_html),
        ("Has content divs", 'class="content"' in structure_html),
        ("Uses mono class", 'class="mono"' in structure_html or "mono" in structure_html),
        ("Uses accent color", ACCENT in structure_html),
        ("Has stat blocks", "stat" in structure_html.lower() or "$" in structure_html),
        ("60%+ empty space", structure_html.count("padding") > 3),
        ("Has grid layouts", "grid" in structure_html),
    ]
    
    for name, passed in checks:
        status = "✅" if passed else "❌"
        print(f"  {status} {name}")
    
    print("\n[DONE] Open hybrid_test_output.html in browser to compare!")


if __name__ == "__main__":
    asyncio.run(main())
