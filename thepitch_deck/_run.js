
function _el(){return {classList:{add:function(){},remove:function(){},toggle:function(){}},
  appendChild:function(){}, querySelectorAll:function(){return [];}, style:{}, innerHTML:'',
  setAttribute:function(){}, dataset:{}, children:[], textContent:''};}
global.document={getElementById:function(){return _el();},createElement:function(){return _el();},
  querySelectorAll:function(){return [];},addEventListener:function(){}};
global.window={}; global.performance={now:function(){return 0;}}; global.requestAnimationFrame=function(){};

// ══════════════════════════════════════════════════════════════════
// CONFIGURATION
// ══════════════════════════════════════════════════════════════════
var C={mode:'dark',anim:true,accent:'#6366F1'};
var COL={
dark:{bg:'#111111',fg:'#ffffff',sub:'rgba(255,255,255,0.75)',body:'rgba(255,255,255,0.55)',mut:'rgba(255,255,255,0.35)',dim:'rgba(255,255,255,0.15)',grd:'rgba(255,255,255,0.06)',srf:'rgba(255,255,255,0.03)'},
light:{bg:'#ffffff',fg:'#111111',sub:'rgba(0,0,0,0.75)',body:'rgba(0,0,0,0.55)',mut:'rgba(0,0,0,0.35)',dim:'rgba(0,0,0,0.15)',grd:'rgba(0,0,0,0.08)',srf:'rgba(0,0,0,0.03)'}
};
function col(){return COL[C.mode];}
function setMode(m){C.mode=m;document.getElementById('bDark').classList.toggle('act',m==='dark');document.getElementById('bLight').classList.toggle('act',m==='light');document.getElementById('frame').style.background=col().bg;render();}
function setAnim(a){C.anim=a;document.getElementById('bAnimOn').classList.toggle('act',a);document.getElementById('bAnimOff').classList.toggle('act',!a);render();}

// Helpers
function fmt(n){if(n>=1000000)return'$'+(n/1000000).toFixed(1)+'M';if(n>=1000)return'$'+(n/1000).toFixed(0)+'K';return'$'+n;}
function fmtPct(n){return n+'%';}
function fmtNum(n){if(n>=1000000)return(n/1000000).toFixed(1)+'M';if(n>=1000)return(n/1000).toFixed(0)+'K';return n.toString();}
function ease(t){return t<0.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;} // ease-in-out cubic

// ══════════════════════════════════════════════════════════════════
// CHART DEFINITIONS
// ══════════════════════════════════════════════════════════════════
var CHARTS={

// ─────────────────────────────────────────────────────────────────
// 1. BIG NUMBER - The Hero Metric (clean, direct, powerful)
// ─────────────────────────────────────────────────────────────────
bigNumber:{
  name:'Big Number',
  desc:'Hero metrics that command attention',
  tier:1,
  vars:['minimal','withContext','withTrend','counter'],
  cur:'minimal',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    
    // MINIMAL - Just the number. Nothing else. Let it breathe.
    if(v==='minimal'){
      var anim=C.anim?'<style>@keyframes bnFade{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:translateY(0)}}.bn{animation:bnFade 0.8s cubic-bezier(0.16,1,0.3,1) forwards;opacity:0}</style>':'';
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:80px">'+
        '<div class="bn" style="font-size:11px;font-weight:500;color:'+o.mut+';letter-spacing:0.15em;text-transform:uppercase;margin-bottom:24px">Annual Recurring Revenue</div>'+
        '<div class="bn" style="animation-delay:0.1s;font-family:JetBrains Mono;font-size:clamp(80px,15vw,180px);font-weight:700;color:'+o.fg+';letter-spacing:-0.03em;line-height:1">$8.2M</div>'+
      '</div>';
    }
    
    // WITH CONTEXT - Number with supporting context below
    if(v==='withContext'){
      var anim=C.anim?'<style>@keyframes wcFade{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}.wc{animation:wcFade 0.7s cubic-bezier(0.16,1,0.3,1) forwards;opacity:0}</style>':'';
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px">'+
        '<div class="wc" style="font-size:11px;font-weight:500;color:'+a+';letter-spacing:0.12em;text-transform:uppercase;margin-bottom:20px">Annual Recurring Revenue</div>'+
        '<div class="wc" style="animation-delay:0.08s;font-family:JetBrains Mono;font-size:clamp(72px,12vw,140px);font-weight:700;color:'+o.fg+';letter-spacing:-0.03em;line-height:1">$8.2M</div>'+
        '<div class="wc" style="animation-delay:0.16s;margin-top:40px;display:flex;gap:48px">'+
          '<div style="text-align:center"><div style="font-family:JetBrains Mono;font-size:28px;font-weight:600;color:'+o.fg+'">142</div><div style="font-size:11px;color:'+o.mut+';margin-top:4px">Customers</div></div>'+
          '<div style="text-align:center"><div style="font-family:JetBrains Mono;font-size:28px;font-weight:600;color:'+o.fg+'">$58K</div><div style="font-size:11px;color:'+o.mut+';margin-top:4px">Avg Contract</div></div>'+
          '<div style="text-align:center"><div style="font-family:JetBrains Mono;font-size:28px;font-weight:600;color:'+o.fg+'">96%</div><div style="font-size:11px;color:'+o.mut+';margin-top:4px">Retention</div></div>'+
        '</div>'+
      '</div>';
    }

    // WITH TREND - Number with inline sparkline trend
    if(v==='withTrend'){
      var data=[1.2,1.8,2.4,3.1,4.2,5.6,6.8,8.2];
      var w=180,h=48,mx=Math.max.apply(null,data),mn=Math.min.apply(null,data),rg=mx-mn;
      var pts=data.map(function(v,i){return{x:4+(i/(data.length-1))*(w-8),y:4+(h-8)-((v-mn)/rg)*(h-8)};});
      var path='M'+pts.map(function(p){return p.x+','+p.y;}).join(' L');
      var areaPath=path+' L'+(w-4)+','+(h-4)+' L4,'+(h-4)+' Z';
      var anim=C.anim?'<style>@keyframes wtFade{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:translateY(0)}}.wt{animation:wtFade 0.7s cubic-bezier(0.16,1,0.3,1) forwards;opacity:0}</style>':'';
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px">'+
        '<div class="wt" style="font-size:11px;font-weight:500;color:'+o.mut+';letter-spacing:0.15em;text-transform:uppercase;margin-bottom:20px">Annual Recurring Revenue</div>'+
        '<div class="wt" style="animation-delay:0.08s;font-family:JetBrains Mono;font-size:clamp(72px,12vw,140px);font-weight:700;color:'+o.fg+';letter-spacing:-0.03em;line-height:1">$8.2M</div>'+
        '<div class="wt" style="animation-delay:0.16s;margin-top:24px;display:flex;align-items:center;gap:16px">'+
          '<svg width="'+w+'" height="'+h+'" style="display:block">'+
            '<defs><linearGradient id="wtGrd" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#22c55e" stop-opacity="0.3"/><stop offset="100%" stop-color="#22c55e" stop-opacity="0"/></linearGradient></defs>'+
            '<path d="'+areaPath+'" fill="url(#wtGrd)"/>'+
            '<path d="'+path+'" fill="none" stroke="#22c55e" stroke-width="2" stroke-linecap="round"/>'+
            '<circle cx="'+pts[pts.length-1].x+'" cy="'+pts[pts.length-1].y+'" r="4" fill="#22c55e"/>'+
          '</svg>'+
          '<div style="display:flex;align-items:center;gap:6px;color:#22c55e">'+
            '<svg width="12" height="12" viewBox="0 0 12 12"><path d="M6 2L10 7H2L6 2Z" fill="currentColor"/></svg>'+
            '<span style="font-family:JetBrains Mono;font-size:16px;font-weight:600">583%</span>'+
          '</div>'+
        '</div>'+
      '</div>';
    }
    
    // COUNTER - Animated counting number
    if(v==='counter'){
      var id='cnt'+Date.now();
      var anim=C.anim?'<style>@keyframes cntFade{from{opacity:0}to{opacity:1}}.cntf{animation:cntFade 0.5s ease forwards;opacity:0}</style>':'';
      var script=C.anim?'<script>(function(){var el=document.getElementById("'+id+'");if(!el)return;var target=8200000;var dur=2000;var start=performance.now();function tick(now){var p=Math.min((now-start)/dur,1);var eased=1-Math.pow(1-p,3);var val=Math.floor(eased*target);el.textContent="$"+val.toLocaleString();if(p<1)requestAnimationFrame(tick);}requestAnimationFrame(tick);})();<\/script>':'';
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px">'+
        '<div class="cntf" style="font-size:11px;font-weight:500;color:'+o.mut+';letter-spacing:0.15em;text-transform:uppercase;margin-bottom:24px">Annual Recurring Revenue</div>'+
        '<div id="'+id+'" style="font-family:JetBrains Mono;font-size:clamp(72px,12vw,140px);font-weight:700;color:'+o.fg+';letter-spacing:-0.03em;line-height:1;font-variant-numeric:tabular-nums">'+(C.anim?'$0':'$8,200,000')+'</div>'+
      '</div>'+script;
    }
    return '';
  }
},

