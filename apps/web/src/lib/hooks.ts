"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api, apiUrl } from "./api";

export interface Me {
  user: { id: string; email: string; name: string; role: "viewer" | "researcher" | "admin" | "annotator" | "reviewer"; is_active: boolean };
  capabilities: string[];
  /** Training-data permissions (`sft.read` …). */
  permissions?: string[];
  auth_method: string;
}

export function useMe() {
  return useQuery<Me>({ queryKey: ["me"], queryFn: () => api("/auth/me"), staleTime: 60_000, retry: false });
}

/** What the signed-in user may do. The API enforces this; the UI only hides what would be refused. */
export function useCan() {
  const { data } = useMe();
  const capabilities = data?.capabilities ?? [];
  const permissions = data?.permissions ?? [];
  return {
    /** Read the platform: gyms, databases, tasks, runs. Annotators cannot (they must not see the databases they write on). */
    read: capabilities.includes("read"),
    write: capabilities.includes("write"),
    admin: capabilities.includes("admin"),
    /** Training data: write trajectories, review them, manage projects, read the numbers about all of them. */
    sftWrite: permissions.includes("sft.write"),
    sftReview: permissions.includes("sft.review"),
    sftManage: permissions.includes("sft.manage"),
    sftData: permissions.includes("sft.data"),
    /** False until the account is known. */
    known: !!data,
    role: data?.user.role,
  };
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
  /** Chat sessions only: the message this event belongs to. */
  turn?: number;
}

export type StreamState = "connecting" | "live" | "reconnecting" | "ended";

/**
 * Recorded events of a run or a chat session, live over server-sent events.
 *
 * The server replays everything after `after` from the database and then follows the work, so a reconnect
 * (network drop, page reload) continues from the last sequence number seen: no gaps, no duplicates. The server ends
 * the stream when the work is done; another `wake` value opens it again, for the next message of a chat.
 */
function useEventStream(key: string | undefined, path: string, onStatus?: (record: any) => void, wake = "") {
  const [stream, setStream] = useState<{ key: string | undefined; events: RunEvent[]; state: StreamState }>({ key, events: [], state: "connecting" });
  // Another record: start from an empty timeline (state is adjusted during render, not in an effect).
  if (stream.key !== key) setStream({ key, events: [], state: "connecting" });
  const seen = useRef<{ key: string | undefined; seq: number }>({ key: undefined, seq: 0 });
  const statusHandler = useRef(onStatus);
  useEffect(() => {
    statusHandler.current = onStatus;
  });

  useEffect(() => {
    if (!key) return;
    if (seen.current.key !== key) seen.current = { key, seq: 0 };
    const position = seen.current;
    let source: EventSource | null = null;
    let retry: ReturnType<typeof setTimeout> | null = null;
    let closed = false;
    let attempts = 0;
    const update = (change: (current: { events: RunEvent[]; state: StreamState }) => Partial<{ events: RunEvent[]; state: StreamState }>) =>
      setStream((current) => (current.key === key ? { ...current, ...change(current) } : current));

    const connect = () => {
      if (closed) return;
      source = new EventSource(apiUrl(path, { after: position.seq }), { withCredentials: true });
      source.onopen = () => {
        attempts = 0;
        update(() => ({ state: "live" }));
      };
      source.addEventListener("step", (message) => {
        const event = JSON.parse((message as MessageEvent).data) as RunEvent;
        if (event.seq <= position.seq) return; // already have it
        position.seq = event.seq;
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
  }, [key, path, wake]);

  return { events: stream.key === key ? stream.events : [], state: stream.key === key ? stream.state : ("connecting" as StreamState) };
}

export function useRunStream(runId: string | undefined, onStatus?: (run: any) => void) {
  return useEventStream(runId, `/runs/${runId}/stream`, onStatus);
}

/** Events of a chat session. `generation` changes when its conversation is deleted: the timeline starts again. */
export function useChatStream(session: { id: string; generation: number; status: string; last_seq: number } | undefined, onStatus?: (progress: any) => void) {
  // While an answer is written one stream stays open. In between it opens only when something new was recorded.
  const wake = !session ? "" : session.status === "idle" ? `idle:${session.last_seq}` : "busy";
  return useEventStream(session && `${session.id}:${session.generation}`, `/chat/sessions/${session?.id}/stream`, onStatus, wake);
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
