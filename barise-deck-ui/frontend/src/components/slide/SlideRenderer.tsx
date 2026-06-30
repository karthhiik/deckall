/**
 * ═══════════════════════════════════════════════════════════════════
 * SLIDE RENDERER V2 — Premium Production-Grade Renderer
 * 
 * Consumes the COMPLETE token system from unified_deck_generator_v2.py:
 * 
 *  1. WebGL Shaders (nebula, flowing, prismatic, wash, aurora)
 *  2. SVG Textures (mesh, aurora, smoke, silk, topography)
 *  3. Background Layers (gradients, meshes, grids, noise, vignette)
 *  4. Narrative Tension (type scale boost, saturation, spacing)
 *  5. Golden Ratio Composition (headline_top_pct, content_max_width_pct)
 *  6. Cognitive Load Display (optional debug overlay)
 *  7. Film Grain + Vignette
 *  8. Entry Animations (fade-up, slide-in, zoom, scale-pop)
 *  9. Typography System (heading_font, body_font, sizes)
 * 10. Color Intelligence (50+ palettes, CIEDE2000 optimized charts)
 * 
 * ═══════════════════════════════════════════════════════════════════
 */

import React, { useEffect, useRef, memo, useMemo, useState } from "react";
import type { SlideDTO } from "@/mocks/data";
import type { SlideRenderTokens, ShaderConfig, BackgroundLayer } from "@/lib/slide-render-tokens";
import { mergeSlideTokens } from "@/lib/slide-render-tokens";
import { BarChart, Bar, XAxis, ResponsiveContainer, Tooltip, LineChart, Line, AreaChart, Area } from "recharts";
import { Check, X, ArrowRight, Quote, Users, TrendingUp, Calendar, Table2 } from "lucide-react";
import { CognitiveLoadIndicator } from "./CognitiveLoadIndicator";
import { ConstraintFrame } from "./layers/ConstraintFrame";
import { ChartViz } from "./viz/ChartViz";
import { MetricCard } from "./viz/MetricCard";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8003";

// ═══════════════════════════════════════════════════════════════════
// MAIN EXPORT
// ═══════════════════════════════════════════════════════════════════

interface SlideRendererProps {
  slide: SlideDTO;
  projectId?: string;
  tokens?: Partial<SlideRenderTokens>;
  showDebug?: boolean;
}

export const SlideRenderer = memo(function SlideRenderer({ 
  slide, 
  projectId, 
  tokens: rawTokens,
  showDebug = false,
}: SlideRendererProps) {
  // Merge tokens with defaults
  const tokens = useMemo(() => mergeSlideTokens(rawTokens), [rawTokens]);
  
  // Extract from legacy slide data if tokens not provided
  const {
    accent,
    text_primary: textPrimary,
    text_secondary: textSecondary,
    text_muted: textMuted,
    flat_bg: flatBg,
    is_dark: isDark,
    use_webgl: useWebgl,
    grain_opacity: grainOpacity,
    vignette_strength: vignetteStrength,
    narrative,
    golden,
    typography,
    animation,
    shader,
    background_layers: bgLayers,
  } = tokens;
  
  // Build background CSS
  const backgroundCss = useMemo(() => {
    const layers = bgLayers || slide.background_layers || [];
    return buildBackgroundCss(layers, flatBg, isDark);
  }, [bgLayers, slide.background_layers, flatBg, isDark]);
  
  // Compute tension-adjusted values
  const headlineSize = Math.round((typography?.headline_size || 56) * (narrative?.type_scale_boost || 1));
  const bodySize = Math.round((typography?.body_size || 24) * (narrative?.type_scale_boost || 1) * 0.85);
  const staggerMs = Math.round((animation?.stagger_ms || 80) / (narrative?.animation_speed || 1));
  const entryAnimation = animation?.suggested_entry || narrative?.suggested_entry || 'fade-up';
  
  // Golden ratio positioning
  const contentMaxWidth = `${(golden?.content_max_width_pct || 0.618) * 100}%`;
  const headlineTop = `${(golden?.headline_top_pct || 0.236) * 100}%`;
  
  // Extract layout params for Phase 1 integrations
  const layoutParams = (slide as any).layout_params || {};
  const cognitiveLoad = layoutParams.cognitive_load;
  const spacingMultiplier = narrative?.spacing_multiplier || layoutParams.narrative_tension?.spacing_multiplier || 1;
  const animationSpeed = narrative?.animation_speed || layoutParams.narrative_tension?.animation_speed || 1;

  // Density-driven horizontal padding (Integration Step 4). Sparse breathes,
  // dense tightens; scaled by the narrative spacing_multiplier. Consumed by the
  // layout roots via `px-[var(--pad-x)]` so density actually changes the
  // composition instead of being computed and ignored.
  const densityLevel = String(
    tokens.creative?.density_target || layoutParams.density_level || 'balanced'
  ).toLowerCase();
  const basePadX = densityLevel === 'sparse' ? 84 : densityLevel === 'dense' ? 44 : 64;
  const padX = Math.max(32, Math.round(basePadX * (spacingMultiplier || 1)));
  
  return (
    <div
      className="slide-container relative w-[960px] h-[540px] overflow-hidden"
      style={{
        background: backgroundCss,
        fontFamily: `'${typography?.body_font || 'Inter'}', system-ui, sans-serif`,
        '--accent': accent,
        '--text-primary': textPrimary,
        '--text-secondary': textSecondary,
        '--text-muted': textMuted,
        '--heading-font': `'${typography?.heading_font || 'Inter'}', system-ui, sans-serif`,
        '--headline-size': `${headlineSize}px`,
        '--body-size': `${bodySize}px`,
        '--stagger': `${staggerMs}ms`,
        '--entry-anim': entryAnimation,
        '--content-max-width': contentMaxWidth,
        '--easing': animation?.easing || 'cubic-bezier(0.16, 1, 0.3, 1)',
        '--spacing-multiplier': spacingMultiplier,
        '--animation-speed': animationSpeed,
        '--pad-x': `${padX}px`,
      } as React.CSSProperties}
    >
      {/* WebGL Shader Background */}
      {useWebgl && shader?.enabled && (
        <WebGLShaderCanvas shader={shader} />
      )}
      
      {/* SVG Texture Background (for non-WebGL slides) */}
      {tokens.use_svg_texture && tokens.texture?.enabled && tokens.texture.html && (
        <div 
          className="absolute inset-0 z-[1] pointer-events-none"
          dangerouslySetInnerHTML={{ __html: tokens.texture.html }}
        />
      )}

      {/* Background Motion CSS (from background_intelligence) */}
      {slide.background_motion_css && (
        <style dangerouslySetInnerHTML={{ __html: slide.background_motion_css }} />
      )}

      {/* Industry Texture (fintech ledger, AI circuits, etc.) */}
      {slide.industry_texture?.css_pattern && (
        <div
          className="absolute inset-0 z-[1] pointer-events-none"
          style={{
            backgroundImage: slide.industry_texture.css_pattern,
            backgroundSize: slide.industry_texture.size || "24px 24px",
            opacity: slide.industry_texture.opacity || 0.03,
          }}
          aria-hidden="true"
        />
      )}

      {/* Premium atmosphere — depth + accent glow + vignette (every slide) */}
      <div
        className="absolute inset-0 z-[2] pointer-events-none"
        style={{ background: buildAtmosphere(accent, tokens.creative?.accent_placement, isDark) }}
        aria-hidden="true"
      />

      {/* Atmospheric Element (decorative SVG accents) */}
      {slide.atmospheric_element?.svg && (
        <AtmosphericLayer element={slide.atmospheric_element} />
      )}

      {/* SVG Visualization (premium pre-rendered charts) */}
      {slide.svg_visualization && (
        <div
          className="absolute inset-0 z-[5] flex items-center justify-center pointer-events-none"
          style={{ padding: "12% 8% 8%" }}
          dangerouslySetInnerHTML={{ __html: slide.svg_visualization }}
        />
      )}
      
      {/* Content Layer */}
      <div className="relative z-10 w-full h-full">
        <SlideContent 
          slide={slide} 
          tokens={tokens}
          headlineSize={headlineSize}
          bodySize={bodySize}
          staggerMs={staggerMs}
          entryAnimation={entryAnimation}
          projectId={projectId}
        />
      </div>
      
      {/* Film Grain */}
      {grainOpacity > 0 && (
        <div 
          className="absolute inset-0 z-20 pointer-events-none mix-blend-overlay"
          style={{
            opacity: grainOpacity,
            backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")`,
          }}
        />
      )}
      
      {/* Vignette */}
      {vignetteStrength > 0 && (
        <div 
          className="absolute inset-0 z-20 pointer-events-none"
          style={{
            background: `radial-gradient(ellipse at center, transparent 0%, rgba(0,0,0,${vignetteStrength}) 100%)`,
          }}
        />
      )}
      
      {/* Slide Number */}
      <div 
        className="absolute bottom-5 right-8 z-30 text-[11px] font-mono"
        style={{ color: textMuted }}
      >
        {String((slide.index ?? 0) + 1).padStart(2, "0")}
      </div>
      
      {/* Cognitive Load Indicator (Phase 1.1) */}
      {showDebug && cognitiveLoad && (
        <CognitiveLoadIndicator 
          complexity={cognitiveLoad.complexity}
          density={cognitiveLoad.density}
          visualWeight={cognitiveLoad.visual_weight || cognitiveLoad.visualWeight}
        />
      )}
      
      {/* Text Scrim for better legibility (Phase 2.1) */}
      {layoutParams.text_scrim && (
        <div
          className="absolute inset-0 z-[5] pointer-events-none"
          style={{
            background: layoutParams.text_scrim.gradient || 
              `linear-gradient(180deg, rgba(0,0,0,${layoutParams.text_scrim.opacity || 0.3}) 0%, transparent 60%)`,
            backdropFilter: layoutParams.text_scrim.blur 
              ? `blur(${layoutParams.text_scrim.blur}px)` 
              : undefined,
          }}
        />
      )}
      
      {/* Debug Overlay */}
      {showDebug && <DebugOverlay tokens={tokens} />}
    </div>
  );
});