// ─────────────────────────────────────────────────────────────────
// 2. SLOPE CHART - Before/After change visualization (Tufte-style)
// ─────────────────────────────────────────────────────────────────
slopeChart:{
  name:'Slope Chart',
  desc:'Show change between two points in time',
  tier:1,
  vars:['simple','multiLine','dumbbell'],
  cur:'simple',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    
    // SIMPLE SLOPE - Single metric change
    if(v==='simple'){
      var before=1900000,after=8200000,pct=Math.round(((after-before)/before)*100);
      var anim=C.anim?'<style>@keyframes slFade{from{opacity:0}to{opacity:1}}@keyframes slLine{from{stroke-dashoffset:500}to{stroke-dashoffset:0}}.slf{animation:slFade 0.6s cubic-bezier(0.16,1,0.3,1) forwards;opacity:0}.sll{stroke-dasharray:500;animation:slLine 1.2s cubic-bezier(0.16,1,0.3,1) forwards}</style>':'';
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px 100px">'+
        '<svg width="600" height="300" style="overflow:visible">'+
          // Left label
          '<text class="slf" x="50" y="40" fill="'+o.mut+'" font-size="11" font-weight="500" text-anchor="middle">2023</text>'+
          '<text class="slf" style="animation-delay:0.1s" x="50" y="160" fill="'+o.fg+'" font-size="32" font-weight="700" font-family="JetBrains Mono" text-anchor="middle">$1.9M</text>'+
          '<circle class="slf" style="animation-delay:0.15s" cx="50" cy="180" r="8" fill="'+o.mut+'"/>'+
          // Right label
          '<text class="slf" style="animation-delay:0.05s" x="550" y="40" fill="'+a+'" font-size="11" font-weight="500" text-anchor="middle">2024</text>'+
          '<text class="slf" style="animation-delay:0.15s" x="550" y="90" fill="'+o.fg+'" font-size="40" font-weight="700" font-family="JetBrains Mono" text-anchor="middle">$8.2M</text>'+
          '<circle class="slf" style="animation-delay:0.2s" cx="550" cy="110" r="10" fill="'+a+'"/>'+
          // Connecting line
          '<line class="sll" x1="50" y1="180" x2="550" y2="110" stroke="'+a+'" stroke-width="3" stroke-linecap="round"/>'+
          // Change indicator
          '<g class="slf" style="animation-delay:0.5s" transform="translate(300,130)">'+
            '<rect x="-40" y="-18" width="80" height="36" rx="6" fill="rgba(34,197,94,0.1)" stroke="rgba(34,197,94,0.3)"/>'+
            '<text y="6" fill="#22c55e" font-size="16" font-weight="700" font-family="JetBrains Mono" text-anchor="middle">+'+pct+'%</text>'+
          '</g>'+
        '</svg>'+
      '</div>';
    }

    // MULTI-LINE SLOPE - Multiple metrics comparison
    if(v==='multiLine'){
      var metrics=[
        {name:'Revenue',before:1.9,after:8.2,color:a,highlight:true},
        {name:'Customers',before:35,after:142,color:'#22c55e',highlight:false},
        {name:'ARR/Cust',before:54,after:58,color:o.mut,highlight:false}
      ];
      var h=280,top=60,bot=240,mid=(top+bot)/2;
      var anim=C.anim?'<style>@keyframes mlFade{from{opacity:0}to{opacity:1}}@keyframes mlLine{from{stroke-dashoffset:600}to{stroke-dashoffset:0}}.mlf{animation:mlFade 0.6s ease forwards;opacity:0}.mll{stroke-dasharray:600;animation:mlLine 1s cubic-bezier(0.16,1,0.3,1) forwards}</style>':'';
      
      var lines=metrics.map(function(m,i){
        var y1=m.highlight?bot-40:top+60+i*50;
        var y2=m.highlight?top+20:top+40+i*50;
        var sw=m.highlight?3:2;
        var op=m.highlight?1:0.5;
        return '<line class="mll" style="animation-delay:'+(0.1+i*0.1)+'s" x1="100" y1="'+y1+'" x2="500" y2="'+y2+'" stroke="'+m.color+'" stroke-width="'+sw+'" stroke-linecap="round" opacity="'+op+'"/>'+
               '<circle class="mlf" style="animation-delay:'+(0.2+i*0.1)+'s" cx="100" cy="'+y1+'" r="'+(m.highlight?8:5)+'" fill="'+m.color+'" opacity="'+op+'"/>'+
               '<circle class="mlf" style="animation-delay:'+(0.3+i*0.1)+'s" cx="500" cy="'+y2+'" r="'+(m.highlight?8:5)+'" fill="'+m.color+'" opacity="'+op+'"/>'+
               '<text class="mlf" style="animation-delay:'+(0.35+i*0.1)+'s" x="510" y="'+(y2+4)+'" fill="'+m.color+'" font-size="'+(m.highlight?14:11)+'" font-weight="'+(m.highlight?600:400)+'" opacity="'+op+'">'+m.name+'</text>';
      }).join('');
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding:40px">'+
        '<svg width="700" height="'+h+'" style="overflow:visible">'+
          '<text class="mlf" x="100" y="30" fill="'+o.mut+'" font-size="11" font-weight="500" text-anchor="middle">2023</text>'+
          '<text class="mlf" style="animation-delay:0.05s" x="500" y="30" fill="'+a+'" font-size="11" font-weight="500" text-anchor="middle">2024</text>'+
          '<line class="mlf" x1="100" y1="45" x2="100" y2="'+(bot+10)+'" stroke="'+o.grd+'" stroke-width="1"/>'+
          '<line class="mlf" style="animation-delay:0.05s" x1="500" y1="45" x2="500" y2="'+(bot+10)+'" stroke="'+o.grd+'" stroke-width="1"/>'+
          lines+
        '</svg>'+
      '</div>';
    }
    
    // DUMBBELL - Horizontal before/after dots connected
    if(v==='dumbbell'){
      var data=[
        {label:'Revenue',before:1.9,after:8.2,unit:'$M'},
        {label:'Customers',before:35,after:142,unit:''},
        {label:'NPS',before:42,after:72,unit:''}
      ];
      var anim=C.anim?'<style>@keyframes dbFade{from{opacity:0;transform:translateX(-10px)}to{opacity:1;transform:translateX(0)}}@keyframes dbLine{from{width:0}}.dbf{animation:dbFade 0.5s cubic-bezier(0.16,1,0.3,1) forwards;opacity:0}.dbl{animation:dbLine 0.8s cubic-bezier(0.16,1,0.3,1) forwards}</style>':'';
      
      var rows=data.map(function(d,i){
        var maxVal=Math.max(d.before,d.after)*1.2;
        var x1=(d.before/maxVal)*400+100;
        var x2=(d.after/maxVal)*400+100;
        var y=60+i*80;
        return '<g class="dbf" style="animation-delay:'+(i*0.12)+'s">'+
          '<text x="80" y="'+(y+5)+'" fill="'+o.sub+'" font-size="13" font-weight="500" text-anchor="end">'+d.label+'</text>'+
          '<line x1="'+x1+'" y1="'+y+'" x2="'+x2+'" y2="'+y+'" stroke="'+a+'" stroke-width="2" stroke-linecap="round"/>'+
          '<circle cx="'+x1+'" cy="'+y+'" r="6" fill="'+o.mut+'"/>'+
          '<circle cx="'+x2+'" cy="'+y+'" r="8" fill="'+a+'"/>'+
          '<text x="'+(x1-12)+'" y="'+(y+4)+'" fill="'+o.mut+'" font-size="11" font-family="JetBrains Mono" text-anchor="end">'+d.before+(d.unit||'')+'</text>'+
          '<text x="'+(x2+12)+'" y="'+(y+4)+'" fill="'+o.fg+'" font-size="13" font-weight="600" font-family="JetBrains Mono">'+d.after+(d.unit||'')+'</text>'+
        '</g>';
      }).join('');
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding:40px">'+
        '<svg width="650" height="280" style="overflow:visible">'+
          '<text class="dbf" x="100" y="20" fill="'+o.mut+'" font-size="10" text-anchor="start">Before</text>'+
          '<text class="dbf" style="animation-delay:0.05s" x="500" y="20" fill="'+a+'" font-size="10" text-anchor="end">After</text>'+
          rows+
        '</svg>'+
      '</div>';
    }
    return '';
  }
},

