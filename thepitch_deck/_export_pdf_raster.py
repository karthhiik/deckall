#!/usr/bin/env python3
"""Reliable PDF export: screenshot each slide from the ?export=1 HTML (looks
exactly like the live deck, WebGL included) at 2x, assemble into a PDF via the
existing builder. Then verify the actual PDF pages are NOT white."""
import sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from playwright.sync_api import sync_playwright
from app.services.v4.screenshot_exports import build_pdf_from_screenshots

src = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/greenpulse_v2.html"
is_url = src.startswith("http")
base = src if is_url else Path(src).resolve().as_uri()
url = base + ("&" if "?" in base else "?") + "export=1"
out = ROOT / "qa_outputs" / "greenpulse_v3.pdf"

pngs = []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    ctx = b.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=2.0)
    pg = ctx.new_page()
    pg.route("**/*", lambda r: r.abort()
             if any(h in r.request.url for h in ("googleapis", "gstatic", "fontshare"))
             else r.continue_())
    pg.goto(url)
    pg.wait_for_timeout(2000)            # let shader settle + freeze (>700ms)
    slides = pg.locator(".s")
    n = slides.count()
    for i in range(n):
        pngs.append(slides.nth(i).screenshot(type="png", animations="disabled", timeout=20000))
    b.close()

pdf = build_pdf_from_screenshots(pngs, "GreenPulse")
out.write_bytes(pdf)
print(f"captured {len(pngs)} slides -> {out}  ({len(pdf):,} bytes)")

# verify pixels are real (not white)
import fitz
d = fitz.open(str(out))
for i in range(min(3, d.page_count)):
    pix = d[i].get_pixmap()
    mean = sum(pix.samples) / len(pix.samples)
    print(f"  page {i+1}: {pix.width}x{pix.height} mean={mean:.1f} (white=255)")
print("pages:", d.page_count)
