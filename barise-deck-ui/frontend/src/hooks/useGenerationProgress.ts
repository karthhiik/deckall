/**
 * WebSocket hook for real-time generation progress.
 * Connects to ws://backend/ws/v4/progress/{projectId} and streams events.
 */

import { useState, useEffect, useRef, useCallback } from "react";
import { createProgressWebSocket } from "@/lib/api";

export interface ProgressEvent {
  stage: string;
  payload: {
    progress: number;
    message: string;
    index?: number;
    slide_count?: number;
  };
  ts: string;
}

export interface TerminalEvent {
  type: "status";
  status: "completed" | "failed";
  progress: number;
  message: string;
  slide_count: number;
  overall_score?: number;
  duration_ms?: number;
}

export type ConnectionStatus = "connecting" | "streaming" | "completed" | "failed" | "disconnected";

export function useGenerationProgress(projectId: string | null) {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [terminal, setTerminal] = useState<TerminalEvent | null>(null);
  const [status, setStatus] = useState<ConnectionStatus>("connecting");
  const [progress, setProgress] = useState(0);
  const [message, setMessage] = useState("");
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectDelay = useRef(1000);

  const connect = useCallback(() => {
    if (!projectId) return;

    setStatus("connecting");
    const ws = createProgressWebSocket(projectId);
    wsRef.current = ws;

    ws.onopen = () => {
      setStatus("streaming");
      reconnectDelay.current = 1000; // Reset backoff on success
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);

        // Terminal event
        if (data.type === "status") {
          setTerminal(data as TerminalEvent);
          setStatus(data.status === "completed" ? "completed" : "failed");
          setProgress(100);
          setMessage(data.message || (data.status === "completed" ? "Complete" : "Failed"));
          return;
        }

        // Pong (ignore)
        if (data.type === "pong") return;

        // Progress event
        const evt = data as ProgressEvent;
        setEvents((prev) => [...prev, evt]);
        if (evt.payload?.progress != null) setProgress(evt.payload.progress);
        if (evt.payload?.message) setMessage(evt.payload.message);
      } catch {
        // Ignore parse errors
      }
    };

    ws.onclose = () => {
      if (status === "completed" || status === "failed") return;
      setStatus("disconnected");
      // Exponential backoff reconnect
      reconnectTimeout.current = setTimeout(() => {
        reconnectDelay.current = Math.min(reconnectDelay.current * 2, 30000);
        connect();
      }, reconnectDelay.current);
    };

    ws.onerror = () => {
      ws.close();
    };
  }, [projectId]);

  useEffect(() => {
    if (!projectId) return;
    connect();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      if (reconnectTimeout.current) {
        clearTimeout(reconnectTimeout.current);
      }
    };
  }, [projectId, connect]);

  const reset = useCallback(() => {
    setEvents([]);
    setTerminal(null);
    setStatus("connecting");
    setProgress(0);
    setMessage("");
  }, []);

  return {
    events,
    terminal,
    status,
    progress,
    message,
    latestEvent: events[events.length - 1] ?? null,
    reset,
  };
}
