/**
 * Design Token System — Frontend consumption layer.
 *
 * Mirrors the backend's `ResolvedDesignTokens` shape produced by
 * `design_resolver.py` and `design_system.py`. These tokens flow from
 * the backend project response into CSS custom properties that the
 * SlideRenderer and all kit components consume.
 *
 * Token categories:
 *   - Palette: 15 semantic color roles + chart array
 *   - Fonts: heading, body, display, mono
 *   - Scale: type sizes (display → caption) in px
 *   - Spacing: slide margin, gap, section gap in px
 *   - Weights: heading/body font weights
 *   - Shape: radii, shadows, glass effects
 *   - Animation: entry/stagger/easing/archetypes
 *   - Grid: columns, gutters, baseline, safe area
 */

// ─── Token Interfaces ────────────────────────────────────────────

export interface TokenPalette {
  primary: string;
  secondary: string;
  accent: string;
  background: string;
  surface: string;
  surface_alt: string;
  text_primary: string;
  text_secondary: string;
  text_muted: string;
  border: string;
  gradient_start: string;
  gradient_end: string;
  success: string;
  warning: string;
  danger: string;
  chart: string[];
}

export interface TokenFonts {
  heading: string;
  body: string;
  display: string;
  mono: string;
}

export interface TokenScale {
  display: number;
  h1: number;
  h2: number;
  h3: number;
  body: number;
  caption: number;
}

export interface TokenSpacing {
  slide_margin_in: number;
  gap_in: number;
  section_gap_in: number;
}

export interface TokenWeights {
  heading: number;
  body: number;
}

export interface TokenShape {
  radius_sm: string;
  radius_md: string;
  radius_lg: string;
  radius_xl: string;
  shadow_sm: string;
  shadow_md: string;
  shadow_lg: string;
  shadow_glow: string;
  border_width: string;
  border_subtle: string;
  glass_blur: string;
}

export interface TokenAnimation {
  entry_duration_ms: number;
  stagger_ms: number;
  hover_scale: number;
  hover_duration_ms: number;
  easing: string;
  page_transition_ms: number;
  micro_duration_ms: number;
  ARCHETYPES: Record<string, {
    duration_ms: number;
    easing: string;
    stagger_ms: number;
    description: string;
  }>;
}

export interface TokenGrid {
  columns: number;
  gutter_px: number;
  baseline_px: number;
  max_content_width: string;
  slide_margin_px: number;
  safe_area_inset: number;
}

export interface DesignTokens {
  palette: TokenPalette;
  fonts: TokenFonts;
  scale: TokenScale;
  spacing: TokenSpacing;
  weights: TokenWeights;
  shape: TokenShape;
  animation: TokenAnimation;
  grid: TokenGrid;
  density: "compact" | "comfortable" | "spacious";
  line_height: number;
  letter_spacing_em: number;
  provided_by: string;
  visual_direction: string;
}

// ─── Defaults (mirrors backend's "comfortable" density, minimal_dark direction) ───