// ─────────────────────────────────────────────────────────────────
// 3. WATERFALL CHART - Bridge chart showing value decomposition
// ─────────────────────────────────────────────────────────────────
waterfall:{
  name:'Waterfall',
  desc:'Show how values add up or break down',
  tier:1,
  vars:['revenue','variance'],
  cur:'revenue',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    
    // REVENUE BUILD - How ARR grew
    if(v==='revenue'){
      var data=[
        {label:'Start',val:1900,type:'start'},
        {label:'New',val:4200,type:'add'},
        {label:'Expansion',val:2800,type:'add'},
        {label:'Churn',val:-700,type:'sub'},
        {label:'End',val:8200,type:'end'}
      ];
      var w=800,h=320,barW=80,gap=40,pl=100,pt=60,pb=80;
      var maxVal=10000;
      var running=0;
      var anim=C.anim?'<style>@keyframes wfBar{from{transform:scaleY(0)}}.wfb{transform-origin:bottom;animation:wfBar 0.6s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes wfFade{from{opacity:0}to{opacity:1}}.wff{animation:wfFade 0.5s ease forwards;opacity:0}</style>':'';
      
      var bars=data.map(function(d,i){
        var x=pl+i*(barW+gap);
        var isTotal=d.type==='start'||d.type==='end';
        var barH=(Math.abs(d.val)/maxVal)*(h-pt-pb);
        var fill=isTotal?o.fg:(d.type==='add'?'#22c55e':'#ef4444');
        var op=isTotal?0.15:0.85;
        
        if(d.type==='start'){running=d.val;}
        var baseY=h-pb-(running/maxVal)*(h-pt-pb);
        if(d.type==='add'||d.type==='sub'){
          baseY=h-pb-((running+(d.type==='add'?0:d.val))/maxVal)*(h-pt-pb);
        }
        if(d.type==='end'){baseY=h-pb;}
        
        var result='<g>'+
          '<rect class="wfb" style="animation-delay:'+(i*0.1)+'s" x="'+x+'" y="'+(baseY-barH)+'" width="'+barW+'" height="'+barH+'" fill="'+fill+'" opacity="'+op+'" rx="4"/>'+
          '<text class="wff" style="animation-delay:'+(i*0.1+0.2)+'s" x="'+(x+barW/2)+'" y="'+(baseY-barH-10)+'" fill="'+fill+'" font-size="14" font-weight="600" font-family="JetBrains Mono" text-anchor="middle">'+(d.type==='sub'?'':'+')+fmt(d.val).replace('$','')+'</text>'+
          '<text class="wff" style="animation-delay:'+(i*0.1+0.3)+'s" x="'+(x+barW/2)+'" y="'+(h-pb+24)+'" fill="'+o.mut+'" font-size="11" text-anchor="middle">'+d.label+'</text>'+
        '</g>';
        
        if(d.type==='add')running+=d.val;
        if(d.type==='sub')running+=d.val;
        return result;
      }).join('');
      
      // Connector lines
      var connectors='';
      for(var i=0;i<data.length-1;i++){
        if(data[i].type!=='end'&&data[i+1].type!=='end'){
          var x1=pl+i*(barW+gap)+barW;
          var x2=pl+(i+1)*(barW+gap);
          var accum=data.slice(0,i+1).reduce(function(a,d){return d.type==='start'?d.val:(d.type==='add'||d.type==='sub'?a+d.val:a);},0);
          var y=h-pb-(accum/maxVal)*(h-pt-pb);
          connectors+='<line class="wff" style="animation-delay:'+(i*0.1+0.15)+'s" x1="'+x1+'" y1="'+y+'" x2="'+x2+'" y2="'+y+'" stroke="'+o.grd+'" stroke-width="1" stroke-dasharray="4,3"/>';
        }
      }
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding:40px">'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          '<line x1="'+pl+'" y1="'+(h-pb)+'" x2="'+(pl+(data.length-1)*(barW+gap)+barW)+'" y2="'+(h-pb)+'" stroke="'+o.grd+'"/>'+
          connectors+bars+
        '</svg>'+
      '</div>';
    }

    // VARIANCE - Budget vs Actual breakdown
    if(v==='variance'){
      var items=[
        {label:'Budget',val:6000,type:'start'},
        {label:'Product',val:1200,type:'add'},
        {label:'Marketing',val:800,type:'add'},
        {label:'Timing',val:500,type:'add'},
        {label:'Delays',val:-300,type:'sub'},
        {label:'Actual',val:8200,type:'end'}
      ];
      var w=850,h=300,barW=70,gap=30,pl=80,pt=50,pb=70;
      var maxVal=10000;
      var anim=C.anim?'<style>@keyframes vfBar{from{transform:scaleY(0)}}.vfb{transform-origin:bottom;animation:vfBar 0.5s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes vfFade{from{opacity:0}}.vff{animation:vfFade 0.4s ease forwards;opacity:0}</style>':'';
      
      var running=0;
      var bars=items.map(function(d,i){
        var x=pl+i*(barW+gap);
        var isTotal=d.type==='start'||d.type==='end';
        var barH=(Math.abs(d.val)/maxVal)*(h-pt-pb);
        var fill=isTotal?a:(d.type==='add'?'#22c55e':'#ef4444');
        var fillOp=isTotal?0.2:1;
        
        if(d.type==='start'){running=d.val;}
        var baseY=h-pb-(running/maxVal)*(h-pt-pb);
        if(d.type==='add'){baseY=h-pb-(running/maxVal)*(h-pt-pb);}
        if(d.type==='sub'){baseY=h-pb-((running+d.val)/maxVal)*(h-pt-pb)-barH;}
        if(d.type==='end'){baseY=h-pb;}
        
        var result='<g>'+
          '<rect class="vfb" style="animation-delay:'+(i*0.08)+'s" x="'+x+'" y="'+(baseY-barH)+'" width="'+barW+'" height="'+barH+'" fill="'+fill+'" opacity="'+fillOp+'" rx="3"/>'+
          '<text class="vff" style="animation-delay:'+(i*0.08+0.15)+'s" x="'+(x+barW/2)+'" y="'+(isTotal?baseY-barH-12:baseY-barH+(d.type==='sub'?barH+16:-8))+'" fill="'+(isTotal?o.fg:fill)+'" font-size="12" font-weight="'+(isTotal?700:500)+'" font-family="JetBrains Mono" text-anchor="middle">'+(d.type==='sub'?'-':'')+'$'+(d.val/1000).toFixed(1)+'M</text>'+
          '<text class="vff" style="animation-delay:'+(i*0.08+0.2)+'s" x="'+(x+barW/2)+'" y="'+(h-pb+20)+'" fill="'+o.mut+'" font-size="10" text-anchor="middle">'+d.label+'</text>'+
        '</g>';
        
        if(d.type==='add')running+=d.val;
        if(d.type==='sub')running+=d.val;
        return result;
      }).join('');
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding:40px">'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          '<line x1="'+pl+'" y1="'+(h-pb)+'" x2="'+(pl+(items.length-1)*(barW+gap)+barW)+'" y2="'+(h-pb)+'" stroke="'+o.grd+'"/>'+
          bars+
        '</svg>'+
      '</div>';
    }
    return '';
  }
},

