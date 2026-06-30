/**
 * Copilot Panel — AI-powered deck coaching and editing assistant.
 *
 * This is the real deal:
 * - Watches the active slide and generates contextual suggestions
 * - Calls the backend AI for rewrites, critiques, and improvements
 * - Actually applies changes to the slide when the user confirms
 * - Understands deck flow (slide position, narrative arc, missing beats)
 */

import { useMemo, useState, useRef, useEffect, useCallback } from "react";
import { useEditor } from "@/stores/editorStore";
import { useParams } from "@tanstack/react-router";
import { api } from "@/lib/api";
import {
  Sparkles, Send, Minimize2, Zap, X, Check, Loader2,
  AlertTriangle, TrendingUp, ArrowRight,
} from "lucide-react";
import type { SlideDTO } from "@/mocks/data";

// ─── Types ───────────────────────────────────────────────────────

export interface CopilotMessage {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
  streaming?: boolean;
  action?: PendingAction | null;
}

interface PendingAction {
  type: "apply_rewrite";
  changes: Record<string, any>;   // one or more fields the AI rewrote
  applied?: boolean;
}

interface Suggestion {
  key: string;
  severity: "warning" | "tip" | "boost";
  title: string;
  body: string;
  action: string;
  prompt: string; // what to send to AI when "Fix" is clicked
}

// ─── Suggestion engine (local, fast) ─────────────────────────────

function buildSuggestions(slide: SlideDTO, slideIndex: number, totalSlides: number): Suggestion[] {
  const out: Suggestion[] = [];
  const headline = slide.headline || "";
  const wc = headline.trim().split(/\s+/).length;

  // Headline too long
  if (wc > 8) {
    out.push({
      key: "headline-long",
      severity: "warning",
      title: `Headline is ${wc} words — too long`,
      body: "Investors scan in under 3 seconds. Aim for 5–6 words with an active verb.",
      action: "Shorten it",
      prompt: `Rewrite this headline to be 5-6 words, punchy, with an active verb: "${headline}"`,
    });
  }

  // Headline too vague (no numbers, no specifics)
  if (wc > 0 && !/\d/.test(headline) && slideIndex > 0 && slideIndex < totalSlides - 1) {
    const hasStats = (slide.stat_blocks?.length ?? 0) > 0;
    if (!hasStats) {
      out.push({
        key: "headline-vague",
        severity: "tip",
        title: "Headline has no specifics",
        body: "Add a number, a name, or a concrete claim. 'Growing fast' → '$2M ARR, 3× YoY'.",
        action: "Make it specific",
        prompt: `Make this headline more specific with a number or concrete claim: "${headline}". Context: this is slide ${slideIndex + 1} of a pitch deck.`,
      });
    }
  }

  // Too many bullets
  const bullets = slide.bullets ?? [];
  if (bullets.length > 4) {
    out.push({
      key: "too-many-bullets",
      severity: "warning",
      title: `${bullets.length} bullets is too many`,
      body: "Three points land. Five become a list nobody reads. Pick the strongest three.",
      action: "Trim to 3",
      prompt: `Pick the 3 strongest bullets from this list and rewrite them to be punchier (each under 12 words):\n${bullets.map((b, i) => `${i + 1}. ${b}`).join("\n")}`,
    });
  }

  // No evidence on a content slide
  if (
    slideIndex > 0 &&
    slideIndex < totalSlides - 1 &&
    !slide.stat_blocks?.length &&
    !slide.chart &&
    !slide.quote &&
    bullets.length === 0 &&
    !slide.body
  ) {
    out.push({
      key: "empty-slide",
      severity: "warning",
      title: "This slide has no content",
      body: "Add bullets, a stat, or a quote. Empty slides lose attention.",
      action: "Draft content",
      prompt: `Generate 3-4 compelling bullet points for a pitch deck slide titled "${headline}" at position ${slideIndex + 1}/${totalSlides}. Make them specific and evidence-based.`,
    });
  }

  // Opening slide could be stronger
  if (slideIndex === 0 && wc > 0 && !headline.includes("?") && wc < 4) {
    out.push({
      key: "opener-weak",
      severity: "boost",
      title: "Your opener could hit harder",
      body: "The title slide sets the energy. Consider a bold claim or a question that hooks.",
      action: "Strengthen it",
      prompt: `Rewrite this title slide headline to be a bold, memorable opener for a pitch deck: "${headline}"`,
    });
  }

  // Last slide missing CTA
  if (slideIndex === totalSlides - 1 && !headline.toLowerCase().includes("ask") && !headline.toLowerCase().includes("raise") && !headline.toLowerCase().includes("let")) {
    out.push({
      key: "missing-cta",
      severity: "tip",
      title: "Closing slide — where's the ask?",
      body: "End with a clear call to action: what you're raising, the timeline, how to reach you.",
      action: "Add the ask",
      prompt: `Rewrite this closing slide headline to include a clear fundraising ask or call-to-action: "${headline}"`,
    });
  }

  return out;
}