export const DEFAULT_TOKENS: DesignTokens = {
  palette: {
    primary: "#3b82f6",
    secondary: "#1e40af",
    accent: "#38bdf8",
    background: "#0f172a",
    surface: "#1e293b",
    surface_alt: "#334155",
    text_primary: "#f8fafc",
    text_secondary: "#e2e8f0",
    text_muted: "#94a3b8",
    border: "#334155",
    gradient_start: "#3b82f6",
    gradient_end: "#a78bfa",
    success: "#10b981",
    warning: "#f59e0b",
    danger: "#ef4444",
    chart: ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4", "#f97316"],
  },
  fonts: {
    heading: "Inter",
    body: "Inter",
    display: "Inter",
    mono: "ui-monospace, SFMono-Regular, Menlo, monospace",
  },
  scale: { display: 90.67, h1: 68, h2: 50.67, h3: 37.33, body: 24, caption: 17.33 },
  spacing: { slide_margin_in: 0.55, gap_in: 0.22, section_gap_in: 0.50 },
  weights: { heading: 700, body: 400 },
  shape: {
    radius_sm: "4px",
    radius_md: "8px",
    radius_lg: "12px",
    radius_xl: "20px",
    shadow_sm: "0 1px 2px rgba(0,0,0,0.06)",
    shadow_md: "0 4px 12px rgba(0,0,0,0.08)",
    shadow_lg: "0 12px 40px rgba(0,0,0,0.12)",
    shadow_glow: "0 0 40px rgba(0,0,0,0.15)",
    border_width: "1px",
    border_subtle: "rgba(255,255,255,0.06)",
    glass_blur: "blur(20px) saturate(180%)",
  },
  animation: {
    entry_duration_ms: 600,
    stagger_ms: 80,
    hover_scale: 1.02,
    hover_duration_ms: 300,
    easing: "cubic-bezier(0.22, 1, 0.36, 1)",
    page_transition_ms: 400,
    micro_duration_ms: 150,
    ARCHETYPES: {
      "fade-cross": { duration_ms: 300, easing: "ease-in-out", stagger_ms: 0, description: "Quick cross-fade" },
      "editorial-reveal": { duration_ms: 800, easing: "cubic-bezier(0.22, 1, 0.36, 1)", stagger_ms: 120, description: "Dramatic staggered reveal" },
      "kinetic-stagger": { duration_ms: 500, easing: "cubic-bezier(0.34, 1.56, 0.64, 1)", stagger_ms: 60, description: "Playful spring-stagger" },
      "count-up": { duration_ms: 1200, easing: "cubic-bezier(0.22, 1, 0.36, 1)", stagger_ms: 0, description: "Slow emphasis for stats" },
    },
  },
  grid: {
    columns: 12,
    gutter_px: 24,
    baseline_px: 8,
    max_content_width: "1200px",
    slide_margin_px: 64,
    safe_area_inset: 48,
  },
  density: "comfortable",
  line_height: 1.4,
  letter_spacing_em: 0.0,
  provided_by: "auto",
  visual_direction: "",
};

// ─── Token Merging ───────────────────────────────────────────────

/**
 * Deep-merge partial backend tokens with defaults.
 * Handles the case where backend returns incomplete token sets.
 */
export function mergeTokens(partial: Partial<DesignTokens> | null | undefined): DesignTokens {
  if (!partial) return DEFAULT_TOKENS;

  return {
    palette: { ...DEFAULT_TOKENS.palette, ...(partial.palette || {}) },
    fonts: { ...DEFAULT_TOKENS.fonts, ...(partial.fonts || {}) },
    scale: { ...DEFAULT_TOKENS.scale, ...(partial.scale || {}) },
    spacing: { ...DEFAULT_TOKENS.spacing, ...(partial.spacing || {}) },
    weights: { ...DEFAULT_TOKENS.weights, ...(partial.weights || {}) },
    shape: { ...DEFAULT_TOKENS.shape, ...(partial.shape || {}) },
    animation: {
      ...DEFAULT_TOKENS.animation,
      ...(partial.animation || {}),
      ARCHETYPES: {
        ...DEFAULT_TOKENS.animation.ARCHETYPES,
        ...((partial.animation || {}).ARCHETYPES || {}),
      },
    },
    grid: { ...DEFAULT_TOKENS.grid, ...(partial.grid || {}) },
    density: partial.density || DEFAULT_TOKENS.density,
    line_height: partial.line_height ?? DEFAULT_TOKENS.line_height,
    letter_spacing_em: partial.letter_spacing_em ?? DEFAULT_TOKENS.letter_spacing_em,
    provided_by: partial.provided_by || DEFAULT_TOKENS.provided_by,
    visual_direction: partial.visual_direction || DEFAULT_TOKENS.visual_direction,
  };
}

// ─── CSS Variable Injection ──────────────────────────────────────

/** Convert pt (backend scale values already in px from pt*96/72) to px string */
function px(value: number): string {
  return `${Math.round(value * 100) / 100}px`;
}

/** Convert inches to px at 96dpi, scaled to 960px viewport (half of 1920) */
function inToPx(inches: number): string {
  // 960px viewport represents 10" of slide width → scale factor 96
  return `${Math.round(inches * 96)}px`;
}

/**
 * Generate CSS custom property declarations from design tokens.
 * These get injected as inline style on the slide container.
 */
