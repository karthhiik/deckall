"""Pre-render ALL chart_lab_v3 variants via node into a static showcase that
always displays (no fragile in-browser init)."""
import re, subprocess, json, os
d = open('app/services/v4/rendering_engine/tests/chart_lab_v3.html', encoding='utf-8').read()
main = max(re.findall(r'<script>(.*?)</script>', d, re.S), key=len)

harness = r'''
function _el(){return {classList:{add:function(){},remove:function(){},toggle:function(){}},
  appendChild:function(){}, querySelectorAll:function(){return [];}, style:{}, innerHTML:'',
  setAttribute:function(){}, dataset:{}, children:[], textContent:''};}
global.document={getElementById:function(){return _el();},createElement:function(){return _el();},
  querySelectorAll:function(){return [];},addEventListener:function(){}};
global.window={}; global.performance={now:function(){return 0;}}; global.requestAnimationFrame=function(){};
'''
runner = harness + main + '''
var out={};
Object.keys(CHARTS).forEach(function(k){
  var ch=CHARTS[k];
  (ch.vars||[ch.cur]).forEach(function(vn){
    ch.cur=vn;
    try{ out[k+'__'+vn]={name:ch.name,html:ch.render()}; }
    catch(e){ out[k+'__'+vn]={name:ch.name,html:'<div style="color:red">'+e.message+'</div>'}; }
  });
});
process.stdout.write(JSON.stringify(out));
'''
open('_run.js','w',encoding='utf-8').write(runner)
r = subprocess.run(['node','_run.js'], capture_output=True, text=True, timeout=40)
data = json.loads(r.stdout)
print("variants:", len(data))

# group by chart type
groups = {}
for key, obj in data.items():
    chart, variant = key.split("__")
    groups.setdefault(chart, {"name": obj["name"], "items": []})
    groups[chart]["items"].append((variant, obj["html"]))

sections = []
for chart, g in groups.items():
    tiles = "".join(f'''<div class="tile">
  <div class="frame">{html}</div>
  <div class="cap"><span class="v">{variant}</span></div>
</div>''' for variant, html in g["items"])
    sections.append(f'''<section class="cat">
  <div class="cathead"><h2>{g["name"]}</h2><span class="count">{len(g["items"])} variants</span></div>
  <div class="row">{tiles}</div>
</section>''')

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Chart Lab — by category</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#06080d;color:#fff;font-family:Inter,sans-serif;padding:34px 40px 60px}}
h1{{font-size:23px;font-weight:800}}
.sub{{color:rgba(255,255,255,.5);font-size:13px;margin:6px 0 30px}}
.cat{{margin-bottom:46px}}
.cathead{{display:flex;align-items:baseline;gap:14px;margin-bottom:16px;padding-bottom:12px;border-bottom:1px solid rgba(255,255,255,.1)}}
.cathead h2{{font-size:18px;font-weight:700;font-family:'JetBrains Mono';color:#fff}}
.count{{font-size:11px;color:#4ade80;letter-spacing:.08em;text-transform:uppercase}}
.row{{display:grid;grid-template-columns:repeat(auto-fill,minmax(480px,1fr));gap:22px}}
.tile{{border-radius:14px;overflow:hidden;border:1px solid rgba(255,255,255,.08);background:#0a0d14}}
.frame{{position:relative;aspect-ratio:16/9;background:#111;overflow:hidden}}
.cap{{padding:12px 16px;font-size:13px;font-family:'JetBrains Mono'}}
.v{{color:#a5b4fc;font-weight:600}}
</style></head><body>
<h1>Chart Lab — by category</h1>
<div class="sub">{len(groups)} chart types · {len(data)} total variants. Each row = one chart type and its variants.</div>
{"".join(sections)}
</body></html>'''
open('qa_outputs/chartlab_all.html','w',encoding='utf-8').write(html)
print("WROTE qa_outputs/chartlab_all.html  groups:", len(groups))
