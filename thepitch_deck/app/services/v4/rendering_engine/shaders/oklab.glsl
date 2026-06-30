// ═══════════════════════════════════════════════════════════════════
// OKLAB PERCEPTUAL COLOR SPACE - Shared Functions
// WebGL 1.0 / GLSL ES 2.0
// Björn Ottosson's exact matrices - MUST match design_resolver.py
// ═══════════════════════════════════════════════════════════════════

// Use highp for all matrix math to prevent banding artifacts
// These functions are #included in both full and present shaders

// ─── sRGB Gamma Correction ───────────────────────────────────────────
// Exact formula: c <= 0.04045 ? c/12.92 : pow((c+0.055)/1.055, 2.4)

highp vec3 srgbToLinear(highp vec3 c) {
    highp vec3 lo = c / 12.92;
    highp vec3 hi = pow((c + 0.055) / 1.055, vec3(2.4));
    return mix(lo, hi, step(vec3(0.04045), c));
}

highp vec3 linearToSrgb(highp vec3 c) {
    highp vec3 lo = c * 12.92;
    highp vec3 hi = 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055;
    return mix(lo, hi, step(vec3(0.0031308), c));
}

// ─── Linear sRGB to Oklab ────────────────────────────────────────────
// LMS cone response matrix from Björn Ottosson

highp vec3 linearToOklab(highp vec3 lin) {
    // Linear sRGB to LMS
    highp float l = 0.4122214708 * lin.r + 0.5363325363 * lin.g + 0.0514459929 * lin.b;
    highp float m = 0.2119034982 * lin.r + 0.6806995451 * lin.g + 0.1073969566 * lin.b;
    highp float s = 0.0883024619 * lin.r + 0.2817188376 * lin.g + 0.6299787005 * lin.b;
    
    // Cube root (handle negative values for out-of-gamut colors)
    highp float l_ = sign(l) * pow(abs(l), 1.0 / 3.0);
    highp float m_ = sign(m) * pow(abs(m), 1.0 / 3.0);
    highp float s_ = sign(s) * pow(abs(s), 1.0 / 3.0);
    
    // LMS to Oklab
    return vec3(
        0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    );
}

// ─── Oklab to Linear sRGB ────────────────────────────────────────────

highp vec3 oklabToLinear(highp vec3 lab) {
    // Oklab to LMS'
    highp float l_ = lab.x + 0.3963377774 * lab.y + 0.2158037573 * lab.z;
    highp float m_ = lab.x - 0.1055613458 * lab.y - 0.0638541728 * lab.z;
    highp float s_ = lab.x - 0.0894841775 * lab.y - 1.2914855480 * lab.z;
    
    // Cube
    highp float l = l_ * l_ * l_;
    highp float m = m_ * m_ * m_;
    highp float s = s_ * s_ * s_;
    
    // LMS to linear sRGB
    return vec3(
        +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    );
}

// ─── Composite Conversions ───────────────────────────────────────────

highp vec3 srgbToOklab(highp vec3 rgb) {
    return linearToOklab(srgbToLinear(rgb));
}

highp vec3 oklabToSrgb(highp vec3 lab) {
    return linearToSrgb(clamp(oklabToLinear(lab), 0.0, 1.0));
}

// ─── Oklab Interpolation ─────────────────────────────────────────────
// Interpolate in Oklab space, return sRGB

mediump vec3 oklabMix(mediump vec3 c1, mediump vec3 c2, float t) {
    highp vec3 lab1 = srgbToOklab(c1);
    highp vec3 lab2 = srgbToOklab(c2);
    highp vec3 mixed = mix(lab1, lab2, t);
    return oklabToSrgb(mixed);
}

// ─── Hue-Aware Interpolation ─────────────────────────────────────────
// Unwraps hue angle to avoid 360° discontinuity

mediump vec3 oklabMixHue(mediump vec3 c1, mediump vec3 c2, float t, float hueShift) {
    highp vec3 lab1 = srgbToOklab(c1);
    highp vec3 lab2 = srgbToOklab(c2);
    
    // Convert a,b to polar (chroma, hue)
    highp float C1 = length(lab1.yz);
    highp float C2 = length(lab2.yz);
    highp float h1 = atan(lab1.z, lab1.y);
    highp float h2 = atan(lab2.z, lab2.y);
    
    // Unwrap hue difference to take shorter path
    highp float dh = h2 - h1;
    if (dh > 3.14159265) dh -= 6.28318530;
    if (dh < -3.14159265) dh += 6.28318530;
    
    // Interpolate
    highp float L = mix(lab1.x, lab2.x, t);
    highp float C = mix(C1, C2, t);
    highp float h = h1 + dh * t + hueShift;
    
    // Back to Cartesian Oklab
    highp vec3 mixed = vec3(L, C * cos(h), C * sin(h));
    return oklabToSrgb(mixed);
}

// ─── Temperature Shift ───────────────────────────────────────────────
// Shift color temperature by adjusting a* and b* axes
// Positive kelvinOffset = warmer (more amber), negative = cooler (more blue)

highp vec3 oklabTemperatureShift(highp vec3 lab, float kelvinOffset) {
    // Approximate: warm shifts toward positive b*, cool toward negative
    // Scale factor tuned for ~100K steps being perceptible
    float shift = kelvinOffset * 0.0008;
    lab.z += shift;           // b* axis (yellow-blue)
    lab.y -= shift * 0.3;     // Slight a* compensation
    return lab;
}
