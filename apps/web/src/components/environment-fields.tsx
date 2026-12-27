"use client";

import { useQuery } from "@tanstack/react-query";
import * as React from "react";

import { api } from "@/lib/api";
import { cn, dateTime } from "@/lib/utils";

import { ContextPicker } from "./context-picker";
import { Checkbox, Field, Select } from "./ui/primitives";

/** What an environment is made from. Tasks and chat sessions use the same fields. */
export interface InitialState {
  type: string;
  seed_id?: string | null;
  snapshot_id?: string | null;
  database_id?: string | null;
  run_id?: string | null;
}

export interface Principal {
  user_ref: string;
  role?: string | null;
  /** Fields of the user's row that the tools see with another value (see ContextPicker). */
  context?: Record<string, string | number | boolean | null> | null;
}

export interface ToolPolicy {
  allow_writes: boolean;
  /** `null` = every tool of the gym. */
  allowed_tools: string[] | null;
  denied_tools: string[];
  write_block_mode?: string;
}

const STARTS: Array<[string, string, string]> = [
  ["gym_default", "Gym default database", "Whichever seed database is the gym's default."],
  ["seed_database", "A named seed database", "One specific starting database of this gym."],
  ["snapshot", "Saved snapshot", "A snapshot of a template, an environment or a run."],
  ["uploaded_database", "Uploaded database", "A SQLite database registered under Databases."],
  ["previous_run_final_state", "Final state of a run", "Continue from where an earlier run ended."],
];

/** Choose the starting database: the gym's default, a named one, a snapshot, an uploaded file or a run's result. */
export function InitialStatePicker({
  gym,
  gymId,
  value,
  onChange,
  error,
  kinds,
}: {
  gym: any;
  gymId: string;
  value: InitialState | undefined;
  onChange: (value: InitialState) => void;
  error?: string;
  /** The kinds of start to offer. Left out: all of them. */
  kinds?: string[];
}) {
  const name = React.useId();
  const type = value?.type ?? "gym_default";
  const snapshots = useQuery({ queryKey: ["snapshots", gymId], queryFn: () => api("/snapshots", { params: { gym_id: gymId, page_size: 100 } }), enabled: !!gymId && type === "snapshot" });
  const databases = useQuery({ queryKey: ["databases"], queryFn: () => api("/databases"), enabled: type === "uploaded_database" });
  const runs = useQuery({ queryKey: ["runs", "finished", gymId], queryFn: () => api("/runs", { params: { gym_id: gymId, status: "finished", page_size: 30 } }), enabled: !!gymId && type === "previous_run_final_state" });

  return (
    <div className="@container flex flex-col gap-3">
      <div className="grid gap-2 @md:grid-cols-2 @2xl:grid-cols-3 @5xl:grid-cols-5">
        {STARTS.filter(([id]) => !kinds || kinds.includes(id) || id === type).map(([id, label, hint]) => (
          <label key={id} className={cn("flex cursor-pointer flex-col gap-0.5 rounded-md border border-border p-2.5", type === id && "border-accent bg-accent-soft")}>
            <span className="flex items-center gap-2 font-medium">
              <input type="radio" name={name} className="accent-[var(--accent)]" checked={type === id} onChange={() => onChange({ type: id })} />
              {label}
            </span>
            <span className="text-xs text-muted">{hint}</span>
          </label>
        ))}
      </div>
      {type === "seed_database" && (
        <Field label="Seed database" required error={error} hint="This database keeps being used even when the gym's default changes.">
          <Select value={value?.seed_id ?? ""} onChange={(event) => onChange({ type, seed_id: event.target.value || null })}>
            <option value="">{gym ? "Choose a seed database…" : "Loading…"}</option>
            {(gym?.database?.seeds ?? []).map((seed: any) => (
              <option key={seed.id} value={seed.id}>
                {seed.name || seed.id}
                {seed.default ? " (default)" : ""}
                {seed.source?.label === "adversarial" ? " · adversarial" : seed.origin === "uploaded" ? " · uploaded" : ""}
              </option>
            ))}
          </Select>
        </Field>
      )}
      {type === "snapshot" && (
        <Field label="Snapshot" required error={error}>
          <Select value={value?.snapshot_id ?? ""} onChange={(event) => onChange({ type, snapshot_id: event.target.value || null })}>
            <option value="">{snapshots.data?.items.length === 0 ? "No snapshots for this gym yet" : "Choose a snapshot…"}</option>
            {(snapshots.data?.items ?? []).map((snapshot: any) => (
              <option key={snapshot.id} value={snapshot.id}>
                {snapshot.label || snapshot.id} · {snapshot.source} · {dateTime(snapshot.created_at)}
              </option>
            ))}
          </Select>
        </Field>
      )}
      {type === "uploaded_database" && (
        <Field label="Database" required error={error} hint="It must contain the tables this gym requires.">
          <Select value={value?.database_id ?? ""} onChange={(event) => onChange({ type, database_id: event.target.value || null })}>
            <option value="">Choose a database…</option>
            {(databases.data?.items ?? []).filter((database: any) => database.usable_as_initial_state).map((database: any) => (
              <option key={database.id} value={database.id}>
                {database.name} · {database.kind}
              </option>
            ))}
          </Select>
        </Field>
      )}
      {type === "previous_run_final_state" && (
        <Field label="Run" required error={error}>
          <Select value={value?.run_id ?? ""} onChange={(event) => onChange({ type, run_id: event.target.value || null })}>
            <option value="">Choose a finished run…</option>
            {(runs.data?.items ?? []).map((run: any) => (
              <option key={run.id} value={run.id}>
                {run.task_name} · {run.model_display_name} · {run.status} · {dateTime(run.finished_at)}
              </option>
            ))}
          </Select>
        </Field>
      )}
    </div>
  );
}

