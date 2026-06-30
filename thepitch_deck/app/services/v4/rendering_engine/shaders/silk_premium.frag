// ═══════════════════════════════════════════════════════════════════════════
// SILK PREMIUM BACKGROUND SHADER
// Chronicle-quality organic gradient flows
// WebGL 1.0 / GLSL ES 2.0
// ═══════════════════════════════════════════════════════════════════════════

precision highp float;

uniform float u_time;
uniform vec2 u_resolution;
uniform vec3 u_color0;  // Primary base
uniform vec3 u_color1;  // Secondary  
uniform vec3 u_color2;  // Accent highlight
uniform vec3 u_color3;  // Deep shadow
uniform float u_flow;   // Flow direction 0-1 (0=vertical, 1=diagonal)

// ─── Simplex Noise ─────────────────────────────────────────────────────────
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

// ─── Fractal Brownian Motion (smooth organic shapes) ───────────────────────
float fbm(vec2 p, float t) {
    float f = 0.0;
    float amp = 0.5;
    float freq = 1.0;
    
    // 4 octaves for smooth, organic blobs
    f += amp * snoise(p * freq + t * 0.15); amp *= 0.5; freq *= 2.0;
    f += amp * snoise(p * freq - t * 0.12); amp *= 0.5; freq *= 2.0;
    f += amp * snoise(p * freq + t * 0.08); amp *= 0.5; freq *= 2.0;
    f += amp * snoise(p * freq - t * 0.05);
    
    return f;
}

// ─── Domain Warping (creates that flowing, silk look) ──────────────────────
vec2 warp(vec2 p, float t) {
    vec2 q = vec2(
        fbm(p + vec2(0.0, 0.0), t),
        fbm(p + vec2(5.2, 1.3), t)
    );
    
    vec2 r = vec2(
        fbm(p + 4.0 * q + vec2(1.7, 9.2), t * 0.8),
        fbm(p + 4.0 * q + vec2(8.3, 2.8), t * 0.8)
    );
    
    return p + 2.0 * r;
}

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    float aspect = u_resolution.x / u_resolution.y;
    
    // Correct for aspect ratio
    vec2 p = uv;
    p.x *= aspect;
    
    float t = u_time * 0.02;  // Slow, elegant motion
    
    // Apply domain warping for organic flow
    vec2 warped = warp(p * 0.8, t);
    
    // Large-scale flow pattern
    float flow = fbm(warped * 0.5, t * 0.5);
    
    // Medium detail
    float detail = fbm(warped * 1.2 + 3.0, t * 0.7) * 0.5;
    
    // Combine for final pattern
    float pattern = flow + detail;
    pattern = pattern * 0.5 + 0.5;  // Normalize to 0-1
    
    // Directional bias (top-light gradient like Chronicle)
    float verticalGrad = 1.0 - uv.y * 0.4;
    float diagonalGrad = 1.0 - (uv.x + uv.y) * 0.25;
    float gradBias = mix(verticalGrad, diagonalGrad, u_flow);
    
    pattern *= gradBias;
    
    // ═══ Color Mixing (the secret sauce) ═══════════════════════════════════
    
    // Start with base gradient
    vec3 col = mix(u_color3, u_color0, smoothstep(0.0, 0.6, pattern));
    
    // Add secondary color in mid-tones
    col = mix(col, u_color1, smoothstep(0.3, 0.7, pattern) * (1.0 - uv.y * 0.3));
    
    // Highlights in bright areas
    col = mix(col, u_color2, smoothstep(0.65, 0.95, pattern) * 0.4);
    
    // Soft highlight bloom at top
    float bloom = smoothstep(0.5, 0.0, uv.y) * smoothstep(0.4, 0.8, pattern);
    col = mix(col, u_color2, bloom * 0.15);
    
    // ═══ Final Polish ══════════════════════════════════════════════════════
    
    // Soft vignette
    float vig = 1.0 - smoothstep(0.4, 1.2, length((uv - 0.5) * vec2(1.3, 1.0)));
    col *= 0.9 + 0.1 * vig;
    
    // Subtle film grain
    float grain = fract(sin(dot(uv + t, vec2(12.9898, 78.233))) * 43758.5453);
    col += (grain - 0.5) * 0.012;
    
    // Ensure no clipping
    col = clamp(col, 0.0, 1.0);
    
    gl_FragColor = vec4(col, 1.0);
}
