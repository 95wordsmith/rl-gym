import { describe, expect, it } from "vitest";

import { briefArguments, contextWindowOf, conversation, newChatSettings, offeredTools, settingsFromTask, unfinished } from "./chat";
import type { RunEvent } from "./hooks";

let seq = 0;
function event(type: string, values: Partial<RunEvent> = {}): RunEvent {
  seq += 1;
  return { seq, step: 1, timestamp: "2026-01-01T09:00:00Z", type, content: null, tool_name: null, tool_call_id: null, arguments: null, result: null, status: null, duration_ms: null, tokens_in: null, tokens_out: null, reward_shaping_delta: null, reasoning_summary: null, env_time: null, data: null, ...values };
}

describe("conversation", () => {
  it("puts the result of a tool under the reply that asked for it", () => {
    const items = conversation([
      event("user_message", { content: "Raise T-1" }),
      event("system_event", { status: "started", content: "Model is answering" }),
      event("agent_message", { content: "On it", data: { tool_calls: [{ id: "a", name: "get_ticket", arguments: { id: "T-1" } }, { id: "b", name: "set_priority", arguments: {} }] } }),
      event("tool_call", { tool_name: "get_ticket", tool_call_id: "a" }),
      event("tool_result", { tool_name: "get_ticket", tool_call_id: "a", status: "ok", result: { ok: true } }),
    ]);
    expect(items.map((item) => item.kind)).toEqual(["user", "assistant"]);
    const reply = items[1];
    if (reply.kind !== "assistant") throw new Error("expected a reply");
    expect(reply.calls[0].result?.status).toBe("ok");
    expect(reply.calls[1].result).toBeNull();
  });

  it("keeps two replies apart when a provider repeats its call ids", () => {
    const ask = { tool_calls: [{ id: "call_0", name: "get_ticket", arguments: {} }] };
    const items = conversation([
      event("agent_message", { data: ask }),
      event("tool_result", { tool_call_id: "call_0", content: "first" }),
      event("agent_message", { data: ask }),
      event("tool_result", { tool_call_id: "call_0", content: "second" }),
    ]);
    expect(items.map((item) => (item.kind === "assistant" ? item.calls[0].result?.content : null))).toEqual(["first", "second"]);
  });

  it("shows notes and errors, and marks a reply that was cut off", () => {
    const items = conversation([event("agent_message", { content: "Half a sen", status: "length" }), event("system_event", { status: "database_reset", content: "Reset." }), event("system_event", { status: "truncated", content: "Limit reached: max_steps.", data: { reason: "max_steps" } }), event("error", { content: "Refused" })]);
    expect(items.map((item) => item.kind)).toEqual(["assistant", "note", "note", "error"]);
    expect(items[0]).toMatchObject({ cutOff: true });
    expect(items[2]).toMatchObject({ text: "Stopped at the step limit." });
  });
});

describe("settings", () => {
  const tools = [
    { name: "read", read_only: true },
    { name: "write", read_only: false },
  ];

  it("offers blocked writing tools unless they are hidden", () => {
    const policy = newChatSettings().tool_policy;
    expect(offeredTools(tools, policy)).toHaveLength(2);
    expect(offeredTools(tools, { ...policy, allow_writes: false })).toHaveLength(2);
    expect(offeredTools(tools, { ...policy, allow_writes: false, write_block_mode: "hide" }).map((tool) => tool.name)).toEqual(["read"]);
    expect(offeredTools(tools, { ...policy, allowed_tools: ["write"] }).map((tool) => tool.name)).toEqual(["write"]);
    expect(offeredTools(tools, { ...policy, denied_tools: ["write"] }).map((tool) => tool.name)).toEqual(["read"]);
  });

  it("limits the context of local models that have none of their own", () => {
    const settings = newChatSettings();
    expect(contextWindowOf(settings, { provider: "ollama", context_window: null })).toBe(16_384);
    expect(contextWindowOf(settings, { provider: "ollama", context_window: 8192 })).toBe(8192);
    expect(contextWindowOf(settings, { provider: "openai", context_window: null })).toBeNull();
    expect(contextWindowOf({ ...settings, context_window: 4096 }, { provider: "openai", context_window: 8192 })).toBe(4096);
  });

  it("takes the environment of a task over, but not its limits", () => {
    const settings = settingsFromTask({ gym: { id: "helpdesk", version: "1.0.0" }, system_message: "Be brief.", episode: { seed: 4 }, limits: { max_steps: 3 }, tool_policy: { allow_writes: false } });
    expect(settings.gym).toEqual({ id: "helpdesk", version: "1.0.0" });
    expect(settings.system_message).toBe("Be brief.");
    expect(settings.episode).toEqual({ seed: 4, initial_time: null });
    expect(settings.tool_policy).toMatchObject({ allow_writes: false, allowed_tools: null });
    expect(settings.limits.max_steps).toBe(20);
  });
});

describe("briefArguments", () => {
  it("writes the arguments on one line", () => {
    expect(briefArguments({ ticket_id: "T-1", count: 2 })).toBe('ticket_id: "T-1", count: 2');
    expect(briefArguments({ text: "x".repeat(200) })).toHaveLength(90);
    expect(briefArguments(null)).toBe("");
  });
});

describe("unfinished", () => {
  it("says why an answer can be continued", () => {
    const base = { status: "idle" as const, turns: 1 };
    expect(unfinished({ ...base, last_turn: { status: "answered", turn: 1 } })).toBeNull();
    expect(unfinished({ ...base, last_turn: { status: "limit", reason: "max_tool_calls", turn: 1 } })).toContain("limit of tool calls");
    expect(unfinished({ ...base, status: "running", last_turn: { status: "stopped", turn: 1 } })).toBeNull();
    expect(unfinished({ ...base, turns: 0, last_turn: null })).toBeNull();
  });
});
