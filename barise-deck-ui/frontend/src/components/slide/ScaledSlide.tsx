import { SlideRenderer } from "./SlideRenderer";
import type { SlideDTO } from "@/mocks/data";
import type { SlideRenderTokens, CreativeDirection, NarrativeTension } from "@/lib/slide-render-tokens";

// The premium renderer's native slide stage size (matches premium_renderer +
// the exported PDF/PPTX). The editor scales this down to fit.
const STAGE_W = 1280;
const STAGE_H = 720;

// Fonts bundled locally via @fontsource (don't fetch these from Google).
const _BUNDLED_FONTS = new Set(["Inter", "JetBrains Mono", "Playfair Display"]);

/** Inject a Google Fonts <link> for any non-bundled font the backend resolved,
 *  once per font. Used only by the legacy React fallback renderer. */
function ensureGoogleFont(font?: string) {
  if (typeof document === "undefined" || !font) return;
  const clean = font.split(",")[0].replace(/['"]/g, "").trim();
  if (!clean || _BUNDLED_FONTS.has(clean) || /system-ui|ui-monospace|sans-serif|serif|monospace/i.test(clean)) return;
  const id = `gf-${clean.replace(/\s+/g, "-").toLowerCase()}`;
  if (document.getElementById(id)) return;
  const fam = clean.replace(/\s+/g, "+");
  const link = document.createElement("link");
  link.id = id;
  link.rel = "stylesheet";
  link.href = `https://fonts.googleapis.com/css2?family=${fam}:wght@400;500;600;700;800&display=swap`;
  document.head.appendChild(link);
}

/**
 * Renders ONE slide via the canonical premium renderer (the SAME engine that
 * produces the exported PDF/PPTX), embedded in a scaled iframe — so the editor
 * preview is byte-identical to what the founder downloads (true WYSIWYG).
 *
 * The premium HTML is supplied by the parent via `html` (filled once for the
 * whole deck by `useDeckRenders` from the live editor data — one render for the
 * entire deck, edits reflected immediately, no DB race). Editing is unchanged:
 * the side panels persist field edits and the shared render refreshes.
 *
 * Safety: if the deck render failed (`fallbackOnEmpty`), it falls back to the
 * legacy React `SlideRenderer` so the canvas is never blank; while the render is
 * still loading it shows a light skeleton.
 */
export function ScaledSlide({
  slide,
  width,
  className = "",
  rounded = 4,
  projectId,
  html,
  fallbackOnEmpty = false,
  iframeId,
}: {
  slide: SlideDTO;
  width: number;
  className?: string;
  rounded?: number;
  projectId?: string;
  /** Premium HTML for this slide (from the shared deck render). */
  html?: string;
  /** When the deck render failed, render the legacy renderer instead of waiting. */
  fallbackOnEmpty?: boolean;
  /** DOM id for the iframe (the canvas uses this for live in-place text patching). */
  iframeId?: string;
}) {
  const scale = width / STAGE_W;
  const height = STAGE_H * scale;
  const slideIndex = (slide as any).index ?? (slide as any).slide_no ?? 0;

  // 1) Premium render available → embed the canonical HTML (WYSIWYG with export).
  if (html) {
    return (
      <div
        className={`relative overflow-hidden bg-[#0a0a0f] ${className}`}
        style={{ width, height, borderRadius: rounded }}
      >
        <iframe
          title={`slide-${slideIndex}`}
          id={iframeId}
          srcDoc={html}
          scrolling="no"
          sandbox="allow-same-origin allow-scripts"
          style={{
            width: STAGE_W,
            height: STAGE_H,
            border: 0,
            transform: `scale(${scale})`,
            transformOrigin: "top left",
            pointerEvents: "none",  // preview only; editing is via the panels
          }}
        />
      </div>
    );
  }

  // 2) Render failed → legacy React renderer (never leave the canvas blank).
  if (fallbackOnEmpty) {
    const tokens = buildTokensFromSlide(slide);
    ensureGoogleFont(tokens.typography?.heading_font);
    ensureGoogleFont(tokens.typography?.body_font);
    const fbScale = width / 960;
    return (
      <div className={`relative overflow-hidden ${className}`}
           style={{ width, height: 540 * fbScale, borderRadius: rounded }}>
        <div style={{ transform: `scale(${fbScale})`, transformOrigin: "top left", width: 960, height: 540 }}>
          <SlideRenderer slide={slide} projectId={projectId} tokens={tokens} />
        </div>
      </div>
    );
  }

  // 3) Still rendering → light skeleton (no flash, no blank).
  return (
    <div
      className={`relative overflow-hidden bg-[#0a0a0f] ${className}`}
      style={{ width, height, borderRadius: rounded }}
    >
      <div className="absolute inset-0 animate-pulse" style={{ background: "rgba(255,255,255,0.03)" }} />
    </div>
  );
}

/**
 * Construct partial SlideRenderTokens from the backend data stored on the slide.
 * Used only by the legacy React fallback renderer (premium path needs no tokens).
 */
function buildTokensFromSlide(slide: SlideDTO): Partial<SlideRenderTokens> {
  const lp = slide.layout_params || {};
  const tokens: Partial<SlideRenderTokens> = {};

  const rt = (slide as any).render_tokens;
  if (rt && rt.palette) {
    const rp = rt.palette;
    if (rp.accent) tokens.accent = rp.accent;
    if (rp.text_primary) tokens.text_primary = rp.text_primary;
    if (rp.text_secondary) tokens.text_secondary = rp.text_secondary;
    if (rp.text_muted) tokens.text_muted = rp.text_muted;
    if (rp.background) tokens.flat_bg = rp.background;
    if (Array.isArray(rp.chart)) tokens.chart_colors = rp.chart;
    tokens.is_dark = !!rt.is_dark;
    if (Array.isArray(rt.background_layers) && rt.background_layers.length) {
      tokens.background_layers = rt.background_layers;
    }
    const t = rt.typography || {};
    tokens.typography = {
      heading_font: t.heading_font || "Inter",
      body_font: t.body_font || "Inter",
      headline_size: t.headline_size || 56,
      body_size: t.body_size || 24,
    } as any;
    if (slide._intent) tokens.intent = slide._intent;
  } else {
    const palette = lp.style_family_palette || lp.style_family?.colors || lp.palette || {};
    const accent = slide._accent || palette.accent || palette.primary;
    if (accent) tokens.accent = accent;
    if (palette.text_primary) tokens.text_primary = palette.text_primary;
    if (palette.text_secondary) tokens.text_secondary = palette.text_secondary;
    if (palette.text_muted) tokens.text_muted = palette.text_muted;
    if (palette.background) tokens.flat_bg = palette.background;
    if (slide.background_layers?.length) tokens.background_layers = slide.background_layers;
    if (slide._intent) tokens.intent = slide._intent;
    if (palette.chart) tokens.chart_colors = palette.chart;
    const bg = palette.background || tokens.flat_bg || "#0a0a0f";
    tokens.is_dark = bg.startsWith("#0") || bg.startsWith("#1") || bg === "#000" || bg === "#000000";
  }

  if (slide.background_style) tokens.background_style = slide.background_style;

  const headingFont = lp.heading_font || (lp.typography && lp.typography.heading_font);
  const bodyFont = lp.body_font || (lp.typography && lp.typography.body_font);
  if (!tokens.typography && (headingFont || bodyFont)) {
    tokens.typography = {
      heading_font: headingFont || bodyFont || "Inter",
      body_font: bodyFont || "Inter",
      headline_size: 56,
      body_size: 24,
    } as any;
  }

  if (slide._cadi_bg_grain) tokens.grain_opacity = 0.03;

  const density = String(lp.density_level || lp.density_target || "").toLowerCase();

  tokens.creative = {
    role: slide._intent || "",
    preferred_kits: [],
    background_style: slide.background_style || lp.background_style || "",
    background_pattern: lp.background_pattern || "",
    image_role: lp.image_role || "none",
    density_target: density || "balanced",
    emphasis: lp.emphasis || "typography",
    headline_alignment: lp.headline_alignment || "left",
    vertical_position: lp.vertical_position || "center",
    accent_placement: lp.accent_placement || "none",
    atmospheric_family: lp.decorative_style || "",
  } as CreativeDirection;

  const spacingMul =
    (rt?.narrative?.spacing_multiplier) ??
    (density === "sparse" ? 1.15 : density === "dense" ? 0.9 : (lp.content_padding_multiplier || 1.0));

  const tEntry = slide.render_decision?.animation_timeline?.entry?.[0];
  const entry = tEntry?.effect || lp.entry_animation || "fade-up";
  tokens.animation = {
    entry_duration_ms: tEntry?.duration_ms || 600,
    stagger_ms: tEntry?.stagger_ms || 80,
    easing: tEntry?.easing || "cubic-bezier(0.16, 1, 0.3, 1)",
    suggested_entry: entry,
  };

  const rtn = rt?.narrative;
  tokens.narrative = {
    tension: rtn?.tension ?? 0.5,
    type_scale_boost: rtn?.type_scale_boost ?? 1.0,
    accent_saturation_boost: rtn?.accent_saturation_boost ?? 1.0,
    spacing_multiplier: rtn?.spacing_multiplier ?? spacingMul,
    animation_speed: rtn?.animation_speed ?? 1.0,
    gradient_intensity: rtn?.gradient_intensity ?? 1.0,
    suggested_entry: (rtn?.suggested_entry || entry) as NarrativeTension["suggested_entry"],
  };

  if (rt?.content_discipline) tokens.bible_spec = rt.content_discipline;

  if (lp.overlay_opacity != null) {
    tokens.vignette_strength = Math.max(0, Math.min(0.6, lp.overlay_opacity * 2));
  }

  return tokens;
}
