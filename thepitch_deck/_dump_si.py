#!/usr/bin/env python3
"""Dump the .si inner HTML of each slide for inspection."""
import sys, re
from pathlib import Path
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/live_aerwave.html"
path = Path(target).resolve()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1920, "height": 1080})
    pg.goto(path.as_uri())
    pg.wait_for_timeout(300)
    data = pg.evaluate(r"""() => {
      const out=[];
      document.querySelectorAll('.s').forEach((sec,i)=>{
        const si=sec.querySelector('.si');
        const txt = si ? si.innerText.trim().slice(0,200) : '(no .si)';
        const html = si ? si.innerHTML.length : 0;
        out.push({i, textLen: (si?si.innerText.trim().length:0), htmlLen: html, sample: txt});
      });
      return out;
    }""")
    b.close()
for d in data:
    print(f"slide {d['i']+1:02d}: textLen={d['textLen']} htmlLen={d['htmlLen']}")
    print(f"   text: {d['sample']!r}")