export function tokensToCssVars(tokens: DesignTokens): Record<string, string> {
  const vars: Record<string, string> = {};
  const { palette, fonts, scale, spacing, weights, shape, animation, grid } = tokens;

  // Colors
  vars["--st-primary"] = palette.primary;
  vars["--st-secondary"] = palette.secondary;
  vars["--st-accent"] = palette.accent;
  vars["--st-bg"] = palette.background;
  vars["--st-surface"] = palette.surface;
  vars["--st-surface-alt"] = palette.surface_alt;
  vars["--st-on-bg"] = palette.text_primary;
  vars["--st-on-surface"] = palette.text_secondary;
  vars["--st-muted"] = palette.text_muted;
  vars["--st-border"] = palette.border;
  vars["--st-gradient-start"] = palette.gradient_start;
  vars["--st-gradient-end"] = palette.gradient_end;
  vars["--st-success"] = palette.success;
  vars["--st-warning"] = palette.warning;
  vars["--st-danger"] = palette.danger;

  // Chart palette
  palette.chart.forEach((c, i) => {
    vars[`--st-chart-${i + 1}`] = c;
  });
  vars["--st-chart-count"] = String(palette.chart.length);

  // Fonts
  const quote = (f: string) => (f.includes(" ") && !f.startsWith('"') ? `"${f}"` : f);
  vars["--st-font-heading"] = `${quote(fonts.heading)}, system-ui, -apple-system, sans-serif`;
  vars["--st-font-body"] = `${quote(fonts.body)}, system-ui, -apple-system, sans-serif`;
  vars["--st-font-mono"] = fonts.mono;

  // Type scale (values from backend are in px after pt→px conversion)
  vars["--st-type-display"] = px(scale.display);
  vars["--st-type-h1"] = px(scale.h1);
  vars["--st-type-h2"] = px(scale.h2);
  vars["--st-type-h3"] = px(scale.h3);
  vars["--st-type-body"] = px(scale.body);
  vars["--st-type-caption"] = px(scale.caption);

  // Weights
  vars["--st-weight-heading"] = String(weights.heading);
  vars["--st-weight-body"] = String(weights.body);

  // Spacing
  vars["--st-margin"] = inToPx(spacing.slide_margin_in);
  vars["--st-gap"] = inToPx(spacing.gap_in);
  vars["--st-section-gap"] = inToPx(spacing.section_gap_in);

  // Shape
  vars["--st-radius-sm"] = shape.radius_sm;
  vars["--st-radius-md"] = shape.radius_md;
  vars["--st-radius-lg"] = shape.radius_lg;
  vars["--st-radius-xl"] = shape.radius_xl;
  vars["--st-shadow-sm"] = shape.shadow_sm;
  vars["--st-shadow-md"] = shape.shadow_md;
  vars["--st-shadow-lg"] = shape.shadow_lg;
  vars["--st-shadow-glow"] = shape.shadow_glow;
  vars["--st-border-width"] = shape.border_width;
  vars["--st-border-subtle"] = shape.border_subtle;
  vars["--st-glass-blur"] = shape.glass_blur;

  // Animation
  vars["--st-anim-duration"] = `${animation.entry_duration_ms}ms`;
  vars["--st-anim-stagger"] = `${animation.stagger_ms}ms`;
  vars["--st-anim-easing"] = animation.easing;
  vars["--st-anim-hover-scale"] = String(animation.hover_scale);
  vars["--st-anim-hover-duration"] = `${animation.hover_duration_ms}ms`;
  vars["--st-anim-page-transition"] = `${animation.page_transition_ms}ms`;

  // Grid
  vars["--st-grid-columns"] = String(grid.columns);
  vars["--st-grid-gutter"] = `${grid.gutter_px}px`;
  vars["--st-grid-baseline"] = `${grid.baseline_px}px`;
  vars["--st-grid-max-width"] = grid.max_content_width;
  vars["--st-grid-margin"] = `${grid.slide_margin_px}px`;
  vars["--st-grid-safe-area"] = `${grid.safe_area_inset}px`;

  // Line height & letter spacing
  vars["--st-line-height"] = String(tokens.line_height);
  vars["--st-letter-spacing"] = `${tokens.letter_spacing_em}em`;

  return vars;
}

// ─── Luminance Utilities ─────────────────────────────────────────

/** Compute relative luminance (WCAG 2.1) from hex color */
export function relativeLuminance(hex: string): number {
  const h = hex.replace("#", "");
  const r = parseInt(h.slice(0, 2), 16) / 255;
  const g = parseInt(h.slice(2, 4), 16) / 255;
  const b = parseInt(h.slice(4, 6), 16) / 255;

  const linearize = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b);
}

/** Determine if a color is perceptually dark using luminance */
export function isDarkColor(hex: string): boolean {
  if (!hex || hex.length < 4) return true;
  return relativeLuminance(hex) < 0.179;
}
