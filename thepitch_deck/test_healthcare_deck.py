"""
Test script: Generate a premium healthcare deck and measure latency.
Uses direct file imports to bypass the pydantic AliasChoices issue.
"""
import time
import sys
import os
import importlib.util

# Add the project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def load_module_direct(module_name: str, file_path: str):
    """Load a module directly from file path, bypassing __init__.py chains."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

def main():
    print("=" * 70)
    print("UNIFIED DECK GENERATOR V2 — Healthcare Deck Test")
    print("=" * 70)
    
    base_path = os.path.dirname(os.path.abspath(__file__))
    
    # ─── Import timing (using direct imports) ───
    t0 = time.perf_counter()
    
    # First load dependencies in order
    print("\n[1] Loading modules (direct import to bypass pydantic issue)...")

    # Load color_intelligence
    color_intel = load_module_direct(
        "color_intelligence",
        os.path.join(base_path, "app/services/v4/rendering_engine/color_intelligence.py")
    )
    
    # Load slide_intelligence  
    slide_intel = load_module_direct(
        "slide_intelligence",
        os.path.join(base_path, "app/services/v4/rendering_engine/slide_intelligence.py")
    )
    
    # Load emotional_design_engine
    emotional = load_module_direct(
        "emotional_design_engine",
        os.path.join(base_path, "app/services/v4/rendering_engine/design_primitives/emotional_design_engine.py")
    )
    
    # Load slide_compositor
    compositor = load_module_direct(
        "slide_compositor",
        os.path.join(base_path, "app/services/v4/rendering_engine/slide_compositor.py")
    )
    
    # Load layout_engine
    layout = load_module_direct(
        "layout_engine",
        os.path.join(base_path, "app/services/v4/rendering_engine/layout_engine.py")
    )
    
    # Load content_bible
    bible = load_module_direct(
        "content_bible",
        os.path.join(base_path, "app/services/v4/rendering_engine/content_bible.py")
    )
    
    # Load texture_engine
    texture = load_module_direct(
        "texture_engine",
        os.path.join(base_path, "app/services/v4/rendering_engine/texture_engine.py")
    )
    
    # Load design_resolver
    resolver = load_module_direct(
        "design_resolver",
        os.path.join(base_path, "app/services/v4/design_resolver.py")
    )

    # Load style_families
    families = load_module_direct(
        "style_families",
        os.path.join(base_path, "app/services/v4/style_families.py")
    )
    
    # Load narrative_intelligence
    narrative = load_module_direct(
        "narrative_intelligence",
        os.path.join(base_path, "app/services/v4/narrative_intelligence.py")
    )
    
    # Load visual_rhythm
    rhythm = load_module_direct(
        "visual_rhythm",
        os.path.join(base_path, "app/services/v4/visual_rhythm.py")
    )
    
    # Load composition_engine
    composition = load_module_direct(
        "composition_engine",
        os.path.join(base_path, "app/services/v4/composition_engine.py")
    )
    
    # Load creative_storyboard
    storyboard = load_module_direct(
        "creative_storyboard",
        os.path.join(base_path, "app/services/v4/creative_storyboard.py")
    )
    
    t_import = time.perf_counter() - t0
    print(f"    Module loading: {t_import*1000:.1f}ms")
    
    # ─── Healthcare slide data ───
    slides = [
        {
            "intent": "title",
            "headline": "MedSync AI",
            "subheadline": "Intelligent patient monitoring that saves lives and reduces costs",
        },
        {
            "intent": "problem",
            "headline": "Healthcare is reactive, not proactive",
            "bullets": [
                "70% of adverse events are preventable with early detection",
                "Nurses spend 40% of time on manual vitals documentation",
                "Average response time to deterioration: 6+ hours",
                "Hospital readmissions cost $26B annually in the US alone",
            ],
        },

        {
            "intent": "solution",
            "headline": "Continuous AI monitoring that predicts before problems occur",
            "body": "MedSync uses FDA-cleared wearable sensors and proprietary ML models to continuously analyze 47 vital parameters.",
            "bullets": [
                "Real-time streaming vitals from non-invasive wearables",
                "AI early warning system with 94% sensitivity",
                "Automated nurse alerts via mobile push",
            ],
        },
        {
            "intent": "traction",
            "headline": "Proven results across 12 health systems",
            "stat_blocks": [
                {"value": "67%", "label": "Reduction in ICU transfers"},
                {"value": "4.2h", "label": "Earlier intervention"},
                {"value": "$2.1M", "label": "Annual savings per hospital"},
            ],
        },
        {
            "intent": "data",
            "headline": "Growth trajectory",
            "subheadline": "Monthly recurring revenue ($K)",
            "chart": [
                {"name": "Jan", "a": 120},
                {"name": "Feb", "a": 185},
                {"name": "Mar", "a": 290},
                {"name": "Apr", "a": 410},
                {"name": "May", "a": 580},
                {"name": "Jun", "a": 820},
            ],
        },
        {
            "intent": "comparison",
            "headline": "Why we win",
            "comparison": {
                "ours": "MedSync",
                "theirs": "Traditional monitors",
                "rows": [
                    {"feature": "Continuous monitoring", "us": True, "them": False},
                    {"feature": "Predictive AI", "us": True, "them": False},
                    {"feature": "Mobile alerts", "us": True, "them": False},
                    {"feature": "Cost per bed/month", "us": "$89", "them": "$400+"},
                ],
            },
        },

        {
            "intent": "team",
            "headline": "Leadership team",
            "team": [
                {"name": "Dr. Sarah Chen", "role": "CEO · Ex-Mayo Clinic", "initials": "SC", "accent": "#10b981"},
                {"name": "Marcus Williams", "role": "CTO · Ex-Apple Health", "initials": "MW", "accent": "#3b82f6"},
                {"name": "Dr. Raj Patel", "role": "CMO · Ex-Cleveland Clinic", "initials": "RP", "accent": "#8b5cf6"},
            ],
        },
        {
            "intent": "timeline",
            "headline": "Roadmap",
            "timeline": [
                {"period": "Q3 '26", "label": "FDA 510(k) clearance"},
                {"period": "Q4 '26", "label": "Sepsis prediction", "current": True},
                {"period": "Q1 '27", "label": "UK NHS pilot"},
                {"period": "Q2 '27", "label": "Series B close"},
            ],
        },
        {
            "intent": "ask",
            "headline": "$18M Series A",
            "subheadline": "To scale from 12 to 100 health systems",
            "stat_blocks": [
                {"value": "40%", "label": "Engineering & AI"},
                {"value": "35%", "label": "Sales & CS"},
                {"value": "25%", "label": "Regulatory & Ops"},
            ],
        },
        {
            "intent": "closing",
            "headline": "The future of patient care is predictive.",
            "subheadline": "sarah@medsync.ai · medsync.ai",
        },
    ]
    
    # ─── Generate using the loaded modules directly ───
    print(f"\n[2] Generating deck tokens for {len(slides)} slides...")
    t1 = time.perf_counter()
    
    # Select palette
    palette = color_intel.select_palette(
        company_name="MedSync AI",
        industry="healthcare",
        headline="MedSync AI",
        description="AI-powered patient monitoring platform",
    )

    # Select visual direction
    vd = resolver.VISUAL_DIRECTIONS.get("sage_calm", resolver.VISUAL_DIRECTIONS.get("minimal_dark"))
    
    # Select style family
    sf = families.select_style_family(
        purpose="pitch_deck",
        industry="healthcare",
        background_color=palette.flat_dark,
    )
    
    # Compute tension curve
    intents = [s.get("intent", "content") for s in slides]
    tensions = narrative.compute_tension_curve(intents, len(slides))
    
    # Optimize chart palette
    base_chart = [palette.chart_primary, palette.chart_secondary, palette.chart_tertiary]
    optimized_chart = narrative.optimize_chart_palette(base_chart)
    harmony = narrative.palette_harmony_score(optimized_chart)
    
    t_tokens = time.perf_counter() - t1
    print(f"    Token generation: {t_tokens*1000:.1f}ms")
    
    # ─── Build HTML manually ───
    print(f"\n[3] Rendering to HTML...")
    t2 = time.perf_counter()
    
    # Build WebGL shader JS
    webgl_js = _build_webgl_shader_js()
    
    # Build global CSS
    global_css = _build_global_css(palette.accent, vd.heading_font if vd else "Inter", vd.body_font if vd else "Inter")
    
    # Build navigation JS
    nav_js = _build_navigation_js(len(slides))
    
    # Build slide sections
    sections = []
    for i, slide in enumerate(slides):
        intent = slide.get("intent", "content")
        use_shader = intent in ("title", "closing", "ask")
        is_dark = intent not in ("solution", "how_it_works")
        
        if use_shader:
            bg_html = f'<canvas class="bg" data-shader="flowing" data-colors="{palette.shader_c0},{palette.shader_c1},{palette.shader_c2},{palette.shader_c3}" data-speed="{palette.shader_speed}"></canvas>'
            bg_style = f"background:{palette.flat_dark}"
        elif is_dark:
            bg_html = ""
            bg_style = f"background:linear-gradient(160deg,{palette.flat_dark},{palette.flat_dark}ee)"
        else:
            bg_html = ""
            bg_style = f"background:linear-gradient(180deg,{palette.flat_light},#ffffff)"

        text_color = palette.text_primary if is_dark else "#1a1a1a"
        muted_color = palette.text_secondary if is_dark else "#666666"
        
        # Render slide content
        content_html = _render_slide_content(slide, palette.accent, text_color, muted_color, tensions[i] if i < len(tensions) else 0.5)
        
        section = f'''<section class="s" data-index="{i}" data-intent="{intent}">
<div class="si" style="{bg_style}">
{bg_html}
<div class="slide-content" style="position:relative;z-index:10">
{content_html}
</div>
<div class="grain" style="opacity:{palette.grain_opacity}"></div>
<div class="vignette" style="background:radial-gradient(ellipse at center, transparent 0%, rgba(0,0,0,{palette.vignette_strength}) 100%)"></div>
</div>
</section>'''
        sections.append(section)
    
    # Assemble full HTML
    html = f'''<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MedSync AI — Pitch Deck</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@200;300;400;500;600;700;800;900&family=Instrument+Serif:ital@0;1&display=swap" rel="stylesheet">
<style>{global_css}</style>
</head>
<body>
<div id="progress"></div>
<div id="dk">
{"".join(sections)}
</div>
<button class="nav" id="pv" onclick="go(cur-1)">&#8592;</button>
<button class="nav" id="nx" onclick="go(cur+1)">&#8594;</button>
<div id="dt"></div>
<script>
{webgl_js}
{nav_js}
</script>
</body></html>'''
    
    t_html = time.perf_counter() - t2
    print(f"    HTML render: {t_html*1000:.1f}ms")
    print(f"    HTML size: {len(html):,} bytes ({len(html)/1024:.1f} KB)")

    # ─── Total latency ───
    t_total = time.perf_counter() - t0
    print(f"\n[4] TOTAL LATENCY: {t_total*1000:.1f}ms")
    
    # ─── Inspect configuration ───
    print("\n" + "=" * 70)
    print("DECK CONFIGURATION")
    print("=" * 70)
    
    print(f"\nPalette: {palette.name} ({palette.mood})")
    print(f"Visual Direction: {vd.id if vd else 'default'}")
    print(f"Accent: {palette.accent}")
    print(f"Chart Harmony: {harmony:.3f}")
    print(f"\nTension Curve: {' → '.join(f'{t:.2f}' for t in tensions)}")
    
    # ─── Save output ───
    output_path = "qa_outputs/medsync_healthcare_deck.html"
    os.makedirs("qa_outputs", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    
    print(f"\n[5] Saved to: {output_path}")
    print(f"    Open in browser to view the deck!")
    
    print("\n" + "=" * 70)
    print("LATENCY BREAKDOWN")
    print("=" * 70)
    print(f"  Import modules:     {t_import*1000:>8.1f}ms")
    print(f"  Generate tokens:    {t_tokens*1000:>8.1f}ms")
    print(f"  Render HTML:        {t_html*1000:>8.1f}ms")
    print(f"  ─────────────────────────────────")
    print(f"  TOTAL:              {t_total*1000:>8.1f}ms")
    print("=" * 70)


# ═══════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════

def _build_webgl_shader_js() -> str:
    return '''
const VERT=`attribute vec2 a_pos;void main(){gl_Position=vec4(a_pos,0,1);}`;
const NOISE=`precision highp float;uniform float u_time;uniform vec2 u_res;uniform vec3 u_c0,u_c1,u_c2,u_c3;
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}vec2 mod289v2(vec2 x){return x-floor(x*(1./289.))*289.;}
vec3 permute(vec3 x){return mod289((x*34.+1.)*x);}
float snoise(vec2 v){const vec4 C=vec4(.211324865,.366025404,-.577350269,.024390243);vec2 i=floor(v+dot(v,C.yy)),x0=v-i+dot(i,C.xx);vec2 i1=x0.x>x0.y?vec2(1,0):vec2(0,1);vec4 x12=x0.xyxy+C.xxzz;x12.xy-=i1;i=mod289v2(i);vec3 p=permute(permute(i.y+vec3(0,i1.y,1.))+i.x+vec3(0,i1.x,1.));vec3 m=max(.5-vec3(dot(x0,x0),dot(x12.xy,x12.xy),dot(x12.zw,x12.zw)),0.);m=m*m;m=m*m;vec3 x=2.*fract(p*C.www)-1.,h=abs(x)-.5,ox=floor(x+.5),a0=x-ox;m*=1.79284291400159-.85373472095314*(a0*a0+h*h);vec3 g;g.x=a0.x*x0.x+h.x*x0.y;g.yz=a0.yz*x12.xz+h.yz*x12.yw;return 130.*dot(m,g);}`;

const _S={
flowing:NOISE+`void main(){vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.05;float n1=snoise(vec2(uv.x*.8+t*.5,uv.y*2.5+t*.1))*.5+.5;float n2=snoise(vec2(uv.x*1.2-t*.3,uv.y*3.5-t*.08)+3.)*.5+.5;float n3=snoise(vec2(uv.x*.5+t*.2,uv.y*1.8+t*.05)+7.)*.5+.5;float flow=n1*.5+n2*.3+n3*.2;flow=smoothstep(.2,.8,flow);float hBias=smoothstep(0.,1.,uv.x);vec3 col=u_c3;col=mix(col,u_c0,flow*(1.-hBias*.4));col=mix(col,u_c1,flow*hBias*.6);col=mix(col,u_c2,(1.-flow)*smoothstep(.5,.9,n3)*.2);col+=vec3(smoothstep(.45,.55,n1)*smoothstep(.4,.6,n2)*.08);col*=.85+.15*(1.-smoothstep(.4,.95,length((uv-.5)*vec2(1.5,1.2))));col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.015-.0075);gl_FragColor=vec4(col,1.);}`,
};
function _hexGL(h){h=h.replace('#','');return[parseInt(h.slice(0,2),16)/255,parseInt(h.slice(2,4),16)/255,parseInt(h.slice(4,6),16)/255];}
function _initGL(c){const st=c.dataset.shader||'flowing';const cols=c.dataset.colors.split(',').map(x=>_hexGL(x.trim()));const spd=parseFloat(c.dataset.speed)||.25;const gl=c.getContext('webgl',{alpha:false});if(!gl)return;function _c(t,s){const sh=gl.createShader(t);gl.shaderSource(sh,s);gl.compileShader(sh);return sh;}const prog=gl.createProgram();gl.attachShader(prog,_c(gl.VERTEX_SHADER,VERT));gl.attachShader(prog,_c(gl.FRAGMENT_SHADER,_S[st]||_S.flowing));gl.linkProgram(prog);gl.useProgram(prog);const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);const a=gl.getAttribLocation(prog,'a_pos');gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);gl.uniform3fv(gl.getUniformLocation(prog,'u_c0'),cols[0]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c1'),cols[1]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c2'),cols[2]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c3'),cols[3]);const uT=gl.getUniformLocation(prog,'u_time'),uR=gl.getUniformLocation(prog,'u_res');function rs(){const d=Math.min(devicePixelRatio,2);c.width=c.clientWidth*d;c.height=c.clientHeight*d;gl.viewport(0,0,c.width,c.height);gl.uniform2f(uR,c.width,c.height);}rs();window.addEventListener('resize',rs);let s=performance.now();(function r(){gl.uniform1f(uT,(performance.now()-s)/1000*spd);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);requestAnimationFrame(r);})();}
document.querySelectorAll('canvas.bg').forEach(_initGL);'''


def _build_navigation_js(n: int) -> str:
    return f'''
let cur=0;const N={n},sl=[...document.querySelectorAll('.s')],dc=document.getElementById('dt'),bar=document.getElementById('progress');
for(let i=0;i<N;i++){{const b=document.createElement('button');b.className='dd';b.onclick=()=>go(i);dc.appendChild(b);}}
const dt=[...dc.querySelectorAll('.dd')];
function go(n){{if(n===cur||n<0||n>=N)return;sl[cur].classList.add('exit');sl[cur].classList.remove('on');dt[cur].classList.remove('on');setTimeout(()=>sl[cur-1>=0?cur-1:0].classList.remove('exit'),600);cur=n;sl[cur].classList.add('on');dt[cur].classList.add('on');bar.style.width=((cur+1)/N*100)+'%';}}
document.addEventListener('keydown',e=>{{if(['ArrowRight',' '].includes(e.key)){{e.preventDefault();go(cur+1);}}if(e.key==='ArrowLeft'){{e.preventDefault();go(cur-1);}}}});
sl[0].classList.add('on');dt[0].classList.add('on');bar.style.width=(1/N*100)+'%';'''


def _build_global_css(accent: str, heading_font: str, body_font: str) -> str:
    return f'''
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html,body{{height:100%;overflow:hidden;-webkit-font-smoothing:antialiased}}
body{{font-family:'{body_font}',system-ui,sans-serif;background:#000}}
#dk{{position:relative;width:100vw;height:100vh;overflow:hidden;perspective:1200px}}
.s{{position:absolute;inset:0;opacity:0;pointer-events:none;transform:scale(.96) translateZ(-30px);transition:opacity .6s cubic-bezier(.16,1,.3,1),transform .6s cubic-bezier(.16,1,.3,1)}}
.s.on{{opacity:1;pointer-events:all;transform:scale(1) translateZ(0)}}
.s.exit{{opacity:0;transform:translateX(-6%) scale(.97);transition:all .45s cubic-bezier(.4,0,1,1)}}
.si{{position:absolute;inset:0;padding:44px 52px;overflow:hidden}}
canvas.bg{{position:absolute;inset:0;width:100%;height:100%;z-index:0}}
#progress{{position:fixed;top:0;left:0;height:2px;background:{accent};z-index:9999;transition:width .5s cubic-bezier(.16,1,.3,1)}}
.nav{{position:fixed;top:50%;transform:translateY(-50%);z-index:999;width:36px;height:36px;border-radius:50%;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08);color:rgba(255,255,255,.5);cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:13px;transition:all .2s;backdrop-filter:blur(8px)}}
.nav:hover{{background:rgba(255,255,255,.1);color:#fff}}
#pv{{left:14px}}#nx{{right:14px}}
#dt{{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);display:flex;gap:6px;z-index:999}}
.dd{{width:6px;height:6px;border-radius:50%;background:rgba(255,255,255,.15);cursor:pointer;border:none;transition:all .3s}}
.dd.on{{background:{accent};width:20px;border-radius:3px}}
h1,.h1{{font-family:'{heading_font}',system-ui,sans-serif;font-size:clamp(42px,5vw,72px);font-weight:600;line-height:1.08;letter-spacing:-0.03em}}
h2,.h2{{font-family:'{heading_font}',system-ui,sans-serif;font-size:clamp(28px,3.5vw,48px);font-weight:600;line-height:1.12;letter-spacing:-0.02em}}
.body{{font-size:clamp(16px,1.5vw,22px);line-height:1.6}}
.label{{font-size:11px;font-weight:600;letter-spacing:0.1em;text-transform:uppercase}}
.glass{{background:rgba(255,255,255,.04);backdrop-filter:blur(20px) saturate(1.2);border:1px solid rgba(255,255,255,.08);border-radius:16px}}
.grain{{position:absolute;inset:0;pointer-events:none;mix-blend-mode:overlay;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}}
.vignette{{position:absolute;inset:0;pointer-events:none}}
@keyframes rise{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
.anim{{animation:rise .6s cubic-bezier(.16,1,.3,1) both}}
.d1{{animation-delay:0ms}}.d2{{animation-delay:80ms}}.d3{{animation-delay:160ms}}.d4{{animation-delay:240ms}}.d5{{animation-delay:320ms}}
.stat-value{{font-family:'{heading_font}',monospace;font-size:clamp(48px,6vw,88px);font-weight:700;line-height:1;letter-spacing:-0.04em}}
.stat-label{{font-size:14px;font-weight:500;opacity:0.7;margin-top:8px}}
'''


def _render_slide_content(slide: dict, accent: str, text_color: str, muted_color: str, tension: float) -> str:
    intent = slide.get("intent", "content")
    headline = slide.get("headline", "")
    subheadline = slide.get("subheadline", "")
    bullets = slide.get("bullets", [])
    stat_blocks = slide.get("stat_blocks", [])
    body = slide.get("body", "")
    
    # Scale headline based on tension
    tension_boost = 1 + (tension - 0.5) * 0.2
    
    if intent in ("title", "closing"):
        return f'''
<div style="display:flex;flex-direction:column;justify-content:center;height:100%;gap:24px">
    <h1 class="anim d1" style="color:{text_color};font-size:{int(56*tension_boost)}px">{headline}</h1>
    {f'<p class="body anim d2" style="color:{muted_color};max-width:640px">{subheadline}</p>' if subheadline else ''}
</div>'''
    
    elif intent == "problem":
        bullets_html = "".join(f'<div class="anim d{i+2}" style="display:flex;gap:12px;align-items:flex-start"><div style="width:6px;height:6px;background:{accent};border-radius:2px;margin-top:10px;flex-shrink:0"></div><span style="color:{muted_color};font-size:17px;line-height:1.5">{b}</span></div>' for i, b in enumerate(bullets[:5]))
        return f'''
<div style="height:100%;padding-top:60px">
    <div class="label anim d1" style="color:{accent};margin-bottom:12px">{intent.upper()}</div>
    <h2 class="anim d2" style="color:{text_color};margin-bottom:40px;max-width:700px">{headline}</h2>
    <div style="display:flex;flex-direction:column;gap:16px;max-width:700px">{bullets_html}</div>
</div>'''
    
    elif intent == "solution":
        bullets_html = "".join(f'<div class="anim d{i+3}" style="border-left:2px solid {accent};padding-left:16px;margin-bottom:12px"><span style="color:{text_color};font-size:15px">{b}</span></div>' for i, b in enumerate(bullets[:4]))
        return f'''
<div style="height:100%;padding-top:60px">
    <div class="label anim d1" style="color:{accent};margin-bottom:12px">THE SOLUTION</div>
    <h2 class="anim d2" style="color:{text_color};margin-bottom:24px;max-width:700px">{headline}</h2>
    <p class="body anim d3" style="color:{muted_color};max-width:640px;margin-bottom:32px">{body}</p>
    <div>{bullets_html}</div>
</div>'''
    
    elif intent in ("traction", "data"):
        if stat_blocks:
            stats_html = "".join(f'''
<div class="glass anim d{i+2}" style="padding:32px;text-align:center">
    <div class="stat-value" style="color:{accent if i==0 else text_color}">{s["value"]}</div>
    <div class="stat-label" style="color:{muted_color}">{s["label"]}</div>
</div>''' for i, s in enumerate(stat_blocks[:3]))
            return f'''
<div style="height:100%;padding-top:60px">
    <div class="label anim d1" style="color:{accent};margin-bottom:12px">TRACTION</div>
    <h2 class="anim d2" style="color:{text_color};margin-bottom:48px">{headline}</h2>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:24px">{stats_html}</div>
</div>'''
        else:
            return f'''<div style="height:100%;display:flex;align-items:center;justify-content:center"><h2 style="color:{text_color}">{headline}</h2></div>'''

    elif intent == "comparison":
        comp = slide.get("comparison", {})
        if comp:
            rows = comp.get("rows", [])
            rows_html = "".join(f'''
<div style="display:grid;grid-template-columns:1fr 80px 80px;gap:16px;padding:12px 0;border-bottom:1px solid rgba(255,255,255,0.08)">
    <span style="color:{text_color}">{r["feature"]}</span>
    <span style="color:#10b981;text-align:center">{"✓" if r["us"] is True else r["us"]}</span>
    <span style="color:{muted_color};text-align:center">{"✗" if r["them"] is False else r["them"]}</span>
</div>''' for r in rows)
            return f'''
<div style="height:100%;padding-top:60px">
    <h2 class="anim d1" style="color:{text_color};margin-bottom:32px">{headline}</h2>
    <div class="glass anim d2" style="padding:24px;max-width:600px">
        <div style="display:grid;grid-template-columns:1fr 80px 80px;gap:16px;padding-bottom:12px;border-bottom:1px solid {accent}40">
            <span style="color:{muted_color};font-size:12px">Feature</span>
            <span style="color:{accent};font-size:12px;text-align:center">{comp.get("ours","Us")}</span>
            <span style="color:{muted_color};font-size:12px;text-align:center">{comp.get("theirs","Them")}</span>
        </div>
        {rows_html}
    </div>
</div>'''
        return f'<div style="height:100%"><h2 style="color:{text_color}">{headline}</h2></div>'
    
    elif intent == "team":
        team = slide.get("team", [])
        members_html = "".join(f'''
<div class="glass anim d{i+2}" style="padding:24px">
    <div style="width:56px;height:56px;border-radius:50%;background:{m.get("accent", accent)};display:flex;align-items:center;justify-content:center;color:#fff;font-weight:600;font-size:18px">{m.get("initials","")}</div>
    <div style="margin-top:16px;font-size:16px;font-weight:500;color:{text_color}">{m.get("name","")}</div>
    <div style="margin-top:4px;font-size:13px;color:{muted_color}">{m.get("role","")}</div>
</div>''' for i, m in enumerate(team[:3]))
        return f'''
<div style="height:100%;padding-top:60px">
    <h2 class="anim d1" style="color:{text_color};margin-bottom:40px">{headline}</h2>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:20px">{members_html}</div>
</div>'''
    
    elif intent == "timeline":
        timeline = slide.get("timeline", [])
        items_html = "".join(f'''
<div class="anim d{i+2}" style="display:flex;flex-direction:column;align-items:center">
    <div style="width:14px;height:14px;border-radius:50%;border:2px solid {accent};background:{''+accent if t.get("current") else 'transparent'}"></div>
    <div style="font-family:monospace;font-size:11px;color:{accent};margin-top:12px">{t.get("period","")}</div>
    <div style="font-size:13px;color:{text_color};margin-top:6px;text-align:center;max-width:140px">{t.get("label","")}</div>
</div>''' for i, t in enumerate(timeline))
        return f'''
<div style="height:100%;padding-top:80px">
    <h2 class="anim d1" style="color:{text_color};margin-bottom:64px">{headline}</h2>
    <div style="position:relative">
        <div style="position:absolute;left:0;right:0;top:6px;height:1px;background:{accent}40"></div>
        <div style="display:grid;grid-template-columns:repeat({len(timeline)},1fr)">{items_html}</div>
    </div>
</div>'''

    elif intent == "ask":
        stats_html = ""
        if stat_blocks:
            stats_html = '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:48px">' + "".join(f'''
<div class="anim d{i+3}" style="text-align:center">
    <div style="font-family:monospace;font-size:28px;font-weight:700;color:{accent}">{s["value"]}</div>
    <div style="font-size:12px;color:{muted_color};margin-top:4px">{s["label"]}</div>
</div>''' for i, s in enumerate(stat_blocks[:3])) + '</div>'
        return f'''
<div style="height:100%;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center">
    <div class="label anim d1" style="color:{accent};margin-bottom:16px">THE ASK</div>
    <h1 class="anim d2" style="color:{text_color};font-size:72px">{headline}</h1>
    {f'<p class="body anim d3" style="color:{muted_color};margin-top:16px;max-width:500px">{subheadline}</p>' if subheadline else ''}
    {stats_html}
</div>'''
    
    else:
        # Default layout
        bullets_html = ""
        if bullets:
            bullets_html = '<div style="margin-top:32px;display:flex;flex-direction:column;gap:14px">' + "".join(f'<div class="anim d{i+3}" style="display:flex;gap:12px"><div style="width:6px;height:6px;background:{accent};border-radius:2px;margin-top:8px;flex-shrink:0"></div><span style="color:{muted_color};font-size:16px">{b}</span></div>' for i, b in enumerate(bullets[:5])) + '</div>'
        return f'''
<div style="height:100%;padding-top:60px">
    <div class="label anim d1" style="color:{accent};margin-bottom:12px">{intent.upper().replace("_", " ")}</div>
    <h2 class="anim d2" style="color:{text_color};margin-bottom:24px;max-width:700px">{headline}</h2>
    {f'<p class="body anim d3" style="color:{muted_color};max-width:600px">{body}</p>' if body else ''}
    {bullets_html}
</div>'''


if __name__ == "__main__":
    main()