// ═══════════════════════════════════════════════════════════════════
// WEBGL SHADER CANVAS
// ═══════════════════════════════════════════════════════════════════

const VERTEX_SHADER = `attribute vec2 a_pos;void main(){gl_Position=vec4(a_pos,0,1);}`;

const NOISE_PREFIX = `precision highp float;
uniform float u_time;
uniform vec2 u_res;
uniform vec3 u_c0,u_c1,u_c2,u_c3;
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}
vec2 mod289v2(vec2 x){return x-floor(x*(1./289.))*289.;}
vec3 permute(vec3 x){return mod289((x*34.+1.)*x);}
float snoise(vec2 v){
  const vec4 C=vec4(.211324865,.366025404,-.577350269,.024390243);
  vec2 i=floor(v+dot(v,C.yy)),x0=v-i+dot(i,C.xx);
  vec2 i1=x0.x>x0.y?vec2(1,0):vec2(0,1);
  vec4 x12=x0.xyxy+C.xxzz;x12.xy-=i1;
  i=mod289v2(i);
  vec3 p=permute(permute(i.y+vec3(0,i1.y,1.))+i.x+vec3(0,i1.x,1.));
  vec3 m=max(.5-vec3(dot(x0,x0),dot(x12.xy,x12.xy),dot(x12.zw,x12.zw)),0.);
  m=m*m;m=m*m;
  vec3 x=2.*fract(p*C.www)-1.,h=abs(x)-.5,ox=floor(x+.5),a0=x-ox;
  m*=1.79284291400159-.85373472095314*(a0*a0+h*h);
  vec3 g;g.x=a0.x*x0.x+h.x*x0.y;g.yz=a0.yz*x12.xz+h.yz*x12.yw;
  return 130.*dot(m,g);
}`;

const FRAGMENT_SHADERS: Record<string, string> = {
  nebula: NOISE_PREFIX + `void main(){
    vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.06;
    float n1=snoise(uv*1.2+t*.4)*.5+.5;
    float n2=snoise(uv*2.5-t*.3+2.)*.5+.5;
    float n3=snoise(uv*4.+t*.2+5.)*.5+.5;
    float n4=snoise(uv*.8-t*.15+8.)*.5+.5;
    float cloud=n1*.4+n2*.3+n3*.15+n4*.15;
    cloud=smoothstep(.25,.75,cloud);
    vec3 col=u_c3;
    col=mix(col,u_c0,smoothstep(.3,.6,cloud)*n4);
    col=mix(col,u_c1,smoothstep(.4,.7,cloud)*(1.-uv.y*.5));
    col=mix(col,u_c2,smoothstep(.6,.9,cloud)*.4);
    col+=u_c2*smoothstep(.82,.95,n3*n2)*.15;
    col*=.8+.2*(1.-smoothstep(.3,.9,length((uv-.5)*1.4)));
    col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.02-.01);
    gl_FragColor=vec4(col,1.);
  }`,
  flowing: NOISE_PREFIX + `void main(){
    vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.05;
    float n1=snoise(vec2(uv.x*.8+t*.5,uv.y*2.5+t*.1))*.5+.5;
    float n2=snoise(vec2(uv.x*1.2-t*.3,uv.y*3.5-t*.08)+3.)*.5+.5;
    float n3=snoise(vec2(uv.x*.5+t*.2,uv.y*1.8+t*.05)+7.)*.5+.5;
    float flow=n1*.5+n2*.3+n3*.2;
    flow=smoothstep(.2,.8,flow);
    float hBias=smoothstep(0.,1.,uv.x);
    vec3 col=u_c3;
    col=mix(col,u_c0,flow*(1.-hBias*.4));
    col=mix(col,u_c1,flow*hBias*.6);
    col=mix(col,u_c2,(1.-flow)*smoothstep(.5,.9,n3)*.2);
    col+=vec3(smoothstep(.45,.55,n1)*smoothstep(.4,.6,n2)*.08);
    col*=.85+.15*(1.-smoothstep(.4,.95,length((uv-.5)*vec2(1.5,1.2))));
    col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.015-.0075);
    gl_FragColor=vec4(col,1.);
  }`,
  prismatic: NOISE_PREFIX + `void main(){
    vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.07;
    float n1=snoise(uv*2.+vec2(t*.4,-t*.2))*.5+.5;
    float n2=snoise(uv*2.5+vec2(-t*.3,t*.5)+4.)*.5+.5;
    float n3=snoise(uv*1.8+vec2(t*.2,t*.3)+8.)*.5+.5;
    float z1=smoothstep(.4,.6,n1);float z2=smoothstep(.42,.62,n2);float z3=smoothstep(.48,.68,n3);
    vec3 col=u_c3*.8;
    col=mix(col,u_c0,z1*.5);col=mix(col,u_c1,z2*.4);col=mix(col,u_c2,z3*.35);
    col+=mix(u_c2,u_c3,.5)*z1*z2*z3*.2;
    col*=.82+.18*(1.-smoothstep(.3,.9,length((uv-.5)*1.3)));
    col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.02-.01);
    gl_FragColor=vec4(col,1.);
  }`,
  wash: NOISE_PREFIX + `void main(){
    vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.03;
    float n1=snoise(uv*.6+t*.2)*.5+.5;
    float n2=snoise(uv*.4-t*.15+3.)*.5+.5;
    float n3=snoise(uv*.8+t*.1+6.)*.5+.5;
    n1=pow(n1,1.5);n2=pow(n2,1.3);
    vec3 col=u_c3;
    col=mix(col,u_c0,n1*.6);col=mix(col,u_c1,n2*.5);col=mix(col,u_c2,n3*.2);
    col=mix(col,u_c0,smoothstep(.2,.8,dot(uv,vec2(.6,.4)))*.15);
    col*=.9+.1*(1.-smoothstep(.5,1.,length((uv-.5)*1.1)));
    col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.012-.006);
    gl_FragColor=vec4(col,1.);
  }`,
  aurora: NOISE_PREFIX + `void main(){
    vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.05;
    float n1=snoise(vec2(uv.x*3.+t*.4,uv.y*.5+t*.02))*.5+.5;
    float n2=snoise(vec2(uv.x*2.-t*.3,uv.y*.8-t*.015)+4.)*.5+.5;
    float n3=snoise(vec2(uv.x*4.+t*.2,uv.y*.3+t*.01)+8.)*.5+.5;
    float b1=smoothstep(.3,.7,n1)*smoothstep(.2,.6,sin(uv.y*3.14+n2*2.)*.5+.5);
    float b2=smoothstep(.35,.65,n2)*smoothstep(.3,.7,sin(uv.y*2.+n3)*.5+.5);
    vec3 col=u_c3;
    col=mix(col,u_c0,b1*.6);col=mix(col,u_c1,b2*.5);col=mix(col,u_c2,b1*b2*.3);
    col*=.7+.3*smoothstep(1.,.0,uv.y);
    col+=vec3(smoothstep(.6,.8,n1)*smoothstep(.55,.75,n2)*.1)*u_c2;
    col*=.85+.15*(1.-smoothstep(.4,.95,length((uv-.5)*1.3)));
    col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.015-.0075);
    gl_FragColor=vec4(col,1.);
  }`,
};

