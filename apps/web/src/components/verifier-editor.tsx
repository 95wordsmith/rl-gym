"use client";

import { ChevronDown, ChevronRight, Plus, Trash2, Upload } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { CodeEditor, JsonEditor } from "./code-editor";
import { Badge, Button, Checkbox, Field, Input, Select, Textarea } from "./ui/primitives";

export const VERIFIER_TYPES = [
  { value: "sql", label: "SQL check", hint: "A read-only query on the final (or initial) database with an expected result." },
  { value: "state_diff", label: "State diff", hint: "Which rows must have changed, and which changes are allowed at all (collateral damage)." },
  { value: "tool_output", label: "Tool call", hint: "Whether a tool was called, how often, with which arguments or results." },
  { value: "composite", label: "Composite", hint: "all_of / any_of / n_of / not over nested verifiers." },
  { value: "python", label: "Python", hint: "verify(initial_db, final_db, trajectory, task) — runs only in the sandbox." },
];

/** Shown for existing verifiers of this type; it is not offered for new ones (see ADDABLE_TYPES). */
const LLM_JUDGE = { value: "llm_judge", label: "LLM judge", hint: "Rubric-based and non-deterministic: reported separately, never required." };

export function newVerifier(type: string, existing: any[] = []): any {
  const ids = new Set(existing.map((verifier) => verifier.id));
  let index = existing.length + 1;
  while (ids.has(`${type}_${index}`)) index += 1;
  const base = { id: `${type}_${index}`, type, description: "", required: type !== "llm_judge", weight: 1 };
  switch (type) {
    case "sql":
      return { ...base, query: "SELECT COUNT(*) AS n FROM ", expect: { values: { n: 1 } }, database: "final" };
    case "state_diff":
      return { ...base, id: ids.has("no_collateral_damage") ? base.id : "no_collateral_damage", description: "Nothing changed outside the set of changes this task allows.", expected_changes: [], allowed_changes: [] };
    case "tool_output":
      return { ...base, tool_name: "", called: true, only_successful: true };
    case "composite":
      return { ...base, op: "all_of", verifiers: [] };
    case "python":
      return { ...base, code: "from rlgym_sdk import verifier_result\n\n\ndef verify(initial_db, final_db, trajectory, task):\n    count = final_db.scalar(\"SELECT COUNT(*) FROM ...\")\n    return verifier_result(count == 1, expected=1, actual=count)\n", entrypoint: "verify" };
    default:
      return { ...base, rubric: "", pass_threshold: 0.7, required: false };
  }
}

interface Context {
  tools: string[];
  tables: string[];
}

