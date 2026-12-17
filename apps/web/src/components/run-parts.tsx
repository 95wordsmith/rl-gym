"use client";

import { AlertTriangle, Bot, CheckCircle2, CircleDot, UserRound, Wrench, XCircle } from "lucide-react";
import * as React from "react";

import type { RunEvent } from "@/lib/hooks";
import { cn, duration, num, plural, pretty, reward, rowsChanged, timeOfDay } from "@/lib/utils";

import { Empty, JsonPanel } from "./common";
import { Tooltip } from "./ui/overlay";
import { Badge } from "./ui/primitives";

// ------------------------------------------------------------------------------------------- trajectory
const KIND: Record<string, { label: string; icon: React.ComponentType<{ className?: string }>; rail: string; tone: string }> = {
  system_event: { label: "System", icon: CircleDot, rail: "border-border", tone: "text-muted" },
  user_message: { label: "You", icon: UserRound, rail: "border-accent", tone: "text-accent" },
  agent_message: { label: "Agent", icon: Bot, rail: "border-[var(--chart-1)]", tone: "text-info" },
  tool_call: { label: "Tool call", icon: Wrench, rail: "border-[var(--violet)]", tone: "text-violet" },
  tool_result: { label: "Tool result", icon: CheckCircle2, rail: "border-[var(--success)]", tone: "text-success" },
  error: { label: "Error", icon: AlertTriangle, rail: "border-[var(--danger)]", tone: "text-danger" },
};

function EventBody({ event }: { event: RunEvent }) {
  const data = event.data ?? {};
  switch (event.type) {
    case "user_message":
      return <p className="whitespace-pre-wrap break-words">{event.content}</p>;
    case "agent_message":
      return (
        <div className="flex flex-col gap-1.5">
          {event.reasoning_summary && (
            <div className="rounded-md border border-dashed border-border bg-surface px-2.5 py-1.5">
              <p className="mb-0.5 text-[11px] font-medium uppercase tracking-wide text-subtle">Reasoning summary supplied by the model provider</p>
              <p className="whitespace-pre-wrap text-xs text-muted">{event.reasoning_summary}</p>
            </div>
          )}
          {event.content ? <p className="whitespace-pre-wrap break-words">{event.content}</p> : !data.tool_calls?.length && <p className="text-muted">(empty response)</p>}
          {data.tool_calls?.length > 0 && (
            <p className="text-xs text-muted">
              Requested {data.tool_calls.length === 1 ? "tool" : `${data.tool_calls.length} tools`}: {data.tool_calls.map((call: any) => call.name).join(", ")}
            </p>
          )}
        </div>
      );
    case "tool_call":
      return <JsonPanel label="Arguments" value={event.arguments ?? {}} defaultOpen />;
    case "tool_result": {
      const failed = event.status === "error" || event.result?.ok === false;
      const changes = rowsChanged(data);
      return (
        <div className="flex flex-col gap-1.5">
          {failed && event.result?.error && (
            <p className="text-xs text-danger">
              <span className="font-mono font-medium">{event.result.error.code}</span> — {event.result.error.message}
            </p>
          )}
          <JsonPanel label="Output" value={event.result ?? event.content} tone={failed ? "danger" : undefined} />
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
            {changes.own !== 0 ? (
              <Tooltip content={pretty(changes.tables)}>
                <Badge tone="warning">{changes.own === null ? `${plural(changes.total, "row")} changed so far` : `${plural(changes.own, "row")} changed`}</Badge>
              </Tooltip>
            ) : (
              <span>no state change</span>
            )}
            {!!event.reward_shaping_delta && <Badge tone={event.reward_shaping_delta < 0 ? "danger" : "success"}>shaping {event.reward_shaping_delta > 0 ? "+" : ""}{event.reward_shaping_delta}</Badge>}
            {data.gym_bugs?.length > 0 && <Badge tone="danger">gym bug reported</Badge>}
          </div>
        </div>
      );
    }
    case "error":
      return (
        <div className="flex flex-col gap-1.5">
          <p className="whitespace-pre-wrap break-words text-danger">{event.content}</p>
          {event.data && <JsonPanel label="Details" value={event.data} tone="danger" />}
        </div>
      );
    default:
      return (
        <div className="flex flex-col gap-1.5">
          {event.content && <p className="whitespace-pre-wrap break-words text-muted">{event.content}</p>}
          {event.data && Object.keys(event.data).length > 0 && <JsonPanel label="Details" value={event.data} />}
        </div>
      );
  }
}

export const TimelineEvent = React.memo(function TimelineEvent({ event }: { event: RunEvent }) {
  const failedResult = event.type === "tool_result" && (event.status === "error" || event.result?.ok === false);
  const kind = failedResult ? { ...KIND.tool_result, icon: XCircle, rail: "border-[var(--danger)]", tone: "text-danger" } : (KIND[event.type] ?? KIND.system_event);
  const Icon = kind.icon;
  return (
    <li className={cn("border-l-2 pl-3", kind.rail)} data-event-type={event.type} data-seq={event.seq}>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
        <Icon className={cn("size-3.5", kind.tone)} />
        <span className={cn("font-medium", kind.tone)}>{kind.label}</span>
        {event.tool_name && <span className="font-mono text-[12px] font-medium text-foreground">{event.tool_name}</span>}
        {event.type === "system_event" && event.status && <Badge tone="outline">{event.status}</Badge>}
        {event.type === "tool_result" && <Badge tone={failedResult ? "danger" : "success"}>{failedResult ? (event.data?.error_code ?? "error") : "ok"}</Badge>}
        <span className="tabular ml-auto flex items-center gap-2 text-subtle">
          {event.tokens_in !== null && event.tokens_in !== undefined && <span>{num(event.tokens_in)} in · {num(event.tokens_out)} out</span>}
          {event.duration_ms !== null && <span>{duration(event.duration_ms)}</span>}
          {!!event.step && <span>step {event.step}</span>}
          <span title={event.timestamp}>{timeOfDay(event.timestamp)}</span>
          <span className="font-mono">#{event.seq}</span>
        </span>
      </div>
      <div className="mt-1 pb-3 text-[13px]">
        <EventBody event={event} />
      </div>
    </li>
  );
});

