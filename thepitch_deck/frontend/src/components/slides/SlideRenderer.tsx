"use client";

import { motion } from "framer-motion";
import { useMemo } from "react";

// ─────────────────────────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────────────────────────

interface BackgroundLayer {
  type: string;
  color?: string;
  opacity?: number;
  at?: string;
  x?: number;
  y?: number;
  angle?: number;
  from?: string;
  to?: string;
  size?: number | string;
}

interface AtmosphericElement {
  svg: string;
  placement: string;
  opacity: number;
  z_index: number;
  blend_mode: string;
  element_type: string;
}

interface IndustryTexture {
  css_pattern: string;
  opacity: number;
  size: string;
  name: string;
}

interface SlideProps {
  slide: Record<string, any>;
  isActive?: boolean;
  className?: string;
  interactive?: boolean;
}

// ─────────────────────────────────────────────────────────────────
// Background Layer Renderer
// ─────────────────────────────────────────────────────────────────

function renderBackgroundCSS(layers: BackgroundLayer[]): string {
  if (!layers || layers.length === 0) return "";

  const gradients: string[] = [];

  for (const layer of layers) {
    const opacity = layer.opacity ?? 1;
    const color = layer.color || "#3b82f6";

    switch (layer.type) {
      case "solid":
        gradients.push(`linear-gradient(0deg, ${color} 0%, ${color} 100%)`);
        break;
      case "linear-gradient":
        gradients.push(
          `linear-gradient(${layer.angle || 135}deg, ${layer.from || color}${opacityHex(opacity)} 0%, ${layer.to || "#111827"}${opacityHex(opacity)} 100%)`
        );
        break;
      case "radial-mesh":
      case "radial-gradient": {
        const x = layer.x ? `${layer.x * 100}%` : layer.at?.split(" ")[0] || "50%";
        const y = layer.y ? `${layer.y * 100}%` : layer.at?.split(" ")[1] || "50%";
        gradients.push(
          `radial-gradient(ellipse at ${x} ${y}, ${color}${opacityHex(opacity)} 0%, transparent 60%)`
        );
        break;
      }
      case "grid":
      case "soft-grid":
      case "cyber-grid":
      case "axis-grid":
      case "hairline-grid": {
        const size = typeof layer.size === "number" ? layer.size : 48;
        gradients.push(
          `linear-gradient(90deg, ${color}${opacityHex(opacity * 0.5)} 1px, transparent 1px)`,
        );
        gradients.push(
          `linear-gradient(0deg, ${color}${opacityHex(opacity * 0.5)} 1px, transparent 1px)`,
        );
        break;
      }
      case "noise":
        // Noise is handled via a pseudo-element with a grain SVG
        break;
      case "linear-sheen":
        gradients.push(
          `linear-gradient(${layer.angle || 135}deg, transparent 40%, ${color}${opacityHex(opacity)} 50%, transparent 60%)`
        );
        break;
      default:
        break;
    }
  }

  return gradients.join(", ");
}

function opacityHex(opacity: number): string {
  const clamped = Math.max(0, Math.min(1, opacity));
  const hex = Math.round(clamped * 255).toString(16).padStart(2, "0");
  return hex === "ff" ? "" : hex;
}

// ─────────────────────────────────────────────────────────────────
// Atmospheric Element Layer
// ─────────────────────────────────────────────────────────────────

function AtmosphericLayer({ element }: { element?: AtmosphericElement }) {
  if (!element?.svg) return null;

  const positionStyles = useMemo(() => {
    const base: React.CSSProperties = {
      position: "absolute",
      pointerEvents: "none",
      zIndex: element.z_index ?? -1,
      opacity: element.opacity ?? 0.1,
      mixBlendMode: (element.blend_mode as any) || "normal",
    };

    switch (element.placement) {
      case "full-canvas":
        return { ...base, inset: 0 };
      case "center-back":
        return { ...base, inset: "10% 15%" };
      case "chart-underlay":
        return { ...base, top: "25%", left: "5%", right: "5%", bottom: "10%" };
      case "center-divider":
        return { ...base, top: "45%", left: "10%", right: "10%", height: "10%" };
      case "top-right":
        return { ...base, top: "8%", right: "8%", width: "120px", height: "120px" };
      case "top-left":
        return { ...base, top: "8%", left: "8%", width: "120px", height: "120px" };
      case "bottom-right":
        return { ...base, bottom: "8%", right: "8%", width: "120px", height: "120px" };
      case "bottom-left":
        return { ...base, bottom: "8%", left: "8%", width: "120px", height: "120px" };
      default:
        return { ...base, inset: 0 };
    }
  }, [element]);

  return (
    <div
      style={positionStyles}
      dangerouslySetInnerHTML={{ __html: element.svg }}
      aria-hidden="true"
    />
  );
}

