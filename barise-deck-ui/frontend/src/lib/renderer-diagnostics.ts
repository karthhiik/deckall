/**
 * Renderer Diagnostics — Development-only signal tracing system.
 *
 * For every slide, measures:
 *   - Produced signals (backend intelligence fields present in the data)
 *   - Consumed signals (read by the renderer into intermediate state)
 *   - Rendered signals (actually affecting pixels via DOM/CSS)
 *
 * Generates per-slide and per-subsystem utilization percentages.
 * This is the measurement layer for renderer parity.
 */

// ─── Types ───────────────────────────────────────────────────────

export type SignalStatus = "produced" | "read" | "consumed" | "rendered" | "missing";

export interface SignalTrace {
  name: string;
  subsystem: Subsystem;
  status: SignalStatus;
  producedValue?: any;
  note?: string;
}

export type Subsystem =
  | "background"
  | "layout"
  | "typography"
  | "charts"
  | "animation"
  | "images"
  | "visual_intelligence"
  | "constraint_system"
  | "content";

export interface SubsystemScore {
  subsystem: Subsystem;
  produced: number;
  read: number;
  consumed: number;
  rendered: number;
  utilization: number; // rendered / produced as percentage
}

export interface SlideDiagnostics {
  slideIndex: number;
  slideId: string;
  compiledHtmlAvailable: boolean;
  totalProduced: number;
  totalRead: number;
  totalConsumed: number;
  totalRendered: number;
  overallUtilization: number;
  subsystems: SubsystemScore[];
  signals: SignalTrace[];
}

// ─── Signal Definitions ──────────────────────────────────────────

interface SignalDefinition {
  name: string;
  subsystem: Subsystem;
  /** Path to check on the slide data object. Dot notation. */
  path: string;
  /** What constitutes "rendered" — does the current renderer consume this? */
  renderedWhen: (slide: any, lp: any) => boolean;
  /** What constitutes "read" — is it accessed at all? */
  readWhen?: (slide: any, lp: any) => boolean;
}

