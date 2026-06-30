export type SlideLayout =
  | "title-only"
  | "bullet-points"
  | "two-column"
  | "stat-hero"
  | "grid-3"
  | "chart-focus"
  | "image-full"
  | "quote"
  | "comparison"
  | "timeline"
  | "team"
  | "table"
  | "diagram"
  | "process";

export interface StatBlock { value: string; label: string }
export interface TimelineItem { period: string; label: string; current?: boolean }
export interface TeamMember { name: string; role: string; bio?: string; initials: string; accent: string }
export interface ChartPoint { name: string; a: number; b?: number }
export interface ComparisonRow { feature: string; us: boolean | string; them: boolean | string }

export interface SlideDTO {
  slide_id: string;
  index: number;
  layout: SlideLayout;
  headline: string;
  subheadline?: string;
  body?: string;
  bullets?: string[];
  stat_blocks?: StatBlock[];
  notes?: string;
  quote?: { text: string; author: string; role?: string };
  timeline?: TimelineItem[];
  team?: TeamMember[];
  chart?: any; // Backend sends {type, data: [{name, value}], ...} object
  comparison?: { ours: string; theirs: string; rows: ComparisonRow[] };
  table?: { columns: string[]; rows: string[][] };
  diagram?: { nodes: any[]; edges: any[] };
  imageHint?: string;

  // ─── Image Intelligence ─────────────────────────────────────────
  image_url?: string;
  image_position?: string;
  image_intent?: string;
  image_fit?: string;
  image_saliency?: any;

  // ─── Visual Layers (from layout_params) ─────────────────────────
  background_layers?: any[];
  background_style?: string;
  atmospheric_element?: { svg: string; placement: string; opacity?: number; blend_mode?: string; z_index?: number };
  industry_texture?: { css_pattern: string; size?: string; opacity?: number };
  background_motion_css?: string;
  background_motion_class?: string;

  // ─── Premium Visualizations ─────────────────────────────────────
  svg_visualization?: string; // Pre-rendered premium SVG chart HTML

  // ─── Compiled HTML (iframe render path) ─────────────────────────
  _compiled_html?: string;
  _compiled_css?: string;
  _compiled_js?: string;

  // ─── Render Decision & Animation ────────────────────────────────
  render_decision?: any;
  layout_params?: any; // Full layout params from backend

  // ─── Design Tokens (per-slide) ──────────────────────────────────
  version?: number;
  _intent?: string;
  _accent?: string;
  _cadi_bg_bloom?: boolean;
  _cadi_bloom_pos?: string;
  _cadi_bg_grid?: boolean;
  _cadi_bg_grain?: boolean;
}

export const mockProject = {
  project_id: "demo",
  title: "Barise — Series A Pitch",
  company: "Barise",
};

export const mockSlides: SlideDTO[] = []; // demo deck removed — real decks load from the backend

/* ============ ANALYTICS MOCK ============ */
export type Signal = "hot" | "engaged" | "viewed" | "bounced";

export interface ViewerSlideDwell { index: number; headline: string; ms: number; skipped?: boolean }
export interface ViewerRecord {
  viewer_id: string;
  name: string | null;
  email: string | null;
  org?: string;
  city?: string;
  signal: Signal;
  opened_at: string;
  total_ms: number;
  slides: ViewerSlideDwell[];
}

export interface PerSlide { index: number; headline: string; avg_ms: number; views: number; dropoff: number }

export interface DeckAnalytics {
  deck_id: string;
  title: string;
  overview: { total_views: number; unique_viewers: number; avg_time_seconds: number; completion_rate: number };
  per_slide: PerSlide[];
  viewers: ViewerRecord[];
  events: { ts: string; viewer: string; kind: string; signal?: Signal }[];
}

const slideTitles = mockSlides.map((s) => s.headline);

const dwell = (i: number, ms: number, skipped = false): ViewerSlideDwell => ({
  index: i, headline: slideTitles[i], ms, skipped,
});

