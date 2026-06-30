/**
 * Properties Panel — right-side form for editing the active slide's content.
 * Shows different fields based on the slide's layout.
 */

import { useState, useCallback, useEffect, useMemo } from "react";
import { useEditor } from "@/stores/editorStore";
import { useSlideUpdate, useImageGenerate, useSlideRegenerate } from "@/hooks/useApi";
import { api } from "@/lib/api";
import { useParams } from "@tanstack/react-router";
import { Popover, PopoverTrigger, PopoverContent } from "@/components/ui/popover";
import {
  Image, Sparkles, Plus, Trash2, GripVertical, Loader2,
  Palette, Type, BarChart3, AlignLeft, ChevronDown, Search, Check, Copy, Wand2,
} from "lucide-react";
import type { SlideDTO, SlideLayout } from "@/mocks/data";

// Shared field styling — a DEFINED input (1px border + recessed fill + focus
// ring), not a flat beige blob. Matches Vercel Geist / Linear inspector fields.
const FIELD =
  "w-full bg-surface-deep/60 rounded-lg px-3 py-2.5 text-[14px] text-ink outline-none border border-border hover:border-border-strong/50 focus:border-electric focus:ring-2 focus:ring-electric/15 placeholder:text-ink-muted/50 transition-all duration-150";
const FIELD_SM =
  "bg-surface-deep/60 rounded-md px-2.5 py-2 text-[14px] text-ink outline-none border border-border hover:border-border-strong/50 focus:border-electric focus:ring-2 focus:ring-electric/15 placeholder:text-ink-muted/50 transition-all duration-150";