function hexToGLColor(hex: string): [number, number, number] {
  const h = hex.replace('#', '');
  return [
    parseInt(h.slice(0, 2), 16) / 255,
    parseInt(h.slice(2, 4), 16) / 255,
    parseInt(h.slice(4, 6), 16) / 255,
  ];
}

const WebGLShaderCanvas = memo(function WebGLShaderCanvas({ shader }: { shader: ShaderConfig }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const animationRef = useRef<number | undefined>(undefined);
  
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    
    const gl = canvas.getContext('webgl', { alpha: false });
    if (!gl) {
      console.warn('WebGL not supported');
      return;
    }
    
    // Compile shaders
    const compileShader = (type: number, source: string) => {
      const sh = gl.createShader(type);
      if (!sh) return null;
      gl.shaderSource(sh, source);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
        console.error('Shader compile error:', gl.getShaderInfoLog(sh));
        return null;
      }
      return sh;
    };
    
    const vertShader = compileShader(gl.VERTEX_SHADER, VERTEX_SHADER);
    const fragSource = FRAGMENT_SHADERS[shader.type] || FRAGMENT_SHADERS.nebula;
    const fragShader = compileShader(gl.FRAGMENT_SHADER, fragSource);
    
    if (!vertShader || !fragShader) return;
    
    const program = gl.createProgram();
    if (!program) return;
    
    gl.attachShader(program, vertShader);
    gl.attachShader(program, fragShader);
    gl.linkProgram(program);
    
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      console.error('Program link error:', gl.getProgramInfoLog(program));
      return;
    }
    
    gl.useProgram(program);
    
    // Set up geometry
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    
    const aPos = gl.getAttribLocation(program, 'a_pos');
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
    
    // Set colors
    const colors = shader.colors.map(hexToGLColor);
    gl.uniform3fv(gl.getUniformLocation(program, 'u_c0'), colors[0]);
    gl.uniform3fv(gl.getUniformLocation(program, 'u_c1'), colors[1]);
    gl.uniform3fv(gl.getUniformLocation(program, 'u_c2'), colors[2]);
    gl.uniform3fv(gl.getUniformLocation(program, 'u_c3'), colors[3]);
    
    const uTime = gl.getUniformLocation(program, 'u_time');
    const uRes = gl.getUniformLocation(program, 'u_res');
    
    // Resize handler
    const resize = () => {
      const dpr = Math.min(devicePixelRatio, 2);
      canvas.width = canvas.clientWidth * dpr;
      canvas.height = canvas.clientHeight * dpr;
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform2f(uRes, canvas.width, canvas.height);
    };
    
    resize();
    window.addEventListener('resize', resize);
    
    // Animation loop
    const startTime = performance.now();
    const speed = shader.speed || 0.25;
    
    const render = () => {
      gl.uniform1f(uTime, (performance.now() - startTime) / 1000 * speed);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      animationRef.current = requestAnimationFrame(render);
    };
    
    render();
    
    return () => {
      window.removeEventListener('resize', resize);
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [shader]);
  
  return (
    <canvas 
      ref={canvasRef} 
      className="absolute inset-0 w-full h-full z-0"
    />
  );
});


// ═══════════════════════════════════════════════════════════════════
// PREMIUM ATMOSPHERE — depth + accent glow + vignette (applies to EVERY
// slide). This is the "finish" that separates a flat 2010 deck from a
// modern one: a directional accent glow (placed where the backend said),
// a soft counter-glow, and an edge vignette for depth.
// ═══════════════════════════════════════════════════════════════════

function hexAlpha(hex: string, alpha: number): string {
  const h = (hex || "").replace("#", "");
  if (h.length !== 6) return hex;
  const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
  if ([r, g, b].some(Number.isNaN)) return hex;
  return `rgba(${r},${g},${b},${alpha})`;
}

function buildAtmosphere(accent: string, placement: string | undefined, isDark: boolean): string {
  const pos: Record<string, string> = {
    "top-right": "86% 10%", "top-left": "14% 10%", "top": "50% 6%",
    "bottom-right": "86% 90%", "bottom-left": "14% 90%", "bottom": "50% 94%",
    "left": "10% 45%", "right": "90% 45%", "center": "50% 42%",
    "stat": "80% 68%", "chart": "72% 60%", "none": "82% 12%",
  };
  const p = pos[placement || "top-right"] || "82% 12%";
  const a1 = isDark ? 0.20 : 0.12;
  const a2 = isDark ? 0.10 : 0.06;
  const edge = isDark ? 0.45 : 0.10;
  return [
    `radial-gradient(55% 55% at ${p}, ${hexAlpha(accent, a1)}, transparent 60%)`,
    `radial-gradient(45% 50% at 16% 88%, ${hexAlpha(accent, a2)}, transparent 62%)`,
    `radial-gradient(120% 95% at 50% 48%, transparent 52%, rgba(0,0,0,${edge}) 100%)`,
  ].join(", ");
}

// ═══════════════════════════════════════════════════════════════════
// BACKGROUND BUILDER
// ═══════════════════════════════════════════════════════════════════

function buildBackgroundCss(
  layers: BackgroundLayer[], 
  flatBg: string,
  isDark: boolean
): string {
  if (!layers || layers.length === 0) {
    // Fallback gradient
    return isDark 
      ? `linear-gradient(135deg, ${flatBg || '#0a0a0f'}, ${flatBg || '#0a0a0f'}ee)`
      : 'linear-gradient(135deg, #ffffff, #f8fafc)';
  }
  
  const cssLayers: string[] = [];
  
  for (const layer of layers) {
    switch (layer.type) {
      case 'solid':
        cssLayers.push(layer.color || flatBg);
        break;
        
      case 'linear-gradient':
        cssLayers.push(
          `linear-gradient(${layer.angle || 135}deg, ${layer.from_color || (layer as any).from || '#0a0a0f'}, ${layer.to_color || (layer as any).to || '#1a1a2e'})`
        );
        break;
        
      case 'radial-gradient':
        const opacity = layer.opacity || 0.1;
        const opacityHex = Math.round(opacity * 255).toString(16).padStart(2, '0');
        cssLayers.push(
          `radial-gradient(at ${layer.at || '50% 50%'}, ${layer.color || '#ffffff'}${opacityHex}, transparent)`
        );
        break;
        
      case 'radial-mesh':
        // Multiple soft radial spots for mesh effect
        cssLayers.push(
          `radial-gradient(ellipse 80% 60% at 20% 30%, ${layer.color || '#6366f1'}15, transparent 70%)`,
          `radial-gradient(ellipse 60% 80% at 80% 70%, ${layer.from_color || '#8b5cf6'}10, transparent 60%)`
        );
        break;
        
      case 'grid':
        const gridColor = isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.03)';
        const gridSize = layer.size || 60;
        cssLayers.push(
          `linear-gradient(${gridColor} 1px, transparent 1px)`,
          `linear-gradient(90deg, ${gridColor} 1px, transparent 1px)`
        );
        // Note: background-size would need to be set separately
        break;
        
      case 'edge-vignette':
        cssLayers.push(
          `linear-gradient(to right, rgba(0,0,0,${layer.opacity || 0.3}) 0%, transparent 15%, transparent 85%, rgba(0,0,0,${layer.opacity || 0.3}) 100%)`
        );
        break;
    }
  }
  
  return cssLayers.length > 0 ? cssLayers.join(', ') : flatBg;
}

// ═══════════════════════════════════════════════════════════════════
// SLIDE CONTENT ROUTER
// ═══════════════════════════════════════════════════════════════════

interface SlideContentProps {
  slide: SlideDTO;
  tokens: SlideRenderTokens;
  headlineSize: number;
  bodySize: number;
  staggerMs: number;
  entryAnimation: string;
  projectId?: string;
}

