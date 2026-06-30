"""
Slide Fit-Pass — measured overflow guard for authored slide HTML.

WHY:
The LLM authoring slot (``slide_author``) owns 100% of the design. But an LLM has
no pixel-accurate sense of the 1280x720 frame, so dense slides can overflow and
clip at the bottom edge. This module is the industry-standard survival mechanic
for fixed-dimension slides: render the authored document in a headless browser,
MEASURE the true content size, and if it exceeds the frame apply a compensating
``transform: scale()`` so the slide fits exactly — nothing clips, background stays
full-bleed. This is the same measure-then-scale technique Gamma/Beautiful.ai-class
tools use; we converge directly from the measured ratio instead of guessing.

OWNERSHIP / FAITHFULNESS:
This pass adds NO design. It does not change colors, fonts, copy, or layout intent.
It only uniformly scales an over-full slide down to fit, or — when a slide is so
over-full that scaling would make it illegible (below ``min_scale``) — flags it so
the caller can ask the author to trim instead. The returned HTML is static (the
scale is baked into inline style); no browser is needed at serve time.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import structlog

logger = structlog.get_logger()

STAGE_W = 1280
STAGE_H = 720


@dataclass
class FitResult:
    html: str            # the (possibly) adjusted document
    content_w: float     # measured true content width (px)
    content_h: float     # measured true content height (px)
    scale: float         # scale applied (1.0 == untouched)
    fitted: bool         # True if a scale was applied
    overflowed: bool     # True if the slide exceeded the frame at all
    clamped: bool        # True if overflow was worse than min_scale (needs re-author)


# JS evaluated in-page: measure true content size, then (optionally) apply the
# compensating scale and return the outcome. Kept as one round-trip for speed.
_MEASURE_AND_FIT = r"""
(args) => {
  const W = args.W, H = args.H, floor = args.floor, tol = 8;

  // Pick the slide stage: the single top-level block. Fall back to <body>.
  let stage = null;
  const kids = Array.from(document.body.children).filter(
    el => el.tagName !== 'LINK' && el.tagName !== 'STYLE' && el.tagName !== 'SCRIPT'
  );
  if (kids.length === 1) stage = kids[0];
  else if (kids.length > 1) {
    // multiple roots -> wrap them so we scale as a unit
    const wrap = document.createElement('div');
    wrap.setAttribute('data-fit-wrap', '1');
    wrap.style.position = 'relative';
    wrap.style.width = W + 'px';
    wrap.style.height = H + 'px';
    while (document.body.firstChild) wrap.appendChild(document.body.firstChild);
    document.body.appendChild(wrap);
    stage = wrap;
  }
  if (!stage) stage = document.body;

  // Measure where the REAL content ends. Decorative glows/blobs/gradient
  // overlays are empty divs that bleed off-frame and would inflate scrollHeight
  // (even downward, under overflow:hidden), which previously triggered a needless
  // downscale. So we measure the lowest/rightmost edge of TEXT- and MEDIA-bearing
  // elements (and bordered/filled cards), ignoring empty decoration.
  const sRect = stage.getBoundingClientRect();
  let ch = 0, cwReal = 0;
  const isMedia = (t) => (t === 'IMG' || t === 'SVG' || t === 'CANVAS' || t === 'VIDEO' || t === 'svg');
  const nodes = stage.querySelectorAll('*');
  for (const el of nodes) {
    let ownText = false;
    for (const n of el.childNodes) {
      if (n.nodeType === 3 && n.textContent.trim()) { ownText = true; break; }
    }
    let carded = false;
    if (!ownText) {
      const cs = getComputedStyle(el);
      const hasBox = (parseFloat(cs.borderTopWidth) > 0 || parseFloat(cs.borderBottomWidth) > 0
                      || (cs.backgroundColor && cs.backgroundColor !== 'rgba(0, 0, 0, 0)'));
      carded = hasBox && !!(el.textContent && el.textContent.trim());
    }
    if (!ownText && !carded && !isMedia(el.tagName)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    ch = Math.max(ch, r.bottom - sRect.top);
    cwReal = Math.max(cwReal, r.right - sRect.left);
  }
  ch = Math.ceil(ch) + 4;            // tiny safety pad for card padding
  const cw = Math.ceil(cwReal);      // reported for diagnostics only
  if (ch < 5) ch = stage.scrollHeight;  // fallback if nothing matched

  // Only VERTICAL overflow drives the scale. Horizontal overflow is almost
  // always decorative bleed (clipped harmlessly by overflow:hidden); scaling on
  // it is what created the dead corner gap.
  const overflowed = ch > H + tol;
  let scale = 1;
  if (overflowed) scale = Math.min(H / ch, 1);

  let fitted = false, clamped = false;
  if (scale < 0.992) {
    if (scale < floor) { scale = floor; clamped = true; }
    // Compensate BOTH dimensions so the background still fills WxH after the
    // scale and relative-width content reflows to fill the widened box (no
    // horizontal gap), then scale the whole stage down from the top-left.
    stage.style.width = (W / scale) + 'px';
    stage.style.height = (H / scale) + 'px';
    stage.style.transformOrigin = 'top left';
    stage.style.transform = 'scale(' + scale + ')';
    stage.style.overflow = 'hidden';
    fitted = true;
  }
  return { ch, cw, scale, fitted, overflowed, clamped };
}
"""


async def fit_slide_html(
    html: str,
    *,
    width: int = STAGE_W,
    height: int = STAGE_H,
    min_scale: float = 0.62,
    timeout_ms: int = 8000,
) -> FitResult:
    """Render ``html`` headless, measure overflow, and scale-to-fit if needed.

    Returns a :class:`FitResult`. On any browser failure the original HTML is
    returned untouched (the guard never blocks generation).
    """
    if not html or "<" not in html:
        return FitResult(html or "", 0, 0, 1.0, False, False, False)

    try:
        from playwright.async_api import async_playwright
    except Exception as exc:  # noqa: BLE001
        logger.warning("slide_fitter_no_playwright", error=str(exc)[:160])
        return FitResult(html, 0, 0, 1.0, False, False, False)

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
            try:
                page = await browser.new_page(viewport={"width": width, "height": height},
                                               device_scale_factor=1)
                await page.set_content(html, wait_until="load", timeout=timeout_ms)
                # let webfonts settle so measurement reflects the real type
                try:
                    await page.evaluate("document.fonts && document.fonts.ready")
                    await page.wait_for_timeout(120)
                except Exception:  # noqa: BLE001
                    pass
                res = await page.evaluate(_MEASURE_AND_FIT,
                                          {"W": width, "H": height, "floor": min_scale})
                out_html = await page.content() if res.get("fitted") else html
            finally:
                await browser.close()
    except Exception as exc:  # noqa: BLE001
        logger.warning("slide_fitter_render_failed", error=str(exc)[:200])
        return FitResult(html, 0, 0, 1.0, False, False, False)

    fr = FitResult(
        html=out_html,
        content_w=float(res.get("cw") or 0),
        content_h=float(res.get("ch") or 0),
        scale=float(res.get("scale") or 1.0),
        fitted=bool(res.get("fitted")),
        overflowed=bool(res.get("overflowed")),
        clamped=bool(res.get("clamped")),
    )
    logger.info("slide_fit_pass", content_h=round(fr.content_h, 1), content_w=round(fr.content_w, 1),
                scale=round(fr.scale, 3), fitted=fr.fitted, clamped=fr.clamped)
    return fr


__all__ = ["fit_slide_html", "FitResult", "STAGE_W", "STAGE_H"]