// ─── Quick actions ───────────────────────────────────────────────

const QUICK_ACTIONS = [
  { label: "Rewrite (investor-grade)", prompt: (s: SlideDTO) => `Rewrite this slide for a top-tier VC audience. Tighten the headline to 5-6 words with an active verb, and make every bullet specific, outcome-led and evidence-based. Return the rewritten headline and bullets as changes. Current — headline: "${s.headline}", bullets: ${JSON.stringify(s.bullets ?? [])}.` },
  { label: "Make it shorter", prompt: (s: SlideDTO) => `Cut this slide down hard. Headline to 5-6 words; at most 3 bullets, each under 10 words, filler removed. Return the trimmed headline and bullets as changes. Current — headline: "${s.headline}", bullets: ${JSON.stringify(s.bullets ?? [])}.` },
  { label: "Investor style", prompt: (s: SlideDTO) => `Rewrite this slide in the language investors respond to — traction, outcomes, concrete numbers, no hype. Sharpen the headline and bullets and return them as changes. Context: slide "${s.headline}", content ${JSON.stringify({ bullets: s.bullets, body: s.body })}.` },
  { label: "Executive tone", prompt: (s: SlideDTO) => `Rewrite this slide in a confident executive tone — declarative, concise, no hedging words ("maybe", "we think"). Return the rewritten headline and bullets as changes. Current — headline: "${s.headline}", bullets: ${JSON.stringify(s.bullets ?? [])}.` },
  { label: "Add a stat", prompt: (s: SlideDTO) => `Suggest one specific, believable metric or data point that would strengthen a pitch deck slide titled "${s.headline}". Return it as a stat_blocks change: value + label.` },
  { label: "Critique this slide", prompt: (s: SlideDTO) => `You are a pitch deck coach. Critique this slide honestly. Title: "${s.headline}". Content: ${JSON.stringify({ bullets: s.bullets, body: s.body, stats: s.stat_blocks })}. What's weak? What would a top-tier VC think?` },
  { label: "Fix the flow", prompt: (_s: SlideDTO, _i: number, all: SlideDTO[]) => `Here are my pitch deck slide titles in order:\n${all.map((sl, i) => `${i + 1}. ${sl.headline}`).join("\n")}\n\nDoes the narrative flow make sense? What should be reordered? What's missing?` },
];

// ─── Component ───────────────────────────────────────────────────

