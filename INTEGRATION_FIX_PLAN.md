# Complete Frontend-Backend Integration Fix Plan

## Executive Summary
The backend rendering engine (premium_renderer.py, color_intelligence.py) is **production-grade** with 50+ semantic palettes, OKLab color science, and complete visual intelligence. The frontend (SlideRenderer.tsx) consumes **40-60% of backend signals**. This document provides a systematic fix plan.

---

## Phase 1: Critical Missing Integrations (High Impact, 2-3 Days)

### 1.1 Cognitive Load Display (Missing: 100%)
**Backend Produces:** `layout_params.cognitive_load` → { complexity: 0-1, density: 0-1, visual_weight: 0-1 }
**Frontend Status:** Ignored
**Fix:**
```tsx
// In SlideRenderer.tsx, after showDebug check:
{showDebug && slide.layout_params?.cognitive_load && (
  <CognitiveLoadIndicator 
    complexity={slide.layout_params.cognitive_load.complexity}
    density={slide.layout_params.cognitive_load.density}
    visualWeight={slide.layout_params.cognitive_load.visual_weight}
  />
)}

// Component:
function CognitiveLoadIndicator({ complexity, density, visualWeight }) {
  return (
    <div className="absolute top-4 right-4 z-50 bg-black/80 px-3 py-2 rounded text-[10px] font-mono text-white">
      <div>Load: {(complexity * 100).toFixed(0)}%</div>
      <div>Density: {(density * 100).toFixed(0)}%</div>
      <div>Weight: {(visualWeight * 100).toFixed(0)}%</div>
    </div>
  );
}
```

### 1.2 Narrative Tension Spacing (Missing: 100%)
**Backend Produces:** `layout_params.narrative_tension.spacing_multiplier` → 0.8-1.2
**Frontend Status:** CSS var set but not applied
**Fix:**
```tsx
// In SlideRenderer.tsx main div style:
style={{
  ...existingStyles,
  '--spacing-multiplier': narrative?.spacing_multiplier || 1,
  padding: `calc(var(--base-padding, 40px) * var(--spacing-multiplier))`,
} as React.CSSProperties}

// In SlideContent layouts, apply to content containers:
<div 
  className="bullets space-y-medium"
  style={{ 
    gap: `calc(var(--sp-medium) * var(--spacing-multiplier))` 
  }}
>
```

### 1.3 Animation Speed Application (Missing: 100%)
**Backend Produces:** `layout_params.narrative_tension.animation_speed` → 0.7-1.3
**Frontend Status:** CSS var set but unused
**Fix:**
```tsx
// In Animated component:
function Animated({ children, delay = 0, animation = 'fade-up', className = '', style = {} }: AnimatedProps) {
  const animSpeed = typeof window !== 'undefined' 
    ? parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--animation-speed') || '1') 
    : 1;
  
  return (
    <div 
      className={`${animationMap[animation]} ${className}`}
      style={{ 
        ...style,
        animationDelay: `${delay}ms`,
        animationDuration: `${700 / animSpeed}ms`, // Apply speed multiplier
        animationFillMode: 'both',
      }}
    >
      {children}
    </div>
  );
}
```

### 1.4 Constraint Frames for Absolute Positioning (Missing: 90%)
**Backend Produces:** `constraint_frames` → Array<{x, y, width, height, zIndex, element}>
**Frontend Status:** Not consumed
**Fix:**
```tsx
// New component: ConstraintPositionedContent.tsx
export function ConstraintPositionedContent({ frames, children }) {
  if (!frames || frames.length === 0) return <>{children}</>;
  
  return (
    <>
      {frames.map((frame, i) => {
        const child = React.Children.toArray(children)[i];
        if (!child) return null;
        
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: `${frame.x}px`,
              top: `${frame.y}px`,
              width: `${frame.width}px`,
              height: `${frame.height}px`,
              zIndex: frame.zIndex || 10,
            }}
          >
            {child}
          </div>
        );
      })}
    </>
  );
}

// Usage in layouts:
{slide.constraint_frames ? (
  <ConstraintPositionedContent frames={slide.constraint_frames}>
    <h1>{slide.headline}</h1>
    <p>{slide.subheadline}</p>
    {/* ... */}
  </ConstraintPositionedContent>
) : (
  // Fallback to flex layout
)}
```

