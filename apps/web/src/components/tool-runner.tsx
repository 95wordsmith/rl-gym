"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { BookOpen, Eraser, ListStart, Play, RefreshCw, Search } from "lucide-react";
import * as React from "react";

import { api } from "@/lib/api";
import { argumentProblems, orderedProperties, resolveSchema, typeName } from "@/lib/schema";
import { cn, duration, plural, pretty, rowsChanged } from "@/lib/utils";

import { JsonEditor } from "./code-editor";
import { Empty, InlineError, JsonPanel, Loading } from "./common";
import { ToolBadges, ToolSchema, type ToolErrorInfo, type ToolInfo } from "./tool-schema";
import { Badge, Button, Field, Input, Select, Switch, Textarea } from "./ui/primitives";

export type { ToolInfo } from "./tool-schema";

// ------------------------------------------------------------------------- form generated from a JSON Schema
function baseType(schema: any): string {
  if (schema?.anyOf || schema?.oneOf) return "any";
  const type = Array.isArray(schema?.type) ? schema.type.find((item: string) => item !== "null") : schema?.type;
  return type ?? (schema?.enum ? "string" : "any");
}

/**
 * Inputs for a tool's arguments, derived from its JSON Schema. Empty fields are left out of the call, so
 * optional parameters keep their defaults and the tool's own validation reports what is missing.
 */
export function SchemaForm({ schema, value, onChange }: { schema: any; value: Record<string, any>; onChange: (value: Record<string, any>) => void }) {
  const properties = orderedProperties(schema);
  const required: string[] = schema?.required ?? [];
  const setField = (name: string, next: any) => {
    const copy = { ...value };
    if (next === undefined) delete copy[name];
    else copy[name] = next;
    onChange(copy);
  };

  if (properties.length === 0) return <p className="text-xs text-muted">This tool takes no arguments.</p>;
  return (
    <div className="grid gap-3 @md:grid-cols-2">
      {properties.map(([name, raw]) => {
        const { schema: property, nullable } = resolveSchema(raw, schema);
        const type = baseType(property);
        const current = value[name];
        const label = name;
        const hint = (
          <>
            <span className="font-mono">{typeName(property, schema)}</span>
            {property.description ? ` — ${property.description}` : ""}
          </>
        );
        let control: React.ReactNode;
        if (property.enum) {
          control = (
            <Select value={current ?? ""} onChange={(event) => setField(name, event.target.value === "" ? undefined : property.enum.find((option: any) => String(option) === event.target.value))}>
              <option value="">{required.includes(name) ? "Choose…" : "(not set)"}</option>
              {property.enum.map((option: any) => (
                <option key={String(option)} value={option}>
                  {String(option)}
                </option>
              ))}
            </Select>
          );
        } else if (type === "boolean") {
          control = (
            <Select value={current === undefined ? "" : String(current)} onChange={(event) => setField(name, event.target.value === "" ? undefined : event.target.value === "true")}>
              <option value="">(not set)</option>
              <option value="true">true</option>
              <option value="false">false</option>
            </Select>
          );
        } else if (type === "integer" || type === "number") {
          control = <Input type="number" step={type === "integer" ? 1 : "any"} min={property.minimum} max={property.maximum} value={current ?? ""} onChange={(event) => setField(name, event.target.value === "" ? undefined : Number(event.target.value))} />;
        } else if (type === "array" && (!property.items?.type || property.items.type === "string")) {
          control = <ListField value={current} onChange={(next) => setField(name, next)} />;
        } else if (type === "array" || type === "object" || type === "any") {
          control = <JsonField value={current} onChange={(next) => setField(name, next)} />;
        } else if ((property.maxLength ?? 0) > 300 || /body|description|notes|content|message|text/.test(name)) {
          control = <Textarea rows={3} value={current ?? ""} onChange={(event) => setField(name, event.target.value === "" ? undefined : event.target.value)} />;
        } else {
          control = <Input value={current ?? ""} onChange={(event) => setField(name, event.target.value === "" ? undefined : event.target.value)} />;
        }
        return (
          <Field key={name} label={label} required={required.includes(name)} hint={hint} className={cn((type === "object" || type === "any" || (type === "array" && property.items?.type !== "string")) && "@md:col-span-2")}>
            {control}
            {nullable && (
              <label className="mt-0.5 flex items-center gap-1.5 text-xs text-muted">
                <input type="checkbox" className="accent-[var(--accent)]" checked={current === null} onChange={(event) => setField(name, event.target.checked ? null : undefined)} /> send <span className="font-mono">null</span>
              </label>
            )}
          </Field>
        );
      })}
    </div>
  );
}

