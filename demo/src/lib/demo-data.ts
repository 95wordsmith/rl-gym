"use client";

import { useQuery } from "@tanstack/react-query";

export const GITHUB_URL = "https://github.com/95wordsmith/rl-gym";
export const SETUP_URL = `${GITHUB_URL}#quick-start-docker`;

export interface RowChange {
  table: string;
  op: "insert" | "update" | "delete";
  pk: any;
  before: Record<string, any> | null;
  after: Record<string, any> | null;
  changed_columns: string[];
}

export interface Diff {
  changes: RowChange[];
  summary: { tables: Record<string, { inserted: number; updated: number; deleted: number }>; total_changes: number };
  truncated: boolean;
}

export interface GymSummary {
  id: string;
  name: string;
  version: string;
  description: string;
  domain: string;
  kind: "built-in" | "imported";
  tools: number;
  tables: number;
  rows: number;
  tasks: number;
  tool_tests: number;
  tool_tests_passed: number;
  db_gz_bytes: number;
}

export interface Catalog {
  recorded_at: string;
  gyms: GymSummary[];
  totals: { gyms: number; tools: number; tables: number; rows: number; tasks: number; tool_tests: number };
}

export interface ToolDef {
  name: string;
  description: string;
  input_schema: any;
  read_only: boolean;
  paginated: boolean;
  permissions: string[];
}

export interface ToolSample {
  id: string;
  description: string;
  arguments: Record<string, any>;
  ok: boolean;
  result: any;
  diff: Diff;
}

export interface TaskSummary {
  id: string;
  gym_id: string;
  name: string;
  description: string;
  difficulty: string;
  category: string;
  tags: string[];
  user_prompt: string;
  verifiers: number;
  verifier_types: string[];
  solution_steps: number;
  validated: boolean;
}

export interface GymDetail {
  id: string;
  name: string;
  version: string;
  description: string;
  domain: string;
  author: string;
  kind: "built-in" | "imported";
  initial_time: string | null;
  acting_principal: { user_ref: string; role: string } | null;
  roles: Record<string, string[]>;
  instructions: string;
  system_message: string;
  readme: string;
  database: { seed_id: string; bytes: number; gz_bytes: number; tables: Array<{ name: string; rows: number; internal: boolean }> };
  tools: ToolDef[];
  samples: Record<string, ToolSample[]>;
  tool_tests: {
    total: number;
    passed: number;
    failed: number;
    skipped: number;
    duration_ms: number;
    per_tool: Record<string, { passed: number; failed: number; skipped: number }>;
    cases: Array<{ id: string; tool: string; passed: boolean; skipped: boolean; outcome: string; ms: number }>;
  };
  tasks: TaskSummary[];
}

export interface ReplayStep {
  tool_name: string;
  arguments: Record<string, any>;
  ok: boolean;
  result: any;
  changes: RowChange[];
  duration_ms: number;
  say?: string;
}

export interface TaskRecord {
  id: string;
  file: string;
  definition: any;
  oracle_run: {
    initial_observation: string;
    principal: Record<string, any>;
    steps: ReplayStep[];
    final_answer: string;
    diff: Diff;
    evaluation: any;
  };
}

export interface ChatSummary {
  id: string;
  title: string;
  gym_id: string;
  first_message: string;
  turns: number;
  tool_calls: number;
}

export interface ChatRecord {
  id: string;
  title: string;
  gym_id: string;
  model: string;
  principal: Record<string, any>;
  turns: Array<{ user: string; thinking: string; answer: string; steps: ReplayStep[] }>;
  diff: Diff;
}

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Could not load ${path} (${response.status}).`);
  return (await response.json()) as T;
}

const forever = { staleTime: Infinity, gcTime: Infinity } as const;

export const useCatalog = () => useQuery({ queryKey: ["catalog"], queryFn: () => getJson<Catalog>("/data/catalog.json"), ...forever });
export const useTasks = () => useQuery({ queryKey: ["tasks"], queryFn: () => getJson<TaskSummary[]>("/data/tasks.json"), ...forever });
export const useChats = () => useQuery({ queryKey: ["chats"], queryFn: () => getJson<ChatSummary[]>("/data/chats.json"), ...forever });
export const useGym = (id: string | undefined) =>
  useQuery({ queryKey: ["gym", id], queryFn: () => getJson<GymDetail>(`/data/gyms/${id}.json`), enabled: !!id, ...forever });
export const useTask = (id: string | undefined) =>
  useQuery({ queryKey: ["task", id], queryFn: () => getJson<TaskRecord>(`/data/tasks/${id}.json`), enabled: !!id, ...forever });
export const useChat = (id: string | undefined) =>
  useQuery({ queryKey: ["chat", id], queryFn: () => getJson<ChatRecord>(`/data/chats/${id}.json`), enabled: !!id, ...forever });

/** Sum up a list of row changes per table, like the platform's diff summary. */
export function summarize(changes: RowChange[]): Record<string, { inserted: number; updated: number; deleted: number }> {
  const out: Record<string, { inserted: number; updated: number; deleted: number }> = {};
  for (const change of changes) {
    const entry = (out[change.table] ??= { inserted: 0, updated: 0, deleted: 0 });
    entry[change.op === "insert" ? "inserted" : change.op === "update" ? "updated" : "deleted"] += 1;
  }
  return out;
}

export const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
