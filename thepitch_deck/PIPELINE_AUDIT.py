#!/usr/bin/env python3
"""
═══════════════════════════════════════════════════════════════════════════════
COMPLETE PIPELINE AUDIT — Tests EVERY module in the V4 rendering pipeline
═══════════════════════════════════════════════════════════════════════════════
Run: py -3.12 PIPELINE_AUDIT.py
"""
import sys
import os
import time
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Track results
RESULTS = []

def test_module(name, test_func):
    """Run a test and record result."""
    start = time.perf_counter()
    try:
        result = test_func()
        elapsed = (time.perf_counter() - start) * 1000
        RESULTS.append({"module": name, "status": "PASS", "time_ms": elapsed, "details": result or "OK"})
        print(f"  ✓ {name} ({elapsed:.0f}ms)")
        return True
    except Exception as e:
        elapsed = (time.perf_counter() - start) * 1000
        RESULTS.append({"module": name, "status": "FAIL", "time_ms": elapsed, "error": str(e), "trace": traceback.format_exc()})
        print(f"  ✗ {name} - {e}")
        return False

print("=" * 70)
print("PIPELINE AUDIT — Testing ALL V4 Rendering Modules")
print("=" * 70)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 1: CORE IMPORTS
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 1] Core Imports")
print("-" * 40)

def test_pydantic():
    from pydantic import BaseModel
    from pydantic_settings import BaseSettings
    class Test(BaseModel):
        x: int = 1
    return f"pydantic v{__import__('pydantic').__version__}"

def test_config():
    from app.config import settings
    return f"API_V1_STR={settings.API_V1_STR}"

test_module("pydantic", test_pydantic)
test_module("app.config", test_config)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 2: COLOR INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 2] Color Intelligence")
print("-" * 40)

def test_color_intelligence_import():
    from app.services.v4.rendering_engine.color_intelligence import (
        select_palette, ShaderPalette, PALETTES
    )
    return f"{len(PALETTES)} palettes available"

def test_color_intelligence_select():
    from app.services.v4.rendering_engine.color_intelligence import select_palette
    palette = select_palette(
        company_name="TestCorp",
        industry="fintech",
        headline="Financial Innovation",
        description="Testing"
    )
    return f"Selected: {palette.name} | Accent: {palette.accent}"

def test_color_intelligence_palettes():
    from app.services.v4.rendering_engine.color_intelligence import PALETTES
    issues = []
    for name, p in PALETTES.items():
        if not p.accent.startswith("#"):
            issues.append(f"{name}: accent not hex")
        if not p.shader_c0.startswith("#"):
            issues.append(f"{name}: shader_c0 not hex")
    return f"Validated {len(PALETTES)} palettes" + (f" | Issues: {issues}" if issues else "")

test_module("color_intelligence.import", test_color_intelligence_import)
test_module("color_intelligence.select_palette", test_color_intelligence_select)
test_module("color_intelligence.validate_palettes", test_color_intelligence_palettes)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 3: SLIDE INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 3] Slide Intelligence")
print("-" * 40)

def test_slide_intelligence_import():
    from app.services.v4.rendering_engine.slide_intelligence import (
        SlideIntelligence, SlideSelection, select_for_slide, is_blacklisted
    )
    return "All exports available"

def test_slide_intelligence_select():
    from app.services.v4.rendering_engine.slide_intelligence import SlideIntelligence
    si = SlideIntelligence()
    sel = si.select_for_slide("title", None)
    return f"title → Pattern: {sel.pattern}, Shade: {sel.shade}"

def test_slide_intelligence_all_intents():
    from app.services.v4.rendering_engine.slide_intelligence import SlideIntelligence
    si = SlideIntelligence()
    intents = ["title", "problem", "solution", "market", "traction", "team", "ask"]
    results = []
    for intent in intents:
        sel = si.select_for_slide(intent, None)
        results.append(f"{intent}:{sel.pattern[:3]}")
    return ", ".join(results)

test_module("slide_intelligence.import", test_slide_intelligence_import)
test_module("slide_intelligence.select", test_slide_intelligence_select)
test_module("slide_intelligence.all_intents", test_slide_intelligence_all_intents)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 4: DESIGN RESOLVER (Visual Directions)
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 4] Design Resolver")
print("-" * 40)

