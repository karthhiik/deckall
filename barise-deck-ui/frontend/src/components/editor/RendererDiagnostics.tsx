/**
 * RendererDiagnostics — Dev-only overlay showing signal utilization.
 *
 * Measures the gap between backend intelligence and rendered pixels.
 * Toggle with Ctrl+Shift+D in development mode.
 */

import { useState, useEffect, useMemo } from "react";
import { useEditor } from "@/stores/editorStore";
import { measureDeck, type SlideDiagnostics, type SubsystemScore } from "@/lib/renderer-diagnostics";

export function RendererDiagnostics() {
  const [visible, setVisible] = useState(false);
  const { slides, activeIndex } = useEditor();

  // Toggle with Ctrl+Shift+D
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.ctrlKey && e.shiftKey && e.key === "D") {
        e.preventDefault();
        setVisible((v) => !v);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const deckMetrics = useMemo(() => measureDeck(slides), [slides]);
  const activeSlide = deckMetrics.perSlide[activeIndex];

  if (!visible) return null;

  return (
    <div className="fixed bottom-0 left-0 right-0 z-[9999] bg-[#0a0a0f]/95 backdrop-blur-sm border-t border-white/10 text-white font-mono text-[11px] max-h-[45vh] overflow-y-auto">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-white/10 sticky top-0 bg-[#0a0a0f]/95">
        <div className="flex items-center gap-4">
          <span className="text-[13px] font-bold text-cyan-400">⚡ Renderer Diagnostics</span>
          <UtilBar label="Deck Utilization" value={deckMetrics.deckUtilization} />
          <UtilBar label="Compiled Coverage" value={deckMetrics.compiledCoverage} />
          <span className="text-white/40">
            {deckMetrics.perSlide.reduce((s, p) => s + p.totalRendered, 0)}/{deckMetrics.perSlide.reduce((s, p) => s + p.totalProduced, 0)} signals reaching pixels
          </span>
        </div>
        <button onClick={() => setVisible(false)} className="text-white/50 hover:text-white px-2">✕</button>
      </div>

      <div className="flex">
        {/* Left: Subsystem scores */}
        <div className="w-[320px] border-r border-white/10 p-3">
          <div className="text-[10px] text-white/40 uppercase tracking-wider mb-2">Subsystem Utilization (Deck Average)</div>
          {deckMetrics.subsystemAverages.map((sub) => (
            <SubsystemRow key={sub.subsystem} score={sub} />
          ))}
        </div>

        {/* Right: Active slide detail */}
        <div className="flex-1 p-3">
          {activeSlide && (
            <>
              <div className="flex items-center gap-3 mb-2">
                <span className="text-white/40">Slide {activeSlide.slideIndex + 1}</span>
                <UtilBar label="Slide Utilization" value={activeSlide.overallUtilization} />
                <span className={activeSlide.compiledHtmlAvailable ? "text-green-400" : "text-amber-400"}>
                  {activeSlide.compiledHtmlAvailable ? "● Compiled HTML Active" : "○ Fallback Renderer"}
                </span>
              </div>

              {/* Signal table */}
              <div className="grid grid-cols-[1fr_100px_80px] gap-x-3 gap-y-0.5">
                <div className="text-white/30 text-[9px] uppercase">Signal</div>
                <div className="text-white/30 text-[9px] uppercase">Subsystem</div>
                <div className="text-white/30 text-[9px] uppercase">Status</div>
                {activeSlide.signals.map((sig, i) => (
                  <SignalRow key={i} signal={sig} />
                ))}
              </div>

              {activeSlide.signals.length === 0 && (
                <div className="text-white/30 mt-4">No intelligence signals detected on this slide (mock data?)</div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function UtilBar({ label, value }: { label: string; value: number }) {
  const color = value >= 80 ? "bg-green-500" : value >= 50 ? "bg-amber-500" : "bg-red-500";
  return (
    <div className="flex items-center gap-2">
      <span className="text-white/50">{label}:</span>
      <div className="w-16 h-1.5 bg-white/10 rounded-full overflow-hidden">
        <div className={`h-full ${color} rounded-full transition-all`} style={{ width: `${value}%` }} />
      </div>
      <span className={value >= 80 ? "text-green-400" : value >= 50 ? "text-amber-400" : "text-red-400"}>
        {value}%
      </span>
    </div>
  );
}

function SubsystemRow({ score }: { score: SubsystemScore }) {
  const color = score.utilization >= 80 ? "text-green-400" : score.utilization >= 50 ? "text-amber-400" : "text-red-400";
  return (
    <div className="flex items-center justify-between py-0.5">
      <span className="text-white/70">{score.subsystem}</span>
      <div className="flex items-center gap-2">
        <span className="text-white/30">{score.rendered}/{score.produced}</span>
        <span className={`${color} w-8 text-right`}>{score.utilization}%</span>
      </div>
    </div>
  );
}

function SignalRow({ signal }: { signal: { name: string; subsystem: string; status: string } }) {
  const statusColors: Record<string, string> = {
    rendered: "text-green-400",
    consumed: "text-blue-400",
    read: "text-amber-400",
    produced: "text-red-400",
    missing: "text-white/20",
  };
  const statusIcons: Record<string, string> = {
    rendered: "●",
    consumed: "◉",
    read: "○",
    produced: "✕",
    missing: "—",
  };
  return (
    <>
      <span className="text-white/80 truncate">{signal.name}</span>
      <span className="text-white/40">{signal.subsystem}</span>
      <span className={statusColors[signal.status] || "text-white/30"}>
        {statusIcons[signal.status] || "?"} {signal.status}
      </span>
    </>
  );
}
