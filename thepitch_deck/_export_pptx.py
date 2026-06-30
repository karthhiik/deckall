#!/usr/bin/env python3
"""Export the backend premium HTML deck to a retina-image PPTX: capture each
slide (export mode keeps WebGL shaders) at 2x DPI, then build the .pptx via the
existing screenshot_exports builder. Proves PPTX export from the backend HTML."""
import sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from playwright.sync_api import sync_playwright
from app.services.v4.screenshot_exports import build_pptx_from_screenshots

src = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/live_aerwave.html"
path = Path(src).resolve()
out = path.with_name(path.stem + "_deck.pptx")

pngs: list[bytes] = []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    ctx = b.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=2.0)
    pg = ctx.new_page()
    pg.route("**/*", lambda r: r.abort()
             if any(h in r.request.url for h in ("googleapis", "gstatic", "fontshare"))
             else r.continue_())
    pg.goto(path.as_uri() + "?export=1")
    pg.wait_for_timeout(1500)            # shaders + fonts
    slides = pg.locator(".s")
    n = slides.count()
    for i in range(n):
        pngs.append(slides.nth(i).screenshot(type="png", timeout=15000))
    b.close()

pptx = build_pptx_from_screenshots(pngs, "Aerwave")
out.write_bytes(pptx)
print(f"captured {len(pngs)} slides @2x")
print(f"wrote {out}  ({len(pptx):,} bytes)")
print("valid PPTX (zip):", pptx[:2] == b"PK")