// ─────────────────────────────────────────────────────────────────
// 4. BAR CHART - Clean, directly labeled (Tufte/Knaflic style)
// ─────────────────────────────────────────────────────────────────
barChart:{
  name:'Bar Chart',
  desc:'Compare values across categories',
  tier:1,
  vars:['horizontal','highlight','stacked'],
  cur:'horizontal',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    
    // HORIZONTAL - Clean with direct labels (no axis, no legend)
    if(v==='horizontal'){
      var data=[
        {label:'NovaPay',val:8200,you:true},
        {label:'Stripe',val:6100},
        {label:'Adyen',val:4800},
        {label:'Square',val:3200},
        {label:'Legacy',val:1500}
      ];
      var maxVal=Math.max.apply(null,data.map(function(d){return d.val;}))*1.15;
      var barH=36,gap=16,pl=100,w=700,totalH=data.length*(barH+gap);
      var anim=C.anim?'<style>@keyframes hbGrow{from{width:0}}.hbg{animation:hbGrow 0.7s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes hbFade{from{opacity:0}}.hbf{animation:hbFade 0.4s ease forwards;opacity:0}</style>':'';
      
      var bars=data.map(function(d,i){
        var y=i*(barH+gap);
        var barW=(d.val/maxVal)*(w-pl-100);
        var fill=d.you?a:o.dim;
        var labelCol=d.you?o.fg:o.sub;
        return '<g>'+
          '<text class="hbf" style="animation-delay:'+(i*0.06)+'s" x="'+(pl-12)+'" y="'+(y+barH/2+4)+'" fill="'+labelCol+'" font-size="13" font-weight="'+(d.you?600:400)+'" text-anchor="end">'+d.label+'</text>'+
          '<rect class="hbg" style="animation-delay:'+(i*0.06)+'s" x="'+pl+'" y="'+y+'" width="'+barW+'" height="'+barH+'" fill="'+fill+'" rx="4"/>'+
          '<text class="hbf" style="animation-delay:'+(i*0.06+0.3)+'s" x="'+(pl+barW+12)+'" y="'+(y+barH/2+5)+'" fill="'+(d.you?a:o.mut)+'" font-size="14" font-weight="'+(d.you?700:500)+'" font-family="JetBrains Mono">$'+(d.val/1000).toFixed(1)+'M</text>'+
        '</g>';
      }).join('');
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px">'+
        '<div style="margin-bottom:24px;text-align:center;color:'+o.sub+';font-size:13px">Transaction Volume by Platform</div>'+
        '<svg width="'+w+'" height="'+totalH+'" style="overflow:visible">'+bars+'</svg>'+
      '</div>';
    }

    // HIGHLIGHT - One bar highlighted, rest faded
    if(v==='highlight'){
      var data=[
        {label:'Q1',val:1200},
        {label:'Q2',val:1800},
        {label:'Q3',val:2400},
        {label:'Q4',val:3100,highlight:true}
      ];
      var maxVal=Math.max.apply(null,data.map(function(d){return d.val;}))*1.15;
      var barW=90,gap=24,h=260,pb=50,w=data.length*(barW+gap)+100;
      var anim=C.anim?'<style>@keyframes vbGrow{from{transform:scaleY(0)}}.vbg{transform-origin:bottom;animation:vbGrow 0.6s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes vbFade{from{opacity:0}}.vbf{animation:vbFade 0.4s ease forwards;opacity:0}</style>':'';
      
      var bars=data.map(function(d,i){
        var x=60+i*(barW+gap);
        var barH=(d.val/maxVal)*(h-pb-40);
        var fill=d.highlight?a:o.dim;
        var op=d.highlight?1:0.4;
        return '<g>'+
          '<rect class="vbg" style="animation-delay:'+(i*0.1)+'s" x="'+x+'" y="'+(h-pb-barH)+'" width="'+barW+'" height="'+barH+'" fill="'+fill+'" opacity="'+op+'" rx="6"/>'+
          '<text class="vbf" style="animation-delay:'+(i*0.1+0.2)+'s" x="'+(x+barW/2)+'" y="'+(h-pb-barH-12)+'" fill="'+(d.highlight?o.fg:o.mut)+'" font-size="'+(d.highlight?18:13)+'" font-weight="'+(d.highlight?700:500)+'" font-family="JetBrains Mono" text-anchor="middle">$'+(d.val/1000).toFixed(1)+'M</text>'+
          '<text class="vbf" style="animation-delay:'+(i*0.1+0.25)+'s" x="'+(x+barW/2)+'" y="'+(h-pb+24)+'" fill="'+(d.highlight?a:o.mut)+'" font-size="12" font-weight="'+(d.highlight?600:400)+'" text-anchor="middle">'+d.label+'</text>'+
        '</g>';
      }).join('');
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:50px">'+
        '<div style="margin-bottom:20px;text-align:center;color:'+o.sub+';font-size:13px">Quarterly Revenue Growth</div>'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          '<line x1="60" y1="'+(h-pb)+'" x2="'+(60+data.length*(barW+gap)-gap)+'" y2="'+(h-pb)+'" stroke="'+o.grd+'"/>'+
          bars+
        '</svg>'+
      '</div>';
    }
    
    // STACKED - Composition breakdown
    if(v==='stacked'){
      var data=[
        {label:'2022',platform:800,saas:400,services:200},
        {label:'2023',platform:1900,saas:800,services:400},
        {label:'2024',platform:4500,saas:2200,services:1500}
      ];
      var colors={platform:a,saas:'rgba(99,102,241,0.5)',services:'rgba(99,102,241,0.25)'};
      var maxVal=8500;
      var barW=120,gap=60,h=280,pb=60,w=data.length*(barW+gap)+120;
      var anim=C.anim?'<style>@keyframes sbGrow{from{transform:scaleY(0)}}.sbg{transform-origin:bottom;animation:sbGrow 0.7s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes sbFade{from{opacity:0}}.sbf{animation:sbFade 0.4s ease forwards;opacity:0}</style>':'';
      
      var bars=data.map(function(d,i){
        var x=80+i*(barW+gap);
        var total=d.platform+d.saas+d.services;
        var h1=(d.services/maxVal)*(h-pb-50);
        var h2=(d.saas/maxVal)*(h-pb-50);
        var h3=(d.platform/maxVal)*(h-pb-50);
        var y1=h-pb-h1;
        var y2=y1-h2;
        var y3=y2-h3;
        return '<g>'+
          '<rect class="sbg" style="animation-delay:'+(i*0.15)+'s" x="'+x+'" y="'+y1+'" width="'+barW+'" height="'+h1+'" fill="'+colors.services+'" rx="0 0 6 6"/>'+
          '<rect class="sbg" style="animation-delay:'+(i*0.15+0.05)+'s" x="'+x+'" y="'+y2+'" width="'+barW+'" height="'+h2+'" fill="'+colors.saas+'"/>'+
          '<rect class="sbg" style="animation-delay:'+(i*0.15+0.1)+'s" x="'+x+'" y="'+y3+'" width="'+barW+'" height="'+h3+'" fill="'+colors.platform+'" rx="6 6 0 0"/>'+
          '<text class="sbf" style="animation-delay:'+(i*0.15+0.3)+'s" x="'+(x+barW/2)+'" y="'+(y3-12)+'" fill="'+o.fg+'" font-size="16" font-weight="700" font-family="JetBrains Mono" text-anchor="middle">$'+(total/1000).toFixed(1)+'M</text>'+
          '<text class="sbf" style="animation-delay:'+(i*0.15+0.35)+'s" x="'+(x+barW/2)+'" y="'+(h-pb+24)+'" fill="'+o.mut+'" font-size="12" text-anchor="middle">'+d.label+'</text>'+
        '</g>';
      }).join('');
      
      // Legend
      var legend='<g class="sbf" style="animation-delay:0.6s" transform="translate('+(w-140)+',40)">'+
        '<rect x="0" y="0" width="12" height="12" fill="'+colors.platform+'" rx="2"/><text x="18" y="10" fill="'+o.sub+'" font-size="11">Platform</text>'+
        '<rect x="0" y="20" width="12" height="12" fill="'+colors.saas+'" rx="2"/><text x="18" y="30" fill="'+o.sub+'" font-size="11">SaaS</text>'+
        '<rect x="0" y="40" width="12" height="12" fill="'+colors.services+'" rx="2"/><text x="18" y="50" fill="'+o.sub+'" font-size="11">Services</text>'+
      '</g>';
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:40px">'+
        '<div style="margin-bottom:16px;text-align:center;color:'+o.sub+';font-size:13px">Revenue by Segment</div>'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          '<line x1="80" y1="'+(h-pb)+'" x2="'+(80+data.length*(barW+gap)-gap)+'" y2="'+(h-pb)+'" stroke="'+o.grd+'"/>'+
          bars+legend+
        '</svg>'+
      '</div>';
    }
    return '';
  }
},

