"""Hand-quality layouts + REAL system backgrounds (color_intelligence palette
+ texture_engine mesh gradient). Proves system files make a richer deck."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine.texture_engine import mesh_gradient, TexturePalette

palette = select_palette(company_name="QuantumPay", industry="fintech",
                         description="cross-border payments")
ACC = palette.accent          # bright accent
ACC2 = palette.accent_muted
INK = "#f7fafc"

# Build a mesh background per slide from the chosen palette (varying intensity)
def mesh_bg(i):
    tp = TexturePalette.from_accent(palette.accent, "dark")
    # nudge the base to the palette's flat dark for cohesion
    tp.base = palette.flat_dark or "#0a1628"
    out = mesh_gradient(tp, intensity=[0.75,0.6,0.7,0.55,0.72,0.66,0.58,0.7,0.6,0.74,0.8][i % 11], uid=f"m{i}")
    return out.html

# Slide inner content (hand-tuned layouts, same as handmade_v2)
SLIDES = [
('title','01','''<div class="si center">
  <div class="kick an" style="animation-delay:.05s">Series A · $12M Round</div>
  <h1 class="disp an" style="animation-delay:.12s">Quantum<span style="color:var(--acc)">Pay</span></h1>
  <p class="sub an" style="animation-delay:.2s;text-align:center">Cross-border payments at the speed of light</p>
</div>'''),
('problem','02','''<div class="si">
  <div class="kick an">The Problem</div>
  <h1 class="h1 an" style="animation-delay:.1s">Cross-border payments take <span style="color:var(--acc)">3–5 days</span> and cost up to <span style="color:var(--acc)">7%</span> in fees</h1>
  <p class="sub an" style="animation-delay:.18s">$156 trillion moves across borders annually. Businesses lose billions in delays and hidden FX spreads.</p>
  <div style="position:absolute;right:8vw;bottom:14vh;text-align:right">
    <div class="mega an" style="animation-delay:.3s;font-size:clamp(48px,7vw,84px)">$23<span style="font-size:.5em;color:var(--mut)">B</span></div>
    <div style="font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--mut)">Lost Annually</div>
  </div>
</div>'''),
('solution','03','''<div class="si">
  <div class="kick an">Our Solution</div>
  <h1 class="h1 an" style="animation-delay:.1s;max-width:14ch">Payments infrastructure that moves money as fast as data</h1>
  <div style="margin-top:40px">
    <div class="feat an" style="animation-delay:.2s"><div class="ic"><svg viewBox="0 0 24 24"><path d="M13 2 3 14h7l-1 8 10-12h-7l1-8z"/></svg></div><div><div class="t">Instant Settlement</div><div class="d">Real-time in under 10 seconds</div></div></div>
    <div class="feat an" style="animation-delay:.28s"><div class="ic"><svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg></div><div><div class="t">Bank-Grade Security</div><div class="d">End-to-end encryption, SOC 2 Type II</div></div></div>
    <div class="feat an" style="animation-delay:.36s"><div class="ic"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20a15 15 0 0 1 0-20z"/></svg></div><div><div class="t">150+ Countries</div><div class="d">One API for global coverage</div></div></div>
  </div>
</div>'''),
('how','04','''<div class="si center">
  <div class="kick an">How It Works</div>
  <h1 class="h1 an" style="animation-delay:.1s;text-align:center">Three steps to global payments</h1>
  <div class="steps">
    <div class="step an" style="animation-delay:.2s"><div class="n">1</div><div class="h2">Connect via API</div></div>
    <div class="step an" style="animation-delay:.3s"><div class="n">2</div><div class="h2">Convert instantly</div></div>
    <div class="step an" style="animation-delay:.4s"><div class="n">3</div><div class="h2">Deliver globally</div></div>
  </div>
</div>'''),
('market','05','''<div class="si center">
  <div class="kick an">Market Opportunity</div>
  <div class="mega an" style="animation-delay:.12s"><span class="u">$</span>156<span style="font-size:.45em;color:var(--mut)">T</span></div>
  <p class="sub an" style="animation-delay:.2s;text-align:center">Total cross-border payment volume annually</p>
  <div class="strip an" style="animation-delay:.3s">
    <div class="cell"><div class="v">$9.8T</div><div class="l">TAM</div></div>
    <div class="cell"><div class="v">$2.1T</div><div class="l">SAM</div></div>
    <div class="cell"><div class="v">$180B</div><div class="l">SOM</div></div>
  </div>
</div>'''),
('traction','06','''<div class="si">
  <div class="kick an">Traction</div>
  <div class="row" style="align-items:flex-end;gap:56px;margin-top:8px">
    <div class="an" style="animation-delay:.1s">
      <div class="mega" style="font-size:clamp(56px,9vw,118px)">$12.8<span style="font-size:.4em;color:var(--mut)">M</span></div>
      <div style="font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin-top:6px">Annual Recurring Revenue</div>
      <div style="display:inline-flex;align-items:center;gap:8px;margin-top:14px;padding:8px 16px;background:rgba(34,197,94,.12);border:1px solid rgba(34,197,94,.3);border-radius:30px"><span style="color:#22c55e">&#9650;</span><span class="mono" style="color:#22c55e;font-weight:700">+340% YoY</span></div>
    </div>
    <svg class="an" style="animation-delay:.25s" width="420" height="190" viewBox="0 0 420 190">
      <defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="ACCCOL" stop-opacity=".28"/><stop offset="1" stop-color="ACCCOL" stop-opacity="0"/></linearGradient></defs>
      <path d="M10 165 C 90 158 130 140 200 120 C 280 96 330 60 410 28 L410 180 L10 180 Z" fill="url(#tg)"/>
      <path d="M10 165 C 90 158 130 140 200 120 C 280 96 330 60 410 28" fill="none" stroke="ACCCOL" stroke-width="3" stroke-linecap="round"/>
      <circle cx="410" cy="28" r="5" fill="#fff" stroke="ACCCOL" stroke-width="2"/>
    </svg>
  </div>
  <div class="strip an" style="animation-delay:.36s">
    <div class="cell"><div class="v">2,400+</div><div class="l">Businesses</div></div>
    <div class="cell"><div class="v">$4.2B</div><div class="l">Processed</div></div>
    <div class="cell"><div class="v">98.7%</div><div class="l">Uptime</div></div>
  </div>
</div>'''),
('whyus','07','''<div class="si">
  <div class="kick an">Why We Win</div>
  <h1 class="h1 an" style="animation-delay:.1s;max-width:13ch">We built the infrastructure others rent</h1>
  <div style="margin-top:34px;max-width:600px">
    <div class="feat an" style="animation-delay:.18s;margin-bottom:16px"><div class="ic"><svg viewBox="0 0 24 24"><path d="M13 2 3 14h7l-1 8 10-12h-7l1-8z"/></svg></div><div><div class="t">10&#215; faster settlement than legacy rails</div></div></div>
    <div class="feat an" style="animation-delay:.24s;margin-bottom:16px"><div class="ic"><svg viewBox="0 0 24 24"><path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg></div><div><div class="t">70% lower fees than traditional banks</div></div></div>
    <div class="feat an" style="animation-delay:.3s;margin-bottom:16px"><div class="ic"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M2 12h20"/></svg></div><div><div class="t">Single API for 150+ countries</div></div></div>
    <div class="feat an" style="animation-delay:.36s"><div class="ic"><svg viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg></div><div><div class="t">Built-in compliance for 40+ jurisdictions</div></div></div>
  </div>
</div>'''),
('business','08','''<div class="si">
  <div class="kick an">Business Model</div>
  <h1 class="h1 an" style="animation-delay:.1s;max-width:16ch">Revenue-per-transaction with strong unit economics</h1>
  <div class="bm">
    <div class="list an" style="animation-delay:.2s">
      <div class="li"><div><div class="lab">Transaction Fee</div><div class="meta">0.5% per transfer</div></div><div class="pct">65%</div></div>
      <div class="li"><div><div class="lab">FX Spread</div><div class="meta">15–30 bps</div></div><div class="pct">25%</div></div>
      <div class="li"><div><div class="lab">Enterprise SaaS</div><div class="meta">Platform licensing</div></div><div class="pct">10%</div></div>
    </div>
    <div class="econ an" style="animation-delay:.3s">
      <div class="kick" style="margin-bottom:16px">Unit Economics</div>
      <div class="e"><div class="v">8.2&#215;</div><div class="l">LTV : CAC</div></div>
      <div class="e"><div class="v">72%</div><div class="l">Gross Margin</div></div>
      <div class="e" style="margin-bottom:0"><div class="v">4 mo</div><div class="l">CAC Payback</div></div>
    </div>
  </div>
</div>'''),
('team','09','''<div class="si">
  <div class="kick an">The Team</div>
  <h1 class="h1 an" style="animation-delay:.1s;max-width:16ch">Built by operators who've scaled global payments</h1>
  <p class="sub an" style="animation-delay:.16s">Combined 40+ years at Stripe, Google, Goldman, and PayPal.</p>
  <div class="cards">
    <div class="card an" style="animation-delay:.22s"><div class="nm">Sarah Chen</div><div class="rl">CEO</div><div class="bi">Ex-Stripe &middot; Stanford MBA</div></div>
    <div class="card an" style="animation-delay:.28s"><div class="nm">Marcus Webb</div><div class="rl">CTO</div><div class="bi">Ex-Google &middot; Built GPay</div></div>
    <div class="card an" style="animation-delay:.34s"><div class="nm">David Park</div><div class="rl">CFO</div><div class="bi">Ex-Goldman VP</div></div>
    <div class="card an" style="animation-delay:.4s"><div class="nm">Elena Ruiz</div><div class="rl">VP Eng</div><div class="bi">Ex-Plaid &middot; PayPal</div></div>
  </div>
</div>'''),
('roadmap','10','''<div class="si center">
  <div class="kick an">Roadmap</div>
  <h1 class="h1 an" style="animation-delay:.1s;text-align:center">Path to $100M ARR</h1>
  <div class="tl">
    <div class="ph an" style="animation-delay:.2s;border-color:rgba(34,197,94,.35);background:rgba(34,197,94,.06)"><div class="q" style="color:#22c55e">Q1 2025</div><div class="e">LATAM Expansion</div></div>
    <div class="ph an" style="animation-delay:.28s"><div class="q">Q3 2025</div><div class="e">$50M ARR</div></div>
    <div class="ph an" style="animation-delay:.36s"><div class="q">Q1 2026</div><div class="e">APAC Launch</div></div>
    <div class="ph an" style="animation-delay:.44s"><div class="q">Q4 2026</div><div class="e">Series B</div></div>
  </div>
</div>'''),
('ask','11','''<div class="si center">
  <div class="kick an">The Ask</div>
  <div class="mega an" style="animation-delay:.12s"><span class="u">$</span>12<span style="font-size:.45em;color:var(--mut)">M</span></div>
  <p class="sub an" style="animation-delay:.2s;text-align:center;font-size:22px">Series A — to scale infrastructure and go global</p>
  <div class="strip an" style="animation-delay:.3s">
    <div class="cell"><div class="v">40%</div><div class="l">Engineering</div></div>
    <div class="cell"><div class="v">35%</div><div class="l">Go-to-Market</div></div>
    <div class="cell"><div class="v">25%</div><div class="l">Compliance</div></div>
  </div>
  <p class="sub an" style="animation-delay:.4s;text-align:center;margin-top:34px;color:var(--mut);font-size:15px">sarah@quantumpay.io</p>
</div>'''),
]

CSS = open(os.path.join("qa_outputs","handmade_v2.html"), encoding="utf-8").read()
CSS = CSS[CSS.index("<style>")+7 : CSS.index("</style>")]
# swap accent vars to palette accent
CSS = CSS.replace("--acc:#38bdf8;","--acc:%s;"%ACC).replace("--acc2:#0ea5e9;","--acc2:%s;"%ACC2)

sections = []
for i,(kind,no,inner) in enumerate(SLIDES):
    inner = inner.replace("ACCCOL", ACC)
    bg = mesh_bg(i)
    on = " on" if i==0 else ""
    sections.append(
        f'<section class="s{on}"><div class="bg">{bg}</div><div class="vig"></div>'
        f'{inner}<div class="brand">QuantumPay</div><div class="pageno">{no} / 11</div></section>'
    )

nav = '''<button class="nav" id="pv" onclick="go(cur-1)">&#8592;</button>
<button class="nav" id="nx" onclick="go(cur+1)">&#8594;</button><div id="dots"></div>
<script>
var sl=[...document.querySelectorAll('.s')],N=sl.length,cur=0;
var dots=document.getElementById('dots'),bar=document.getElementById('bar');
for(var i=0;i<N;i++){var b=document.createElement('button');b.className='dot'+(i===0?' on':'');b.onclick=(function(k){return function(){go(k)}})(i);dots.appendChild(b);}
var dd=[...dots.children];
function go(n){if(n<0||n>=N||n===cur)return;sl[cur].classList.remove('on');dd[cur].classList.remove('on');cur=n;sl[cur].classList.add('on');dd[cur].classList.add('on');bar.style.width=((cur+1)/N*100)+'%';}
document.addEventListener('keydown',function(e){if(['ArrowRight',' '].includes(e.key)){e.preventDefault();go(cur+1)}if(e.key==='ArrowLeft'){e.preventDefault();go(cur-1)}});
bar.style.width=(1/N*100)+'%';
</script>'''

html = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>QuantumPay — Mesh</title>'
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@600;700;800&display=swap" rel="stylesheet">'
        f'<style>{CSS}</style></head><body><div id="bar"></div><div id="dk">'
        + "".join(sections) + "</div>" + nav + "</body></html>")

out = os.path.join("qa_outputs","handmade_mesh.html")
with open(out,"w",encoding="utf-8") as f: f.write(html)
print("WROTE", out, "LEN", len(html), "PALETTE", palette.name, ACC)
