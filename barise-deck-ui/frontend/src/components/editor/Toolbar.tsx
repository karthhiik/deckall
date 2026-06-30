import { Link, useParams } from "@tanstack/react-router";
import { ArrowLeft, Undo2, Redo2, ChevronDown, Share2, Loader2, PanelRight, Sparkles } from "lucide-react";
import { useEditor } from "@/stores/editorStore";
import { useState, useEffect } from "react";
import { useExport, useSlideUndo, useSlideRedo, useProjectSlides } from "@/hooks/useApi";

interface ToolbarProps {
  rightPanel?: "properties" | "copilot";
  onTogglePanel?: (panel: "properties" | "copilot") => void;
}

export function Toolbar({ rightPanel = "properties", onTogglePanel }: ToolbarProps) {
  const { slides, activeIndex } = useEditor();
  const params = useParams({ from: "/editor/$projectId" });
  const projectId = params.projectId;
  const isReal = projectId !== "demo" && projectId !== "new";
  const { data } = useProjectSlides(isReal ? projectId : undefined);
  // Real deck title from the backend project (falls back to company name).
  const projectTitle: string =
    data?.project?.title || data?.project?.company_name || "";
  const [title, setTitle] = useState("");
  const [edited, setEdited] = useState(false);
  // Sync the real title in once it loads, unless the user has started editing.
  useEffect(() => {
    if (!edited && projectTitle) setTitle(projectTitle);
  }, [projectTitle, edited]);

  const [exportOpen, setExportOpen] = useState(false);
  const exportMutation = useExport(projectId);
  const undoMutation = useSlideUndo(projectId);
  const redoMutation = useSlideRedo(projectId);

  return (
    <header className="h-[52px] glass border-b border-border/60 flex items-center px-4 gap-3 shrink-0 relative z-10">
      {/* Subtle bottom glow line */}
      <div className="absolute bottom-0 left-0 right-0 h-[1px] bg-gradient-to-r from-transparent via-electric/10 to-transparent" />

      <Link
        to="/"
        className="text-ink-muted hover:text-ink p-1.5 rounded-md hover:bg-surface-deep transition"
        aria-label="Go home"
      >
        <ArrowLeft className="w-4 h-4" />
      </Link>
      <div className="w-px h-5 bg-border" />
      <input
        value={title}
        onChange={(e) => { setEdited(true); setTitle(e.target.value); }}
        placeholder="Untitled deck"
        title={title}
        className="bg-transparent text-[14px] font-medium text-ink outline-none border-b border-transparent hover:border-border focus:border-ink px-1 -mx-1 py-0.5 transition max-w-[340px] truncate"
        aria-label="Deck title"
      />
      <span className="text-[11px] text-ink-muted bg-surface-deep/80 px-2 py-1 rounded-full font-mono tabular-nums">
        {slides.length} slides
      </span>

      <div className="ml-auto flex items-center gap-2">
        <button
          onClick={() => undoMutation.mutate(activeIndex)}
          disabled={undoMutation.isPending}
          className="p-1.5 rounded-md text-ink-muted hover:text-ink hover:bg-surface-deep disabled:opacity-30 transition"
          title="Undo (Ctrl+Z)"
          aria-label="Undo"
        >
          <Undo2 className="w-4 h-4" />
        </button>
        <button
          onClick={() => redoMutation.mutate(activeIndex)}
          disabled={redoMutation.isPending}
          className="p-1.5 rounded-md text-ink-muted hover:text-ink hover:bg-surface-deep disabled:opacity-30 transition"
          title="Redo (Ctrl+Shift+Z)"
          aria-label="Redo"
        >
          <Redo2 className="w-4 h-4" />
        </button>

        <div className="w-px h-5 bg-border mx-1" />

        {/* Right panel toggle */}
        <div className="flex items-center bg-surface-deep/70 rounded-lg p-0.5 border border-border/50">
          <button
            onClick={() => onTogglePanel?.("properties")}
            className={`text-[11px] px-2.5 py-1.5 rounded-md transition-all duration-200 ${
              rightPanel === "properties"
                ? "bg-canvas text-ink shadow-sm elevation-1"
                : "text-ink-muted hover:text-ink"
            }`}
            aria-label="Properties panel"
            aria-pressed={rightPanel === "properties"}
          >
            <PanelRight className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => onTogglePanel?.("copilot")}
            className={`text-[11px] px-2.5 py-1.5 rounded-md transition-all duration-200 ${
              rightPanel === "copilot"
                ? "bg-violet-soft text-violet shadow-sm shadow-violet"
                : "text-ink-muted hover:text-violet"
            }`}
            aria-label="Copilot panel"
            aria-pressed={rightPanel === "copilot"}
          >
            <Sparkles className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="w-px h-5 bg-border mx-1" />

        <Link
          to="/analytics/$deckId"
          params={{ deckId: projectId }}
          className="text-[13px] text-ink-secondary hover:text-ink px-3 py-1.5 rounded-md hover:bg-surface-deep transition"
        >
          Analytics
        </Link>
        <button className="flex items-center gap-1.5 text-[13px] text-electric border border-electric/30 hover:bg-electric-soft hover:border-electric/50 px-3 py-1.5 rounded-md transition hover-glow">
          <Share2 className="w-3.5 h-3.5" /> Share
        </button>
        <div className="relative">
          <button
            onClick={() => setExportOpen((o) => !o)}
            className="flex items-center gap-1.5 text-[13px] bg-ink text-canvas px-3 py-1.5 rounded-md hover:bg-ink/90 transition"
          >
            Export <ChevronDown className="w-3 h-3" />
          </button>
          {exportOpen && (
            <div
              onMouseLeave={() => setExportOpen(false)}
              className="absolute right-0 top-full mt-1 glass border border-border/60 rounded-lg elevation-4 py-1 w-40 z-50 animate-scale-pop"
            >
              <button
                onClick={() => { exportMutation.mutate("pptx"); setExportOpen(false); }}
                disabled={exportMutation.isPending}
                className="w-full text-left px-3 py-1.5 text-[13px] text-ink hover:bg-surface-deep rounded-md flex items-center gap-2 transition"
              >
                {exportMutation.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : null}
                Export as PPTX
              </button>
              <button
                onClick={() => { exportMutation.mutate("pdf"); setExportOpen(false); }}
                disabled={exportMutation.isPending}
                className="w-full text-left px-3 py-1.5 text-[13px] text-ink hover:bg-surface-deep rounded-md flex items-center gap-2 transition"
              >
                {exportMutation.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : null}
                Export as PDF
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
