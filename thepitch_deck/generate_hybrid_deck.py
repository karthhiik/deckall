"""Hybrid deck generation: DeepSeek (structure) + Kimi (SVG art)."""
import asyncio
import sys
import time
import json
import re

sys.path.insert(0, ".")

from openai import AsyncOpenAI
from app.services.v4.design_resolver import resolve_design_tokens
from app.services.v4.skeleton_planner import SkeletonPlanner
from app.services.v4.parallel_writer import ParallelWriter
from app.services.v4.research_collector import ResearchCollector
from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine.premium_renderer import (
    _build_webgl_shader_js,
    _build_navigation_js,
)

# Two clients — one for each model
deepseek_client = AsyncOpenAI(
    base_url="https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1/",
    api_key="REDACTED_AZURE_KEY",
)

kimi_client = AsyncOpenAI(
    base_url="https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1",
    api_key="REDACTED_AZURE_KEY",
)


DEEPSEEK_STRUCTURE_PROMPT = """You produce the complete HTML for a {n}-slide investor pitch deck. Return ALL slides as <section class="s"> elements. The shell provides: dark WebGL background, Inter + JetBrains Mono fonts, navigation, transitions.

DESIGN SYSTEM (MANDATORY — every slide must follow):
- Accent: {accent}
- Mono: 'JetBrains Mono',monospace
- Body: 'Inter',sans-serif
- Overlay: .55 for title/ask, .78-.8 for content slides
- Classes: .mono .accent .muted .sub (defined in shell CSS)

SLIDE STRUCTURE:
<section class="s"><div class="si"><div class="overlay" style="opacity:.[55-80]"></div>
<div class="content" style="[GRID LAYOUT];height:100%">
[CONTENT]
</div></div></section>

COLORS (ONLY these):
- Headlines: #fff
- Body: rgba(255,255,255,.4)
- Labels: rgba(255,255,255,.25)
- Section labels: {accent}
- Card bg: rgba(255,255,255,.02); border: 1px solid rgba(255,255,255,.04); border-radius:12px; padding:22px
- Accent card: rgba({accent_rgb},.06); border:1px solid rgba({accent_rgb},.12)
- Table borders: rgba(255,255,255,.03-.04)
- Danger: #ef4444, Warning: #f59e0b, Success: #34d399

TYPOGRAPHY (exact):
- Display: clamp(42px,7vw,88px); weight 800; line-height:.92; letter-spacing:-.04em
- Headline: clamp(24px,3.5vw,40px); weight 700; line-height:1.1
- Body: 13px; line-height:1.6
- Labels: 10px; weight 600; letter-spacing:.2em; uppercase
- Stats: 28px mono; weight 600
- Stat labels: 9px; letter-spacing:.1em; uppercase

LAYOUT PER INTENT:
- TITLE: grid 3 rows (brand bar | centered display headline + accent span + body | stat strip)
- PROBLEM: grid 2 rows (label+headline | 3x2 stat card grid with colored mono numbers)
- SOLUTION: grid 42fr/58fr (label+headline+body+bullets | 2x2 feature cards)
- TRACTION: grid 240px/1fr (KPI sidebar with sparklines | SVG chart placeholder marked <!-- SVG_CHART -->)
- COMPETITION: column (label+headline | HTML table, accent your column)
- TEAM: grid 2 rows (headline | 2x2 person cards: name+role, title, credentials)
- BUSINESS MODEL: grid 1fr/1fr (pricing list with separators | metric cards)
- ASK: centered (massive mono number clamp(56px,10vw,120px) + subtitle + milestone boxes)

IMPORTANT:
- For traction/chart slides: put <!-- SVG_CHART --> where the chart should go (Phase 2 fills it)
- For feature cards: put <!-- SVG_ICON_N --> (N=0,1,2,3) where small illustrations go
- 60% empty space per slide
- NO serif fonts. NO background on content divs.

SLIDES DATA:
{slides_json}

Return HTML sections only. No markdown. Start with <section."""


KIMI_SVG_CHART_PROMPT = """Create an SVG chart. viewBox="0 0 560 280". Colors: primary={accent}, secondary=#a855f7, grid=rgba(255,255,255,.03), labels=rgba(255,255,255,.18), font='JetBrains Mono'. Data: {data}. Animate stroke-dashoffset from 700 to 0 dur 1.4s. Include gradient area fill. Y-axis labels left, X-axis bottom. Return ONLY the <svg> tag."""

KIMI_SVG_ICON_PROMPT = """Create a minimal geometric SVG illustration. viewBox="0 0 80 80". Use ONLY stroke="{accent}" with opacity .3-.7, stroke-width 0.5-1.5. Abstract shape representing "{concept}". Return ONLY the <svg> tag. Max 8 elements."""

