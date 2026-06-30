#!/usr/bin/env python
"""
TEST REAL PIPELINE — UnifiedDeckGeneratorV2
Uses the ACTUAL pipeline with ALL 15 visual systems.
Run: py -3.12 test_real_pipeline.py
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.v4.rendering_engine.unified_deck_generator_v2 import (
    UnifiedDeckGeneratorV2,
    generate_html,
    inspect_deck_config,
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
        "body": "MedSync AI automates patient flow, reduces errors, and connects every care provider in real-time.",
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
        "chart": {
            "type": "bar",
            "data": [
                {"label": "2022", "value": 280},
                {"label": "2023", "value": 315},
                {"label": "2024", "value": 365},
                {"label": "2025", "value": 425},
                {"label": "2026", "value": 510},
            ],
            "unit": "B",
        },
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
        "headline": "Competitive Landscape",
        "comparison": {
            "us": {"name": "MedSync AI", "features": ["AI-First", "Real-time", "Predictive", "Easy Integration"]},
            "them": [
                {"name": "Epic MyChart", "features": ["Manual", "Batch", "Reactive", "Complex"]},
                {"name": "Cerner", "features": ["Partial AI", "Delayed", "Limited", "Moderate"]},
            ],
        },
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
        "intent": "traction",
        "headline": "Product Roadmap",
        "timeline": [
            {"date": "Q1 2024", "title": "Launched AI Triage", "status": "complete"},
            {"date": "Q2 2024", "title": "EHR Integrations", "status": "complete"},
            {"date": "Q3 2024", "title": "Predictive Analytics", "status": "in_progress"},
            {"date": "Q4 2024", "title": "Mobile App", "status": "planned"},
            {"date": "2025", "title": "International Expansion", "status": "planned"},
        ],
    },
    {
        "intent": "roadmap",
        "headline": "Financial Projections",
        "chart": {
            "type": "slope",
            "data": [
                {"label": "2024", "value": 4.2},
                {"label": "2025", "value": 12.5},
                {"label": "2026", "value": 28.0},
            ],
            "unit": "M ARR",
        },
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
        "chart": {
            "type": "donut",
            "data": [
                {"label": "Product & Engineering", "value": 40},
                {"label": "Sales & Marketing", "value": 35},
                {"label": "Operations", "value": 15},
                {"label": "G&A", "value": 10},
            ],
        },
    },
]


def main():
    print("=" * 60)
    print("TESTING REAL PIPELINE — UnifiedDeckGeneratorV2")
    print("=" * 60)
    
    start = time.perf_counter()
    
    # First, inspect what the generator will select
    print("\n[1/3] Inspecting deck configuration...")
    config = inspect_deck_config(
        company_name="MedSync AI",
        industry="healthcare",
        slides=SLIDES,
    )
    
    print(f"\n  Palette: {config['palette']['name']} ({config['palette']['mood']})")
    print(f"  Accent: {config['palette']['accent']}")
    print(f"  Visual Direction: {config['visual_direction']}")
    print(f"  Style Family: {config['style_family']}")
    print(f"  Tension Curve: {[round(t, 2) for t in config['tension_curve']]}")
    print(f"  Peak Slide: #{config['peak_slide']} ({SLIDES[config['peak_slide']]['intent']})")
    
    print("\n  Per-slide config:")
    for s in config['slides_summary']:
        print(f"    [{s['index']:2d}] {s['intent']:15} | Pattern: {s['pattern']:8} | Shade: {s['shade']:10} | WebGL: {s['use_webgl']} | Load: {s['cognitive_load']}")
    
    # Generate full HTML
    print("\n[2/3] Generating full HTML deck...")
    html = generate_html(
        company_name="MedSync AI",
        industry="healthcare",
        slides=SLIDES,
        description="AI-powered patient care coordination platform",
        visual_direction="sage_calm",  # Healthcare-appropriate
    )
    
    elapsed = (time.perf_counter() - start) * 1000
    
    # Save
    output_path = os.path.join(
        os.path.dirname(__file__),
        "qa_outputs",
        "medsync_real_pipeline.html"
    )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    
    file_size = os.path.getsize(output_path) / 1024
    
    print(f"\n[3/3] Saved to: {output_path}")
    print(f"  File size: {file_size:.1f} KB")
    print(f"  Slides: {len(SLIDES)}")
    print(f"  Generation time: {elapsed:.0f}ms")
    
    print("\n" + "=" * 60)
    print("SUCCESS — Real pipeline working!")
    print("=" * 60)


if __name__ == "__main__":
    main()
