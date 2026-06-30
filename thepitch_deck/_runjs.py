import re, subprocess
d = open('app/services/v4/rendering_engine/tests/chart_lab_v3.html', encoding='utf-8').read()
main = max(re.findall(r'<script>(.*?)</script>', d, re.S), key=len)
# minimal DOM stub + run, catch errors per chart
harness = r'''
var _els={};
function _el(){return {classList:{add:function(){},remove:function(){},toggle:function(){}},
  appendChild:function(){}, querySelectorAll:function(){return [];}, style:{}, set innerHTML(v){}, get innerHTML(){return '';},
  setAttribute:function(){}, dataset:{}, children:[], textContent:''};}
global.document={getElementById:function(id){return _els[id]||(_els[id]=_el());},
  createElement:function(){return _el();}, querySelectorAll:function(){return [];},
  addEventListener:function(){}};
global.window={}; global.performance={now:function(){return 0;}};
global.requestAnimationFrame=function(){};
'''
runner = harness + main + '''
// now try every chart + variant
var report=[];
Object.keys(CHARTS).forEach(function(k){
  var ch=CHARTS[k];
  (ch.vars||[ch.cur]).forEach(function(vn){
    ch.cur=vn;
    try{ var out=ch.render(); report.push(k+'/'+vn+'  OK  '+(out?out.length:0)); }
    catch(e){ report.push(k+'/'+vn+'  ERROR  '+e.message); }
  });
});
console.log(report.join(String.fromCharCode(10)));
'''
open('_run.js','w',encoding='utf-8').write(runner)
r = subprocess.run(['node','_run.js'], capture_output=True, text=True, timeout=30)
print("RC", r.returncode)
print(r.stdout[:3000])
print("ERR", r.stderr[:2000])