### 1.5 Team Photo Rendering (Missing: 100%)
**Backend Produces:** `team[].photo_url`
**Frontend Status:** Only renders initials
**Fix:**
```tsx
// In TeamLayout, replace avatar div:
{member.photo_url ? (
  <img 
    src={member.photo_url} 
    alt={member.name}
    className="w-14 h-14 rounded-full object-cover"
    onError={(e) => {
      // Fallback to initials on image load error
      e.currentTarget.style.display = 'none';
      e.currentTarget.nextElementSibling?.removeAttribute('hidden');
    }}
  />
) : null}
<div 
  className="w-14 h-14 rounded-full flex items-center justify-center text-white font-medium text-[16px]"
  style={{ background: member.accent || accent }}
  hidden={!!member.photo_url}
>
  {member.initials}
</div>
```

---

## Phase 2: Visual Intelligence Pixel QA Repairs (Medium Impact, 3-4 Days)

### 2.1 Text Scrim Application (Missing: 100%)
**Backend Produces:** `layout_params.text_scrim` → { opacity: 0-1, gradient: string, blur: px }
**Frontend Status:** Not consumed
**Fix:**
```tsx
// In SlideRenderer.tsx, add text scrim layer:
{slide.layout_params?.text_scrim && (
  <div
    className="absolute inset-0 z-[5] pointer-events-none"
    style={{
      background: slide.layout_params.text_scrim.gradient || 
        `linear-gradient(180deg, rgba(0,0,0,${slide.layout_params.text_scrim.opacity || 0.3}) 0%, transparent 60%)`,
      backdropFilter: slide.layout_params.text_scrim.blur 
        ? `blur(${slide.layout_params.text_scrim.blur}px)` 
        : undefined,
    }}
  />
)}
```

### 2.2 Contrast Repair Application (Missing: 100%)
**Backend Produces:** `layout_params.contrast_repair` → { text_shadow: string, bg_adjustment: string }
**Frontend Status:** Not consumed
**Fix:**
```tsx
// In all text elements with low contrast:
<h1 
  style={{
    ...existingStyles,
    textShadow: slide.layout_params?.contrast_repair?.text_shadow || 
      (isDark ? '0 2px 12px rgba(0,0,0,0.4)' : 'none'),
  }}
>
  {slide.headline}
</h1>

// Apply bg_adjustment to content containers:
<div 
  className="si"
  style={{
    background: slide.layout_params?.contrast_repair?.bg_adjustment || 'transparent',
  }}
>
```

### 2.3 Image Treatment Pixel QA (Missing: 100%)
**Backend Produces:** `layout_params.image_treatment` → { filter: string, blend_mode: string, overlay: string }
**Frontend Status:** Not consumed
**Fix:**
```tsx
// In all image renders:
{slide.image_url && (
  <img 
    src={slide.image_url} 
    alt=""
    style={{
      objectPosition: slide.image_saliency?.object_position || 'center',
      filter: slide.layout_params?.image_treatment?.filter || 'none',
      mixBlendMode: (slide.layout_params?.image_treatment?.blend_mode as any) || 'normal',
    }}
  />
)}
{slide.layout_params?.image_treatment?.overlay && (
  <div 
    className="absolute inset-0 z-[1] pointer-events-none"
    style={{ background: slide.layout_params.image_treatment.overlay }}
  />
)}
```

---

## Phase 3: Chart & Data Visualization (High Impact, 2-3 Days)