function SlideContent({ slide, tokens, headlineSize, bodySize, staggerMs, entryAnimation, projectId }: SlideContentProps) {
  const layout = slide.layout || 'bullet-points';
  const intent = slide._intent || tokens.intent || '';
  
  const commonProps = {
    slide,
    tokens,
    headlineSize,
    bodySize,
    staggerMs,
    entryAnimation,
    projectId,
  };
  
  // Route to appropriate layout
  switch (layout) {
    case 'title-only':
    case 'image-full':
      return <TitleLayout {...commonProps} />;
    case 'bullet-points':
      return <BulletLayout {...commonProps} />;
    case 'two-column':
      return <TwoColumnLayout {...commonProps} />;
    case 'stat-hero':
      return <StatHeroLayout {...commonProps} />;
    case 'grid-3':
      return <GridMetricsLayout {...commonProps} />;
    case 'chart-focus':
      return <ChartLayout {...commonProps} />;
    case 'diagram':
      return <DiagramLayout {...commonProps} />;
    case 'quote':
      return <QuoteLayout {...commonProps} />;
    case 'comparison':
      return <ComparisonLayout {...commonProps} />;
    case 'timeline':
      return <TimelineLayout {...commonProps} />;
    case 'process':
      // Canonical 'process' (ProcessFlow / how-it-works). Sequential steps
      // render cleanly through the timeline layout. Added in Integration Step 1
      // so process slides no longer fall through to the bullet-points default.
      return <TimelineLayout {...commonProps} />;
    case 'team':
      // Backend folds team → grid-3 (TeamGrid ∈ grid-3 kit_components), so this
      // case is rarely hit, but kept: it's a strictly better renderer for
      // people content if a 'team' layout ever reaches the frontend.
      return <TeamLayout {...commonProps} />;
    case 'table':
      return <TableLayout {...commonProps} />;
    default:
      return <BulletLayout {...commonProps} />;
  }
}

// ═══════════════════════════════════════════════════════════════════
// ANIMATION WRAPPER
// ═══════════════════════════════════════════════════════════════════

interface AnimatedProps {
  children: React.ReactNode;
  delay?: number;
  animation?: string;
  className?: string;
  style?: React.CSSProperties;
}