export const mockAnalytics: DeckAnalytics = {
  deck_id: "demo",
  title: "Barise — Series A Pitch",
  overview: { total_views: 42, unique_viewers: 14, avg_time_seconds: 192, completion_rate: 0.68 },
  per_slide: [
    { index: 0, headline: slideTitles[0], avg_ms: 8000, views: 14, dropoff: 0 },
    { index: 1, headline: slideTitles[1], avg_ms: 45000, views: 13, dropoff: 0.07 },
    { index: 2, headline: slideTitles[2], avg_ms: 134000, views: 12, dropoff: 0.08 },
    { index: 3, headline: slideTitles[3], avg_ms: 88000, views: 11, dropoff: 0.08 },
    { index: 4, headline: slideTitles[4], avg_ms: 162000, views: 10, dropoff: 0.09 },
    { index: 5, headline: slideTitles[5], avg_ms: 71000, views: 9, dropoff: 0.10 },
    { index: 6, headline: slideTitles[6], avg_ms: 22000, views: 9, dropoff: 0.0 },
    { index: 7, headline: slideTitles[7], avg_ms: 9000, views: 9, dropoff: 0.45 },
    { index: 8, headline: slideTitles[8], avg_ms: 41000, views: 5, dropoff: 0.20 },
    { index: 9, headline: slideTitles[9], avg_ms: 58000, views: 4, dropoff: 0 },
    { index: 10, headline: slideTitles[10], avg_ms: 92000, views: 4, dropoff: 0 },
    { index: 11, headline: slideTitles[11], avg_ms: 14000, views: 3, dropoff: 0 },
  ],
  viewers: [
    {
      viewer_id: "v1", name: "Rahul Mehta", email: "rahul@sequoia.com", org: "Sequoia", city: "Bangalore",
      signal: "hot", opened_at: "2026-06-19T23:47:00Z", total_ms: 372000,
      slides: [dwell(0, 6000), dwell(1, 52000), dwell(2, 134000), dwell(3, 88000), dwell(4, 92000)],
    },
    {
      viewer_id: "v2", name: "Priya Kapoor", email: "priya@accel.com", org: "Accel", city: "Mumbai",
      signal: "engaged", opened_at: "2026-06-18T15:14:00Z", total_ms: 480000,
      slides: [dwell(0, 9000), dwell(1, 48000), dwell(2, 124000), dwell(3, 70000), dwell(4, 152000), dwell(5, 77000)],
    },
    {
      viewer_id: "v3", name: null, email: null, city: "Singapore",
      signal: "bounced", opened_at: "2026-06-19T10:23:00Z", total_ms: 12000,
      slides: [dwell(0, 4000), dwell(1, 8000), dwell(7, 0, true)],
    },
    {
      viewer_id: "v4", name: "James Liu", email: "james@lightspeed.com", org: "Lightspeed", city: "SF",
      signal: "engaged", opened_at: "2026-06-17T09:02:00Z", total_ms: 264000,
      slides: [dwell(0, 7000), dwell(1, 41000), dwell(2, 110000), dwell(3, 62000), dwell(7, 4000, true)],
    },
    {
      viewer_id: "v5", name: "Sara Bose", email: "sara@blume.vc", org: "Blume", city: "Delhi",
      signal: "viewed", opened_at: "2026-06-16T14:33:00Z", total_ms: 88000,
      slides: [dwell(0, 5000), dwell(1, 18000), dwell(2, 41000), dwell(3, 24000)],
    },
  ],
  events: [
    { ts: "2026-06-19T23:47:00Z", viewer: "Rahul Mehta", kind: "opened your deck", signal: "hot" },
    { ts: "2026-06-19T10:23:00Z", viewer: "Unknown viewer from Singapore", kind: "viewed 2 slides and left", signal: "bounced" },
    { ts: "2026-06-18T15:14:00Z", viewer: "Priya Kapoor", kind: "spent 8 minutes across 6 slides", signal: "engaged" },
    { ts: "2026-06-17T09:02:00Z", viewer: "James Liu", kind: "opened your deck", signal: "engaged" },
    { ts: "2026-06-16T14:33:00Z", viewer: "Sara Bose", kind: "viewed 4 slides", signal: "viewed" },
  ],
};