// ─────────────────────────────────────────────────────────────────
// 5. LINE CHART - Time series growth (clean, minimal grid)
// ─────────────────────────────────────────────────────────────────
lineChart:{
  name:'Line Chart',
  desc:'Show trends over time',
  tier:1,
  vars:['simple','area','comparison'],
  cur:'simple',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    var data=[
      {q:'Q1\'23',v:1.2},{q:'Q2',v:1.8},{q:'Q3',v:2.4},{q:'Q4',v:3.1},
      {q:'Q1\'24',v:4.2},{q:'Q2',v:5.6},{q:'Q3',v:6.8},{q:'Q4',v:8.2}
    ];
    var w=800,h=300,pl=60,pr=80,pt=40,pb=50;
    var cw=w-pl-pr,ch=h-pt-pb;
    var mx=Math.max.apply(null,data.map(function(d){return d.v;}))*1.1;
    var pts=data.map(function(d,i){return{x:pl+(i/(data.length-1))*cw,y:pt+ch-(d.v/mx)*ch,v:d.v,q:d.q};});
    
    // Catmull-Rom to Bezier for smooth curves
    function smoothPath(pts){
      if(pts.length<2)return'';
      var d='M'+pts[0].x+','+pts[0].y;
      for(var i=0;i<pts.length-1;i++){
        var p0=pts[Math.max(0,i-1)],p1=pts[i],p2=pts[i+1],p3=pts[Math.min(pts.length-1,i+2)];
        var cp1x=p1.x+(p2.x-p0.x)/6,cp1y=p1.y+(p2.y-p0.y)/6;
        var cp2x=p2.x-(p3.x-p1.x)/6,cp2y=p2.y-(p3.y-p1.y)/6;
        d+=' C'+cp1x+','+cp1y+' '+cp2x+','+cp2y+' '+p2.x+','+p2.y;
      }
      return d;
    }
    var linePath=smoothPath(pts);
    var areaPath=linePath+' L'+pts[pts.length-1].x+','+(pt+ch)+' L'+pts[0].x+','+(pt+ch)+' Z';
    
    // SIMPLE - Clean line with endpoint emphasis
    if(v==='simple'){
      var anim=C.anim?'<style>@keyframes slDraw{from{stroke-dashoffset:2000}to{stroke-dashoffset:0}}.sld{stroke-dasharray:2000;animation:slDraw 2s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes slFade{from{opacity:0}}.slf{animation:slFade 0.5s ease forwards;opacity:0}</style>':'';
      
      var grid='';
      for(var i=1;i<=3;i++){var gy=pt+(i/4)*ch;grid+='<line x1="'+pl+'" y1="'+gy+'" x2="'+(w-pr)+'" y2="'+gy+'" stroke="'+o.grd+'" stroke-dasharray="2,4"/>';}
      
      var labels=pts.map(function(p,i){
        if(i%2===1&&i<pts.length-1)return'';
        return'<text class="slf" style="animation-delay:'+(1.5+i*0.05)+'s" x="'+p.x+'" y="'+(h-20)+'" fill="'+o.mut+'" font-size="10" text-anchor="middle">'+p.q+'</text>';
      }).join('');
      
      var last=pts[pts.length-1];
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding:40px">'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          '<defs><linearGradient id="lgrd" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="'+a+'" stop-opacity="0.2"/><stop offset="100%" stop-color="'+a+'" stop-opacity="0"/></linearGradient></defs>'+
          grid+
          '<path class="slf" style="animation-delay:1.8s" d="'+areaPath+'" fill="url(#lgrd)"/>'+
          '<path class="sld" d="'+linePath+'" fill="none" stroke="'+a+'" stroke-width="3" stroke-linecap="round"/>'+
          labels+
          '<circle class="slf" style="animation-delay:2s" cx="'+last.x+'" cy="'+last.y+'" r="6" fill="'+a+'"/>'+
          '<g class="slf" style="animation-delay:2.1s">'+
            '<rect x="'+(last.x+12)+'" y="'+(last.y-20)+'" width="70" height="40" rx="6" fill="'+o.srf+'" stroke="'+o.grd+'"/>'+
            '<text x="'+(last.x+47)+'" y="'+(last.y+4)+'" fill="'+o.fg+'" font-size="18" font-weight="700" font-family="JetBrains Mono" text-anchor="middle">$'+last.v+'M</text>'+
          '</g>'+
        '</svg>'+
      '</div>';
    }

    // AREA - Filled area chart with gradient
    if(v==='area'){
      var anim=C.anim?'<style>@keyframes arReveal{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}.arr{animation:arReveal 2s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes arFade{from{opacity:0}}.arf{animation:arFade 0.5s ease forwards;opacity:0}</style>':'';
      
      var labels=pts.filter(function(p,i){return i===0||i===pts.length-1;}).map(function(p,i){
        return'<text class="arf" style="animation-delay:'+(1.5+i*0.1)+'s" x="'+p.x+'" y="'+(h-15)+'" fill="'+(i===0?o.mut:a)+'" font-size="11" font-weight="'+(i===0?400:600)+'" text-anchor="middle">'+p.q+'</text>';
      }).join('');
      
      var last=pts[pts.length-1];
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding:40px">'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          '<defs><linearGradient id="agrd" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="'+a+'" stop-opacity="0.5"/><stop offset="60%" stop-color="'+a+'" stop-opacity="0.15"/><stop offset="100%" stop-color="'+a+'" stop-opacity="0"/></linearGradient></defs>'+
          '<g class="arr"><path d="'+areaPath+'" fill="url(#agrd)"/><path d="'+linePath+'" fill="none" stroke="'+a+'" stroke-width="2" stroke-linecap="round"/></g>'+
          labels+
          '<circle class="arf" style="animation-delay:2s" cx="'+last.x+'" cy="'+last.y+'" r="5" fill="'+a+'"/>'+
          '<text class="arf" style="animation-delay:2.1s" x="'+last.x+'" y="'+(last.y-16)+'" fill="'+o.fg+'" font-size="20" font-weight="700" font-family="JetBrains Mono" text-anchor="middle">$'+last.v+'M</text>'+
        '</svg>'+
      '</div>';
    }
    
    // COMPARISON - You vs Industry
    if(v==='comparison'){
      var indData=[2.0,2.3,2.5,2.8,3.1,3.4,3.7,4.0];
      var indPts=indData.map(function(v,i){return{x:pl+(i/(data.length-1))*cw,y:pt+ch-(v/mx)*ch,v:v};});
      function smoothPath2(pts){if(pts.length<2)return'';var d='M'+pts[0].x+','+pts[0].y;for(var i=0;i<pts.length-1;i++){var p0=pts[Math.max(0,i-1)],p1=pts[i],p2=pts[i+1],p3=pts[Math.min(pts.length-1,i+2)];d+=' C'+(p1.x+(p2.x-p0.x)/6)+','+(p1.y+(p2.y-p0.y)/6)+' '+(p2.x-(p3.x-p1.x)/6)+','+(p2.y-(p3.y-p1.y)/6)+' '+p2.x+','+p2.y;}return d;}
      var indPath=smoothPath2(indPts);
      
      var anim=C.anim?'<style>@keyframes cpDraw{from{stroke-dashoffset:2000}to{stroke-dashoffset:0}}.cpd{stroke-dasharray:2000;animation:cpDraw 1.8s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes cpFade{from{opacity:0}}.cpf{animation:cpFade 0.5s ease forwards;opacity:0}</style>':'';
      
      var last=pts[pts.length-1];
      var indLast=indPts[indPts.length-1];
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;padding:40px">'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          '<path class="cpd" style="animation-delay:0.2s" d="'+indPath+'" fill="none" stroke="'+o.mut+'" stroke-width="2" stroke-dasharray="6,4" opacity="0.5"/>'+
          '<path class="cpd" d="'+linePath+'" fill="none" stroke="'+a+'" stroke-width="3" stroke-linecap="round"/>'+
          // Your endpoint
          '<g class="cpf" style="animation-delay:1.8s">'+
            '<circle cx="'+last.x+'" cy="'+last.y+'" r="6" fill="'+a+'"/>'+
            '<rect x="'+(last.x+10)+'" y="'+(last.y-24)+'" width="65" height="35" rx="5" fill="'+a+'"/>'+
            '<text x="'+(last.x+42)+'" y="'+(last.y-4)+'" fill="#fff" font-size="15" font-weight="700" font-family="JetBrains Mono" text-anchor="middle">$'+last.v+'M</text>'+
          '</g>'+
          // Industry endpoint
          '<g class="cpf" style="animation-delay:2s">'+
            '<circle cx="'+indLast.x+'" cy="'+indLast.y+'" r="4" fill="'+o.mut+'"/>'+
            '<text x="'+(indLast.x+12)+'" y="'+(indLast.y+4)+'" fill="'+o.mut+'" font-size="11" font-family="JetBrains Mono">$'+indLast.v+'M</text>'+
            '<text x="'+(indLast.x+12)+'" y="'+(indLast.y+18)+'" fill="'+o.dim+'" font-size="9">Industry</text>'+
          '</g>'+
          '<text class="cpf" style="animation-delay:2.2s" x="'+(pl+cw/2)+'" y="'+(h-10)+'" fill="'+o.body+'" font-size="12" text-anchor="middle">Growing <tspan fill="#22c55e" font-weight="600">2× faster</tspan> than industry average</text>'+
        '</svg>'+
      '</div>';
    }
    return '';
  }
},

