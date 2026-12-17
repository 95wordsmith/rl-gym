"use client";

import { AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, CircleSlash, Play, Plus, Trash2, Upload, XCircle } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { cn } from "@/lib/utils";

import { CodeEditor, JsonEditor } from "./code-editor";
import { JsonPanel } from "./common";
import { ListInput } from "./list-input";
import { Badge, Button, Checkbox, Field, Input, Select, Textarea, type Tone } from "./ui/primitives";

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

/** Trying verifiers out: how to start a trial, and what the last one said about a verifier. */
export interface VerifierTrials {
  run: (id: string) => void;
  /** The verifier being tried; `"*"` when all of them are. */
  running: string | null;
  resultOf: (verifier: any) => { entry: any; stale: boolean } | null;
}

/** Text input for a small JSON value (pk lists, where-clauses); empty means "not set". */
function JsonInput({ value, onChange, placeholder, ariaLabel }: { value: unknown; onChange: (value: any) => void; placeholder?: string; ariaLabel: string }) {
  const incoming = value === null || value === undefined ? "" : JSON.stringify(value);
  const [state, setState] = React.useState({ text: incoming, known: incoming, bad: false });
  // The value was replaced from outside (a verifier above was removed, a suggestion was taken over).
  if (incoming !== state.known) setState({ text: incoming, known: incoming, bad: false });
  return (
    <Input
      aria-label={ariaLabel}
      aria-invalid={state.bad}
      className="font-mono text-[12px]"
      placeholder={placeholder}
      value={state.text}
      onChange={(event) => {
        const text = event.target.value;
        if (!text.trim()) {
          setState({ text, known: "", bad: false });
          onChange(null);
          return;
        }
        try {
          const parsed = JSON.parse(text);
          setState({ text, known: parsed === null ? "" : JSON.stringify(parsed), bad: false });
          onChange(parsed);
        } catch {
          setState((current) => ({ ...current, text, bad: true }));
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
                <ListInput value={row.ops ?? ["insert", "update", "delete"]} onChange={(ops) => update(index, { ops })} placeholder="insert, update, delete" />
              </Field>
              <Field label="Only these primary keys" hint="JSON list; empty = any" className="md:col-span-2">
                <JsonInput ariaLabel="Primary keys" value={row.pk} onChange={(pk) => update(index, { pk })} placeholder='["T-1107"]' />
              </Field>
              <Field label="Only these columns" hint="for updates" className="md:col-span-2">
                <ListInput value={row.columns ?? []} onChange={(columns) => update(index, { columns: columns.length ? columns : null })} placeholder="status, updated_at" />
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
            <ListInput value={verifier.ignore_tables ?? []} onChange={(ignore_tables) => set({ ignore_tables })} />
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

const VERDICTS: Record<string, { label: string; tone: Tone }> = {
  works: { label: "works", tone: "success" },
  guard: { label: "works as a guard", tone: "success" },
  passes: { label: "passes", tone: "success" },
  always_passes: { label: "always passes", tone: "warning" },
  no_solution: { label: "no solution yet", tone: "neutral" },
  solution_failed: { label: "solution failed", tone: "warning" },
  not_run: { label: "not run", tone: "neutral" },
  fails: { label: "fails", tone: "danger" },
  inverted: { label: "wrong way round", tone: "danger" },
  error: { label: "does not work", tone: "danger" },
  invalid: { label: "incomplete", tone: "danger" },
};

function Outcome({ title, result }: { title: string; result: any }) {
  if (!result) {
    return (
      <div className="rounded-md border border-dashed border-border px-2.5 py-2 text-xs text-muted">
        <p className="font-medium">{title}</p>
        <p>Not run.</p>
      </div>
    );
  }
  const Icon = result.error ? AlertTriangle : result.passed ? CheckCircle2 : XCircle;
  return (
    <div className="flex min-w-0 flex-col gap-1.5 rounded-md border border-border px-2.5 py-2 text-xs">
      <p className="flex items-center gap-1.5 font-medium">
        <Icon className={cn("size-3.5 shrink-0", result.error ? "text-warning" : result.passed ? "text-success" : "text-danger")} />
        {title}: {result.error ? "could not run" : result.passed ? "passes" : "fails"}
      </p>
      <p className="break-words text-muted">{result.error ?? result.explanation}</p>
      {result.expected !== null && result.expected !== undefined && <JsonPanel label="Expected" value={result.expected} maxHeight={160} />}
      {result.actual !== null && result.actual !== undefined && <JsonPanel label="Found" value={result.actual} defaultOpen={!result.passed} maxHeight={160} />}
      {(result.children ?? []).map((child: any) => (
        <Outcome key={child.id} title={child.id} result={child} />
      ))}
    </div>
  );
}

function TrialResult({ entry, stale }: { entry: any; stale: boolean }) {
  const verdict = VERDICTS[entry.verdict] ?? { label: entry.verdict, tone: "neutral" as Tone };
  const good = verdict.tone === "success";
  // What needs attention is shown at once; the rest on request.
  const [open, setOpen] = React.useState(!good);
  const runs = entry.now ? [["On the working copy", entry.now]] : entry.before || entry.after ? [["Before the solution", entry.before], ["After the solution", entry.after]] : [];
  return (
    <div className={cn("border-t border-border px-2.5 py-2", stale && "opacity-60")} data-testid="verifier-result" data-verdict={entry.verdict} data-stale={stale}>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        {entry.verdict === "not_run" ? <CircleSlash className="size-3.5 text-subtle" /> : good ? <CheckCircle2 className="size-3.5 text-success" /> : verdict.tone === "danger" ? <XCircle className="size-3.5 text-danger" /> : <AlertTriangle className="size-3.5 text-warning" />}
        <Badge tone={verdict.tone}>{verdict.label}</Badge>
        <span className="min-w-0 flex-1 text-muted">{stale ? "Something changed since this was tried. Run it again." : entry.advice}</span>
        {runs.length > 0 && (
          <button type="button" className="text-accent hover:underline" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? "Hide details" : "Details"}
          </button>
        )}
      </div>
      {open && runs.length > 0 && (
        <div className={cn("mt-2 grid items-start gap-2", runs.length > 1 && "md:grid-cols-2")}>
          {runs.map(([title, result]) => (
            <Outcome key={title} title={title} result={result} />
          ))}
        </div>
      )}
    </div>
  );
}

function VerifierCard({ verifier, defaultOpen, onChange, onRemove, context, depth, trials }: { verifier: any; defaultOpen: boolean; onChange: (verifier: any) => void; onRemove: () => void; context: Context; depth: number; trials?: VerifierTrials }) {
  const [open, setOpen] = React.useState(defaultOpen);
  const set = (patch: any) => onChange({ ...verifier, ...patch });
  const meta = [...VERIFIER_TYPES, LLM_JUDGE].find((item) => item.value === verifier.type);
  const trial = trials?.resultOf(verifier);
  return (
    <div className="rounded-md border border-border" data-testid="verifier" data-verifier={verifier.id}>
      <div className="flex items-center gap-2 px-2.5 py-1.5">
        <button type="button" className="flex min-w-0 flex-1 items-center gap-2 text-left" onClick={() => setOpen(!open)} aria-expanded={open}>
          {open ? <ChevronDown className="size-3.5 shrink-0 text-muted" /> : <ChevronRight className="size-3.5 shrink-0 text-muted" />}
          <span className="truncate font-mono text-[12.5px] font-medium">{verifier.id || "(no id)"}</span>
          <Badge tone="outline">{meta?.label ?? verifier.type}</Badge>
          {verifier.required ? <Badge tone="neutral">required</Badge> : <Badge tone="outline">optional</Badge>}
          <span className="truncate text-xs text-muted">{verifier.description}</span>
        </button>
        <span className="tabular text-xs text-subtle">weight {verifier.weight ?? 1}</span>
        {trials && (
          <Button size="sm" aria-label={`Run verifier ${verifier.id}`} loading={trials.running === verifier.id} disabled={!verifier.id || trials.running !== null} onClick={() => trials.run(verifier.id)}>
            <Play /> Run
          </Button>
        )}
        <Button size="icon" variant="ghost" aria-label={`Remove verifier ${verifier.id}`} onClick={onRemove}>
          <Trash2 />
        </Button>
      </div>
      {trial && <TrialResult key={`${trial.entry.verdict}`} entry={trial.entry} stale={trial.stale} />}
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

export function VerifierList({ verifiers, onChange, context, depth = 0, trials }: { verifiers: any[]; onChange: (verifiers: any[]) => void; context: Context; depth?: number; trials?: VerifierTrials }) {
  const [type, setType] = React.useState("sql");
  /** The verifier that was just added opens by itself, ready to be filled in. */
  const [added, setAdded] = React.useState<string | null>(null);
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
          defaultOpen={verifier.id === added}
          context={context}
          depth={depth}
          trials={trials}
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
        <Button
          size="sm"
          onClick={() => {
            const verifier = newVerifier(type, verifiers);
            setAdded(verifier.id);
            onChange([...verifiers, verifier]);
          }}
        >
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
