import { create } from "zustand";
import { type SlideDTO } from "@/mocks/data";

interface EditorState {
  slides: SlideDTO[];
  activeIndex: number;
  copilotOpen: boolean;
  // Shared premium renders (one POST renders the whole deck → per-slide HTML).
  // Canvas + filmstrip read these so the deck renders ONCE, not once-per-slide,
  // and so edits (live data) reflect immediately with no DB round-trip.
  renderedHtml: string[];
  renderFailed: boolean;
  renderBump: number;
  setActive: (i: number) => void;
  updateSlide: (i: number, patch: Partial<SlideDTO>) => void;
  setLayout: (i: number, layout: SlideDTO["layout"]) => void;
  duplicate: (i: number) => void;
  remove: (i: number) => void;
  addSlide: () => void;
  reorder: (from: number, to: number) => void;
  toggleCopilot: () => void;
  setRenderedHtml: (html: string[]) => void;
  setRenderFailed: (v: boolean) => void;
  bumpRender: () => void;
}

export const useEditor = create<EditorState>((set) => ({
  slides: [],
  activeIndex: 0,
  copilotOpen: true,
  renderedHtml: [],
  renderFailed: false,
  renderBump: 0,
  setActive: (i) => set({ activeIndex: i }),
  updateSlide: (i, patch) =>
    set((s) => ({
      slides: s.slides.map((sl, idx) => (idx === i ? { ...sl, ...patch } : sl)),
    })),
  setLayout: (i, layout) =>
    set((s) => ({
      slides: s.slides.map((sl, idx) => (idx === i ? { ...sl, layout } : sl)),
    })),
  duplicate: (i) =>
    set((s) => {
      const copy = { ...s.slides[i], slide_id: `s${Date.now()}` };
      const next = [...s.slides];
      next.splice(i + 1, 0, copy);
      return { slides: next.map((sl, idx) => ({ ...sl, index: idx })) };
    }),
  remove: (i) =>
    set((s) => {
      if (s.slides.length <= 1) return s;
      const next = s.slides
        .filter((_, idx) => idx !== i)
        .map((sl, idx) => ({ ...sl, index: idx }));
      return {
        slides: next,
        activeIndex: Math.max(0, Math.min(s.activeIndex, next.length - 1)),
      };
    }),
  addSlide: () =>
    set((s) => {
      const fresh: SlideDTO = {
        slide_id: `s${Date.now()}`,
        index: s.slides.length,
        layout: "bullet-points",
        headline: "New slide",
        bullets: ["First point", "Second point"],
      };
      return { slides: [...s.slides, fresh], activeIndex: s.slides.length };
    }),
  reorder: (from, to) =>
    set((s) => {
      const next = [...s.slides];
      const [m] = next.splice(from, 1);
      next.splice(to, 0, m);
      return {
        slides: next.map((sl, idx) => ({ ...sl, index: idx })),
        activeIndex: to,
      };
    }),
  toggleCopilot: () => set((s) => ({ copilotOpen: !s.copilotOpen })),
  setRenderedHtml: (html) => set({ renderedHtml: html }),
  setRenderFailed: (v) => set({ renderFailed: v }),
  bumpRender: () => set((s) => ({ renderBump: s.renderBump + 1 })),
}));
