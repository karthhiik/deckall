#!/usr/bin/env python3
"""Diagnose print + export rendering: emulate print media and the ?export=1
screen mode, screenshot, and report mean brightness (white page => ~255).
Also count visible slides in export mode."""
import sys, io
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image

target = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/live_aerwave.html"
path = Path(target).resolve()

def brightness(png):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    px = list(im.getdata()); n=len(px)
    return sum(0.2126*r+0.7152*g+0.0722*b for r,g,b in px)/n

with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader","--enable-webgl","--ignore-gpu-blocklist"])
    # 1) print media (what page.pdf renders)
    pg = b.new_page(viewport={"width":1280,"height":720})
    pg.route("**/*", lambda r: r.abort() if any(h in r.request.url for h in ("googleapis","gstatic","fontshare")) else r.continue_())
    pg.goto(path.as_uri()); pg.wait_for_timeout(800)
    pg.emulate_media(media="print")
    shot = pg.screenshot(full_page=True)
    print(f"PRINT media: full-page mean brightness = {brightness(shot):.1f}  (white≈255, dark<60 good)")

    # 2) export mode (?export=1) — count visible slides
    pg2 = b.new_page(viewport={"width":1280,"height":720})
    pg2.route("**/*", lambda r: r.abort() if any(h in r.request.url for h in ("googleapis","gstatic","fontshare")) else r.continue_())
    pg2.goto(path.as_uri()+"?export=1"); pg2.wait_for_timeout(800)
    vis = pg2.evaluate("""() => {
      const dk=document.getElementById('dk');
      const exporting = dk && dk.classList.contains('exporting');
      const bodyH = document.body.scrollHeight;
      const slides=[...document.querySelectorAll('.s')];
      const visible = slides.filter(s=>{const r=s.getBoundingClientRect();return r.height>50 && r.bottom>0;}).length;
      return {exporting, bodyH, total:slides.length};
    }""")
    print(f"EXPORT mode: exporting={vis['exporting']} bodyScrollHeight={vis['bodyH']} slides={vis['total']} (bodyH should be ~{vis['total']}*720)")
    b.close()
