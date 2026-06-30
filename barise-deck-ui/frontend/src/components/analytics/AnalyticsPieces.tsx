import { mockAnalytics, mockSlides, type Signal, type ViewerRecord } from "@/mocks/data";
import { ScaledSlide } from "@/components/slide/ScaledSlide";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import {
  Eye, Users, Clock, BarChart3, ArrowUpRight, AlertTriangle, Sparkles, Mail,
} from "lucide-react";

function fmtMs(ms: number) {
  const s = Math.round(ms / 1000);
  const m = Math.floor(s / 60);
  const r = s % 60;
  if (m === 0) return `${r}s`;
  return `${m}m ${String(r).padStart(2, "0")}s`;
}

function signalColors(sig: Signal) {
  switch (sig) {
    case "hot": return { bg: "var(--coral)", fg: "#fff", soft: "var(--coral-soft)" };
    case "engaged": return { bg: "var(--sage)", fg: "#fff", soft: "var(--sage-soft)" };
    case "viewed": return { bg: "var(--electric-soft)", fg: "var(--electric)", soft: "var(--electric-soft)" };
    case "bounced": return { bg: "var(--surface-deep)", fg: "var(--ink-muted)", soft: "var(--surface-deep)" };
  }
}

function SignalBadge({ s, pulse = false }: { s: Signal; pulse?: boolean }) {
  const c = signalColors(s);
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium tracking-wide uppercase ${
        s === "hot" && pulse ? "pulse-hot" : ""
      }`}
      style={{ background: c.bg, color: c.fg }}
    >
      {s}
    </span>
  );
}

/* ============================== TOP BAR ============================== */
export function AnalyticsTopbar() {
  const [range, setRange] = useState<"7" | "30" | "all">("7");
  return (
    <header className="h-[68px] border-b border-border flex items-center px-6 gap-6 shrink-0">
      <Link to="/" className="text-ui-xs hover:text-ink">← Home</Link>
      <div className="w-px h-7 bg-border" />
      <div>
        <div className="font-display text-[20px] leading-none">{mockAnalytics.title}</div>
        <div className="text-ui-xs mt-1">Analytics</div>
      </div>
      <div className="mx-auto flex items-center gap-1 bg-surface rounded-full p-1">
        {([
          ["7", "Last 7 days"], ["30", "Last 30 days"], ["all", "All time"],
        ] as const).map(([k, label]) => (
          <button
            key={k}
            onClick={() => setRange(k)}
            className={`px-3 py-1.5 rounded-full text-[12px] transition ${
              range === k ? "bg-canvas text-ink shadow-card" : "text-ink-muted hover:text-ink"
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      <Link
        to="/editor/$projectId"
        params={{ projectId: "demo" }}
        className="text-[13px] text-ink-secondary hover:text-ink px-3 py-1.5 rounded-md hover:bg-surface-deep"
      >
        Open editor
      </Link>
      <button className="bg-electric text-white text-[13px] px-3 py-1.5 rounded-md hover:bg-electric/90">
        Share deck
      </button>
    </header>
  );
}

/* =========================== BRIEFING STRIP =========================== */
export function BriefingStrip() {
  const { overview, viewers } = mockAnalytics;
  const hot = viewers.filter((v) => v.signal === "hot").length;
  return (
    <section className="surface-ink-grain text-canvas px-10 py-7 flex items-center gap-6 relative overflow-hidden deco-wave">
      {/* Subtle mesh glow inside dark strip */}
      <div className="absolute inset-0 pointer-events-none bg-gradient-to-r from-electric/5 via-transparent to-violet/5" />
      
      <div className="relative font-display text-[24px] leading-snug max-w-[680px]">
        {overview.unique_viewers} investors opened your deck this week.{" "}
        <span className="text-gradient-warm">{hot} are showing serious signals.</span>
      </div>
      <div className="relative ml-auto grid grid-cols-2 sm:grid-cols-4 gap-2 stagger-children">
        <Kpi icon={<Eye className="w-3.5 h-3.5" />} value={overview.total_views} label="views" />
        <Kpi icon={<Users className="w-3.5 h-3.5" />} value={overview.unique_viewers} label="unique" />
        <Kpi icon={<Clock className="w-3.5 h-3.5" />} value={fmtMs(overview.avg_time_seconds * 1000)} label="avg time" />
        <Kpi icon={<BarChart3 className="w-3.5 h-3.5" />} value={`${Math.round(overview.completion_rate * 100)}%`} label="completion" />
      </div>
    </section>
  );
}

