/**
 * API Client — Axios instance with JWT auth + error interceptors.
 * Connects to the thepitch_deck backend (Server 4).
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8003";
const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || "ws://localhost:8003";

const TOKEN_KEY = "barise_token";

// ─── Token helpers ───────────────────────────────────────────────

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

// ─── Fetch wrapper ───────────────────────────────────────────────

async function request<T = any>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  // Add timeout so we don't hang forever if backend is down. LLM-backed calls
  // (e.g. AI edit) pass a longer `timeoutMs` since completions can take 30s+.
  const timeoutMs = (options as any).timeoutMs ?? 10000;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    if (res.status === 401) {
      clearToken();
      window.location.href = "/";
      throw new Error("Unauthorized");
    }

    if (!res.ok) {
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      throw new ApiError(res.status, body.detail || body.message || res.statusText, body);
    }

    // Handle 204 No Content
    if (res.status === 204) return undefined as T;

    return res.json();
  } catch (err: any) {
    clearTimeout(timeoutId);
    if (err.name === "AbortError") {
      throw new ApiError(0, "Request timed out — is the backend running on port 8003?");
    }
    throw err;
  }
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public body?: any,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// ─── API methods ─────────────────────────────────────────────────

export const api = {
  // Generation
  generate: (input: any) =>
    request<any>("/api/v4/generate", { method: "POST", body: JSON.stringify(input) }),

  analyzeInput: (input: any) =>
    request<any>("/api/v4/analyze-input", { method: "POST", body: JSON.stringify(input) }),

  getGenerationStatus: (projectId: string) =>
    request<any>(`/api/v4/generation/${projectId}`),

  getModes: () =>
    request<any>("/api/v4/modes"),

  getLayouts: () =>
    request<any>("/api/v4/layouts"),

  // Projects
  listProjects: (limit = 60) =>
    request<{ projects: any[]; total: number }>(`/api/v4/projects?limit=${limit}`),

  // Editor
  getProjectSlides: (projectId: string) =>
    request<any>(`/api/v4/projects/${projectId}/slides`),

  patchSlide: (projectId: string, slideNo: number, patch: any) =>
    request<any>(`/api/v4/projects/${projectId}/slides/${slideNo}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),

  reorderSlides: (projectId: string, order: number[]) =>
    request<any>(`/api/v4/projects/${projectId}/slides/reorder`, {
      method: "PATCH",
      body: JSON.stringify({ order }),
    }),

  regenerateSlide: (projectId: string, slideNo: number, body: { instruction?: string; target_model?: string } = {}) =>
    request<any>(`/api/v4/projects/${projectId}/slides/${slideNo}/regenerate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  regenerateBatch: (projectId: string, body: any) =>
    request<any>(`/api/v4/projects/${projectId}/slides/regenerate-batch`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  regenerateDeck: (projectId: string, body: { instruction?: string } = {}) =>
    request<any>(`/api/v4/projects/${projectId}/regenerate-deck`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  generateImage: (projectId: string, slideNo: number, body: { prompt: string; image_position?: string }) =>
    request<any>(`/api/v4/projects/${projectId}/slides/${slideNo}/image-generate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  undoSlide: (projectId: string, slideNo: number) =>
    request<any>(`/api/v4/projects/${projectId}/slides/${slideNo}/undo`, { method: "POST" }),

  redoSlide: (projectId: string, slideNo: number) =>
    request<any>(`/api/v4/projects/${projectId}/slides/${slideNo}/redo`, { method: "POST" }),

  // Export (returns blob)
  exportDeck: async (projectId: string, format: "pptx" | "pdf" | "docx" | "json") => {
    const token = getToken();
    const headers: Record<string, string> = {};
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const res = await fetch(`${API_BASE_URL}/api/v4/projects/${projectId}/export/${format}`, { headers });
    if (!res.ok) throw new Error(`Export failed: ${res.statusText}`);
    return res.blob();
  },

  // Share
  createShare: (projectId: string, body: any) =>
    request<any>(`/api/v4/projects/${projectId}/share`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  listShares: (projectId: string) =>
    request<any>(`/api/v4/projects/${projectId}/shares`),

  getSharedDeck: (shareId: string) =>
    request<any>(`/api/v4/share/${shareId}`),

  trackShareEvent: (shareId: string, body: any) =>
    request<any>(`/api/v4/share/${shareId}/track`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  revokeShare: (shareId: string) =>
    request<any>(`/api/v4/share/${shareId}/revoke`, { method: "POST", body: JSON.stringify({}) }),

  // Analytics
  getDeckAnalytics: (deckId: string) =>
    request<any>(`/api/v1/analytics/${deckId}`),

  // AI Edit
  aiEdit: (body: { element_type: string; current_props: any; prompt: string; provider?: string }) =>
    request<any>("/api/ai-edit", { method: "POST", body: JSON.stringify(body), timeoutMs: 90000 } as any),

  // Theme / palette catalog + selection
  listPalettes: () =>
    request<{ palettes: { name: string; mood: string; domains: string[]; accent: string }[] }>(
      "/api/v4/palettes",
    ),
  setTheme: (projectId: string, palette_name: string) =>
    request<{ ok: boolean; palette_name: string }>(
      `/api/v4/projects/${projectId}/theme`,
      { method: "POST", body: JSON.stringify({ palette_name }) },
    ),

  // Interactive generation
  submitAnswer: (projectId: string, body: { question_id: string; payload?: any; skipped?: boolean }) =>
    request<any>(`/api/v4/generation/${projectId}/answer`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  // Health check
  health: () => request<{ status: string }>("/health"),
};

// ─── WebSocket helper ────────────────────────────────────────────

export function createProgressWebSocket(projectId: string): WebSocket {
  const token = getToken();
  const url = `${WS_BASE_URL}/ws/v4/progress/${projectId}${token ? `?token=${token}` : ""}`;
  return new WebSocket(url);
}

// ─── Image URL helper ────────────────────────────────────────────

export function slideImageUrl(projectId: string, filename: string): string {
  return `${API_BASE_URL}/api/v4/images/${projectId}/${filename}`;
}

export { API_BASE_URL, WS_BASE_URL };
