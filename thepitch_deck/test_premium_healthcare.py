#!/usr/bin/env python3
"""
Premium Healthcare Deck Generator - Direct Import Test
Bypasses app.services.v4.__init__.py to avoid pydantic v2 config import chain.
"""
import sys
import os
import time
from pathlib import Path
import importlib.util

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# CRITICAL: Pre-register stub modules to prevent __init__.py auto-imports
# This prevents Python from executing the problematic __init__.py files
class StubModule:
    def __getattr__(self, name): return StubModule()
    def __call__(self, *args, **kwargs): return StubModule()

# Pre-register the problematic parent packages with stubs
for pkg in ['app', 'app.services', 'app.services.v4']:
    if pkg not in sys.modules:
        sys.modules[pkg] = StubModule()

def direct_import(module_path: str, module_name: str):
    """Import a module directly by file path, bypassing __init__.py chains."""
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

print("=" * 70)
print("PREMIUM HEALTHCARE DECK GENERATOR - DIRECT IMPORT TEST")
print("=" * 70)

start_total = time.perf_counter()

# Step 1: Import color_intelligence directly
print("\n[1/6] Importing color_intelligence...")
t0 = time.perf_counter()
try:
    color_intel = direct_import(
        str(PROJECT_ROOT / "app/services/v4/rendering_engine/color_intelligence.py"),
        "color_intelligence"
    )
    select_palette = color_intel.select_palette
    ShaderPalette = color_intel.ShaderPalette
    PALETTES = color_intel.PALETTES
    print(f"    ✓ color_intelligence loaded ({(time.perf_counter()-t0)*1000:.1f}ms)")
    print(f"    Available palettes: {len(PALETTES)}")
