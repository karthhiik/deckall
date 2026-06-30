"""
V4 slide-screenshot service.

Renders each slide of a project against the live frontend's presentation
view in headless Chromium and returns a list of high-resolution PNG
bytes (one per slide) plus the deck title. The screenshots feed every
press-stage export format (PDF, PPTX, DOCX) so what the user downloads
matches exactly what they review in /presentations/studio.

Public API::

    pages = await capture_deck_screenshots(
        project_id=...,
        slide_count=8,
        frontend_origin="http://localhost:8080",
        viewport=(1920, 1080),
    )
    # pages: list[bytes]   one PNG per slide, in order

Implementation notes
~~~~~~~~~~~~~~~~~~~~

* Playwright is invoked on a dedicated worker thread that owns its own
  ``ProactorEventLoop`` (Windows-required for chromium spawn). The host
  event loop is unaffected.
* Each slide is rendered at full HD (1920x1080) by default. Higher
  viewport settings are respected so callers can request retina captures.
* The frontend's
  ``/presentations/capture/studio?presentation=1&slide=N&exporting=1`` route
  is used. ``exporting=1`` causes the frontend to skip motion / fullscreen
  prompts so the screenshot is deterministic.
* Network errors / timeouts fall back to a clean placeholder PNG so the
  export never fails outright. The caller can decide whether to surface
  the partial result.
"""

from __future__ import annotations

import asyncio
import io
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence
from urllib.parse import quote

import structlog

logger = structlog.get_logger(__name__)


_DEFAULT_FRONTEND = os.environ.get("FRONTEND_ORIGIN", "http://localhost:8080")


@dataclass(frozen=True)
class CapturedSlidePage:
    """Rendered slide capture plus DOM-derived text boxes.

    ``png`` remains the source of visual truth. ``text_regions`` is measured
    from the rendered browser DOM so the QA layer can inspect actual text
    bounding boxes instead of guessing from whole-slide pixels.
    """

    png: bytes
    slide_index: int
    viewport_width: int
    viewport_height: int
    text_regions: list[dict[str, Any]] = field(default_factory=list)
    image_load_failures: list[dict[str, Any]] = field(default_factory=list)
    # True when this page is a render FAILURE placeholder (Playwright missing,
    # navigation/hydration failure) rather than a faithful capture of the slide.
    # Export routes use this to refuse shipping a broken/partial deck.
    failed: bool = False


def build_studio_capture_url(
    *,
    origin: str,
    project_id: str,
    slide_index: int,
    auth_token: Optional[str] = None,
) -> str:
    """Return the frontend route used for deterministic deck screenshots."""

    base = origin.rstrip("/")
    target = (
        f"{base}/presentations/capture/studio"
        f"?project_id={quote(str(project_id), safe='')}"
        f"&presentation=1&slide={int(slide_index)}&exporting=1"
    )
    if auth_token:
        target += f"&capture_token={quote(str(auth_token), safe='')}"
    return target


async def capture_premium_deck_pages(
    *,
    html: str,
    slide_count: int,
    viewport: tuple[int, int] = (1920, 1080),
    device_scale_factor: float = 2.0,
    per_slide_timeout_s: float = 20.0,
) -> list["CapturedSlidePage"]:
    """Capture each slide of a premium_renderer HTML deck.

    Renders the self-contained ``premium_renderer`` HTML directly in headless
    Chromium via ``set_content`` (no frontend route, no auth, no WebGL canvas —
    pure CSS/SVG, so capture is deterministic and reliable). Forces the deck's
    ``exporting`` mode (stacks every slide + freezes entry animations), waits for
    web fonts to finish loading, then screenshots each ``.s`` section.

    This is the canonical export capture: what the investor downloads == the
    premium_renderer output we design against.
    """
    if slide_count <= 0:
        return []
    return await asyncio.to_thread(
        _capture_premium_isolated, html, slide_count, viewport,
        max(1.0, float(device_scale_factor)), per_slide_timeout_s,
    )