const SIGNAL_REGISTRY: SignalDefinition[] = [
  // ─── Background ────────────────────────────────────────────────
  { name: "background_layers", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => Array.isArray(lp?.background_layers) && lp.background_layers.length > 0 },
  { name: "background_gradient", subsystem: "background", path: "background_gradient",
    renderedWhen: (s) => !!s.background_gradient },
  { name: "background_layers.linear-gradient", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "linear-gradient"),
    readWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "linear-gradient") },
  { name: "background_layers.linear-gradient.opacity", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "linear-gradient" && l.opacity != null && l.opacity < 1) },
  { name: "background_layers.radial-mesh", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "radial-mesh" || l.type === "radial-gradient") },
  { name: "background_layers.grid_type", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => ["grid","cyber-grid","hairline-grid","soft-grid","axis-grid"].includes(l.type)) },
  { name: "background_layers.noise", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "noise" || l.type === "paper-grain") },
  { name: "background_layers.edge-vignette", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "edge-vignette") },
  { name: "background_layers.linear-sheen", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "linear-sheen") },
  { name: "background_layers.scrim", subsystem: "background", path: "layout_params.background_layers",
    renderedWhen: (_, lp) => (lp?.background_layers || []).some((l: any) => l.type === "scrim") },
  { name: "background_pattern", subsystem: "background", path: "_background_pattern",
    renderedWhen: (s) => !!s._background_pattern },
  { name: "industry_texture", subsystem: "background", path: "layout_params.industry_texture",
    renderedWhen: (_, lp) => !!(lp?.industry_texture?.css_pattern) },
  { name: "background_motion_css", subsystem: "background", path: "layout_params.background_motion_css",
    renderedWhen: (_, lp) => !!lp?.background_motion_css },
  { name: "background_motion_class", subsystem: "background", path: "layout_params.background_motion_class",
    renderedWhen: (_, lp) => !!lp?.background_motion_class },
  { name: "cadi_bg_bloom", subsystem: "background", path: "_cadi_bg_bloom",
    renderedWhen: (s) => !!s._cadi_bg_bloom },
  { name: "cadi_accent_rule", subsystem: "background", path: "_cadi_accent_rule",
    renderedWhen: (s) => !!s._cadi_accent_rule },
  { name: "atmospheric_element", subsystem: "background", path: "layout_params.atmospheric_element",
    renderedWhen: (_, lp) => !!lp?.atmospheric_element?.svg },
  { name: "atmospheric_element.placement", subsystem: "background", path: "layout_params.atmospheric_element.placement",
    renderedWhen: (_, lp) => !!lp?.atmospheric_element?.placement },

  // ─── Layout ────────────────────────────────────────────────────
  { name: "headline_max_width_pct", subsystem: "layout", path: "layout_params.headline_max_width_pct",
    renderedWhen: (_, lp) => !!(lp?.headline_max_width_pct) }, // Now consumed via headlineMaxWidth
  { name: "golden_composition", subsystem: "layout", path: "layout_params.golden_composition",
    renderedWhen: (_, lp) => !!(lp?.golden_composition?.content_max_width_pct) }, // Fallback for headlineMaxWidth
  { name: "density_level", subsystem: "layout", path: "_density_level",
    renderedWhen: () => false }, // Not yet consumed
  { name: "headline_alignment", subsystem: "layout", path: "_headline_alignment",
    renderedWhen: (s) => !!s._headline_alignment },
  { name: "constraint_frames", subsystem: "layout", path: "constraint_frames",
    renderedWhen: () => false }, // Not yet consumed
  { name: "preferred_kits", subsystem: "layout", path: "layout_params.preferred_kits",
    renderedWhen: (_, lp) => Array.isArray(lp?.preferred_kits) && lp.preferred_kits.length > 0 },

  // ─── Typography ────────────────────────────────────────────────
  { name: "cadi_headline_weight", subsystem: "typography", path: "_cadi_headline_weight",
    renderedWhen: (s) => !!(s as any)._cadi_headline_weight }, // Now consumed via headlineWeight prop
  { name: "cadi_headline_size", subsystem: "typography", path: "_cadi_headline_size",
    renderedWhen: () => false }, // Not yet consumed
  { name: "narrative_tension.type_scale_boost", subsystem: "typography", path: "layout_params.narrative_tension.type_scale_boost",
    renderedWhen: (_, lp) => !!(lp?.narrative_tension?.type_scale_boost && lp.narrative_tension.type_scale_boost !== 1.0) }, // Now applied to font-size calc
  { name: "narrative_tension.spacing_multiplier", subsystem: "typography", path: "layout_params.narrative_tension.spacing_multiplier",
    renderedWhen: () => false }, // CSS var set but not yet applied to padding

  // ─── Charts ────────────────────────────────────────────────────
  { name: "chart.data", subsystem: "charts", path: "chart",
    renderedWhen: (s) => !!s.chart },
  { name: "chart.type", subsystem: "charts", path: "chart.type",
    renderedWhen: (s) => !!s.chart?.type },
  { name: "chart_palette_optimized", subsystem: "charts", path: "layout_params.chart_palette_optimized",
    renderedWhen: (_, lp) => Array.isArray(lp?.chart_palette_optimized) && lp.chart_palette_optimized.length > 0 }, // Now consumed by ChartRenderer
  { name: "data_visualization_spec", subsystem: "charts", path: "layout_params.data_visualization_spec",
    renderedWhen: () => false }, // Not yet consumed
  { name: "svgVisualization", subsystem: "charts", path: "layout_params.svgVisualization",
    renderedWhen: (s, lp) => !!(lp?.svgVisualization || lp?.svg_visualization || (s as any).svgVisualization) }, // Now rendered in KitDiagram

  // ─── Animation ─────────────────────────────────────────────────
  { name: "cadi_stagger_ms", subsystem: "animation", path: "_cadi_stagger_ms",
    renderedWhen: (s) => !!(s as any)._cadi_stagger_ms }, // Now consumed via staggerMs prop
  { name: "narrative_tension.animation_speed", subsystem: "animation", path: "layout_params.narrative_tension.animation_speed",
    renderedWhen: () => false }, // Not consumed
  { name: "narrative_tension.suggested_entry", subsystem: "animation", path: "layout_params.narrative_tension.suggested_entry",
    renderedWhen: () => false }, // Not consumed

  // ─── Images ────────────────────────────────────────────────────
  { name: "image_url", subsystem: "images", path: "image_url",
    renderedWhen: (s) => !!s.image_url }, // Now rendered in background, split, and full-bleed kits
  { name: "image_position", subsystem: "images", path: "image_position",
    renderedWhen: (s) => !!s.image_position }, // All positions now have dedicated kits
  { name: "image_position.foreground", subsystem: "images", path: "image_position",
    renderedWhen: (s) => s.image_position === "foreground" || s.image_position === "left" || s.image_position === "right" || s.image_position === "inline" }, // SplitContent kit handles these
  { name: "image_focal_position", subsystem: "images", path: "layout_params.image_focal_position",
    renderedWhen: (_, lp) => !!lp?.image_focal_position },
  { name: "saliency_text_side", subsystem: "images", path: "layout_params.saliency_text_side",
    renderedWhen: (_, lp) => !!lp?.saliency_text_side }, // Now consumed by KitSplitContent for image side detection

  // ─── Visual Intelligence ───────────────────────────────────────
  { name: "cognitive_load", subsystem: "visual_intelligence", path: "layout_params.cognitive_load",
    renderedWhen: () => false }, // Not consumed
  { name: "narrative_tension", subsystem: "visual_intelligence", path: "layout_params.narrative_tension",
    renderedWhen: () => false }, // Vars set but unused
  { name: "text_scrim", subsystem: "visual_intelligence", path: "layout_params.text_scrim",
    renderedWhen: () => false }, // Pixel QA repair not consumed
  { name: "image_treatment", subsystem: "visual_intelligence", path: "layout_params.image_treatment",
    renderedWhen: () => false }, // Pixel QA repair not consumed
  { name: "contrast_repair", subsystem: "visual_intelligence", path: "layout_params.contrast_repair",
    renderedWhen: () => false }, // Not consumed

  // ─── Constraint System ─────────────────────────────────────────
  { name: "constraint_layout", subsystem: "constraint_system", path: "constraint_frames",
    renderedWhen: () => false }, // Frames not yet used for absolute positioning of kit children
  { name: "css_variables", subsystem: "constraint_system", path: "css_variables",
    renderedWhen: (s) => !!(s.css_variables && Object.keys(s.css_variables).length > 0) }, // Now injected as inline styles

  // ─── Content ───────────────────────────────────────────────────
  { name: "comparison", subsystem: "content", path: "comparison",
    renderedWhen: (s) => !!s.comparison }, // Now handles both legacy and backend formats
  { name: "comparison.columns_format", subsystem: "content", path: "comparison.columns",
    renderedWhen: (s) => !!(s.comparison as any)?.columns }, // Multi-column format now supported
  { name: "timeline", subsystem: "content", path: "timeline",
    renderedWhen: (s) => !!(s.timeline) }, // Now handles both formats via TimelineRenderer
  { name: "timeline.events_format", subsystem: "content", path: "timeline.events",
    renderedWhen: (s) => !!(s.timeline as any)?.events }, // Events format now supported
  { name: "diagram", subsystem: "content", path: "diagram",
    renderedWhen: (s) => !!(s as any).diagram }, // Now rendered by KitDiagram
  { name: "stat_blocks.trend", subsystem: "content", path: "stat_blocks",
    renderedWhen: (s) => (s.stat_blocks || []).some((st: any) => st.trend) }, // Now rendered in KitStatHero
  { name: "stat_blocks.emphasis", subsystem: "content", path: "stat_blocks",
    renderedWhen: (s) => (s.stat_blocks || []).some((st: any) => st.emphasis === "giant") }, // Now rendered in KitStatHero
  { name: "team.photo_url", subsystem: "content", path: "team",
    renderedWhen: () => false }, // Photos not rendered
  { name: "icons", subsystem: "content", path: "layout_params.icon_map",
    renderedWhen: (_, lp) => Array.isArray(lp?.icon_map) && lp.icon_map.length > 0 }, // Rendered as dots, not real icons
];