except Exception as e:
    print(f"    ✗ Failed: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)

# Step 2: Import slide_intelligence
print("\n[2/6] Importing slide_intelligence...")
t0 = time.perf_counter()
try:
    slide_intel = direct_import(
        str(PROJECT_ROOT / "app/services/v4/rendering_engine/slide_intelligence.py"),
        "slide_intelligence"
    )
    SlideIntelligence = slide_intel.SlideIntelligence
    select_for_slide = slide_intel.select_for_slide
    print(f"    ✓ slide_intelligence loaded ({(time.perf_counter()-t0)*1000:.1f}ms)")
except Exception as e:
    print(f"    ✗ Failed: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)

# Step 3: Import texture_engine
print("\n[3/6] Importing texture_engine...")
t0 = time.perf_counter()
try:
    texture_eng = direct_import(
        str(PROJECT_ROOT / "app/services/v4/rendering_engine/texture_engine.py"),
        "texture_engine"
    )
    generate_texture = texture_eng.generate_texture
    auto_select_texture = texture_eng.auto_select_texture
    TexturePalette = texture_eng.TexturePalette
    mesh_gradient = texture_eng.mesh_gradient
    aurora_texture = texture_eng.aurora_texture
    smoke_texture = texture_eng.smoke_texture
    silk_texture = texture_eng.silk_texture
    print(f"    ✓ texture_engine loaded ({(time.perf_counter()-t0)*1000:.1f}ms)")
except Exception as e:
    print(f"    ✗ Failed: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)

# Step 4: Import design_resolver (needs uiux_advisor first)
print("\n[4/6] Importing design_resolver...")
t0 = time.perf_counter()
try:
    # First import uiux_advisor as design_resolver depends on it
    uiux_adv = direct_import(
        str(PROJECT_ROOT / "app/services/v4/uiux_advisor.py"),
        "app.services.v4.uiux_advisor"  # Full module path so design_resolver can import it
    )
    
    design_res = direct_import(
        str(PROJECT_ROOT / "app/services/v4/design_resolver.py"),
        "design_resolver"
    )
    VISUAL_DIRECTIONS = design_res.VISUAL_DIRECTIONS
    VisualDirection = design_res.VisualDirection
    print(f"    ✓ design_resolver loaded ({(time.perf_counter()-t0)*1000:.1f}ms)")
    print(f"    Visual directions: {len(VISUAL_DIRECTIONS)}")
except Exception as e:
    print(f"    ✗ Failed: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)

# Step 5: Import style_families
print("\n[5/6] Importing style_families...")
t0 = time.perf_counter()
try:
    style_fam = direct_import(
        str(PROJECT_ROOT / "app/services/v4/style_families.py"),
        "style_families"
    )
    STYLE_FAMILIES = style_fam.STYLE_FAMILIES
    select_style_family = style_fam.select_style_family
    style_family_background_layers = style_fam.style_family_background_layers
    print(f"    ✓ style_families loaded ({(time.perf_counter()-t0)*1000:.1f}ms)")
    print(f"    Style families: {len(STYLE_FAMILIES)}")
except Exception as e:
    print(f"    ✗ Failed: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)

# Step 6: Import narrative_intelligence
print("\n[6/6] Importing narrative_intelligence...")
t0 = time.perf_counter()
try:
    narr_intel = direct_import(
        str(PROJECT_ROOT / "app/services/v4/narrative_intelligence.py"),
        "narrative_intelligence"
    )
    compute_tension_curve = narr_intel.compute_tension_curve
    tension_to_modulations = narr_intel.tension_to_modulations
    compute_golden_layout = narr_intel.compute_golden_layout
    optimize_chart_palette = narr_intel.optimize_chart_palette
    cognitive_load_score = narr_intel.cognitive_load_score
    print(f"    ✓ narrative_intelligence loaded ({(time.perf_counter()-t0)*1000:.1f}ms)")
except Exception as e:
    print(f"    ✗ Failed: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 70)
print("ALL MODULES LOADED SUCCESSFULLY!")
print("=" * 70)

# ═══════════════════════════════════════════════════════════════════
# HEALTHCARE DECK DATA
# ═══════════════════════════════════════════════════════════════════

HEALTHCARE_DECK = {
    "company_name": "MedSync AI",
    "industry": "healthcare",
    "description": "AI-powered clinical decision support platform reducing diagnostic errors by 40%",
    "slides": [
        {
            "intent": "title",
            "headline": "MedSync AI",
            "subheadline": "Precision Medicine, Powered by Intelligence",
            "tagline": "Reducing diagnostic errors. Saving lives."
        },
        {
            "intent": "problem",
            "headline": "Diagnostic Errors Kill 800,000 Americans Yearly",
            "bullets": [
                "12M patients misdiagnosed annually in US alone",
                "Average physician sees 20+ patients per day",
                "Critical lab results buried in EHR noise",
                "Cognitive overload leads to missed patterns"
            ]
        },
        {
            "intent": "solution",
            "headline": "AI That Thinks Like Your Best Specialist",
            "subheadline": "Real-time clinical intelligence at the point of care",
            "bullets": [
                "Analyzes 10,000+ data points per patient in seconds",
                "Surfaces high-risk patterns before they become emergencies",
                "Integrates with existing EHR workflows seamlessly"
            ]
        },
        {
            "intent": "traction",
            "headline": "Proven Impact at Scale",
            "stat_blocks": [
                {"value": "40%", "label": "Reduction in diagnostic errors"},
                {"value": "2.3M", "label": "Patients screened to date"},
                {"value": "127", "label": "Hospital systems deployed"}
            ]
        },
        {
            "intent": "ask",
            "headline": "Series B: $50M",
            "subheadline": "Expanding to 500 health systems by 2027",
            "amount": "$50M"
        }
    ]
}

# ═══════════════════════════════════════════════════════════════════
# GENERATE PREMIUM DECK
# ═══════════════════════════════════════════════════════════════════

print("\n" + "=" * 70)
print("GENERATING PREMIUM HEALTHCARE DECK")
print("=" * 70)

# 1. Select palette from color_intelligence
print("\n[PALETTE] Selecting from color_intelligence...")
t0 = time.perf_counter()
# For healthcare, explicitly request arctic_mint palette for clinical/clean look
palette = select_palette(
    company_name=HEALTHCARE_DECK["company_name"],
    industry=HEALTHCARE_DECK["industry"],
    headline=HEALTHCARE_DECK["slides"][0]["headline"],
    description=HEALTHCARE_DECK["description"],
    palette_name="arctic_mint"  # Healthcare-specific palette
)
print(f"    Selected: {palette.name} ({palette.mood})")
print(f"    Accent: {palette.accent}")
print(f"    Shader colors: {palette.shader_c0}, {palette.shader_c1}, {palette.shader_c2}, {palette.shader_c3}")
print(f"    Time: {(time.perf_counter()-t0)*1000:.1f}ms")

# 2. Select visual direction
print("\n[VISUAL] Selecting visual direction...")
t0 = time.perf_counter()
vd = VISUAL_DIRECTIONS.get("sage_calm", VISUAL_DIRECTIONS.get("light_professional"))
if vd is None:
    vd = list(VISUAL_DIRECTIONS.values())[0]
print(f"    Direction: {vd.id} - {vd.name}")
print(f"    Fonts: {vd.heading_font}, {vd.body_font}")
print(f"    Time: {(time.perf_counter()-t0)*1000:.1f}ms")

# 3. Select style family
print("\n[STYLE] Selecting style family...")
t0 = time.perf_counter()
style_family = select_style_family(
    purpose="pitch_deck",
    industry="healthcare",
    background_color=palette.flat_dark
)
print(f"    Family: {style_family.get('id', 'unknown')}")
print(f"    Use case: {style_family.get('use_case', 'N/A')}")
print(f"    Time: {(time.perf_counter()-t0)*1000:.1f}ms")

# 4. Compute tension curve
print("\n[NARRATIVE] Computing tension curve...")
t0 = time.perf_counter()
intents = [s["intent"] for s in HEALTHCARE_DECK["slides"]]
tensions = compute_tension_curve(intents, len(intents))
print(f"    Tensions: {[f'{t:.2f}' for t in tensions]}")
peak_idx = tensions.index(max(tensions))
print(f"    Peak at slide {peak_idx + 1} ({intents[peak_idx]})")
print(f"    Time: {(time.perf_counter()-t0)*1000:.1f}ms")

# 5. Optimize chart palette with CIEDE2000
print("\n[CHARTS] Optimizing chart palette (CIEDE2000)...")
t0 = time.perf_counter()
base_chart = [palette.chart_primary, palette.chart_secondary, palette.chart_tertiary]
optimized_chart = optimize_chart_palette(base_chart)
print(f"    Original: {base_chart}")
print(f"    Optimized: {optimized_chart}")
print(f"    Time: {(time.perf_counter()-t0)*1000:.1f}ms")

# 6. Generate slide intelligence for each slide
print("\n[SLIDES] Generating slide intelligence...")
si = SlideIntelligence()
slide_data = []
prev_pattern = None
for i, slide in enumerate(HEALTHCARE_DECK["slides"]):
    selection = si.select_for_slide(slide["intent"], prev_pattern)
    slide_data.append({
        "intent": slide["intent"],
        "pattern": selection.pattern,
        "shade": selection.shade,
        "emotion": selection.emotion,
        "energy": selection.energy,
    })
    prev_pattern = selection.pattern
    print(f"    Slide {i+1} ({slide['intent']}): {selection.pattern}/{selection.shade} - {selection.emotion}")

# 7. Generate textures
print("\n[TEXTURES] Generating SVG textures...")
t0 = time.perf_counter()
tex_palette = TexturePalette.from_accent(palette.accent, "dark")
textures = []
for i, s in enumerate(slide_data):
    tex_type = auto_select_texture(
        domain="healthcare",
        intent=s["intent"]
    )
    tex = generate_texture(tex_type, tex_palette, intensity=0.5, uid=f"tex_{i}")
    textures.append(tex)
print(f"    Generated {len(textures)} textures")
print(f"    Time: {(time.perf_counter()-t0)*1000:.1f}ms")

# ═══════════════════════════════════════════════════════════════════
# BUILD HTML WITH WEBGL SHADERS
# ═══════════════════════════════════════════════════════════════════

print("\n" + "=" * 70)
print("BUILDING PREMIUM HTML OUTPUT")
print("=" * 70)

t0 = time.perf_counter()

# Pattern → Shader mapping
PATTERN_TO_SHADER = {
    "Aurora": "aurora",
    "Flow": "flowing",
    "Silk": "flowing", 
    "Clouds": "nebula",
    "Organic": "prismatic",
    "Gradient": "wash",
}

# WebGL Shader Code (complete 5 shaders from unified_deck_generator_v2)
WEBGL_SHADERS = '''
const VERT=`attribute vec2 a_pos;void main(){gl_Position=vec4(a_pos,0,1);}`;
const NOISE=`precision highp float;uniform float u_time;uniform vec2 u_res;uniform vec3 u_c0,u_c1,u_c2,u_c3;
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}vec2 mod289v2(vec2 x){return x-floor(x*(1./289.))*289.;}
vec3 permute(vec3 x){return mod289((x*34.+1.)*x);}
float snoise(vec2 v){const vec4 C=vec4(.211324865,.366025404,-.577350269,.024390243);vec2 i=floor(v+dot(v,C.yy)),x0=v-i+dot(i,C.xx);vec2 i1=x0.x>x0.y?vec2(1,0):vec2(0,1);vec4 x12=x0.xyxy+C.xxzz;x12.xy-=i1;i=mod289v2(i);vec3 p=permute(permute(i.y+vec3(0,i1.y,1.))+i.x+vec3(0,i1.x,1.));vec3 m=max(.5-vec3(dot(x0,x0),dot(x12.xy,x12.xy),dot(x12.zw,x12.zw)),0.);m=m*m;m=m*m;vec3 x=2.*fract(p*C.www)-1.,h=abs(x)-.5,ox=floor(x+.5),a0=x-ox;m*=1.79284291400159-.85373472095314*(a0*a0+h*h);vec3 g;g.x=a0.x*x0.x+h.x*x0.y;g.yz=a0.yz*x12.xz+h.yz*x12.yw;return 130.*dot(m,g);}`;
const _S={
nebula:NOISE+`void main(){vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.06;float n1=snoise(uv*1.2+t*.4)*.5+.5;float n2=snoise(uv*2.5-t*.3+2.)*.5+.5;float n3=snoise(uv*4.+t*.2+5.)*.5+.5;float n4=snoise(uv*.8-t*.15+8.)*.5+.5;float cloud=n1*.4+n2*.3+n3*.15+n4*.15;cloud=smoothstep(.25,.75,cloud);vec3 col=u_c3;col=mix(col,u_c0,smoothstep(.3,.6,cloud)*n4);col=mix(col,u_c1,smoothstep(.4,.7,cloud)*(1.-uv.y*.5));col=mix(col,u_c2,smoothstep(.6,.9,cloud)*.4);col+=u_c2*smoothstep(.82,.95,n3*n2)*.15;col*=.8+.2*(1.-smoothstep(.3,.9,length((uv-.5)*1.4)));col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.02-.01);gl_FragColor=vec4(col,1.);}`,
flowing:NOISE+`void main(){vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.05;float n1=snoise(vec2(uv.x*.8+t*.5,uv.y*2.5+t*.1))*.5+.5;float n2=snoise(vec2(uv.x*1.2-t*.3,uv.y*3.5-t*.08)+3.)*.5+.5;float n3=snoise(vec2(uv.x*.5+t*.2,uv.y*1.8+t*.05)+7.)*.5+.5;float flow=n1*.5+n2*.3+n3*.2;flow=smoothstep(.2,.8,flow);float hBias=smoothstep(0.,1.,uv.x);vec3 col=u_c3;col=mix(col,u_c0,flow*(1.-hBias*.4));col=mix(col,u_c1,flow*hBias*.6);col=mix(col,u_c2,(1.-flow)*smoothstep(.5,.9,n3)*.2);col+=vec3(smoothstep(.45,.55,n1)*smoothstep(.4,.6,n2)*.08);col*=.85+.15*(1.-smoothstep(.4,.95,length((uv-.5)*vec2(1.5,1.2))));col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.015-.0075);gl_FragColor=vec4(col,1.);}`,
prismatic:NOISE+`void main(){vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.07;float n1=snoise(uv*2.+vec2(t*.4,-t*.2))*.5+.5;float n2=snoise(uv*2.5+vec2(-t*.3,t*.5)+4.)*.5+.5;float n3=snoise(uv*1.8+vec2(t*.2,t*.3)+8.)*.5+.5;float z1=smoothstep(.4,.6,n1);float z2=smoothstep(.42,.62,n2);float z3=smoothstep(.48,.68,n3);vec3 col=u_c3*.8;col=mix(col,u_c0,z1*.5);col=mix(col,u_c1,z2*.4);col=mix(col,u_c2,z3*.35);col+=mix(u_c2,u_c3,.5)*z1*z2*z3*.2;col*=.82+.18*(1.-smoothstep(.3,.9,length((uv-.5)*1.3)));col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.02-.01);gl_FragColor=vec4(col,1.);}`,
wash:NOISE+`void main(){vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.03;float n1=snoise(uv*.6+t*.2)*.5+.5;float n2=snoise(uv*.4-t*.15+3.)*.5+.5;float n3=snoise(uv*.8+t*.1+6.)*.5+.5;n1=pow(n1,1.5);n2=pow(n2,1.3);vec3 col=u_c3;col=mix(col,u_c0,n1*.6);col=mix(col,u_c1,n2*.5);col=mix(col,u_c2,n3*.2);col=mix(col,u_c0,smoothstep(.2,.8,dot(uv,vec2(.6,.4)))*.15);col*=.9+.1*(1.-smoothstep(.5,1.,length((uv-.5)*1.1)));col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.012-.006);gl_FragColor=vec4(col,1.);}`,
aurora:NOISE+`void main(){vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.05;float n1=snoise(vec2(uv.x*3.+t*.4,uv.y*.5+t*.02))*.5+.5;float n2=snoise(vec2(uv.x*2.-t*.3,uv.y*.8-t*.015)+4.)*.5+.5;float n3=snoise(vec2(uv.x*4.+t*.2,uv.y*.3+t*.01)+8.)*.5+.5;float b1=smoothstep(.3,.7,n1)*smoothstep(.2,.6,sin(uv.y*3.14+n2*2.)*.5+.5);float b2=smoothstep(.35,.65,n2)*smoothstep(.3,.7,sin(uv.y*2.+n3)*.5+.5);vec3 col=u_c3;col=mix(col,u_c0,b1*.6);col=mix(col,u_c1,b2*.5);col=mix(col,u_c2,b1*b2*.3);col*=.7+.3*smoothstep(1.,.0,uv.y);col+=vec3(smoothstep(.6,.8,n1)*smoothstep(.55,.75,n2)*.1)*u_c2;col*=.85+.15*(1.-smoothstep(.4,.95,length((uv-.5)*1.3)));col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.015-.0075);gl_FragColor=vec4(col,1.);}`,
};
function _hexGL(h){h=h.replace('#','');return[parseInt(h.slice(0,2),16)/255,parseInt(h.slice(2,4),16)/255,parseInt(h.slice(4,6),16)/255];}
function _initGL(c){const st=c.dataset.shader||'nebula';const cols=c.dataset.colors.split(',').map(x=>_hexGL(x.trim()));const spd=parseFloat(c.dataset.speed)||.25;const gl=c.getContext('webgl',{alpha:false});if(!gl)return;function _c(t,s){const sh=gl.createShader(t);gl.shaderSource(sh,s);gl.compileShader(sh);return sh;}const prog=gl.createProgram();gl.attachShader(prog,_c(gl.VERTEX_SHADER,VERT));gl.attachShader(prog,_c(gl.FRAGMENT_SHADER,_S[st]||_S.nebula));gl.linkProgram(prog);gl.useProgram(prog);const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);const a=gl.getAttribLocation(prog,'a_pos');gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);gl.uniform3fv(gl.getUniformLocation(prog,'u_c0'),cols[0]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c1'),cols[1]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c2'),cols[2]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c3'),cols[3]);const uT=gl.getUniformLocation(prog,'u_time'),uR=gl.getUniformLocation(prog,'u_res');function rs(){const d=Math.min(devicePixelRatio,2);c.width=c.clientWidth*d;c.height=c.clientHeight*d;gl.viewport(0,0,c.width,c.height);gl.uniform2f(uR,c.width,c.height);}rs();window.addEventListener('resize',rs);let s=performance.now();(function r(){gl.uniform1f(uT,(performance.now()-s)/1000*spd);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);requestAnimationFrame(r);})();}
document.querySelectorAll('canvas.bg').forEach(_initGL);
'''

# Build slide HTML
def build_slide_html(idx, slide, sd, tension, palette, style_family):
    """Build HTML for a single slide with WebGL background."""
    intent = slide["intent"]
    pattern = sd["pattern"]
    shader_type = PATTERN_TO_SHADER.get(pattern, "nebula")
    
    # Get tension modulations
    mods = tension_to_modulations(tension)
    
    # Shader colors
    colors = f"{palette.shader_c0},{palette.shader_c1},{palette.shader_c2},{palette.shader_c3}"
    
    # Background layers from style family
    bg_layers = style_family.get("background_layers", [])
    bg_css = ""
    for layer in bg_layers:
        if layer.get("type") == "radial-gradient":
            bg_css += f"radial-gradient(ellipse at {layer.get('at', 'center')}, {layer.get('from', '#1a1a2e')} 0%, {layer.get('to', '#0a0a0f')} 100%),"
        elif layer.get("type") == "linear-gradient":
            bg_css += f"linear-gradient({layer.get('angle', 135)}deg, {layer.get('from', '#1a1a2e')}, {layer.get('to', '#0a0a0f')}),"
    bg_css = bg_css.rstrip(',') or palette.flat_dark
    
    # Entry animation based on tension
    entry = mods.get("suggested_entry", "fade-up")
    anim_delay_base = 100
    
    # Build content based on intent
    content_html = ""
    
    if intent == "title":
        content_html = f'''
        <div class="title-content" style="animation: {entry} 0.8s ease-out {anim_delay_base}ms both">
            <div class="label" style="color:{palette.accent};margin-bottom:24px">{HEALTHCARE_DECK["industry"].upper()}</div>
            <h1 style="color:{palette.text_primary};margin-bottom:20px">{slide.get("headline", "")}</h1>
            <p class="subhead" style="color:{palette.text_secondary};font-size:clamp(20px,2.5vw,32px);max-width:700px">{slide.get("subheadline", "")}</p>
            <p style="color:{palette.text_muted};margin-top:32px;font-size:16px">{slide.get("tagline", "")}</p>
        </div>
        '''
    elif intent == "problem":
        bullets_html = "".join([
            f'<div class="bullet" style="animation: {entry} 0.6s ease-out {anim_delay_base + i*80}ms both"><span class="bullet-dot"></span><span class="bullet-text">{b}</span></div>'
            for i, b in enumerate(slide.get("bullets", []))
        ])
        content_html = f'''
        <div class="problem-content">
            <div class="label" style="color:{palette.accent}">THE PROBLEM</div>
            <h2 style="color:{palette.text_primary};margin:20px 0;animation: {entry} 0.7s ease-out both">{slide.get("headline", "")}</h2>
            <div class="bullets" style="margin-top:32px">{bullets_html}</div>
        </div>
        '''

    elif intent == "solution":
        bullets_html = "".join([
            f'<div class="bullet" style="animation: {entry} 0.6s ease-out {anim_delay_base + i*80}ms both"><span class="bullet-dot"></span><span class="bullet-text">{b}</span></div>'
            for i, b in enumerate(slide.get("bullets", []))
        ])
        content_html = f'''
        <div class="solution-content">
            <div class="label" style="color:{palette.accent}">THE SOLUTION</div>
            <h2 style="color:{palette.text_primary};margin:20px 0 12px 0">{slide.get("headline", "")}</h2>
            <p class="subhead" style="color:{palette.text_secondary};font-size:20px;margin-bottom:28px">{slide.get("subheadline", "")}</p>
            <div class="bullets">{bullets_html}</div>
        </div>
        '''
    elif intent == "traction":
        stats = slide.get("stat_blocks", [])
        stats_html = ""
        for i, stat in enumerate(stats):
            stats_html += f'''
            <div class="stat-block" style="animation: scale-pop 0.6s ease-out {anim_delay_base + i*120}ms both">
                <div class="stat-value">{stat["value"]}</div>
                <div class="stat-label">{stat["label"]}</div>
            </div>
            '''
        content_html = f'''
        <div class="traction-content">
            <div class="label" style="color:{palette.accent}">TRACTION</div>
            <h2 style="color:{palette.text_primary};margin:20px 0 40px 0">{slide.get("headline", "")}</h2>
            <div class="stats-grid">{stats_html}</div>
        </div>
        '''
    elif intent == "ask":
        content_html = f'''
        <div class="ask-content" style="text-align:center">
            <div class="label" style="color:{palette.accent}">THE ASK</div>
            <h1 style="color:{palette.accent};font-size:clamp(64px,10vw,120px);margin:24px 0;animation: scale-pop 0.8s ease-out both">{slide.get("headline", "")}</h1>
            <p class="subhead" style="color:{palette.text_secondary};font-size:24px">{slide.get("subheadline", "")}</p>
        </div>
        '''
    
    # Determine if WebGL or fallback
    # Use WebGL on high-impact slides: title, problem, traction, ask
    use_webgl = intent in ["title", "problem", "traction", "ask"]
    
    if use_webgl:
        bg_element = f'<canvas class="bg" data-shader="{shader_type}" data-colors="{colors}" data-speed="{palette.shader_speed}"></canvas>'
    else:
        bg_element = f'<div class="bg-fallback" style="position:absolute;inset:0;background:{bg_css}"></div>'
    
    return f'''
    <section class="s" id="s{idx}">
        {bg_element}
        <div class="grain"></div>
        <div class="vignette"></div>
        <div class="si">
            {content_html}
        </div>
    </section>
    '''

# Build complete HTML
def build_deck_html():
    """Build complete deck HTML."""
    n = len(HEALTHCARE_DECK["slides"])
    
    # Build all slides
    slides_html = ""
    for i, slide in enumerate(HEALTHCARE_DECK["slides"]):
        slides_html += build_slide_html(
            idx=i,
            slide=slide,
            sd=slide_data[i],
            tension=tensions[i],
            palette=palette,
            style_family=style_family
        )
    
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{HEALTHCARE_DECK["company_name"]} - Premium Deck</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html,body{{height:100%;overflow:hidden;-webkit-font-smoothing:antialiased}}
body{{font-family:'Inter',system-ui,sans-serif;background:#000}}
#dk{{position:relative;width:100vw;height:100vh;overflow:hidden;perspective:1200px}}
.s{{position:absolute;inset:0;opacity:0;pointer-events:none;transform:scale(.96) translateZ(-30px);transition:opacity .6s cubic-bezier(.16,1,.3,1),transform .6s cubic-bezier(.16,1,.3,1)}}
.s.on{{opacity:1;pointer-events:all;transform:scale(1) translateZ(0)}}
.si{{position:absolute;inset:0;padding:52px 68px;overflow:hidden;display:flex;flex-direction:column;justify-content:center;z-index:10}}
canvas.bg{{position:absolute;inset:0;width:100%;height:100%;z-index:0}}
.bg-fallback{{z-index:0}}
#progress{{position:fixed;top:0;left:0;height:2px;background:{palette.accent};z-index:9999;transition:width .5s cubic-bezier(.16,1,.3,1)}}
.nav{{position:fixed;top:50%;transform:translateY(-50%);z-index:999;width:40px;height:40px;border-radius:50%;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);color:rgba(255,255,255,.6);cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:14px;transition:all .2s;backdrop-filter:blur(8px)}}
.nav:hover{{background:rgba(255,255,255,.12);color:#fff}}
#pv{{left:20px}}
#nx{{right:20px}}
#dt{{position:fixed;bottom:24px;left:50%;transform:translateX(-50%);display:flex;gap:8px;z-index:999}}
.dd{{width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.2);cursor:pointer;border:none;transition:all .3s}}
.dd.on{{background:{palette.accent};width:24px;border-radius:4px}}
h1,.h1{{font-family:'Plus Jakarta Sans',system-ui,sans-serif;font-size:clamp(48px,6vw,80px);font-weight:700;line-height:1.05;letter-spacing:-0.03em}}
h2,.h2{{font-family:'Plus Jakarta Sans',system-ui,sans-serif;font-size:clamp(36px,4.5vw,64px);font-weight:700;line-height:1.1;letter-spacing:-0.02em}}
.label{{font-size:11px;font-weight:600;letter-spacing:0.12em;text-transform:uppercase}}
.subhead{{font-weight:400;line-height:1.5}}
.bullets{{display:flex;flex-direction:column;gap:18px}}
.bullet{{display:flex;gap:14px;align-items:flex-start}}
.bullet-dot{{width:8px;height:8px;border-radius:50%;background:{palette.accent};margin-top:10px;flex-shrink:0}}
.bullet-text{{font-size:clamp(17px,1.6vw,22px);line-height:1.55;color:{palette.text_secondary}}}
.stats-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:40px}}
.stat-block{{display:flex;flex-direction:column;gap:8px}}
.stat-value{{font-family:'Plus Jakarta Sans',system-ui,sans-serif;font-size:clamp(56px,7vw,96px);font-weight:800;line-height:1;letter-spacing:-0.04em;color:{palette.accent}}}
.stat-label{{font-size:15px;font-weight:500;color:{palette.text_muted};max-width:200px}}
.grain{{position:absolute;inset:0;pointer-events:none;opacity:{palette.grain_opacity};background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");z-index:5}}
.vignette{{position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at center,transparent 0%,rgba(0,0,0,{palette.vignette_strength}) 100%);z-index:6}}
@keyframes fade-up{{from{{opacity:0;transform:translateY(24px)}}to{{opacity:1;transform:none}}}}
@keyframes scale-pop{{from{{opacity:0;transform:scale(.85)}}to{{opacity:1;transform:scale(1)}}}}
@keyframes slide-in{{from{{opacity:0;transform:translateX(-24px)}}to{{opacity:1;transform:none}}}}
</style>
</head>
<body>
<div id="dk">
<div id="progress"></div>
{slides_html}
<button class="nav" id="pv">←</button>
<button class="nav" id="nx">→</button>
<div id="dt"></div>
</div>
<script>{WEBGL_SHADERS}</script>
<script>
let cur=0;const N={n},sl=[...document.querySelectorAll('.s')],dc=document.getElementById('dt'),bar=document.getElementById('progress');
for(let i=0;i<N;i++){{const b=document.createElement('button');b.className='dd';b.onclick=()=>go(i);dc.appendChild(b);}}
const dt=[...dc.querySelectorAll('.dd')];
function go(n){{if(n===cur||n<0||n>=N)return;sl[cur].classList.remove('on');dt[cur].classList.remove('on');cur=n;sl[cur].classList.add('on');dt[cur].classList.add('on');bar.style.width=((cur+1)/N*100)+'%';}}
document.getElementById('pv').onclick=()=>go(cur-1);
document.getElementById('nx').onclick=()=>go(cur+1);
document.addEventListener('keydown',e=>{{if(['ArrowRight',' '].includes(e.key)){{e.preventDefault();go(cur+1);}}if(e.key==='ArrowLeft'){{e.preventDefault();go(cur-1);}}}});
sl[0].classList.add('on');dt[0].classList.add('on');bar.style.width=(1/N*100)+'%';
</script>
</body>
</html>'''

# Generate and save
html_output = build_deck_html()
html_time = (time.perf_counter() - t0) * 1000

# Save to file
output_path = Path("qa_outputs/medsync_premium_deck.html")
output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text(html_output, encoding="utf-8")

total_time = (time.perf_counter() - start_total) * 1000
file_size = len(html_output.encode('utf-8'))

print(f"\n" + "=" * 70)
print("GENERATION COMPLETE")
print("=" * 70)
print(f"\n📄 Output: {output_path.absolute()}")
print(f"📊 File size: {file_size:,} bytes ({file_size/1024:.1f} KB)")
print(f"⏱️  HTML generation: {html_time:.1f}ms")
print(f"⏱️  Total pipeline: {total_time:.1f}ms")

print(f"\n📋 PIPELINE SUMMARY:")
print(f"    • Palette: {palette.name} ({palette.mood})")
print(f"    • Visual Direction: {vd.id}")
print(f"    • Style Family: {style_family.get('id', 'unknown')}")
print(f"    • Tension peak: Slide {peak_idx + 1} ({intents[peak_idx]})")
print(f"    • WebGL Shaders: nebula, flowing, prismatic, wash, aurora")
print(f"    • Systems integrated: color_intelligence, slide_intelligence,")
print(f"                         texture_engine, design_resolver, style_families,")
print(f"                         narrative_intelligence")

print(f"\n🎨 SLIDE BREAKDOWN:")
for i, sd in enumerate(slide_data):
    print(f"    Slide {i+1}: {sd['intent']:12} → {sd['pattern']:8}/{sd['shade']:10} (tension: {tensions[i]:.2f})")

print(f"\n✅ Open {output_path.name} in a browser to view the deck!")