// ─────────────────────────────────────────────────────────────────
// 6. BULLET CHART - Target vs Actual (Stephen Few style)
// ─────────────────────────────────────────────────────────────────
bulletChart:{
  name:'Bullet Chart',
  desc:'Compare performance against targets',
  tier:2,
  vars:['single','multiple'],
  cur:'single',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    
    // SINGLE - One big bullet chart
    if(v==='single'){
      var actual=73,target=80,max=100;
      var w=600,h=80,pl=100,barH=40;
      var actualW=(actual/max)*(w-pl);
      var targetX=pl+(target/max)*(w-pl);
      var anim=C.anim?'<style>@keyframes buGrow{from{width:0}}.bug{animation:buGrow 1s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes buFade{from{opacity:0}}.buf{animation:buFade 0.5s ease forwards;opacity:0}</style>':'';
      
      // Background ranges (poor, average, good)
      var ranges=''+
        '<rect x="'+pl+'" y="20" width="'+((w-pl)*0.5)+'" height="'+barH+'" fill="'+o.dim+'" rx="0"/>'+
        '<rect x="'+(pl+(w-pl)*0.5)+'" y="20" width="'+((w-pl)*0.3)+'" height="'+barH+'" fill="rgba(255,255,255,0.06)" rx="0"/>'+
        '<rect x="'+(pl+(w-pl)*0.8)+'" y="20" width="'+((w-pl)*0.2)+'" height="'+barH+'" fill="rgba(255,255,255,0.03)" rx="0 4 4 0"/>';
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px">'+
        '<div style="margin-bottom:20px;color:'+o.sub+';font-size:14px;font-weight:500">Q4 Revenue Target Achievement</div>'+
        '<svg width="'+w+'" height="'+h+'" style="overflow:visible">'+
          ranges+
          '<rect class="bug" x="'+pl+'" y="28" width="'+actualW+'" height="24" fill="'+a+'" rx="3"/>'+
          '<line class="buf" style="animation-delay:1s" x1="'+targetX+'" y1="14" x2="'+targetX+'" y2="66" stroke="'+o.fg+'" stroke-width="3"/>'+
          '<text class="buf" x="'+(pl-12)+'" y="45" fill="'+o.sub+'" font-size="12" font-weight="500" text-anchor="end">Revenue</text>'+
          '<text class="buf" style="animation-delay:1.1s" x="'+(pl+actualW+10)+'" y="44" fill="'+o.fg+'" font-size="16" font-weight="700" font-family="JetBrains Mono">'+actual+'%</text>'+
          '<text class="buf" style="animation-delay:1.2s" x="'+targetX+'" y="'+h+'" fill="'+o.mut+'" font-size="10" text-anchor="middle">Target: '+target+'%</text>'+
        '</svg>'+
      '</div>';
    }
    
    // MULTIPLE - Several metrics with bullets
    if(v==='multiple'){
      var metrics=[
        {label:'Revenue',actual:73,target:80},
        {label:'Customers',actual:92,target:85},
        {label:'NPS',actual:68,target:70}
      ];
      var w=550,rowH=60,pl=100,max=100;
      var anim=C.anim?'<style>@keyframes mbGrow{from{width:0}}.mbg{animation:mbGrow 0.8s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes mbFade{from{opacity:0}}.mbf{animation:mbFade 0.4s ease forwards;opacity:0}</style>':'';
      
      var rows=metrics.map(function(m,i){
        var y=i*rowH;
        var actualW=(m.actual/max)*(w-pl);
        var targetX=pl+(m.target/max)*(w-pl);
        var achieved=m.actual>=m.target;
        var barCol=achieved?'#22c55e':a;
        
        return '<g transform="translate(0,'+y+')">'+
          '<rect x="'+pl+'" y="15" width="'+(w-pl)+'" height="30" fill="'+o.srf+'" rx="4"/>'+
          '<rect class="mbg" style="animation-delay:'+(i*0.15)+'s" x="'+pl+'" y="20" width="'+actualW+'" height="20" fill="'+barCol+'" rx="3"/>'+
          '<line class="mbf" style="animation-delay:'+(i*0.15+0.4)+'s" x1="'+targetX+'" y1="10" x2="'+targetX+'" y2="50" stroke="'+o.fg+'" stroke-width="2"/>'+
          '<text class="mbf" style="animation-delay:'+(i*0.15)+'s" x="'+(pl-12)+'" y="35" fill="'+o.sub+'" font-size="12" font-weight="500" text-anchor="end">'+m.label+'</text>'+
          '<text class="mbf" style="animation-delay:'+(i*0.15+0.5)+'s" x="'+(pl+actualW+8)+'" y="34" fill="'+barCol+'" font-size="13" font-weight="600" font-family="JetBrains Mono">'+m.actual+'%</text>'+
        '</g>';
      }).join('');
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px">'+
        '<div style="margin-bottom:24px;color:'+o.sub+';font-size:14px;font-weight:500">Performance vs Targets</div>'+
        '<svg width="'+w+'" height="'+(metrics.length*rowH)+'" style="overflow:visible">'+rows+'</svg>'+
        '<div style="margin-top:16px;display:flex;gap:20px;font-size:10px;color:'+o.mut+'">'+
          '<span>■ Actual</span><span style="color:'+o.fg+'">| Target</span>'+
        '</div>'+
      '</div>';
    }
    return '';
  }
},

