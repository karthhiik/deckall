#!/usr/bin/env python
"""
FULL RENDER TEST — Generates a complete HTML deck with actual content
Run: py -3.12 test_full_render.py
"""

import sys
import os
import time
import html

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.v4.rendering_engine.unified_deck_generator_v2 import (
    UnifiedDeckGeneratorV2,
)

# ═══════════════════════════════════════════════════════════════════
# PREMIUM HEALTHCARE DECK DATA — MEDSYNC AI
# ═══════════════════════════════════════════════════════════════════

SLIDES = [
    {
        "intent": "title",
        "headline": "MedSync AI",
        "subheadline": "Intelligent Patient Care Coordination Platform",
    },
    {
        "intent": "problem",
        "headline": "Healthcare is Fragmented",
        "bullets": [
            "43% of patient records contain errors due to manual data entry",
            "Physicians spend 2+ hours daily on administrative tasks",
            "Care coordination failures cost $25B annually",
        ],
    },
    {
        "intent": "solution",
        "headline": "AI-Powered Care Coordination",
        "body": "MedSync AI automates patient flow, reduces errors, and connects providers in real-time.",
    },
    {
        "intent": "how_it_works",
        "headline": "How It Works",
        "bullets": [
            "AI analyzes patient records and flags care gaps",
            "Automatic scheduling and referral routing",
            "Real-time alerts to entire care team",
            "Predictive insights for proactive care",
        ],
    },
    {
        "intent": "market",
        "headline": "Healthcare IT Market",
        "stat_blocks": [
            {"value": "$510B", "label": "TAM by 2026"},
            {"value": "15%", "label": "CAGR"},
        ],
    },
    {
        "intent": "traction",
        "headline": "Traction & Metrics",
        "stat_blocks": [
            {"value": "$4.2M", "label": "ARR"},
            {"value": "312%", "label": "YoY Growth"},
            {"value": "127", "label": "Enterprise Clients"},
            {"value": "94%", "label": "Retention Rate"},
        ],
    },
    {
        "intent": "business_model",
        "headline": "Business Model",
        "body": "SaaS subscription with per-bed pricing for health systems.",
        "bullets": [
            "Starter: $15K/year (up to 100 beds)",
            "Growth: $45K/year (up to 500 beds)",
            "Enterprise: Custom pricing (500+ beds)",
        ],
    },
    {
        "intent": "competition",
        "headline": "Why MedSync Wins",
        "body": "First AI-native platform built for care coordination from day one.",
    },
    {
        "intent": "team",
        "headline": "Leadership Team",
        "team": [
            {"name": "Dr. Sarah Chen", "role": "CEO", "bio": "Ex-Mayo Clinic, 15 years in health IT"},
            {"name": "James Rodriguez", "role": "CTO", "bio": "Former Google Health, ML expert"},
            {"name": "Dr. Michael Park", "role": "CMO", "bio": "Stanford Medicine, practicing physician"},
        ],
    },
    {
        "intent": "roadmap",
        "headline": "Financial Projections",
        "stat_blocks": [
            {"value": "6.7x", "label": "Revenue Multiple"},
            {"value": "18mo", "label": "Runway"},
        ],
    },
    {
        "intent": "ask",
        "headline": "Series A Raise",
        "stat_blocks": [{"value": "$15M", "label": "Raising"}],
        "body": "Funding will accelerate product development, expand sales team, and enter new markets.",
    },
]


