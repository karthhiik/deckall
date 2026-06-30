#!/usr/bin/env python3
"""Automated layout QA for rendered decks — measures geometry in headless Chromium.

This is how we get "zero error + accuracy" WITHOUT eyeballing: render the deck in a
real browser at 1920x1080 and assert hard rules per slide:
  - content is not clipped / does not overflow the safe frame
  - content does not collide with the footer
  - data-viz / illustration SVGs meet a minimum size
Run:  venv\\Scripts\\python.exe _qa_layout.py qa_outputs/carbonloop_premium_v2.html
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

TARGET = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/carbonloop_premium_v2.html"
MIN_CHART_W = 320           # data-viz should be at least this wide
FOOTER_GAP = 4              # px tolerance before we call it a footer collision

FREEZE_CSS = """
*{animation:none!important;transition:none!important}
.s{opacity:1!important;transform:none!important}
"""

MEASURE_JS = """
() => {
  const out = [];
  const secs = [...document.querySelectorAll('.s')];
  secs.forEach((sec, i) => {
    const si = sec.querySelector('.si');
    const page = sec.querySelector('.pageno');
    let maxBottom = 0, minTop = 1e9;
    [...si.children].forEach(c => {
      const r = c.getBoundingClientRect();
      if (r.bottom > maxBottom) maxBottom = r.bottom;
      if (r.top < minTop) minTop = r.top;
    });
    const footTop = page ? page.getBoundingClientRect().top : 1080;
    const charts = [...sec.querySelectorAll('.vizbox svg')]
      .map(s => { const r = s.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; });
    const decos = [...sec.querySelectorAll('.illu svg, .funds svg')]
      .map(s => { const r = s.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; });
    out.push({
      i,
      clipped: Math.max(0, si.scrollHeight - si.clientHeight),
      topY: Math.round(minTop),
      bottomY: Math.round(maxBottom),
      footTop: Math.round(footTop),
      charts,
      decos,
    });
  });
  return out;
}
"""


def main() -> int:
    path = Path(TARGET).resolve()
    if not path.exists():
        print(f"[ERR] file not found: {path}")
        return 2
    failures = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.goto(path.as_uri())
        page.add_style_tag(content=FREEZE_CSS)
        page.wait_for_timeout(400)
        data = page.evaluate(MEASURE_JS)
        browser.close()

    print(f"\nLAYOUT QA — {path.name}  (viewport 1920x1080)\n" + "-" * 64)
    for d in data:
        i = d["i"]
        issues = []
        if d["clipped"] > 2:
            issues.append(f"content clipped by {d['clipped']}px")
        if d["topY"] < 0:
            issues.append(f"content above top edge (y={d['topY']})")
        if d["bottomY"] > d["footTop"] - FOOTER_GAP:
            issues.append(f"content overlaps footer (bottom={d['bottomY']} > footer={d['footTop']})")
        for (w, h) in d["charts"]:
            if w < MIN_CHART_W:
                issues.append(f"chart too small ({w}x{h}px)")
        status = "PASS" if not issues else "FAIL"
        if issues:
            failures += 1
        viz = (d["charts"] + d["decos"])
        svg_note = f"  viz={viz}" if viz else ""
        print(f"slide {i+1:02d}: {status}{svg_note}")
        for it in issues:
            print(f"          - {it}")
    print("-" * 64)
    print(f"{'ALL SLIDES PASS' if failures == 0 else str(failures) + ' SLIDE(S) FAILED'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
