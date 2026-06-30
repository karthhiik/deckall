# Comprehensive Implementation Guide: All 7 Prompts

## Overview
This document provides a complete, step-by-step implementation plan for fixing the V4 content pipeline and premium features across 7 critical areas.

**Priority Sequencing:**
1. **PROMPT 1** (Content Pipeline – Diagram/Chart/Visual Rendering) — Foundation for visual slides
2. **PROMPT 2** (Image Generation Stage 9) — Integrates with Prompt 1 compilers
3. **PROMPT 3** (Design Resolver – 19 Visual Directions + OKLCH) — Consumed by all compilers
4. **PROMPT 4** (Frontend Layout Kits – 33 components) — Renders compiled output
5. **PROMPT 5** (Export System – PDF/PPTX/HTML/PNG) — Consumes compiled slides + tokens
6. **PROMPT 6** (Skeleton Planner – Narrative Arc) — Improves deck cohesion for better writing
7. **PROMPT 7** (Multiplayer Collaboration – WebSocket/OT) — Live editing on top of stable pipeline

---

## PROMPT 1: Fix the Content Pipeline — Diagram & Visual Slide Content Generation

### Current State
- `DiagramBlock`, `ChartBlock`, `StatHero`, `TimelineBlock`, `BentoGrid` all render empty placeholders
- `parallel_writer.py` outputs generic text blobs instead of structured JSON
- `slide_compiler.py` does not validate or extract visual element data
- `critic_engine.py` has no visual completeness checks

### Key Deliverables
1. **parallel_writer.py** — Add SLIDE_TYPE_PROMPT_TEMPLATES with structured JSON prompts
2. **slide_compiler.py** — Add DiagramCompiler, ChartCompiler, StatCompiler, TimelineCompiler, BentoCompiler
3. **critic_engine.py** — Add visual quality checks (_check_diagram_quality, _check_chart_quality, etc.)
4. **content_pipeline.py** — Route slides to correct compilers, pass image_urls

### Expected Outcomes
- DiagramBlock renders nodes with labels, details, stats
- ChartBlock renders Recharts with data_series
- StatHero renders big_number, trend, context
- All visual slides have non-empty props_json

---

## PROMPT 2: Implement Image Generation in the Pipeline (Stage 9)

### Current State
- `generate_images` flag exists but never called
- No image generation service
- `compile_slides()` always receives `image_urls=None`

### Key Deliverables
1. **image_generator.py** (new) — Generate images via Azure Flux, NVIDIA NIM, or HuggingFace
2. **content_pipeline.py** — Add `_generate_slide_images()` stage before compile_slides()
3. **slide_compiler.py** — Inject image_urls into props_json as hero_image or background_image

### Expected Outcomes
- Premium mode generates high-quality images for FullBleedImage, CinematicHero, DuotoneHero slides
- Images upload to Azure Blob Storage and return CDN URLs
- Frontend receives image URLs in props_json

---

## PROMPT 3: Implement All 19 Visual Directions + OKLCH Design Resolver

### Current State
- Only 8 basic themes
- Premium directions missing (premium_cinematic_fundraise, secure_edge, etc.)
- No WCAG 2.1 AA contrast enforcement

### Key Deliverables
1. **design_resolver.py** — Expand to 19 visual directions with OKLCH palettes
2. **design_tokens.py** (create if missing) — Pydantic model with all 16 palette fields
3. **content_pipeline.py** — Call resolve_design_tokens() in Stage 4
4. **Frontend CSS** — Apply design tokens as CSS variables

### Expected Outcomes
- All 19 visual directions available
- WCAG AA contrast enforced on text_primary vs background
- Frontend receives full design_tokens object

---

## PROMPT 4: Implement All 33 Frontend Layout Kits

### Current State
- Only ~10 layouts exist
- Compiler references 33 but frontend can't render most

### Key Deliverables
1. Create 23 new React components (BentoGrid, CinematicHero, GlassCard, etc.)
2. Fix existing 10 components (DiagramBlock, ChartBlock, StatHero, etc.)
3. Update layoutRegistry.ts to register all 33 kits
4. Ensure all accept props_json + design_tokens + motion_spec

### Expected Outcomes
- All 33 layouts render without errors
- Responsive (16:9, 4:3, 9:16)
- Support motion_spec animations
- Sandbox-safe (no external scripts)

---

## PROMPT 5: Fix Export System — PDF/PPTX/HTML/PNG

### Current State
- Export uses legacy V2/V3 code
- No vector PDF, no editable PPTX, no high-res PNG