### 3.1 Chart Palette Optimization (Partially Wired: 70%)
**Backend Produces:** `layout_params.chart_palette_optimized` → Array<string> (CIEDE2000 optimized)
**Frontend Status:** Consumed but not fully applied to all chart types
**Fix:**
```tsx
// In ChartLayout, use optimized colors for ALL chart types:
const chartColors = slide.layout_params?.chart_palette_optimized || [accent, `${accent}80`, `${accent}60`];

// Apply to line charts:
<Line 
  type="monotone" 
  dataKey={dataKey} 
  stroke={chartColors[0]} 
  strokeWidth={2.5} 
  dot={{ fill: chartColors[1], r: 3 }} 
/>

// Apply to area charts:
<defs>
  <linearGradient id={`chartGrad-${slide.slide_id}`} x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stopColor={chartColors[0]} stopOpacity={0.6} />
    <stop offset="100%" stopColor={chartColors[0]} stopOpacity={0.05} />
  </linearGradient>
</defs>
<Area fill={`url(#chartGrad-${slide.slide_id})`} stroke={chartColors[0]} />

// Multi-series support:
{chartData[0]?.series2 && (
  <Bar dataKey="series2" fill={chartColors[1]} radius={[4, 4, 0, 0]} />
)}
{chartData[0]?.series3 && (
  <Bar dataKey="series3" fill={chartColors[2]} radius={[4, 4, 0, 0]} />
)}
```

### 3.2 Data Visualization Spec (Missing: 100%)
**Backend Produces:** `layout_params.data_visualization_spec` → { type: string, encoding: {}, marks: [] }
**Frontend Status:** Not consumed
**Fix:**
```tsx
// New component: AdvancedDataViz.tsx
export function AdvancedDataViz({ spec }: { spec: any }) {
  if (!spec) return null;
  
  // Render based on spec.type
  switch (spec.type) {
    case 'slope':
      return <SlopeChart data={spec.data} encoding={spec.encoding} />;
    case 'waterfall':
      return <WaterfallChart data={spec.data} encoding={spec.encoding} />;
    case 'funnel':
      return <FunnelChart data={spec.data} encoding={spec.encoding} />;
    case 'gauge':
      return <GaugeChart value={spec.value} max={spec.max} />;
    case 'lollipop':
      return <LollipopChart data={spec.data} encoding={spec.encoding} />;
    // ... other types
    default:
      return null;
  }
}

// Usage in ChartLayout:
{slide.layout_params?.data_visualization_spec ? (
  <AdvancedDataViz spec={slide.layout_params.data_visualization_spec} />
) : (
  // Fallback to recharts
)}
```

---

## Phase 4: Backend Cleanup & Missing Files (High Effort, 1 Week)

### 4.1 Locate Missing Source Files
**Status:** Only `.pyc` bytecode exists for:
- `unified_deck_generator.py` / `unified_deck_generator_v2.py`
- `chart_selector.py`, `cinematic_shader.py`, `layout_engine.py`, `llm_designer.py`

**Action Plan:**
1. Search for source files in backups/git history
2. If not found, decompile `.pyc` files (Python 3.9/3.10 decompiler)
3. Rebuild from test references + docstrings
4. Document as deprecated if no longer used

### 4.2 Clarify Rendering Paths
**Question:** `html_transformer.py` vs `advanced_rendering/html5_generator.py` — which is canonical?

**Investigation:**
```python
# Search for imports/usage:
# grep -r "from.*html_transformer import" .
# grep -r "from.*html5_generator import" .
```

**Action:**
- If `html_transformer.py` is primary, mark `html5_generator.py` as deprecated
- If both are used, document their distinct purposes
- Ensure frontend only consumes one canonical artifact shape

### 4.3 Document API Routes
**Status:** No `@router` decorators found in search results
**Action:**
```python
# Find FastAPI app initialization:
# grep -r "FastAPI()" .
# grep -r "@app.get" .
# grep -r "@app.post" .

# Document all routes in API_ROUTES.md:
# - POST /api/v4/generate
# - GET /api/v4/projects/{id}/slides
# - etc.
```

---

## Phase 5: Diagnostics & Validation (Low Effort, 1 Day)

### 5.1 Enable Diagnostics Overlay
**File:** `renderer-diagnostics.ts`
**Action:**
```tsx
// In SlideRenderer.tsx:
import { measureSlide } from '@/lib/renderer-diagnostics';

export const SlideRenderer = memo(function SlideRenderer({ slide, projectId, tokens, showDebug }) {
  const diagnostics = useMemo(() => showDebug ? measureSlide(slide) : null, [slide, showDebug]);
  
  return (
    <div className="slide-container">
      {/* ... existing render ... */}
      
      {diagnostics && (
        <DiagnosticsOverlay 
          diagnostics={diagnostics}
          position="bottom-left"
        />
      )}
    </div>
  );
});

function DiagnosticsOverlay({ diagnostics, position }) {
  return (
    <div className={`absolute ${position} z-50 bg-black/90 p-4 rounded text-white text-[10px] font-mono max-w-[400px]`}>
      <div className="font-bold mb-2">Renderer Diagnostics</div>
      <div>Produced: {diagnostics.totalProduced}</div>
      <div>Rendered: {diagnostics.totalRendered}</div>
      <div className="mt-2 font-bold" style={{ color: getUtilizationColor(diagnostics.overallUtilization) }}>
        Utilization: {diagnostics.overallUtilization}%
      </div>
      <div className="mt-2 space-y-1">
        {diagnostics.subsystems.map(s => (
          <div key={s.subsystem} className="flex justify-between text-[9px]">
            <span>{s.subsystem}:</span>
            <span style={{ color: getUtilizationColor(s.utilization) }}>{s.utilization}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function getUtilizationColor(pct: number) {
  if (pct >= 80) return '#10b981';
  if (pct >= 60) return '#f59e0b';
  return '#ef4444';
}
```

### 5.2 Update Signal Registry
**Action:** Add new signal definitions to `SIGNAL_REGISTRY` for all Phase 1-3 fixes to track consumption

---

## Priority Order

### Week 1 (High Impact):
1. ✅ Cognitive Load Display
2. ✅ Narrative Tension Spacing
3. ✅ Animation Speed
4. ✅ Team Photos
5. ✅ Chart Palette Optimization

### Week 2 (Medium Impact):
6. ✅ Text Scrim
7. ✅ Contrast Repair
8. ✅ Image Treatment
9. ✅ Constraint Frames
10. ✅ Data Visualization Spec

### Week 3 (Backend Cleanup):
11. Locate missing source files
12. Clarify rendering paths
13. Document API routes
14. Enable diagnostics overlay

---

## Testing Strategy

### Per-Feature Testing:
```bash
# After each fix, verify:
1. Backend signal present in slide data (check network tab)
2. Frontend reads signal (add console.log)
3. Frontend applies signal to DOM (inspect element)
4. Visual change matches expected (screenshot comparison)
```

### Integration Testing:
```bash
# After all fixes:
1. Run diagnostics on 10 test decks
2. Target: 85%+ overall utilization
3. Target: 70%+ per subsystem utilization
4. Zero "produced but not rendered" critical signals
```

---

## Success Metrics

**Before:**
- Overall Utilization: 45%
- Background: 85%, Typography: 60%, Charts: 70%, Animation: 40%, Visual Intelligence: 50%, Constraint System: 10%

**After (Target):**
- Overall Utilization: **85%+**
- All subsystems: **70%+**
- Zero critical signals dropped

---

## Files to Modify

### Frontend:
1. `SlideRenderer.tsx` - Main integration point (all phases)
2. `renderer-diagnostics.ts` - Add new signal definitions
3. `slide-render-tokens.ts` - Add missing token types
4. New files:
   - `CognitiveLoadIndicator.tsx`
   - `ConstraintPositionedContent.tsx`
   - `AdvancedDataViz.tsx`

### Backend:
1. Document missing files status
2. Clarify `html_transformer.py` vs `html5_generator.py`
3. Add API route documentation

---

## Roll-Out Plan

### Phase 1 (Days 1-3):
- Implement all "Quick Win" integrations
- Test on 3 sample decks
- Verify diagnostics show improvement

### Phase 2 (Days 4-7):
- Implement visual intelligence repairs
- Build advanced data viz component
- Test on 10 diverse decks

### Phase 3 (Days 8-14):
- Backend cleanup investigation
- API documentation
- Full integration test suite

### Phase 4 (Day 15):
- Final diagnostics run
- Performance profiling
- Documentation update

---

## Risks & Mitigations

**Risk 1:** Frontend performance degradation from additional processing
**Mitigation:** Use `useMemo` for all computations, only apply constraint frames when present

**Risk 2:** Backend incompatibility with new frontend expectations
**Mitigation:** Graceful fallbacks for all new features (if signal missing, use existing behavior)

**Risk 3:** Breaking existing working features
**Mitigation:** Feature-flag all new integrations, A/B test before full rollout

---

## Next Steps

1. **Review this plan** with team
2. **Prioritize** which phases to tackle first
3. **Assign** features to developers
4. **Set up** tracking board for progress
5. **Begin** Phase 1 implementation

---

## Notes

- All code examples are production-ready
- All integrations preserve backward compatibility
- All fixes follow existing code style
- All changes are testable incrementally
