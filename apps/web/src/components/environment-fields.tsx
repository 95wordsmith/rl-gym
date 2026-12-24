"use client";

import { useQuery } from "@tanstack/react-query";
import * as React from "react";

import { api } from "@/lib/api";
import { cn, dateTime } from "@/lib/utils";

import { Checkbox, Field, Input, Select } from "./ui/primitives";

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

/** The user the agent acts as. Two grid cells: the user and their role. */
export function PrincipalFields({ gym, value, onChange }: { gym: any; value: Principal | null | undefined; onChange: (value: Principal | null) => void }) {
  return (
    <>
      <Field label="Acting principal (user reference)" hint={gym ? `Empty = ${gym.environment.acting_principal?.user_ref}` : "table:id"}>
        <Input className="font-mono" value={value?.user_ref ?? ""} onChange={(event) => onChange(event.target.value ? { user_ref: event.target.value, role: value?.role ?? null } : null)} placeholder="users:user_id" />
      </Field>
      <Field label="Role override" hint="Empty = the user's own role">
        <Select value={value?.role ?? ""} disabled={!value} onChange={(event) => value && onChange({ ...value, role: event.target.value || null })}>
          <option value="">Default</option>
          {Object.keys(gym?.environment?.roles ?? {}).map((role) => (
            <option key={role}>{role}</option>
          ))}
        </Select>
      </Field>
    </>
  );
}

function ToolList({ tools, chosen, onToggle }: { tools: string[]; chosen: string[]; onToggle: (tool: string, on: boolean) => void }) {
  return (
    <div className="scroll-thin grid max-h-44 grid-cols-1 gap-x-3 gap-y-1 overflow-y-auto rounded-md border border-border p-2 @md:grid-cols-2">
      {tools.map((tool) => (
        <Checkbox key={tool} checked={chosen.includes(tool)} onChange={(on) => onToggle(tool, on)} label={<span className="break-all font-mono text-[12px]">{tool}</span>} />
      ))}
    </div>
  );
}

/** Which tools the agent gets. `onChange` receives only what changed. */
export function ToolPolicyPicker({ tools, value, onChange }: { tools: string[]; value: ToolPolicy; onChange: (patch: Partial<ToolPolicy>) => void }) {
  if (tools.length === 0) return null;
  const denied = value.denied_tools ?? [];
  const toggled = (list: string[], tool: string, on: boolean) => (on ? [...list, tool] : list.filter((name) => name !== tool));
  return (
    <div className="@container">
      <div className="grid gap-3 @2xl:grid-cols-2">
        <div className="@container">
          <div className="mb-1 flex items-center justify-between">
            <p className="text-xs font-medium text-muted">Allowed tools</p>
            <Checkbox checked={value.allowed_tools === null} onChange={(all) => onChange({ allowed_tools: all ? null : [...tools] })} label="All tools of the gym" />
          </div>
          {value.allowed_tools !== null && (
            <>
              <ToolList tools={tools} chosen={value.allowed_tools} onToggle={(tool, on) => onChange({ allowed_tools: toggled(value.allowed_tools ?? [], tool, on) })} />
              <p className="mt-1 flex gap-3 text-xs text-muted">
                {value.allowed_tools.length} of {tools.length} chosen
                <button type="button" className="hover:underline" onClick={() => onChange({ allowed_tools: [] })}>
                  Clear
                </button>
              </p>
            </>
          )}
        </div>
        <div className="@container">
          <p className="mb-1 text-xs font-medium text-muted">Denied tools (hidden from the agent)</p>
          <ToolList tools={tools} chosen={denied} onToggle={(tool, on) => onChange({ denied_tools: toggled(denied, tool, on) })} />
        </div>
      </div>
    </div>
  );
}
