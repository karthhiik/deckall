"""
Standalone Healthcare Deck Generator — No module dependencies.
Demonstrates the complete rendering pipeline with timing.
"""
import time
import os

def main():
    print("=" * 70)
    print("PREMIUM HEALTHCARE DECK — Standalone Test")
    print("=" * 70)
    
    t0 = time.perf_counter()
    
    # ─── Healthcare Company Data ───
    company = "MedSync AI"
    industry = "healthcare"
    accent = "#10b981"  # Healthcare green
    accent_muted = "#059669"
    flat_dark = "#0a1612"
    flat_light = "#f0fdf4"
    text_primary = "#ffffff"
    text_secondary = "rgba(255,255,255,0.75)"
    text_muted = "rgba(255,255,255,0.5)"
    
    # Shader colors (sage/teal palette)
    shader_c0 = "#134e4a"
    shader_c1 = "#115e59"
    shader_c2 = "#0d9488"
    shader_c3 = "#0a1612"
    shader_speed = 0.2
    
    grain_opacity = 0.025
    vignette_strength = 0.35
    
    slides = [
        {"intent": "title", "headline": "MedSync AI", "subheadline": "Intelligent patient monitoring that saves lives and reduces costs"},
        {"intent": "problem", "headline": "Healthcare is reactive, not proactive", "bullets": [
            "70% of adverse events are preventable with early detection",
            "Nurses spend 40% of time on manual vitals documentation", 
            "Average response time to deterioration: 6+ hours",
            "Hospital readmissions cost $26B annually"
        ]},
        {"intent": "solution", "headline": "Continuous AI monitoring that predicts problems", "body": "MedSync uses FDA-cleared wearables and ML to analyze 47 vital parameters, predicting deterioration 8 hours before clinical signs.", "bullets": [
            "Real-time streaming from non-invasive wearables",
            "AI early warning with 94% sensitivity",
            "Automated nurse alerts via mobile"
        ]},

        {"intent": "traction", "headline": "Proven results across 12 health systems", "stat_blocks": [
            {"value": "67%", "label": "Reduction in ICU transfers"},
            {"value": "4.2h", "label": "Earlier intervention"},
            {"value": "$2.1M", "label": "Annual savings per hospital"}
        ]},
        {"intent": "data", "headline": "Monthly recurring revenue", "chart": True},
        {"intent": "comparison", "headline": "Why we win", "comparison": {
            "ours": "MedSync", "theirs": "Traditional monitors",
            "rows": [
                {"feature": "Continuous monitoring", "us": True, "them": False},
                {"feature": "Predictive AI", "us": True, "them": False},
                {"feature": "Mobile alerts", "us": True, "them": False},
                {"feature": "Cost per bed/month", "us": "$89", "them": "$400+"}
            ]
        }},
        {"intent": "team", "headline": "Leadership team", "team": [
            {"name": "Dr. Sarah Chen", "role": "CEO · Ex-Mayo Clinic", "initials": "SC", "accent": "#10b981"},
            {"name": "Marcus Williams", "role": "CTO · Ex-Apple Health", "initials": "MW", "accent": "#3b82f6"},
            {"name": "Dr. Raj Patel", "role": "CMO · Ex-Cleveland Clinic", "initials": "RP", "accent": "#8b5cf6"}
        ]},
        {"intent": "timeline", "headline": "Roadmap", "timeline": [
            {"period": "Q3 '26", "label": "FDA 510(k) clearance"},
            {"period": "Q4 '26", "label": "Sepsis prediction", "current": True},
            {"period": "Q1 '27", "label": "UK NHS pilot"},
            {"period": "Q2 '27", "label": "Series B close"}
        ]},
        {"intent": "ask", "headline": "$18M Series A", "subheadline": "Scale from 12 to 100 health systems", "stat_blocks": [
            {"value": "40%", "label": "Engineering & AI"},
            {"value": "35%", "label": "Sales & CS"},
            {"value": "25%", "label": "Regulatory"}
        ]},
        {"intent": "closing", "headline": "The future of patient care is predictive.", "subheadline": "sarah@medsync.ai · medsync.ai"}
    ]
    
    # ─── Compute tension curve ───
    tension_map = {"title": 0.3, "problem": 0.5, "solution": 0.6, "traction": 0.75, "data": 0.7, 
                   "comparison": 0.65, "team": 0.5, "timeline": 0.55, "ask": 0.9, "closing": 0.4}
    tensions = [tension_map.get(s["intent"], 0.5) for s in slides]
    
    t_tokens = time.perf_counter() - t0
    print(f"\n[1] Token setup: {t_tokens*1000:.2f}ms")

    # ─── Build HTML ───
    t1 = time.perf_counter()
    
    webgl_js = '''
const VERT=`attribute vec2 a_pos;void main(){gl_Position=vec4(a_pos,0,1);}`;
const NOISE=`precision highp float;uniform float u_time;uniform vec2 u_res;uniform vec3 u_c0,u_c1,u_c2,u_c3;
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}vec2 mod289v2(vec2 x){return x-floor(x*(1./289.))*289.;}
vec3 permute(vec3 x){return mod289((x*34.+1.)*x);}
float snoise(vec2 v){const vec4 C=vec4(.211324865,.366025404,-.577350269,.024390243);vec2 i=floor(v+dot(v,C.yy)),x0=v-i+dot(i,C.xx);vec2 i1=x0.x>x0.y?vec2(1,0):vec2(0,1);vec4 x12=x0.xyxy+C.xxzz;x12.xy-=i1;i=mod289v2(i);vec3 p=permute(permute(i.y+vec3(0,i1.y,1.))+i.x+vec3(0,i1.x,1.));vec3 m=max(.5-vec3(dot(x0,x0),dot(x12.xy,x12.xy),dot(x12.zw,x12.zw)),0.);m=m*m;m=m*m;vec3 x=2.*fract(p*C.www)-1.,h=abs(x)-.5,ox=floor(x+.5),a0=x-ox;m*=1.79284291400159-.85373472095314*(a0*a0+h*h);vec3 g;g.x=a0.x*x0.x+h.x*x0.y;g.yz=a0.yz*x12.xz+h.yz*x12.yw;return 130.*dot(m,g);}`;
const _S={
aurora:NOISE+`void main(){vec2 uv=gl_FragCoord.xy/u_res;float t=u_time*.05;float n1=snoise(vec2(uv.x*3.+t*.4,uv.y*.5+t*.02))*.5+.5;float n2=snoise(vec2(uv.x*2.-t*.3,uv.y*.8-t*.015)+4.)*.5+.5;float n3=snoise(vec2(uv.x*4.+t*.2,uv.y*.3+t*.01)+8.)*.5+.5;float b1=smoothstep(.3,.7,n1)*smoothstep(.2,.6,sin(uv.y*3.14+n2*2.)*.5+.5);float b2=smoothstep(.35,.65,n2)*smoothstep(.3,.7,sin(uv.y*2.+n3)*.5+.5);vec3 col=u_c3;col=mix(col,u_c0,b1*.6);col=mix(col,u_c1,b2*.5);col=mix(col,u_c2,b1*b2*.3);col*=.7+.3*smoothstep(1.,.0,uv.y);col+=vec3(smoothstep(.6,.8,n1)*smoothstep(.55,.75,n2)*.1)*u_c2;col*=.85+.15*(1.-smoothstep(.4,.95,length((uv-.5)*1.3)));col+=vec3(fract(sin(dot(uv+t,vec2(12.9898,78.233)))*43758.5453)*.015-.0075);gl_FragColor=vec4(col,1.);}`,
};
function _hexGL(h){h=h.replace('#','');return[parseInt(h.slice(0,2),16)/255,parseInt(h.slice(2,4),16)/255,parseInt(h.slice(4,6),16)/255];}
function _initGL(c){const st=c.dataset.shader||'aurora';const cols=c.dataset.colors.split(',').map(x=>_hexGL(x.trim()));const spd=parseFloat(c.dataset.speed)||.2;const gl=c.getContext('webgl',{alpha:false});if(!gl)return;function _c(t,s){const sh=gl.createShader(t);gl.shaderSource(sh,s);gl.compileShader(sh);return sh;}const prog=gl.createProgram();gl.attachShader(prog,_c(gl.VERTEX_SHADER,VERT));gl.attachShader(prog,_c(gl.FRAGMENT_SHADER,_S[st]||_S.aurora));gl.linkProgram(prog);gl.useProgram(prog);const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);const a=gl.getAttribLocation(prog,'a_pos');gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);gl.uniform3fv(gl.getUniformLocation(prog,'u_c0'),cols[0]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c1'),cols[1]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c2'),cols[2]);gl.uniform3fv(gl.getUniformLocation(prog,'u_c3'),cols[3]);const uT=gl.getUniformLocation(prog,'u_time'),uR=gl.getUniformLocation(prog,'u_res');function rs(){const d=Math.min(devicePixelRatio,2);c.width=c.clientWidth*d;c.height=c.clientHeight*d;gl.viewport(0,0,c.width,c.height);gl.uniform2f(uR,c.width,c.height);}rs();window.addEventListener('resize',rs);let s=performance.now();(function r(){gl.uniform1f(uT,(performance.now()-s)/1000*spd);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);requestAnimationFrame(r);})();}
document.querySelectorAll('canvas.bg').forEach(_initGL);'''

    n = len(slides)
    nav_js = f'''
let cur=0;const N={n},sl=[...document.querySelectorAll('.s')],dc=document.getElementById('dt'),bar=document.getElementById('progress');
for(let i=0;i<N;i++){{const b=document.createElement('button');b.className='dd';b.onclick=()=>go(i);dc.appendChild(b);}}
const dt=[...dc.querySelectorAll('.dd')];
function go(n){{if(n===cur||n<0||n>=N)return;sl[cur].classList.add('exit');sl[cur].classList.remove('on');dt[cur].classList.remove('on');setTimeout(()=>sl[cur-1>=0?cur-1:0].classList.remove('exit'),600);cur=n;sl[cur].classList.add('on');dt[cur].classList.add('on');bar.style.width=((cur+1)/N*100)+'%';}}
document.addEventListener('keydown',e=>{{if(['ArrowRight',' '].includes(e.key)){{e.preventDefault();go(cur+1);}}if(e.key==='ArrowLeft'){{e.preventDefault();go(cur-1);}}}});
sl[0].classList.add('on');dt[0].classList.add('on');bar.style.width=(1/N*100)+'%';'''

    global_css = f'''
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html,body{{height:100%;overflow:hidden;-webkit-font-smoothing:antialiased}}
body{{font-family:'Inter',system-ui,sans-serif;background:#000}}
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
h1,.h1{{font-family:'Inter',system-ui,sans-serif;font-size:clamp(42px,5vw,72px);font-weight:600;line-height:1.08;letter-spacing:-0.03em}}
h2,.h2{{font-family:'Inter',system-ui,sans-serif;font-size:clamp(28px,3.5vw,48px);font-weight:600;line-height:1.12;letter-spacing:-0.02em}}
.body{{font-size:clamp(16px,1.5vw,22px);line-height:1.6}}
.label{{font-size:11px;font-weight:600;letter-spacing:0.1em;text-transform:uppercase}}
.glass{{background:rgba(255,255,255,.04);backdrop-filter:blur(20px) saturate(1.2);border:1px solid rgba(255,255,255,.08);border-radius:16px}}
.grain{{position:absolute;inset:0;pointer-events:none;mix-blend-mode:overlay;background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}}
.vignette{{position:absolute;inset:0;pointer-events:none}}
@keyframes rise{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
.anim{{animation:rise .6s cubic-bezier(.16,1,.3,1) both}}
.d1{{animation-delay:0ms}}.d2{{animation-delay:80ms}}.d3{{animation-delay:160ms}}.d4{{animation-delay:240ms}}.d5{{animation-delay:320ms}}.d6{{animation-delay:400ms}}
.stat-value{{font-family:'Inter',monospace;font-size:clamp(48px,6vw,88px);font-weight:700;line-height:1;letter-spacing:-0.04em}}
.stat-label{{font-size:14px;font-weight:500;opacity:0.7;margin-top:8px}}
'''

    # Build sections
    sections = []
    for i, slide in enumerate(slides):
        intent = slide["intent"]
        use_shader = intent in ("title", "closing", "ask")
        is_dark = intent not in ("solution",)
        tension = tensions[i]
        
        if use_shader:
            bg_html = f'<canvas class="bg" data-shader="aurora" data-colors="{shader_c0},{shader_c1},{shader_c2},{shader_c3}" data-speed="{shader_speed}"></canvas>'
            bg_style = f"background:{flat_dark}"
        else:
            bg_html = ""
            bg_style = f"background:linear-gradient(160deg,{flat_dark},{flat_dark}ee)" if is_dark else f"background:{flat_light}"
        
        tc = text_primary if is_dark else "#1a1a1a"
        mc = text_secondary if is_dark else "#666666"
        
        content = render_slide(slide, accent, tc, mc, tension)
        
        section = f'''<section class="s" data-i="{i}">
<div class="si" style="{bg_style}">{bg_html}
<div style="position:relative;z-index:10">{content}</div>
<div class="grain" style="opacity:{grain_opacity}"></div>
<div class="vignette" style="background:radial-gradient(ellipse at center,transparent 0%,rgba(0,0,0,{vignette_strength}) 100%)"></div>
</div></section>'''
        sections.append(section)
    
    html = f'''<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{company} — Pitch Deck</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<style>{global_css}</style>
</head><body>
<div id="progress"></div>
<div id="dk">{"".join(sections)}</div>
<button class="nav" id="pv" onclick="go(cur-1)">&#8592;</button>
<button class="nav" id="nx" onclick="go(cur+1)">&#8594;</button>
<div id="dt"></div>
<script>{webgl_js}
{nav_js}</script>
</body></html>'''
    
    t_html = time.perf_counter() - t1
    t_total = time.perf_counter() - t0
    
    # Save
    os.makedirs("qa_outputs", exist_ok=True)
    output_path = "qa_outputs/medsync_healthcare_deck.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    
    # Report
    print(f"[2] HTML render: {t_html*1000:.2f}ms")
    print(f"    HTML size: {len(html):,} bytes ({len(html)/1024:.1f} KB)")
    print(f"\n" + "=" * 70)
    print(f"TOTAL LATENCY: {t_total*1000:.2f}ms")
    print("=" * 70)
    print(f"\nDeck: {company}")
    print(f"Industry: {industry}")
    print(f"Slides: {len(slides)}")
    print(f"Accent: {accent}")
    print(f"WebGL shader slides: title, ask, closing")
    print(f"\nTension curve: {' → '.join(f'{t:.2f}' for t in tensions)}")
    print(f"\nSaved to: {output_path}")
    print("Open in browser to view!")