export function CopilotPanel() {
  const {
    slides, activeIndex, copilotOpen, toggleCopilot, updateSlide,
  } = useEditor();
  const params = useParams({ from: "/editor/$projectId" });
  const projectId = params.projectId;
  const slide = slides[activeIndex];

  const [messages, setMessages] = useState<CopilotMessage[]>([
    {
      id: "seed",
      role: "assistant",
      text: "I'm watching your deck. I'll flag weak headlines, missing evidence, and flow breaks. Ask me anything or hit a quick action below.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [dismissedKeys, setDismissedKeys] = useState<Set<string>>(new Set());
  const threadRef = useRef<HTMLDivElement>(null);

  // Auto-scroll on new messages
  useEffect(() => {
    threadRef.current?.scrollTo({ top: threadRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  // Build suggestions for current slide
  const suggestions = useMemo(
    () =>
      slide
        ? buildSuggestions(slide, activeIndex, slides.length).filter(
            (s) => !dismissedKeys.has(`${activeIndex}:${s.key}`),
          )
        : [],
    [slide, activeIndex, slides.length, dismissedKeys],
  );

  // ─── AI call (real backend) ─────────────────────────────────

  const callAI = useCallback(
    async (userPrompt: string) => {
      const userId = `u${Date.now()}`;
      setMessages((prev) => [...prev, { id: userId, role: "user", text: userPrompt }]);

      const replyId = `a${Date.now()}`;
      setMessages((prev) => [...prev, { id: replyId, role: "assistant", text: "", streaming: true }]);
      setLoading(true);

      try {
        // Call the real AI edit endpoint
        const response = await api.aiEdit({
          element_type: "slide_copilot",
          current_props: {
            headline: slide?.headline,
            bullets: slide?.bullets,
            body: slide?.body,
            stat_blocks: slide?.stat_blocks,
            layout: slide?.layout,
            slide_index: activeIndex,
            total_slides: slides.length,
            deck_titles: slides.map((s) => s.headline),
          },
          prompt: userPrompt,
        });

        // Parse response — AI returns new_props with the response
        const aiText = response.new_props?.response || response.new_props?.text || JSON.stringify(response.new_props);
        const suggestedChanges = response.new_props?.changes;

        // Build action from ANY structured field changes the AI returned
        // (headline, subheadline, bullets, stat_blocks). Keep only fields that
        // actually differ from the current slide.
        let action: PendingAction | null = null;
        if (suggestedChanges && typeof suggestedChanges === "object") {
          const diff: Record<string, any> = {};
          for (const [k, v] of Object.entries(suggestedChanges)) {
            if (v == null) continue;
            if (JSON.stringify(v) !== JSON.stringify((slide as any)?.[k])) diff[k] = v;
          }
          if (Object.keys(diff).length > 0) {
            action = { type: "apply_rewrite", changes: diff };
          }
        }

        // Simulate streaming (reveal in chunks for nice UX)
        let i = 0;
        const reveal = () => {
          i += 3;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === replyId
                ? { ...m, text: aiText.slice(0, i), streaming: i < aiText.length, action: i >= aiText.length ? action : undefined }
                : m,
            ),
          );
          if (i < aiText.length) setTimeout(reveal, 12);
        };
        reveal();
      } catch (err: any) {
        // Fallback: generate a helpful local response if backend is down
        const fallbackText = generateLocalFallback(userPrompt, slide);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === replyId ? { ...m, text: fallbackText, streaming: false } : m,
          ),
        );
      } finally {
        setLoading(false);
      }
    },
    [slide, activeIndex, slides],
  );

  // ─── Apply action (actually changes the slide) ──────────────

  const applyAction = useCallback(
    (msgId: string) => {
      const msg = messages.find((m) => m.id === msgId);
      if (!msg?.action || msg.action.applied) return;

      const { changes } = msg.action;
      // Apply ALL changed fields at once — through the unified store + API path,
      // so the canvas (premium render) and the export update identically.
      updateSlide(activeIndex, changes as any);
      api.patchSlide(projectId, activeIndex, changes).catch(() => {});

      // Mark as applied
      setMessages((prev) =>
        prev.map((m) =>
          m.id === msgId && m.action
            ? { ...m, action: { ...m.action, applied: true } }
            : m,
        ),
      );
    },
    [messages, activeIndex, projectId, updateSlide],
  );

  // ─── Send user message ──────────────────────────────────────

  function send() {
    const v = input.trim();
    if (!v || loading) return;
    setInput("");
    callAI(v);
  }

  // ─── Collapsed state ────────────────────────────────────────

  if (!copilotOpen) {
    return (
      <aside
        className="w-12 flex flex-col items-center pt-4 border-l border-border cursor-pointer hover:bg-violet/5 transition group"
        onClick={toggleCopilot}
        aria-label="Open Copilot panel"
        role="button"
        tabIndex={0}
        onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") toggleCopilot(); }}
      >
        <div className="w-7 h-7 rounded-lg bg-violet/10 flex items-center justify-center group-hover:animate-glow-breathe transition">
          <Sparkles className="w-3.5 h-3.5 text-violet" />
        </div>
        <div className="mt-3 text-[10px] tracking-[0.2em] uppercase [writing-mode:vertical-rl] rotate-180 text-violet/80">
          Copilot
        </div>
        {suggestions.length > 0 && (
          <div className="mt-2 w-5 h-5 rounded-full bg-amber/20 text-amber text-[10px] font-bold flex items-center justify-center animate-pulse-soft">
            {suggestions.length}
          </div>
        )}
      </aside>
    );
  }

  // ─── Expanded panel ─────────────────────────────────────────

  return (
    <aside className="w-[360px] border-l border-violet/10 flex flex-col h-full glass-violet relative overflow-hidden">
      {/* Decorative sparkle illustration */}
      <div className="deco-sparkle absolute top-4 right-4 opacity-40" style={{ width: 20, height: 20 }} />
      
      {/* Ambient gradient mesh background */}
      <div className="absolute inset-0 pointer-events-none bg-gradient-to-b from-violet/[0.03] via-transparent to-electric/[0.02]" />
      {/* Header */}
      <div className="relative px-5 py-4 border-b border-violet/10 shrink-0">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-violet/10 flex items-center justify-center animate-glow-breathe">
              <Sparkles className="w-3.5 h-3.5 text-violet" />
            </div>
            <div>
              <span className="text-[13px] font-medium text-ink">Barise Copilot</span>
              <span className="text-[10px] text-violet-mid ml-2">AI deck coach</span>
            </div>
          </div>
          <button onClick={toggleCopilot} className="text-ink-muted hover:text-ink p-1.5 rounded-md hover:bg-surface-deep transition" aria-label="Minimize Copilot">
            <Minimize2 className="w-3.5 h-3.5" />
          </button>
        </div>
        <div className="text-[11px] text-ink-muted mt-2 flex items-center gap-2">
          <span className="inline-flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-sage animate-pulse-soft" />
            Watching slide {activeIndex + 1}
          </span>
          {loading && (
            <span className="inline-flex items-center gap-1 text-violet">
              <Loader2 className="w-3 h-3 animate-spin" /> Thinking
              <span className="flex gap-0.5 ml-0.5">
                <span className="w-1 h-1 rounded-full bg-violet typing-dot" />
                <span className="w-1 h-1 rounded-full bg-violet typing-dot" />
                <span className="w-1 h-1 rounded-full bg-violet typing-dot" />
              </span>
            </span>
          )}
        </div>
      </div>

      {/* Suggestions */}
      {suggestions.length > 0 && (
        <div className="relative px-4 py-3 space-y-2.5 border-b border-violet/10 max-h-[240px] overflow-y-auto scrollbar-hide stagger-children">
          {suggestions.map((s) => (
            <SuggestionCard
              key={s.key}
              suggestion={s}
              onAction={() => callAI(s.prompt)}
              onDismiss={() => {
                setDismissedKeys((prev) => {
                  const next = new Set(prev);
                  next.add(`${activeIndex}:${s.key}`);
                  return next;
                });
              }}
              loading={loading}
            />
          ))}
        </div>
      )}

      {/* Chat thread */}
      <div ref={threadRef} className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} onApply={applyAction} />
        ))}
      </div>

      {/* Quick actions */}
      <div className="px-4 pt-2 border-t border-border">
        <div className="flex gap-1.5 overflow-x-auto pb-2 -mx-1 px-1 scrollbar-hide">
          {QUICK_ACTIONS.map((qa) => (
            <button
              key={qa.label}
              onClick={() => callAI(qa.prompt(slide!, activeIndex, slides))}
              disabled={loading}
              className="shrink-0 text-[11px] bg-violet/8 text-violet hover:bg-violet/15 disabled:opacity-40 px-2.5 py-1.5 rounded-full whitespace-nowrap transition"
            >
              ✦ {qa.label}
            </button>
          ))}
        </div>
      </div>

      {/* Input */}
      <div className="px-4 pb-4 pt-2">
        <div className="flex items-end gap-2 bg-surface-deep rounded-lg p-1.5">
          <textarea
            value={input}
            rows={1}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
            }}
            disabled={loading}
            placeholder="Ask anything about this slide…"
            className="flex-1 resize-none bg-transparent rounded-md px-2.5 py-2 text-[13px] text-ink outline-none placeholder:text-ink-muted/60 max-h-24 disabled:opacity-50"
          />
          <button
            onClick={send}
            disabled={!input.trim() || loading}
            className="w-8 h-8 rounded-md bg-violet text-white flex items-center justify-center hover:bg-violet/90 disabled:opacity-30 shrink-0 transition"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>
    </aside>
  );
}

