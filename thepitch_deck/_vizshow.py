"""Full gallery of EVERY chart in advanced_dataviz.py — to see the actual visuals."""
import sys, io
sys.path.insert(0, '.')
from app.services.v4.rendering_engine import advanced_dataviz as v

cfg = v.VizConfig(accent="#6366f1", accent_muted="#4f46e5", text_color="#ffffff",
                  text_muted="rgba(255,255,255,.45)", width=600, height=300, glow=True)

charts = []
def add(name, fn):
    try:
        charts.append((name, fn()))
    except Exception as e:
        charts.append((name + "  [ERROR]", f"<pre style='color:#f88;font:11px monospace'>{type(e).__name__}: {e}</pre>"))

add("annotated_growth_curve + benchmark", lambda: v.titled_viz(
    v.annotated_growth_curve(
        [{"label":"Q1","value":180},{"label":"Q2","value":240},{"label":"Q3","value":410},{"label":"Q4","value":760},{"label":"Q1'26","value":1280}],
        cfg, annotations=[{"index":2,"text":"Enterprise tier shipped","side":"top"}],
        benchmark={"series":[180,210,250,300,360],"label":"Industry pace"}),
    cfg, insight="ARR grew 7× to $1.28M in 15 months", sub="Q1'23 – Q1'26 · outpacing the industry 3×"))
add("growth_slope", lambda: v.growth_slope(
    [{"label":"2023","value":180,"display":"$180K"},{"label":"2026","value":1280,"display":"$1.28M"}], cfg))
add("growth_columns", lambda: v.growth_columns(
    [{"label":"Q1","value":180,"display":"$180K"},{"label":"Q2","value":300},{"label":"Q3","value":540},{"label":"Q4","value":980,"display":"$980K"}], cfg))
add("slope_chart", lambda: v.slope_chart(
    [{"label":"Mobile","before":72,"after":24},{"label":"Web","before":40,"after":61},{"label":"API","before":12,"after":80}], cfg))
add("waterfall_chart", lambda: v.waterfall_chart(
    [{"label":"Start","value":100,"type":"start"},{"label":"New","value":60,"type":"add"},{"label":"Churn","value":-25,"type":"subtract"},{"label":"End","value":135,"type":"total"}], cfg))
add("radial_gauge", lambda: v.radial_gauge(72, 100, cfg, label="NPS", display="72"))
add("gauge_dashboard", lambda: v.gauge_dashboard(
    [{"label":"NPS","value":72,"max":100,"display":"72"},{"label":"Retention","value":97,"max":100,"display":"97%"},{"label":"Growth","value":312,"max":400,"display":"312%"}], cfg))
add("lollipop_chart", lambda: v.lollipop_chart(
    [{"label":"Us","value":95,"display":"95%","highlight":True},{"label":"Rival A","value":61,"display":"61%"},{"label":"Rival B","value":48,"display":"48%"},{"label":"Legacy","value":30,"display":"30%"}], cfg))
add("dumbbell_chart", lambda: v.dumbbell_chart(
    [{"label":"Settlement","start":72,"end":11,"start_label":"72h","end_label":"11s"},{"label":"Cost","start":48,"end":9,"start_label":"4.8%","end_label":"0.9%"}], cfg, after_label="After Verdant"))
add("waffle_chart", lambda: v.waffle_chart(
    [{"label":"Eng","value":45,"color":"#6366f1"},{"label":"Sales","value":30,"color":"#818cf8"},{"label":"Ops","value":25,"color":"#c7d2fe"}], cfg))
add("funnel_chart", lambda: v.funnel_chart(
    [{"label":"Visitors","value":10000},{"label":"Signups","value":3200},{"label":"Activated","value":1400},{"label":"Paying","value":520}], cfg))
add("proportional_circles + benchmark", lambda: v.titled_viz(
    v.proportional_circles(
        [{"label":"TAM","value":840,"display":"$840B"},{"label":"SAM","value":120,"display":"$120B"},{"label":"SOM","value":12,"display":"$12B"}],
        cfg, benchmark={"value":45,"label":"Reachable in 3 yrs"}),
    cfg, insight="A $120B serviceable market, $45B reachable within 3 years", align="center"))

add("funnel + insight title", lambda: v.titled_viz(
    v.funnel_chart([{"label":"Visitors","value":10000},{"label":"Signups","value":3200},{"label":"Activated","value":1400},{"label":"Paying","value":520}], cfg),
    cfg, insight="5.2% of visitors convert to paying — 3× the SaaS median", sub="Last 90 days · n=10,000"))
add("sparkline_metrics", lambda: v.sparkline_metrics(
    [{"label":"MRR","value":"$1.05M","trend":[180,280,420,580,780,1050],"direction":"up"},
     {"label":"Churn","value":"1.2%","trend":[4,3.4,2.8,2.1,1.6,1.2],"direction":"down"},
     {"label":"NRR","value":"134%","trend":[108,114,120,126,130,134],"direction":"up"}], cfg))
add("payback_curve", lambda: v.payback_curve(
    cfg, payback_months=4, ltv_cac=8.2, horizon_months=36, benchmark_months=18,
    ltv_display="8.2×", cac_display="−1× CAC"))
add("capability_matrix", lambda: v.capability_matrix(cfg,
    columns=[{"name":"Us","hero":True},{"name":"Rival A"},{"name":"Legacy"}],
    rows=[{"label":"Real-time","decisive":True,"values":[2,1,0]},{"label":"Evidence-linked","decisive":True,"values":[2,0,0]},
          {"label":"Self-serve","values":[2,2,1]},{"label":"Compliance","values":[2,1,2]}]))
add("auto_visualize: ranking", lambda: v.auto_visualize("competitor ranking",
    [{"label":"Us","value":92},{"label":"A","value":61},{"label":"B","value":48},{"label":"C","value":30}], cfg))
add("render_growth: area_curve", lambda: v.render_growth("area_curve",
    [{"label":"Q1","value":180},{"label":"Q2","value":320},{"label":"Q3","value":610},{"label":"Q4","value":1100}], cfg))

cards = []
for title, svg in charts:
    cards.append(
        f'<div style="background:linear-gradient(160deg,#0c1020,#070912);border:1px solid rgba(255,255,255,.06);'
        f'border-radius:18px;padding:24px;margin:14px;width:640px;min-height:300px;box-shadow:0 30px 80px rgba(0,0,0,.5);'
        f'display:flex;flex-direction:column">'
        f'<div style="color:#8b93b8;font:12px monospace;margin-bottom:14px">{title}</div>'
        f'<div style="flex:1;display:flex;align-items:center;justify-content:center">{svg}</div></div>')

io.open(r"qa_outputs\_vizshow.html", "w", encoding="utf-8").write(
    '<!doctype html><body style="background:#04050c;margin:0;padding:24px;display:flex;flex-wrap:wrap;'
    'justify-content:center;font-family:Inter,system-ui,sans-serif">' + ''.join(cards) + '</body>')
print("wrote qa_outputs/_vizshow.html  charts:", len(charts),
      "  errors:", sum(1 for n,_ in charts if "ERROR" in n))