function Animated({ children, delay = 0, animation = 'fade-up', className = '', style = {} }: AnimatedProps) {
  const animationMap: Record<string, string> = {
    'fade-up': 'animate-fade-up',
    'slide-in': 'animate-slide-in',
    'zoom': 'animate-zoom',
    'scale-pop': 'animate-scale-pop',
  };
  
  // Get animation speed from CSS custom property (Phase 1.3 - narrative tension)
  const [animSpeed, setAnimSpeed] = React.useState(1);
  React.useEffect(() => {
    if (typeof window !== 'undefined') {
      const speed = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--animation-speed') || '1');
      setAnimSpeed(speed);
    }
  }, []);
  
  return (
    <div 
      className={`${animationMap[animation] || animationMap['fade-up']} ${className}`}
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

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: TITLE
// ═══════════════════════════════════════════════════════════════════

function TitleLayout({ slide, tokens, headlineSize, bodySize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, golden, creative } = tokens;
  const alignment = creative?.headline_alignment || 'left';
  const verticalPos = creative?.vertical_position || 'center';
  
  const justifyMap = { top: 'flex-start', center: 'center', bottom: 'flex-end' };
  const textAlignMap = { left: 'text-left', center: 'text-center', right: 'text-right' };
  
  return (
    <div 
      className={`h-full flex flex-col px-[var(--pad-x,4rem)] ${textAlignMap[alignment]}`}
      style={{ 
        justifyContent: justifyMap[verticalPos],
        paddingTop: verticalPos === 'top' ? `${(golden?.headline_top_pct || 0.236) * 540}px` : undefined,
      }}
    >
      {/* Intent Label */}
      {slide._intent && (
        <Animated delay={0} animation={entryAnimation}>
          <div 
            className="text-[11px] uppercase tracking-[0.25em] mb-6 font-medium"
            style={{ color: accent }}
          >
            {slide._intent}
          </div>
        </Animated>
      )}
      
      {/* Headline */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <h1 
          className="font-bold leading-[1.08] tracking-tight"
          style={{ 
            fontSize: `${headlineSize}px`,
            color: text_primary,
            maxWidth: alignment === 'center' ? '100%' : `${(golden?.content_max_width_pct || 0.618) * 100}%`,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h1>
      </Animated>
      
      {/* Subheadline */}
      {slide.subheadline && (
        <Animated delay={staggerMs * 2} animation={entryAnimation}>
          <p 
            className="mt-6 leading-relaxed"
            style={{ 
              fontSize: `${bodySize}px`,
              color: text_secondary,
              maxWidth: alignment === 'center' ? '640px' : `${(golden?.content_max_width_pct || 0.618) * 100}%`,
              margin: alignment === 'center' ? '24px auto 0' : undefined,
            }}
          >
            {slide.subheadline}
          </p>
        </Animated>
      )}

      {/* Image (if present) */}
      {slide.image_url && (
        <Animated delay={staggerMs * 3} animation={entryAnimation}>
          <div className="mt-8 flex justify-center">
            <img 
              src={slide.image_url} 
              alt=""
              className="rounded-lg object-cover max-h-[240px]"
              style={{ 
                objectPosition: (slide.image_saliency?.object_position) || 'center',
                opacity: 0.95,
              }}
              loading="lazy"
            />
          </div>
        </Animated>
      )}
    </div>
  );
}


// ═══════════════════════════════════════════════════════════════════
// LAYOUT: BULLETS
// ═══════════════════════════════════════════════════════════════════

function BulletLayout({ slide, tokens, headlineSize, bodySize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, golden, typography } = tokens;
  const maxBullets = typography?.max_bullets || 5;
  const bullets = (slide.bullets || []).slice(0, maxBullets);
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-16">
      {/* Intent Label */}
      {slide._intent && (
        <Animated delay={0} animation={entryAnimation}>
          <div 
            className="text-[10px] uppercase tracking-[0.25em] mb-3 font-medium"
            style={{ color: accent }}
          >
            {slide._intent}
          </div>
        </Animated>
      )}
      
      {/* Headline */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <h2 
          className="font-bold leading-tight mb-10"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.7)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Bullets */}
      <div 
        className="space-y-5"
        style={{ maxWidth: `${(golden?.content_max_width_pct || 0.618) * 100}%` }}
      >
        {bullets.map((bullet, i) => (
          <Animated key={i} delay={staggerMs * (i + 2)} animation={entryAnimation}>
            <div className="flex items-start gap-4">
              <div 
                className="mt-[10px] w-2 h-2 shrink-0 rounded-sm"
                style={{ background: accent }}
              />
              <div 
                className="leading-relaxed"
                style={{ fontSize: `${Math.round(bodySize * 0.85)}px`, color: text_secondary }}
              >
                {bullet}
              </div>
            </div>
          </Animated>
        ))}
      </div>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: TWO COLUMN
// ═══════════════════════════════════════════════════════════════════

function TwoColumnLayout({ slide, tokens, headlineSize, bodySize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, golden } = tokens;
  const primaryWidth = (golden?.primary_column_pct || 0.618) * 100;
  const secondaryWidth = (golden?.secondary_column_pct || 0.382) * 100;
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-16">
      {/* Intent Label */}
      {slide._intent && (
        <Animated delay={0} animation={entryAnimation}>
          <div 
            className="text-[10px] uppercase tracking-[0.25em] mb-3 font-medium"
            style={{ color: accent }}
          >
            {slide._intent}
          </div>
        </Animated>
      )}
      
      {/* Headline */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <h2 
          className="font-bold leading-tight mb-8"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.65)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Two Columns */}
      <div 
        className="grid gap-10"
        style={{ gridTemplateColumns: `${primaryWidth}% ${secondaryWidth}%` }}
      >
        {/* Left: Body */}
        <Animated delay={staggerMs * 2} animation={entryAnimation}>
          <div 
            className="leading-relaxed"
            style={{ fontSize: `${Math.round(bodySize * 0.8)}px`, color: text_secondary }}
          >
            {slide.body}
          </div>
        </Animated>
        
        {/* Right: Bullets */}
        <div className="space-y-4">
          {(slide.bullets || []).map((bullet, i) => (
            <Animated key={i} delay={staggerMs * (i + 3)} animation={entryAnimation}>
              <div 
                className="border-l-2 pl-4 py-1"
                style={{ 
                  borderColor: accent, 
                  color: text_primary,
                  fontSize: `${Math.round(bodySize * 0.75)}px`,
                }}
              >
                {bullet}
              </div>
            </Animated>
          ))}
        </div>
      </div>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: STAT HERO
// ═══════════════════════════════════════════════════════════════════

function StatHeroLayout({ slide, tokens, headlineSize, bodySize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, narrative, golden } = tokens;
  const mainStat = slide.stat_blocks?.[0];
  const secondaryStats = slide.stat_blocks?.slice(1) || [];
  
  // Apply tension-based scaling
  const statSize = Math.round(88 * (narrative?.type_scale_boost || 1));
  
  return (
    <div className="h-full flex flex-col justify-center items-center text-center px-[var(--pad-x,4rem)]">
      {/* Headline as Label */}
      <Animated delay={0} animation={entryAnimation}>
        <div 
          className="text-[10px] uppercase tracking-[0.25em] mb-4 font-medium"
          style={{ color: accent }}
        >
          {slide.headline}
        </div>
      </Animated>
      
      {/* Hero Stat */}
      {mainStat && (
        <>
          <Animated delay={staggerMs} animation="scale-pop">
            <div 
              className="font-mono font-bold leading-none"
              style={{ 
                fontSize: `${statSize}px`, 
                color: text_primary,
                letterSpacing: '-0.04em',
              }}
            >
              {mainStat.value}
            </div>
          </Animated>
          
          <Animated delay={staggerMs * 2} animation={entryAnimation}>
            <div 
              className="mt-4 max-w-[500px]"
              style={{ fontSize: `${Math.round(bodySize * 0.75)}px`, color: text_secondary }}
            >
              {mainStat.label}
            </div>
          </Animated>
        </>
      )}
      
      {/* Secondary Stats */}
      {secondaryStats.length > 0 && (
        <div 
          className="absolute bottom-14 left-16 right-16 grid gap-6"
          style={{ gridTemplateColumns: `repeat(${Math.min(secondaryStats.length, 3)}, 1fr)` }}
        >
          {secondaryStats.map((stat, i) => (
            <Animated key={i} delay={staggerMs * (i + 3)} animation={entryAnimation}>
              <div 
                className="border-t pt-3"
                style={{ borderColor: `${accent}40` }}
              >
                <div 
                  className="font-mono font-semibold"
                  style={{ fontSize: '22px', color: text_primary }}
                >
                  {stat.value}
                </div>
                <div 
                  className="mt-1"
                  style={{ fontSize: '12px', color: text_secondary }}
                >
                  {stat.label}
                </div>
              </div>
            </Animated>
          ))}
        </div>
      )}
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: GRID METRICS
// ═══════════════════════════════════════════════════════════════════

function GridMetricsLayout({ slide, tokens, headlineSize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, is_dark, narrative } = tokens;
  const stats = (slide.stat_blocks || []).slice(0, 4);
  const cols = stats.length === 4 ? 4 : 3;
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-14">
      {/* Intent Label */}
      <Animated delay={0} animation={entryAnimation}>
        <div 
          className="text-[10px] uppercase tracking-[0.25em] mb-3 font-medium"
          style={{ color: accent }}
        >
          {slide._intent || 'Metrics'}
        </div>
      </Animated>
      
      {/* Headline */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <h2 
          className="font-bold leading-tight mb-10"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.65)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Stats Grid */}
      <div 
        className="grid gap-5"
        style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}
      >
        {stats.map((stat, i) => (
          <Animated key={i} delay={staggerMs * (i + 2)} animation="scale-pop">
            <div
              className="rounded-xl p-7 backdrop-blur-sm"
              style={{
                background: i === 0 ? `${accent}15` : is_dark ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.03)',
                border: `1px solid ${is_dark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.08)'}`,
              }}
            >
              <div 
                className="font-mono font-bold leading-none"
                style={{ 
                  fontSize: `${Math.round(38 * (narrative?.type_scale_boost || 1))}px`, 
                  color: text_primary,
                  letterSpacing: '-0.03em',
                }}
              >
                {stat.value}
              </div>
              <div 
                className="mt-3"
                style={{ fontSize: '13px', color: text_secondary }}
              >
                {stat.label}
              </div>
            </div>
          </Animated>
        ))}
      </div>
    </div>
  );
}


// ═══════════════════════════════════════════════════════════════════
// CONSTRAINT-FRAME POSITIONING (P2 — obey the backend kiwisolver)
// The compiler computes exact normalized frames per element. These helpers
// surface them so layouts can position content at the SAME coordinates the
// solver chose (the precision that makes a slide look art-directed), instead
// of generic flex. Falls back to flow layout when no frames exist.
// ═══════════════════════════════════════════════════════════════════

interface Frame { x: number; y: number; w: number; h: number; }
interface FrameSet { get: (role: string) => Frame | null; }

function getConstraintFrames(slide: SlideDTO): FrameSet | null {
  const cl = (slide as any).layout_params?.constraint_layout;
  if (!cl || typeof cl !== "object") return null;
  const role = cl.role_frames || cl.frames || {};
  const node = cl.node_frames || {};
  const idx = cl.slide_index ?? (slide as any).index ?? 0;
  const prefix = `s${String(idx).padStart(3, "0")}.`;
  const valid = (f: any): f is Frame =>
    f && typeof f.x === "number" && typeof f.y === "number" && typeof f.w === "number" && typeof f.h === "number";
  const get = (key: string): Frame | null => {
    if (valid(role[key])) return role[key];
    if (valid(node[prefix + key])) return node[prefix + key];
    const k = Object.keys(node).find((n) => n.endsWith("." + key) && valid(node[n]));
    return k ? node[k] : null;
  };
  // Only treat as usable when at least a headline frame resolved.
  return get("headline") ? { get } : null;
}

function normalizeStatPairs(blocks: any[]): { value: string; label: string }[] {
  const out: { value: string; label: string }[] = [];
  for (const b of blocks || []) {
    if (!b) continue;
    if (b.primary_stat) out.push({ value: String(b.primary_stat), label: String(b.primary_label || "") });
    if (b.secondary_stat) out.push({ value: String(b.secondary_stat), label: String(b.secondary_label || "") });
    if (!b.primary_stat && !b.secondary_stat && b.value) out.push({ value: String(b.value), label: String(b.label || "") });
  }
  return out;
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: CHART-FOCUS (framed) — positions every role at the solver frame,
// routes the chart through ChartViz and stats through MetricCard. This is
// the P2 reference layout; the pattern rolls out to the others next.
// ═══════════════════════════════════════════════════════════════════

function ChartFocusFramed({ slide, tokens, staggerMs, entryAnimation, frames }: SlideContentProps & { frames: FrameSet }) {
  const { accent, text_primary, text_secondary, text_muted, is_dark, typography } = tokens;
  const W = 960, H = 540;

  const chartObj = slide.chart && typeof slide.chart === "object" && !Array.isArray(slide.chart) ? slide.chart : null;
  const chartData = chartObj?.data || (Array.isArray(slide.chart) ? slide.chart : []);
  const hasChart = Array.isArray(chartData) && chartData.length > 0;
  const pairs = normalizeStatPairs((slide as any).stat_blocks || []);
  const bullets = (slide.bullets || []) as string[];
  const citationCount = ((slide as any).citations || []).length;

  const fHead = frames.get("headline");
  const fSub = frames.get("subheadline");
  const fBody = frames.get("body");
  const fBullets = frames.get("bullets");
  const fStats = frames.get("stats") || frames.get("content");
  const fM0 = frames.get("metric-0-0");
  const fM1 = frames.get("metric-0-1");
  const fFooter = frames.get("footer") || frames.get("sources");
  const headlineSizePx = Math.min(typography?.headline_size || 38, 40);

  return (
    <div className="relative w-full h-full">
      {fHead && slide.headline && (
        <ConstraintFrame frame={fHead} slideW={W} slideH={H}>
          <Animated delay={0} animation={entryAnimation}>
            <h2
              className="font-bold leading-[1.05]"
              style={{ fontSize: `${headlineSizePx}px`, color: text_primary, fontFamily: "var(--heading-font)", letterSpacing: "-0.02em" }}
            >
              {slide.headline}
            </h2>
          </Animated>
        </ConstraintFrame>
      )}

      {fSub && slide.subheadline && (
        <ConstraintFrame frame={fSub} slideW={W} slideH={H}>
          <Animated delay={staggerMs} animation={entryAnimation}>
            <p style={{ fontSize: "17px", color: text_secondary, lineHeight: 1.3 }}>{slide.subheadline}</p>
          </Animated>
        </ConstraintFrame>
      )}

      {fBody && slide.body && (
        <ConstraintFrame frame={fBody} slideW={W} slideH={H}>
          <Animated delay={staggerMs * 1.5} animation={entryAnimation}>
            <p style={{ fontSize: "14px", color: text_secondary, lineHeight: 1.5 }}>{slide.body}</p>
          </Animated>
        </ConstraintFrame>
      )}

      {fBullets && bullets.length > 0 && (
        <ConstraintFrame frame={fBullets} slideW={W} slideH={H}>
          <div className="flex flex-col gap-2">
            {bullets.slice(0, 3).map((b, i) => (
              <Animated key={i} delay={staggerMs * (i + 2)} animation={entryAnimation}>
                <div className="flex items-start gap-3" style={{ fontSize: "14px", color: text_secondary, lineHeight: 1.3 }}>
                  <span className="mt-[6px] w-[6px] h-[6px] shrink-0 rounded-sm" style={{ background: accent }} />
                  <span>{b}</span>
                </div>
              </Animated>
            ))}
          </div>
        </ConstraintFrame>
      )}

      {/* Hero region: a real chart when data exists, else stat cards. */}
      {hasChart && fStats ? (
        <ConstraintFrame frame={fStats} slideW={W} slideH={H}>
          <ChartViz data={slide.chart} accentColor={accent} textColor={text_primary} mutedColor={text_muted} isDark={is_dark} />
        </ConstraintFrame>
      ) : (
        <>
          {pairs[0] && (fM0 || fStats) && (
            <ConstraintFrame frame={(fM0 || fStats) as Frame} slideW={W} slideH={H}>
              <MetricCard value={pairs[0].value} label={pairs[0].label} accent={accent} textColor={text_primary} mutedColor={text_muted} isDark={is_dark} index={0} staggerMs={staggerMs} baseDelay={staggerMs * 2} />
            </ConstraintFrame>
          )}
          {pairs[1] && fM1 && (
            <ConstraintFrame frame={fM1} slideW={W} slideH={H}>
              <MetricCard value={pairs[1].value} label={pairs[1].label} accent={accent} textColor={text_primary} mutedColor={text_muted} isDark={is_dark} index={1} staggerMs={staggerMs} baseDelay={staggerMs * 2} />
            </ConstraintFrame>
          )}
        </>
      )}

      {fFooter && citationCount > 0 && (
        <ConstraintFrame frame={fFooter} slideW={W} slideH={H}>
          <div
            className="flex items-center w-full h-full"
            style={{ borderTop: `1px solid ${is_dark ? "rgba(255,255,255,.08)" : "rgba(0,0,0,.08)"}`, fontSize: "11px", color: text_muted, letterSpacing: "0.04em" }}
          >
            {citationCount} sources
          </div>
        </ConstraintFrame>
      )}
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: CHART
// ═══════════════════════════════════════════════════════════════════

function ChartLayout(props: SlideContentProps) {
  // P2: when the backend solver produced frames, position by them (precise,
  // art-directed). Otherwise fall back to the existing flow layout below.
  const _frames = getConstraintFrames(props.slide);
  if (_frames) return <ChartFocusFramed {...props} frames={_frames} />;

  const { slide, tokens, headlineSize, bodySize, staggerMs, entryAnimation } = props;
  const { accent, text_primary, text_secondary, chart_colors } = tokens;
  
  // Backend sends chart as {type, data: [{name, value}], ...} object
  const chartObj = slide.chart && typeof slide.chart === 'object' && !Array.isArray(slide.chart) ? slide.chart : null;
  const chartType = chartObj?.type || "bar";
  const chartData = chartObj?.data || (Array.isArray(slide.chart) ? slide.chart : []);
  const dataKey = chartObj?.yKeys?.[0] || "value";
  const xKey = chartObj?.xKey || "name";
  
  // Normalize data keys for recharts (ensure "name" key exists for XAxis)
  const normalizedData = chartData.map((d: any) => ({
    ...d,
    name: d[xKey] || d.name || d.label || "",
  }));
  
  // Use CIEDE2000 optimized chart colors
  const primaryColor = chart_colors?.[0] || accent;
  const secondaryColor = chart_colors?.[1] || `${accent}80`;

  // If we have an SVG visualization from the backend, prefer that
  if (slide.svg_visualization) {
    return (
      <div className="h-full px-[var(--pad-x,4rem)] pt-14">
        <Animated delay={0} animation={entryAnimation}>
          <div className="text-[10px] uppercase tracking-[0.25em] mb-2 font-medium" style={{ color: accent }}>
            {slide._intent || 'Growth'}
          </div>
        </Animated>
        {slide.headline && (
          <Animated delay={staggerMs} animation={entryAnimation}>
            <h2 className="font-bold" style={{ fontSize: `${Math.round(headlineSize * 0.55)}px`, color: text_primary, fontFamily: `var(--heading-font)` }}>
              {slide.headline}
            </h2>
          </Animated>
        )}
        <Animated delay={staggerMs * 2} animation={entryAnimation}>
          <div className="mt-4 h-[360px] flex items-center justify-center" dangerouslySetInnerHTML={{ __html: slide.svg_visualization }} />
        </Animated>
      </div>
    );
  }

  // No data — show placeholder
  if (!normalizedData.length) {
    return (
      <div className="h-full flex items-center justify-center">
        <span className="text-[13px] opacity-50" style={{ color: text_secondary }}>No chart data</span>
      </div>
    );
  }
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-14">
      {/* Intent Label */}
      <Animated delay={0} animation={entryAnimation}>
        <div 
          className="text-[10px] uppercase tracking-[0.25em] mb-2 font-medium"
          style={{ color: accent }}
        >
          {slide._intent || 'Growth'}
        </div>
      </Animated>
      
      {/* Headline */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <h2 
          className="font-bold"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.55)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Subheadline */}
      {slide.subheadline && (
        <Animated delay={staggerMs * 1.5} animation={entryAnimation}>
          <div 
            className="mt-1"
            style={{ fontSize: '13px', color: text_secondary }}
          >
            {slide.subheadline}
          </div>
        </Animated>
      )}
      
      {/* Chart — renders correct type based on backend data */}
      <Animated delay={staggerMs * 2} animation={entryAnimation}>
        <div className="mt-6 h-[340px]">
          {chartType === "line" || chartType === "area" ? (
            <ResponsiveContainer width="100%" height="100%">
              {chartType === "area" ? (
                <AreaChart data={normalizedData} margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
                  <defs>
                    <linearGradient id="chartGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={primaryColor} stopOpacity={0.6} />
                      <stop offset="100%" stopColor={primaryColor} stopOpacity={0.05} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: text_secondary, fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: 'rgba(0,0,0,0.8)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#fff' }} />
                  <Area type="monotone" dataKey={dataKey} stroke={primaryColor} strokeWidth={2} fill="url(#chartGrad)" />
                </AreaChart>
              ) : (
                <LineChart data={normalizedData} margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
                  <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: text_secondary, fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: 'rgba(0,0,0,0.8)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#fff' }} />
                  <Line type="monotone" dataKey={dataKey} stroke={primaryColor} strokeWidth={2.5} dot={{ fill: primaryColor, r: 3 }} />
                </LineChart>
              )}
            </ResponsiveContainer>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={normalizedData} barCategoryGap="20%">
                <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: text_secondary, fontSize: 12 }} />
                <Tooltip cursor={{ fill: `${accent}10` }} contentStyle={{ background: 'rgba(0,0,0,0.8)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', color: '#fff' }} />
                <Bar dataKey={dataKey} fill={primaryColor} radius={[4, 4, 0, 0]} animationDuration={1200} animationEasing="ease-out" />
                {normalizedData[0]?.b !== undefined && (
                  <Bar dataKey="b" fill={secondaryColor} radius={[4, 4, 0, 0]} animationDuration={1200} animationEasing="ease-out" />
                )}
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </Animated>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: DIAGRAM — Node/edge diagrams for how-it-works/process slides
// ═══════════════════════════════════════════════════════════════════

function DiagramLayout({ slide, tokens, headlineSize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, text_muted } = tokens;
  const diagram = slide.diagram;
  const nodes = diagram?.nodes || [];
  const edges = diagram?.edges || [];

  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-14">
      {/* Intent Label */}
      <Animated delay={0} animation={entryAnimation}>
        <div className="text-[10px] uppercase tracking-[0.25em] mb-2 font-medium" style={{ color: accent }}>
          {slide._intent || 'Process'}
        </div>
      </Animated>

      {/* Headline */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <h2 className="font-bold" style={{ fontSize: `${Math.round(headlineSize * 0.55)}px`, color: text_primary, fontFamily: `var(--heading-font)` }}>
          {slide.headline}
        </h2>
      </Animated>

      {/* Subheadline */}
      {slide.subheadline && (
        <Animated delay={staggerMs * 1.5} animation={entryAnimation}>
          <div className="mt-1" style={{ fontSize: '13px', color: text_secondary }}>{slide.subheadline}</div>
        </Animated>
      )}

      {/* Diagram: render nodes as a horizontal flow */}
      {nodes.length > 0 && (
        <Animated delay={staggerMs * 2} animation={entryAnimation}>
          <div className="mt-10 flex items-center justify-center gap-4">
            {nodes.map((node: any, i: number) => (
              <div key={node.id || i} className="flex items-center gap-4">
                {/* Node */}
                <div
                  className="flex flex-col items-center text-center px-5 py-4 rounded-xl"
                  style={{
                    background: `${accent}10`,
                    border: `1px solid ${accent}25`,
                    minWidth: '120px',
                  }}
                >
                  <div className="font-mono text-[28px] font-bold mb-2" style={{ color: accent }}>
                    {String(i + 1).padStart(2, '0')}
                  </div>
                  <div className="text-[13px] font-semibold" style={{ color: text_primary }}>
                    {node.label || node.name || `Step ${i + 1}`}
                  </div>
                  {node.description && (
                    <div className="text-[11px] mt-1" style={{ color: text_muted }}>{node.description}</div>
                  )}
                </div>
                {/* Arrow between nodes */}
                {i < nodes.length - 1 && (
                  <div style={{ color: text_muted, fontSize: '18px' }}>→</div>
                )}
              </div>
            ))}
          </div>
        </Animated>
      )}

      {/* Fallback: if no diagram data, show bullets as process steps */}
      {nodes.length === 0 && slide.bullets && (
        <Animated delay={staggerMs * 2} animation={entryAnimation}>
          <div className="mt-8 flex flex-col gap-4">
            {slide.bullets.map((b: any, i: number) => {
              const label = typeof b === 'string' ? b : (b.label || b.title || String(b));
              const detail = typeof b === 'object' ? (b.detail || b.description || '') : '';
              return (
                <div key={i} className="flex items-start gap-4">
                  <div className="font-mono text-[24px] font-bold" style={{ color: accent }}>
                    {String(i + 1).padStart(2, '0')}
                  </div>
                  <div>
                    <div className="text-[15px] font-semibold" style={{ color: text_primary }}>{label}</div>
                    {detail && <div className="text-[12px] mt-1" style={{ color: text_muted }}>{detail}</div>}
                  </div>
                </div>
              );
            })}
          </div>
        </Animated>
      )}
    </div>
  );
}


// ═══════════════════════════════════════════════════════════════════
// LAYOUT: QUOTE
// ═══════════════════════════════════════════════════════════════════

function QuoteLayout({ slide, tokens, headlineSize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary } = tokens;
  const quote = slide.quote;
  
  if (!quote) return <TitleLayout slide={slide} tokens={tokens} headlineSize={headlineSize} bodySize={24} staggerMs={staggerMs} entryAnimation={entryAnimation} />;
  
  return (
    <div className="h-full flex flex-col justify-center px-24">
      {/* Large Quote Mark */}
      <Animated delay={0} animation={entryAnimation}>
        <div 
          className="text-[72px] leading-none font-serif"
          style={{ color: `${accent}30` }}
        >
          "
        </div>
      </Animated>
      
      {/* Quote Text */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <div 
          className="text-[26px] italic leading-[1.4] mt-4 max-w-[700px]"
          style={{ 
            color: text_primary,
            fontFamily: `'Instrument Serif', serif`,
          }}
        >
          {quote.text}
        </div>
      </Animated>
      
      {/* Attribution */}
      <Animated delay={staggerMs * 2} animation={entryAnimation}>
        <div className="mt-8 flex items-center gap-3">
          <div 
            className="w-8 h-px"
            style={{ background: accent }}
          />
          <div>
            <div 
              className="text-[14px] font-medium"
              style={{ color: text_primary }}
            >
              {quote.author}
            </div>
            {quote.role && (
              <div 
                className="text-[12px]"
                style={{ color: text_secondary }}
              >
                {quote.role}
              </div>
            )}
          </div>
        </div>
      </Animated>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: COMPARISON
// ═══════════════════════════════════════════════════════════════════

function ComparisonLayout({ slide, tokens, headlineSize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, is_dark } = tokens;
  const comparison = slide.comparison;
  
  if (!comparison) return <BulletLayout slide={slide} tokens={tokens} headlineSize={headlineSize} bodySize={24} staggerMs={staggerMs} entryAnimation={entryAnimation} />;
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-14">
      {/* Headline */}
      <Animated delay={0} animation={entryAnimation}>
        <h2 
          className="font-bold mb-8"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.6)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Comparison Columns */}
      <div className="grid grid-cols-2 gap-5">
        {/* Our Column */}
        <Animated delay={staggerMs} animation={entryAnimation}>
          <div>
            <div 
              className="text-[12px] font-medium px-4 py-2.5 rounded-t-lg"
              style={{ background: `${accent}20`, color: accent }}
            >
              {comparison.ours}
            </div>
            <div 
              className="rounded-b-lg divide-y"
              style={{ 
                border: `1px solid ${accent}30`, 
                borderTop: 'none',
                background: is_dark ? 'rgba(255,255,255,0.03)' : '#fff',
                ['--tw-divide-opacity' as any]: 1,
              }}
            >
              {comparison.rows.map((row, i) => (
                <div 
                  key={i} 
                  className="flex items-center gap-3 px-4 py-3 text-[13px]"
                  style={{ color: text_primary }}
                >
                  <ComparisonIcon value={row.us} accent={accent} isOurs />
                  <span>{row.feature}</span>
                </div>
              ))}
            </div>
          </div>
        </Animated>
        
        {/* Their Column */}
        <Animated delay={staggerMs * 1.5} animation={entryAnimation}>
          <div>
            <div 
              className="text-[12px] font-medium px-4 py-2.5 rounded-t-lg"
              style={{ 
                background: is_dark ? 'rgba(255,255,255,0.05)' : '#f5f5f5', 
                color: text_secondary,
              }}
            >
              {comparison.theirs}
            </div>
            <div 
              className="rounded-b-lg divide-y"
              style={{ 
                border: `1px solid ${is_dark ? 'rgba(255,255,255,0.08)' : '#eee'}`, 
                borderTop: 'none',
              }}
            >
              {comparison.rows.map((row, i) => (
                <div 
                  key={i} 
                  className="flex items-center gap-3 px-4 py-3 text-[13px]"
                  style={{ color: text_secondary }}
                >
                  <ComparisonIcon value={row.them} accent={text_secondary} />
                  <span>{row.feature}</span>
                </div>
              ))}
            </div>
          </div>
        </Animated>
      </div>
    </div>
  );
}

function ComparisonIcon({ value, accent, isOurs }: { value: boolean | string; accent: string; isOurs?: boolean }) {
  if (value === true) {
    return <Check className="w-4 h-4" style={{ color: isOurs ? '#10b981' : accent }} />;
  }
  if (value === false) {
    return <X className="w-4 h-4" style={{ color: '#ef4444' }} />;
  }
  return (
    <span className="font-mono text-[11px]" style={{ color: accent }}>
      {value}
    </span>
  );
}


// ═══════════════════════════════════════════════════════════════════
// LAYOUT: TIMELINE
// ═══════════════════════════════════════════════════════════════════

function TimelineLayout({ slide, tokens, headlineSize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary } = tokens;
  const items = slide.timeline || [];
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-14">
      {/* Headline */}
      <Animated delay={0} animation={entryAnimation}>
        <h2 
          className="font-bold mb-16"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.6)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Timeline */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <div className="relative">
          {/* Connecting Line */}
          <div 
            className="absolute left-0 right-0 top-[6px] h-px"
            style={{ background: `${accent}40` }}
          />
          
          {/* Timeline Items */}
          <div 
            className="grid relative"
            style={{ gridTemplateColumns: `repeat(${items.length}, 1fr)` }}
          >
            {items.map((item, i) => (
              <Animated 
                key={i} 
                delay={staggerMs * (i + 1.5)} 
                animation={entryAnimation}
                className="flex flex-col items-center"
              >
                {/* Dot */}
                <div 
                  className="w-3.5 h-3.5 rounded-full border-2"
                  style={{
                    borderColor: accent,
                    background: item.current ? accent : 'transparent',
                  }}
                />
                
                {/* Period */}
                <div 
                  className="text-[11px] font-mono mt-4"
                  style={{ color: accent }}
                >
                  {item.period}
                </div>
                
                {/* Label */}
                <div 
                  className="text-[13px] mt-1 text-center max-w-[140px]"
                  style={{ color: text_primary }}
                >
                  {item.label}
                </div>
              </Animated>
            ))}
          </div>
        </div>
      </Animated>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: TEAM
// ═══════════════════════════════════════════════════════════════════

function TeamLayout({ slide, tokens, headlineSize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, is_dark } = tokens;
  const members = slide.team || [];
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-14">
      {/* Headline */}
      <Animated delay={0} animation={entryAnimation}>
        <h2 
          className="font-bold mb-10"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.6)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Team Grid */}
      <div 
        className="grid gap-5"
        style={{ gridTemplateColumns: `repeat(${Math.min(members.length, 3)}, 1fr)` }}
      >
        {members.map((member, i) => (
          <Animated key={i} delay={staggerMs * (i + 1)} animation={entryAnimation}>
            <div 
              className="rounded-xl p-5 backdrop-blur-sm"
              style={{ 
                background: is_dark ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.03)',
                border: `1px solid ${is_dark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.08)'}`,
              }}
            >
              {/* Avatar */}
              <div 
                className="w-14 h-14 rounded-full flex items-center justify-center text-white font-medium text-[16px]"
                style={{ background: member.accent || accent }}
              >
                {member.initials}
              </div>
              
              {/* Info */}
              <div 
                className="mt-4 text-[15px] font-medium"
                style={{ color: text_primary }}
              >
                {member.name}
              </div>
              <div 
                className="text-[12px] mt-1"
                style={{ color: text_secondary }}
              >
                {member.role}
              </div>
              
              {/* Bio */}
              {member.bio && (
                <div 
                  className="text-[11px] mt-3 leading-relaxed"
                  style={{ color: text_secondary }}
                >
                  {member.bio}
                </div>
              )}
            </div>
          </Animated>
        ))}
      </div>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// LAYOUT: TABLE