// ─────────────────────────────────────────────────────────────────
// Industry Texture Layer
// ─────────────────────────────────────────────────────────────────

function TextureLayer({ texture }: { texture?: IndustryTexture }) {
  if (!texture?.css_pattern) return null;

  return (
    <div
      className="absolute inset-0 pointer-events-none"
      style={{
        backgroundImage: texture.css_pattern,
        backgroundSize: texture.size || "24px 24px",
        opacity: texture.opacity || 0.03,
        zIndex: -1,
      }}
      aria-hidden="true"
    />
  );
}

// ─────────────────────────────────────────────────────────────────
// Main Slide Renderer
// ─────────────────────────────────────────────────────────────────

export function SlideRenderer({ slide, isActive = true, className = "", interactive = false }: SlideProps) {
  const layoutParams = slide.layoutParams || slide.layout_params || {};
  const backgroundLayers = layoutParams.background_layers || [];
  const atmosphericElement = slide.atmosphericElement || slide.atmospheric_element;
  const industryTexture = slide.industryTexture || slide.industry_texture || layoutParams.industry_texture;
  const motionCss = slide.backgroundMotionCss || slide.background_motion_css || layoutParams.background_motion_css;
  const motionClass = slide.backgroundMotionClass || slide.background_motion_class || layoutParams.background_motion_class || "";

  const backgroundStyle = useMemo(() => {
    const bg = renderBackgroundCSS(backgroundLayers);
    return bg ? { backgroundImage: bg } : {};
  }, [backgroundLayers]);

  const headline = slide.headline || slide.props?.headline || "";
  const subheadline = slide.subheadline || slide.props?.subheadline || "";

  return (
    <motion.div
      className={`slide-canvas relative overflow-hidden rounded-lg ${className}`}
      initial={isActive ? { opacity: 0, scale: 0.98 } : false}
      animate={isActive ? { opacity: 1, scale: 1 } : {}}
      transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
    >
      {/* Layer 0: Base background color */}
      <div
        className={`absolute inset-0 ${motionClass}`}
        style={{
          backgroundColor: layoutParams.style_family_palette?.background || "#07090e",
          ...backgroundStyle,
        }}
      />

      {/* Layer 1: Motion CSS injection */}
      {motionCss && <style dangerouslySetInnerHTML={{ __html: motionCss }} />}

      {/* Layer 2: Industry texture */}
      <TextureLayer texture={industryTexture} />

      {/* Layer 3: Atmospheric decorative element */}
      <AtmosphericLayer element={atmosphericElement} />

      {/* Layer 4: SVG chart visualization (if present) */}
      {slide.svgVisualization && (
        <div
          className="absolute inset-0 flex items-center justify-center pointer-events-none"
          style={{ zIndex: 1, padding: "15% 8% 10%" }}
          dangerouslySetInnerHTML={{ __html: slide.svgVisualization }}
        />
      )}

      {/* Layer 5: Content */}
      <div className="relative z-10 flex flex-col justify-center h-full p-[8%]">
        {headline && (
          <motion.h1
            className="font-display text-text-primary text-balance leading-[1.1] tracking-tight"
            style={{
              fontSize: "clamp(1.5rem, 5cqi, 3.5rem)",
              fontWeight: 600,
              maxWidth: `${layoutParams.headline_max_width_pct || 70}%`,
            }}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15, duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          >
            {headline}
          </motion.h1>
        )}

        {subheadline && (
          <motion.p
            className="mt-4 text-text-secondary leading-relaxed"
            style={{
              fontSize: "clamp(0.875rem, 2cqi, 1.25rem)",
              maxWidth: "60%",
            }}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3, duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          >
            {subheadline}
          </motion.p>
        )}
      </div>

      {/* Interactive hover indicator */}
      {interactive && (
        <div className="absolute inset-0 opacity-0 hover:opacity-100 transition-opacity duration-300 bg-white/[0.02] rounded-lg" />
      )}
    </motion.div>
  );
}

export default SlideRenderer;