export function PropertiesPanel({ onAskCopilot }: { onAskCopilot?: () => void } = {}) {
  const { slides, activeIndex, updateSlide, bumpRender, duplicate, remove } = useEditor();
  const params = useParams({ from: "/editor/$projectId" });
  const projectId = params.projectId;
  const slideMutation = useSlideUpdate(projectId);
  const regenMutation = useSlideRegenerate(projectId);
  const slide = slides[activeIndex];

  // Debounced save to API
  const saveField = useCallback(
    (field: string, value: any) => {
      // Update local state immediately (optimistic)
      updateSlide(activeIndex, { [field]: value } as any);
      // Persist to API
      slideMutation.mutate({
        slideNo: activeIndex,
        patch: { [field]: value, expected_slide_version: (slide as any)?.version },
      });
    },
    [activeIndex, slide, slideMutation, updateSlide],
  );

  // Live (per-keystroke) preview — patches the canvas iframe's text IN PLACE via
  // postMessage. No store change, no re-render, no reload → smooth typing. The
  // authoritative full re-render + API persist happen on blur via saveField.
  const livePatch = useCallback((field: string, value: any) => {
    const frame = document.getElementById("barise-canvas-frame") as HTMLIFrameElement | null;
    frame?.contentWindow?.postMessage({ type: "barise-edit", field, value }, "*");
  }, []);

  // Composition control — sets a layout_params field the premium renderer
  // honors (vertical_position / headline_alignment / density_level / …). The
  // live render endpoint passes these straight to the SAME engine that makes the
  // PDF, so the change is instant and WYSIWYG (no LLM re-author).
  const setLayoutParam = useCallback(
    (key: string, value: any) => {
      const lp = { ...((slide as any)?.layout_params || {}), [key]: value };
      updateSlide(activeIndex, { layout_params: lp } as any);
      slideMutation.mutate({
        slideNo: activeIndex,
        patch: { layout_params: lp, expected_slide_version: (slide as any)?.version },
      });
      bumpRender();
    },
    [slide, activeIndex, updateSlide, slideMutation, bumpRender],
  );

  if (!slide) return null;

  const hasChart = !!(slide.chart || slide.layout === "chart-focus");

  return (
    <aside className="w-[340px] border-l border-border flex flex-col h-full bg-canvas overflow-hidden">
      {/* Header */}
      <div className="px-5 py-4 border-b border-border shrink-0 flex items-center justify-between">
        <span className="text-[14px] font-semibold text-ink">Properties</span>
        <div className="flex items-center gap-2">
          <span className="text-[11px] text-ink-muted capitalize">{slide.layout.replace(/-/g, " ")}</span>
          <span className="text-[11px] text-ink-muted bg-surface-deep px-2 py-0.5 rounded tabular-nums">
            {activeIndex + 1}
          </span>
        </div>
      </div>

      {/* Sectioned, scrollable inspector (Figma UI3 / Canva pattern) */}
      <div className="flex-1 overflow-y-auto">
        <Section icon={Palette} label="Design" defaultOpen>
          <div>
            <label className="text-[12px] font-semibold uppercase tracking-wider text-ink-secondary mb-2 block">
              Theme
            </label>
            <ThemePicker projectId={projectId} onPicked={bumpRender} />
          </div>

          <CompositionControls slide={slide} onSet={setLayoutParam} />
        </Section>

        <Section icon={Type} label="Content" defaultOpen>
          <FieldGroup label="Headline">
            <EditableInput
              value={slide.headline}
              onCommit={(v) => saveField("headline", v)}
              onLiveChange={(v) => livePatch("headline", v)}
              placeholder="Slide headline"
            />
          </FieldGroup>

          {showField(slide, "subheadline") && (
            <FieldGroup label="Subheadline">
              <EditableInput
                value={slide.subheadline ?? ""}
                onCommit={(v) => saveField("subheadline", v)}
                onLiveChange={(v) => livePatch("subheadline", v)}
                placeholder="Supporting line"
              />
            </FieldGroup>
          )}

          {showField(slide, "bullets") && (
            <FieldGroup label="Bullets">
              <BulletListEditor
                bullets={slide.bullets ?? []}
                onChange={(b) => saveField("bullets", b)}
              />
            </FieldGroup>
          )}

          {showField(slide, "stat_blocks") && (
            <FieldGroup label="Metrics">
              <StatBlockEditor
                blocks={slide.stat_blocks ?? []}
                onChange={(b) => saveField("stat_blocks", b)}
              />
            </FieldGroup>
          )}

          {slide.layout === "quote" && slide.quote && (
            <FieldGroup label="Quote">
              <EditableTextarea
                value={slide.quote.text}
                onCommit={(v) => saveField("quote", { ...slide.quote, text: v })}
                onLiveChange={(v) => livePatch("quote", v)}
                placeholder="Quote text"
                rows={3}
              />
              <EditableInput
                value={slide.quote.author}
                onCommit={(v) => saveField("quote", { ...slide.quote, author: v })}
                placeholder="Author name"
                className="mt-2"
              />
              <EditableInput
                value={slide.quote.role ?? ""}
                onCommit={(v) => saveField("quote", { ...slide.quote, role: v })}
                placeholder="Role / title"
                className="mt-2"
              />
            </FieldGroup>
          )}

          {slide.layout === "team" && (
            <FieldGroup label="Team Members">
              <TeamEditor
                members={slide.team ?? []}
                onChange={(m) => saveField("team", m)}
              />
            </FieldGroup>
          )}
        </Section>

        {/* Chart data — only when the slide actually carries a chart */}
        {hasChart && (
          <Section icon={BarChart3} label="Chart Data" defaultOpen>
            <ChartEditor
              chart={slide.chart}
              onChange={(c) => saveField("chart", c)}
            />
          </Section>
        )}

        {/* Image */}
        {hasField(slide.layout, "image") && (
          <Section icon={Image} label="Image" defaultOpen>
            <ImageSectionInner projectId={projectId} slideIndex={activeIndex} slide={slide} />
          </Section>
        )}

        {/* Speaker notes — collapsed by default (secondary) */}
        <Section icon={AlignLeft} label="Speaker Notes">
          <EditableTextarea
            value={(slide as any).notes ?? ""}
            onCommit={(v) => saveField("notes", v)}
            onLiveChange={(v) => livePatch("notes", v)}
            placeholder="What you'll say when this slide is on screen…"
            rows={4}
          />
        </Section>
      </div>

      {/* Footer — fills the void with useful, contextual actions (top tools
          never leave a blank panel). AI handoff + slide quick-actions. */}
      <div className="mt-auto border-t border-border shrink-0">
        <button
          onClick={onAskCopilot}
          className="group w-full flex items-center gap-3 px-5 py-3.5 text-left hover:bg-violet-soft/60 transition-colors"
        >
          <span className="w-9 h-9 rounded-lg bg-gradient-to-br from-violet to-electric flex items-center justify-center shrink-0 shadow-violet">
            <Wand2 className="w-4 h-4 text-white" />
          </span>
          <span className="flex-1 min-w-0">
            <span className="block text-[13px] font-medium text-ink">Improve with AI</span>
            <span className="block text-[11px] text-ink-muted">Let the copilot refine this slide</span>
          </span>
          <ChevronDown className="w-4 h-4 text-ink-muted -rotate-90 group-hover:text-violet transition-colors" />
        </button>

        <div className="flex items-center gap-1 px-3 pb-3 pt-1">
          <FooterAction icon={Copy} label="Duplicate" onClick={() => duplicate(activeIndex)} />
          <FooterAction
            icon={Sparkles}
            label="Regenerate"
            tone="violet"
            busy={regenMutation.isPending}
            onClick={() => regenMutation.mutate({ slideNo: activeIndex })}
          />
          <FooterAction
            icon={Trash2}
            label="Delete"
            tone="coral"
            disabled={slides.length <= 1}
            onClick={() => remove(activeIndex)}
          />
        </div>

        {slideMutation.isPending && (
          <div className="px-5 py-2 border-t border-border bg-surface-deep/40 flex items-center gap-2 text-[11px] text-ink-muted">
            <Loader2 className="w-3 h-3 animate-spin" /> Saving…
          </div>
        )}
      </div>
    </aside>
  );
}