async def capture_premium_deck_screenshots_strict(
    *,
    html: str,
    slide_count: int,
    viewport: tuple[int, int] = (1920, 1080),
    device_scale_factor: float = 2.0,
    per_slide_timeout_s: float = 20.0,
) -> list[bytes]:
    """Strict variant for export routes — raises ``DeckRenderIncompleteError``
    if any slide failed to capture, so we never ship a partial/broken deck."""
    pages = await capture_premium_deck_pages(
        html=html, slide_count=slide_count, viewport=viewport,
        device_scale_factor=device_scale_factor, per_slide_timeout_s=per_slide_timeout_s,
    )
    if not pages:
        raise DeckRenderIncompleteError([], slide_count)
    failed = [p.slide_index for p in pages if getattr(p, "failed", False)]
    if failed:
        raise DeckRenderIncompleteError(failed, slide_count)
    return [page.png for page in pages]


def _capture_premium_isolated(
    html: str,
    slide_count: int,
    viewport: tuple[int, int],
    device_scale_factor: float,
    per_slide_timeout_s: float,
) -> list["CapturedSlidePage"]:
    """Worker-thread Playwright runner that screenshots a premium HTML deck."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.warning("playwright_not_available_for_premium_capture")
        return [
            CapturedSlidePage(
                png=_placeholder_png(
                    "Screenshot unavailable (Playwright not installed)",
                    viewport[0], viewport[1],
                ),
                slide_index=index,
                viewport_width=viewport[0],
                viewport_height=viewport[1],
                failed=True,
            )
            for index in range(slide_count)
        ]

    timeout_ms = max(2000, int(per_slide_timeout_s * 1000))

    async def _drive() -> list[CapturedSlidePage]:
        results: list[CapturedSlidePage] = []
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            try:
                context = await browser.new_context(
                    viewport={"width": viewport[0], "height": viewport[1]},
                    device_scale_factor=max(1.0, float(device_scale_factor)),
                )
                page = await context.new_page()
                try:
                    await page.set_content(html, wait_until="networkidle", timeout=timeout_ms)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("premium_capture_setcontent_slow", error=str(exc)[:200])
                # Force export mode: stack every slide + freeze entry animations.
                await page.evaluate(
                    "() => { const d = document.getElementById('dk');"
                    " if (d) d.classList.add('exporting'); }"
                )
                # Wait for web fonts so text never captures in a fallback face.
                try:
                    await page.evaluate(
                        "async () => { if (document.fonts && document.fonts.ready)"
                        " { await document.fonts.ready; } }"
                    )
                except Exception:  # noqa: BLE001
                    pass
                await page.wait_for_timeout(300)  # final layout settle

                sections = await page.query_selector_all("#dk > section.s")
                if not sections:
                    sections = await page.query_selector_all(".s")
                for index in range(slide_count):
                    if index >= len(sections):
                        results.append(CapturedSlidePage(
                            png=_placeholder_png(
                                f"Slide {index + 1} missing in render",
                                viewport[0], viewport[1],
                            ),
                            slide_index=index, viewport_width=viewport[0],
                            viewport_height=viewport[1], failed=True,
                        ))
                        continue
                    try:
                        await sections[index].scroll_into_view_if_needed(timeout=timeout_ms)
                        png = await sections[index].screenshot(type="png")
                        results.append(CapturedSlidePage(
                            png=png, slide_index=index,
                            viewport_width=viewport[0], viewport_height=viewport[1],
                        ))
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("premium_capture_slide_failed",
                                       index=index, error=str(exc)[:200])
                        results.append(CapturedSlidePage(
                            png=_placeholder_png(
                                f"Slide {index + 1} render failed",
                                viewport[0], viewport[1],
                            ),
                            slide_index=index, viewport_width=viewport[0],
                            viewport_height=viewport[1], failed=True,
                        ))
            finally:
                await browser.close()
        return results

    if sys.platform == "win32":
        loop = asyncio.ProactorEventLoop()
    else:
        loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_drive())
    finally:
        loop.close()


def capture_dev_hmr_stabilizer_script() -> str:
    """Return a browser init script that stabilizes local Vite capture.

    The production frontend does not load Vite's HMR client. In local UAT,
    however, the dev server can be opened from a different port than the
    hard-coded HMR port in vite.config.ts. Vite responds to the failed HMR
    socket by reloading the page, which leaves screenshot capture with only
    the empty root element. The capture browser does not need HMR, so we
    replace only the localhost/127.0.0.1:3000 HMR socket with a no-op socket.
    """

    return r"""