// ─── Suggestion card ─────────────────────────────────────────────

function SuggestionCard({
  suggestion,
  onAction,
  onDismiss,
  loading,
}: {
  suggestion: Suggestion;
  onAction: () => void;
  onDismiss: () => void;
  loading: boolean;
}) {
  const iconMap = {
    warning: <AlertTriangle className="w-3.5 h-3.5 text-amber" />,
    tip: <TrendingUp className="w-3.5 h-3.5 text-electric" />,
    boost: <Zap className="w-3.5 h-3.5 text-violet" />,
  };

  const borderMap = {
    warning: "border-l-amber/60",
    tip: "border-l-electric/60",
    boost: "border-l-violet/60",
  };

  return (
    <div className={`bg-canvas border border-border border-l-2 ${borderMap[suggestion.severity]} rounded-lg p-3 shadow-sm`}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2 min-w-0">
          {iconMap[suggestion.severity]}
          <div className="text-[12px] font-medium text-ink leading-tight">{suggestion.title}</div>
        </div>
        <button onClick={onDismiss} className="text-ink-muted/50 hover:text-ink-muted shrink-0">
          <X className="w-3 h-3" />
        </button>
      </div>
      <div className="text-[11px] text-ink-secondary mt-1.5 leading-relaxed pl-5">{suggestion.body}</div>
      <div className="flex items-center gap-2 mt-2.5 pl-5">
        <button
          onClick={onAction}
          disabled={loading}
          className="text-[11px] font-medium px-3 py-1.5 rounded-md bg-violet/10 text-violet hover:bg-violet/20 disabled:opacity-40 transition flex items-center gap-1"
        >
          <Sparkles className="w-3 h-3" /> {suggestion.action}
        </button>
        <button onClick={onDismiss} className="text-[11px] text-ink-muted hover:text-ink-secondary">
          Skip
        </button>
      </div>
    </div>
  );
}