// ─── Footer quick-action button ──────────────────────────────────

function FooterAction({
  icon: Icon,
  label,
  onClick,
  tone = "default",
  busy = false,
  disabled = false,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  onClick?: () => void;
  tone?: "default" | "violet" | "coral";
  busy?: boolean;
  disabled?: boolean;
}) {
  const toneCls =
    tone === "coral"
      ? "text-ink-secondary hover:text-coral hover:bg-coral-soft"
      : tone === "violet"
        ? "text-ink-secondary hover:text-violet hover:bg-violet-soft"
        : "text-ink-secondary hover:text-ink hover:bg-surface-deep";
  return (
    <button
      onClick={onClick}
      disabled={disabled || busy}
      className={`flex-1 flex flex-col items-center gap-1 py-2 rounded-lg text-[11px] font-medium transition-colors disabled:opacity-30 ${toneCls}`}
    >
      {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Icon className="w-4 h-4" />}
      {label}
    </button>
  );
}

// ─── Collapsible section ─────────────────────────────────────────

function Section({
  icon: Icon,
  label,
  defaultOpen = false,
  children,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  defaultOpen?: boolean;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border-b border-border/60">
      <button
        onClick={() => setOpen((v) => !v)}
        className="w-full flex items-center gap-2 px-5 py-3 hover:bg-surface/60 transition-colors group"
      >
        <Icon className="w-3.5 h-3.5 text-ink-muted group-hover:text-electric transition-colors" />
        <span className="text-[12px] font-semibold uppercase tracking-wider text-ink-secondary flex-1 text-left">
          {label}
        </span>
        <ChevronDown
          className={`w-4 h-4 text-ink-muted transition-transform duration-200 ${open ? "" : "-rotate-90"}`}
        />
      </button>
      {open && <div className="px-5 pb-5 pt-1 space-y-5">{children}</div>}
    </div>
  );
}

// ─── Composition controls (real, instant — honored by premium_renderer) ──────
// These set layout_params fields the rendering engine reads, so the change is
// instant and identical to the exported PDF. NOT structural template swapping
// (that's intent-locked in the engine) — it's alignment / position / density.