### Key Deliverables
1. **pdf_export.py** (new) — WeasyPrint for vector PDF
2. **pptx_export.py** (new) — python-pptx with editable text/charts
3. **html_export.py** (new) — Self-contained HTML with inline CSS
4. **png_export.py** (new) — Playwright screenshot to PNG
5. **export.py** — Wire endpoints for all 4 formats

### Expected Outcomes
- PDF exports look 95% like live preview
- PPTX text is editable, charts are editable
- HTML works on mobile browsers
- PNG exports at 1920x1080

---

## PROMPT 6: Strengthen Skeleton Planner + Narrative Arc

### Current State
- Skeleton outputs slide intents and titles
- No narrative flow between slides
- Parallel writers don't know how slide connects to previous/next

### Key Deliverables
1. **skeleton_planner.py** — Add narrative_arc, narrative_role, transition_hint
2. **parallel_writer.py** — Receive previous/next slide context
3. **critic_engine.py** — Add NarrativeFlowCheck for consistency
4. **skeleton.py** — Pydantic models for DeckSkeleton, SlideSkeleton, NarrativeArc

### Expected Outcomes
- Decks tell coherent stories (hook → problem → solution → traction → ask)
- Tone consistency checked across all slides
- Terminology consistency enforced

---

## PROMPT 7: Add Real-Time Collaboration (Multiplayer Editing)

### Current State
- No multiplayer editing
- No live cursor tracking
- No comment threads

### Key Deliverables
1. **websocket.py** — Extend WebSocket handler with room-based broadcasting
2. **collaboration.py** (new) — OT/CRDT-based state management
3. **v4_editor.py** — Add endpoints for cursors, comments, collaborators
4. **Frontend components** — CursorOverlay, PresenceAvatars, CommentThread, VersionHistory

### Expected Outcomes
- Multiple users can edit same deck simultaneously
- Live cursor tracking with user colors
- Comment threads on slides
- Version history with undo/redo

---

## Implementation Roadmap

### Phase A (Week 1-2): Foundation
- Implement PROMPT 1 (Content Pipeline)
- Implement PROMPT 3 (Design Resolver – 19 directions)
- Test with standard mode only

### Phase B (Week 2-3): Visual Polish
- Implement PROMPT 2 (Image Generation)
- Implement PROMPT 4 (Frontend Layout Kits – 33 components)
- Enable premium mode with visuals

### Phase C (Week 3-4): Export & Narrative
- Implement PROMPT 5 (Export System)
- Implement PROMPT 6 (Skeleton Planner – Narrative Arc)

### Phase D (Week 4+): Collaboration
- Implement PROMPT 7 (Multiplayer Collaboration)
- Depends on all prior phases being stable

---

## Testing Strategy

1. **Unit Tests**: Each compiler validates JSON schema independently
2. **Integration Tests**: Full pipeline from skeleton → slides → compiled output
3. **Visual Tests**: Screenshot comparisons of rendered frontend vs design system specs
4. **E2E Tests**: Full generation + export in all modes (standard/premium)
5. **Performance Tests**: Image generation latency, parallelization efficiency

---

## File Changes Summary

| File | Change Type | Purpose |
|------|------------|----------|
| `parallel_writer.py` | Update | Add SLIDE_TYPE_PROMPT_TEMPLATES |
| `slide_compiler.py` | Update | Add type-aware compilers |
| `critic_engine.py` | Update | Add visual completeness checks |
| `image_generator.py` | Create | Image generation service |
| `content_pipeline.py` | Update | Add image generation stage |
| `design_resolver.py` | Update | Expand to 19 visual directions |
| `design_tokens.py` | Create | Pydantic model for tokens |
| Frontend components | Create/Update | 33 layout kits |
| `pdf_export.py` | Create | Vector PDF export |
| `pptx_export.py` | Create | Editable PowerPoint |
| `html_export.py` | Create | Self-contained HTML |
| `png_export.py` | Create | Playwright screenshots |
| `skeleton_planner.py` | Update | Add narrative arc |
| `websocket.py` | Update | Room-based collaboration |
| `collaboration.py` | Create | OT/CRDT state management |

---

## Success Criteria

✅ All 7 prompts implemented
✅ Production-ready code with error handling
✅ 95%+ visual fidelity to design spec
✅ All exports work without bugs
✅ Multiplayer editing is stable
✅ Performance: <5s deck generation (standard), <15s (premium with images)
✅ Zero dead code
✅ Full test coverage on critical paths

---

This is your roadmap to beating Gamma, Pitch AI, and Chronicles. Ship it.