// ═══════════════════════════════════════════════════════════════════

function TableLayout({ slide, tokens, headlineSize, staggerMs, entryAnimation }: SlideContentProps) {
  const { accent, text_primary, text_secondary, is_dark } = tokens;
  const table = slide.table;
  
  if (!table) return null;
  
  return (
    <div className="h-full px-[var(--pad-x,4rem)] pt-14">
      {/* Headline */}
      <Animated delay={0} animation={entryAnimation}>
        <h2 
          className="font-bold mb-8"
          style={{ 
            fontSize: `${Math.round(headlineSize * 0.55)}px`,
            color: text_primary,
            fontFamily: `var(--heading-font)`,
          }}
        >
          {slide.headline}
        </h2>
      </Animated>
      
      {/* Table */}
      <Animated delay={staggerMs} animation={entryAnimation}>
        <table className="w-full border-collapse">
          <thead>
            <tr style={{ background: accent }}>
              {table.columns.map((col, i) => (
                <th 
                  key={i} 
                  className="text-left px-5 py-3 text-[11px] font-medium uppercase tracking-wider text-white"
                >
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, ri) => (
              <tr 
                key={ri} 
                style={{ 
                  background: ri % 2 
                    ? (is_dark ? 'rgba(255,255,255,0.03)' : '#f9f9f9') 
                    : 'transparent',
                }}
              >
                {row.map((cell, ci) => (
                  <td 
                    key={ci} 
                    className="px-5 py-3 text-[14px]"
                    style={{ 
                      color: ci === 0 ? text_primary : text_secondary,
                      fontFamily: ci > 0 ? 'ui-monospace, SFMono-Regular, Menlo, monospace' : 'inherit',
                    }}
                  >
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </Animated>
    </div>
  );
}


// ═══════════════════════════════════════════════════════════════════
// ATMOSPHERIC LAYER — Decorative SVG accents from backend
// ═══════════════════════════════════════════════════════════════════

function AtmosphericLayer({ element }: { element: { svg: string; placement: string; opacity?: number; blend_mode?: string; z_index?: number } }) {
  const positionStyles: React.CSSProperties = (() => {
    const base: React.CSSProperties = {
      position: "absolute",
      pointerEvents: "none",
      zIndex: element.z_index ?? 2,
      opacity: element.opacity ?? 0.1,
      mixBlendMode: (element.blend_mode as any) || "normal",
    };
    switch (element.placement) {
      case "full-canvas": return { ...base, inset: 0 };
      case "center-back": return { ...base, inset: "10% 15%" };
      case "chart-underlay": return { ...base, top: "25%", left: "5%", right: "5%", bottom: "10%" };
      case "center-divider": return { ...base, top: "45%", left: "10%", right: "10%", height: "10%" };
      case "top-right": return { ...base, top: "8%", right: "8%", width: "120px", height: "120px" };
      case "top-left": return { ...base, top: "8%", left: "8%", width: "120px", height: "120px" };
      case "bottom-right": return { ...base, bottom: "8%", right: "8%", width: "120px", height: "120px" };
      case "bottom-left": return { ...base, bottom: "8%", left: "8%", width: "120px", height: "120px" };
      default: return { ...base, inset: 0 };
    }
  })();

  return (
    <div
      style={positionStyles}
      dangerouslySetInnerHTML={{ __html: element.svg }}
      aria-hidden="true"
    />
  );
}


// ═══════════════════════════════════════════════════════════════════
// DEBUG OVERLAY
// ═══════════════════════════════════════════════════════════════════

function DebugOverlay({ tokens }: { tokens: SlideRenderTokens }) {
  const { 
    pattern, 
    shade, 
    emotion, 
    energy, 
    palette_name,
    narrative,
    cognitive_load,
    composition,
    visual_direction,
    style_family,
    use_webgl,
    use_svg_texture,
  } = tokens;
  
  const cognitiveColors = {
    green: '#10b981',
    amber: '#f59e0b',
    red: '#ef4444',
  };
  
  return (
    <div 
      className="absolute top-2 left-2 z-50 p-3 rounded-lg text-[10px] font-mono leading-relaxed max-w-[280px]"
      style={{
        background: 'rgba(0,0,0,0.85)',
        border: '1px solid rgba(255,255,255,0.1)',
        color: 'rgba(255,255,255,0.8)',
      }}
    >
      <div className="font-bold text-[11px] mb-2 text-white">DEBUG TOKENS</div>
      
      <div className="space-y-1">
        <div><span className="text-blue-400">Pattern:</span> {pattern}</div>
        <div><span className="text-blue-400">Shade:</span> {shade}</div>
        <div><span className="text-blue-400">Emotion:</span> {emotion}</div>
        <div><span className="text-blue-400">Energy:</span> {energy}</div>
        <div><span className="text-blue-400">Palette:</span> {palette_name}</div>
        <div><span className="text-blue-400">Direction:</span> {visual_direction}</div>
        <div><span className="text-blue-400">Family:</span> {style_family}</div>
      </div>
      
      <div className="mt-2 pt-2 border-t border-white/10">
        <div><span className="text-purple-400">Tension:</span> {(narrative?.tension || 0).toFixed(2)}</div>
        <div><span className="text-purple-400">Scale Boost:</span> {(narrative?.type_scale_boost || 1).toFixed(2)}x</div>
        <div><span className="text-purple-400">Anim Speed:</span> {(narrative?.animation_speed || 1).toFixed(2)}x</div>
      </div>
      
      <div className="mt-2 pt-2 border-t border-white/10">
        <div>
          <span className="text-yellow-400">Cognitive:</span>{' '}
          <span style={{ color: cognitiveColors[cognitive_load?.color || 'green'] }}>
            {cognitive_load?.level || 'optimal'} ({(cognitive_load?.score || 0).toFixed(1)})
          </span>
        </div>
        <div><span className="text-yellow-400">Composition:</span> {((composition?.overall || 0) * 100).toFixed(0)}%</div>
      </div>
      
      <div className="mt-2 pt-2 border-t border-white/10">
        <div className="flex gap-2">
          <span className={use_webgl ? 'text-green-400' : 'text-red-400'}>
            WebGL: {use_webgl ? 'ON' : 'OFF'}
          </span>
          <span className={use_svg_texture ? 'text-green-400' : 'text-gray-500'}>
            SVG: {use_svg_texture ? 'ON' : 'OFF'}
          </span>
        </div>
      </div>
    </div>
  );
}

// ═══════════════════════════════════════════════════════════════════
// CSS ANIMATIONS (inject via style tag or tailwind config)
// ═══════════════════════════════════════════════════════════════════

// Add these to your global CSS or tailwind.config.js
/*
@keyframes fade-up {
  from { opacity: 0; transform: translateY(14px); }
  to { opacity: 1; transform: none; }
}

@keyframes slide-in {
  from { opacity: 0; transform: translateX(-20px); }
  to { opacity: 1; transform: none; }
}

@keyframes zoom {
  from { opacity: 0; transform: scale(0.9); }
  to { opacity: 1; transform: none; }
}

@keyframes scale-pop {
  from { opacity: 0; transform: scale(0.85); }
  to { opacity: 1; transform: scale(1); }
}

.animate-fade-up {
  animation: fade-up 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

.animate-slide-in {
  animation: slide-in 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

.animate-zoom {
  animation: zoom 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

.animate-scale-pop {
  animation: scale-pop 0.6s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
}
*/

export default SlideRenderer;
