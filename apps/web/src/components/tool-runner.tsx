"use client";

import { useMutation } from "@tanstack/react-query";
import { Play, Search } from "lucide-react";
import * as React from "react";

import { api } from "@/lib/api";
import { cn, duration, pretty } from "@/lib/utils";

import { JsonEditor } from "./code-editor";
import { Empty, InlineError, JsonPanel } from "./common";
import { Badge, Button, Field, Input, Select, Switch, Textarea } from "./ui/primitives";

// ------------------------------------------------------------------------- form generated from a JSON Schema
function baseType(schema: any): string {
  const type = Array.isArray(schema?.type) ? schema.type.find((item: string) => item !== "null") : schema?.type;
  return type ?? (schema?.enum ? "string" : "any");
}

function typeLabel(schema: any): string {
  const type = Array.isArray(schema?.type) ? schema.type.join(" | ") : (schema?.type ?? "any");
  if (schema?.enum) return `${type} · one of ${schema.enum.length}`;
  if (baseType(schema) === "array" && schema.items?.type) return `${schema.items.type}[]`;
  return type;
}

/**
 * Inputs for a tool's arguments, derived from its JSON Schema. Empty fields are left out of the call, so
 * optional parameters keep their defaults and the tool's own validation reports what is missing.
 */
export function SchemaForm({ schema, value, onChange }: { schema: any; value: Record<string, any>; onChange: (value: Record<string, any>) => void }) {
  const properties: Record<string, any> = schema?.properties ?? {};
  const required: string[] = schema?.required ?? [];
  const names = Object.keys(properties);
  const setField = (name: string, next: any) => {
    const copy = { ...value };
    if (next === undefined) delete copy[name];
    else copy[name] = next;
    onChange(copy);
  };

  if (names.length === 0) return <p className="text-xs text-muted">This tool takes no arguments.</p>;
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {names.map((name) => {
        const property = properties[name];
        const type = baseType(property);
        const current = value[name];
        const nullable = Array.isArray(property.type) && property.type.includes("null");
        const label = name;
        const hint = (
          <>
            <span className="font-mono">{typeLabel(property)}</span>
            {property.description ? ` — ${property.description}` : ""}
          </>
        );
        let control: React.ReactNode;
        if (property.enum) {
          control = (
            <Select value={current ?? ""} onChange={(event) => setField(name, event.target.value === "" ? undefined : event.target.value)}>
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
          control = <Input value={Array.isArray(current) ? current.join(", ") : ""} placeholder="comma, separated, values" onChange={(event) => setField(name, event.target.value.trim() === "" ? undefined : event.target.value.split(",").map((item) => item.trim()).filter(Boolean))} />;
        } else if (type === "array" || type === "object" || type === "any") {
          control = <JsonField value={current} onChange={(next) => setField(name, next)} />;
        } else if ((property.maxLength ?? 0) > 300 || /body|description|notes|content|message|text/.test(name)) {
          control = <Textarea rows={3} value={current ?? ""} onChange={(event) => setField(name, event.target.value === "" ? undefined : event.target.value)} />;
        } else {
          control = <Input value={current ?? ""} onChange={(event) => setField(name, event.target.value === "" ? undefined : event.target.value)} />;
        }
        return (
          <Field key={name} label={label} required={required.includes(name)} hint={hint} className={cn((type === "object" || type === "any") && "md:col-span-2")}>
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

function JsonField({ value, onChange }: { value: unknown; onChange: (value: any) => void }) {
  const [text, setText] = React.useState(value === undefined ? "" : JSON.stringify(value));
  const [bad, setBad] = React.useState(false);
  return (
    <Input
      className="font-mono text-[12px]"
      aria-invalid={bad}
      placeholder="JSON"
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
export interface ToolInfo {
  name: string;
  description: string;
  read_only: boolean;
  permissions?: string[];
  input_schema: any;
  output_schema?: any;
  examples?: Array<{ input: any; output_summary?: string }>;
}

/** Pick a tool, fill in its arguments, execute it in an environment instance and inspect the result. */
export function ToolRunner({ instanceId, tools, onExecuted, disabled, initialTool }: { instanceId: string; tools: ToolInfo[]; onExecuted?: (result: any) => void; disabled?: string; initialTool?: string }) {
  const [search, setSearch] = React.useState("");
  const [selected, setSelected] = React.useState<string>(initialTool ?? tools[0]?.name ?? "");
  const [args, setArgs] = React.useState<Record<string, any>>({});
  const [raw, setRaw] = React.useState(false);
  const tool = tools.find((item) => item.name === selected) ?? tools[0];

  const run = useMutation({
    mutationFn: () => api(`/envs/${instanceId}/tools/${tool.name}`, { body: args }),
    onSuccess: (result) => onExecuted?.(result),
  });
  const choose = (name: string) => {
    setSelected(name);
    setArgs({});
    run.reset();
  };

  if (!tool) return <Empty title="This gym has no tools" />;
  const visible = tools.filter((item) => `${item.name} ${item.description}`.toLowerCase().includes(search.toLowerCase()));
  const result = run.data;
  const info = result?.info;
  const failed = info?.tool_status === "error";

  return (
    <div className="flex min-h-96 flex-col md:flex-row">
      <div className="shrink-0 border-b border-border md:w-64 md:border-b-0 md:border-r">
        <div className="relative p-2">
          <Search className="pointer-events-none absolute left-4 top-4 size-4 text-subtle" />
          <Input aria-label="Filter tools" className="pl-8" placeholder="Filter tools…" value={search} onChange={(event) => setSearch(event.target.value)} />
        </div>
        <ul className="scroll-thin max-h-[520px] overflow-y-auto px-1.5 pb-1.5">
          {visible.map((item) => (
            <li key={item.name}>
              <button type="button" onClick={() => choose(item.name)} className={cn("flex w-full items-center gap-2 rounded px-2 py-1 text-left hover:bg-surface-2", item.name === tool.name && "bg-surface-2")}>
                <span className={cn("size-1.5 shrink-0 rounded-full", item.read_only ? "bg-subtle" : "bg-warning")} title={item.read_only ? "read-only" : "changes state"} />
                <span className={cn("truncate font-mono text-[12px]", item.name === tool.name && "font-medium")}>{item.name}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div className="flex min-w-0 flex-1 flex-col gap-3 p-3.5">
        <div>
          <p className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-semibold">{tool.name}</span>
            <Badge tone={tool.read_only ? "neutral" : "warning"}>{tool.read_only ? "read-only" : "changes state"}</Badge>
            {(tool.permissions ?? []).map((permission) => (
              <Badge key={permission} tone="outline">
                {permission}
              </Badge>
            ))}
          </p>
          <p className="mt-1 text-[13px] text-muted">{tool.description}</p>
        </div>

        <div className="flex items-center justify-between">
          <p className="text-xs font-medium text-muted">Arguments</p>
          <div className="flex items-center gap-3">
            {(tool.examples ?? []).length > 0 && (
              <Select aria-label="Load an example" className="h-7 w-44 text-xs" value="" onChange={(event) => event.target.value !== "" && setArgs(tool.examples![Number(event.target.value)].input ?? {})}>
                <option value="">Load an example…</option>
                {tool.examples!.map((example, index) => (
                  <option key={index} value={index}>
                    {example.output_summary?.slice(0, 60) ?? `Example ${index + 1}`}
                  </option>
                ))}
              </Select>
            )}
            <Switch id={`raw-${instanceId}`} label="Edit as JSON" checked={raw} onCheckedChange={setRaw} />
          </div>
        </div>
        {raw ? <JsonEditor value={args} onChange={(next) => setArgs(next && typeof next === "object" && !Array.isArray(next) ? next : {})} height={160} ariaLabel="Tool arguments" /> : <SchemaForm key={tool.name} schema={tool.input_schema} value={args} onChange={setArgs} />}

        <div className="flex items-center gap-3">
          <Button variant="primary" size="sm" loading={run.isPending} disabled={!!disabled} title={disabled} onClick={() => run.mutate()}>
            <Play /> Execute
          </Button>
          <span className="truncate font-mono text-[11px] text-subtle">{pretty(args).replace(/\s+/g, " ")}</span>
        </div>
        {disabled && <p className="text-xs text-warning">{disabled}</p>}
        <InlineError error={run.error} />

        {result && (
          <div className="flex flex-col gap-2 border-t border-border pt-3">
            <p className="flex flex-wrap items-center gap-2 text-xs">
              <Badge tone={failed ? "danger" : "success"}>{failed ? (info.error_code ?? "error") : "ok"}</Badge>
              <span className="text-muted">
                step {info.step_index} · {duration(info.duration_ms)} · environment time {info.env_time}
              </span>
              {info.state_diff?.total_changes > 0 ? <Badge tone="warning">{info.state_diff.total_changes} row change(s)</Badge> : <span className="text-muted">no state change</span>}
              {result.terminated && <Badge tone="info">episode ended</Badge>}
            </p>
            {failed && result.observation?.data?.error && <p className="text-[13px] text-danger">{result.observation.data.error.message}</p>}
            <JsonPanel label="Result" value={result.observation?.data ?? result.observation?.text} defaultOpen maxHeight={360} tone={failed ? "danger" : undefined} />
            {info.state_diff?.total_changes > 0 && <JsonPanel label="State changes by table" value={info.state_diff.tables} defaultOpen />}
            {info.events?.length > 0 && <JsonPanel label={`Audit events (${info.events.length})`} value={info.events} />}
            {info.gym_bugs?.length > 0 && <JsonPanel label="Gym bugs reported by the platform" value={info.gym_bugs} tone="danger" defaultOpen />}
          </div>
        )}
      </div>
    </div>
  );
}
