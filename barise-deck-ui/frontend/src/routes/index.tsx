import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight, Plus, MoreHorizontal, Paperclip, Sparkles,
  Send, X, FileText, Loader2, CheckCircle2, Circle, Radio,
} from "lucide-react";
import { api } from "@/lib/api";
import { useProjects } from "@/hooks/useApi";

const decks = [
  { id: "demo", title: "Barise — Series A Pitch", updated: "2h ago", slides: 12, signal: "hot", views: 42, accent: "from-electric-soft to-transparent" },
  { id: "seed-memo", title: "Seed Memo · v3", updated: "yesterday", slides: 9, signal: "engaged", views: 18, accent: "from-amber/30 to-transparent" },
  { id: "investor-update", title: "Q2 Investor Update", updated: "3 days ago", slides: 7, signal: "viewed", views: 6, accent: "from-ink/10 to-transparent" },
];
const signalLabel: Record<string, string> = {
  hot: "🔥 Hot lead viewing", engaged: "Engaged readers", viewed: "Quiet this week",
};

const AUDIENCES = ["Seed VC", "Series A", "Angel", "Strategic"];

const EXAMPLES = [
  "We're building an AI copilot for founders raising money. 340 founders, 82% match rate, $1.5M seed to reach $50K MRR…",
  "B2B SaaS for restaurant ops. $18K MRR growing 22% MoM. Raising $2M seed from food-tech angels…",
  "Climate-tech: turning industrial waste heat into power. Pilot with Tata Steel signed. Raising Series A, $8M, 18-month runway…",
];

// Live signal detection — what does the prompt cover?
function readSignals(p: string) {
  const t = p.toLowerCase();
  return [
    { key: "stage",    label: "Stage",    hit: /pre-?seed|seed|series\s?[a-d]|angel|bridge|round/.test(t) },
    { key: "ask",      label: "Ask size", hit: /\$|usd|inr|cr\b|crore|million|m\b|k\b|raise|raising/.test(t) },
    { key: "traction", label: "Traction", hit: /mrr|arr|users|customers|revenue|growth|paying|pilot|signed|retention/.test(t) },
    { key: "market",   label: "Market",   hit: /market|tam|sam|industry|sector|b2b|b2c|enterprise|smb|consumer/.test(t) },
  ];
}

function wordFlavor(n: number): { label: string; tone: string } {
  if (n === 0) return { label: "", tone: "" };
  if (n < 12)  return { label: "keep going", tone: "text-ink-muted" };
  if (n < 40)  return { label: "punchy", tone: "text-sage" };
  if (n < 90)  return { label: "good shape", tone: "text-electric" };
  if (n < 160) return { label: "getting long", tone: "text-amber" };
  return { label: "Barise will compress this", tone: "text-coral" };
}

function detectGaps(prompt: string) {
  const sigs = readSignals(prompt);
  const missing = sigs.filter((s) => !s.hit);
  const chipMap: Record<string, string[]> = {
    stage: ["Pre-seed", "Seed", "Series A", "Series B"],
    ask: ["$500K", "$1.5M", "$3M", "$8M+"],
    traction: ["Pre-revenue", "Paid pilots", "MRR growing", "Profitable"],
    market: ["B2B SaaS", "Consumer", "Enterprise", "Marketplace"],
  };
  return missing.slice(0, 2).map((m) => ({
    key: m.key,
    q: `What's your ${m.label.toLowerCase()}?`,
    chips: chipMap[m.key] ?? [],
  }));
}

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Barise — AI pitch decks for founders raising money" },
      { name: "description", content: "Dictate your company. Barise drafts the deck and tells you which investors are leaning in." },
      { property: "og:title", content: "Barise — AI pitch decks for founders raising money" },
      { property: "og:description", content: "Build the deck. Watch the room. Close the round." },
    ],
  }),
  component: Home,
});

type Phase = "idle" | "asking" | "generating";