def test_design_resolver_import():
    from app.services.v4.design_resolver import (
        ResolvedDesignTokens, VisualDirection, VISUAL_DIRECTIONS
    )
    return f"{len(VISUAL_DIRECTIONS)} visual directions"

def test_design_resolver_directions():
    from app.services.v4.design_resolver import VISUAL_DIRECTIONS
    names = list(VISUAL_DIRECTIONS.keys())[:5]
    return f"Directions: {', '.join(names)}..."

test_module("design_resolver.import", test_design_resolver_import)
test_module("design_resolver.directions", test_design_resolver_directions)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 5: STYLE FAMILIES
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 5] Style Families")
print("-" * 40)

def test_style_families_import():
    from app.services.v4.style_families import (
        STYLE_FAMILIES, select_style_family
    )
    return f"{len(STYLE_FAMILIES)} style families"

def test_style_families_select():
    from app.services.v4.style_families import select_style_family
    sf = select_style_family(purpose="pitch_deck", industry="fintech")
    return f"Selected: {sf.get('id', 'unknown')}"

test_module("style_families.import", test_style_families_import)
test_module("style_families.select", test_style_families_select)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 6: NARRATIVE INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 6] Narrative Intelligence")
print("-" * 40)

def test_narrative_import():
    from app.services.v4.narrative_intelligence import (
        compute_tension_curve, tension_to_modulations,
        compute_golden_layout, cognitive_load_score
    )
    return "All exports available"

def test_narrative_tension_curve():
    from app.services.v4.narrative_intelligence import compute_tension_curve
    intents = ["title", "problem", "solution", "traction", "ask"]
    curve = compute_tension_curve(intents, 5)
    return f"Curve: {[round(t,2) for t in curve]}"

def test_narrative_modulations():
    from app.services.v4.narrative_intelligence import tension_to_modulations
    mods = tension_to_modulations(0.7)
    return f"High tension → entry: {mods.get('suggested_entry')}"

def test_narrative_cognitive_load():
    from app.services.v4.narrative_intelligence import cognitive_load_score
    score = cognitive_load_score(word_count=50, bullet_count=3, stat_count=2)
    return f"Score: {score['score']:.2f} ({score['level']})"

test_module("narrative_intelligence.import", test_narrative_import)
test_module("narrative_intelligence.tension_curve", test_narrative_tension_curve)
test_module("narrative_intelligence.modulations", test_narrative_modulations)
test_module("narrative_intelligence.cognitive_load", test_narrative_cognitive_load)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 7: VISUAL RHYTHM
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 7] Visual Rhythm")
print("-" * 40)

def test_visual_rhythm_import():
    from app.services.v4.visual_rhythm import (
        VisualRhythmEngine, DeckRhythmPlan, plan_deck_visual_rhythm
    )
    return "All exports available"

def test_visual_rhythm_plan():
    from app.services.v4.visual_rhythm import VisualRhythmEngine
    engine = VisualRhythmEngine()
    intents = ["title", "problem", "solution", "traction", "ask"]
    plan = engine.plan_deck_rhythm(intents, 5)
    return f"Planned rhythm for {plan.total_slides} slides"

test_module("visual_rhythm.import", test_visual_rhythm_import)
test_module("visual_rhythm.plan", test_visual_rhythm_plan)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 8: COMPOSITION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 8] Composition Engine")
print("-" * 40)

def test_composition_import():
    from app.services.v4.composition_engine import (
        CompositionScore, score_composition, golden_ratio_split
    )
    return "All exports available"

def test_composition_score():
    from app.services.v4.composition_engine import score_composition
    score = score_composition(
        kit_id="TitleHero",
        variant="default",
        content_density=0.5,
        element_count=3
    )
    return f"Overall: {score.overall:.2f}"

test_module("composition_engine.import", test_composition_import)
test_module("composition_engine.score", test_composition_score)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 9: CREATIVE STORYBOARD
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 9] Creative Storyboard")
print("-" * 40)

def test_storyboard_import():
    from app.services.v4.creative_storyboard import (
        SlideCreativeDirection, build_creative_storyboard
    )
    return "All exports available"

test_module("creative_storyboard.import", test_storyboard_import)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 10: CONTENT BIBLE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 10] Content Bible")
print("-" * 40)

def test_content_bible_import():
    from app.services.v4.rendering_engine.content_bible import (
        get_slide_spec, TYPE_SCALE, SPACING, SAFE_ZONES
    )
    return f"TYPE_SCALE: {len(TYPE_SCALE)} sizes, SPACING: {len(SPACING)} values"