// ─── Message bubble ──────────────────────────────────────────────

function MessageBubble({
  message,
  onApply,
}: {
  message: CopilotMessage;
  onApply: (id: string) => void;
}) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="bg-surface-deep rounded-2xl rounded-tr-sm px-3.5 py-2.5 text-[13px] text-ink max-w-[85%] leading-relaxed">
          {message.text}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="text-[13px] text-ink leading-relaxed">
        <span className="text-violet mr-1.5 font-medium">✦</span>
        <span className={message.streaming ? "caret-blink" : ""}>{message.text}</span>
      </div>

      {/* Apply action button */}
      {message.action && !message.streaming && (
        <div className="pl-5 flex items-center gap-2">
          {message.action.applied ? (
            <span className="inline-flex items-center gap-1 text-[11px] text-sage">
              <Check className="w-3 h-3" /> Applied
            </span>
          ) : (
            <button
              onClick={() => onApply(message.id)}
              className="inline-flex items-center gap-1.5 text-[11px] font-medium px-3 py-1.5 rounded-md bg-sage/10 text-sage hover:bg-sage/20 transition"
            >
              <ArrowRight className="w-3 h-3" /> Apply {Object.keys(message.action.changes).join(" + ")}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Local fallback (when backend is down) ───────────────────────

function generateLocalFallback(prompt: string, slide: SlideDTO | undefined): string {
  const p = prompt.toLowerCase();
  const headline = slide?.headline ?? "";

  if (p.includes("headline") || p.includes("punch") || p.includes("shorten")) {
    const words = headline.split(/\s+/);
    if (words.length > 6) {
      return `Your headline is ${words.length} words. Try: "${words.slice(0, 5).join(" ")}." — shorter always hits harder in a pitch setting. Want me to generate alternatives?`;
    }
    return `Your headline "${headline}" is already concise. If you want more punch, lead with the outcome rather than the method.`;
  }

  if (p.includes("stat") || p.includes("metric") || p.includes("number")) {
    return `For "${headline}", consider adding a specific metric. Something like "82% match rate" or "$2.1M raised" — concrete numbers build investor confidence faster than any adjective.`;
  }

  if (p.includes("bullet") || p.includes("trim") || p.includes("short")) {
    const count = slide?.bullets?.length ?? 0;
    if (count > 3) {
      return `You have ${count} bullets. The rule of three works best in pitch decks — pick your strongest three and let the rest go. Which ones are your strongest?`;
    }
    return `Your bullet count (${count}) is good. To make each one sharper: start with a verb, end with a number, and cut every word that doesn't earn its spot.`;
  }

  if (p.includes("flow") || p.includes("order") || p.includes("narrative")) {
    return `Looking at your deck flow, the standard pitch narrative is: Hook → Problem → Solution → Traction → Market → Team → Ask. Check if your order follows that arc, or deliberately subverts it with good reason.`;
  }

  if (p.includes("critique") || p.includes("weak") || p.includes("improve")) {
    return `Honest take on "${headline}": Is there a specific, verifiable claim here? Investors see 1000+ decks. The slides that stick have one memorable number or insight per slide, not a wall of text.`;
  }

  return `For slide "${headline}": consider what one thing you want the investor to remember from this slide. If you can't say it in 6 words, the slide is trying to do too much.`;
}
