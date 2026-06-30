import { useEditor } from "@/stores/editorStore";
import { ScaledSlide } from "@/components/slide/ScaledSlide";
import { Plus, Copy, Trash2, Sparkles, Loader2 } from "lucide-react";
import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuItem,
  ContextMenuTrigger,
  ContextMenuSeparator,
} from "@/components/ui/context-menu";
import { useSlideRegenerate } from "@/hooks/useApi";
import { useParams } from "@tanstack/react-router";

export function Filmstrip() {
  const { slides, activeIndex, setActive, duplicate, remove, addSlide, renderedHtml, renderFailed } = useEditor();
  const params = useParams({ from: "/editor/$projectId" });
  const projectId = params.projectId;
  const regenMutation = useSlideRegenerate(projectId);

  return (
    <aside className="w-[212px] surface-crosshatch border-r border-border flex flex-col h-full relative">
      {/* Subtle top accent line */}
      <div className="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-electric/20 via-violet/10 to-transparent" />

      <div className="px-5 pt-5 pb-3 flex items-center justify-between">
        <div className="text-[12px] font-semibold uppercase tracking-wider text-ink-secondary">Slides</div>
        <div className="font-mono text-[12px] text-ink-muted tabular-nums">{slides.length}</div>
      </div>

      <div className="flex-1 overflow-y-auto px-3 pb-3 space-y-3 scrollbar-hide stagger-children">
        {slides.map((s, i) => {
          const active = i === activeIndex;
          return (
            <ContextMenu key={s.slide_id}>
              <ContextMenuTrigger>
                <button
                  onClick={() => setActive(i)}
                  className={`group relative w-full text-left rounded-lg transition-all duration-200 ${
                    active
                      ? "bg-canvas elevation-2"
                      : "hover:bg-surface/80 hover:elevation-1"
                  }`}
                  style={{
                    borderLeft: active ? "3px solid var(--electric)" : "3px solid transparent",
                    paddingLeft: 9,
                    paddingRight: 9,
                    paddingTop: 9,
                    paddingBottom: 10,
                  }}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span
                      className={`font-display text-[16px] transition-colors ${
                        active ? "text-ink" : "text-ink-muted"
                      }`}
                    >
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <span className="text-[10px] tracking-wider uppercase text-ink-muted bg-surface-deep/80 px-1.5 py-0.5 rounded-sm font-medium">
                      {s.layout.split("-")[0]}
                    </span>
                  </div>
                  <div className="relative overflow-hidden rounded-[3px]">
                    <ScaledSlide slide={s} width={170} className="shadow-card" rounded={3} projectId={projectId} html={renderedHtml[i]} fallbackOnEmpty={renderFailed} />
                    {/* Hover overlay with subtle gradient reveal */}
                    <div className="absolute inset-0 bg-gradient-to-t from-ink/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-200 pointer-events-none" />
                  </div>
                  <div className="mt-2 text-[12px] text-ink-secondary truncate font-medium">{s.headline}</div>

                  {/* Active indicator dot */}
                  {active && (
                    <div className="absolute top-3 right-3 w-2 h-2 rounded-full bg-electric animate-pulse-soft" />
                  )}
                </button>
              </ContextMenuTrigger>
              <ContextMenuContent className="glass elevation-3">
                <ContextMenuItem onClick={() => duplicate(i)}>
                  <Copy className="w-3.5 h-3.5 mr-2" /> Duplicate
                </ContextMenuItem>
                <ContextMenuItem onClick={() => regenMutation.mutate({ slideNo: i })}>
                  <Sparkles className="w-3.5 h-3.5 mr-2 text-violet" />
                  <span className="text-violet">
                    {regenMutation.isPending ? "Regenerating..." : "Regenerate with AI"}
                  </span>
                </ContextMenuItem>
                <ContextMenuSeparator />
                <ContextMenuItem
                  onClick={() => remove(i)}
                  className="text-coral focus:text-coral"
                >
                  <Trash2 className="w-3.5 h-3.5 mr-2" /> Delete
                </ContextMenuItem>
              </ContextMenuContent>
            </ContextMenu>
          );
        })}

        <button
          onClick={addSlide}
          className="w-full mt-1 border border-dashed border-border-strong rounded-lg py-4 text-[12px] text-ink-muted hover:bg-canvas hover:text-ink-secondary hover:border-electric/30 hover:shadow-electric transition-all duration-200 flex items-center justify-center gap-1.5"
        >
          <Plus className="w-3.5 h-3.5" /> Add slide
        </button>
      </div>
    </aside>
  );
}