KIMI_SVG_SPARKLINE_PROMPT = """Create a sparkline SVG. viewBox="0 0 90 20". Single smooth bezier path showing growth from left to right. stroke="{accent}" stroke-width="1.5" fill gradient below path. Return ONLY the <svg> tag."""


async def main():
    prompt = (
        "Series A pitch deck for TerraScope - a satellite-powered carbon credit "
        "verification platform. We use AI + satellite imagery to measure carbon "
        "sequestration in real-time, replacing manual audits that take 6 months. "
        "$4.2M ARR, 340% YoY growth, monitoring 12M hectares across 3 continents. "
        "Backed by Lowercarbon Capital and Breakthrough Energy. Raising $22M to "
        "expand into ocean carbon and biodiversity credits. Team includes "
        "ex-NASA earth scientists, ex-Stripe climate engineers, and ex-McKinsey partners."
    )

    print("[1] Design tokens...")
    tokens = resolve_design_tokens(
        design_profile={"visual_direction": "earth_organic"},
        purpose="pitch_deck", industry="climate", mode="premium",
    )
    design_tokens_dict = tokens.to_dict()

    print("[2] Research...")
    collector = ResearchCollector()
    research = await collector.collect(
        query=prompt, industry="climate", company_name="TerraScope",
        mode="premium", purpose="pitch_deck",
    )
    print(f"    Citations: {len(research.citations)}")

    print("[3] Skeleton...")
    planner = SkeletonPlanner()
    skeleton = await planner.plan(
        project_id="hybrid-test", user_query=prompt, research=research,
        slide_count=8, narrative_arc="investor_pitch",
    )
    print(f"    Slides: {len(skeleton.slides)}")

    print("[4] Writing slides...")
    writer = ParallelWriter()
    slides = await writer.write_all(
        skeleton=skeleton, research=research,
        design_tokens=design_tokens_dict, mode="premium", purpose="pitch_deck",
    )
    print(f"    Written: {len(slides)}")

    # Get palette
    palette = select_palette(
        company_name="TerraScope",
        headline=slides[0].headline if slides else "",
        description=prompt, industry="climate",
    )
    accent = palette.accent
    accent_hex = accent.lstrip("#")
    accent_rgb = f"{int(accent_hex[0:2],16)},{int(accent_hex[2:4],16)},{int(accent_hex[4:6],16)}"

    # Prepare slide data
    slide_dicts = []
    for s in slides:
        slide_dicts.append({
            "index": s.index, "intent": s.intent or "",
            "headline": s.headline or "", "subheadline": s.subheadline or "",
            "body": s.body or "", "bullets": list(s.bullets or [])[:5],
            "stat_blocks": list(s.stat_blocks or [])[:6],
            "chart": s.chart if isinstance(s.chart, dict) else None,
            "comparison": s.comparison if isinstance(s.comparison, dict) else None,
            "team_members": list(s.team_members or [])[:4],
        })

    # ═══ PHASE 1: DeepSeek generates full structure ═══
    print(f"[5] PHASE 1: DeepSeek structure (all {len(slides)} slides)...")
    start = time.time()

    structure_prompt = DEEPSEEK_STRUCTURE_PROMPT.format(
        n=len(slides), accent=accent, accent_rgb=accent_rgb,
        slides_json=json.dumps(slide_dicts, indent=1, default=str),
    )

    resp = await deepseek_client.chat.completions.create(
        model="DeepSeek-V3.2",
        messages=[{"role": "user", "content": structure_prompt}],
        temperature=0.7, max_tokens=16000,
    )
    base_html = resp.choices[0].message.content or ""
    base_html = re.sub(r'^```(?:html)?\s*\n?', '', base_html.strip())
    base_html = re.sub(r'\n?```\s*$', '', base_html.strip())
    print(f"    Done in {time.time()-start:.1f}s ({len(base_html)} chars, {base_html.count('<section')} slides)")

    # ═══ PHASE 2: Kimi enhances with SVG art ═══
    print("[6] PHASE 2: Kimi SVG enhancements...")
    start2 = time.time()

    # Find chart placeholders and replace with Kimi-generated SVGs
    chart_slide = next((s for s in slide_dicts if s.get("chart") or s.get("intent") in ("traction", "market", "financials")), None)
    if chart_slide and "<!-- SVG_CHART -->" in base_html:
        chart_data = json.dumps(chart_slide.get("stat_blocks") or [{"label":"Q1","value":1},{"label":"Q2","value":2.5},{"label":"Q3","value":4.2}])
        try:
            svg_resp = await kimi_client.chat.completions.create(
                model="Kimi-K2.6",
                messages=[
                    {"role": "system", "content": "Return ONLY an SVG tag. No explanation."},
                    {"role": "user", "content": KIMI_SVG_CHART_PROMPT.format(accent=accent, data=chart_data)}
                ],
                max_tokens=2000, temperature=0.7,
            )
            svg_chart = (svg_resp.choices[0].message.content or "").strip()
            if svg_chart and svg_chart.startswith("<svg"):
                base_html = base_html.replace("<!-- SVG_CHART -->", svg_chart, 1)
                print("    Chart SVG injected")
        except Exception as e:
            print(f"    Chart SVG failed: {e}")

    # Generate sparklines for KPI sections
    sparkline_svg = ""
    try:
        sp_resp = await kimi_client.chat.completions.create(
            model="Kimi-K2.6",
            messages=[
                {"role": "system", "content": "Return ONLY an SVG tag."},
                {"role": "user", "content": KIMI_SVG_SPARKLINE_PROMPT.format(accent=accent)}
            ],
            max_tokens=500, temperature=0.7,
        )
        sparkline_svg = (sp_resp.choices[0].message.content or "").strip()
        if sparkline_svg and "<svg" in sparkline_svg:
            print("    Sparkline SVG generated")
    except Exception:
        pass

    # Generate icon SVGs for feature cards
    concepts = ["satellite", "verification", "measurement", "compliance"]
    for i, concept in enumerate(concepts):
        placeholder = f"<!-- SVG_ICON_{i} -->"
        if placeholder in base_html:
            try:
                icon_resp = await kimi_client.chat.completions.create(
                    model="Kimi-K2.6",
                    messages=[
                        {"role": "system", "content": "Return ONLY an SVG tag. Max 8 elements."},
                        {"role": "user", "content": KIMI_SVG_ICON_PROMPT.format(accent=accent, concept=concept)}
                    ],
                    max_tokens=500, temperature=0.7,
                )
                icon_svg = (icon_resp.choices[0].message.content or "").strip()
                if icon_svg and "<svg" in icon_svg:
                    base_html = base_html.replace(placeholder, icon_svg, 1)
                    print(f"    Icon {i} ({concept}) injected")
            except Exception:
                pass

    print(f"    Phase 2 done in {time.time()-start2:.1f}s")

    # ═══ ASSEMBLE FINAL DOCUMENT ═══
    n = base_html.count('<section class="s">')
    print(f"[7] Assembling ({n} slides)...")

    full_html = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TerraScope - Series A</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{height:100%;overflow:hidden;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}}