/** A list of texts, typed with commas. Items that contain commas themselves are edited as JSON. */
function ListField({ value, onChange, ...field }: { value: unknown; onChange: (value: any) => void }) {
  const [text, setText] = React.useState(Array.isArray(value) ? value.join(", ") : "");
  const [asJson] = React.useState(() => Array.isArray(value) && value.some((item) => String(item).includes(",")));
  if (asJson) return <JsonField value={value} onChange={onChange} {...field} />;
  return (
    <Input
      {...field}
      value={text}
      placeholder="comma, separated, values"
      onChange={(event) => {
        setText(event.target.value);
        const items = event.target.value.split(",").map((item) => item.trim()).filter(Boolean);
        onChange(items.length ? items : undefined);
      }}
    />
  );
}

function JsonField({ value, onChange, ...field }: { value: unknown; onChange: (value: any) => void }) {
  const [text, setText] = React.useState(value === undefined ? "" : JSON.stringify(value, null, 2));
  const [bad, setBad] = React.useState(false);
  return (
    <Textarea
      {...field}
      className="font-mono text-[12px]"
      aria-invalid={bad}
      placeholder="JSON"
      rows={Math.min(12, Math.max(2, text.split("\n").length))}
      value={text}
      onChange={(event) => {
        setText(event.target.value);
        if (!event.target.value.trim()) {
          setBad(false);
          onChange(undefined);
          return;
        }
        try {
          onChange(JSON.parse(event.target.value));
          setBad(false);
        } catch {
          setBad(true);
        }
      }}
    />
  );
}

// ---------------------------------------------------------------------------------------------- tool runner
export interface ToolSample {
  label: string;
  origin: "author" | "test_case" | "generated";
  arguments: Record<string, any>;
  works: boolean | null;
  note: string;
  before: Array<{ tool_name: string; arguments: Record<string, any> }>;
}

export interface ToolCall {
  tool_name: string;
  arguments: Record<string, any>;
}

interface Samples {
  samples: ToolSample[];
  errors: ToolErrorInfo[];
}

const RAW_KEY = "rlgym.tool-runner.raw";

/**
 * Pick a tool, read its schema, adjust the ready-made arguments, execute it in an environment instance and inspect
 * the result. The arguments start as a call that was tried on this very database (and undone), so "Execute" works
 * before anything is typed.
 */
