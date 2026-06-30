"""
Kimi-K2.6 Diagnostic Test
========================
Tests whether the model is choking on prompt size or just being lazy.

We'll run 3 tests:
1. MINIMAL prompt (~400 chars) - baseline
2. MEDIUM prompt (~2000 chars) - compact emotional brief
3. FULL prompt (~7500 chars) - current production prompt

If 1 works but 3 doesn't = prompt size issue
If all work = model was being lazy / temperature issue
If none work = API/config issue
"""

import asyncio
import json
import time
import httpx

# Kimi-K2.6 endpoint (from llm_designer.py)
BASE_URL = "https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1"
API_KEY = "REDACTED_AZURE_KEY"

MODEL = "Kimi-K2.6"

# Test slide data
SLIDE_DATA = {
    "intent": "traction",
    "headline": "From 0 to $4.1M ARR in 11 Months",
    "subheadline": "Without a single outbound hire",
    "stat_blocks": [
        {"value": "$4.1M", "label": "ARR"},
        {"value": "147%", "label": "NRR"},
        {"value": "4mo", "label": "Payback"},
    ],
}

# ═══════════════════════════════════════════════════════════════════
# TEST 1: MINIMAL PROMPT (~400 chars)
# ═══════════════════════════════════════════════════════════════════

MINIMAL_SYSTEM = """You produce HTML for presentation slides. Return ONLY HTML with inline styles. First char '<'."""

MINIMAL_USER = f"""Create a traction slide with these stats:
- Headline: {SLIDE_DATA['headline']}
- Stats: $4.1M ARR, 147% NRR, 4mo Payback

Use dark background (#0a0a0f), white text, orange accent (#F97316).
Make stats large and prominent. 60% empty space."""


# ═══════════════════════════════════════════════════════════════════
# TEST 2: MEDIUM PROMPT (~2000 chars) - Compact emotional brief
# ═══════════════════════════════════════════════════════════════════

MEDIUM_SYSTEM = """You produce inner HTML for one presentation slide. Parent has dark animated WebGL background + Inter/JetBrains Mono fonts loaded.

RULES:
1. Return ONLY HTML with inline styles. No markdown. First char '<'.
2. Colors: #fff (headlines), rgba(255,255,255,.4) (body), accent from tokens.
3. Cards: background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.04);border-radius:12px
4. Fonts: 'Inter',sans-serif. Mono for numbers.
5. NO background on root div. NO <style> tags. NO class attributes.
6. Root div: display:grid;height:100%. 60% empty space.
7. Stats: mono font, large size, weight 600.
8. Add data-d="N" for stagger animation.
9. Use ONLY text from slide data. NEVER invent."""

MEDIUM_USER = f"""SLIDE DATA:
{json.dumps(SLIDE_DATA, indent=2)}

DESIGN TOKENS:
accent: #F97316
background: #0a0a0f
text_primary: #ffffff
text_muted: rgba(255,255,255,.4)
font_mono: 'JetBrains Mono', monospace

EMOTION: unstoppable_momentum | energy=kinetic | intensity=0.9
COMPOSITION: asymmetric_anchor (content bottom-left, breathing room above)
TYPOGRAPHY: mono_data (numbers in monospace at large scale)
ACCENT: On the $4.1M ARR stat only

Return ONLY the HTML."""


# ═══════════════════════════════════════════════════════════════════
# TEST 3: FULL PROMPT (~7500 chars) - Current production
# ═══════════════════════════════════════════════════════════════════

FULL_SYSTEM = """You produce inner HTML for one presentation slide. Parent has dark animated WebGL background + Inter/JetBrains Mono fonts loaded.

RULES:
1. Return ONLY HTML with inline styles. No markdown, no explanation. First char '<'.
2. Colors ONLY: #fff (headlines), rgba(255,255,255,.4) (body), rgba(255,255,255,.25) (labels), accent from DESIGN TOKENS (section labels + ONE highlight per slide).
3. Cards: background:rgba(255,255,255,.02);border:1px solid rgba(255,255,255,.04);border-radius:12px;padding:22px
4. Accent card (max 1): background:rgba(ACCENT,.06);border:1px solid rgba(ACCENT,.12);border-radius:10px;padding:18px
5. Fonts: 'Inter',sans-serif (all text). Mono font from tokens (numbers/stats). NO serif.
6. NO background on root div. NO gradients. NO <style> tags. NO class attributes.
7. Root div: display:grid;height:100%. 60% empty space.
8. Headlines: clamp(24px,3.5vw,40px) weight 700. Display: clamp(42px,7vw,88px) weight 800 line-height:.92.
9. Stats: mono font, 28px, weight 600. Stat labels: 9px uppercase tracking .1em rgba(255,255,255,.25).
10. Section labels: 10px weight 600 tracking .2em uppercase color:ACCENT.
11. SVG charts: viewBox="0 0 560 280", animated stroke-dashoffset, accent gradient fills.
12. SVG illustrations in cards: viewBox="0 0 80 80", position:absolute;bottom:8px;right:8px;width:48px;opacity:.3, accent strokes only.
13. Add data-d="N" for stagger (0,80,160,240,320).
14. Danger:#ef4444 Warning:#f59e0b Success:#34d399 — ONLY on relevant numbers.
15. Use ONLY text from slide data. NEVER invent content."""

