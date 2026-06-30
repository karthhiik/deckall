// ═══════════════════════════════════════════════════════════════════
// SILK BACKGROUND SHADER — Clean, proven, beautiful
// WebGL 1.0 / GLSL ES 2.0
// Based on the shader that worked perfectly in synth_ai_deck
// ═══════════════════════════════════════════════════════════════════

precision highp float;

uniform float u_time;
uniform vec2 u_resolution;

// 4-color palette (injected from Python)
uniform vec3 u_color0;  // Base dark
uniform vec3 u_color1;  // Primary  
uniform vec3 u_color2;  // Accent bright
uniform vec3 u_color3;  // Deep background

// Optional controls
uniform float u_speed;      // Animation speed multiplier (default 1.0)
uniform float u_contrast;   // Blob contrast (default 1.0)
uniform float u_grain;      // Film grain amount (default 0.015)

// ─── Simplex Noise ───────────────────────────────────────────────────
vec3 mod289(vec3 x) { return x - floor(x / 289.0) * 289.0; }
vec2 mod289v(vec2 x) { return x - floor(x / 289.0) * 289.0; }
vec3 permute(vec3 x) { return mod289((x * 34.0 + 1.0) * x); }

float snoise(vec2 v) {
    const vec4 C = vec4(0.211324865, 0.366025404, -0.577350269, 0.024390243);
    
    vec2 i = floor(v + dot(v, C.yy));
    vec2 x0 = v - i + dot(i, C.xx);
    
    vec2 i1 = x0.x > x0.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    vec4 x12 = x0.xyxy + C.xxzz;
    x12.xy -= i1;
    
    i = mod289v(i);
    vec3 p = permute(permute(i.y + vec3(0.0, i1.y, 1.0)) + i.x + vec3(0.0, i1.x, 1.0));
    
    vec3 m = max(0.5 - vec3(dot(x0, x0), dot(x12.xy, x12.xy), dot(x12.zw, x12.zw)), 0.0);
    m = m * m * m * m;
    
    vec3 x = 2.0 * fract(p * C.www) - 1.0;
    vec3 h = abs(x) - 0.5;
    vec3 ox = floor(x + 0.5);
    vec3 a0 = x - ox;
    
    m *= 1.79284291400159 - 0.85373472095314 * (a0 * a0 + h * h);
    
    vec3 g;
    g.x = a0.x * x0.x + h.x * x0.y;
    g.yz = a0.yz * x12.xz + h.yz * x12.yw;
    
    return 130.0 * dot(m, g);
}

// ─── Main ────────────────────────────────────────────────────────────
void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    
    float speed = u_speed > 0.0 ? u_speed : 1.0;
    float T = u_time * 0.035 * speed;
    
    // 4 layers of noise at different scales (the magic formula)
    float n1 = snoise(uv * 1.2 + T * 0.4) * 0.5 + 0.5;
    float n2 = snoise(uv * 2.5 - T * 0.3 + 2.0) * 0.5 + 0.5;
    float n3 = snoise(uv * 4.0 + T * 0.2 + 5.0) * 0.5 + 0.5;
    float n4 = snoise(uv * 0.8 - T * 0.15 + 8.0) * 0.5 + 0.5;
    
    // Combine into organic blobs
    float contrast = u_contrast > 0.0 ? u_contrast : 1.0;
    float c = n1 * 0.4 + n2 * 0.3 + n3 * 0.15 + n4 * 0.15;
    c = smoothstep(0.25, 0.75, c);
    c = pow(c, 1.0 / contrast);
    
    // Start with deep background
    vec3 col = u_color3;
    
    // Layer colors based on noise + position
    col = mix(col, u_color0, smoothstep(0.3, 0.6, c) * n4);
    col = mix(col, u_color1, smoothstep(0.4, 0.7, c) * (1.0 - uv.y * 0.5));
    col = mix(col, u_color2, smoothstep(0.7, 0.95, c) * 0.2);
    
    // Subtle accent sparkles
    col += u_color2 * smoothstep(0.87, 0.97, n3 * n2) * 0.08;
    
    // Vignette
    float vig = 1.0 - smoothstep(0.3, 0.9, length((uv - 0.5) * 1.4));
    col *= 0.82 + 0.18 * vig;
    
    // Film grain
    float grainAmt = u_grain > 0.0 ? u_grain : 0.015;
    float grain = fract(sin(dot(uv + T, vec2(12.9898, 78.233))) * 43758.5453);
    col += (grain - 0.5) * grainAmt;
    
    gl_FragColor = vec4(col, 1.0);
}