function Kpi({ icon, value, label }: { icon: React.ReactNode; value: React.ReactNode; label: string }) {
  return (
    <div className="glass-dark rounded-lg px-3 py-2 flex items-center gap-2 min-w-[120px] hover-lift transition">
      <span className="opacity-70">{icon}</span>
      <div>
        <div className="font-mono text-[14px] leading-none tabular-nums">{value}</div>
        <div className="text-[10px] uppercase tracking-wider opacity-60 mt-1">{label}</div>
      </div>
    </div>
  );
}

/* =========================== COPILOT BANNER =========================== */
export function CopilotBanner({ onJump }: { onJump: (idx: number) => void }) {
  return (
    <div className="mx-10 mt-6 rounded-lg bg-violet-soft border-l-[3px] border-violet px-5 py-4 flex items-start gap-3">
      <Sparkles className="w-4 h-4 text-violet mt-0.5 shrink-0" />
      <div className="text-[14px] text-ink flex-1">
        <span className="font-medium">Copilot insight:</span> Slide 8 is where you're losing them.
        The competition slide has too much text — 3 investors who bounced there were from
        early-stage funds, and early-stage wants market size, not feature comparison.
      </div>
      <Link
        to="/editor/$projectId"
        params={{ projectId: "demo" }}
        search={{ slide: 7 } as never}
        onClick={() => onJump(7)}
        className="shrink-0 text-[13px] text-violet hover:underline whitespace-nowrap"
      >
        Fix slide 8 →
      </Link>
    </div>
  );
}

/* =========================== VIEWER CARDS =========================== */
export function ViewerIntelligence({
  highlightedViewer,
  onHover,
}: {
  highlightedViewer: string | null;
  onHover: (id: string | null) => void;
}) {
  const [showAll, setShowAll] = useState(false);
  const viewers = mockAnalytics.viewers;
  const visible = showAll ? viewers : viewers.slice(0, 3);

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="text-ui-xs">Who's watching</div>
        <div className="font-mono text-[11px] text-ink-muted">{viewers.length} viewers</div>
      </div>
      <div className="space-y-4">
        {visible.map((v) => (
          <ViewerCard
            key={v.viewer_id}
            v={v}
            highlighted={highlightedViewer === v.viewer_id}
            onEnter={() => onHover(v.viewer_id)}
            onLeave={() => onHover(null)}
          />
        ))}
      </div>
      {!showAll && viewers.length > 3 && (
        <button
          onClick={() => setShowAll(true)}
          className="mt-4 text-[13px] text-electric hover:underline"
        >
          + {viewers.length - 3} more viewers →
        </button>
      )}
    </div>
  );
}