def render_slide_content(slide_data: dict, token) -> str:
    """Render actual slide content from data."""
    intent = slide_data.get("intent", "content")
    headline = html.escape(slide_data.get("headline", ""))
    subheadline = html.escape(slide_data.get("subheadline", ""))
    body = html.escape(slide_data.get("body", ""))
    bullets = slide_data.get("bullets", [])
    stat_blocks = slide_data.get("stat_blocks", [])
    team = slide_data.get("team", [])
    
    accent = token.accent
    text_primary = token.text_primary
    text_secondary = token.text_secondary
    
    if intent == "title":
        return f'''
<div style="display:flex;flex-direction:column;justify-content:center;height:100%;gap:28px">
    <h1 class="h1" style="color:{text_primary};animation:fade-up 0.8s ease-out forwards;font-size:clamp(64px,8vw,120px)">
        {headline}
    </h1>
    <p class="body" style="color:{text_secondary};max-width:600px;animation:fade-up 0.8s ease-out 0.15s both;font-size:clamp(18px,2vw,28px)">
        {subheadline}
    </p>
</div>'''
    
    elif intent == "problem":
        bullets_html = "".join([
            f'<div class="bullet" style="animation:fade-up 0.6s ease-out {0.1*i + 0.2}s both"><div class="bullet-dot"></div><span class="bullet-text" style="color:{text_secondary}">{html.escape(b)}</span></div>'
            for i, b in enumerate(bullets)
        ])
        return f'''
<div style="display:flex;flex-direction:column;gap:32px;height:100%;justify-content:center;max-width:900px">
    <span class="label" style="color:{accent};animation:fade-up 0.6s ease-out both">THE PROBLEM</span>
    <h2 class="h2" style="color:{text_primary};animation:fade-up 0.6s ease-out 0.1s both">{headline}</h2>
    <div class="bullets" style="margin-top:16px">{bullets_html}</div>
</div>'''
    
    elif intent == "solution":
        return f'''
<div style="display:flex;flex-direction:column;gap:32px;height:100%;justify-content:center;max-width:800px">
    <span class="label" style="color:{accent};animation:fade-up 0.6s ease-out both">THE SOLUTION</span>
    <h2 class="h2" style="color:{text_primary};animation:fade-up 0.6s ease-out 0.1s both">{headline}</h2>
    <p class="body" style="color:{text_secondary};animation:fade-up 0.6s ease-out 0.2s both">{body}</p>
</div>'''
    
    elif intent == "how_it_works":
        steps_html = "".join([
            f'''<div class="glass" style="padding:28px;animation:fade-up 0.6s ease-out {0.1*i}s both">
                <div style="font-size:48px;font-weight:700;color:{accent};margin-bottom:12px">{i+1:02d}</div>
                <p style="color:{text_secondary};font-size:16px;line-height:1.5">{html.escape(b)}</p>
            </div>'''
            for i, b in enumerate(bullets)
        ])
        return f'''
<div style="display:flex;flex-direction:column;gap:40px;height:100%;justify-content:center">
    <h2 class="h2" style="color:{text_primary};text-align:center">{headline}</h2>
    <div class="grid-4" style="margin-top:20px">{steps_html}</div>
</div>'''
    
    elif intent in ("market", "traction", "roadmap"):
        stats_html = "".join([
            f'''<div class="stat-block glass" style="padding:32px 40px;text-align:center;animation:scale-pop 0.5s ease-out {0.1*i}s both">
                <div class="stat-value">{html.escape(str(s.get("value", "")))}</div>
                <div class="stat-label" style="color:{text_secondary}">{html.escape(s.get("label", ""))}</div>
            </div>'''
            for i, s in enumerate(stat_blocks)
        ])
        cols = min(len(stat_blocks), 4)
        return f'''
<div style="display:flex;flex-direction:column;gap:48px;height:100%;justify-content:center">
    <h2 class="h2" style="color:{text_primary};text-align:center">{headline}</h2>
    <div class="grid-{cols}" style="max-width:1000px;margin:0 auto">{stats_html}</div>
</div>'''
    
    elif intent == "business_model":
        bullets_html = "".join([
            f'<div class="bullet" style="animation:fade-up 0.6s ease-out {0.1*i + 0.2}s both"><div class="bullet-dot"></div><span class="bullet-text" style="color:{text_secondary}">{html.escape(b)}</span></div>'
            for i, b in enumerate(bullets)
        ])
        return f'''
<div style="display:flex;flex-direction:column;gap:32px;height:100%;justify-content:center;max-width:800px">
    <span class="label" style="color:{accent}">BUSINESS MODEL</span>
    <h2 class="h2" style="color:{text_primary}">{headline}</h2>
    <p class="body" style="color:{text_secondary}">{body}</p>
    <div class="bullets" style="margin-top:16px">{bullets_html}</div>
</div>'''
    
    elif intent == "competition":
        return f'''
<div style="display:flex;flex-direction:column;gap:32px;height:100%;justify-content:center;max-width:800px">
    <span class="label" style="color:{accent}">COMPETITIVE ADVANTAGE</span>
    <h2 class="h2" style="color:{text_primary}">{headline}</h2>
    <p class="body" style="color:{text_secondary}">{body}</p>
</div>'''
    
    elif intent == "team":
        team_html = "".join([
            f'''<div class="glass" style="padding:28px;text-align:center;animation:fade-up 0.6s ease-out {0.1*i}s both">
                <div style="width:80px;height:80px;border-radius:50%;background:linear-gradient(135deg,{accent}40,{accent}20);margin:0 auto 16px;display:flex;align-items:center;justify-content:center;font-size:28px;font-weight:700;color:{accent}">{m.get("name","")[0]}</div>
                <div style="font-size:18px;font-weight:600;color:{text_primary}">{html.escape(m.get("name",""))}</div>
                <div style="font-size:14px;color:{accent};margin:4px 0">{html.escape(m.get("role",""))}</div>
                <div style="font-size:13px;color:{text_secondary};margin-top:8px">{html.escape(m.get("bio",""))}</div>
            </div>'''
            for i, m in enumerate(team)
        ])
        return f'''
<div style="display:flex;flex-direction:column;gap:40px;height:100%;justify-content:center">
    <h2 class="h2" style="color:{text_primary};text-align:center">{headline}</h2>
    <div class="grid-3" style="max-width:900px;margin:0 auto">{team_html}</div>
</div>'''
    
    elif intent == "ask":
        amount = stat_blocks[0].get("value", "$0M") if stat_blocks else "$0M"
        return f'''
<div style="display:flex;flex-direction:column;gap:32px;height:100%;justify-content:center;align-items:center;text-align:center">
    <span class="label" style="color:{accent}">THE ASK</span>
    <h1 class="h1" style="color:{text_primary};font-size:clamp(80px,12vw,160px);animation:scale-pop 0.6s ease-out both">{html.escape(amount)}</h1>
    <p class="body" style="color:{text_secondary};max-width:600px;animation:fade-up 0.6s ease-out 0.2s both">{body}</p>
</div>'''
    
    else:
        return f'''
<div style="display:flex;flex-direction:column;gap:24px;height:100%;justify-content:center">
    <h2 class="h2" style="color:{text_primary}">{headline}</h2>
    <p class="body" style="color:{text_secondary};max-width:700px">{body}</p>
</div>'''


