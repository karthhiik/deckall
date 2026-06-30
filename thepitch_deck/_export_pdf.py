#!/usr/bin/env python3
"""Export the backend premium HTML deck to a VECTOR PDF via Chromium
print-to-PDF (selectable text, embedded fonts, one slide per page). Proves the
best-quality export path that doesn't rely on raster screenshots."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

src = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/live_aerwave.html"
path = Path(src).resolve()
out = path.with_suffix(".pdf")

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto(path.as_uri())
    pg.wait_for_timeout(900)            # let fonts + layout settle
    pg.emulate_media(media="print")
    pg.pdf(path=str(out), width="1280px", height="720px",
           print_background=True, prefer_css_page_size=True)
    b.close()

data = out.read_bytes()
print(f"wrote {out}  ({len(data):,} bytes)")
print("valid PDF :", data[:4] == b"%PDF")

# Verify text is selectable (vector, not a screenshot) + page count
try:
    from pypdf import PdfReader
    r = PdfReader(str(out))
    txt = (r.pages[0].extract_text() or "")
    print("pages     :", len(r.pages))
    print("selectable text on p1:", repr(txt[:80]))
    print("=> VECTOR (text selectable)" if txt.strip() else "=> no text extracted (raster?)")
except Exception as e:
    print("pypdf check skipped:", e)
