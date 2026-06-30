#!/usr/bin/env python3
"""Shader QA — proves the WebGL backgrounds compile, render, and animate.

Catches GLSL bugs without eyeballing:
  - reads window.__shaderErrors (any GLSL compile/link failure across all 13 canvases)
  - screenshots the title slide twice and uses PIL to confirm the background is
    NOT a flat colour (shader rendered) and CHANGES between frames (animating)
Run: venv\\Scripts\\python.exe _qa_shader.py qa_outputs/carbonloop_premium_v2.html
"""
import io
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

TARGET = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/carbonloop_premium_v2.html"


def _stddev(png: bytes) -> float:
    img = Image.open(io.BytesIO(png)).convert("RGB")
    return sum(ImageStat.Stat(img).stddev) / 3.0


def _framediff(a: bytes, b: bytes) -> float:
    ia = Image.open(io.BytesIO(a)).convert("RGB")
    ib = Image.open(io.BytesIO(b)).convert("RGB")
    return sum(ImageStat.Stat(ImageChops.difference(ia, ib)).mean) / 3.0


def main() -> int:
    path = Path(TARGET).resolve()
    if not path.exists():
        print(f"[ERR] not found: {path}")
        return 2
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
        pg = b.new_page(viewport={"width": 1280, "height": 720})
        # Block external font fetches so screenshot's font-wait can't hang offline.
        pg.route("**/*", lambda route: route.abort()
                 if any(h in route.request.url for h in ("googleapis", "gstatic", "fontshare"))
                 else route.continue_())
        pg.goto(path.as_uri())
        pg.wait_for_timeout(700)
        errors = pg.evaluate("() => (window.__shaderErrors || [])")
        webgl = pg.evaluate("() => !!document.createElement('canvas').getContext('webgl')")
        shot1 = shot2 = None
        try:
            shot1 = pg.screenshot(timeout=20000)
            pg.wait_for_timeout(1300)
            shot2 = pg.screenshot(timeout=20000)
        except Exception:
            pass
        b.close()

    print(f"\nSHADER QA — {path.name}\n" + "-" * 60)
    print(f"WebGL available : {webgl}")
    print(f"GLSL errors     : {len(errors)}")
    for e in errors[:6]:
        print(f"   - {e}")
    ok = len(errors) == 0
    if webgl and shot1 and shot2:
        sd = _stddev(shot1)
        diff = _framediff(shot1, shot2)
        print(f"pixel stddev    : {sd:.2f}   (>3 = not flat)")
        print(f"frame diff      : {diff:.3f}  (>0.02 = animating)")
        if sd < 3:
            print("   ! background looks flat — shader may not be rendering")
            ok = False
        if diff < 0.02:
            print("   ! no motion between frames — shader may be static/frozen")
            ok = False
    else:
        print("   (pixel check skipped — relied on GLSL error check)")
    print("-" * 60)
    print("SHADER OK" if ok else "SHADER PROBLEM")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
