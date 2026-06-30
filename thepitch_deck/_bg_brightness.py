#!/usr/bin/env python3
"""Measure the mean brightness of the shader background (content hidden) to
confirm the atmosphere is actually visible, not flat near-black."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

target = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/live_aerwave.html"
path = Path(target).resolve()
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    pg.goto(path.as_uri())
    pg.wait_for_timeout(1500)  # let the shader paint a few frames
    # hide content layers so we measure only the canvas background
    pg.add_style_tag(content=".si,.brand,.pageno,.scrim,.vignette,.grain,.atmo{opacity:0!important}")
    pg.wait_for_timeout(400)
    shot = pg.screenshot()
    b.close()

# mean luminance of the PNG via simple decode
from PIL import Image
import io
im = Image.open(io.BytesIO(shot)).convert("RGB")
px = list(im.getdata())
n = len(px)
mean = sum(0.2126*r+0.7152*g+0.0722*b for r, g, b in px) / n
# also max channel presence
maxc = max(max(p) for p in px)
print(f"{target}")
print(f"  mean luminance (0-255): {mean:.1f}   (near-black <8 = invisible bg)")
print(f"  brightest pixel channel: {maxc}")
