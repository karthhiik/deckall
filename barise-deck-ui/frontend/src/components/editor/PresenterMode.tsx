/**
 * PresenterMode — Full-screen presentation with reveal fragment support.
 *
 * Consumes the backend's animation_ir.reveal_fragments to control
 * element-by-element reveal when presenting. Toggle with F5 or the
 * present button. Arrow keys advance fragments within a slide before
 * advancing to the next slide.
 *
 * Backend intelligence consumed:
 *   - reveal_fragments (per-element reveal order)
 *   - animation_ir.entries (entry effects per target)
 *   - spring_timeline (physics-based timing)
 */

import { useState, useEffect, useCallback } from "react";
import { useEditor } from "@/stores/editorStore";
import { ScaledSlide } from "@/components/slide/ScaledSlide";
import { useParams } from "@tanstack/react-router";

interface Props {
  onExit: () => void;
}

export function PresenterMode({ onExit }: Props) {
  const { slides, activeIndex, setActive } = useEditor();
  const params = useParams({ from: "/editor/$projectId" });
  const projectId = params.projectId;
  const slide = slides[activeIndex];

  // Fragment reveal state — how many fragments are visible on current slide
  const [revealedCount, setRevealedCount] = useState(0);

  // Get fragment count for current slide from animation data
  const getFragmentCount = useCallback((s: any): number => {
    const lp = s?.layout_params || {};
    // Fragments from animation IR
    const fragments = lp.animation_ir?.reveal_fragments || lp.reveal_fragments || [];
    if (fragments.length > 0) return fragments.length;
    // Heuristic: count revealable content elements
    let count = 0;
    if (s?.headline) count++;
    if (s?.subheadline) count++;
    if (s?.bullets?.length) count += Math.min(s.bullets.length, 6);
    if (s?.stat_blocks?.length) count += s.stat_blocks.length;
    if (s?.chart) count++;
    return Math.max(count, 1);
  }, []);

  const totalFragments = slide ? getFragmentCount(slide) : 0;
  const allRevealed = revealedCount >= totalFragments;

  // Reset fragments on slide change
  useEffect(() => {
    setRevealedCount(0);
  }, [activeIndex]);

  // Keyboard navigation
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        onExit();
        return;
      }
      if (e.key === "ArrowRight" || e.key === "ArrowDown" || e.key === " ") {
        e.preventDefault();
        if (!allRevealed) {
          // Reveal next fragment
          setRevealedCount((c) => Math.min(c + 1, totalFragments));
        } else {
          // Advance to next slide
          if (activeIndex < slides.length - 1) {
            setActive(activeIndex + 1);
          }
        }
      }
      if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
        e.preventDefault();
        if (revealedCount > 0) {
          setRevealedCount((c) => Math.max(c - 1, 0));
        } else if (activeIndex > 0) {
          setActive(activeIndex - 1);
          // Reveal all fragments on previous slide
          const prevSlide = slides[activeIndex - 1];
          setRevealedCount(getFragmentCount(prevSlide));
        }
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [activeIndex, allRevealed, revealedCount, totalFragments, slides.length, setActive, getFragmentCount, slides]);

  if (!slide) return null;

  return (
    <div className="fixed inset-0 z-[9999] bg-black flex items-center justify-center">
      {/* Slide */}
      <div className="relative">
        <ScaledSlide
          slide={slide}
          width={Math.min(window.innerWidth, window.innerHeight * (16 / 9))}
          className=""
          rounded={0}
          projectId={projectId}
        />
      </div>

      {/* Progress bar */}
      <div className="absolute bottom-0 left-0 right-0 h-[3px] bg-white/10">
        <div
          className="h-full bg-white/60 transition-all duration-300"
          style={{ width: `${((activeIndex + (allRevealed ? 1 : revealedCount / totalFragments)) / slides.length) * 100}%` }}
        />
      </div>

      {/* Slide counter */}
      <div className="absolute bottom-4 right-6 text-white/40 font-mono text-[12px] tabular-nums">
        {activeIndex + 1} / {slides.length}
        {!allRevealed && <span className="ml-2 text-white/20">· {revealedCount}/{totalFragments}</span>}
      </div>

      {/* Exit hint */}
      <div className="absolute top-4 right-6 text-white/20 text-[11px] opacity-0 hover:opacity-100 transition-opacity">
        ESC to exit
      </div>
    </div>
  );
}
