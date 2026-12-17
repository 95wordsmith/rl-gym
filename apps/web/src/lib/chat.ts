import type { InitialState, Principal, ToolPolicy } from "@/components/environment-fields";

import type { RunEvent } from "./hooks";

/** Mirrors `ChatSettings` of the API. */
export interface ChatSettings {
  model_id: string;
  gym: { id: string; version: string | null };
  initial_state: InitialState;
  episode: { seed: number; initial_time: string | null };
  acting_principal_override: Principal | null;
  /** `null` = the gym's default system message. */
  system_message: string | null;
  tool_policy: ToolPolicy;
  /** For the answer to one message. */
  limits: { max_steps: number; max_tool_calls: number; max_seconds: number; max_tokens: number };
  sampling: { temperature: number | null; max_output_tokens: number | null };
  context_window: number | null;
}

export interface TurnResult {
  status: "answered" | "limit" | "stopped" | "error";
  reason?: string | null;
  error?: { kind: string; message: string } | null;
  turn: number;
  steps?: number;
  tool_calls?: number;
  duration_ms?: number;
}

/** What changes while an answer is written. */
export interface ChatProgress {
  id: string;
  name: string;
  status: "idle" | "queued" | "running";
  stopping: boolean;
  generation: number;
  turns: number;
  steps: number;
  tool_calls: number;
  tokens_in: number;
  tokens_out: number;
  estimated_cost: number;
  context_tokens: number | null;
  last_seq: number;
  last_turn: TurnResult | null;
  last_message_at: string | null;
}

export interface ChatSummary extends ChatProgress {
  gym_id: string;
  gym_version: string;
  gym_name: string;
  model_id: string | null;
  model_name: string | null;
  instance_id: string | null;
  created_at: string;
  created_by: string | null;
  created_by_name: string | null;
  can_change: boolean;
}

export interface ChatDetail extends ChatSummary {
  provider: string | null;
  settings: ChatSettings;
  settings_changed: string[];
  environment: { gym_name?: string; principal?: { user_id?: string; name?: string | null; role?: string | null } | null; start_time?: string };
  context_window: number | null;
  problems: string[];
}

/** The same limits the API uses when none are given. */
export function newChatSettings(): ChatSettings {
  return {
    model_id: "",
    gym: { id: "", version: null },
    initial_state: { type: "gym_default" },
    episode: { seed: 0, initial_time: null },
    acting_principal_override: null,
    system_message: null,
    tool_policy: { allow_writes: true, allowed_tools: null, denied_tools: [], write_block_mode: "block" },
    limits: { max_steps: 20, max_tool_calls: 40, max_seconds: 900, max_tokens: 1_000_000 },
    sampling: { temperature: null, max_output_tokens: null },
    context_window: null,
  };
}

/** Chat settings for playing with the environment of a task. The limits stay those of a chat. */
export function settingsFromTask(definition: any, base: ChatSettings = newChatSettings()): ChatSettings {
  return {
    ...base,
    gym: { id: definition.gym.id, version: definition.gym.version ?? null },
    initial_state: definition.initial_state ?? base.initial_state,
    episode: { seed: definition.episode?.seed ?? 0, initial_time: definition.episode?.initial_time ?? null },
    acting_principal_override: definition.acting_principal_override ?? null,
    system_message: definition.system_message ?? null,
    tool_policy: { ...base.tool_policy, ...definition.tool_policy },
    sampling: { temperature: definition.sampling?.temperature ?? null, max_output_tokens: definition.sampling?.max_output_tokens ?? null },
  };
}

/** A local model without a context size of its own is loaded with this one (the API does the same). */
export const LOCAL_CONTEXT_WINDOW = 16_384;

export function contextWindowOf(settings: ChatSettings, model: { provider: string; context_window: number | null } | undefined): number | null {
  return settings.context_window ?? model?.context_window ?? (model?.provider === "ollama" ? LOCAL_CONTEXT_WINDOW : null);
}

/** The tools the model is told about. Blocked writing tools stay in the list unless the policy hides them. */
export function offeredTools<T extends { name: string; read_only: boolean }>(tools: T[], policy: ToolPolicy): T[] {
  return tools.filter(
    (tool) =>
      (policy.allowed_tools === null || policy.allowed_tools.includes(tool.name)) &&
      !(policy.denied_tools ?? []).includes(tool.name) &&
      (policy.allow_writes || policy.write_block_mode !== "hide" || tool.read_only),
  );
}

// ------------------------------------------------------------------------------------------- conversation
export interface ChatCall {
  id: string;
  name: string;
  arguments: unknown;
  /** `null` while it runs, and for a call that was never carried out. */
  result: RunEvent | null;
}

export type ChatItem =
  | { kind: "user"; seq: number; text: string; at: string }
  | { kind: "assistant"; seq: number; text: string; reasoning: string | null; calls: ChatCall[]; cutOff: boolean; at: string }
  | { kind: "note"; seq: number; text: string; status: string | null }
  | { kind: "error"; seq: number; text: string };

const REASONS: Record<string, string> = {
  max_steps: "the step limit",
  max_tool_calls: "the limit of tool calls",
  timeout: "the time limit",
  token_limit: "the token limit",
};

/** The conversation as a reader sees it, built from the recorded events. */
export function conversation(events: RunEvent[]): ChatItem[] {
  const items: ChatItem[] = [];
  const open = new Map<string, ChatCall>();
  for (const event of events) {
    if (event.type === "user_message") items.push({ kind: "user", seq: event.seq, text: event.content ?? "", at: event.timestamp });
    else if (event.type === "agent_message") {
      const calls: ChatCall[] = (event.data?.tool_calls ?? []).map((call: any) => ({ id: call.id, name: call.name, arguments: call.arguments, result: null }));
      for (const call of calls) open.set(call.id, call);
      items.push({ kind: "assistant", seq: event.seq, text: event.content ?? "", reasoning: event.reasoning_summary, calls, cutOff: event.status === "length", at: event.timestamp });
    } else if (event.type === "tool_result") {
      const call = open.get(event.tool_call_id ?? "");
      if (call) call.result = event;
    } else if (event.type === "error") items.push({ kind: "error", seq: event.seq, text: event.content ?? "Something went wrong." });
    // That an answer began is worth a line in the trajectory, not in the conversation.
    else if (event.type === "system_event" && event.status !== "started") {
      const text = event.status === "truncated" ? `Stopped at ${REASONS[event.data?.reason] ?? "a limit"}.` : (event.content ?? event.status ?? "");
      items.push({ kind: "note", seq: event.seq, text, status: event.status });
    }
  }
  return items;
}

/** `{ticket_id: "T-1042", priority: "high"}` → `ticket_id: "T-1042", priority: "high"`, shortened to fit one line. */
export function briefArguments(value: unknown, length = 90): string {
  if (value === null || typeof value !== "object") return value === undefined || value === null ? "" : String(value);
  const text = Object.entries(value)
    .map(([key, item]) => `${key}: ${JSON.stringify(item)}`)
    .join(", ");
  return text.length > length ? `${text.slice(0, length - 1)}…` : text;
}

/** Why the last answer is not finished, or `null` when there is nothing to continue. */
export function unfinished(session: Pick<ChatProgress, "status" | "last_turn" | "turns">): string | null {
  const last = session.last_turn;
  if (session.status !== "idle" || session.turns === 0 || !last || last.status === "answered") return null;
  if (last.status === "limit") return `The answer stopped at ${REASONS[last.reason ?? ""] ?? "a limit"}.`;
  if (last.status === "stopped") return "The answer was stopped.";
  return "The answer ended with an error.";
}