FULL_USER = f"""Design a presentation slide with these specifications:

SLIDE DATA:
{json.dumps(SLIDE_DATA, indent=2)}

DESIGN TOKENS:
{{
  "colors": {{
    "primary": "#F97316",
    "secondary": "#EA580C",
    "background": "#0a0a0f",
    "surface": "#1c1917",
    "text_primary": "#fff",
    "text_secondary": "rgba(255,255,255,.4)",
    "text_muted": "rgba(255,255,255,.2)",
    "border": "rgba(255,255,255,.06)"
  }},
  "typography": {{
    "font_serif": "'Instrument Serif', 'Georgia', serif",
    "font_sans": "'Inter', system-ui, sans-serif",
    "font_mono": "'JetBrains Mono', monospace"
  }},
  "creative_direction": {{
    "accent_usage": "Use accent color ONCE per slide, sparingly.",
    "empty_space": "60-70% of slide should be EMPTY."
  }},
  "mode": "dark"
}}

PREVIOUS SLIDES (you MUST use a different layout structure):
- Slide 1: title | Layout: hero-statement | Mode: gradient
- Slide 2: problem | Layout: asymmetric-split | Mode: dark

You MUST choose a fundamentally different layout structure than the ones listed above.

CREATIVE BRIEF:
- Intent: traction — this determines the slide's PURPOSE and visual treatment
- Mode: dark — the slide background is dark (#0A0A0F or similar). Use light text colors.
- Position: Slide 3 of 12
- EVERY piece of text must come from the SLIDE DATA above — do not invent words

DESIGN DIRECTION FOR THIS INTENT:
TRACTION SLIDE. Prove momentum without looking like a dashboard.
Best: 3-4 massive numbers in a horizontal strip separated by thin vertical lines.
All numbers same color (monochrome). Labels below in tiny uppercase.
If showing growth: a single elegant SVG curve (not bar chart) — one smooth line rising.
Or: Just the growth percentage at 160px with 'year over year' in small type.
This slide should feel like quiet confidence, not screaming metrics.

═══ EMOTIONAL DESIGN BRIEF ═══
CREATIVE DIRECTION: This is a rocket. Don't decorate — get out of the way and let the numbers scream.
FEELING: unstoppable_momentum | energy=kinetic | temperature=hot | weight=heavy

COLOR PALETTE (use these exact values):
  base: #0c0a09
  surface: #1c1917
  text: #ffffff
  text_muted: rgba(255,255,255,.45)
  accent: #F97316
  glow: #F9731618
  gradient: linear-gradient(160deg, #0c0a09 0%, #1c1917 100%)

COMPOSITION: Asymmetric Anchor
  Content anchored to bottom-left with massive breathing room above
  CSS: .anchor-bl {{ position: absolute; bottom: 8vh; left: 6vw; max-width: 55vw; }}

TYPOGRAPHY: Monospace Data
  Numbers in monospace feel precise, technical, trustworthy
  CSS: .mono-metric {{
    font-family: 'JetBrains Mono', 'SF Mono', monospace;
    font-size: clamp(60px, 10vw, 180px);
    font-weight: 700;
    letter-spacing: -.05em;
    line-height: 1;
    font-variant-numeric: tabular-nums;
  }}

CSS TECHNIQUES TO USE (implement these):
  ● Number Glow Pulse: The hero metric gets a soft pulsing glow behind it
    CSS:
      .metric-glow {{ position: relative; display: inline-block; }}
      .metric-glow::before {{
        content: ''; position: absolute;
        inset: -20px -40px; border-radius: 50%;
        background: radial-gradient(ellipse, #F9731620, transparent 70%);
        animation: pulse-glow 3s ease-in-out infinite;
        z-index: -1;
      }}
      @keyframes pulse-glow {{ 50% {{ opacity: .5; transform: scale(1.1); }} }}

  ● Diagonal Slash: Bold diagonal color slash across the slide
    CSS:
      .slash-accent {{
        position: absolute; z-index: 0;
        width: 200%; height: 200%;
        top: -50%; left: -50%;
        background: #F97316;
        clip-path: polygon(65% 0%, 72% 0%, 35% 100%, 28% 100%);
        opacity: .06;
      }}

ACCENT PLACEMENT: On the largest/most impressive metric value only

FORBIDDEN (do NOT do these):
  ✕ Never use more than 2 font sizes on one slide
  ✕ Never put colored backgrounds behind numbers
  ✕ Never use cards with borders for metrics

IMPORTANT: The emotional brief above contains SPECIFIC CSS techniques and color values.
Use them. Don't default to generic layouts. The CSS recipes are there to be EXECUTED, not ignored.
Embed <style> tags with the CSS animations/keyframes INSIDE your HTML output when needed.

Return ONLY the HTML (with inline styles + embedded <style> for animations). No wrapper tags. No explanation. Start with a <div> or <style> tag."""