function ViewerCard({
  v, highlighted, onEnter, onLeave,
}: {
  v: ViewerRecord; highlighted: boolean; onEnter: () => void; onLeave: () => void;
}) {
  const maxDwell = Math.max(...v.slides.map((s) => s.ms), 1);
  return (
    <article
      onMouseEnter={onEnter}
      onMouseLeave={onLeave}
      className={`card-interactive bg-canvas border rounded-xl p-5 transition-all duration-200 relative overflow-hidden ${
        highlighted ? "border-electric elevation-3 -translate-y-1" : "border-border elevation-1"
      }`}
    >
      {/* Subtle accent glow at top when highlighted */}
      {highlighted && (
        <div className="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-electric via-violet to-electric" />
      )}

      <div className="flex items-start gap-3">
        <div
          className="w-9 h-9 rounded-full flex items-center justify-center text-white text-[12px] font-medium shrink-0 elevation-1"
          style={{
            background:
              v.signal === "hot" ? "var(--coral)" :
              v.signal === "engaged" ? "var(--sage)" :
              v.signal === "viewed" ? "var(--electric)" : "var(--ink-muted)",
          }}
        >
          {v.name ? v.name.split(" ").map((n) => n[0]).join("").slice(0, 2) : "?"}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-[14px] font-medium text-ink">{v.name ?? "Unknown viewer"}</span>
            {v.org && <span className="text-[12px] text-ink-muted">· {v.org}</span>}
            <SignalBadge s={v.signal} pulse />
          </div>
          <div className="text-[12px] text-ink-muted mt-0.5">
            {v.email ?? `From ${v.city ?? "—"}`} · Spent {fmtMs(v.total_ms)} · {new Date(v.opened_at).toLocaleString(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" })}
          </div>
        </div>
        <button className="shrink-0 text-[12px] text-electric hover:underline flex items-center gap-1 hover-glow rounded-md px-2 py-1 transition">
          <Mail className="w-3 h-3" /> Follow up
        </button>
      </div>

      {/* Dwell heatmap per slide — redesigned with better visual */}
      <div className="mt-4 space-y-1.5 border-t border-border/50 pt-4">
        {v.slides.map((sl) => {
          const pct = sl.skipped ? 4 : Math.max(6, (sl.ms / maxDwell) * 100);
          const heat = sl.skipped
            ? "var(--coral)"
            : sl.ms > 60000 ? "var(--coral)" : sl.ms > 30000 ? "var(--amber)" : "var(--sage)";
          return (
            <div key={sl.index} className="flex items-center gap-3 group/bar">
              <span className="font-mono text-[10px] text-ink-muted w-5 shrink-0 tabular-nums">
                {String(sl.index + 1).padStart(2, "0")}
              </span>
              <div className="flex-1 h-[6px] bg-surface-deep rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-500 ease-out group-hover/bar:brightness-110"
                  style={{ width: `${pct}%`, background: heat }}
                />
              </div>
              <span className="text-[11px] text-ink-secondary truncate w-32">{sl.headline}</span>
              <span className="font-mono text-[10px] text-ink-muted w-16 text-right tabular-nums">
                {sl.skipped ? "skipped" : fmtMs(sl.ms)}
              </span>
            </div>
          );
        })}
      </div>
    </article>
  );
}

/* =========================== HEATMAP =========================== */
export function SlideHeatmap({
  highlightedSlide,
  highlightedViewer,
  onHover,
}: {
  highlightedSlide: number | null;
  highlightedViewer: string | null;
  onHover: (idx: number | null) => void;
}) {
  const viewer = highlightedViewer
    ? mockAnalytics.viewers.find((v) => v.viewer_id === highlightedViewer)
    : null;
  const focusedSlides = viewer ? new Set(viewer.slides.map((s) => s.index)) : null;

  return (
    <div className="relative">
      {/* Subtle blueprint background for data section */}
      <div className="absolute inset-0 -m-4 p-4 rounded-xl surface-blueprint opacity-30 pointer-events-none" />
      
      <div className="relative flex items-center justify-between mb-1">
        <div className="text-ui-xs flex items-center gap-2">
          <BarChart3 className="w-3 h-3 text-electric" />
          Slide engagement
        </div>
        <div className="text-[11px] text-ink-muted">heat = avg dwell time</div>
      </div>
      <div className="relative text-[12px] text-ink-muted mb-4">
        How long investors spent on each slide.
      </div>

      {/* Heat legend strip */}
      <div className="relative flex items-center gap-3 mb-5 text-[10px] text-ink-muted">
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm" style={{ background: "rgba(45, 125, 91, 0.35)" }} />
          &lt;30s
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm" style={{ background: "rgba(45, 91, 227, 0.35)" }} />
          30–60s
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm" style={{ background: "rgba(212, 146, 14, 0.40)" }} />
          60–120s
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm" style={{ background: "rgba(217, 54, 54, 0.45)" }} />
          &gt;2min
        </span>
      </div>

      <div className="relative grid grid-cols-2 sm:grid-cols-3 gap-3 stagger-children">
        {mockAnalytics.per_slide.map((ps) => {
          const slide = mockSlides[ps.index];
          const isDrop = ps.dropoff >= 0.4;
          const dimmed = focusedSlides && !focusedSlides.has(ps.index);
          const isHi = highlightedSlide === ps.index;
          return (
            <div
              key={ps.index}
              onMouseEnter={() => onHover(ps.index)}
              onMouseLeave={() => onHover(null)}
              className={`group relative rounded-xl transition-all duration-200 ${
                isDrop ? "border-l-[3px] border-coral pl-1.5" : ""
              } ${dimmed ? "opacity-30" : ""} ${isHi ? "-translate-y-1 elevation-3" : "hover-lift"}`}
            >
              <div className="relative overflow-hidden rounded-lg elevation-2">
                <ScaledSlide slide={slide} width={220} rounded={6} />
                {/* Heat overlay with smoother gradient */}
                <div
                  className="absolute inset-0 pointer-events-none transition-opacity duration-300"
                  style={{ background: heatColor(ps.avg_ms) }}
                />
                {ps.views === 0 && (
                  <div className="absolute inset-0 flex items-center justify-center bg-ink/10 backdrop-blur-[2px]">
                    <span className="bg-coral text-white text-[10px] px-2.5 py-1 rounded-full font-medium elevation-1">
                      skipped
                    </span>
                  </div>
                )}
              </div>
              <div className="mt-2.5 flex items-center justify-between">
                <div className="min-w-0">
                  <div className="font-mono text-[11px] text-ink-muted leading-none tabular-nums">
                    {String(ps.index + 1).padStart(2, "0")}
                  </div>
                  <div className="text-[11px] text-ink truncate mt-1">{ps.headline}</div>
                </div>
                <div className="font-mono text-[11px] text-ink-secondary shrink-0 ml-2 tabular-nums">
                  {fmtMs(ps.avg_ms)}
                </div>
              </div>
              {isDrop && (
                <div className="mt-1.5 flex items-center gap-1 text-[10px] text-coral font-medium">
                  <AlertTriangle className="w-3 h-3" />
                  {Math.round(ps.dropoff * 100)}% dropped here
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function heatColor(avgMs: number): string {
  if (avgMs > 120_000) return "linear-gradient(135deg, rgba(217, 54, 54, 0.30) 0%, rgba(217, 54, 54, 0.15) 100%)";
  if (avgMs > 60_000) return "linear-gradient(135deg, rgba(212, 146, 14, 0.25) 0%, rgba(212, 146, 14, 0.12) 100%)";
  if (avgMs > 30_000) return "linear-gradient(135deg, rgba(45, 91, 227, 0.18) 0%, rgba(45, 91, 227, 0.08) 100%)";
  if (avgMs > 10_000) return "linear-gradient(135deg, rgba(45, 125, 91, 0.15) 0%, rgba(45, 125, 91, 0.06) 100%)";
  return "linear-gradient(135deg, rgba(110, 110, 103, 0.12) 0%, rgba(110, 110, 103, 0.04) 100%)";
}

/* =========================== TIMELINE =========================== */
export function ActivityFeed() {
  const groups = groupByDay(mockAnalytics.events);
  return (
    <div>
      <div className="text-ui-xs mb-5">Activity</div>
      <div className="space-y-7">
        {groups.map((g) => (
          <div key={g.label}>
            <div className="flex items-center gap-3 mb-4">
              <span className="text-ui-xs whitespace-nowrap">{g.label}</span>
              <div className="flex-1 h-px bg-border" />
            </div>
            <div className="space-y-3">
              {g.items.map((e, i) => (
                <div key={i} className="flex items-center gap-3 text-[13px]">
                  <span
                    className="w-1.5 h-1.5 rounded-full shrink-0"
                    style={{
                      background: e.signal === "hot" ? "var(--coral)" :
                        e.signal === "engaged" ? "var(--sage)" :
                        e.signal === "viewed" ? "var(--electric)" : "var(--ink-muted)",
                    }}
                  />
                  <span className="font-mono text-[11px] text-ink-muted w-16 shrink-0">
                    {new Date(e.ts).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}
                  </span>
                  <span className="font-medium text-ink">{e.viewer}</span>
                  <span className="text-ink-secondary">{e.kind}</span>
                  {e.signal && <span className="ml-auto"><SignalBadge s={e.signal} /></span>}
                  <ArrowUpRight className="w-3 h-3 text-ink-muted opacity-0 group-hover:opacity-100" />
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function groupByDay(events: typeof mockAnalytics.events) {
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const yesterday = new Date(today); yesterday.setDate(yesterday.getDate() - 1);
  const groups: { label: string; items: typeof events }[] = [];
  for (const e of events) {
    const d = new Date(e.ts); d.setHours(0, 0, 0, 0);
    let label: string;
    if (d.getTime() === today.getTime()) label = "Today";
    else if (d.getTime() === yesterday.getTime()) label = "Yesterday";
    else label = new Date(e.ts).toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" });
    let g = groups.find((x) => x.label === label);
    if (!g) { g = { label, items: [] }; groups.push(g); }
    g.items.push(e);
  }
  return groups;
}