function Home() {
  const navigate = useNavigate();
  const [prompt, setPrompt] = useState("");
  const [audience, setAudience] = useState("Seed VC");
  const [files, setFiles] = useState<File[]>([]);
  const [phase, setPhase] = useState<Phase>("idle");
  const [gaps, setGaps] = useState<{ key: string; q: string; chips: string[] }[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [exampleIdx, setExampleIdx] = useState(0);
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);

  // Rotating placeholder
  useEffect(() => {
    const t = setInterval(() => setExampleIdx((i) => (i + 1) % EXAMPLES.length), 4200);
    return () => clearInterval(t);
  }, []);

  const signals = readSignals(prompt);
  const wordCount = prompt.trim() ? prompt.trim().split(/\s+/).length : 0;
  const flavor = wordFlavor(wordCount);

  function onAttach(list: FileList | null) {
    if (!list) return;
    setFiles((f) => [...f, ...Array.from(list)].slice(0, 5));
    if (fileRef.current) fileRef.current.value = "";
  }

  function submit() {
    const v = prompt.trim();
    if (!v) return;
    if (phase === "idle") {
      const detected = detectGaps(v);
      if (detected.length > 0) { setGaps(detected); setPhase("asking"); return; }
    }
    setPhase("generating");
    
    // Call real V4 generate API — PREMIUM mode only
    api.generate({
      mode: "premium",
      input_method: "prompt",
      premium_prompt_input: {
        prompt: v,
        slide_count: 12,
        writing_style: "yc_crisp",
        generate_images: true,
        generate_notes: true,
      },
    }).then((res) => {
      // Store the project ID and navigate — the editor will poll until slides are ready
      localStorage.setItem("barise_generating_project", res.project_id);
      navigate({ to: "/editor/$projectId", params: { projectId: res.project_id } });
    }).catch((err) => {
      console.error("Generation failed, loading demo:", err);
      setPhase("idle");
      // Show error state instead of silently going to demo
      alert("Generation failed — check that the backend is running. Error: " + (err.message || err));
    });
  }

  return (
    <div className="min-h-screen surface-grain relative">
      {/* Ambient atmospheric mesh — barely visible color washes */}
      <div className="fixed inset-0 pointer-events-none surface-mesh opacity-70" />

      {/* Live war-room pulse strip — replaces corner link */}
      <Link
        to="/analytics/$deckId"
        params={{ deckId: "demo" }}
        className="relative block bg-ink text-canvas/90 hover:text-canvas group transition overflow-hidden"
      >
        {/* Subtle animated gradient in the dark strip */}
        <div className="absolute inset-0 bg-gradient-to-r from-electric/5 via-transparent to-violet/5 pointer-events-none" />
        <div className="relative max-w-6xl mx-auto px-10 py-2.5 flex items-center gap-3 text-[12px]">
          <span className="relative flex h-2 w-2 shrink-0">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-amber" />
          </span>
          <span className="font-medium">2 investors reading your decks right now</span>
          <span className="text-canvas/40">·</span>
          <span className="hidden sm:inline">14 new leads this week</span>
          <span className="text-canvas/40 hidden sm:inline">·</span>
          <span className="hidden md:inline">Avg dwell up 38%</span>
          <div className="flex-1" />
          <span className="inline-flex items-center gap-1 font-medium">
            Open the war room <ArrowRight className="w-3 h-3 group-hover:translate-x-1 transition" />
          </span>
        </div>
      </Link>

      <header className="px-10 py-6 flex items-center justify-between max-w-6xl mx-auto">
        <div className="flex items-baseline gap-2">
          <div className="font-display text-[22px] tracking-tight">Barise</div>
          <div className="text-[10px] uppercase tracking-[0.2em] text-ink-muted">pitch desk</div>
        </div>
        <div className="text-ui-xs">Demo · v0</div>
      </header>

      <main className="relative px-10 pb-24 max-w-5xl mx-auto">
        <div className="text-ui-xs mb-4">Pitch intelligence · for founders</div>
        <h1 className="text-display-xl text-ink max-w-3xl leading-[1.02]">
          Build the deck.<br />
          <span className="italic text-gradient-electric">Watch the room.</span><br />
          Close the round.
        </h1>
        <p className="mt-6 text-ui-lg text-ink-secondary max-w-xl">
          Dictate your company in plain English. Barise drafts the deck,
          flags weak claims, and tells you who's leaning in.
        </p>

        {/* ── DICTATION MEMO ── */}
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); onAttach(e.dataTransfer.files); }}
          className={`mt-10 relative bg-canvas border rounded-[2px] shadow-card transition ${
            dragging ? "border-electric ring-4 ring-electric/15" : "border-ink/15"
          }`}
          style={{ borderTopWidth: 4, borderTopColor: "var(--ink)" }}
        >
          {/* Letterhead */}
          <div className="px-6 pt-5 pb-4 border-b border-dashed border-ink/15 flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-3">
              <div className="font-display text-[18px] leading-none">
                Barise <span className="text-ink-muted font-sans text-[11px] tracking-[0.25em] uppercase ml-1">memo · 001</span>
              </div>
              <span className="text-ink-muted text-[11px]">— dictate your pitch</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-[10px] tracking-[0.2em] uppercase text-ink-muted">For:</span>
              {AUDIENCES.map((a) => (
                <button
                  key={a}
                  onClick={() => setAudience(a)}
                  className={`text-[11px] px-2.5 py-1 rounded-full border transition ${
                    audience === a
                      ? "bg-ink text-canvas border-ink"
                      : "bg-transparent text-ink-secondary border-ink/15 hover:border-ink/40"
                  }`}
                >{a}</button>
              ))}
            </div>
          </div>

          {/* Body: textarea + live signals rail */}
          <div className="grid md:grid-cols-[1fr_180px]">
            <div className="relative px-6 pt-5 pb-3">
              {/* Faux serif drop cap when empty */}
              {!prompt && (
                <div className="pointer-events-none absolute inset-0 px-6 pt-5">
                  <span className="font-display text-[64px] leading-none float-left mr-3 -mt-2 text-ink/10 select-none">"</span>
                  <span className="font-display italic text-[18px] text-ink-muted/60 leading-snug block">
                    {EXAMPLES[exampleIdx]}
                  </span>
                </div>
              )}
              <textarea
                ref={taRef}
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                disabled={phase === "generating"}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); submit(); }
                }}
                rows={5}
                className="relative w-full bg-transparent text-ink text-[16px] leading-[1.65] outline-none resize-none disabled:opacity-50 font-sans"
              />

              {files.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {files.map((f, i) => (
                    <div key={i} className="inline-flex items-center gap-2 bg-surface rounded-sm pl-2.5 pr-1.5 py-1 text-[12px] text-ink border border-border">
                      <FileText className="w-3 h-3 text-ink-secondary" />
                      <span className="truncate max-w-[160px]">{f.name}</span>
                      <button onClick={() => setFiles(files.filter((_, j) => j !== i))} className="text-ink-muted hover:text-ink p-0.5">
                        <X className="w-3 h-3" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Right rail: Barise is reading… */}
            <div className="border-t md:border-t-0 md:border-l border-dashed border-ink/15 px-5 py-5 bg-surface/40">
              <div className="flex items-center gap-1.5 text-[10px] tracking-[0.2em] uppercase text-violet mb-3">
                <Radio className="w-3 h-3" /> Barise reads
              </div>
              <ul className="space-y-2">
                {signals.map((s) => (
                  <li key={s.key} className="flex items-center gap-2 text-[12px]">
                    {s.hit ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-sage shrink-0" />
                    ) : (
                      <Circle className="w-3.5 h-3.5 text-ink-muted/40 shrink-0" />
                    )}
                    <span className={s.hit ? "text-ink" : "text-ink-muted"}>{s.label}</span>
                  </li>
                ))}
              </ul>
              {wordCount > 0 && (
                <div className="mt-5 pt-4 border-t border-dashed border-ink/10">
                  <div className="font-mono text-[18px] text-ink">{wordCount}</div>
                  <div className={`text-[11px] mt-0.5 ${flavor.tone}`}>{flavor.label}</div>
                </div>
              )}
            </div>
          </div>

          {/* AI follow-up questions — inline conversation */}
          {phase === "asking" && (
            <div className="mx-6 mb-4 bg-violet-soft/50 border-l-2 border-violet rounded-r-sm p-4 space-y-4">
              <div className="text-[10px] tracking-[0.2em] uppercase text-violet flex items-center gap-1.5">
                <Sparkles className="w-3 h-3" /> Two quick things before I draft
              </div>
              {gaps.map((g) => (
                <div key={g.key}>
                  <div className="font-display italic text-[15px] text-ink">{g.q}</div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {g.chips.map((c) => {
                      const active = answers[g.key] === c;
                      return (
                        <button
                          key={c}
                          onClick={() => setAnswers((a) => ({ ...a, [g.key]: c }))}
                          className={`text-[12px] px-3 py-1 rounded-full border transition ${
                            active ? "bg-violet text-white border-violet"
                                   : "bg-canvas border-ink/15 text-ink-secondary hover:border-violet/60 hover:text-ink"
                          }`}
                        >{c}</button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Footer bar */}
          <div className="px-4 py-3 border-t border-ink/15 flex items-center gap-2 bg-surface-deep/30">
            <button
              onClick={() => fileRef.current?.click()}
              disabled={phase === "generating"}
              className="inline-flex items-center gap-1.5 text-[12px] text-ink-secondary hover:text-ink px-2.5 py-1.5 rounded-sm hover:bg-canvas transition"
            >
              <Paperclip className="w-3.5 h-3.5" /> Attach memo, deck, or notes
            </button>
            <input ref={fileRef} type="file" multiple hidden onChange={(e) => onAttach(e.target.files)} accept=".pdf,.doc,.docx,.txt,.md,.png,.jpg,.jpeg" />

            <div className="flex-1" />

            <div className="hidden sm:flex items-center gap-1.5 text-[10px] text-ink-muted tracking-wider uppercase pr-3">
              <kbd className="px-1.5 py-0.5 bg-canvas border border-border rounded-sm font-mono">⌘</kbd>
              <kbd className="px-1.5 py-0.5 bg-canvas border border-border rounded-sm font-mono">↵</kbd>
              to dictate
            </div>
            <button
              onClick={submit}
              disabled={!prompt.trim() || phase === "generating"}
              className="inline-flex items-center gap-2 bg-ink text-canvas text-[13px] font-medium pl-4 pr-2 py-2 rounded-sm hover:bg-ink/90 disabled:opacity-30 disabled:cursor-not-allowed transition group"
            >
              {phase === "generating" ? (
                <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Drafting<span className="caret-blink">…</span></>
              ) : phase === "asking" ? (
                <>Generate deck <span className="bg-canvas/15 rounded-sm p-1 -my-1"><ArrowRight className="w-3 h-3" /></span></>
              ) : (
                <>Build the deck <span className="bg-canvas/15 rounded-sm p-1 -my-1"><Send className="w-3 h-3" /></span></>
              )}
            </button>
          </div>

          {dragging && (
            <div className="absolute inset-0 bg-electric-soft/80 backdrop-blur-sm flex items-center justify-center pointer-events-none rounded-[2px]">
              <div className="font-display italic text-electric text-[20px]">Drop it in</div>
            </div>
          )}
        </div>

        {/* Stats strip — with decorative rings */}
        <div className="mt-16 grid grid-cols-2 sm:grid-cols-4 gap-6 max-w-3xl stagger-children">
          {[
            ["340", "founders"],
            ["82%", "match rate"],
            ["₹2.1Cr", "raised via Barise"],
            ["14", "leads this week"],
          ].map(([v, l]) => (
            <div key={l} className="border-t border-border pt-3 relative deco-rings">
              <div className="font-mono text-[22px] text-ink stat-gradient">{v}</div>
              <div className="text-ui-xs mt-1">{l}</div>
            </div>
          ))}
        </div>

        {/* Your decks */}
        <section className="mt-24">
          <div className="flex items-end justify-between border-b border-border pb-3 mb-6">
            <div>
              <div className="text-ui-xs">Your decks</div>
              <h2 className="font-display text-display-md mt-1">Pick up where you left off</h2>
            </div>
            <Link
              to="/editor/$projectId"
              params={{ projectId: "new" }}
              className="hidden sm:inline-flex items-center gap-1.5 text-[13px] font-medium text-ink hover:text-electric transition"
            >
              <Plus className="w-3.5 h-3.5" /> Blank deck
            </Link>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 stagger-children">
            {decks.map((d) => (
              <Link
                key={d.id}
                to="/editor/$projectId"
                params={{ projectId: d.id }}
                className="card-interactive group relative bg-canvas border border-border rounded-xl overflow-hidden"
              >
                <div className={`aspect-[16/10] relative bg-gradient-to-br ${d.accent} border-b border-border`}>
                  {/* Subtle noise texture on card thumbnail */}
                  <div className="absolute inset-0 noise-overlay" />
                  <div className="absolute inset-0 p-4 flex flex-col justify-between">
                    <div className="text-[10px] tracking-wider uppercase text-ink-secondary">{d.slides} slides</div>
                    <div className="font-display text-[15px] leading-tight text-ink line-clamp-2">{d.title}</div>
                  </div>
                  <button
                    onClick={(e) => { e.preventDefault(); e.stopPropagation(); }}
                    className="absolute top-2 right-2 w-7 h-7 rounded-md bg-canvas/70 backdrop-blur opacity-0 group-hover:opacity-100 transition flex items-center justify-center hover:bg-canvas"
                    aria-label="More options"
                  >
                    <MoreHorizontal className="w-3.5 h-3.5" />
                  </button>
                </div>
                <div className="p-3 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-[13px] text-ink font-medium truncate">{d.title.split("·")[0].trim()}</div>
                    <div className="text-ui-xs mt-0.5">Edited {d.updated}</div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.preventDefault(); e.stopPropagation();
                      navigate({ to: "/analytics/$deckId", params: { deckId: d.id } });
                    }}
                    className="text-[11px] text-ink-secondary hover:text-electric whitespace-nowrap shrink-0"
                  >
                    {d.views} views →
                  </button>
                </div>
                <div className="px-3 pb-3 -mt-1 text-[11px] text-ink-secondary">{signalLabel[d.signal]}</div>
              </Link>
            ))}

            <Link
              to="/editor/$projectId"
              params={{ projectId: "new" }}
              className="group border border-dashed border-border rounded-xl flex flex-col items-center justify-center min-h-[220px] hover:border-electric/40 hover:bg-electric-soft/30 transition-all duration-200 text-ink-secondary hover:text-ink"
            >
              <div className="w-10 h-10 rounded-full border border-current flex items-center justify-center group-hover:scale-110 group-hover:shadow-electric transition-all duration-200">
                <Plus className="w-4 h-4" />
              </div>
              <div className="mt-3 text-[13px] font-medium">New deck</div>
              <div className="text-ui-xs mt-1">Start from a blank canvas</div>
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}