def test_content_bible_spec():
    from app.services.v4.rendering_engine.content_bible import get_slide_spec
    spec = get_slide_spec("title")
    return f"title: max_words={spec.max_words}, headline_size={spec.headline_size}"

test_module("content_bible.import", test_content_bible_import)
test_module("content_bible.get_spec", test_content_bible_spec)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 11: TEXTURE ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 11] Texture Engine")
print("-" * 40)

def test_texture_import():
    from app.services.v4.rendering_engine.texture_engine import (
        generate_texture, auto_select_texture, TexturePalette
    )
    return "All exports available"

def test_texture_generate():
    from app.services.v4.rendering_engine.texture_engine import generate_texture, TexturePalette
    palette = TexturePalette.from_accent("#6366f1", "dark")
    output = generate_texture("mesh_gradient", palette, intensity=0.5, uid="test")
    return f"Generated {output.texture_type}, {len(output.html)} chars HTML"

test_module("texture_engine.import", test_texture_import)
test_module("texture_engine.generate", test_texture_generate)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 12: SLIDE COMPOSITOR
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 12] Slide Compositor")
print("-" * 40)

def test_compositor_import():
    from app.services.v4.rendering_engine.slide_compositor import (
        analyze_content, decide_layout, assign_colors
    )
    return "All exports available"

def test_compositor_layout():
    from app.services.v4.rendering_engine.slide_compositor import analyze_content, decide_layout
    slide_data = {"headline": "Test", "bullets": ["a", "b"]}
    content = analyze_content(slide_data)
    layout = decide_layout(content, "problem", has_chart=False, stat_count=0, bullet_count=2)
    return f"Layout mode: {layout.mode.name}"

test_module("slide_compositor.import", test_compositor_import)
test_module("slide_compositor.layout", test_compositor_layout)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 13: LAYOUT ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 13] Layout Engine")
print("-" * 40)

def test_layout_import():
    from app.services.v4.rendering_engine.layout_engine import (
        LayoutEngine, get_slide_layout, SLIDE_TYPES
    )
    return f"{len(SLIDE_TYPES)} slide types defined"

def test_layout_calculate():
    from app.services.v4.rendering_engine.layout_engine import get_slide_layout
    positions = get_slide_layout("title", ["headline", "subheadline"])
    return f"Positioned {len(positions)} elements"

test_module("layout_engine.import", test_layout_import)
test_module("layout_engine.calculate", test_layout_calculate)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 14: EMOTIONAL DESIGN ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 14] Emotional Design Engine")
print("-" * 40)

def test_emotional_import():
    from app.services.v4.rendering_engine.design_primitives.emotional_design_engine import (
        generate_design_brief, analyze_emotion
    )
    return "All exports available"

def test_emotional_analyze():
    from app.services.v4.rendering_engine.design_primitives.emotional_design_engine import analyze_emotion
    sig = analyze_emotion(intent="problem", headline="Crisis in Healthcare")
    return f"Emotion: {sig.emotion}, Energy: {sig.energy}"

test_module("emotional_design_engine.import", test_emotional_import)
test_module("emotional_design_engine.analyze", test_emotional_analyze)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 15: ADVANCED DATAVIZ
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 15] Advanced DataViz")
print("-" * 40)

def test_dataviz_import():
    from app.services.v4.rendering_engine.advanced_dataviz import (
        generate_bar_chart, generate_donut_chart, generate_slope_chart,
        generate_timeline, generate_comparison_table
    )
    return "All chart generators available"

def test_dataviz_bar():
    from app.services.v4.rendering_engine.advanced_dataviz import generate_bar_chart
    data = [{"label": "2023", "value": 10}, {"label": "2024", "value": 20}]
    svg = generate_bar_chart(data, "#6366f1")
    return f"Bar chart: {len(svg)} chars"

def test_dataviz_donut():
    from app.services.v4.rendering_engine.advanced_dataviz import generate_donut_chart
    data = [{"label": "A", "value": 40}, {"label": "B", "value": 60}]
    svg = generate_donut_chart(data, "#6366f1")
    return f"Donut chart: {len(svg)} chars"

test_module("advanced_dataviz.import", test_dataviz_import)
test_module("advanced_dataviz.bar_chart", test_dataviz_bar)
test_module("advanced_dataviz.donut_chart", test_dataviz_donut)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 16: UNIFIED DECK GENERATOR V2
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 16] Unified Deck Generator V2")
print("-" * 40)