// ─────────────────────────────────────────────────────────────────
// 7. WAFFLE CHART - Part-to-whole with discrete units
// ─────────────────────────────────────────────────────────────────
waffleChart:{
  name:'Waffle Chart',
  desc:'Show proportions as discrete units',
  tier:2,
  vars:['simple','icon'],
  cur:'simple',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    
    // SIMPLE - 10x10 grid
    if(v==='simple'){
      var pct=68; // 68% recurring revenue
      var gridSize=10,cellSize=28,gap=4;
      var total=gridSize*gridSize;
      var filled=Math.round((pct/100)*total);
      var anim=C.anim?'<style>@keyframes wfCell{from{transform:scale(0);opacity:0}to{transform:scale(1);opacity:1}}.wfc{animation:wfCell 0.3s cubic-bezier(0.34,1.56,0.64,1) forwards;transform:scale(0)}@keyframes wfFade{from{opacity:0}}.wff{animation:wfFade 0.5s ease forwards;opacity:0}</style>':'';
      
      var cells='';
      for(var row=0;row<gridSize;row++){
        for(var col_=0;col_<gridSize;col_++){
          var idx=row*gridSize+col_;
          var isFilled=idx<filled;
          var x=col_*(cellSize+gap);
          var y=row*(cellSize+gap);
          var delay=idx*0.015;
          cells+='<rect class="wfc" style="animation-delay:'+delay+'s" x="'+x+'" y="'+y+'" width="'+cellSize+'" height="'+cellSize+'" rx="4" fill="'+(isFilled?a:o.grd)+'" opacity="'+(isFilled?1:0.5)+'"/>';
        }
      }
      
      var totalSize=gridSize*(cellSize+gap)-gap;
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;gap:80px;padding:60px">'+
        '<svg width="'+totalSize+'" height="'+totalSize+'">'+cells+'</svg>'+
        '<div class="wff" style="animation-delay:1.5s">'+
          '<div style="font-family:JetBrains Mono;font-size:72px;font-weight:700;color:'+o.fg+';line-height:1">'+pct+'%</div>'+
          '<div style="font-size:14px;color:'+o.sub+';margin-top:8px">Recurring Revenue</div>'+
          '<div style="font-size:12px;color:'+o.mut+';margin-top:4px">'+filled+' of '+total+' revenue streams</div>'+
        '</div>'+
      '</div>';
    }
    
    // ICON - Using icons instead of squares
    if(v==='icon'){
      var total=50,converted=7; // 7 out of 50 became customers
      var cols=10,rows=5,iconSize=32,gap=12;
      var anim=C.anim?'<style>@keyframes icPop{from{transform:scale(0)}to{transform:scale(1)}}.icp{animation:icPop 0.25s cubic-bezier(0.34,1.56,0.64,1) forwards;transform:scale(0)}@keyframes icFade{from{opacity:0}}.icf{animation:icFade 0.5s ease forwards;opacity:0}</style>':'';
      
      var icons='';
      for(var i=0;i<total;i++){
        var r=Math.floor(i/cols);
        var c=i%cols;
        var x=c*(iconSize+gap);
        var y=r*(iconSize+gap);
        var isFilled=i<converted;
        var delay=i*0.02;
        var col_=isFilled?'#22c55e':o.dim;
        // Simple person icon
        icons+='<g class="icp" style="animation-delay:'+delay+'s" transform="translate('+x+','+y+')">'+
          '<circle cx="16" cy="10" r="6" fill="'+col_+'"/>'+
          '<path d="M6 30c0-6 4-10 10-10s10 4 10 10" fill="'+col_+'"/>'+
        '</g>';
      }
      
      var totalW=cols*(iconSize+gap)-gap;
      var totalH=rows*(iconSize+gap)-gap;
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:60px">'+
        '<div class="icf" style="margin-bottom:24px;text-align:center">'+
          '<span style="font-family:JetBrains Mono;font-size:48px;font-weight:700;color:#22c55e">'+converted+'</span>'+
          '<span style="font-size:24px;color:'+o.mut+'"> / '+total+'</span>'+
          '<div style="font-size:13px;color:'+o.sub+';margin-top:8px">Leads converted to customers</div>'+
        '</div>'+
        '<svg width="'+totalW+'" height="'+totalH+'">'+icons+'</svg>'+
        '<div class="icf" style="animation-delay:1.2s;margin-top:20px;font-size:12px;color:'+o.mut+'">'+Math.round((converted/total)*100)+'% conversion rate</div>'+
      '</div>';
    }
    return '';
  }
},