function list(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

/** Text input for a small JSON value (pk lists, where-clauses); empty means "not set". */
function JsonInput({ value, onChange, placeholder, ariaLabel }: { value: unknown; onChange: (value: any) => void; placeholder?: string; ariaLabel: string }) {
  const [text, setText] = React.useState(value === null || value === undefined ? "" : JSON.stringify(value));
  const [bad, setBad] = React.useState(false);
  return (
    <Input
      aria-label={ariaLabel}
      aria-invalid={bad}
      className="font-mono text-[12px]"
      placeholder={placeholder}
      value={text}
      onChange={(event) => {
        const next = event.target.value;
        setText(next);
        if (!next.trim()) {
          setBad(false);
          onChange(null);
          return;
        }
        try {
          onChange(JSON.parse(next));
          setBad(false);
        } catch {
          setBad(true);
        }
      }}
    />
  );
}

function ChangeRows({ kind, rows, onChange, context }: { kind: "expected" | "allowed"; rows: any[]; onChange: (rows: any[]) => void; context: Context }) {
  const update = (index: number, patch: any) => onChange(rows.map((row, rowIndex) => (rowIndex === index ? { ...row, ...patch } : row)));
  return (
    <div className="flex flex-col gap-2">
      {rows.map((row, index) => (
        <div key={index} className="grid gap-2 rounded-md border border-border p-2 md:grid-cols-12">
          <Field label="Table" className="md:col-span-3">
            <Select value={row.table ?? ""} onChange={(event) => update(index, { table: event.target.value })}>
              <option value="">Choose…</option>
              {context.tables.map((table) => (
                <option key={table}>{table}</option>
              ))}
            </Select>
          </Field>
          {kind === "expected" ? (
            <>
              <Field label="Operation" className="md:col-span-2">
                <Select value={row.op ?? "update"} onChange={(event) => update(index, { op: event.target.value })}>
                  <option>insert</option>
                  <option>update</option>
                  <option>delete</option>
                </Select>
              </Field>
              <Field label="Primary key" hint='e.g. "T-1107"' className="md:col-span-2">
                <JsonInput ariaLabel="Primary key" value={row.pk} onChange={(pk) => update(index, { pk })} placeholder='"T-1107"' />
              </Field>
              <Field label="Row matches (where)" hint="column → value or matcher" className="md:col-span-2">
                <JsonInput ariaLabel="Where" value={row.where} onChange={(where) => update(index, { where })} placeholder='{"status": "solved"}' />
              </Field>
              <Field label="Field changes" hint='{"col": {"from": …, "to": …}}' className="md:col-span-2">
                <JsonInput ariaLabel="Fields" value={row.fields} onChange={(fields) => update(index, { fields })} placeholder='{"status": {"to": "solved"}}' />
              </Field>
            </>
          ) : (
            <>
              <Field label="Operations" className="md:col-span-2">
                <Input value={(row.ops ?? ["insert", "update", "delete"]).join(", ")} onChange={(event) => update(index, { ops: list(event.target.value) })} />
              </Field>
              <Field label="Only these primary keys" hint="JSON list; empty = any" className="md:col-span-2">
                <JsonInput ariaLabel="Primary keys" value={row.pk} onChange={(pk) => update(index, { pk })} placeholder='["T-1107"]' />
              </Field>
              <Field label="Only these columns" hint="for updates" className="md:col-span-2">
                <Input value={(row.columns ?? []).join(", ")} onChange={(event) => update(index, { columns: event.target.value.trim() ? list(event.target.value) : null })} placeholder="status, updated_at" />
              </Field>
              <Field label="Row matches (where)" className="md:col-span-2">
                <JsonInput ariaLabel="Where" value={row.where} onChange={(where) => update(index, { where })} placeholder='{"ticket_id": {"in": ["T-1107"]}}' />
              </Field>
            </>
          )}
          <div className="flex items-end md:col-span-1">
            <Button size="icon" variant="ghost" aria-label="Remove" onClick={() => onChange(rows.filter((_, rowIndex) => rowIndex !== index))}>
              <Trash2 />
            </Button>
          </div>
        </div>
      ))}
      <Button size="sm" className="self-start" onClick={() => onChange([...rows, kind === "expected" ? { table: "", op: "update" } : { table: "", ops: ["insert", "update", "delete"] }])}>
        <Plus /> Add {kind} change
      </Button>
    </div>
  );
}

function TypeFields({ verifier, onChange, context, depth }: { verifier: any; onChange: (verifier: any) => void; context: Context; depth: number }) {
  const set = (patch: any) => onChange({ ...verifier, ...patch });
  switch (verifier.type) {
    case "sql":
      return (
        <>
          <Field label="Query" hint="One read-only SELECT. Bound parameters: :episode_start, :episode_end, :principal_id, :seed.">
            <CodeEditor language="sql" height={110} value={verifier.query ?? ""} onChange={(query) => set({ query })} ariaLabel="Verifier SQL" />
          </Field>
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Run against">
              <Select value={verifier.database ?? "final"} onChange={(event) => set({ database: event.target.value })}>
                <option value="final">Final state</option>
                <option value="initial">Initial state</option>
              </Select>
            </Field>
            <Field label="Expected row count" hint="number or matcher, e.g. {&quot;gte&quot;: 1}">
              <JsonInput ariaLabel="Row count" value={verifier.expect?.row_count} onChange={(row_count) => set({ expect: { ...verifier.expect, row_count } })} placeholder="1" />
            </Field>
            <Field label="Values apply to">
              <Select value={verifier.expect?.rows ?? "first"} onChange={(event) => set({ expect: { ...verifier.expect, rows: event.target.value } })}>
                <option value="first">First row</option>
                <option value="all">All rows</option>
                <option value="any">Any row</option>
              </Select>
            </Field>
          </div>
          <Field label="Expected values" hint="column → literal, or a matcher such as {&quot;contains&quot;: &quot;refund&quot;}, {&quot;gte&quot;: 2}, {&quot;in&quot;: […]}.">
            <JsonInput ariaLabel="Expected values" value={verifier.expect?.values} onChange={(values) => set({ expect: { ...verifier.expect, values } })} placeholder='{"n": 1}' />
          </Field>
        </>
      );
    case "tool_output":
      return (
        <>
          <div className="grid gap-3 md:grid-cols-4">
            <Field label="Tool" className="md:col-span-2">
              <Select value={verifier.tool_name ?? ""} onChange={(event) => set({ tool_name: event.target.value })}>
                <option value="">Choose…</option>
                {context.tools.map((tool) => (
                  <option key={tool}>{tool}</option>
                ))}
              </Select>
            </Field>
            <Field label="Expectation">
              <Select
                value={verifier.count !== null && verifier.count !== undefined ? "count" : verifier.called === false ? "never" : "called"}
                onChange={(event) => set(event.target.value === "count" ? { count: 1, called: null } : { count: null, called: event.target.value === "called" })}
              >
                <option value="called">Called at least once</option>
                <option value="never">Never called</option>
                <option value="count">Called N times</option>
              </Select>
            </Field>
            {verifier.count !== null && verifier.count !== undefined && (
              <Field label="Count" hint="number or matcher">
                <JsonInput ariaLabel="Count" value={verifier.count} onChange={(count) => set({ count: count ?? 1 })} />
              </Field>
            )}
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Arguments match" hint="dotted path → value or matcher">
              <JsonInput ariaLabel="Arguments match" value={verifier.arguments_match} onChange={(arguments_match) => set({ arguments_match })} placeholder='{"ticket_id": "T-1107"}' />
            </Field>
            <Field label="Result match" hint="e.g. ok, data.ticket.status, error.code">
              <JsonInput ariaLabel="Result match" value={verifier.result_match} onChange={(result_match) => set({ result_match })} placeholder='{"ok": true}' />
            </Field>
          </div>
          <Checkbox checked={verifier.only_successful ?? true} onChange={(only_successful) => set({ only_successful })} label="Only count calls that succeeded" />
        </>
      );
    case "state_diff":
      return (
        <>
          <div>
            <p className="mb-1 text-xs font-medium text-muted">Expected changes — each must be present</p>
            <ChangeRows kind="expected" rows={verifier.expected_changes ?? []} onChange={(expected_changes) => set({ expected_changes })} context={context} />
          </div>
          <div>
            <div className="mb-1 flex items-center justify-between">
              <p className="text-xs font-medium text-muted">Allowed changes — anything else is collateral damage</p>
              <Checkbox
                checked={verifier.allowed_changes !== null && verifier.allowed_changes !== undefined}
                onChange={(enabled) => set({ allowed_changes: enabled ? [] : null })}
                label="Check for collateral damage"
              />
            </div>
            {verifier.allowed_changes !== null && verifier.allowed_changes !== undefined ? (
              <ChangeRows kind="allowed" rows={verifier.allowed_changes} onChange={(allowed_changes) => set({ allowed_changes })} context={context} />
            ) : (
              <p className="text-xs text-warning">Without an allowed-changes list this verifier does not detect side effects on other records.</p>
            )}
          </div>
          <Field label="Ignore tables" hint="Comma separated; e.g. audit tables written by every tool.">
            <Input value={(verifier.ignore_tables ?? []).join(", ")} onChange={(event) => set({ ignore_tables: list(event.target.value) })} />
          </Field>
        </>
      );
    case "composite":
      return (
        <>
          <div className="grid gap-3 md:grid-cols-4">
            <Field label="Combine with">
              <Select value={verifier.op ?? "all_of"} onChange={(event) => set({ op: event.target.value })}>
                <option value="all_of">all_of — every one passes</option>
                <option value="any_of">any_of — at least one passes</option>
                <option value="n_of">n_of — at least N pass</option>
                <option value="not">not — the nested one fails</option>
              </Select>
            </Field>
            {verifier.op === "n_of" && (
              <Field label="N">
                <Input type="number" min={1} value={verifier.n ?? 1} onChange={(event) => set({ n: Number(event.target.value) })} />
              </Field>
            )}
          </div>
          {depth < 3 ? (
            <VerifierList verifiers={verifier.verifiers ?? []} onChange={(verifiers) => set({ verifiers })} context={context} depth={depth + 1} />
          ) : (
            <JsonEditor value={verifier.verifiers ?? []} onChange={(verifiers) => set({ verifiers })} ariaLabel="Nested verifiers" />
          )}
        </>
      );
    case "python":
      return (
        <>
          <p className="rounded-md border border-warning/40 bg-warning-soft px-2.5 py-1.5 text-xs text-warning">
            Python verifiers run only inside the sandbox (no network, read-only file system, time and memory limits). Without a sandbox the task cannot be validated or evaluated.
          </p>
          {verifier.source ? (
            <Field label="Source file in the gym package">
              <Input value={verifier.source} onChange={(event) => set({ source: event.target.value })} className="font-mono" />
            </Field>
          ) : (
            <Field label="Code" hint="def verify(initial_db, final_db, trajectory, task) → rlgym_sdk.verifier_result(passed, expected=…, actual=…, explanation=…)">
              <CodeEditor language="python" height={220} value={verifier.code ?? ""} onChange={(code) => set({ code })} ariaLabel="Verifier Python code" />
            </Field>
          )}
        </>
      );
    default:
      return (
        <>
          <p className="rounded-md border border-warning/40 bg-warning-soft px-2.5 py-1.5 text-xs text-warning">
            This installation has no judge model configured, so an LLM-judge verifier is reported as not evaluated. It is non-deterministic by nature and never decides success or the terminal reward.
          </p>
          <Field label="Rubric">
            <Textarea rows={5} value={verifier.rubric ?? ""} onChange={(event) => set({ rubric: event.target.value })} />
          </Field>
          <Field label="Pass threshold (0–1)" className="max-w-40">
            <Input type="number" step={0.05} min={0} max={1} value={verifier.pass_threshold ?? 0.7} onChange={(event) => set({ pass_threshold: Number(event.target.value) })} />
          </Field>
        </>
      );
  }
}

function VerifierCard({ verifier, onChange, onRemove, context, depth }: { verifier: any; onChange: (verifier: any) => void; onRemove: () => void; context: Context; depth: number }) {
  const [open, setOpen] = React.useState(!verifier.query && !verifier.tool_name && verifier.type !== "state_diff" ? true : false);
  const set = (patch: any) => onChange({ ...verifier, ...patch });
  const meta = [...VERIFIER_TYPES, LLM_JUDGE].find((item) => item.value === verifier.type);
  return (
    <div className="rounded-md border border-border">
      <div className="flex items-center gap-2 px-2.5 py-1.5">
        <button type="button" className="flex min-w-0 flex-1 items-center gap-2 text-left" onClick={() => setOpen(!open)} aria-expanded={open}>
          {open ? <ChevronDown className="size-3.5 shrink-0 text-muted" /> : <ChevronRight className="size-3.5 shrink-0 text-muted" />}
          <span className="truncate font-mono text-[12.5px] font-medium">{verifier.id || "(no id)"}</span>
          <Badge tone="outline">{meta?.label ?? verifier.type}</Badge>
          {verifier.required ? <Badge tone="neutral">required</Badge> : <Badge tone="outline">optional</Badge>}
          <span className="truncate text-xs text-muted">{verifier.description}</span>
        </button>
        <span className="tabular text-xs text-subtle">weight {verifier.weight ?? 1}</span>
        <Button size="icon" variant="ghost" aria-label={`Remove verifier ${verifier.id}`} onClick={onRemove}>
          <Trash2 />
        </Button>
      </div>
      {open && (
        <div className="flex flex-col gap-3 border-t border-border p-3">
          <div className="grid gap-3 md:grid-cols-12">
            <Field label="Id" className="md:col-span-3">
              <Input className="font-mono" value={verifier.id ?? ""} onChange={(event) => set({ id: event.target.value.replace(/[^A-Za-z0-9_.-]/g, "_") })} />
            </Field>
            <Field label="Description" className="md:col-span-5">
              <Input value={verifier.description ?? ""} onChange={(event) => set({ description: event.target.value })} placeholder="What this check proves" />
            </Field>
            <Field label="Weight" className="md:col-span-2">
              <Input type="number" min={0} step={0.5} value={verifier.weight ?? 1} onChange={(event) => set({ weight: Number(event.target.value) })} />
            </Field>
            <div className="flex items-end pb-1.5 md:col-span-2">
              <Checkbox checked={!!verifier.required} disabled={verifier.type === "llm_judge"} onChange={(required) => set({ required })} label="Required" />
            </div>
          </div>
          <TypeFields verifier={verifier} onChange={onChange} context={context} depth={depth} />
          <Field label="Failure message" hint="Shown in the evaluation report when this check fails.">
            <Input value={verifier.failure_message ?? ""} onChange={(event) => set({ failure_message: event.target.value || null })} />
          </Field>
        </div>
      )}
    </div>
  );
}

export function VerifierList({ verifiers, onChange, context, depth = 0 }: { verifiers: any[]; onChange: (verifiers: any[]) => void; context: Context; depth?: number }) {
  const [type, setType] = React.useState("sql");
  const file = React.useRef<HTMLInputElement>(null);

  const importFile = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const selected = event.target.files?.[0];
    event.target.value = "";
    if (!selected) return;
    try {
      const parsed = JSON.parse(await selected.text());
      const incoming: any[] = (Array.isArray(parsed) ? parsed : parsed.verifiers ? parsed.verifiers : [parsed]).map((item: any) => item.verifier ?? item);
      if (!incoming.every((item) => item && typeof item === "object" && item.type)) throw new Error("Every entry needs a `type`.");
      const taken = new Set(verifiers.map((verifier) => verifier.id));
      onChange([...verifiers, ...incoming.map((item, index) => ({ ...item, id: item.id && !taken.has(item.id) ? item.id : `${item.type}_${verifiers.length + index + 1}` }))]);
      toast.success(`Added ${incoming.length} verifier${incoming.length === 1 ? "" : "s"} from ${selected.name}`);
    } catch (error) {
      toast.error(`Could not read ${selected.name}: ${error instanceof Error ? error.message : "invalid JSON"}`);
    }
  };

  return (
    <div className="flex flex-col gap-2">
      {verifiers.length === 0 && <p className="rounded-md border border-dashed border-border px-3 py-4 text-center text-xs text-muted">{depth ? "No nested verifiers yet." : "No verifiers yet. A task needs at least one, and a state-diff verifier with allowed changes to catch side effects."}</p>}
      {verifiers.map((verifier, index) => (
        <VerifierCard
          key={index}
          verifier={verifier}
          context={context}
          depth={depth}
          onChange={(next) => onChange(verifiers.map((item, itemIndex) => (itemIndex === index ? next : item)))}
          onRemove={() => onChange(verifiers.filter((_, itemIndex) => itemIndex !== index))}
        />
      ))}
      <div className="flex flex-wrap items-center gap-2">
        <Select aria-label="Verifier type" className="w-44" value={type} onChange={(event) => setType(event.target.value)}>
          {VERIFIER_TYPES.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </Select>
        <Button size="sm" onClick={() => onChange([...verifiers, newVerifier(type, verifiers)])}>
          <Plus /> Add verifier
        </Button>
        {depth === 0 && (
          <>
            <Button size="sm" variant="ghost" onClick={() => file.current?.click()}>
              <Upload /> Upload verifier JSON
            </Button>
            <input ref={file} type="file" accept="application/json,.json" className="hidden" onChange={importFile} />
          </>
        )}
        <span className="text-xs text-subtle">{VERIFIER_TYPES.find((item) => item.value === type)?.hint}</span>
      </div>
    </div>
  );
}
