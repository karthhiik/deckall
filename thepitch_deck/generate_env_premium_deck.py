#!/usr/bin/env python3
"""
FULL PREMIUM DECK GENERATOR
Uses ALL visual systems to create a complete 12-slide healthcare pitch deck.
"""
import sys
import time
from pathlib import Path
import importlib.util
import math

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Stub modules to bypass __init__.py chains
class StubModule:
    def __getattr__(self, name): return StubModule()
    def __call__(self, *args, **kwargs): return StubModule()

for pkg in ['app', 'app.services', 'app.services.v4']:
    if pkg not in sys.modules:
        sys.modules[pkg] = StubModule()

def direct_import(module_path: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

print("=" * 80)
print("FULL PREMIUM DECK GENERATOR — ALL SYSTEMS ACTIVE")
print("=" * 80)

start = time.perf_counter()

# Import all modules
print("\n[LOADING MODULES]")
color_intel = direct_import(str(PROJECT_ROOT / "app/services/v4/rendering_engine/color_intelligence.py"), "color_intelligence")
slide_intel = direct_import(str(PROJECT_ROOT / "app/services/v4/rendering_engine/slide_intelligence.py"), "slide_intelligence")
texture_eng = direct_import(str(PROJECT_ROOT / "app/services/v4/rendering_engine/texture_engine.py"), "texture_engine")
uiux_adv = direct_import(str(PROJECT_ROOT / "app/services/v4/uiux_advisor.py"), "app.services.v4.uiux_advisor")
design_res = direct_import(str(PROJECT_ROOT / "app/services/v4/design_resolver.py"), "design_resolver")
style_fam = direct_import(str(PROJECT_ROOT / "app/services/v4/style_families.py"), "style_families")
narr_intel = direct_import(str(PROJECT_ROOT / "app/services/v4/narrative_intelligence.py"), "narrative_intelligence")
content_bible = direct_import(str(PROJECT_ROOT / "app/services/v4/rendering_engine/content_bible.py"), "content_bible")
adv_dataviz = direct_import(str(PROJECT_ROOT / "app/services/v4/rendering_engine/advanced_dataviz.py"), "advanced_dataviz")
print(f"    ✓ All 9 modules loaded ({(time.perf_counter()-start)*1000:.0f}ms)")

# ═══════════════════════════════════════════════════════════════════════════════
# FULL HEALTHCARE DECK — 12 SLIDES
# ═══════════════════════════════════════════════════════════════════════════════

DECK = {
    "company": "CarbonLoop",
    "industry": "climate",
    "tagline": "Turning Captured Carbon into Verified Value",
    "slides": [
        # 1. TITLE
        {"intent": "title", "headline": "CarbonLoop", "subheadline": "Turning Captured Carbon into Verified Value", "tagline": "Direct air capture. Verified credits. Real impact."},
        # 2. PROBLEM
        {"intent": "problem", "headline": "The World Emits 37 Gigatons of CO₂ Every Year", "stat": {"value": "$2T", "label": "Carbon removal needed annually by 2050 to hit net zero"}, "bullets": ["Only 0.01% of required CO₂ removal capacity exists today", "Up to 90% of voluntary carbon credits fail integrity audits", "Enterprises face $130/ton compliance costs by 2030"]},
        # 3. SOLUTION
        {"intent": "solution", "headline": "AI-Verified Carbon Removal, End to End", "subheadline": "Direct air capture paired with tamper-proof credit verification", "bullets": ["Modular DAC units capture 1,000 tons CO₂ per site annually", "Satellite + IoT sensors verify every ton in real time", "Blockchain-registered credits buyers can trust and audit"]},
        # 4. HOW IT WORKS
        {"intent": "how_it_works", "headline": "Capture. Verify. Trade.", "steps": [{"title": "Capture", "desc": "Solar-powered DAC modules pull CO₂ from ambient air"}, {"title": "Verify", "desc": "ML + satellite MRV confirms permanence to 99.7%"}, {"title": "Trade", "desc": "Verified credits listed on our enterprise marketplace"}]},
        # 5. TRACTION (STATS)
        {"intent": "traction", "headline": "Removing Carbon at Real Scale", "stats": [{"value": "1.2M", "label": "Tons CO₂ permanently removed"}, {"value": "340", "label": "Enterprise credit buyers"}, {"value": "18", "label": "Active capture sites"}]},
        # 6. MARKET (CHART)
        {"intent": "market", "headline": "The Carbon Removal Market is Compounding", "chart_data": [{"year": "2023", "value": 2.1}, {"year": "2024", "value": 5.4}, {"year": "2025", "value": 11.8}, {"year": "2026", "value": 24.6}, {"year": "2027", "value": 48.9}], "tam": "$1.2T", "tam_label": "Carbon removal market by 2037"},
        # 7. BUSINESS MODEL
        {"intent": "business_model", "headline": "Per-Ton Removal + Marketplace Fee", "metrics": [{"label": "ARR", "value": "$9.6M"}, {"label": "NRR", "value": "156%"}, {"label": "Gross Margin", "value": "71%"}], "pricing": [{"tier": "Removal", "price": "$180/ton"}, {"tier": "Marketplace", "price": "8% per trade"}]},
        # 8. COMPETITION
        {"intent": "competition", "headline": "Why We Win", "comparison": [{"us": "Real-time satellite MRV", "them": "Annual manual audits"}, {"us": "99.7% verified permanence", "them": "Unverified offsets"}, {"us": "$180/ton at scale", "them": "$600+/ton legacy DAC"}]},
        # 9. TEAM
        {"intent": "team", "headline": "Built by Climate & Deep-Tech Veterans", "members": [{"name": "Dr. Elena Vargas", "role": "CEO", "bio": "Former Lead Scientist, Climeworks DAC program"}, {"name": "Raj Mehta", "role": "CTO", "bio": "Ex-Tesla Energy, scaled grid storage to 5GWh"}, {"name": "Dr. Aisha Okafor", "role": "Chief Science Officer", "bio": "MIT carbon MRV researcher, 30+ publications"}]},
        # 10. MILESTONES
        {"intent": "timeline", "headline": "Path to Gigaton Scale", "milestones": [{"year": "2021", "event": "Founded, $3M seed"}, {"year": "2023", "event": "Series A, first 5 sites"}, {"year": "2024", "event": "1M tons removed"}, {"year": "2026", "event": "100 sites target"}, {"year": "2030", "event": "Gigaton capacity"}]},
        # 11. FINANCIALS (SLOPE CHART)
        {"intent": "financials", "headline": "Costs Down, Permanence Up", "before_after": [{"label": "Cost per Ton", "before": 600, "after": 180, "unit": "$"}, {"label": "Verification Time", "before": 365, "after": 1, "unit": "d"}, {"label": "Permanence Confidence", "before": 60, "after": 99.7, "unit": "%"}]},
        # 12. ASK
        {"intent": "ask", "headline": "Series B: $60M", "subheadline": "Scaling to 100 capture sites and 5M tons by 2027", "use_of_funds": [{"pct": "50%", "use": "Capture Infrastructure"}, {"pct": "30%", "use": "R&D & Verification"}, {"pct": "20%", "use": "Market Expansion"}]}
    ]
}

# Select palette and systems
print("\n[SELECTING VISUAL SYSTEMS]")
palette = color_intel.select_palette(company_name=DECK["company"], industry=DECK["industry"], palette_name="forest_depth")
vd = design_res.VISUAL_DIRECTIONS.get("sage_calm", list(design_res.VISUAL_DIRECTIONS.values())[0])
sf = style_fam.select_style_family(purpose="pitch_deck", industry="climate", background_color=palette.flat_dark)
intents = [s["intent"] for s in DECK["slides"]]
tensions = narr_intel.compute_tension_curve(intents, len(intents))
TYPE_SCALE = content_bible.TYPE_SCALE
SPACING = content_bible.SPACING

print(f"    Palette: {palette.name} — {palette.mood}")
print(f"    Visual Direction: {vd.id}")
print(f"    Style Family: {sf.get('id')}")
print(f"    Tension curve: {[f'{t:.2f}' for t in tensions]}")

# ═══════════════════════════════════════════════════════════════════════════════
# PREMIUM CHART GENERATORS
# ═══════════════════════════════════════════════════════════════════════════════

def generate_bar_chart(data, accent, width=560, height=280):
    """Generate animated horizontal bar chart SVG."""
    max_val = max(d["value"] for d in data)
    bar_h = 36
    gap = 16
    svg_h = len(data) * (bar_h + gap)
    
    bars = []
    for i, d in enumerate(data):
        y = i * (bar_h + gap)
        bar_w = (d["value"] / max_val) * (width - 140)
        delay = i * 0.08
        
        bars.append(f'''
        <g transform="translate(0, {y})">
            <text x="0" y="{bar_h/2 + 4}" fill="rgba(255,255,255,.5)" font-size="13" font-family="Inter">{d["year"]}</text>
            <rect x="50" y="6" width="0" height="{bar_h - 12}" rx="3" fill="{accent}">
                <animate attributeName="width" from="0" to="{bar_w}" dur="0.6s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>
            </rect>
            <text x="{60 + bar_w}" y="{bar_h/2 + 4}" fill="#fff" font-size="14" font-family="Inter" font-weight="600" opacity="0">
                ${d["value"]}B
                <animate attributeName="opacity" to="1" dur="0.3s" begin="{delay + 0.4}s" fill="freeze"/>
            </text>
        </g>''')
    
    return f'<svg viewBox="0 0 {width} {svg_h}" style="width:100%;max-width:{width}px">{chr(10).join(bars)}</svg>'

def generate_donut_chart(data, accent, accent_muted, width=200, height=200):
    """Generate animated donut chart SVG."""
    cx, cy, r = width/2, height/2, 70
    stroke_w = 24
    circumference = 2 * math.pi * r
    
    colors = [accent, accent_muted, "rgba(255,255,255,.15)"]
    paths = []
    offset = 0
    
    for i, d in enumerate(data):
        pct = int(d["pct"].replace("%", "")) / 100
        dash = circumference * pct
        gap = circumference - dash
        color = colors[i % len(colors)]
        delay = i * 0.15
        
        paths.append(f'''
        <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{stroke_w}"
            stroke-dasharray="0 {circumference}" stroke-dashoffset="-{offset}"
            transform="rotate(-90 {cx} {cy})">
            <animate attributeName="stroke-dasharray" to="{dash} {gap}" dur="0.8s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>
        </circle>''')
        offset += dash
    
    return f'''<svg viewBox="0 0 {width} {height}" style="width:{width}px;height:{height}px">
        <circle cx="{cx}" cy="{cy}" r="{r - stroke_w/2 - 10}" fill="rgba(255,255,255,.02)" stroke="rgba(255,255,255,.05)" stroke-width="1"/>
        {chr(10).join(paths)}
    </svg>'''

def generate_slope_chart(data, accent, width=480, height=220):
    """Generate slope chart showing before/after changes."""
    margin_x, margin_y = 100, 40
    chart_w = width - margin_x * 2
    chart_h = height - margin_y * 2
    
    all_vals = [d["before"] for d in data] + [d["after"] for d in data]
    v_min, v_max = min(all_vals) * 0.7, max(all_vals) * 1.2
    v_range = v_max - v_min or 1
    
    def y_pos(val): return margin_y + chart_h - ((val - v_min) / v_range * chart_h)
    
    lines = []
    for i, d in enumerate(data):
        y1, y2 = y_pos(d["before"]), y_pos(d["after"])
        improved = d["after"] < d["before"] if "error" in d["label"].lower() or "time" in d["label"].lower() else d["after"] > d["before"]
        color = "#10b981" if improved else "#ef4444"
        delay = i * 0.12
        line_len = math.sqrt(chart_w**2 + (y2-y1)**2)
        
        lines.append(f'''
        <line x1="{margin_x}" y1="{y1}" x2="{width - margin_x}" y2="{y2}" stroke="{color}" stroke-width="2.5"
            stroke-dasharray="{line_len}" stroke-dashoffset="{line_len}">
            <animate attributeName="stroke-dashoffset" to="0" dur="0.7s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>
        </line>
        <circle cx="{margin_x}" cy="{y1}" r="5" fill="{color}" opacity="0"><animate attributeName="opacity" to="1" dur="0.2s" begin="{delay}s" fill="freeze"/></circle>
        <circle cx="{width - margin_x}" cy="{y2}" r="5" fill="{color}" opacity="0"><animate attributeName="opacity" to="1" dur="0.2s" begin="{delay + 0.5}s" fill="freeze"/></circle>
        <text x="{margin_x - 12}" y="{y1}" fill="#fff" font-size="12" font-weight="600" text-anchor="end" dominant-baseline="middle">{d["before"]}{d.get("unit","")}</text>
        <text x="{width - margin_x + 12}" y="{y2}" fill="#fff" font-size="12" font-weight="600" dominant-baseline="middle">{d["after"]}{d.get("unit","")}</text>
        <text x="{margin_x - 12}" y="{y1 + 16}" fill="rgba(255,255,255,.4)" font-size="10" text-anchor="end">{d["label"]}</text>''')
    
    return f'''<svg viewBox="0 0 {width} {height}" style="width:100%;max-width:{width}px">
        <text x="{margin_x}" y="20" fill="rgba(255,255,255,.4)" font-size="10" letter-spacing="0.1em" text-anchor="middle">BEFORE</text>
        <text x="{width - margin_x}" y="20" fill="rgba(255,255,255,.4)" font-size="10" letter-spacing="0.1em" text-anchor="middle">AFTER</text>
        <line x1="{margin_x}" y1="{margin_y}" x2="{margin_x}" y2="{margin_y + chart_h}" stroke="rgba(255,255,255,.06)" stroke-width="1"/>
        <line x1="{width - margin_x}" y1="{margin_y}" x2="{width - margin_x}" y2="{margin_y + chart_h}" stroke="rgba(255,255,255,.06)" stroke-width="1"/>
        {chr(10).join(lines)}
    </svg>'''

def generate_timeline(milestones, accent, width=900, height=140):
    """Generate horizontal timeline SVG."""
    n = len(milestones)
    spacing = (width - 100) / (n - 1) if n > 1 else width/2
    
    nodes = []
    for i, m in enumerate(milestones):
        x = 50 + i * spacing
        is_current = i == 2  # Highlight 2024
        delay = i * 0.1
        
        nodes.append(f'''
        <g transform="translate({x}, 70)" opacity="0">
            <animate attributeName="opacity" to="1" dur="0.4s" begin="{delay}s" fill="freeze"/>
            <circle r="{12 if is_current else 8}" fill="{accent if is_current else 'rgba(255,255,255,.1)'}" stroke="{accent}" stroke-width="2"/>
            <text y="-24" fill="#fff" font-size="13" font-weight="600" text-anchor="middle">{m["year"]}</text>
            <text y="32" fill="rgba(255,255,255,.5)" font-size="11" text-anchor="middle">{m["event"][:20]}</text>
        </g>''')
    
    line_w = (n - 1) * spacing
    return f'''<svg viewBox="0 0 {width} {height}" style="width:100%;max-width:{width}px">
        <line x1="50" y1="70" x2="{50 + line_w}" y2="70" stroke="rgba(255,255,255,.1)" stroke-width="2"/>
        <line x1="50" y1="70" x2="50" y2="70" stroke="{accent}" stroke-width="2">
            <animate attributeName="x2" to="{50 + line_w}" dur="1s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1"/>
        </line>
        {chr(10).join(nodes)}
    </svg>'''

# ═══════════════════════════════════════════════════════════════════════════════
# WEBGL SHADERS (Complete)
# ═══════════════════════════════════════════════════════════════════════════════

WEBGL_JS = '''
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

PATTERN_MAP = {"Aurora": "aurora", "Flow": "flowing", "Silk": "flowing", "Clouds": "nebula", "Organic": "prismatic", "Gradient": "wash"}

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE CONTENT BUILDERS
# ═══════════════════════════════════════════════════════════════════════════════

def build_slide(idx, slide, tension, si):
    """Build complete slide HTML."""
    intent = slide["intent"]
    sel = si.select_for_slide(intent, None)
    shader = PATTERN_MAP.get(sel.pattern, "aurora")
    colors = f"{palette.shader_c0},{palette.shader_c1},{palette.shader_c2},{palette.shader_c3}"
    mods = narr_intel.tension_to_modulations(tension)
    entry = mods.get("suggested_entry", "fade-up")
    
    # Determine if WebGL or solid bg
    use_webgl = intent in ["title", "problem", "traction", "ask", "market", "team"]
    bg = f'<canvas class="bg" data-shader="{shader}" data-colors="{colors}" data-speed="{palette.shader_speed}"></canvas>' if use_webgl else f'<div class="solid-bg" style="position:absolute;inset:0;background:{palette.flat_dark}"></div>'
    
    # Content based on intent
    content = ""
    
    if intent == "title":
        content = f'''
        <div class="title-slide">
            <span class="label" style="color:{palette.accent}">{DECK["industry"].upper()}</span>
            <h1 class="mega" style="animation:{entry} 0.9s ease-out 0.1s both">{slide["headline"]}</h1>
            <p class="subhead" style="animation:{entry} 0.7s ease-out 0.2s both">{slide.get("subheadline","")}</p>
            <p class="tagline" style="animation:{entry} 0.6s ease-out 0.35s both">{slide.get("tagline","")}</p>
        </div>'''
    
    elif intent == "problem":
        stat = slide.get("stat", {})
        bullets = "".join([f'<div class="bullet" style="animation:{entry} 0.5s ease-out {0.2+i*0.08}s both"><span class="dot"></span><span>{b}</span></div>' for i, b in enumerate(slide.get("bullets", []))])
        content = f'''
        <div class="problem-slide">
            <span class="label">THE PROBLEM</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="stat-hero" style="animation:scale-pop 0.6s ease-out 0.15s both">
                <span class="stat-value">{stat.get("value","")}</span>
                <span class="stat-label">{stat.get("label","")}</span>
            </div>
            <div class="bullets">{bullets}</div>
        </div>'''
    
    elif intent == "solution":
        bullets = "".join([f'<div class="bullet" style="animation:{entry} 0.5s ease-out {0.15+i*0.08}s both"><span class="dot"></span><span>{b}</span></div>' for i, b in enumerate(slide.get("bullets", []))])
        content = f'''
        <div class="solution-slide">
            <span class="label">THE SOLUTION</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <p class="subhead" style="animation:{entry} 0.6s ease-out 0.1s both">{slide.get("subheadline","")}</p>
            <div class="bullets">{bullets}</div>
        </div>'''
    
    elif intent == "how_it_works":
        steps = "".join([f'''
        <div class="step" style="animation:{entry} 0.5s ease-out {0.1+i*0.12}s both">
            <div class="step-num">{i+1}</div>
            <div class="step-content"><div class="step-title">{s["title"]}</div><div class="step-desc">{s["desc"]}</div></div>
        </div>''' for i, s in enumerate(slide.get("steps", []))])
        content = f'''
        <div class="hiw-slide">
            <span class="label">HOW IT WORKS</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="steps">{steps}</div>
        </div>'''
    
    elif intent == "traction":
        stats = "".join([f'''
        <div class="stat-card" style="animation:scale-pop 0.6s ease-out {0.1+i*0.12}s both">
            <div class="stat-value">{s["value"]}</div>
            <div class="stat-label">{s["label"]}</div>
        </div>''' for i, s in enumerate(slide.get("stats", []))])
        content = f'''
        <div class="traction-slide">
            <span class="label">TRACTION</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="stats-row">{stats}</div>
        </div>'''
    
    elif intent == "market":
        chart = generate_bar_chart(slide.get("chart_data", []), palette.accent)
        content = f'''
        <div class="market-slide">
            <span class="label">MARKET OPPORTUNITY</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="market-grid">
                <div class="chart-area" style="animation:{entry} 0.8s ease-out 0.15s both">{chart}</div>
                <div class="tam-box" style="animation:scale-pop 0.7s ease-out 0.3s both">
                    <div class="tam-value">{slide.get("tam","")}</div>
                    <div class="tam-label">{slide.get("tam_label","")}</div>
                </div>
            </div>
        </div>'''
    
    elif intent == "business_model":
        metrics = "".join([f'<div class="metric" style="animation:scale-pop 0.5s ease-out {0.1+i*0.1}s both"><span class="metric-value">{m["value"]}</span><span class="metric-label">{m["label"]}</span></div>' for i, m in enumerate(slide.get("metrics", []))])
        pricing = "".join([f'<div class="price-tier"><span class="tier-name">{p["tier"]}</span><span class="tier-price">{p["price"]}</span></div>' for p in slide.get("pricing", [])])
        content = f'''
        <div class="biz-slide">
            <span class="label">BUSINESS MODEL</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="biz-grid">
                <div class="metrics-col">{metrics}</div>
                <div class="pricing-col" style="animation:{entry} 0.6s ease-out 0.2s both"><div class="pricing-card">{pricing}</div></div>
            </div>
        </div>'''
    
    elif intent == "competition":
        rows = "".join([f'<div class="comp-row" style="animation:{entry} 0.5s ease-out {0.1+i*0.08}s both"><div class="us"><span class="check">✓</span> {c["us"]}</div><div class="them"><span class="x">✗</span> {c["them"]}</div></div>' for i, c in enumerate(slide.get("comparison", []))])
        content = f'''
        <div class="comp-slide">
            <span class="label">COMPETITIVE ADVANTAGE</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="comp-table">
                <div class="comp-header"><div class="us-header">CarbonLoop</div><div class="them-header">Legacy Offsets</div></div>
                {rows}
            </div>
        </div>'''
    
    elif intent == "team":
        members = "".join([f'''
        <div class="team-member" style="animation:{entry} 0.6s ease-out {0.1+i*0.1}s both">
            <div class="avatar">{m["name"][0]}{m["name"].split()[-1][0]}</div>
            <div class="member-info">
                <div class="member-name">{m["name"]}</div>
                <div class="member-role">{m["role"]}</div>
                <div class="member-bio">{m["bio"]}</div>
            </div>
        </div>''' for i, m in enumerate(slide.get("members", []))])
        content = f'''
        <div class="team-slide">
            <span class="label">LEADERSHIP</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="team-grid">{members}</div>
        </div>'''
    
    elif intent == "timeline":
        timeline = generate_timeline(slide.get("milestones", []), palette.accent)
        content = f'''
        <div class="timeline-slide">
            <span class="label">ROADMAP</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="timeline-container" style="animation:{entry} 0.8s ease-out 0.15s both">{timeline}</div>
        </div>'''
    
    elif intent == "financials":
        chart = generate_slope_chart(slide.get("before_after", []), palette.accent)
        content = f'''
        <div class="financials-slide">
            <span class="label">IMPACT METRICS</span>
            <h2 style="animation:{entry} 0.7s ease-out both">{slide["headline"]}</h2>
            <div class="slope-chart" style="animation:{entry} 0.8s ease-out 0.15s both">{chart}</div>
        </div>'''
    
    elif intent == "ask":
        funds = generate_donut_chart(slide.get("use_of_funds", []), palette.accent, palette.accent_muted)
        legend = "".join([f'<div class="fund-item"><span class="fund-pct">{f["pct"]}</span><span class="fund-use">{f["use"]}</span></div>' for f in slide.get("use_of_funds", [])])
        content = f'''
        <div class="ask-slide">
            <span class="label">THE ASK</span>
            <h1 class="ask-amount" style="animation:scale-pop 0.8s ease-out both">{slide["headline"]}</h1>
            <p class="subhead" style="animation:{entry} 0.6s ease-out 0.15s both">{slide.get("subheadline","")}</p>
            <div class="funds-grid" style="animation:{entry} 0.7s ease-out 0.25s both">
                <div class="donut">{funds}</div>
                <div class="funds-legend">{legend}</div>
            </div>
        </div>'''
    
    return f'''
    <section class="s" id="s{idx}">
        {bg}
        <div class="grain"></div>
        <div class="vignette"></div>
        <div class="si">{content}</div>
    </section>'''

# ═══════════════════════════════════════════════════════════════════════════════
# GENERATE FULL HTML
# ═══════════════════════════════════════════════════════════════════════════════

print("\n[GENERATING HTML]")
si = slide_intel.SlideIntelligence()
n = len(DECK["slides"])
slides_html = ""
for i, slide in enumerate(DECK["slides"]):
    slides_html += build_slide(i, slide, tensions[i], si)

html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{DECK["company"]} — Premium Pitch Deck</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html,body{{height:100%;overflow:hidden;-webkit-font-smoothing:antialiased}}
body{{font-family:'Inter',system-ui,sans-serif;background:#000;color:#fff}}
#dk{{position:relative;width:100vw;height:100vh;overflow:hidden;perspective:1200px}}
.s{{position:absolute;inset:0;opacity:0;pointer-events:none;transform:scale(.96) translateZ(-30px);transition:all .6s cubic-bezier(.16,1,.3,1)}}
.s.on{{opacity:1;pointer-events:all;transform:scale(1) translateZ(0)}}
.si{{position:absolute;inset:0;padding:56px 72px;display:flex;flex-direction:column;justify-content:center;z-index:10}}
canvas.bg,.solid-bg{{position:absolute;inset:0;width:100%;height:100%;z-index:0}}
.grain{{position:absolute;inset:0;pointer-events:none;opacity:{palette.grain_opacity};background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");z-index:5}}
.vignette{{position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at center,transparent 0%,rgba(0,0,0,{palette.vignette_strength}) 100%);z-index:6}}
#progress{{position:fixed;top:0;left:0;height:2px;background:{palette.accent};z-index:9999;transition:width .5s cubic-bezier(.16,1,.3,1)}}
.nav{{position:fixed;top:50%;transform:translateY(-50%);z-index:999;width:44px;height:44px;border-radius:50%;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);color:rgba(255,255,255,.6);cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:15px;transition:all .2s;backdrop-filter:blur(8px)}}
.nav:hover{{background:rgba(255,255,255,.12);color:#fff}}
#pv{{left:20px}}#nx{{right:20px}}
#dt{{position:fixed;bottom:24px;left:50%;transform:translateX(-50%);display:flex;gap:8px;z-index:999}}
.dd{{width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.2);cursor:pointer;border:none;transition:all .3s}}
.dd.on{{background:{palette.accent};width:24px;border-radius:4px}}
/* Typography */
h1,.mega{{font-family:'Plus Jakarta Sans',system-ui,sans-serif;font-size:clamp(56px,7vw,{TYPE_SCALE["mega"]}px);font-weight:800;line-height:1.02;letter-spacing:-0.04em}}
h2{{font-family:'Plus Jakarta Sans',system-ui,sans-serif;font-size:clamp(36px,4.5vw,{TYPE_SCALE["h1"]}px);font-weight:700;line-height:1.1;letter-spacing:-0.02em}}
.label{{font-size:11px;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:{palette.accent};margin-bottom:16px;display:block}}
.subhead{{font-size:clamp(18px,2vw,26px);color:rgba(255,255,255,.55);line-height:1.5;max-width:700px}}
.tagline{{font-size:16px;color:rgba(255,255,255,.35);margin-top:32px}}
/* Animations */
@keyframes fade-up{{from{{opacity:0;transform:translateY(28px)}}to{{opacity:1;transform:none}}}}
@keyframes scale-pop{{from{{opacity:0;transform:scale(.85)}}to{{opacity:1;transform:scale(1)}}}}
@keyframes slide-in{{from{{opacity:0;transform:translateX(-28px)}}to{{opacity:1;transform:none}}}}
/* Components */
.bullets{{display:flex;flex-direction:column;gap:16px;margin-top:32px}}
.bullet{{display:flex;gap:14px;align-items:flex-start}}
.dot{{width:8px;height:8px;border-radius:50%;background:{palette.accent};margin-top:8px;flex-shrink:0}}
.bullet span:last-child{{font-size:clamp(16px,1.5vw,20px);color:rgba(255,255,255,.6);line-height:1.5}}
/* Stats */
.stat-hero{{margin:32px 0}}
.stat-hero .stat-value{{font-family:'Plus Jakarta Sans';font-size:clamp(64px,9vw,120px);font-weight:800;color:{palette.accent};letter-spacing:-0.04em}}
.stat-hero .stat-label{{font-size:16px;color:rgba(255,255,255,.45);margin-top:8px;display:block}}
.stats-row{{display:grid;grid-template-columns:repeat(3,1fr);gap:40px;margin-top:48px}}
.stat-card{{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.06);border-radius:16px;padding:32px;text-align:center}}
.stat-card .stat-value{{font-family:'Plus Jakarta Sans';font-size:clamp(48px,6vw,80px);font-weight:800;color:{palette.accent};letter-spacing:-0.03em}}
.stat-card .stat-label{{font-size:14px;color:rgba(255,255,255,.45);margin-top:8px}}
/* Steps */
.steps{{display:flex;gap:32px;margin-top:48px}}
.step{{flex:1;display:flex;gap:16px;align-items:flex-start}}
.step-num{{width:40px;height:40px;border-radius:50%;background:{palette.accent};color:#000;font-weight:700;font-size:18px;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.step-title{{font-weight:600;font-size:18px;margin-bottom:6px}}
.step-desc{{font-size:15px;color:rgba(255,255,255,.5);line-height:1.5}}
/* Market */
.market-grid{{display:grid;grid-template-columns:1fr 280px;gap:48px;margin-top:40px;align-items:center}}
.tam-box{{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.08);border-radius:16px;padding:32px;text-align:center}}
.tam-value{{font-family:'Plus Jakarta Sans';font-size:72px;font-weight:800;color:{palette.accent};letter-spacing:-0.03em}}
.tam-label{{font-size:14px;color:rgba(255,255,255,.45);margin-top:8px}}
/* Business Model */
.biz-grid{{display:grid;grid-template-columns:1fr 1fr;gap:48px;margin-top:40px}}
.metrics-col{{display:flex;flex-direction:column;gap:20px}}
.metric{{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.06);border-radius:12px;padding:24px;display:flex;justify-content:space-between;align-items:center}}
.metric-value{{font-family:'Plus Jakarta Sans';font-size:36px;font-weight:700;color:{palette.accent}}}
.metric-label{{font-size:14px;color:rgba(255,255,255,.5)}}
.pricing-card{{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.08);border-radius:16px;padding:32px}}
.price-tier{{display:flex;justify-content:space-between;padding:16px 0;border-bottom:1px solid rgba(255,255,255,.06)}}
.price-tier:last-child{{border-bottom:none}}
.tier-name{{color:rgba(255,255,255,.6)}}
.tier-price{{font-weight:600;color:{palette.accent}}}
/* Competition */
.comp-table{{margin-top:40px;background:rgba(255,255,255,.02);border-radius:16px;overflow:hidden}}
.comp-header{{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:20px 32px;background:rgba(255,255,255,.03);border-bottom:1px solid rgba(255,255,255,.06)}}
.us-header,.them-header{{font-weight:600;font-size:14px;text-transform:uppercase;letter-spacing:0.05em}}
.us-header{{color:{palette.accent}}}
.them-header{{color:rgba(255,255,255,.4)}}
.comp-row{{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:20px 32px;border-bottom:1px solid rgba(255,255,255,.04)}}
.comp-row:last-child{{border-bottom:none}}
.us,.them{{font-size:15px;display:flex;gap:10px;align-items:center}}
.us{{color:rgba(255,255,255,.8)}}
.them{{color:rgba(255,255,255,.4)}}
.check{{color:#10b981;font-size:14px}}
.x{{color:#ef4444;font-size:14px}}
/* Team */
.team-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:32px;margin-top:48px}}
.team-member{{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.06);border-radius:16px;padding:28px}}
.avatar{{width:64px;height:64px;border-radius:50%;background:linear-gradient(135deg,{palette.accent},{palette.accent_muted});display:flex;align-items:center;justify-content:center;font-weight:700;font-size:20px;color:#000;margin-bottom:20px}}
.member-name{{font-weight:600;font-size:18px;margin-bottom:4px}}
.member-role{{font-size:13px;color:{palette.accent};margin-bottom:12px}}
.member-bio{{font-size:14px;color:rgba(255,255,255,.5);line-height:1.5}}
/* Timeline */
.timeline-container{{margin-top:48px;display:flex;justify-content:center}}
/* Financials */
.slope-chart{{margin-top:48px;display:flex;justify-content:center}}
/* Ask */
.ask-slide{{text-align:center}}
.ask-amount{{color:{palette.accent};font-size:clamp(72px,12vw,140px);margin:24px 0}}
.funds-grid{{display:flex;gap:48px;justify-content:center;align-items:center;margin-top:48px}}
.donut{{flex-shrink:0}}
.funds-legend{{display:flex;flex-direction:column;gap:16px}}
.fund-item{{display:flex;gap:12px;align-items:center}}
.fund-pct{{font-family:'Plus Jakarta Sans';font-size:24px;font-weight:700;color:{palette.accent};width:60px}}
.fund-use{{font-size:15px;color:rgba(255,255,255,.6)}}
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
<script>{WEBGL_JS}</script>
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

# Save
output = Path("qa_outputs/carbonloop_environment_premium_deck.html")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(html, encoding="utf-8")

elapsed = (time.perf_counter() - start) * 1000
print(f"    ✓ Generated {n} slides in {elapsed:.0f}ms")
print(f"\n📄 Output: {output.absolute()}")
print(f"📊 Size: {len(html):,} bytes ({len(html)/1024:.1f} KB)")
print(f"\n✅ Open in browser to view the premium deck!")
