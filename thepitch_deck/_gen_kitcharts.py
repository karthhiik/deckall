"""Render html_transformer kit charts (bar/line/area/pie/radar) standalone."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4 import html_transformer as ht

p = select_palette(company_name="QuantumPay", industry="fintech")
ACC = p.accent
chart_cols = [p.chart_primary, p.chart_secondary, p.chart_tertiary, p.accent_muted]

bar_line_data = [{"x": q, "revenue": v} for q, v in
                 [("Q1",180),("Q2",320),("Q3",640),("Q4",1280),("Q5",2400),("Q6",4200)]]
pie_data = [{"name":"Transaction","value":65},{"name":"FX","value":25},{"name":"SaaS","value":10}]

cases = [
  ("Bar", lambda: ht._render_chart_svg(chart_type="bar", data=bar_line_data, x_key="x",
        y_keys=["revenue"], series_labels={"revenue":"Revenue"}, value_key="revenue", name_key="x")),
  ("Line", lambda: ht._render_chart_svg(chart_type="line", data=bar_line_data, x_key="x",
        y_keys=["revenue"], series_labels={"revenue":"Revenue"}, value_key="revenue", name_key="x")),
  ("Area", lambda: ht._render_chart_svg(chart_type="area", data=bar_line_data, x_key="x",
        y_keys=["revenue"], series_labels={"revenue":"Revenue"}, value_key="revenue", name_key="x")),
  ("Pie", lambda: ht._render_chart_svg(chart_type="pie", data=pie_data, x_key="name",
        y_keys=[], series_labels={}, value_key="value", name_key="name")),
]

tiles=[]
for name, fn in cases:
    try: svg = fn()
    except Exception as e: svg = f'<div style="color:#f87171">error: {e}</div>'
    tiles.append(f'<div class="tile"><div class="frame">{svg}</div><div class="cap">{name}</div></div>')

vars_css = ";".join(f"--color-chart-{i+1}:{c}" for i,c in enumerate(chart_cols))
html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Kit Charts</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#06080d;color:#fff;font-family:Inter,sans-serif;padding:34px;
  {vars_css};--color-text-muted:rgba(255,255,255,.45);--color-text-secondary:rgba(255,255,255,.6);
  --color-primary:{ACC};--color-background:#0a1628}}
h1{{font-size:20px;font-weight:700}} .sub{{color:rgba(255,255,255,.5);font-size:13px;margin:6px 0 24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(440px,1fr));gap:20px}}
.tile{{border-radius:14px;overflow:hidden;border:1px solid rgba(255,255,255,.08);background:#0a0d14}}
.frame{{position:relative;aspect-ratio:16/9;background:#0a1628;padding:24px;display:flex;align-items:center;justify-content:center}}
.frame .chart-svg{{width:100%;height:100%}}
.cap{{padding:13px 16px;font-weight:700;font-size:14px}}
.chart-grid line,.chart-grid-line{{stroke:rgba(255,255,255,.08);stroke-width:1}}
.chart-axis text{{fill:rgba(255,255,255,.45);font-size:11px;font-family:Inter}}
.chart-bar{{}} .chart-line{{fill:none;stroke-width:2.5}} .chart-area{{stroke:none;opacity:.28}}
.chart-pie-slice{{stroke:#0a1628;stroke-width:2}}
.chart-legend{{display:flex;gap:14px;flex-wrap:wrap;margin-top:10px;font-size:12px;color:rgba(255,255,255,.6);justify-content:center}}
.chart-legend-dot{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:middle}}
</style></head><body>
<h1>html_transformer — kit charts (bar / line / area / pie)</h1>
<div class="sub">The deterministic React-kit charts. Basic but reliable. Compare to the richer advanced_dataviz + chart_lab sets.</div>
<div class="grid">{"".join(tiles)}</div>
</body></html>'''
open('qa_outputs/kit_charts.html','w',encoding='utf-8').write(html)
print("WROTE qa_outputs/kit_charts.html")