async def run_test(name: str, system: str, user: str, temperature: float = 0.8):
    """Run a single test against Kimi-K2.6 using raw httpx"""
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"System chars: {len(system)} | User chars: {len(user)} | Total: {len(system) + len(user)}")
    print(f"Est tokens: ~{(len(system) + len(user)) // 4}")
    print(f"{'='*60}")
    
    start = time.monotonic()
    
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": 3000,
    }
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{BASE_URL}/chat/completions",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
        
        elapsed = time.monotonic() - start
        content = data["choices"][0]["message"]["content"] or ""
        
        # Analyze response
        is_html = content.strip().startswith("<")
        has_div = "<div" in content.lower()
        has_stats = any(s["value"] in content for s in SLIDE_DATA["stat_blocks"])
        has_headline = SLIDE_DATA["headline"][:20] in content
        char_count = len(content)
        
        print(f"⏱️  Time: {elapsed:.2f}s")
        print(f"📝 Response length: {char_count} chars")
        print(f"✅ Starts with '<': {is_html}")
        print(f"✅ Has <div>: {has_div}")
        print(f"✅ Contains stats: {has_stats}")
        print(f"✅ Contains headline: {has_headline}")
        print(f"\n📄 First 500 chars of response:")
        print("-" * 40)
        print(content[:500])
        print("-" * 40)
        
        if is_html and has_div and char_count > 200:
            print("🎉 RESULT: SUCCESS - Valid HTML output")
            return True
        else:
            print("❌ RESULT: FAILED - Invalid or incomplete output")
            return False
            
    except Exception as e:
        elapsed = time.monotonic() - start
        print(f"⏱️  Time: {elapsed:.2f}s")
        print(f"💥 ERROR: {str(e)[:200]}")
        return False


async def main():
    print("=" * 60)
    print("KIMI-K2.6 DIAGNOSTIC TEST")
    print("=" * 60)
    print(f"Model: {MODEL}")
    print(f"Endpoint: {BASE_URL}")
    
    results = {}
    
    # Test 1: Minimal
    results["minimal"] = await run_test(
        "MINIMAL (~400 chars)", 
        MINIMAL_SYSTEM, 
        MINIMAL_USER,
        temperature=0.7
    )
    
    await asyncio.sleep(1)  # Rate limit buffer
    
    # Test 2: Medium
    results["medium"] = await run_test(
        "MEDIUM (~2000 chars) - Compact Brief", 
        MEDIUM_SYSTEM, 
        MEDIUM_USER,
        temperature=0.7
    )
    
    await asyncio.sleep(1)
    
    # Test 3: Full
    results["full"] = await run_test(
        "FULL (~7500 chars) - Production Prompt", 
        FULL_SYSTEM, 
        FULL_USER,
        temperature=0.8
    )
    
    # Summary
    print("\n" + "=" * 60)
    print("DIAGNOSTIC SUMMARY")
    print("=" * 60)
    
    for test, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {test.upper()}: {status}")
    
    print()
    
    if results["minimal"] and results["medium"] and not results["full"]:
        print("📊 DIAGNOSIS: PROMPT SIZE ISSUE")
        print("   The full prompt (~7500 chars) is too large for Kimi-K2.6")
        print("   Solution: Compress emotional_brief to <600 chars")
    elif results["minimal"] and not results["medium"]:
        print("📊 DIAGNOSIS: MEDIUM PROMPT THRESHOLD")
        print("   Kimi-K2.6 struggles above ~2000 chars")
        print("   Solution: Ultra-compact prompts only")
    elif all(results.values()):
        print("📊 DIAGNOSIS: MODEL WAS LAZY / TEMPERATURE ISSUE")
        print("   All prompts work! The previous failures were likely:")
        print("   - Temperature too high causing rambling")
        print("   - Bad luck with sampling")
        print("   - Network/timeout issues")
    elif not any(results.values()):
        print("📊 DIAGNOSIS: API/CONFIG ISSUE")
        print("   None of the prompts worked - check:")
        print("   - API key validity")
        print("   - Endpoint availability")
        print("   - Model deployment status")
    else:
        print("📊 DIAGNOSIS: MIXED RESULTS")
        print("   Investigate individual test failures above")


if __name__ == "__main__":
    asyncio.run(main())
