/**
 * React Query hooks for all API interactions.
 * These wrap the api client with caching, loading states, and error handling.
 */

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, getToken } from "@/lib/api";

// ─── Projects ────────────────────────────────────────────────────

export function useProjects() {
  return useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
    select: (data) => data.projects,
    staleTime: 30_000,
  });
}

// ─── Editor: load project + slides ───────────────────────────────

export function useProjectSlides(projectId: string | undefined) {
  return useQuery({
    queryKey: ["editor", projectId],
    queryFn: () => api.getProjectSlides(projectId!),
    enabled: !!projectId,
    staleTime: 5_000,
    retry: 2,
    retryDelay: 2000,
  });
}

// ─── Editor: load compiled slides (HTML artifacts) ───────────────

export function useCompiledSlides(projectId: string | undefined) {
  return useQuery({
    queryKey: ["compiled", projectId],
    queryFn: async () => {
      const token = typeof window !== "undefined" ? getToken() : null;
      const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8003";
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (token) headers["Authorization"] = `Bearer ${token}`;
      const res = await fetch(`${API_BASE_URL}/api/v4/generation/${projectId}/slides`, { headers });
      if (!res.ok) return null;
      return res.json();
    },
    enabled: !!projectId && typeof window !== "undefined",
    staleTime: 30_000,
    retry: 1,
  });
}

// ─── Editor: patch a single slide ────────────────────────────────

export function useSlideUpdate(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ slideNo, patch }: { slideNo: number; patch: any }) =>
      api.patchSlide(projectId, slideNo, patch),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["editor", projectId] });
    },
  });
}

// ─── Editor: reorder slides ──────────────────────────────────────

export function useSlideReorder(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (order: number[]) => api.reorderSlides(projectId, order),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["editor", projectId] });
    },
  });
}

// ─── Editor: regenerate slide ────────────────────────────────────

export function useSlideRegenerate(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ slideNo, instruction, target_model }: { slideNo: number; instruction?: string; target_model?: string }) =>
      api.regenerateSlide(projectId, slideNo, { instruction, target_model }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["editor", projectId] });
    },
  });
}

// ─── Editor: undo / redo ─────────────────────────────────────────

export function useSlideUndo(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (slideNo: number) => api.undoSlide(projectId, slideNo),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["editor", projectId] });
    },
  });
}

export function useSlideRedo(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (slideNo: number) => api.redoSlide(projectId, slideNo),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["editor", projectId] });
    },
  });
}

// ─── Editor: image generation ────────────────────────────────────

export function useImageGenerate(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ slideNo, prompt }: { slideNo: number; prompt: string }) =>
      api.generateImage(projectId, slideNo, { prompt }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["editor", projectId] });
    },
  });
}

// ─── Generation ──────────────────────────────────────────────────

export function useGenerate() {
  return useMutation({
    mutationFn: (input: any) => api.generate(input),
  });
}

export function useGenerationStatus(projectId: string | null) {
  return useQuery({
    queryKey: ["generation-status", projectId],
    queryFn: () => api.getGenerationStatus(projectId!),
    enabled: !!projectId,
    refetchInterval: 2000, // Poll every 2s as fallback to WebSocket
  });
}

// ─── Export ──────────────────────────────────────────────────────

export function useExport(projectId: string) {
  return useMutation({
    mutationFn: async (format: "pptx" | "pdf" | "docx" | "json") => {
      const blob = await api.exportDeck(projectId, format);
      // Trigger download
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `deck.${format}`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    },
  });
}

// ─── Share ───────────────────────────────────────────────────────

export function useCreateShare(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: any) => api.createShare(projectId, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["shares", projectId] });
    },
  });
}

export function useShares(projectId: string) {
  return useQuery({
    queryKey: ["shares", projectId],
    queryFn: () => api.listShares(projectId),
    staleTime: 30_000,
  });
}

// ─── Analytics ───────────────────────────────────────────────────

export function useAnalytics(deckId: string | undefined) {
  return useQuery({
    queryKey: ["analytics", deckId],
    queryFn: () => api.getDeckAnalytics(deckId!),
    enabled: !!deckId,
    staleTime: 60_000,
  });
}

// ─── AI Edit ─────────────────────────────────────────────────────

export function useAiEdit() {
  return useMutation({
    mutationFn: (body: { element_type: string; current_props: any; prompt: string }) =>
      api.aiEdit(body),
  });
}

// ─── Health check (for connection indicator) ─────────────────────

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: () => api.health(),
    staleTime: 60_000,
    retry: 1,
  });
}