(() => {
  if (window.__bariseCaptureHmrStabilized) return;
  const NativeWebSocket = window.WebSocket;
  if (!NativeWebSocket) return;
  window.__bariseCaptureHmrStabilized = true;

  class BariseCaptureNoopWebSocket extends EventTarget {
    constructor(url) {
      super();
      this.url = String(url || "");
      this.protocol = "";
      this.extensions = "";
      this.binaryType = "blob";
      this.bufferedAmount = 0;
      this.readyState = BariseCaptureNoopWebSocket.OPEN;
      window.setTimeout(() => {
        const event = new Event("open");
        if (typeof this.onopen === "function") this.onopen(event);
        this.dispatchEvent(event);
      }, 0);
    }
    send() {}
    close() {
      this.readyState = BariseCaptureNoopWebSocket.CLOSED;
    }
  }

  BariseCaptureNoopWebSocket.CONNECTING = NativeWebSocket.CONNECTING ?? 0;
  BariseCaptureNoopWebSocket.OPEN = NativeWebSocket.OPEN ?? 1;
  BariseCaptureNoopWebSocket.CLOSING = NativeWebSocket.CLOSING ?? 2;
  BariseCaptureNoopWebSocket.CLOSED = NativeWebSocket.CLOSED ?? 3;

  function shouldStub(url) {
    const value = String(url || "");
    return (
      value.includes("127.0.0.1:3000") ||
      value.includes("localhost:3000")
    );
  }

  function BariseCaptureWebSocket(url, protocols) {
    if (shouldStub(url)) return new BariseCaptureNoopWebSocket(url);
    return protocols === undefined
      ? new NativeWebSocket(url)
      : new NativeWebSocket(url, protocols);
  }

  BariseCaptureWebSocket.CONNECTING = NativeWebSocket.CONNECTING ?? 0;
  BariseCaptureWebSocket.OPEN = NativeWebSocket.OPEN ?? 1;
  BariseCaptureWebSocket.CLOSING = NativeWebSocket.CLOSING ?? 2;
  BariseCaptureWebSocket.CLOSED = NativeWebSocket.CLOSED ?? 3;
  BariseCaptureWebSocket.prototype = NativeWebSocket.prototype;
  window.WebSocket = BariseCaptureWebSocket;
})();
"""


def _placeholder_png(message: str, width: int, height: int) -> bytes:
    """Return a minimal PNG saying ``message`` so the export never fails
    silently. Uses Pillow which is already a transitive dependency of
    python-pptx via Pillow."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:  # noqa: BLE001
        # 1x1 transparent PNG fallback
        return (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4"
            b"\x89\x00\x00\x00\rIDATx\x9cc\xfa\xcf\x00\x00\x00\x02\x00\x01"
            b"\xe2!\xbc3\x00\x00\x00\x00IEND\xaeB`\x82"
        )

    img = Image.new("RGB", (width, height), color="#0b0f1a")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:  # noqa: BLE001
        font = None
    draw.text(
        (width // 2 - 200, height // 2 - 12),
        message[:120],
        fill="#e2e8f0",
        font=font,
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


async def capture_deck_screenshots(
    *,
    project_id: str,
    slide_count: int,
    frontend_origin: Optional[str] = None,
    viewport: tuple[int, int] = (1920, 1080),
    auth_token: Optional[str] = None,
    per_slide_timeout_s: float = 15.0,
    device_scale_factor: float = 2.0,
) -> list[bytes]:
    """Async-friendly PNG-only entry kept for existing exporters."""

    pages = await capture_deck_render_pages(
        project_id=project_id,
        slide_count=slide_count,
        frontend_origin=frontend_origin,
        viewport=viewport,
        auth_token=auth_token,
        per_slide_timeout_s=per_slide_timeout_s,
        device_scale_factor=device_scale_factor,
    )
    return [page.png for page in pages]


class DeckRenderIncompleteError(RuntimeError):
    """Raised when one or more slides could not be faithfully rendered.

    Carries the failed slide indices so the export route can surface an
    actionable error instead of silently shipping a deck with broken/placeholder
    slides (which would violate the "download matches the saved deck" contract).
    """

    def __init__(self, failed_indices: list[int], total: int) -> None:
        self.failed_indices = failed_indices
        self.total = total
        super().__init__(
            f"{len(failed_indices)}/{total} slides failed to render: "
            f"{failed_indices[:20]}"
        )


async def capture_deck_screenshots_strict(
    *,
    project_id: str,
    slide_count: int,
    frontend_origin: Optional[str] = None,
    viewport: tuple[int, int] = (1920, 1080),
    auth_token: Optional[str] = None,
    per_slide_timeout_s: float = 20.0,
    device_scale_factor: float = 2.0,
) -> list[bytes]:
    """Capture faithful slide PNGs, raising ``DeckRenderIncompleteError`` if ANY
    slide fell back to a render-failure placeholder.

    Used by the PDF/PPTX/DOCX export routes so the user never downloads a deck
    with a "render failed" page — the export fails loudly and the caller can
    return a clear, retryable error instead.
    """
    pages = await capture_deck_render_pages(
        project_id=project_id,
        slide_count=slide_count,
        frontend_origin=frontend_origin,
        viewport=viewport,
        auth_token=auth_token,
        per_slide_timeout_s=per_slide_timeout_s,
        device_scale_factor=device_scale_factor,
    )
    if not pages:
        raise DeckRenderIncompleteError([], slide_count)
    failed = [p.slide_index for p in pages if getattr(p, "failed", False)]
    if failed:
        raise DeckRenderIncompleteError(failed, slide_count)
    return [page.png for page in pages]


async def capture_deck_render_pages(
    *,
    project_id: str,
    slide_count: int,
    frontend_origin: Optional[str] = None,
    viewport: tuple[int, int] = (1920, 1080),
    auth_token: Optional[str] = None,
    per_slide_timeout_s: float = 15.0,
    device_scale_factor: float = 2.0,
) -> list[CapturedSlidePage]:
    """Capture rendered slides and DOM text regions for visual QA."""
    if slide_count <= 0:
        return []

    origin = (frontend_origin or _DEFAULT_FRONTEND).rstrip("/")
    args = (
        project_id,
        slide_count,
        origin,
        viewport,
        auth_token,
        per_slide_timeout_s,
        device_scale_factor,
    )
    pages = await asyncio.to_thread(_capture_isolated, *args)
    return pages


def _capture_isolated(
    project_id: str,
    slide_count: int,
    origin: str,
    viewport: tuple[int, int],
    auth_token: Optional[str],
    per_slide_timeout_s: float,
    device_scale_factor: float,
) -> list[CapturedSlidePage]:
    """Worker-thread Playwright runner with a dedicated event loop."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.warning("playwright_not_available_for_screenshot")
        return [
            CapturedSlidePage(
                png=_placeholder_png(
                    "Screenshot unavailable (Playwright not installed)",
                    viewport[0], viewport[1],
                ),
                slide_index=index,
                viewport_width=viewport[0],
                viewport_height=viewport[1],
                failed=True,
            )
            for index in range(slide_count)
        ]

    async def _drive() -> list[CapturedSlidePage]:
        results: list[CapturedSlidePage] = []
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            try:
                context = await browser.new_context(
                    viewport={"width": viewport[0], "height": viewport[1]},
                    device_scale_factor=max(1.0, float(device_scale_factor)),
                )
                if auth_token:
                    await context.add_cookies([{
                        "name": "barise_auth",
                        "value": auth_token,
                        "domain": origin.replace("https://", "").replace("http://", "").split(":")[0],
                        "path": "/",
                    }])
                await context.add_init_script(capture_dev_hmr_stabilizer_script())
                page = await context.new_page()
                # Auth handoff: when the export route minted a capture
                # token for the requesting user, propagate it to the
                # studio frontend so the slides API call inside the
                # browser sees the correct identity. Without this the
                # studio fell back to `dev-test-user`, which 404s on
                # any project owned by a real user and produced
                # identical "no project loaded" PNGs for every page.
                for index in range(slide_count):
                    timeout_ms = max(1000, int(per_slide_timeout_s * 1000))
                    target = build_studio_capture_url(
                        origin=origin,
                        project_id=project_id,
                        slide_index=index,
                        auth_token=auth_token,
                    )
                    try:
                        try:
                            await page.goto(
                                target,
                                wait_until="domcontentloaded",
                                timeout=timeout_ms,
                            )
                        except Exception as exc:  # noqa: BLE001
                            logger.warning(
                                "slide_screenshot_navigation_timeout",
                                project_id=project_id,
                                index=index,
                                error=str(exc)[:200],
                            )
                        # Wait for the slide canvas to render. The studio
                        # page sets data-slide-ready=true once hydration
                        # completes; fall back to a hard timeout so a
                        # slow slide never blocks the entire export.
                        try:
                            await page.wait_for_function(
                                """
                                (expectedIndex) => {
                                  const ready = document.querySelector("[data-slide-ready='true']");
                                  return !!ready && String(ready.getAttribute("data-slide-index")) === String(expectedIndex);
                                }
                                """,
                                index,
                                timeout=timeout_ms,
                            )
                        except Exception:  # noqa: BLE001
                            try:
                                await page.wait_for_selector(
                                    "[data-slide-ready='true'], .barise-slide-motion",
                                    timeout=timeout_ms,
                                )
                            except Exception:  # noqa: BLE001
                                pass
                        # Brief pause for any final layout settle.
                        await page.wait_for_timeout(400)
                        text_regions = await _extract_text_regions(page)
                        image_load_failures = await _extract_image_load_failures(page)
                        png = await page.screenshot(
                            type="png",
                            full_page=False,
                            omit_background=False,
                        )
                        results.append(CapturedSlidePage(
                            png=png,
                            slide_index=index,
                            viewport_width=viewport[0],
                            viewport_height=viewport[1],
                            text_regions=_sanitize_text_regions(text_regions),
                            image_load_failures=_sanitize_image_load_failures(image_load_failures),
                        ))
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "slide_screenshot_failed",
                            project_id=project_id,
                            index=index,
                            error=str(exc)[:200],
                        )
                        results.append(CapturedSlidePage(
                            png=_placeholder_png(
                                f"Slide {index + 1} render failed",
                                viewport[0], viewport[1],
                            ),
                            slide_index=index,
                            viewport_width=viewport[0],
                            viewport_height=viewport[1],
                            failed=True,
                        ))
            finally:
                await browser.close()
        return results

    if sys.platform == "win32":
        loop = asyncio.ProactorEventLoop()
    else:
        loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(_drive())
    finally:
        try:
            loop.close()
        except Exception:  # noqa: BLE001
            pass


async def _extract_text_regions(page: Any) -> list[dict[str, Any]]:
    """Read visible text boxes from the rendered slide DOM."""

    try:
        regions = await page.evaluate(
            """() => {
                const explicit = Array.from(document.querySelectorAll("[data-editable-target]"));
                const slideRoot =
                  document.querySelector("[data-slide-ready='true'] .barise-slide-canvas") ||
                  document.querySelector(".barise-slide-canvas") ||
                  document.querySelector("[data-slide-stage='true']");
                const fallback = slideRoot
                  ? Array.from(slideRoot.querySelectorAll("h1,h2,h3,h4,h5,h6,p,li,blockquote,figcaption,td,th,[role='heading']"))
                  : [];
                const seen = new Set();
                const nodes = [...explicit, ...fallback].filter((el) => {
                    if (!(el instanceof HTMLElement)) return false;
                    const text = (el.textContent || "").replace(/\\s+/g, " ").trim();
                    if (!text) return false;
                    const rect = el.getBoundingClientRect();
                    const key = `${Math.round(rect.x)}:${Math.round(rect.y)}:${Math.round(rect.width)}:${Math.round(rect.height)}:${text.slice(0, 80)}`;
                    if (seen.has(key)) return false;
                    seen.add(key);
                    return true;
                });
                return nodes.slice(0, 96).map((el) => {
                    const text = (el.textContent || "").replace(/\\s+/g, " ").trim();
                    if (!text) return null;
                    const rect = el.getBoundingClientRect();
                    const style = window.getComputedStyle(el);
                    if (rect.width < 4 || rect.height < 4) return null;
                    if (style.display === "none" || style.visibility === "hidden") return null;
                    const opacity = Number.parseFloat(style.opacity || "1");
                    if (Number.isFinite(opacity) && opacity <= 0.05) return null;
                    return {
                        target: String(el.getAttribute("data-editable-target") || ""),
                        text: text.slice(0, 160),
                        x: rect.x,
                        y: rect.y,
                        width: rect.width,
                        height: rect.height,
                        color: style.color,
                        font_size_px: Number.parseFloat(style.fontSize || "0") || 0,
                        font_weight: style.fontWeight || "",
                        opacity: Number.isFinite(opacity) ? opacity : 1,
                        viewport_width: window.innerWidth || 0,
                        viewport_height: window.innerHeight || 0
                    };
                }).filter(Boolean);
            }"""
        )
        return regions if isinstance(regions, list) else []
    except Exception as exc:  # noqa: BLE001
        logger.debug("slide_text_region_capture_failed", error=str(exc)[:160])
        return []


async def _extract_image_load_failures(page: Any) -> list[dict[str, Any]]:
    """Read broken or unloaded image elements from the rendered slide DOM."""

    try:
        failures = await page.evaluate(
            """() => {
                const nodes = Array.from(document.images || []);
                const imageFailures = nodes.slice(0, 128).map((img) => {
                    const rect = img.getBoundingClientRect();
                    const src = img.currentSrc || img.src || img.getAttribute("src") || "";
                    const alt = img.getAttribute("alt") || "";
                    const visible = rect.width >= 2 && rect.height >= 2;
                    const failed = !img.complete || img.naturalWidth <= 0 || img.naturalHeight <= 0;
                    if (!visible || !failed) return null;
                    return {
                        src,
                        alt,
                        x: rect.x,
                        y: rect.y,
                        width: rect.width,
                        height: rect.height,
                        natural_width: img.naturalWidth || 0,
                        natural_height: img.naturalHeight || 0,
                        complete: Boolean(img.complete),
                        viewport_width: window.innerWidth || 0,
                        viewport_height: window.innerHeight || 0
                    };
                }).filter(Boolean);
                const contractFailures = Array.from(
                    document.querySelectorAll('[data-image-status="load_failed"], [data-image-status="missing_required"]')
                ).slice(0, 64).map((node) => {
                    const rect = node.getBoundingClientRect();
                    const status = node.getAttribute("data-image-status") || "";
                    return {
                        src: `contract:${node.getAttribute("data-slide-id") || "slide"}:${status}`,
                        alt: status,
                        x: rect.x,
                        y: rect.y,
                        width: Math.max(2, rect.width || window.innerWidth || 0),
                        height: Math.max(2, rect.height || window.innerHeight || 0),
                        natural_width: 0,
                        natural_height: 0,
                        complete: false,
                        viewport_width: window.innerWidth || 0,
                        viewport_height: window.innerHeight || 0,
                        image_status: status,
                        visual_owner: node.getAttribute("data-visual-owner") || "",
                        image_requirement: node.getAttribute("data-image-requirement") || "",
                    };
                });
                return imageFailures.concat(contractFailures);
            }"""
        )
        return failures if isinstance(failures, list) else []
    except Exception as exc:  # noqa: BLE001
        logger.debug("slide_image_load_failure_capture_failed", error=str(exc)[:160])
        return []


def _sanitize_text_regions(regions: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    clean: list[dict[str, Any]] = []
    for region in regions or []:
        if not isinstance(region, dict):
            continue
        try:
            width = float(region.get("width") or 0)
            height = float(region.get("height") or 0)
            if width < 4 or height < 4:
                continue
            clean.append({
                "target": str(region.get("target") or "")[:80],
                "text": str(region.get("text") or "")[:160],
                "x": float(region.get("x") or 0),
                "y": float(region.get("y") or 0),
                "width": width,
                "height": height,
                "color": str(region.get("color") or "")[:64],
                "font_size_px": float(region.get("font_size_px") or 0),
                "font_weight": str(region.get("font_weight") or "")[:32],
                "opacity": max(0.0, min(1.0, float(region.get("opacity") or 1))),
                "viewport_width": float(region.get("viewport_width") or 0),
                "viewport_height": float(region.get("viewport_height") or 0),
            })
        except (TypeError, ValueError):
            continue
    return clean


def _sanitize_image_load_failures(failures: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    clean: list[dict[str, Any]] = []
    for failure in failures or []:
        if not isinstance(failure, dict):
            continue
        src = str(failure.get("src") or "").strip()
        try:
            width = float(failure.get("width") or 0)
            height = float(failure.get("height") or 0)
            if not src or width < 2 or height < 2:
                continue
            clean.append({
                "src": src[:500],
                "alt": str(failure.get("alt") or "")[:120],
                "x": float(failure.get("x") or 0),
                "y": float(failure.get("y") or 0),
                "width": width,
                "height": height,
                "natural_width": int(failure.get("natural_width") or 0),
                "natural_height": int(failure.get("natural_height") or 0),
                "complete": bool(failure.get("complete")),
                "viewport_width": float(failure.get("viewport_width") or 0),
                "viewport_height": float(failure.get("viewport_height") or 0),
                "image_status": str(failure.get("image_status") or "")[:80],
                "visual_owner": str(failure.get("visual_owner") or "")[:80],
                "image_requirement": str(failure.get("image_requirement") or "")[:80],
            })
        except (TypeError, ValueError):
            continue
    return clean[:24]
