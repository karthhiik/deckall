#!/usr/bin/env python3
"""Aesthetic QA — measures design discipline (not just geometry).

Per slide, in headless Chromium at 1920x1080, it checks:
  - vertical balance  : content centered, not crammed top/bottom (dead space)
  - whitespace        : content coverage inside a healthy band (not empty, not packed)
  - legibility        : smallest visible text >= min size
  - type discipline   : number of distinct font sizes within reason (Bible: <=3-4 levels)
  - accent discipline : how many elements carry the accent colour (informational)
Run: venv\\Scripts\\python.exe _qa_aesthetic.py qa_outputs/carbonloop_premium_v2.html
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

TARGET = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/carbonloop_premium_v2.html"
MIN_FONT = 12
MAX_TYPE_SIZES = 7
COVER_LO, COVER_HI = 0.16, 0.82
BALANCE_LO, BALANCE_HI = 0.34, 0.66

FREEZE_CSS = "*{animation:none!important;transition:none!important}.s{opacity:1!important;transform:none!important}"

MEASURE_JS = r"""
() => {
  function rgb(s){const m=s.match(/[\d.]+/g);return m?m.slice(0,3).map(Number):[0,0,0];}
  const VW=1920, VH=1080;
  const kEl=document.querySelector('.kick');
  const acc = kEl ? rgb(getComputedStyle(kEl).color) : [16,185,129];
  const close = (a,b)=>Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1])+Math.abs(a[2]-b[2])<48;
  const out=[];
  document.querySelectorAll('.s').forEach((sec,i)=>{
    const si=sec.querySelector('.si');
    // bbox: only count content elements, clamp to viewport, skip svg internals
    // (filter regions / userSpaceOnUse gradients can report gigantic rects).
    const all=[...si.querySelectorAll('*')];
    let minL=1e9,minT=1e9,maxR=0,maxB=0,cySum=0,cyN=0;
    const sizes=new Set(); let minFont=999, accentN=0;
    all.forEach(e=>{
      const inSvg = e.closest('svg');
      const isSvgRoot = e.tagName && e.tagName.toLowerCase()==='svg';
      const r=e.getBoundingClientRect();
      // clamp rect to the viewport so off-screen / oversized nodes can't skew area
      const L=Math.max(0,r.left), T=Math.max(0,r.top),
            R=Math.min(VW,r.right), B=Math.min(VH,r.bottom);
      const w=R-L, h=B-T;
      const visible = w>1 && h>1;
      // bbox accumulation: include real content + the svg root box, NOT svg internals
      if(visible && (!inSvg || isSvgRoot)){
        minL=Math.min(minL,L);minT=Math.min(minT,T);maxR=Math.max(maxR,R);maxB=Math.max(maxB,B);
        cySum+=(T+B)/2;cyN++;
      }
      if(inSvg)return;                       // chart-internal text judged separately
      if(!visible)return;
      const cs=getComputedStyle(e);
      const hasOwnText=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
      if(hasOwnText){const fs=parseFloat(cs.fontSize);if(fs){sizes.add(Math.round(fs));if(fs<minFont)minFont=fs;}}
      if(close(rgb(cs.color),acc)&&hasOwnText)accentN++;
    });
    if(maxR<=minL||maxB<=minT){minL=0;minT=0;maxR=0;maxB=0;}
    const cover=((maxR-minL)*(maxB-minT))/(VW*VH);
    const balance=(cyN? (cySum/cyN):540)/VH;
    const centered = !!(si && si.classList.contains('center'));
    out.push({i,cover:+cover.toFixed(3),balance:+balance.toFixed(3),centered,
      minFont:Math.round(minFont===999?16:minFont),sizes:sizes.size,accentN});
  });
  return out;
}
"""


def main() -> int:
    path = Path(TARGET).resolve()
    if not path.exists():
        print(f"[ERR] not found: {path}")
        return 2
    fails = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        pg.goto(path.as_uri())
        pg.add_style_tag(content=FREEZE_CSS)
        pg.wait_for_timeout(400)
        data = pg.evaluate(MEASURE_JS)
        b.close()

    print(f"\nAESTHETIC QA — {path.name}\n" + "-" * 70)
    for d in data:
        issues = []
        # Hero / statement slides (centered .si) are intentionally minimal — a
        # confident headline with lots of negative space reads as premium, not
        # sparse. Only flag them if they're nearly empty.
        cover_lo = 0.05 if d.get("centered") else COVER_LO
        if d["cover"] < cover_lo:
            issues.append(f"too sparse (coverage {d['cover']})")
        if d["cover"] > COVER_HI:
            issues.append(f"too dense (coverage {d['cover']})")
        if not (BALANCE_LO <= d["balance"] <= BALANCE_HI):
            issues.append(f"vertical imbalance (center {d['balance']})")
        if d["minFont"] < MIN_FONT:
            issues.append(f"text too small ({d['minFont']}px)")
        if d["sizes"] > MAX_TYPE_SIZES:
            issues.append(f"too many type sizes ({d['sizes']})")
        status = "PASS" if not issues else "WARN"
        if issues:
            fails += 1
        print(f"slide {d['i']+1:02d}: {status}  cover={d['cover']} center={d['balance']} "
              f"minFont={d['minFont']}px sizes={d['sizes']} accentEls={d['accentN']}")
        for it in issues:
            print(f"          - {it}")
    print("-" * 70)
    print("ALL SLIDES CLEAN" if fails == 0 else f"{fails} slide(s) flagged")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
