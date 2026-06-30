/**
 * Canvas — the center panel showing the scaled slide preview.
 * Clean and focused: just the slide, nothing else stealing space.
 * Includes subtle atmospheric effects and smooth transitions.
 */

import { useRef, useEffect, useState, useMemo, useCallback } from "react";
import { useEditor } from "@/stores/editorStore";
import { useParams } from "@tanstack/react-router";
import { ScaledSlide } from "@/components/slide/ScaledSlide";
import { useDeckRenders } from "@/hooks/useDeckRenders";
import { PanelLeft, PanelRight } from "lucide-react";

export function Canvas({
  leftOpen = true,
  rightOpen = true,
  onToggleLeft,
  onToggleRight,
}: {
  leftOpen?: boolean;
  rightOpen?: boolean;
  onToggleLeft?: () => void;
  onToggleRight?: () => void;
} = {}) {
  const { slides, activeIndex, renderedHtml, renderFailed } = useEditor();
  const params = useParams({ from: "/editor/$projectId" });
  const projectId = params.projectId;
  // Render the whole deck ONCE (shared by canvas + filmstrip) from live data.
  useDeckRenders(projectId);
  const slide = slides[activeIndex];
  const [width, setWidth] = useState(720);
  const [direction, setDirection] = useState<"left" | "right" | null>(null);
  const prevIndex = useRef(activeIndex);
  const roRef = useRef<ResizeObserver | null>(null);

  // Track slide navigation direction for animation
  useEffect(() => {
    if (activeIndex > prevIndex.current) setDirection("right");
    else if (activeIndex < prevIndex.current) setDirection("left");
    prevIndex.current = activeIndex;
    const t = setTimeout(() => setDirection(null), 350);
    return () => clearTimeout(t);
  }, [activeIndex]);

  // Callback ref: attaches the ResizeObserver the MOMENT the stage div mounts
  // (which happens only after slides load), so the slide is always measured and
  // fills the workspace. Re-measures on panel toggle / window resize too.
  const setStageRef = useCallback((el: HTMLDivElement | null) => {
    roRef.current?.disconnect();
    roRef.current = null;
    if (!el) return;
    const measure = () => {
      const w = el.clientWidth;
      const h = el.clientHeight;
      if (!w || !h) return;
      // The slide is the hero — almost no margin, fit to 16:9, generous cap.
      const byW = w - 16;
      const byH = (h - 16) * (16 / 9);
      setWidth(Math.max(640, Math.min(byW, byH, 2400)));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    roRef.current = ro;
  }, []);

  useEffect(() => () => roRef.current?.disconnect(), []);

  // Derive a subtle accent-tinted atmosphere from the active slide
  const atmosphere = useMemo(() => {
    if (!slide) return "";
    const accent = (slide as any)._accent || "#2D5BE3";
    return `radial-gradient(ellipse at 60% 40%, ${accent}06 0%, transparent 55%)`;
  }, [slide]);

  if (!slide) {
    return (
      <main className="flex-1 flex items-center justify-center surface-studio">
        <div className="flex flex-col items-center gap-3">
          <div className="w-16 h-10 skeleton-shimmer" />
          <div className="text-white/50 text-[14px]">No slide selected</div>
        </div>
      </main>
    );
  }

  return (
    <main className="flex-1 flex flex-col min-w-0 surface-studio relative overflow-hidden">
      {/* Atmospheric color wash that subtly shifts with slide accent */}
      <div
        className="absolute inset-0 pointer-events-none transition-all duration-700 ease-out"
        style={{ backgroundImage: atmosphere }}
      />

      {/* Edge toggles — collapse the panels to push the slide near full-bleed */}
      {onToggleLeft && (
        <button
          onClick={onToggleLeft}
          title={leftOpen ? "Hide slides" : "Show slides"}
          className="absolute left-2 top-1/2 -translate-y-1/2 z-20 w-8 h-8 rounded-lg flex items-center justify-center text-white/55 hover:text-white bg-white/5 hover:bg-white/10 backdrop-blur-sm border border-white/10 transition-all"
        >
          <PanelLeft className="w-4 h-4" strokeWidth={leftOpen ? 2.25 : 1.75} />
        </button>
      )}
      {onToggleRight && (
        <button
          onClick={onToggleRight}
          title={rightOpen ? "Hide panel" : "Show panel"}
          className="absolute right-2 top-1/2 -translate-y-1/2 z-20 w-8 h-8 rounded-lg flex items-center justify-center text-white/55 hover:text-white bg-white/5 hover:bg-white/10 backdrop-blur-sm border border-white/10 transition-all"
        >
          <PanelRight className="w-4 h-4" strokeWidth={rightOpen ? 2.25 : 1.75} />
        </button>
      )}

      <div ref={setStageRef} className="relative flex-1 flex items-center justify-center px-3 py-3 min-h-0">
        <div
          key={slide.slide_id}
          className={`transition-all duration-300 ease-out ${
            direction === "right" ? "animate-slide-in-right" :
            direction === "left" ? "animate-slide-in-left" : ""
          }`}
        >
          <ScaledSlide
            slide={slide}
            width={width}
            className="shadow-slide hover-lift"
            rounded={6}
            projectId={projectId}
            html={renderedHtml[activeIndex]}
            fallbackOnEmpty={renderFailed}
            iframeId="barise-canvas-frame"
          />
        </div>
      </div>

      {/* Minimal slide counter with progress bar */}
      <div className="h-9 flex items-center justify-center gap-3 text-[11px] text-white/45 font-mono border-t border-white/10 bg-black/20 backdrop-blur-sm relative">
        {/* Thin progress indicator */}
        <div className="absolute top-0 left-0 right-0 h-[2px] bg-white/10">
          <div
            className="h-full bg-electric/60 transition-all duration-300 ease-out"
            style={{ width: `${((activeIndex + 1) / slides.length) * 100}%` }}
          />
        </div>
        <span className="tabular-nums">{String(activeIndex + 1).padStart(2, "0")}</span>
        <span className="text-white/25">/</span>
        <span className="tabular-nums">{String(slides.length).padStart(2, "0")}</span>
      </div>
    </main>
  );
}
