/**
 * ChartViz — Themed, animated chart rendering.
 *
 * Applies the slide's accent color, proper axis formatting,
 * gradient fills, rounded bars, and contextual annotations.
 */

import {
  BarChart, Bar, LineChart, Line, AreaChart, Area,
  XAxis, YAxis, ResponsiveContainer, Tooltip, CartesianGrid,
} from "recharts";

interface Props {
  data: any; // chart data from backend (array or {type, data, ...})
  accentColor: string;
  textColor: string;
  mutedColor: string;
  isDark: boolean;
}

export function ChartViz({ data, accentColor, textColor, mutedColor, isDark }: Props) {
  // Normalize: backend may send array directly or { type, data, ... }
  const chartType = data?.type || "bar";
  const points = Array.isArray(data) ? data : (data?.data || data?.points || []);
  const dataKey = data?.data_key || "a";
  const secondaryKey = data?.secondary_key || "b";
  const hasSecondary = points.some((p: any) => p[secondaryKey] != null);

  if (!points.length) {
    return (
      <div className="h-full flex items-center justify-center">
        <span className="text-[13px] opacity-50" style={{ color: mutedColor }}>No chart data</span>
      </div>
    );
  }

  const gridColor = isDark ? "rgba(255,255,255,0.06)" : "rgba(0,0,0,0.06)";
  const tooltipBg = isDark ? "#1e293b" : "#ffffff";
  const tooltipBorder = isDark ? "#334155" : "#e2e8f0";

  // Common axis props
  const axisProps = {
    axisLine: false,
    tickLine: false,
    tick: { fill: mutedColor, fontSize: 11 },
  };

  const tooltipStyle = {
    contentStyle: {
      background: tooltipBg,
      border: `1px solid ${tooltipBorder}`,
      borderRadius: 6,
      fontSize: 12,
      color: textColor,
      boxShadow: "0 4px 12px rgba(0,0,0,0.15)",
    },
  };

  // Gradient definitions
  const gradientId = `chart-gradient-${accentColor.replace("#", "")}`;
  const gradientDef = (
    <defs>
      <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor={accentColor} stopOpacity={0.8} />
        <stop offset="100%" stopColor={accentColor} stopOpacity={0.15} />
      </linearGradient>
    </defs>
  );

  if (chartType === "line") {
    return (
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={points} margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
          {gradientDef}
          <CartesianGrid stroke={gridColor} strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" {...axisProps} />
          <YAxis {...axisProps} width={40} />
          <Tooltip {...tooltipStyle} />
          <Line
            type="monotone"
            dataKey={dataKey}
            stroke={accentColor}
            strokeWidth={2.5}
            dot={{ fill: accentColor, strokeWidth: 0, r: 3 }}
            activeDot={{ r: 5, fill: accentColor, strokeWidth: 2, stroke: tooltipBg }}
          />
          {hasSecondary && (
            <Line
              type="monotone"
              dataKey={secondaryKey}
              stroke={mutedColor}
              strokeWidth={1.5}
              strokeDasharray="4 4"
              dot={false}
            />
          )}
        </LineChart>
      </ResponsiveContainer>
    );
  }

  if (chartType === "area") {
    return (
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={points} margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
          {gradientDef}
          <CartesianGrid stroke={gridColor} strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" {...axisProps} />
          <YAxis {...axisProps} width={40} />
          <Tooltip {...tooltipStyle} />
          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={accentColor}
            strokeWidth={2}
            fill={`url(#${gradientId})`}
          />
        </AreaChart>
      </ResponsiveContainer>
    );
  }

  // Default: bar chart
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={points} margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
        {gradientDef}
        <CartesianGrid stroke={gridColor} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="name" {...axisProps} />
        <YAxis {...axisProps} width={40} />
        <Tooltip {...tooltipStyle} cursor={{ fill: `${accentColor}08` }} />
        <Bar
          dataKey={dataKey}
          fill={`url(#${gradientId})`}
          radius={[4, 4, 0, 0]}
          maxBarSize={48}
        />
        {hasSecondary && (
          <Bar
            dataKey={secondaryKey}
            fill={`${mutedColor}40`}
            radius={[4, 4, 0, 0]}
            maxBarSize={48}
          />
        )}
      </BarChart>
    </ResponsiveContainer>
  );
}
