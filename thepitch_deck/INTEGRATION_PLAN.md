# Integration Plan — wire the intelligence into ONE renderer, faithfully

> The intelligence is built and good. The gap is integration: engines don't flow
> through one contract to one renderer. This is the assembly checklist. Do it in
> order; gate each step with the diagnostics you already built.

## Decisions (lock these first)
- **One renderer:** the React `SlideRenderer.tsx` (it's what users see; it has the
  real kit components).
- **One layout contract:** `layout/canonical.py` — the 13 canonical IDs the React
  `switch (layout)` already handles. Everything funnels to ONE `layout` string.
- **Do NOT wire the constraint solver (`presentation_solver`) for v1.** It's
  unfinished (kiwisolver was missing; node-frame mapping still overlaps; silent
  `except: pass`). The canonical layout components already position content well.
  Park the solver as a separate R&D track.
- **Faithfulness = no computed-but-ignored decision.** Achieved by wiring the
  valuable signals AND deleting the ones that don't earn their place.

## The contract (what the backend must hand the renderer, per slide)
```
slide = {
  layout:            <one canonical id>        # THE spine — see step 1
  headline, subheadline, bullets, stat_blocks,
  chart, timeline, comparison, team, table, diagram, quote   # content (already ok)
  design_tokens: { accent, text_*, typography{body_font,headline_size,type_scale},
                   background_layers, narrative, golden, animation, shader }
  background_layers, background_motion_css, svg_visualization
  layout_params: { headline_alignment, density_level, emphasis,
                   narrative_tension{...}, cognitive_load, ... }
}
```
The React renderer reads: `layout` (switch → component), `design_tokens` (→ tokens:
color/fonts/type), `background_layers`/`motion_css`/`svg_visualization`,
`layout_params` (alignment/density/tension).

---

## The ordered checklist (each step: wire → measure with renderer-diagnostics → gate)

### 1. LAYOUT FUNNEL — the #1 fix (fixes "placement is a mess")  ✅ DONE
Make every layout producer resolve to ONE canonical `layout` id.
- In the compiler, after `intent_engine.select_layout()` (and/or layout_hint),
  pass the result through `layout/canonical.normalize_layout()` so `slide.layout`
  is ALWAYS one of the 13 IDs the React `switch` handles.
- Add a hard assert/test: every compiled slide's `layout` ∈ canonical IDs.
- Delete `slide_composition` + `modern_layouts` as *render* inputs (keep only if
  they feed the canonical choice).
- **Result:** the renderer always lands on a real, correct layout component.
- **Gate:** `layout` subsystem utilization → 100%; 0 slides hit the `default` case.

> **Step 1 implemented (both ends):**
> - Backend `slide_compiler._compile_one`: added the canonical funnel —
>   `slide.layout = normalize_layout(kit or candidate.kit_id or slide.layout)`,
>   written to top-level `compiled_slide["layout"]` (was MISSING) + `source_slide`,
>   with a soft warning on any non-canonical result. Verified all 19 kits map to
>   canonical IDs.
> - Frontend `SlideRenderer.tsx`: added `case 'process'` (was hitting the
>   bullet-points default); all 13 canonical IDs now route to a real component.
> - **Likely root-cause fix:** compiled slides had no top-level `layout`, so the
>   frontend's `slide.layout || 'bullet-points'` was probably rendering EVERY
>   slide as bullet-points. Now each slide carries its real layout.
> - Minor follow-ups noted: `image-full` currently routes to TitleLayout (no
>   full-bleed image yet); team content folds to `grid-3` (metrics-style, not
>   the nicer TeamLayout). Address in a later content-fit pass.

### 2. DESIGN TOKENS — confirm color + fonts + type reach the renderer  ✅ DONE
- Verify `color_intelligence` palette → `design_tokens.accent/text_*`.
- Verify `_DIRECTION_FONTS` → `design_tokens.typography.body_font/headline_font`.
- Verify `content_bible.TYPE_SCALE` → `design_tokens.typography.type_scale`.
- **Gate:** typography + color subsystems → 100% (mostly already are).

