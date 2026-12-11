"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api, apiUrl } from "./api";

export interface Me {
  user: { id: string; email: string; name: string; role: "viewer" | "researcher" | "admin"; is_active: boolean };
  capabilities: string[];
  auth_method: string;
}

export function useMe() {
  return useQuery<Me>({ queryKey: ["me"], queryFn: () => api("/auth/me"), staleTime: 60_000, retry: false });
}

/** What the signed-in user may do. The API enforces this; the UI only hides what would be refused. */
export function useCan() {
  const { data } = useMe();
  const capabilities = data?.capabilities ?? [];
  return { write: capabilities.includes("write"), admin: capabilities.includes("admin"), role: data?.user.role };
}

export function useDebounced<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

/** Re-render on an interval (elapsed-time displays). */
export function useNow(intervalMs = 1000, enabled = true): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!enabled) return;
    const timer = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(timer);
  }, [intervalMs, enabled]);
  return now;
}

export interface RunEvent {
  seq: number;
  step: number | null;
  timestamp: string;
  type: string;
  content: string | null;
  tool_name: string | null;
  tool_call_id: string | null;
  arguments: any;
  result: any;
  status: string | null;
  duration_ms: number | null;
  tokens_in: number | null;
  tokens_out: number | null;
  reward_shaping_delta: number | null;
  reasoning_summary: string | null;
  env_time: string | null;
  data: any;
}

export type StreamState = "connecting" | "live" | "reconnecting" | "ended";

/**
 * Live trajectory of a run over server-sent events.
 *
 * The server replays everything after `after` from the database and then follows the run, so a reconnect
 * (network drop, page reload) continues from the last sequence number seen: no gaps, no duplicates.
 */
export function useRunStream(runId: string | undefined, onStatus?: (run: any) => void) {
  const [stream, setStream] = useState<{ id: string | undefined; events: RunEvent[]; state: StreamState }>({ id: runId, events: [], state: "connecting" });
  // A different run: start from an empty timeline (state is adjusted during render, not in an effect).
  if (stream.id !== runId) setStream({ id: runId, events: [], state: "connecting" });
  const statusHandler = useRef(onStatus);
  useEffect(() => {
    statusHandler.current = onStatus;
  });

  useEffect(() => {
    if (!runId) return;
    let source: EventSource | null = null;
    let retry: ReturnType<typeof setTimeout> | null = null;
    let closed = false;
    let attempts = 0;
    let lastSeq = 0;
    const update = (change: (current: { events: RunEvent[]; state: StreamState }) => Partial<{ events: RunEvent[]; state: StreamState }>) =>
      setStream((current) => (current.id === runId ? { ...current, ...change(current) } : current));

    const connect = () => {
      if (closed) return;
      source = new EventSource(apiUrl(`/runs/${runId}/stream`, { after: lastSeq }), { withCredentials: true });
      source.onopen = () => {
        attempts = 0;
        update(() => ({ state: "live" }));
      };
      source.addEventListener("step", (message) => {
        const event = JSON.parse((message as MessageEvent).data) as RunEvent;
        if (event.seq <= lastSeq) return; // already have it
        lastSeq = event.seq;
        update((current) => ({ events: [...current.events, event] }));
      });
      source.addEventListener("status", (message) => statusHandler.current?.(JSON.parse((message as MessageEvent).data)));
      source.addEventListener("end", () => {
        closed = true;
        source?.close();
        update(() => ({ state: "ended" }));
      });
      source.onerror = () => {
        source?.close();
        if (closed) return;
        update(() => ({ state: "reconnecting" }));
        attempts += 1;
        retry = setTimeout(connect, Math.min(1000 * 2 ** Math.min(attempts, 4), 15_000));
      };
    };
    connect();
    return () => {
      closed = true;
      source?.close();
      if (retry) clearTimeout(retry);
    };
  }, [runId]);

  return { events: stream.id === runId ? stream.events : [], state: stream.id === runId ? stream.state : ("connecting" as StreamState) };
}

/** Progress of a batch over SSE (falls back silently when the stream ends). */
export function useBatchStream(batchId: string | undefined, enabled: boolean, onProgress: () => void) {
  const handler = useRef(onProgress);
  useEffect(() => {
    handler.current = onProgress;
  });
  useEffect(() => {
    if (!batchId || !enabled) return;
    const source = new EventSource(apiUrl(`/batches/${batchId}/stream`), { withCredentials: true });
    const notify = () => handler.current();
    source.addEventListener("progress", notify);
    source.addEventListener("end", () => {
      notify();
      source.close();
    });
    source.onerror = () => source.close(); // the page keeps polling
    return () => source.close();
  }, [batchId, enabled]);
}