export function ToolRunner({
  instanceId,
  tools,
  onExecuted,
  disabled,
  initialTool,
  executeLabel = "Execute",
  generation = 0,
}: {
  instanceId: string;
  tools: ToolInfo[];
  onExecuted?: (result: any, call: ToolCall) => void;
  disabled?: string;
  initialTool?: string;
  executeLabel?: string;
  /** Counts how often the instance was started again: the ready-made arguments are then looked up anew. */
  generation?: number;
}) {
  const [search, setSearch] = React.useState("");
  const [selected, setSelected] = React.useState<string>(initialTool ?? tools[0]?.name ?? "");
  const [sampleIndex, setSampleIndex] = React.useState(0);
  /** What the user typed; `null` while the sample is shown as it came. */
  const [edited, setEdited] = React.useState<Record<string, any> | null>(null);
  const [raw, setRaw] = React.useState(() => typeof window !== "undefined" && window.localStorage.getItem(RAW_KEY) === "1");
  const [round, setRound] = React.useState(0);
  /** Changes whenever the arguments are replaced as a whole, so the inputs start over — never while typing. */
  const [formKey, setFormKey] = React.useState(0);
  const [showSchema, setShowSchema] = React.useState(true);
  const tool = tools.find((item) => item.name === selected) ?? tools[0];
  const listRef = React.useRef<HTMLUListElement>(null);
  React.useEffect(() => {
    // A tool opened by a link may be far down the list.
    const entry = listRef.current?.querySelector<HTMLElement>("[data-selected=true]");
    if (listRef.current && entry) listRef.current.scrollTop = Math.max(0, entry.offsetTop - listRef.current.offsetTop - 80);
  }, []);
  const path = `/envs/${instanceId}/tools/${tool?.name}/samples`;

  const samples = useQuery<Samples>({ queryKey: ["tool-samples", instanceId, generation, tool?.name, round], queryFn: () => api(path), enabled: !!tool, staleTime: Infinity, gcTime: 60_000, retry: false });
  const list = samples.data?.samples ?? [];
  const sample = list[Math.min(sampleIndex, Math.max(0, list.length - 1))];
  const args = edited ?? sample?.arguments ?? {};

  const replace = (next: Record<string, any> | null, index = sampleIndex) => {
    setEdited(next);
    setSampleIndex(index);
    setFormKey((value) => value + 1);
  };
  const fresh = () => {
    replace(null, 0);
    setRound((value) => value + 1);
  };
  const run = useMutation({
    mutationFn: (call: ToolCall) => api(`/envs/${instanceId}/tools/${call.tool_name}`, { body: call.arguments }),
    onSuccess: (result, call) => onExecuted?.(result, call),
  });
  const prepare = useMutation({
    mutationFn: async () => {
      // Every step is looked up again after the one before it: later calls use what earlier ones created.
      const steps = sample?.before.length ?? 0;
      for (let index = 0; index < steps; index += 1) {
        const now: Samples = await api(path);
        const step = now.samples.find((item) => item.before.length)?.before[index];
        if (!step) break;
        const result = await api(`/envs/${instanceId}/tools/${step.tool_name}`, { body: step.arguments });
        onExecuted?.(result, step);
        if (result.info?.tool_status === "error") throw new Error(`${step.tool_name} was refused: ${result.observation?.data?.error?.message ?? "unknown reason"}`);
      }
    },
    onSettled: fresh,
  });
  const choose = (name: string) => {
    setSelected(name);
    fresh();
    run.reset();
    prepare.reset();
  };

  if (!tool) return <Empty title="This gym has no tools" />;
  const visible = tools.filter((item) => `${item.name} ${item.description}`.toLowerCase().includes(search.toLowerCase()));
  const problems = samples.isPending ? [] : argumentProblems(tool.input_schema, args);
  const result = run.data;
  const info = result?.info;
  const changes = rowsChanged(info);
  const failed = info?.tool_status === "error";
  const execute = () => {
    // Keep what was sent on screen next to its result, also when the database (and so the sample) has changed.
    setEdited(args);
    run.mutate({ tool_name: tool.name, arguments: args });
  };

  return (
    // The panel is shown in places of very different width, so its layout follows its own width, not the window's.
    <div className="@container" data-testid="tool-runner">
      <div className="flex min-h-96 flex-col @2xl:flex-row">
        <div className="shrink-0 border-b border-border @2xl:w-60 @2xl:border-b-0 @2xl:border-r">
          <div className="relative p-2">
            <Search className="pointer-events-none absolute left-4 top-4 size-4 text-subtle" />
            <Input aria-label="Filter tools" className="pl-8" placeholder={`Filter ${tools.length} tools…`} value={search} onChange={(event) => setSearch(event.target.value)} />
          </div>
          <ul ref={listRef} className="scroll-thin max-h-56 overflow-y-auto px-1.5 pb-1.5 @2xl:max-h-[760px]">
            {visible.map((item) => (
              <li key={item.name} data-selected={item.name === tool.name}>
                <button type="button" onClick={() => choose(item.name)} className={cn("flex w-full items-center gap-2 rounded px-2 py-1 text-left hover:bg-surface-2", item.name === tool.name && "bg-surface-2")}>
                  <span className={cn("size-1.5 shrink-0 rounded-full", item.read_only ? "bg-subtle" : "bg-warning")} title={item.read_only ? "read-only" : "changes state"} />
                  <span className={cn("truncate font-mono text-[12px]", item.name === tool.name && "font-medium")}>{item.name}</span>
                </button>
              </li>
            ))}
            {visible.length === 0 && <li className="px-2 py-2 text-xs text-muted">No tool matches.</li>}
          </ul>
        </div>

        <div className="@container flex min-w-0 flex-1 flex-col gap-3 p-3.5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-sm font-semibold">{tool.name}</span>
              <ToolBadges tool={tool} />
              <Button size="sm" variant="ghost" className="ml-auto" aria-expanded={showSchema} onClick={() => setShowSchema(!showSchema)}>
                <BookOpen /> {showSchema ? "Hide schema" : "Show schema"}
              </Button>
            </div>
            <p className="mt-1 whitespace-pre-line text-[13px] text-muted">{tool.description}</p>
          </div>
          {showSchema && <ToolSchema key={tool.name} tool={tool} errors={samples.data?.errors} />}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-medium text-muted">Arguments</p>
            <div className="flex flex-wrap items-center gap-2">
              {list.length > 1 && (
                <Select
                  aria-label="Choose a sample"
                  className="h-7 w-60 text-xs"
                  value={edited ? "" : String(sampleIndex)}
                  onChange={(event) => {
                    if (event.target.value !== "") replace(null, Number(event.target.value));
                  }}
                >
                  {edited && <option value="">Edited — choose a sample…</option>}
                  {list.map((item, index) => (
                    <option key={index} value={index}>
                      {item.label.slice(0, 70)}
                      {item.before.length ? " (needs other calls first)" : ""}
                    </option>
                  ))}
                </Select>
              )}
              <Button size="sm" variant="ghost" title="Look up values that exist in the database as it is now" loading={samples.isFetching} onClick={fresh}>
                <RefreshCw /> Fresh sample
              </Button>
              <Button size="sm" variant="ghost" onClick={() => replace({})}>
                <Eraser /> Clear
              </Button>
              <Switch
                id={`raw-${instanceId}`}
                label="Edit as JSON"
                checked={raw}
                onCheckedChange={(value) => {
                  setRaw(value);
                  window.localStorage.setItem(RAW_KEY, value ? "1" : "0");
                }}
              />
            </div>
          </div>
          {!edited && sample && <SampleNote sample={sample} preparing={prepare.isPending} disabled={disabled} onPrepare={() => prepare.mutate()} />}
          <InlineError error={prepare.error ?? samples.error} />
          {samples.isPending ? (
            <Loading label="Looking up a working example…" className="py-6" />
          ) : raw ? (
            <JsonEditor
              key={`${tool.name}-${formKey}-${samples.dataUpdatedAt}`}
              value={args}
              schema={tool.input_schema}
              onChange={(next) => setEdited(next && typeof next === "object" && !Array.isArray(next) ? next : {})}
              height={Math.min(420, Math.max(160, (pretty(args).split("\n").length + 2) * 18))}
              ariaLabel="Tool arguments"
            />
          ) : (
            <SchemaForm key={`${tool.name}-${formKey}-${samples.dataUpdatedAt}`} schema={tool.input_schema} value={args} onChange={setEdited} />
          )}
          {problems.length > 0 && (
            <ul className="list-disc pl-5 text-xs text-warning" aria-label="Problems with the arguments">
              {problems.slice(0, 5).map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
              {problems.length > 5 && <li>… and {problems.length - 5} more</li>}
            </ul>
          )}

          <div className="flex items-center gap-3">
            <Button variant="primary" size="sm" loading={run.isPending} disabled={!!disabled || samples.isPending || prepare.isPending} title={disabled} onClick={execute}>
              <Play /> {executeLabel}
            </Button>
            <span className="truncate font-mono text-[11px] text-subtle">{pretty(args).replace(/\s+/g, " ")}</span>
          </div>
          {disabled && <p className="text-xs text-warning">{disabled}</p>}
          <InlineError error={run.error} />

          {result && (
            <div className="flex flex-col gap-2 border-t border-border pt-3" data-testid="tool-result">
              <p className="flex flex-wrap items-center gap-2 text-xs">
                <Badge tone={failed ? "danger" : "success"}>{failed ? (info.error_code ?? "error") : "ok"}</Badge>
                <span className="text-muted">
                  call {info.step_index + 1} · {duration(info.duration_ms)} · environment time {info.env_time}
                </span>
                {changes.own ? <Badge tone="warning">{plural(changes.own, "row")} changed</Badge> : <span className="text-muted">no state change</span>}
                {changes.total > 0 && changes.total !== changes.own && <span className="text-muted">{plural(changes.total, "row differs", "rows differ")} from the start</span>}
                {result.terminated && <Badge tone="info">episode ended</Badge>}
              </p>
              {failed && result.observation?.data?.error && <p className="text-[13px] text-danger">{result.observation.data.error.message}</p>}
              <JsonPanel label="Result" value={result.observation?.data ?? result.observation?.text} defaultOpen maxHeight={360} tone={failed ? "danger" : undefined} />
              {!!changes.own && <JsonPanel label="State changes by table" value={changes.tables} defaultOpen />}
              {info.events?.length > 0 && <JsonPanel label={`Audit events (${info.events.length})`} value={info.events} />}
              {info.gym_bugs?.length > 0 && <JsonPanel label="Gym bugs reported by the platform" value={info.gym_bugs} tone="danger" defaultOpen />}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function SampleNote({ sample, preparing, disabled, onPrepare }: { sample: ToolSample; preparing: boolean; disabled?: string; onPrepare: () => void }) {
  const needs = sample.before.length > 0;
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
      <Badge tone={needs || sample.works === false ? "warning" : sample.works ? "success" : "neutral"}>{needs ? "needs other calls first" : sample.works ? "works on this database" : sample.works === false ? "refused as it stands" : "not tried"}</Badge>
      <span>{sample.works && !needs && !sample.note ? "A ready-made call. Change any value, or execute it as it is." : sample.note}</span>
      {needs && (
        <Button size="sm" loading={preparing} disabled={!!disabled} onClick={onPrepare} title={sample.before.map((step) => step.tool_name).join(" → ")}>
          <ListStart /> Run {sample.before.map((step) => step.tool_name).join(", then ")}
        </Button>
      )}
    </div>
  );
}