// ─────────────────────────────────────────────────────────────────
// 8. PROGRESS RING - Goal tracking with arc
// ─────────────────────────────────────────────────────────────────
progressRing:{
  name:'Progress Ring',
  desc:'Track progress toward a goal',
  tier:2,
  vars:['single','multi'],
  cur:'single',
  render:function(){
    var v=this.cur,o=col(),a=C.accent;
    
    // SINGLE - One big ring
    if(v==='single'){
      var pct=73,goal='$10M ARR',current='$7.3M';
      var sz=240,cx=sz/2,cy=sz/2,r=90,sw=12;
      var circ=2*Math.PI*r;
      var offset=circ-(pct/100)*circ;
      
      var anim=C.anim?'<style>@keyframes prDraw{from{stroke-dashoffset:'+circ+'}to{stroke-dashoffset:'+offset+'}}.prd{animation:prDraw 1.5s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes prFade{from{opacity:0}}.prf{animation:prFade 0.6s ease forwards;opacity:0}</style>':'';
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;gap:60px;padding:60px">'+
        '<div style="position:relative;width:'+sz+'px;height:'+sz+'px">'+
          '<svg width="'+sz+'" height="'+sz+'">'+
            '<circle cx="'+cx+'" cy="'+cy+'" r="'+r+'" fill="none" stroke="'+o.grd+'" stroke-width="'+sw+'"/>'+
            '<circle class="prd" cx="'+cx+'" cy="'+cy+'" r="'+r+'" fill="none" stroke="'+a+'" stroke-width="'+sw+'" stroke-linecap="round" stroke-dasharray="'+circ+'" stroke-dashoffset="'+circ+'" transform="rotate(-90 '+cx+' '+cy+')"/>'+
          '</svg>'+
          '<div class="prf" style="animation-delay:1s;position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);text-align:center">'+
            '<div style="font-family:JetBrains Mono;font-size:48px;font-weight:700;color:'+o.fg+'">'+pct+'%</div>'+
            '<div style="font-size:11px;color:'+o.mut+';margin-top:4px">of goal</div>'+
          '</div>'+
        '</div>'+
        '<div class="prf" style="animation-delay:1.2s">'+
          '<div style="font-size:10px;font-weight:600;color:'+a+';text-transform:uppercase;letter-spacing:0.1em;margin-bottom:8px">2024 Target</div>'+
          '<div style="font-size:36px;font-weight:700;color:'+o.fg+';line-height:1">'+goal+'</div>'+
          '<div style="font-size:13px;color:'+o.body+';margin-top:6px">Annual Recurring Revenue</div>'+
          '<div style="margin-top:20px;display:flex;gap:24px">'+
            '<div><div style="font-size:10px;color:'+o.mut+'">Current</div><div style="font-family:JetBrains Mono;font-size:18px;font-weight:600;color:'+a+';margin-top:2px">'+current+'</div></div>'+
            '<div><div style="font-size:10px;color:'+o.mut+'">Remaining</div><div style="font-family:JetBrains Mono;font-size:18px;font-weight:600;color:'+o.sub+';margin-top:2px">$2.7M</div></div>'+
          '</div>'+
        '</div>'+
      '</div>';
    }
    
    // MULTI - Multiple small rings
    if(v==='multi'){
      var metrics=[
        {label:'Revenue',pct:73,color:a},
        {label:'Users',pct:89,color:'#22c55e'},
        {label:'NPS',pct:65,color:'#f59e0b'}
      ];
      var sz=140,cx=sz/2,cy=sz/2,r=55,sw=10;
      var circ=2*Math.PI*r;
      var anim=C.anim?'<style>@keyframes mrDraw{from{stroke-dashoffset:'+circ+'}}.mrd{animation:mrDraw 1.2s cubic-bezier(0.16,1,0.3,1) forwards}@keyframes mrFade{from{opacity:0}}.mrf{animation:mrFade 0.5s ease forwards;opacity:0}</style>':'';
      
      var rings=metrics.map(function(m,i){
        var offset=circ-(m.pct/100)*circ;
        return '<div class="mrf" style="animation-delay:'+(i*0.15)+'s;text-align:center">'+
          '<div style="position:relative;width:'+sz+'px;height:'+sz+'px">'+
            '<svg width="'+sz+'" height="'+sz+'">'+
              '<circle cx="'+cx+'" cy="'+cy+'" r="'+r+'" fill="none" stroke="'+o.grd+'" stroke-width="'+sw+'"/>'+
              '<circle class="mrd" style="animation-delay:'+(i*0.15)+'s" cx="'+cx+'" cy="'+cy+'" r="'+r+'" fill="none" stroke="'+m.color+'" stroke-width="'+sw+'" stroke-linecap="round" stroke-dasharray="'+circ+'" stroke-dashoffset="'+circ+'" transform="rotate(-90 '+cx+' '+cy+')"/>'+
            '</svg>'+
            '<div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-family:JetBrains Mono;font-size:28px;font-weight:700;color:'+o.fg+'">'+m.pct+'%</div>'+
          '</div>'+
          '<div style="margin-top:12px;font-size:12px;color:'+o.sub+'">'+m.label+'</div>'+
        '</div>';
      }).join('');
      
      return anim+
      '<div style="position:absolute;inset:0;display:flex;justify-content:center;align-items:center;gap:50px;padding:60px">'+rings+'</div>';
    }
    return '';
  }
},
};

// ═══════════════════════════════════════════════════════════════════
// INIT / NAV / RENDER  (reconstructed — file was truncated)
// ═══════════════════════════════════════════════════════════════════
var curChart = Object.keys(CHARTS)[0];

function _runScripts(container){
  container.querySelectorAll('script').forEach(function(old){
    var s=document.createElement('script');
    if(old.src)s.src=old.src; else s.textContent=old.textContent;
    old.parentNode.replaceChild(s,old);
  });
}

function render(){
  var ch=CHARTS[curChart];
  var frame=document.getElementById('frame');
  if(!ch||!frame)return;
  try{ frame.innerHTML=ch.render(); }
  catch(e){ frame.innerHTML='<div style="color:#f87171;padding:40px;font-family:Inter">render error: '+e+'</div>'; }
  var iL=document.getElementById('infoL'); if(iL)iL.textContent=ch.name||curChart;
  var iD=document.getElementById('infoD'); if(iD)iD.textContent=ch.desc||'';
  var iR=document.getElementById('infoR'); if(iR)iR.textContent=(ch.tier||'')+(ch.cur?(' · '+ch.cur):'');
  buildVtabs();
  _runScripts(frame);
}

function buildNav(){
  var nav=document.getElementById('nav'); if(!nav)return; nav.innerHTML='';
  Object.keys(CHARTS).forEach(function(k){
    var b=document.createElement('button');
    b.className='nbtn'+(k===curChart?' act':'');
    b.textContent=CHARTS[k].name||k;
    b.onclick=function(){
      curChart=k;
      [].slice.call(nav.children).forEach(function(x){x.classList.remove('act');});
      b.classList.add('act');
      render();
    };
    nav.appendChild(b);
  });
}

function buildVtabs(){
  var vt=document.getElementById('vtabs'); if(!vt)return; vt.innerHTML='';
  var ch=CHARTS[curChart]; var vars=ch.vars||[];
  vars.forEach(function(vn){
    var b=document.createElement('button');
    b.className='vtab'+(vn===ch.cur?' act':'');
    b.textContent=vn;
    b.onclick=function(){ ch.cur=vn; render(); };
    vt.appendChild(b);
  });
}

buildNav();
render();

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
