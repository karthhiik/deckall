/**
 * SlideDecorations — CADI decorative effects layer.
 * Renders bloom orbs, grid overlays, film grain, and accent rules.
 */

interface Props {
  bloom?: boolean;
  bloomPos?: string;
  grid?: boolean;
  grain?: boolean;
  accentRule?: boolean;
  accentColor: string;
  isDark: boolean;
}

export function SlideDecorations({ bloom, bloomPos, grid, grain, accentRule, accentColor, isDark }: Props) {
  return (
    <>
      {/* Decorative bloom orb */}
      {bloom && (
        <div
          className="absolute w-[380px] h-[380px] rounded-full pointer-events-none"
          style={{
            background: `radial-gradient(circle, ${accentColor}18 0%, transparent 70%)`,
            filter: "blur(80px)",
            ...bloomPosition(bloomPos),
          }}
        />
      )}

      {/* Subtle grid pattern */}
      {grid && (
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            backgroundImage: `
              linear-gradient(${isDark ? "rgba(255,255,255,0.035)" : "rgba(0,0,0,0.025)"} 1px, transparent 1px),
              linear-gradient(90deg, ${isDark ? "rgba(255,255,255,0.035)" : "rgba(0,0,0,0.025)"} 1px, transparent 1px)
            `,
            backgroundSize: "60px 60px",
          }}
        />
      )}

      {/* Film grain texture */}
      {grain && (
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            opacity: isDark ? 0.04 : 0.03,
            backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")`,
            mixBlendMode: isDark ? "screen" : "multiply",
          }}
        />
      )}

      {/* Accent rule — a thin colored line for visual anchor */}
      {accentRule && (
        <div
          className="absolute left-[5%] top-[6%] h-[3px] rounded-full"
          style={{
            width: "48px",
            background: accentColor,
            opacity: 0.8,
          }}
        />
      )}
    </>
  );
}

function bloomPosition(pos?: string): React.CSSProperties {
  switch (pos) {
    case "top-right":
      return { top: "-80px", right: "-80px" };
    case "top-left":
      return { top: "-80px", left: "-80px" };
    case "bottom-right":
      return { bottom: "-80px", right: "-80px" };
    case "bottom-left":
      return { bottom: "-80px", left: "-80px" };
    case "center":
      return { top: "50%", left: "50%", transform: "translate(-50%, -50%)" };
    default:
      return { top: "-80px", right: "-80px" };
  }
}