def main():
    print("=" * 60)
    print("FULL RENDER TEST — Complete HTML with Content")
    print("=" * 60)
    
    start = time.perf_counter()
    
    # Initialize generator
    generator = UnifiedDeckGeneratorV2()
    
    # Generate deck tokens
    print("\n[1/3] Generating deck tokens...")
    deck_tokens = generator.generate_deck_tokens(
        company_name="MedSync AI",
        industry="healthcare",
        slides=SLIDES,
        description="AI-powered patient care coordination platform",
        visual_direction="sage_calm",
    )
    
    print(f"  Palette: {deck_tokens.palette['name']}")
    print(f"  Accent: {deck_tokens.palette['accent']}")
    print(f"  Visual Direction: {deck_tokens.visual_direction}")
    
    # Render slide contents
    print("\n[2/3] Rendering slide contents...")
    slide_contents = []
    for i, slide_data in enumerate(SLIDES):
        token = deck_tokens.slides[i]
        content = render_slide_content(slide_data, token)
        slide_contents.append(content)
        print(f"  Slide {i}: {slide_data['intent']}")
    
    # Generate final HTML
    print("\n[3/3] Generating final HTML...")
    html_output = generator.render_to_html(deck_tokens, slide_contents)
    
    elapsed = (time.perf_counter() - start) * 1000
    
    # Save
    output_path = os.path.join(
        os.path.dirname(__file__),
        "qa_outputs",
        "medsync_complete.html"
    )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_output)
    
    file_size = os.path.getsize(output_path) / 1024
    
    print(f"\n{'=' * 60}")
    print(f"SUCCESS!")
    print(f"  Output: {output_path}")
    print(f"  Size: {file_size:.1f} KB")
    print(f"  Slides: {len(SLIDES)}")
    print(f"  Time: {elapsed:.0f}ms")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
