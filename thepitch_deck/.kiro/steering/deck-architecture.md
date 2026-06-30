---
inclusion: always
---

# Deck Generation Architecture — Authoritative File Map

> Always-loaded reference so the full system is known without the user re-naming files.
> Base dir: `app/services/v4/`. RE = `app/services/v4/rendering_engine/`.

## TL;DR — TWO RENDERING LANES (this is the crux)

- **PREMIUM / "QuantumPay" lane = LLM designer.** `RE/llm_designer.py` → `render_deck_llm()`
  sends EACH slide to an LLM (**kimi-2.6** via Cloudflare worker, fallback **gpt-oss-120b**)
  that writes BESPOKE HTML/CSS per slide. This is what produced the good QuantumPay deck.
  "Each slide is a unique creative design decision, not a template stamp."
- **DETERMINISTIC lane = template renderers.** `RE/premium_renderer.py` and
  `RE/unified_deck_generator_v2.py` stamp fixed layouts. They CANNOT match LLM-authored
  bespoke design no matter how many templates are added. The `quantumpay_showcase.html`
  in RE/tests/ is a static reference of the premium look.

**Goal:** generated decks must render through the LLM-designer lane (`render_deck_llm`),
NOT the deterministic lane.

## GENERATION PIPELINE (input → deck)

1. `design_resolver.py` → design tokens (palette, fonts, type scale) by industry/mode.
2. `research_collector.py` → live web/news research. Providers in `research/depth_profiles.py`.
   WORKING: serper, newsapi, newsdata. DEAD: tavily(432), exa/jina(402 credits), guardian(401).
3. `skeleton_planner.py` → deck outline/intents (LLM). Routing: `app/services/llm/model_router.py`.
4. `parallel_writer.py` → per-slide content (LLM, DeepSeek-V3). Schema: bullets `{label,detail}`,
   `stat_block {primary_stat,primary_label,secondary_stat,secondary_label}`, chart `{type,data:[{label,value}]}`,
   timeline `{events:[{date,title,description}]}`, comparison `{columns,rows}`.
5. `slide_compiler.py` → CompiledSlide dicts. NOTE: content lives under `source_slide` OR top-level
   in the DB (`db.slides`, DB name `barise_auth_db`). intent at top level.
6. `content_pipeline.py` → orchestrates; calls a renderer. (Currently mis-wired to deterministic.)

## RENDERERS

- `RE/llm_designer.py` — **PREMIUM**. `render_deck_llm(slides, design_tokens)`, `design_deck`,
  `design_slide`. Shell: `_build_shell_css`, `_build_shell_js`. Models: kimi-2.6, gpt-oss-120b.
- `RE/unified_deck_generator_v2.py` — deterministic orchestrator. `generate_html()`, `generate_deck()`,
  `render_to_html(tokens, slide_contents)`, `_render_content` / `_qp_render` (my ported templates).
  Wires all 15 design systems into TOKENS; takes per-slide content HTML separately.
- `RE/premium_renderer.py` — deterministic single-file renderer (heavily edited this session;
  fonts, icons, WebGL shader, normalize). `render_premium_deck(slides, ...)`.
- `RE/unified_deck_generator.py` — v1 (legacy).

## DESIGN ENGINES (inputs to the renderers)

- `color_intelligence.py` — 50+ palettes → `ShaderPalette` (shader_c0..c3, accent, chart_*, flat_dark/light).
- `RE/slide_intelligence.py` — per-slide pattern/shade selection (variety + emotional arc).
- `RE/texture_engine.py` — SVG textures (mesh/aurora/smoke/silk/topography). NOTE: looks harsh at
  screenshot res — WebGL shader is preferred for backgrounds.
- `RE/mesh_generator.py` — IDW mesh gradient configs.
- `RE/slide_compositor.py` — spatial layout zones, color hierarchy (used by llm_designer prompt).
- `RE/layout_engine.py` — 8px grid / Z-F-pattern / golden-ratio positioning.
- `RE/content_bible.py` — TYPE_SCALE, LINE_HEIGHTS, LETTER_SPACING, SPACING, SAFE_ZONES (the design law).
- `RE/chart_selector.py` (and `viz_engine/chart_selector.py`) — data-shape → best chart type.
- `RE/advanced_dataviz.py` — 13 storytelling SVG charts (slope, waterfall, gauge, funnel, growth curve...).
- `RE/design_primitives/emotional_design_engine.py` — design brief / emotion per slide.
- `style_families.py` — 12 emotional style families. `themes.py` — Theme dataclass / resolve_theme.
- `RE/palettes.py` — 4-color shader palettes. `RE/concept_art.py` / `svg_illustration_engine.py` —
  illustrations (deterministic concept_art = ugly blobs, removed from premium_renderer; svg engine = LLM/Claude).
- `creative_storyboard.py`, `narrative_intelligence.py`, `visual_rhythm.py`, `design_director.py`,
  `brand_dna_engine.py` — narrative/rhythm/creative-direction layers.

## EXPORT (all from rendered screenshots — pixel-faithful, behind visual-QA gate)

- `slide_screenshot.py` → `capture_deck_screenshots[_strict]` navigates frontend `/presentations/capture/studio`.
- `screenshot_exports.py` → `build_pdf/pptx/docx_from_screenshots`.
- `pptx_export.py`. Routes in `app/routers/v4_editor.py` (`export_project_pdf/pptx/docx`, and the
  `render.html` endpoint I added that serves `render_premium_deck`).
- Vector PDF (Chromium print-to-PDF) renders white in Edge → use raster screenshot PDF.

## FRONTEND (separate renderer — the live product surface)

- `barise-deck-ui/frontend/src/components/slide/SlideRenderer.tsx` — React renderer; consumes
  `SlideRenderTokens` from `unified_deck_generator_v2`; has its OWN shaders/layouts (defaults Inter).
- A second frontend exists at `thepitch_deck/frontend/`. `_compiled_html` iframe path exists in DTO.

## MODELS / KEYS (.env)

- LLM design: kimi-2.6 (CF_KIMI_*), gpt-oss-120b (gpt_oss_*), DeepSeek-V3, Anthropic (illustrations).
- Run Python: `venv\Scripts\python.exe` with `$env:PYTHONUTF8=1` (PowerShell, `;` separators).
- Preview server: http://localhost:8090/ serves `qa_outputs/`. Backend: uvicorn main:app :8003.

## SESSION STATE (what changed)

- Repo has ONE git commit ("inital"); all edits are uncommitted working tree.
- premium_renderer.py heavily rewritten (was a stub). research/depth_profiles fixed.
  typography_engine.py DELETED (folded into premium_renderer). model_router: deepseek-v3 added to OUTLINE_PLANNING.
- DECISION PENDING: route generation through `llm_designer.render_deck_llm` (premium) instead of deterministic.