def test_unified_import():
    from app.services.v4.rendering_engine.unified_deck_generator_v2 import (
        UnifiedDeckGeneratorV2, generate_deck, generate_html
    )
    return "All exports available"

def test_unified_generate_tokens():
    from app.services.v4.rendering_engine.unified_deck_generator_v2 import UnifiedDeckGeneratorV2
    gen = UnifiedDeckGeneratorV2()
    slides = [
        {"intent": "title", "headline": "Test"},
        {"intent": "problem", "headline": "Problem"},
    ]
    tokens = gen.generate_deck_tokens("TestCo", "tech", slides)
    return f"Generated tokens for {tokens.total_slides} slides"

def test_unified_render_html():
    from app.services.v4.rendering_engine.unified_deck_generator_v2 import generate_html
    slides = [
        {"intent": "title", "headline": "Test"},
        {"intent": "problem", "headline": "Problem"},
    ]
    html = generate_html("TestCo", "tech", slides)
    return f"Rendered HTML: {len(html)} chars"

test_module("unified_generator.import", test_unified_import)
test_module("unified_generator.generate_tokens", test_unified_generate_tokens)
test_module("unified_generator.render_html", test_unified_render_html)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 17: HTML TRANSFORMER
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 17] HTML Transformer")
print("-" * 40)

def test_html_transformer_import():
    from app.services.v4.html_transformer import HTMLTransformer
    return "HTMLTransformer available"

test_module("html_transformer.import", test_html_transformer_import)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 18: CONTENT PIPELINE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 18] Content Pipeline")
print("-" * 40)

def test_content_pipeline_import():
    from app.services.v4.content_pipeline import V4ContentPipeline, PipelineResult
    return "V4ContentPipeline available"

test_module("content_pipeline.import", test_content_pipeline_import)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 19: SKELETON PLANNER
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 19] Skeleton Planner")
print("-" * 40)

def test_skeleton_import():
    from app.services.v4.skeleton_planner import SkeletonPlanner, DeckSkeleton
    return "SkeletonPlanner available"

test_module("skeleton_planner.import", test_skeleton_import)

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 20: SLIDE COMPILER
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[PHASE 20] Slide Compiler")
print("-" * 40)

def test_slide_compiler_import():
    from app.services.v4.slide_compiler import compile_slides
    return "compile_slides available"

test_module("slide_compiler.import", test_slide_compiler_import)

# ═══════════════════════════════════════════════════════════════════════════════
# SUMMARY
# ═══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("AUDIT SUMMARY")
print("=" * 70)

passed = [r for r in RESULTS if r["status"] == "PASS"]
failed = [r for r in RESULTS if r["status"] == "FAIL"]

print(f"\nTotal Tests: {len(RESULTS)}")
print(f"✓ Passed: {len(passed)}")
print(f"✗ Failed: {len(failed)}")

if failed:
    print("\n" + "-" * 40)
    print("FAILED TESTS:")
    print("-" * 40)
    for f in failed:
        print(f"\n[{f['module']}]")
        print(f"  Error: {f['error']}")
        if 'trace' in f:
            print(f"  Trace:\n{f['trace'][:500]}...")

# Save detailed report
report_path = PROJECT_ROOT / "PIPELINE_AUDIT_REPORT.md"
with open(report_path, "w") as f:
    f.write("# Pipeline Audit Report\n\n")
    f.write(f"**Total Tests:** {len(RESULTS)}\n")
    f.write(f"**Passed:** {len(passed)}\n")
    f.write(f"**Failed:** {len(failed)}\n\n")
    
    f.write("## Results\n\n")
    for r in RESULTS:
        status = "✓" if r["status"] == "PASS" else "✗"
        f.write(f"- {status} **{r['module']}** ({r['time_ms']:.0f}ms)\n")
        if r["status"] == "PASS":
            f.write(f"  - {r.get('details', '')}\n")
        else:
            f.write(f"  - ERROR: {r.get('error', '')}\n")
    
    if failed:
        f.write("\n## Failed Test Details\n\n")
        for f_ in failed:
            f.write(f"### {f_['module']}\n")
            f.write(f"```\n{f_.get('trace', f_.get('error', ''))}\n```\n\n")

print(f"\n📄 Detailed report saved to: {report_path}")