export function Timeline({ events, live, filter }: { events: RunEvent[]; live?: boolean; filter?: string }) {
  const shown = filter && filter !== "all" ? events.filter((event) => (filter === "tools" ? event.type === "tool_call" || event.type === "tool_result" : filter === "errors" ? event.type === "error" || (event.type === "tool_result" && event.status === "error") : event.type === filter)) : events;
  const end = React.useRef<HTMLDivElement>(null);
  const [follow, setFollow] = React.useState(true);
  React.useEffect(() => {
    if (live && follow) end.current?.scrollIntoView({ block: "nearest" });
  }, [shown.length, live, follow]);
  if (shown.length === 0) return <Empty className="py-8" title={events.length ? "No events match this filter" : live ? "Waiting for the first event…" : "Nothing was recorded yet"} />;
  return (
    <div>
      <ol className="flex flex-col" aria-label="Trajectory" aria-live={live ? "polite" : undefined}>
        {shown.map((event) => (
          <TimelineEvent key={event.seq} event={event} />
        ))}
      </ol>
      {live && (
        <label className="flex items-center gap-2 text-xs text-muted">
          <input type="checkbox" className="accent-[var(--accent)]" checked={follow} onChange={(event) => setFollow(event.target.checked)} /> Follow new events
        </label>
      )}
      <div ref={end} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------- evaluation
export function VerifierResults({ results }: { results: any[] }) {
  if (!results?.length) return <Empty className="py-6" title="No verifiers were evaluated" />;
  return (
    <ul className="divide-y divide-border">
      {results.map((result) => (
        <li key={result.id} className="px-3.5 py-2.5">
          <div className="flex flex-wrap items-center gap-2">
            {result.error ? <AlertTriangle className="size-4 text-warning" /> : result.passed ? <CheckCircle2 className="size-4 text-success" /> : <XCircle className="size-4 text-danger" />}
            <span className="font-mono text-[12.5px] font-medium">{result.id}</span>
            <Badge tone="outline">{result.type}</Badge>
            {result.required ? <Badge tone="neutral">required</Badge> : <Badge tone="outline">optional</Badge>}
            {result.deterministic === false && <Badge tone="violet">non-deterministic</Badge>}
            <span className="tabular ml-auto text-xs text-muted">
              score {reward(result.score)} · weight {result.weight}
              {result.duration_ms !== null && result.duration_ms !== undefined && ` · ${duration(result.duration_ms)}`}
            </span>
          </div>
          {result.description && <p className="mt-1 text-xs text-muted">{result.description}</p>}
          <p className={cn("mt-1 text-[13px]", result.error ? "text-warning" : result.passed ? "" : "text-danger")}>{result.error ? `Verifier error: ${typeof result.error === "string" ? result.error : pretty(result.error)}` : result.explanation}</p>
          {(result.expected !== null && result.expected !== undefined) || (result.actual !== null && result.actual !== undefined) ? (
            <div className="mt-1.5 grid gap-1.5 md:grid-cols-2">
              <JsonPanel label="Expected" value={result.expected} defaultOpen={!result.passed} maxHeight={180} />
              <JsonPanel label="Actual" value={result.actual} defaultOpen={!result.passed} maxHeight={180} tone={result.passed ? undefined : "danger"} />
            </div>
          ) : null}
          {result.children?.length > 0 && (
            <div className="mt-2 rounded-md border border-border">
              <VerifierResults results={result.children} />
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

export function EvaluationSummary({ evaluation }: { evaluation: any }) {
  return (
    <div className="grid grid-cols-2 gap-x-6 gap-y-2 px-3.5 py-3 text-[13px] md:grid-cols-5">
      <div>
        <p className="text-xs text-muted">Result</p>
        <p className={cn("font-semibold", evaluation.success ? "text-success" : "text-danger")}>{evaluation.success ? "Success" : "Failure"}</p>
      </div>
      <div>
        <p className="text-xs text-muted">Score</p>
        <p className="tabular font-semibold">{reward(evaluation.score)}</p>
      </div>
      <div>
        <p className="text-xs text-muted">Terminal reward</p>
        <p className="tabular font-semibold">{reward(evaluation.terminal_reward)}</p>
      </div>
      <div>
        <p className="text-xs text-muted">Shaped reward</p>
        <p className="tabular font-semibold">{reward(evaluation.shaped_reward)}</p>
      </div>
      <div>
        <p className="text-xs text-muted">Success rule</p>
        <p>{evaluation.success_mode === "threshold" ? `score ≥ ${evaluation.threshold}` : "all required verifiers pass"}</p>
      </div>
    </div>
  );
}