function CompositionControls({
  slide,
  onSet,
}: {
  slide: SlideDTO;
  onSet: (key: string, value: any) => void;
}) {
  const lp = (slide as any).layout_params || {};
  const vpos = String(lp.vertical_position || "").toLowerCase() || "top";
  const halign = String(lp.headline_alignment || "").toLowerCase() || "left";
  const density = String(lp.density_level || lp.density_target || "").toLowerCase() || "balanced";

  return (
    <div className="space-y-4">
      <SegmentedControl
        label="Vertical Position"
        value={vpos === "center" ? "center" : "top"}
        options={[{ v: "top", l: "Top" }, { v: "center", l: "Center" }]}
        onChange={(v) => onSet("vertical_position", v)}
      />
      <SegmentedControl
        label="Alignment"
        value={["left", "center", "right"].includes(halign) ? halign : "left"}
        options={[{ v: "left", l: "Left" }, { v: "center", l: "Center" }, { v: "right", l: "Right" }]}
        onChange={(v) => onSet("headline_alignment", v)}
      />
      <SegmentedControl
        label="Density"
        value={["sparse", "balanced", "dense"].includes(density) ? density : "balanced"}
        options={[{ v: "sparse", l: "Airy" }, { v: "balanced", l: "Balanced" }, { v: "dense", l: "Compact" }]}
        onChange={(v) => onSet("density_level", v)}
      />
    </div>
  );
}

function SegmentedControl({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: { v: string; l: string }[];
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label className="text-[11px] uppercase tracking-wider text-ink-muted mb-1.5 block">
        {label}
      </label>
      <div className="flex items-center gap-1 bg-surface-deep/60 border border-border rounded-lg p-0.5">
        {options.map((o) => {
          const active = o.v === value;
          return (
            <button
              key={o.v}
              onClick={() => onChange(o.v)}
              className={`flex-1 text-[12px] font-medium py-1.5 rounded-md transition-all duration-150 ${
                active
                  ? "bg-canvas text-ink shadow-sm elevation-1"
                  : "text-ink-muted hover:text-ink-secondary"
              }`}
            >
              {o.l}
            </button>
          );
        })}
      </div>
    </div>
  );
}

// ─── Theme / palette picker ──────────────────────────────────────

type PaletteInfo = {
  name: string; mood: string; accent: string;
  bg: string; bg2: string; text: string; text_muted: string;
};