> **Step 2 implemented:**
> - New `rendering_engine/typography_engine.py` — single source of truth for the
>   font pairing (was stranded in premium_renderer; the audit noted the file was
>   missing). Direction/palette → (heading, body, weight).
> - `slide_compiler`: emits `heading_font`/`body_font`/`heading_weight` into
>   `layout_params` AND `source_slide.layout_params`, derived from
>   `design_tokens.visual_direction` (or palette name).
> - `slide_uniqueness_engine`: added the 3 font keys to
>   `_PROTECTED_LAYOUT_PARAM_KEYS` so they survive the deck uniqueness rebuild.
> - Frontend `ScaledSlide.buildTokensFromSlide`: reads the fonts into
>   `tokens.typography`; `ensureGoogleFont()` injects the Google Fonts <link> so
>   the paired face actually loads (renderer already applies `--heading-font`).
> - **Root-cause fixed:** the React app was rendering every deck in Inter; the
>   pairing now reaches it. Verified end-to-end through the full pipeline
>   (earth_organic→Fraunces, obsidian_tech→Space Grotesk, default→Plus Jakarta).
> - Note: `tests/typography_lab.html` is a subset/older demo (Inter, Plus Jakarta,
>   Space Grotesk only); the code map is richer (adds Fraunces/Source Serif/Manrope).
>   Cosmetic doc drift only.

### 3. BACKGROUND — confirm layers + motion reach the renderer
- `style_families` / `background_intelligence` → `slide.background_layers` (+
  `background_motion_css`). The React `buildBackgroundCss` already handles
  solid/linear/radial/mesh/grid/edge-vignette.
- **Gate:** background subsystem → 100% (already strong).

### 4. LAYOUT_PARAMS — wire the read-but-unrendered fields  ◑ PARTLY DONE
Small CSS work inside `SlideRenderer.tsx`:
- `density_level` → content padding/gap.
- `narrative_tension.spacing_multiplier` → apply to padding (currently set, unused).
- `headline_alignment` → already partial; confirm.
- `emphasis` → which element gets visual weight.
- **Gate:** layout_params signals → rendered.

> **Step 4 progress:**
> - ✅ `density_level` + `spacing_multiplier` → now drive a computed `--pad-x` on
>   the slide container (sparse 84 / balanced 64 / dense 44 px × spacing_multiplier),
>   and all 12 layout roots use `px-[var(--pad-x,4rem)]` instead of a hardcoded
>   `px-16`. Density now visibly changes composition.
> - ✅ `headline_alignment` / `vertical_position` — already honored in the layouts
>   (TitleLayout etc. read `creative.headline_alignment`).
> - ☐ `emphasis` (which element gets visual weight) — still TODO.

### 5. VISUAL INTELLIGENCE — wire the valuable, DELETE the rest
- KEEP + wire: `contrast_repair` / `text_scrim` (real legibility wins on images).
- DELETE (prune): `cognitive_load`, `narrative_tension.animation_speed/suggested_entry`
  if they don't visibly help. Faithful = no orphan decisions.
- **Gate:** visual_intelligence subsystem → 100% (rendered or removed).

### 6. CONTENT POLISH — real icons + team photos
- Wire real icons (you already have `_ICONS`) instead of dots.
- Render `team.photo_url`.
- **Gate:** content subsystem → 100%.

### 7. THE GATE — make faithfulness permanent
- Turn `renderer-diagnostics.measureDeck()` into a CI/test gate:
  fail the build if deck utilization < target (e.g. 95–100%) on fixtures.
- Extend the `SIGNAL_REGISTRY` to cover the FULL produced surface (not just the
  current ~57), so the score reflects reality.
- **Result:** decisions can never silently stop reaching pixels again.

---

## What to DELETE (reduce surface = less to break)
- `presentation_solver` as a render input (keep as R&D only).
- `slide_composition` + `modern_layouts` as render inputs.
- The dead WebGL uniform path (`palettes.py`, `mesh_generator`, `brand_extractor`
  `to_shader_uniforms`, `saliency_map` PNG) IF the shipped shader doesn't use it.
- Two of the three competing spatial engines.

## Definition of done
`measureDeck()` reports ~100% on deterministic fixtures, every subsystem either
rendered or removed, a CI gate holding the line, and ONE renderer + ONE layout
contract. No new intelligence added — only wired, pruned, and tested.

## Honest scope
A few weeks of disciplined wiring + testing + deleting. It is assembly, not
invention. The hard creative work (the engines) is already done.