body{{font-family:'Inter',sans-serif;background:#08090e}}
canvas#bg{{position:fixed;inset:0;width:100%;height:100%;z-index:0}}
#dk{{position:relative;width:100vw;height:100vh;overflow:hidden;z-index:1;perspective:1000px}}
.s{{position:absolute;inset:0;opacity:0;pointer-events:none;transform:scale(.97);transition:opacity .5s cubic-bezier(.16,1,.3,1),transform .5s cubic-bezier(.16,1,.3,1)}}
.s.on{{opacity:1;pointer-events:all;transform:none}}
.s.out{{opacity:0;transform:translateX(-4%) scale(.98);transition:all .4s ease-in}}
.si{{position:absolute;inset:0;display:flex}}
.overlay{{position:absolute;inset:0;background:#08090e;pointer-events:none}}
.content{{position:relative;z-index:1;width:100%;height:100%;padding:clamp(32px,4vw,56px);overflow:hidden}}
#progress{{position:fixed;top:0;left:0;height:2px;background:linear-gradient(90deg,{accent},#a855f7);z-index:999;transition:width .4s cubic-bezier(.16,1,.3,1)}}
.nav{{position:fixed;top:50%;transform:translateY(-50%);z-index:999;width:32px;height:32px;border-radius:50%;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.05);color:rgba(255,255,255,.3);cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:11px;transition:all .2s}}
.nav:hover{{background:rgba(255,255,255,.06);color:rgba(255,255,255,.6)}}
#pv{{left:12px}}#nx{{right:12px}}
#dt{{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);display:flex;gap:4px;z-index:999}}
.dd{{width:5px;height:5px;border-radius:50%;background:rgba(255,255,255,.08);cursor:pointer;border:none;transition:all .3s}}
.dd.on{{background:{accent};width:16px;border-radius:3px}}
.mono{{font-family:'JetBrains Mono',monospace}}
.accent{{color:{accent}}}
.muted{{color:rgba(255,255,255,.3)}}
.sub{{color:rgba(255,255,255,.45)}}
</style>
</head><body>
<canvas id="bg"></canvas>
<div id="progress"></div>
<div id="dk">
{base_html}
</div>
<button class="nav" id="pv" onclick="go(cur-1)">&#8592;</button>
<button class="nav" id="nx" onclick="go(cur+1)">&#8594;</button>
<div id="dt"></div>
<script>
{_build_webgl_shader_js()}
{_build_navigation_js(n)}
</script>
</body></html>'''

    with open("hybrid_deck_output.html", "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"\n[DONE] hybrid_deck_output.html ({len(full_html):,} bytes)")


if __name__ == "__main__":
    asyncio.run(main())