// ─── Measurement Engine ──────────────────────────────────────────

function getNestedValue(obj: any, path: string): any {
  if (!obj || !path) return undefined;
  const parts = path.split(".");
  let current = obj;
  for (const part of parts) {
    if (current == null) return undefined;
    current = current[part];
  }
  return current;
}

function isPresent(value: any): boolean {
  if (value === undefined || value === null || value === "") return false;
  if (Array.isArray(value)) return value.length > 0;
  if (typeof value === "object") return Object.keys(value).length > 0;
  return true;
}

export function measureSlide(slide: any): SlideDiagnostics {
  const lp = slide?.layout_params || {};
  const signals: SignalTrace[] = [];

  for (const def of SIGNAL_REGISTRY) {
    const value = getNestedValue(slide, def.path);
    const produced = isPresent(value);

    if (!produced) {
      // Signal not present in this slide's data — skip
      continue;
    }

    const read = def.readWhen ? def.readWhen(slide, lp) : produced;
    const rendered = def.renderedWhen(slide, lp);

    let status: SignalStatus;
    if (rendered) status = "rendered";
    else if (read) status = "read";
    else if (produced) status = "produced";
    else status = "missing";

    signals.push({
      name: def.name,
      subsystem: def.subsystem,
      status,
      producedValue: typeof value === "object" ? "[object]" : value,
    });
  }

  // Calculate subsystem scores
  const subsystems: Subsystem[] = [
    "background", "layout", "typography", "charts",
    "animation", "images", "visual_intelligence", "constraint_system", "content",
  ];

  const subsystemScores: SubsystemScore[] = subsystems.map((sub) => {
    const subSignals = signals.filter((s) => s.subsystem === sub);
    const produced = subSignals.length;
    const read = subSignals.filter((s) => s.status === "read" || s.status === "consumed" || s.status === "rendered").length;
    const consumed = subSignals.filter((s) => s.status === "consumed" || s.status === "rendered").length;
    const rendered = subSignals.filter((s) => s.status === "rendered").length;
    return {
      subsystem: sub,
      produced,
      read,
      consumed,
      rendered,
      utilization: produced > 0 ? Math.round((rendered / produced) * 100) : 100,
    };
  }).filter((s) => s.produced > 0);

  const totalProduced = signals.length;
  const totalRead = signals.filter((s) => ["read", "consumed", "rendered"].includes(s.status)).length;
  const totalConsumed = signals.filter((s) => ["consumed", "rendered"].includes(s.status)).length;
  const totalRendered = signals.filter((s) => s.status === "rendered").length;

  return {
    slideIndex: slide?.index ?? 0,
    slideId: slide?.slide_id || "unknown",
    compiledHtmlAvailable: !!(slide?._compiled_html),
    totalProduced,
    totalRead,
    totalConsumed,
    totalRendered,
    overallUtilization: totalProduced > 0 ? Math.round((totalRendered / totalProduced) * 100) : 100,
    subsystems: subsystemScores,
    signals,
  };
}

