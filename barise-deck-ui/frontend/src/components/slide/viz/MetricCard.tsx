/**
 * MetricCard — Renders a single stat/metric block with
 * animated count-up feel, proper hierarchy, and accent coloring.
 */

interface Props {
  value: string;
  label: string;
  accent: string;
  textColor: string;
  mutedColor: string;
  isDark: boolean;
  index: number;
  staggerMs: number;
  baseDelay: number;
}

export function MetricCard({
  value,
  label,
  accent,
  textColor,
  mutedColor,
  isDark,
  index,
  staggerMs,
  baseDelay,
}: Props) {
  const delay = `${baseDelay + index * staggerMs}ms`;
  const isFirst = index === 0;

  return (
    <div
      className="flex flex-col justify-center animate-fade-in-up rounded-lg px-5 py-4"
      style={{
        animationDelay: delay,
        background: isFirst
          ? `${accent}12`
          : isDark
            ? "rgba(255,255,255,0.04)"
            : "rgba(0,0,0,0.02)",
        border: `1px solid ${isDark ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.06)"}`,
      }}
    >
      {/* Big number */}
      <div
        className="font-mono leading-none animate-count-up"
        style={{
          fontSize: value.length > 6 ? "28px" : "36px",
          fontWeight: 700,
          color: isFirst ? accent : textColor,
          animationDelay: delay,
        }}
      >
        {value}
      </div>
      {/* Label */}
      <div
        className="text-[12px] mt-2 leading-snug"
        style={{ color: mutedColor }}
      >
        {label}
      </div>
    </div>
  );
}