/**
 * The context of the episode: the user the agent acts as, the role, and the values the tools see.
 * Takes a full row of the surrounding grid. `initialState` tells which database the users come from.
 */
export function PrincipalFields({
  gymId,
  initialState,
  value,
  onChange,
}: {
  gym?: any;
  gymId: string | undefined;
  initialState?: InitialState | null;
  value: Principal | null | undefined;
  onChange: (value: Principal | null) => void;
}) {
  const type = initialState?.type ?? "gym_default";
  return (
    <ContextPicker
      gymId={gymId}
      seedId={type === "seed_database" ? (initialState?.seed_id ?? null) : null}
      seedBased={type === "gym_default" || (type === "seed_database" && !!initialState?.seed_id)}
      value={value}
      onChange={onChange}
    />
  );
}

function ToolList({ tools, chosen, onToggle }: { tools: string[]; chosen: string[]; onToggle: (tool: string, on: boolean) => void }) {
  if (tools.length === 0) return <p className="rounded-md border border-border p-2 text-xs text-muted">No tool has these words in its name.</p>;
  return (
    <div className="scroll-thin grid max-h-44 grid-cols-1 gap-x-3 gap-y-1 overflow-y-auto rounded-md border border-border p-2 @md:grid-cols-2">
      {tools.map((tool) => (
        <Checkbox key={tool} checked={chosen.includes(tool)} onChange={(on) => onToggle(tool, on)} label={<span className="break-all font-mono text-[12px]">{tool}</span>} />
      ))}
    </div>
  );
}

/** The most tool definitions OpenAI accepts in one request; above it the platform cannot pass the tools natively. */
export const NATIVE_TOOL_LIMIT = 128;

/** Which tools the agent gets. `onChange` receives only what changed. */
export function ToolPolicyPicker({ tools, value, onChange }: { tools: string[]; value: ToolPolicy; onChange: (patch: Partial<ToolPolicy>) => void }) {
  const [search, setSearch] = React.useState("");
  if (tools.length === 0) return null;
  const denied = value.denied_tools ?? [];
  const toggled = (list: string[], tool: string, on: boolean) => (on ? [...list, tool] : list.filter((name) => name !== tool));
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = words.length ? tools.filter((tool) => words.every((word) => tool.toLowerCase().includes(word))) : tools;
  const offered = (value.allowed_tools ?? tools).filter((tool) => !denied.includes(tool)).length;
  return (
    <div className="@container" data-testid="tool-policy">
      {tools.length > 12 && (
        <input
          type="search"
          aria-label="Search tools"
          placeholder={`Search the ${tools.length} tools, for example "channel" or "list"`}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="mb-2 h-8 w-full rounded-md border border-border bg-transparent px-2 text-sm outline-none focus:border-accent"
        />
      )}
      <div className="grid gap-3 @2xl:grid-cols-2">
        <div className="@container">
          <div className="mb-1 flex items-center justify-between">
            <p className="text-xs font-medium text-muted">Allowed tools</p>
            <Checkbox checked={value.allowed_tools === null} onChange={(all) => onChange({ allowed_tools: all ? null : [...tools] })} label="All tools of the gym" />
          </div>
          {value.allowed_tools !== null && (
            <>
              <ToolList tools={shown} chosen={value.allowed_tools} onToggle={(tool, on) => onChange({ allowed_tools: toggled(value.allowed_tools ?? [], tool, on) })} />
              <p className="mt-1 flex flex-wrap gap-3 text-xs text-muted">
                {value.allowed_tools.length} of {tools.length} chosen
                <button type="button" className="hover:underline" onClick={() => onChange({ allowed_tools: [...new Set([...(value.allowed_tools ?? []), ...shown])] })}>
                  {words.length ? `Add the ${shown.length} shown` : "Choose all"}
                </button>
                <button type="button" className="hover:underline" onClick={() => onChange({ allowed_tools: words.length ? (value.allowed_tools ?? []).filter((tool) => !shown.includes(tool)) : [] })}>
                  {words.length ? "Remove the shown" : "Clear"}
                </button>
              </p>
            </>
          )}
        </div>
        <div className="@container">
          <p className="mb-1 text-xs font-medium text-muted">Denied tools (hidden from the agent)</p>
          <ToolList tools={shown} chosen={denied} onToggle={(tool, on) => onChange({ denied_tools: toggled(denied, tool, on) })} />
        </div>
      </div>
      {offered > NATIVE_TOOL_LIMIT && (
        <p className="mt-2 rounded-md border border-border bg-surface-2 p-2 text-xs text-muted" data-testid="tool-limit-hint">
          {offered} tools are offered. OpenAI models accept at most {NATIVE_TOOL_LIMIT} tool definitions in one request. With more, the tools are listed
          in the model&apos;s instructions and it calls them through one function, so all of them stay usable. Choosing the tools the work needs is
          cheaper and more reliable.
        </p>
      )}
    </div>
  );
}
