import { createFileRoute, useParams } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Toolbar } from "@/components/editor/Toolbar";
import { Filmstrip } from "@/components/editor/Filmstrip";
import { Canvas } from "@/components/editor/Canvas";
import { CopilotPanel } from "@/components/editor/CopilotPanel";
import { PropertiesPanel } from "@/components/editor/PropertiesPanel";
import { RendererDiagnostics } from "@/components/editor/RendererDiagnostics";
import { useEditor } from "@/stores/editorStore";
import { useProjectSlides } from "@/hooks/useApi";

export const Route = createFileRoute("/editor/$projectId")({
  head: () => ({
    meta: [
      { title: "Editor · Barise" },
      { name: "description", content: "Build, refine, and pressure-test your pitch deck with an AI copilot watching every slide." },
    ],
  }),
  component: EditorPage,
});

type RightPanel = "properties" | "copilot";

function EditorPage() {
  const { projectId } = useParams({ from: "/editor/$projectId" });
  const [rightPanel, setRightPanel] = useState<RightPanel>("properties");
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);
  const { setActive, activeIndex, slides } = useEditor();

  // Load real data from API when projectId is not "demo" or "new"
  const isReal = projectId !== "demo" && projectId !== "new";
  const { data, isLoading, refetch } = useProjectSlides(isReal ? projectId : undefined);

  // Poll for slides if generation is still in progress
  useEffect(() => {
    if (!isReal || !data) return;
    
    const state = data?.project?.generation_state;
    if (state && state !== "completed" && state !== "failed" && state !== "ready_for_editing") {
      // Still generating — poll every 3 seconds
      const timer = setInterval(() => { refetch(); }, 3000);
      return () => clearInterval(timer);
    }
  }, [isReal, data, refetch]);

  // Hydrate store from API data
  useEffect(() => {
    if (data?.slides?.length) {
      // Transform API slides to local format
      const transformed = data.slides.map((s: any, i: number) => ({
        slide_id: s.slide_id || s.id || `s${i}`,
        index: s.index ?? i,
        layout: normalizeLayout(kitToLayout(s) || s.layout),
        headline: s.headline || s.title || "",
        subheadline: s.subheadline || s.subtitle || "",
        body: s.body || s.body_text || "",
        bullets: s.bullets || [],
        stat_blocks: s.stat_blocks || [],
        notes: s.speaker_notes || "",
        quote: s.quote || undefined,
        timeline: s.timeline || undefined,
        team: s.team_members?.map((m: any) => ({
          name: m.name,
          role: m.role,
          bio: m.bio,
          initials: m.name?.split(/\s+/).map((w: string) => w[0]?.toUpperCase()).join("").slice(0, 2) || "?",
          accent: "#2D5BE3",
        })) || undefined,
        chart: s.chart || undefined,
        comparison: s.comparison || undefined,
        table: s.table || undefined,
        diagram: s.diagram || undefined,
        imageHint: s.image_prompt || undefined,
        version: s.version || 1,

        // ─── Image Intelligence ─────────────────────────────────────
        image_url: s.image_url || undefined,
        image_position: s.image_position || undefined,
        image_intent: s.image_intent || undefined,
        image_fit: s.image_fit || undefined,
        image_saliency: s.image_saliency || (s.layout_params?.image_saliency) || undefined,

        // ─── Visual Layers (from layout_params) ─────────────────────
        background_layers: s.background_layers || (s.layout_params?.background_layers) || undefined,
        background_style: s.background_style || (s.layout_params?.background_style) || undefined,
        atmospheric_element: s.atmospheric_element || s.atmosphericElement || (s.layout_params?.atmospheric_element) || undefined,
        industry_texture: s.industry_texture || s.industryTexture || (s.layout_params?.industry_texture) || undefined,
        background_motion_css: s.background_motion_css || s.backgroundMotionCss || (s.layout_params?.background_motion_css) || undefined,
        background_motion_class: s.background_motion_class || s.backgroundMotionClass || (s.layout_params?.background_motion_class) || undefined,

        // ─── Premium Visualizations ─────────────────────────────────
        svg_visualization: s.svg_visualization || s.svgVisualization || (s.layout_params?.svg_visualization) || undefined,

        // ─── Compiled HTML ───────────────────────────────────────────
        _compiled_html: s._compiled_html || undefined,
        _compiled_css: s._compiled_css || undefined,
        _compiled_js: s._compiled_js || undefined,

        // ─── Render Decision & Full Layout Params ────────────────────
        render_decision: s.render_decision || undefined,
        layout_params: s.layout_params || undefined,

        // ─── SINGLE visual contract (authoritative; consumed verbatim) ──
        render_tokens: s.render_tokens || undefined,

        // ─── Design Tokens ───────────────────────────────────────────
        _intent: s.intent || s.slide_spec?.intent || undefined,
        _accent: s.accent_color || (s.layout_params?.style_family_palette?.accent) || undefined,
        _cadi_bg_bloom: s.design_hints?.cadi_bg_bloom ?? s.cadi_bg_bloom ?? true,
        _cadi_bloom_pos: s.design_hints?.cadi_bloom_pos ?? s.cadi_bloom_pos ?? "top-right",
        _cadi_bg_grid: s.design_hints?.cadi_bg_grid ?? s.cadi_bg_grid ?? false,
        _cadi_bg_grain: s.design_hints?.cadi_bg_grain ?? s.cadi_bg_grain ?? false,
      }));
      // Replace store slides with real data
      useEditor.setState({ slides: transformed, activeIndex: 0 });
    }
  }, [data]);

  // Keyboard navigation
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      // Don't capture when typing in an input/textarea
      const tag = (e.target as HTMLElement)?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea") return;

      if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
        e.preventDefault();
        setActive(Math.max(0, activeIndex - 1));
      } else if (e.key === "ArrowDown" || e.key === "ArrowRight") {
        e.preventDefault();
        setActive(Math.min(slides.length - 1, activeIndex + 1));
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeIndex, slides.length, setActive]);

  return (
    <div className="h-screen w-screen flex flex-col bg-canvas overflow-hidden">
      <Toolbar rightPanel={rightPanel} onTogglePanel={setRightPanel} />
      <div className="flex-1 flex min-h-0">
        {leftOpen && <Filmstrip />}
        <Canvas
          leftOpen={leftOpen}
          rightOpen={rightOpen}
          onToggleLeft={() => setLeftOpen((v) => !v)}
          onToggleRight={() => setRightOpen((v) => !v)}
        />
        {rightOpen && (rightPanel === "copilot"
          ? <CopilotPanel />
          : <PropertiesPanel onAskCopilot={() => setRightPanel("copilot")} />)}
      </div>

      {/* Dev-only signal utilization overlay (toggle: Ctrl+Shift+D) */}
      <RendererDiagnostics />

      {/* Loading overlay for real projects */}
      {isReal && isLoading && (
        <div className="absolute inset-0 bg-canvas/80 backdrop-blur-sm flex items-center justify-center z-50">
          <div className="flex flex-col items-center gap-3">
            <div className="w-8 h-8 border-2 border-electric border-t-transparent rounded-full animate-spin" />
            <span className="text-[13px] text-ink-muted">Loading deck…</span>
          </div>
        </div>
      )}

      {/* Generating overlay — deck is being built by AI */}
      {isReal && !isLoading && data && data.slides?.length === 0 && (
        <div className="absolute inset-0 bg-canvas/90 backdrop-blur-sm flex items-center justify-center z-50">
          <div className="flex flex-col items-center gap-4 max-w-md text-center px-6">
            <div className="w-10 h-10 border-2 border-violet border-t-transparent rounded-full animate-spin" />
            <div className="text-[16px] font-medium text-ink">Generating your deck…</div>
            <div className="text-[13px] text-ink-secondary leading-relaxed">
              The AI is researching, outlining, and writing slides. This usually takes 30–90 seconds for premium mode.
            </div>
            <div className="text-[11px] text-ink-muted mt-2">
              State: {data?.project?.generation_state || "starting"}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/** Map backend layout strings to our local layout type */
function normalizeLayout(layout: string): string {
  const map: Record<string, string> = {
    "title": "title-only",
    "bullets": "bullet-points",
    "stat-grid": "grid-3",
    "chart": "chart-focus",
    "image-left": "image-full",
    "image-right": "image-full",
    "three-column": "two-column",
    "auto": "bullet-points",
    "process": "diagram",
  };
  return map[layout] || layout || "bullet-points";
}

/**
 * Wire the Layout Intent Engine into routing: map its already-computed,
 * content-aware kit (layout_intent.kit_id) to an existing renderer layout.
 * Only CONTENT-MATCHED kits are mapped — the slide already carries the matching
 * content (a StatHero slide has stats, a ChartBlock has a chart, etc.), so this
 * can only CORRECT a mis-routed layout (e.g. a chart slide the writer left as
 * "auto" → bullet-points) and can never mis-render. Ambiguous kits
 * (FeatureGrid/Bento/Glass/FullBleed/Editorial/SplitOverlap) are intentionally
 * NOT mapped to avoid routing text into a metrics/image component. Absent or
 * unmapped kit → fall back to the slide's own layout (current behavior).
 */
function kitToLayout(s: any): string | undefined {
  const kit = s?.layout_intent?.kit_id || s?.layout_intent?.resolved_kit || s?.kit_component;
  if (!kit) return undefined;
  const map: Record<string, string> = {
    StatHero: "stat-hero",
    FloatingStat: "stat-hero",
    ChartBlock: "chart-focus",
    TimelineBlock: "timeline",
    ComparisonBlock: "comparison",
    TeamGrid: "team",
    QuoteBlock: "quote",
    DiagramBlock: "diagram",
    DataTable: "table",
    TitleHero: "title-only",
    CinematicHero: "title-only",
    DuotoneHero: "title-only",
  };
  return map[String(kit)];
}
