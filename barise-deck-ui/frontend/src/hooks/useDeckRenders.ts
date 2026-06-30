import { useEffect, useMemo } from "react";
import { useEditor } from "@/stores/editorStore";
import { getToken } from "@/lib/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8003";

/**
 * Renders the WHOLE deck through the canonical premium renderer in ONE request
 * (`POST /render-slides`) and stores the per-slide HTML in the editor store, so:
 *   • the canvas + every filmstrip thumbnail share a single render (no 13× hit),
 *   • the render uses the live, in-editor slide data → edits appear instantly
 *     with no DB-write race,
 *   • the editor preview is byte-identical to the exported PDF/PPTX.
 *
 * Re-runs (debounced) whenever the slide content changes. Mount ONCE per editor.
 */
export function useDeckRenders(projectId?: string) {
  const slides = useEditor((s) => s.slides);
  const renderBump = useEditor((s) => s.renderBump);
  const setRenderedHtml = useEditor((s) => s.setRenderedHtml);
  const setRenderFailed = useEditor((s) => s.setRenderFailed);

  // Re-render when slide content changes OR a deck-level change (theme) bumps.
  const sig = useMemo(() => {
    try { return JSON.stringify(slides) + "#" + renderBump; } catch { return slides.length + "#" + renderBump; }
  }, [slides, renderBump]);

  useEffect(() => {
    if (!projectId || !slides.length) return;
    let cancelled = false;
    const ctrl = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const token = getToken();
        const res = await fetch(
          `${API_BASE}/api/v4/projects/${projectId}/render-slides`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              ...(token ? { Authorization: `Bearer ${token}` } : {}),
            },
            body: JSON.stringify({ slides }),
            signal: ctrl.signal,
          },
        );
        if (!res.ok) throw new Error(`render-slides ${res.status}`);
        const data = await res.json();
        if (cancelled) return;
        setRenderedHtml(Array.isArray(data?.slides) ? data.slides : []);
        setRenderFailed(false);
      } catch (e) {
        if (!cancelled) setRenderFailed(true);  // → ScaledSlide uses legacy fallback
      }
    }, 350);  // debounce so rapid edits coalesce into one render

    return () => { cancelled = true; ctrl.abort(); clearTimeout(timer); };
  }, [projectId, sig, setRenderedHtml, setRenderFailed, slides]);
}
