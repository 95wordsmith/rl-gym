import type { RunEvent } from "./hooks";
import type { ReplayStep, RowChange } from "./demo-data";
import { summarize } from "./demo-data";

let seq = 0;

function event(partial: Partial<RunEvent> & { type: string }): RunEvent {
  seq += 1;
  return {
    seq,
    step: null,
    timestamp: new Date().toISOString(),
    content: null,
    tool_name: null,
    tool_call_id: null,
    arguments: null,
    result: null,
    status: null,
    duration_ms: null,
    tokens_in: null,
    tokens_out: null,
    reward_shaping_delta: null,
    reasoning_summary: null,
    env_time: null,
    data: null,
    ...partial,
  };
}

export const userEvent = (content: string, turn?: number) => event({ type: "user_message", content, turn });
export const agentEvent = (content: string | null, calls: string[] = [], step?: number) => event({ type: "agent_message", content, step: step ?? null, data: calls.length ? { tool_calls: calls.map((name) => ({ name })) } : null });
export const systemEvent = (content: string, status?: string) => event({ type: "system_event", content, status: status ?? null });

/** The tool call and its result, in the shape of the platform's recorded events. */
export function stepEvents(step: ReplayStep, index: number, changes: RowChange[] = step.changes): [RunEvent, RunEvent] {
  const callId = `call_${index + 1}`;
  const failed = !step.ok;
  return [
    event({ type: "tool_call", step: index + 1, tool_name: step.tool_name, tool_call_id: callId, arguments: step.arguments }),
    event({
      type: "tool_result",
      step: index + 1,
      tool_name: step.tool_name,
      tool_call_id: callId,
      result: step.result,
      status: failed ? "error" : "ok",
      duration_ms: step.duration_ms,
      data: { step_changes: { total_changes: changes.length, tables: summarize(changes) }, ...(failed ? { error_code: step.result?.error?.code } : {}) },
    }),
  ];
}
