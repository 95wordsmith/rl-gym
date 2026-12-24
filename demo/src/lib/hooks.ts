"use client";

import { useEffect, useState } from "react";

/** One recorded event of a run or a chat, in the shape the real platform streams them. */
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
  turn?: number;
}

export function useDebounced<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}
