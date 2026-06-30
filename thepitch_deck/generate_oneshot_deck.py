"""Generate a deck in ONE LLM call — all slides at once for maximum cohesion."""
import asyncio
import sys
import time
import json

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
    _build_particles_js,
    _build_global_css,
)


ONE_SHOT_PROMPT = """You are producing the complete inner HTML for a {slide_count}-slide investor pitch deck. ALL slides go inside one response. Each slide is a <section class="s"> element.

THE SHELL HANDLES: WebGL background, navigation, fonts (Inter + JetBrains Mono loaded), slide transitions.
YOU PRODUCE: The content HTML for ALL slides wrapped in <section> tags.

SLIDE STRUCTURE (repeat for each slide):
<section class="s"><div class="si"><div class="overlay" style="opacity:.XX"></div>
<div class="content" style="[LAYOUT CSS];height:100%">
  [SLIDE CONTENT HERE]
</div>
</div></section>

DESIGN SYSTEM (MANDATORY FOR ALL SLIDES):
- Accent color: {accent}
- Mono font: 'JetBrains Mono',monospace
- Body font: 'Inter',sans-serif
- Overlay opacity: .55 for title/ask, .78-.8 for content slides
- Utility classes available: .mono, .accent, .muted, .sub
  .mono = font-family:'JetBrains Mono',monospace
  .accent = color:{accent}
  .muted = color:rgba(255,255,255,.3)
  .sub = color:rgba(255,255,255,.45)

COLOR RULES (ONLY these colors across ALL slides):
- Headlines: color:#fff
- Body/descriptions: color:rgba(255,255,255,.4)
- Labels/captions: color:rgba(255,255,255,.25)
- Section labels: color:{accent}
- Stat numbers: color:#fff (or #ef4444 for danger, #f59e0b for warning, {accent} for highlight)
- Card bg: background:rgba(255,255,255,.02); border:1px solid rgba(255,255,255,.04); border-radius:12px; padding:22px
- Accent card: background:rgba({accent_rgb},.06); border:1px solid rgba({accent_rgb},.12)
- Table borders: 1px solid rgba(255,255,255,.03-.04)

TYPOGRAPHY RULES (EXACT for ALL slides):
- Display: clamp(42px,7vw,88px); weight 800; line-height:.92; letter-spacing:-.04em
- Headline: clamp(24px,3.5vw,40px); weight 700; line-height:1.1
- Body: 13px; line-height:1.6
- Labels: 10px; weight 600; letter-spacing:.2em; uppercase
- Stats: 28px mono; weight 600
- Stat labels: 9px; letter-spacing:.1em; uppercase

SPATIAL RULES:
- 60-70% negative space per slide
- Card gap: 12px
- Section gap: 28px
- Golden ratio columns: 42fr / 58fr

SVG CHARTS: viewBox="0 0 560 280", animate stroke-dashoffset, use accent gradient fills.
SVG SPARKLINES: viewBox="0 0 90 20" inline with stats.
SVG ILLUSTRATIONS: viewBox="0 0 80 80" in feature cards, position:absolute;bottom:8px;right:8px;width:48px;opacity:.3

CRITICAL: Every slide MUST look like it belongs to the SAME deck. Same colors, same fonts, same spacing, same card treatment. Cohesion is everything.

HERE ARE THE {slide_count} SLIDES TO RENDER:

{slides_json}

Return ONLY the HTML sections. No explanation. No markdown. Start with <section class="s">.
"""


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
        purpose="pitch_deck",
        industry="climate",
        mode="premium",
    )
    design_tokens_dict = tokens.to_dict()
    print(f"    Accent: {design_tokens_dict.get('palette', {}).get('accent')}")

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
        project_id="oneshot-test",
        user_query=prompt, research=research,
        slide_count=8, narrative_arc="investor_pitch",
    )
    print(f"    Slides: {len(skeleton.slides)}")

    print("[4] Writing slides...")
    writer = ParallelWriter()
    slides = await writer.write_all(
        skeleton=skeleton, research=research,
        design_tokens=design_tokens_dict,
        mode="premium", purpose="pitch_deck",
    )
    print(f"    Written: {len(slides)}")

    # Prepare slide data for one-shot
    slide_dicts = []
    for s in slides:
        slide_dicts.append({
            "index": s.index,
            "intent": s.intent or "",
            "headline": s.headline or "",
            "subheadline": s.subheadline or "",
            "body": s.body or "",
            "bullets": list(s.bullets or []),
            "stat_blocks": list(s.stat_blocks or []),
            "chart": s.chart if isinstance(s.chart, dict) else None,
            "comparison": s.comparison if isinstance(s.comparison, dict) else None,
            "team_members": list(s.team_members or []),
        })

    # Get palette for accent
    palette = select_palette(
        company_name="TerraScope",
        headline=slides[0].headline if slides else "",
        description=prompt,
        industry="climate",
    )
    accent = palette.accent
    # Extract RGB values for rgba usage
    accent_hex = accent.lstrip("#")
    accent_rgb = f"{int(accent_hex[0:2],16)},{int(accent_hex[2:4],16)},{int(accent_hex[4:6],16)}"

    print(f"[5] ONE-SHOT render (all {len(slides)} slides in 1 call)...")
    print(f"    Accent: {accent}")
    start = time.time()

    client = AsyncOpenAI(
        base_url="https://info-m98rto5s-eastus2.services.ai.azure.com/openai/v1/",
        api_key="REDACTED_AZURE_KEY",
    )

    full_prompt = ONE_SHOT_PROMPT.format(
        slide_count=len(slides),
        accent=accent,
        accent_rgb=accent_rgb,
        slides_json=json.dumps(slide_dicts, indent=2, default=str),
    )

    response = await client.chat.completions.create(
        model="DeepSeek-V3.2",
        messages=[
            {"role": "user", "content": full_prompt},
        ],
        temperature=0.7,
        max_tokens=16000,
    )

    slides_html = response.choices[0].message.content
    elapsed = time.time() - start
    print(f"    Done in {elapsed:.1f}s ({len(slides_html)} chars)")

    # Clean markdown fences if present
    import re
    slides_html = re.sub(r'^```(?:html)?\s*\n?', '', slides_html.strip())
    slides_html = re.sub(r'\n?```\s*$', '', slides_html.strip())

    # Count slides
    n = slides_html.count('<section class="s">')
    print(f"    Slides produced: {n}")

    # Build full document
    shader_colors = f"{palette.shader_c0},{palette.shader_c1},{palette.shader_c2},{palette.shader_c3}"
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
{slides_html}
</div>
<button class="nav" id="pv" onclick="go(cur-1)">&#8592;</button>
<button class="nav" id="nx" onclick="go(cur+1)">&#8594;</button>
<div id="dt"></div>
<script>
{_build_webgl_shader_js()}
{_build_navigation_js(n)}
</script>
</body></html>'''

    with open("oneshot_deck_output.html", "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"\n[DONE] Open: oneshot_deck_output.html ({len(full_html):,} bytes)")


if __name__ == "__main__":
    asyncio.run(main())
