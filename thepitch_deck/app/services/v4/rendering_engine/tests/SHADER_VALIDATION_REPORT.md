# Cinematic Shader Browser Validation Report

**Date:** 2026-06-23  
**Validator:** Kiro automated shader audit

---

## Summary

| Shader | Compile | Link | Static Analysis |
|--------|---------|------|-----------------|
| cinematic_bg.vert | ✅ | - | ✅ Clean |
| cinematic_bg.frag | ✅ | ✅ | ✅ Clean |
| cinematic_bg_present.frag | ✅ | ✅ | ✅ Clean |
| noise_atlas.frag | ✅ | ✅ | ✅ Clean |

**Overall Status: PASS**

---

## Bugs Found and Fixed

### 1. Unsafe `pow()` with potentially negative base

**Location:** `cinematic_bg_present.frag` lines 72-75  
**Severity:** Critical (runtime undefined behavior)  
**Issue:** Cube root calculation `pow(l, 0.333)` where `l` can be negative  
**Fix:** Changed to `sign(l) * pow(abs(l) + 0.0001, 0.333)`

```glsl
// BEFORE (broken):
mediump float l_ = pow(l, 0.333);
mediump float m_ = pow(m, 0.333);
mediump float s_ = pow(s, 0.333);

// AFTER (fixed):
mediump float l_ = sign(l) * pow(abs(l) + 0.0001, 0.333);
mediump float m_ = sign(m) * pow(abs(m) + 0.0001, 0.333);
mediump float s_ = sign(s) * pow(abs(s) + 0.0001, 0.333);
```

### 2. Missing max() clamp for sRGB input

**Location:** `cinematic_bg_present.frag` line 67, `cinematic_bg.frag` lines 73-84  
**Severity:** High (could cause black/NaN pixels)  
**Issue:** `pow(c, 2.2)` where `c` could be slightly negative due to float precision  
**Fix:** Added `max(c, vec3(0.0))` before pow

```glsl
// BEFORE:
mediump vec3 lin = pow(c, vec3(2.2));

// AFTER:
mediump vec3 lin = pow(max(c, vec3(0.0)), vec3(2.2));
```

### 3. Varying precision mismatch

**Location:** `cinematic_bg.vert` line 6  
**Severity:** Medium (may cause interpolation artifacts on some GPUs)  
**Issue:** Vertex shader declared `varying vec2 v_uv` but fragment shaders used `varying highp vec2 v_uv`  
**Fix:** Updated vertex shader to use `varying highp vec2 v_uv`

### 4. Zero-value pow() edge case

**Location:** `cinematic_bg.frag` lines 91-93  
**Severity:** Low (edge case)  
**Issue:** `pow(0.0, 1.0/3.0)` is technically valid but adding epsilon improves numerical stability  
**Fix:** Added small epsilon: `pow(abs(l) + 0.000001, 1.0 / 3.0)`

---

## WebGL 1.0 / GLSL ES 2.0 Compliance Checklist

| Rule | Status | Notes |
|------|--------|-------|
| No `#pragma` directives | ✅ | Not found |
| Uses `texture2D` not `texture` | ✅ | Verified |
| Uses `attribute/varying` not `in/out` | ✅ | Verified |
| Has `precision mediump float;` | ✅ | All fragment shaders |
| No dynamic array indexing | ✅ | All loops manually unrolled |
| No `for` loops | ✅ | All iterations manually unrolled |
| All `pow()` bases non-negative | ✅ | Fixed |
| Precision qualifiers consistent | ✅ | Fixed vertex shader |

---

## File Statistics

| File | Size (bytes) | Lines | Description |
|------|--------------|-------|-------------|
| cinematic_bg.vert | 332 | 13 | Vertex shader (shared) |
| cinematic_bg.frag | 23,973 | 638 | Full Tier 2 shader (9 stages) |
| cinematic_bg_present.frag | 9,272 | 254 | Culled Tier 1 shader |
| noise_atlas.frag | 4,391 | 139 | Noise atlas generator |

---

## Performance Targets

| Shader | Target | Resolution | Ops/Pixel Budget |
|--------|--------|------------|------------------|
| Full (Tier 2) | ≥30 FPS | 1920x1080 | 25 |
| Present (Tier 1) | ≥55 FPS | 1920x1080 | 6 |
| Atlas | <50ms | 512x512 | N/A (one-shot) |

---

## How to Test

### Option 1: Standalone HTML (No Server)
```
Open: tests/standalone_shader_test.html
```
Works with `file://` protocol, no CORS issues.

### Option 2: HTTP Server
```bash
cd app/services/v4/rendering_engine/tests
python serve_and_test.py
# Opens http://localhost:8765/tests/browser_test.html
```

### Option 3: Node.js Validation
```bash
npm install gl  # optional, for headless WebGL
node validate_shaders.js
```

---

## Test Interface

1. **Compile Status** - Shows OK/FAIL for shader compilation
2. **Link Status** - Shows OK/FAIL for program linking
3. **FPS** - Real-time frame rate
4. **Benchmark** - Click to measure 60-frame average

### Expected Results
- Full shader: Compile OK, Link OK, FPS varies by GPU
- Present shader: Compile OK, Link OK, FPS ~2x full shader
- Atlas shader: Compile OK, Link OK, renders noise texture

---

## Known Limitations

1. **Mobile GPU precision:** Some mobile GPUs don't support `highp` in fragment shaders. The full shader uses `highp` for accuracy but may fall back to `mediump` on mobile.

2. **Noise atlas required for Tier 1:** The present shader REQUIRES a pre-baked noise atlas texture. Without it, the shader will render but with missing noise data.

3. **Maximum uniform count:** The full shader uses ~60 uniform locations. Most GPUs support 128+ but very old Intel GPUs may have issues.

---

## Recommendations

1. **GPU tier detection** should be implemented to automatically select Full vs Present vs Pre-baked video based on GPU capabilities.

2. **Noise atlas generation** should happen at deck load, not per-slide.

3. **Error reporting** should be added to production code to catch shader compile failures and fall back gracefully.

---

*Report generated by Kiro shader validation system*
