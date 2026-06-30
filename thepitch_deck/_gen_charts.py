"""Working chart showcase — renders every chart in advanced_dataviz.py with the
deep_ocean palette. (The chart_lab_v3.html lab is broken/truncated.)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine import advanced_dataviz as v
from app.services.v4.rendering_engine.premium_renderer import _mix_hex

p = select_palette(company_name="QuantumPay", industry="fintech")
ACC = p.accent; base = p.flat_dark or "#0a1628"; mid = p.shader_c0
top = _mix_hex(base, mid, 0.62); deep = _mix_hex(base, "#05080f", 0.5)
GRAD = (f"radial-gradient(75% 75% at 80% 18%, {ACC}66 0%, transparent 64%),"
        f"linear-gradient(150deg, {top} 0%, {base} 55%, {deep} 100%)")
cfg = v.VizConfig(accent=ACC, accent_muted=p.accent_muted, text_color="#fff",
                  text_muted="rgba(255,255,255,.45)", grid_color="rgba(255,255,255,.07)",
                  width=560, height=300)

charts = []
def add(name, desc, fn):
    try:
        svg = fn()
    except Exception as e:
        svg = f'<div style="color:#f87171;padding:20px;font-size:12px">render error: {e}</div>'
    charts.append((name, desc, svg))

add("Annotated Growth Curve", "Traction / revenue trajectory",
    lambda: v.annotated_growth_curve([{"label":l,"value":val} for l,val in
        [("Q1",180),("Q2",320),("Q3",640),("Q4",1280),("Q5",2400),("Q6",4200)]], cfg))
add("Proportional Circles", "TAM / SAM / SOM market sizing",
    lambda: v.proportional_circles([{"label":"TAM","value":840,"display":"$840B"},
        {"label":"SAM","value":120,"display":"$120B"},{"label":"SOM","value":12,"display":"$12B"}], cfg))
add("Slope Chart", "Before → after change",
    lambda: v.slope_chart([{"label":"Settlement","before":5,"after":0.2,"display_before":"5 days","display_after":"10 sec"},
        {"label":"Fees","before":7,"after":0.5,"display_before":"7%","display_after":"0.5%"}], cfg))
add("Waterfall", "How ARR built up",
    lambda: v.waterfall_chart([{"label":"Start","value":180,"type":"start"},
        {"label":"New","value":420,"type":"add"},{"label":"Expansion","value":280,"type":"add"},
        {"label":"Churn","value":-90,"type":"sub"},{"label":"End","value":790,"type":"end"}], cfg))
add("Lollipop", "Ranking vs competitors",
    lambda: v.lollipop_chart([{"label":"QuantumPay","value":95,"display":"95","highlight":True},
        {"label":"Stripe","value":72,"display":"72"},{"label":"Adyen","value":64,"display":"64"},
        {"label":"Legacy","value":28,"display":"28"}], cfg))
add("Dumbbell", "Gap before/after",
    lambda: v.dumbbell_chart([{"label":"Cost","start":72,"end":24,"start_label":"72%","end_label":"24%"},
        {"label":"Time","start":88,"end":12,"start_label":"88%","end_label":"12%"}], cfg))
add("Funnel", "Conversion pipeline",
    lambda: v.funnel_chart([{"label":"Visitors","value":10000,"display":"10K"},
        {"label":"Signups","value":3200,"display":"3.2K"},{"label":"Active","value":1800,"display":"1.8K"},
        {"label":"Paid","value":800,"display":"800"}], cfg))
add("Waffle", "Composition (parts of 100%)",
    lambda: v.waffle_chart([{"label":"Transaction","value":65,"color":ACC},
        {"label":"FX","value":25,"color":p.accent_muted},{"label":"SaaS","value":10,"color":"#7dd3fc"}], cfg))
add("Radial Gauge", "Single KPI progress",
    lambda: v.radial_gauge(73, 100, cfg, label="of goal", display="73%", size=200))
add("Gauge Dashboard", "Multiple KPIs",
    lambda: v.gauge_dashboard([{"label":"NPS","value":72,"max":100,"display":"72"},
        {"label":"Retention","value":97,"max":100,"display":"97%"},
        {"label":"Growth","value":312,"max":400,"display":"312%"}], cfg))
add("Sparkline Metrics", "KPI strip with trends",
    lambda: v.sparkline_metrics([{"label":"MRR","value":"$1.05M","trend":[180,280,420,580,780,1050],"direction":"up"},
        {"label":"Users","value":"24K","trend":[4,8,11,16,20,24],"direction":"up"},
        {"label":"Churn","value":"1.8%","trend":[4,3.5,3,2.4,2,1.8],"direction":"down"}], cfg))

tiles = "".join(f'''<div class="tile">
  <div class="bg" style="background:{GRAD}">
    <div class="chart">{svg}</div>
  </div>
  <div class="cap">{name} <span class="dim">· {desc}</span></div>
</div>''' for name, desc, svg in charts)

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Charts</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@700&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#06080d;color:#fff;font-family:Inter,sans-serif;padding:34px}}
h1{{font-size:21px;font-weight:700}}
.sub{{color:rgba(255,255,255,.5);font-size:13px;margin:6px 0 24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:20px}}
.tile{{border-radius:14px;overflow:hidden;border:1px solid rgba(255,255,255,.08);background:#0a0d14}}
.bg{{position:relative;min-height:300px;display:flex;align-items:center;justify-content:center;padding:30px}}
.chart{{position:relative;z-index:2;width:100%;display:flex;align-items:center;justify-content:center}}
.cap{{padding:14px 18px;font-family:'JetBrains Mono';font-weight:700;font-size:13px}}
.dim{{color:rgba(255,255,255,.45);font-weight:400;font-family:Inter;font-size:11px}}
</style></head><body>
<h1>Charts — advanced_dataviz.py ({len(charts)} working types)</h1>
<div class="sub">deep_ocean palette. These are the REAL production charts. Tell me which are premium (keep) vs cheap (cut).</div>
<div class="grid">{tiles}</div>
</body></html>'''

out = os.path.join("qa_outputs","charts.html")
with open(out,"w",encoding="utf-8") as f: f.write(html)
print("WROTE", out, "charts:", len(charts))
