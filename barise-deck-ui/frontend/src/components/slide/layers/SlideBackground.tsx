/**
 * SlideBackground — renders the background image layer with scrim,
 * plus optional decorative patterns.
 */

interface Props {
  imageUrl: string | null;
  imageOpacity: number;
  scrimGradient: string;
  backgroundPattern?: string;
  isDark: boolean;
}

export function SlideBackground({ imageUrl, imageOpacity, scrimGradient, backgroundPattern, isDark }: Props) {
  return (
    <>
      {/* Background pattern (optional) */}
      {backgroundPattern && backgroundPattern !== "none" && (
        <div className="absolute inset-0 pointer-events-none" style={patternStyle(backgroundPattern, isDark)} />
      )}

      {/* Background image */}
      {imageUrl && (
        <div className="absolute inset-0">
          <img
            src={imageUrl}
            alt=""
            className="w-full h-full object-cover"
            style={{ opacity: imageOpacity }}
            loading="lazy"
            onError={(e) => {
              // Hide broken images gracefully
              (e.target as HTMLImageElement).style.display = "none";
            }}
          />
          {/* Scrim for text readability */}
          <div className="absolute inset-0" style={{ background: scrimGradient }} />
        </div>
      )}
    </>
  );
}

function patternStyle(pattern: string, isDark: boolean): React.CSSProperties {
  const baseOpacity = isDark ? 0.06 : 0.04;
  const lineColor = isDark ? `rgba(255,255,255,${baseOpacity})` : `rgba(0,0,0,${baseOpacity})`;

  switch (pattern) {
    case "gradient-mesh":
      return {
        backgroundImage: `
          radial-gradient(at 20% 30%, rgba(255,255,255,0.04) 0%, transparent 50%),
          radial-gradient(at 80% 70%, rgba(255,255,255,0.03) 0%, transparent 50%)
        `,
      };
    case "dots":
      return {
        backgroundImage: `radial-gradient(circle, ${lineColor} 1px, transparent 1px)`,
        backgroundSize: "24px 24px",
      };
    case "noise":
      return {
        backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")`,
        opacity: isDark ? 0.04 : 0.03,
      };
    case "grid":
      return {
        backgroundImage: `linear-gradient(${lineColor} 1px, transparent 1px), linear-gradient(90deg, ${lineColor} 1px, transparent 1px)`,
        backgroundSize: "60px 60px",
      };
    default:
      return {};
  }
}