def render_slide(slide, accent, tc, mc, tension):
    intent = slide["intent"]
    hl = slide.get("headline", "")
    sub = slide.get("subheadline", "")
    bullets = slide.get("bullets", [])
    stats = slide.get("stat_blocks", [])
    body = slide.get("body", "")
    
    boost = 1 + (tension - 0.5) * 0.15
    
    if intent in ("title", "closing"):
        return f'''<div style="display:flex;flex-direction:column;justify-content:center;height:100vh;padding:0 20px">
<h1 class="anim d1" style="color:{tc};font-size:{int(56*boost)}px">{hl}</h1>
{f'<p class="body anim d2" style="color:{mc};max-width:640px;margin-top:24px">{sub}</p>' if sub else ''}</div>'''
    
    elif intent == "problem":
        bl = "".join(f'<div class="anim d{i+2}" style="display:flex;gap:12px;margin-bottom:14px"><div style="width:6px;height:6px;background:{accent};border-radius:2px;margin-top:9px;flex-shrink:0"></div><span style="color:{mc};font-size:17px;line-height:1.5">{b}</span></div>' for i, b in enumerate(bullets[:5]))
        return f'''<div style="padding-top:60px"><div class="label anim d1" style="color:{accent};margin-bottom:12px">THE PROBLEM</div>
<h2 class="anim d2" style="color:{tc};margin-bottom:36px;max-width:700px">{hl}</h2>
<div style="max-width:700px">{bl}</div></div>'''
    
    elif intent == "solution":
        bl = "".join(f'<div class="anim d{i+4}" style="border-left:2px solid {accent};padding-left:16px;margin-bottom:12px;color:{tc};font-size:15px">{b}</div>' for i, b in enumerate(bullets[:4]))
        return f'''<div style="padding-top:60px"><div class="label anim d1" style="color:{accent};margin-bottom:12px">THE SOLUTION</div>
<h2 class="anim d2" style="color:{tc};margin-bottom:20px;max-width:700px">{hl}</h2>
<p class="body anim d3" style="color:{mc};max-width:620px;margin-bottom:28px">{body}</p>
{bl}</div>'''
    
    elif intent == "traction":
        st = "".join(f'<div class="glass anim d{i+2}" style="padding:32px;text-align:center"><div class="stat-value" style="color:{accent if i==0 else tc}">{s["value"]}</div><div class="stat-label" style="color:{mc}">{s["label"]}</div></div>' for i, s in enumerate(stats[:3]))
        return f'''<div style="padding-top:60px"><div class="label anim d1" style="color:{accent};margin-bottom:12px">TRACTION</div>
<h2 class="anim d2" style="color:{tc};margin-bottom:48px">{hl}</h2>
<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:24px">{st}</div></div>'''
    
    elif intent == "data":
        # Fake chart with CSS bars
        bars = "".join(f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:8px"><div style="width:100%;height:{h}px;background:linear-gradient(180deg,{accent},{accent}80);border-radius:4px 4px 0 0"></div><span style="font-size:11px;color:{mc}">{m}</span></div>' for m, h in [("Jan", 60), ("Feb", 95), ("Mar", 145), ("Apr", 205), ("May", 290), ("Jun", 410)])
        return f'''<div style="padding-top:60px"><div class="label anim d1" style="color:{accent};margin-bottom:12px">GROWTH</div>
<h2 class="anim d2" style="color:{tc};margin-bottom:48px">{hl}</h2>
<div class="anim d3" style="display:flex;gap:16px;height:450px;align-items:flex-end;padding:20px;background:rgba(255,255,255,0.02);border-radius:12px">{bars}</div></div>'''

    elif intent == "comparison":
        c = slide.get("comparison", {})
        rows = c.get("rows", [])
        rh = "".join(f'<div style="display:grid;grid-template-columns:1fr 80px 80px;gap:16px;padding:12px 0;border-bottom:1px solid rgba(255,255,255,0.08)"><span style="color:{tc}">{r["feature"]}</span><span style="color:#10b981;text-align:center">{"✓" if r["us"] is True else r["us"]}</span><span style="color:{mc};text-align:center">{"✗" if r["them"] is False else r["them"]}</span></div>' for r in rows)
        return f'''<div style="padding-top:60px"><h2 class="anim d1" style="color:{tc};margin-bottom:32px">{hl}</h2>
<div class="glass anim d2" style="padding:24px;max-width:600px">
<div style="display:grid;grid-template-columns:1fr 80px 80px;gap:16px;padding-bottom:12px;border-bottom:1px solid {accent}40"><span style="color:{mc};font-size:12px">Feature</span><span style="color:{accent};font-size:12px;text-align:center">{c.get("ours","Us")}</span><span style="color:{mc};font-size:12px;text-align:center">{c.get("theirs","Them")}</span></div>{rh}</div></div>'''
    
    elif intent == "team":
        team = slide.get("team", [])
        tm = "".join(f'<div class="glass anim d{i+2}" style="padding:24px"><div style="width:56px;height:56px;border-radius:50%;background:{m.get("accent",accent)};display:flex;align-items:center;justify-content:center;color:#fff;font-weight:600;font-size:18px">{m["initials"]}</div><div style="margin-top:16px;font-size:16px;font-weight:500;color:{tc}">{m["name"]}</div><div style="margin-top:4px;font-size:13px;color:{mc}">{m["role"]}</div></div>' for i, m in enumerate(team[:3]))
        return f'''<div style="padding-top:60px"><h2 class="anim d1" style="color:{tc};margin-bottom:40px">{hl}</h2>
<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:20px">{tm}</div></div>'''
    
    elif intent == "timeline":
        tl = slide.get("timeline", [])
        items = "".join(f'<div class="anim d{i+2}" style="display:flex;flex-direction:column;align-items:center"><div style="width:14px;height:14px;border-radius:50%;border:2px solid {accent};background:{accent if t.get("current") else "transparent"}"></div><div style="font-family:monospace;font-size:11px;color:{accent};margin-top:12px">{t["period"]}</div><div style="font-size:13px;color:{tc};margin-top:6px;text-align:center;max-width:130px">{t["label"]}</div></div>' for i, t in enumerate(tl))
        return f'''<div style="padding-top:80px"><h2 class="anim d1" style="color:{tc};margin-bottom:64px">{hl}</h2>
<div style="position:relative"><div style="position:absolute;left:0;right:0;top:6px;height:1px;background:{accent}40"></div>
<div style="display:grid;grid-template-columns:repeat({len(tl)},1fr)">{items}</div></div></div>'''
    
    elif intent == "ask":
        st = ""
        if stats:
            st = '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:24px;margin-top:48px">' + "".join(f'<div class="anim d{i+3}" style="text-align:center"><div style="font-family:monospace;font-size:32px;font-weight:700;color:{accent}">{s["value"]}</div><div style="font-size:12px;color:{mc};margin-top:4px">{s["label"]}</div></div>' for i, s in enumerate(stats[:3])) + '</div>'
        return f'''<div style="height:100vh;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center">
<div class="label anim d1" style="color:{accent};margin-bottom:16px">THE ASK</div>
<h1 class="anim d2" style="color:{tc};font-size:72px">{hl}</h1>
{f'<p class="body anim d3" style="color:{mc};margin-top:16px;max-width:500px">{sub}</p>' if sub else ''}{st}</div>'''
    
    return f'<div style="padding-top:60px"><h2 style="color:{tc}">{hl}</h2></div>'


if __name__ == "__main__":
    main()