export function measureDeck(slides: any[]): {
  perSlide: SlideDiagnostics[];
  deckUtilization: number;
  subsystemAverages: SubsystemScore[];
  compiledCoverage: number;
} {
  const perSlide = slides.map(measureSlide);
  const totalProduced = perSlide.reduce((sum, s) => sum + s.totalProduced, 0);
  const totalRendered = perSlide.reduce((sum, s) => sum + s.totalRendered, 0);
  const deckUtilization = totalProduced > 0 ? Math.round((totalRendered / totalProduced) * 100) : 100;

  const compiledCount = perSlide.filter((s) => s.compiledHtmlAvailable).length;
  const compiledCoverage = slides.length > 0 ? Math.round((compiledCount / slides.length) * 100) : 0;

  // Aggregate subsystem averages across all slides
  const allSubsystems: Subsystem[] = [
    "background", "layout", "typography", "charts",
    "animation", "images", "visual_intelligence", "constraint_system", "content",
  ];
  const subsystemAverages: SubsystemScore[] = allSubsystems.map((sub) => {
    const scores = perSlide.flatMap((s) => s.subsystems.filter((ss) => ss.subsystem === sub));
    if (scores.length === 0) return { subsystem: sub, produced: 0, read: 0, consumed: 0, rendered: 0, utilization: 100 };
    return {
      subsystem: sub,
      produced: scores.reduce((s, x) => s + x.produced, 0),
      read: scores.reduce((s, x) => s + x.read, 0),
      consumed: scores.reduce((s, x) => s + x.consumed, 0),
      rendered: scores.reduce((s, x) => s + x.rendered, 0),
      utilization: Math.round(scores.reduce((s, x) => s + x.utilization, 0) / scores.length),
    };
  }).filter((s) => s.produced > 0);

  return { perSlide, deckUtilization, subsystemAverages, compiledCoverage };
}