function prettyName(n: string): string {
  return n.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function ThemePicker({ projectId, onPicked }: { projectId: string; onPicked: () => void }) {
  const [palettes, setPalettes] = useState<PaletteInfo[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");

  useEffect(() => {
    let cancelled = false;
    api.listPalettes()
      .then((d) => { if (!cancelled) setPalettes((d.palettes as PaletteInfo[]) || []); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, []);

  const pick = async (name: string) => {
    setSelected(name);
    setSaving(name);
    try {
      await api.setTheme(projectId, name);
      onPicked();           // bump → deck re-renders with the new palette
      setOpen(false);
    } catch {
      /* leave optimistic */
    } finally {
      setSaving(null);
    }
  };

  const current = palettes.find((p) => p.name === selected);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return palettes;
    return palettes.filter(
      (p) =>
        prettyName(p.name).toLowerCase().includes(needle) ||
        (p.mood || "").toLowerCase().includes(needle),
    );
  }, [palettes, q]);

  // Compact trigger row — shows the current theme; opens the full grid in a
  // popover (Figma UI3 / Linear pattern) instead of a permanent 30-card wall.
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          className="w-full flex items-center gap-3 rounded-lg border border-border hover:border-electric/40 bg-surface-deep px-3 py-2.5 transition-colors"
          disabled={!palettes.length}
        >
          <span
            className="w-10 h-10 rounded-md shrink-0 border border-black/10 relative overflow-hidden flex flex-col justify-center gap-1 px-1.5"
            style={{
              background: current
                ? `linear-gradient(135deg, ${current.bg}, ${current.bg2})`
                : "linear-gradient(135deg, #1a1a2e, #16213e)",
            }}
          >
            <span className="h-[2px] w-2.5 rounded-full" style={{ background: current?.accent || "#2D5BE3" }} />
            <span className="h-[3px] w-[80%] rounded-full" style={{ background: current?.text || "#fff", opacity: 0.9 }} />
            <span className="h-[2px] w-[55%] rounded-full" style={{ background: current?.text_muted || "#888" }} />
          </span>
          <span className="flex-1 text-left min-w-0">
            <span className="block text-[13px] text-ink font-medium truncate">
              {current ? prettyName(current.name) : palettes.length ? "Deck default" : "Loading themes…"}
            </span>
            <span className="block text-[11px] text-ink-muted truncate">
              {current ? current.mood : "Tap to browse 30 themes"}
            </span>
          </span>
          {saving ? (
            <Loader2 className="w-4 h-4 text-ink-muted animate-spin shrink-0" />
          ) : (
            <ChevronDown className="w-4 h-4 text-ink-muted shrink-0" />
          )}
        </button>
      </PopoverTrigger>

      <PopoverContent
        side="left"
        align="start"
        sideOffset={10}
        className="w-[380px] p-0 overflow-hidden glass elevation-4 border-border"
      >
        {/* Search */}
        <div className="p-3 border-b border-border/70">
          <div className="relative">
            <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-ink-muted pointer-events-none" />
            <input
              autoFocus
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search themes by name or mood…"
              className="w-full bg-surface-deep rounded-md pl-8 pr-3 py-2 text-[13px] text-ink outline-none border border-transparent focus:border-electric/40"
            />
          </div>
        </div>

        {/* Grid */}
        <div className="max-h-[440px] overflow-y-auto p-3 grid grid-cols-2 gap-2.5">
          {filtered.map((p) => {
            const active = selected === p.name;
            return (
              <button
                key={p.name}
                title={`${prettyName(p.name)} · ${p.mood}`}
                onClick={() => pick(p.name)}
                className={`group relative rounded-lg overflow-hidden border text-left transition-all duration-200 ${
                  active ? "border-electric ring-1 ring-electric/40" : "border-border hover:border-electric/40 hover:-translate-y-0.5"
                }`}
              >
                <div
                  className="h-[54px] px-2.5 py-2 flex flex-col justify-center gap-1.5 relative"
                  style={{ background: `linear-gradient(135deg, ${p.bg}, ${p.bg2})` }}
                >
                  <div className="h-[3px] w-4 rounded-full" style={{ background: p.accent }} />
                  <div className="h-[5px] w-[78%] rounded-full" style={{ background: p.text, opacity: 0.92 }} />
                  <div className="h-[3px] w-[52%] rounded-full" style={{ background: p.text_muted }} />
                  {active && (
                    <span className="absolute top-1.5 right-1.5 w-4 h-4 rounded-full bg-electric flex items-center justify-center">
                      <Check className="w-2.5 h-2.5 text-white" strokeWidth={3} />
                    </span>
                  )}
                  {saving === p.name && (
                    <span className="absolute inset-0 flex items-center justify-center bg-black/30">
                      <Loader2 className="w-3.5 h-3.5 animate-spin text-white" />
                    </span>
                  )}
                </div>
                <div className="px-2.5 py-1.5 bg-surface-deep flex items-center justify-between">
                  <span className="text-[10.5px] text-ink-secondary truncate">{prettyName(p.name)}</span>
                  <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: p.accent }} />
                </div>
              </button>
            );
          })}
          {!filtered.length && (
            <div className="col-span-2 text-center text-[12px] text-ink-muted py-8">
              No themes match “{q}”.
            </div>
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}

// ─── Field helpers ───────────────────────────────────────────────

function FieldGroup({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="text-[12px] font-semibold uppercase tracking-wider text-ink-secondary mb-2 block">
        {label}
      </label>
      {children}
    </div>
  );
}

function EditableInput({
  value,
  onCommit,
  onLiveChange,
  placeholder,
  className = "",
}: {
  value: string;
  onCommit: (v: string) => void;
  onLiveChange?: (v: string) => void;
  placeholder?: string;
  className?: string;
}) {
  const [local, setLocal] = useState(value);
  const [focused, setFocused] = useState(false);

  // Sync from parent when not focused
  if (!focused && local !== value) {
    setLocal(value);
  }

  return (
    <input
      value={focused ? local : value}
      onChange={(e) => { setLocal(e.target.value); onLiveChange?.(e.target.value); }}
      onFocus={() => { setFocused(true); setLocal(value); }}
      onBlur={() => {
        setFocused(false);
        if (local !== value) onCommit(local);
      }}
      onKeyDown={(e) => {
        if (e.key === "Enter") { e.currentTarget.blur(); }
      }}
      placeholder={placeholder}
      className={`${FIELD} ${className}`}
    />
  );
}

function EditableTextarea({
  value,
  onCommit,
  onLiveChange,
  placeholder,
  rows = 3,
  className = "",
}: {
  value: string;
  onCommit: (v: string) => void;
  onLiveChange?: (v: string) => void;
  placeholder?: string;
  rows?: number;
  className?: string;
}) {
  const [local, setLocal] = useState(value);
  const [focused, setFocused] = useState(false);

  if (!focused && local !== value) {
    setLocal(value);
  }

  return (
    <textarea
      value={focused ? local : value}
      onChange={(e) => { setLocal(e.target.value); onLiveChange?.(e.target.value); }}
      onFocus={() => { setFocused(true); setLocal(value); }}
      onBlur={() => {
        setFocused(false);
        if (local !== value) onCommit(local);
      }}
      rows={rows}
      placeholder={placeholder}
      className={`${FIELD} resize-none ${className}`}
    />
  );
}

// ─── Bullet list editor ──────────────────────────────────────────

function BulletListEditor({
  bullets,
  onChange,
}: {
  bullets: string[];
  onChange: (b: string[]) => void;
}) {
  const update = (i: number, val: string) => {
    const next = [...bullets];
    next[i] = val;
    onChange(next);
  };

  const remove = (i: number) => {
    onChange(bullets.filter((_, idx) => idx !== i));
  };

  const add = () => {
    onChange([...bullets, ""]);
  };

  return (
    <div className="space-y-2">
      {bullets.map((b, i) => (
        <div key={i} className="flex items-center gap-1.5 group">
          <GripVertical className="w-3 h-3 text-ink-muted/40 shrink-0 cursor-grab" />
          <input
            value={b}
            onChange={(e) => update(i, e.target.value)}
            onBlur={() => onChange(bullets)} // trigger save on blur
            className={`flex-1 ${FIELD_SM}`}
            placeholder={`Point ${i + 1}`}
          />
          <button
            onClick={() => remove(i)}
            className="opacity-0 group-hover:opacity-100 text-ink-muted hover:text-coral p-1 transition"
          >
            <Trash2 className="w-3 h-3" />
          </button>
        </div>
      ))}
      <button
        onClick={add}
        className="flex items-center gap-1.5 text-[12px] text-electric hover:text-electric/80 mt-1"
      >
        <Plus className="w-3 h-3" /> Add bullet
      </button>
    </div>
  );
}

// ─── Stat block editor ───────────────────────────────────────────

function StatBlockEditor({
  blocks,
  onChange,
}: {
  blocks: { value: string; label: string }[];
  onChange: (b: { value: string; label: string }[]) => void;
}) {
  const update = (i: number, field: "value" | "label", val: string) => {
    const next = [...blocks];
    next[i] = { ...next[i], [field]: val };
    onChange(next);
  };

  const remove = (i: number) => {
    onChange(blocks.filter((_, idx) => idx !== i));
  };

  const add = () => {
    onChange([...blocks, { value: "", label: "" }]);
  };

  return (
    <div className="space-y-3">
      {blocks.map((b, i) => (
        <div key={i} className="bg-surface-deep rounded-md p-3 group relative">
          <button
            onClick={() => remove(i)}
            className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 text-ink-muted hover:text-coral transition"
          >
            <Trash2 className="w-3 h-3" />
          </button>
          <input
            value={b.value}
            onChange={(e) => update(i, "value", e.target.value)}
            placeholder="42M"
            className="w-full bg-transparent text-[18px] font-mono text-ink outline-none"
          />
          <input
            value={b.label}
            onChange={(e) => update(i, "label", e.target.value)}
            placeholder="Label"
            className="w-full bg-transparent text-[12px] text-ink-muted outline-none mt-1"
          />
        </div>
      ))}
      {blocks.length < 4 && (
        <button
          onClick={add}
          className="flex items-center gap-1.5 text-[12px] text-electric hover:text-electric/80"
        >
          <Plus className="w-3 h-3" /> Add metric
        </button>
      )}
    </div>
  );
}

// ─── Team editor ─────────────────────────────────────────────────

function TeamEditor({
  members,
  onChange,
}: {
  members: { name: string; role: string; bio?: string; initials: string; accent: string }[];
  onChange: (m: any[]) => void;
}) {
  const update = (i: number, field: string, val: string) => {
    const next = [...members];
    next[i] = { ...next[i], [field]: val };
    // Auto-generate initials from name
    if (field === "name") {
      const words = val.trim().split(/\s+/);
      next[i].initials = words.map((w) => w[0]?.toUpperCase() || "").join("").slice(0, 2);
    }
    onChange(next);
  };

  const remove = (i: number) => onChange(members.filter((_, idx) => idx !== i));

  const add = () => {
    const colors = ["#2D5BE3", "#6B3FA0", "#E8A020", "#2D7D5B", "#E84545"];
    onChange([...members, { name: "", role: "", initials: "?", accent: colors[members.length % colors.length] }]);
  };

  return (
    <div className="space-y-3">
      {members.map((m, i) => (
        <div key={i} className="bg-surface-deep rounded-md p-3 group relative">
          <button
            onClick={() => remove(i)}
            className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 text-ink-muted hover:text-coral transition"
          >
            <Trash2 className="w-3 h-3" />
          </button>
          <div className="flex items-center gap-3 mb-2">
            <div
              className="w-8 h-8 rounded-full flex items-center justify-center text-white text-[11px] font-medium shrink-0"
              style={{ background: m.accent }}
            >
              {m.initials}
            </div>
            <input
              value={m.name}
              onChange={(e) => update(i, "name", e.target.value)}
              placeholder="Full name"
              className="flex-1 bg-transparent text-[13px] text-ink outline-none font-medium"
            />
          </div>
          <input
            value={m.role}
            onChange={(e) => update(i, "role", e.target.value)}
            placeholder="Role · ex-Company"
            className="w-full bg-transparent text-[12px] text-ink-muted outline-none"
          />
        </div>
      ))}
      {members.length < 6 && (
        <button
          onClick={add}
          className="flex items-center gap-1.5 text-[12px] text-electric hover:text-electric/80"
        >
          <Plus className="w-3 h-3" /> Add member
        </button>
      )}
    </div>
  );
}

// ─── Image section ───────────────────────────────────────────────

function ImageSectionInner({
  projectId,
  slideIndex,
  slide,
}: {
  projectId: string;
  slideIndex: number;
  slide: SlideDTO;
}) {
  const imageGen = useImageGenerate(projectId);
  const [prompt, setPrompt] = useState((slide as any).imageHint ?? "");

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <input
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Describe the image you want…"
          className={`flex-1 ${FIELD_SM}`}
        />
        <button
          onClick={() => {
            if (prompt.trim()) {
              imageGen.mutate({ slideNo: slideIndex, prompt: prompt.trim() });
            }
          }}
          disabled={imageGen.isPending || !prompt.trim()}
          className="shrink-0 flex items-center gap-1 bg-violet text-white text-[11px] px-2.5 py-2 rounded-md hover:bg-violet/90 disabled:opacity-40 transition"
        >
          {imageGen.isPending ? <Loader2 className="w-3 h-3 animate-spin" /> : <Sparkles className="w-3 h-3" />}
          Generate
        </button>
      </div>
      <button className="flex items-center gap-1.5 text-[12px] text-ink-muted hover:text-ink">
        <Image className="w-3 h-3" /> Or upload an image
      </button>
    </div>
  );
}

// ─── Chart data editor ───────────────────────────────────────────
// Edits the slide's chart.data points (label + value). The engine reads these
// directly (chart.data → chart_data) and picks the best chart STYLE for the
// data automatically, so there's no fake "chart type" dropdown here.

function ChartEditor({
  chart,
  onChange,
}: {
  chart: any;
  onChange: (c: any) => void;
}) {
  const base = chart && typeof chart === "object" ? chart : {};
  const points: any[] = Array.isArray(base.data) ? base.data : [];

  const labelKey = (p: any) => (p && p.label == null && p.name != null ? "name" : "label");
  const getLabel = (p: any) => (p?.label ?? p?.name ?? "");

  const update = (i: number, field: "label" | "value", val: string) => {
    const next = points.map((p, idx) => {
      if (idx !== i) return p;
      if (field === "label") return { ...p, [labelKey(p)]: val };
      return { ...p, value: val };
    });
    onChange({ ...base, data: next });
  };

  const remove = (i: number) => onChange({ ...base, data: points.filter((_, idx) => idx !== i) });
  const add = () => onChange({ ...base, data: [...points, { label: "", value: "" }] });

  return (
    <div className="space-y-2">
      {points.length > 0 && (
        <div className="flex items-center gap-1.5 px-1">
          <span className="flex-1 text-[10px] uppercase tracking-wider text-ink-muted">Label</span>
          <span className="w-24 text-[10px] uppercase tracking-wider text-ink-muted">Value</span>
          <span className="w-6" />
        </div>
      )}
      {points.map((p, i) => (
        <div key={i} className="flex items-center gap-1.5 group">
          <input
            value={getLabel(p)}
            onChange={(e) => update(i, "label", e.target.value)}
            placeholder={`Point ${i + 1}`}
            className={`flex-1 ${FIELD_SM}`}
          />
          <input
            value={String(p?.value ?? "")}
            onChange={(e) => update(i, "value", e.target.value)}
            inputMode="decimal"
            placeholder="0"
            className={`w-24 font-mono ${FIELD_SM}`}
          />
          <button
            onClick={() => remove(i)}
            className="opacity-0 group-hover:opacity-100 text-ink-muted hover:text-coral p-1 transition"
          >
            <Trash2 className="w-3 h-3" />
          </button>
        </div>
      ))}
      <button
        onClick={add}
        className="flex items-center gap-1.5 text-[12px] text-electric hover:text-electric/80 mt-1"
      >
        <Plus className="w-3 h-3" /> Add data point
      </button>
      <p className="text-[11px] text-ink-muted leading-relaxed pt-1">
        The engine picks the best chart style for your data automatically.
      </p>
    </div>
  );
}

// ─── Layout → field mapping ──────────────────────────────────────

function hasField(layout: SlideLayout, field: string): boolean {
  const map: Record<string, string[]> = {
    "title-only": ["subheadline"],
    "bullet-points": ["bullets"],
    "two-column": ["body", "bullets"],
    "stat-hero": ["subheadline", "stat_blocks"],
    "grid-3": ["stat_blocks"],
    "chart-focus": ["subheadline"],
    "image-full": ["subheadline", "image"],
    "quote": [],
    "comparison": [],
    "timeline": [],
    "team": [],
    "table": [],
  };
  return (map[layout] ?? []).includes(field);
}

/**
 * Show an editor for a field when the slide ACTUALLY has that content — not just
 * when a hardcoded layout map allows it. The premium renderer surfaces far more
 * content than the old layout map covered (e.g. bullets on a diagram/process
 * slide), so presence-based gating keeps every visible element editable.
 */
function showField(slide: SlideDTO, field: string): boolean {
  const v = (slide as any)[field];
  const present = Array.isArray(v)
    ? v.length > 0
    : typeof v === "string"
      ? v.trim().length > 0
      : v != null;
  return present || hasField(slide.layout, field);
}
