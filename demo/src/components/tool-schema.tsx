"use client";

import { ChevronDown, ChevronRight } from "lucide-react";
import * as React from "react";

import { schemaRows, schemaRules, type SchemaRow } from "@/lib/schema";
import { cn } from "@/lib/utils";

import { Empty, JsonPanel } from "./common";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/overlay";
import { Badge, Button, Mono } from "./ui/primitives";

export interface ToolInfo {
  name: string;
  description: string;
  read_only: boolean;
  permissions?: string[];
  idempotent?: boolean;
  paginated?: boolean;
  input_schema: any;
  output_schema?: any;
  examples?: Array<{ input: any; output_summary?: string }>;
}

export interface ToolErrorInfo {
  code: string;
  when: string[];
}

/** What every tool can answer, whatever it does. */
const ALWAYS: Record<string, string> = {
  VALIDATION_ERROR: "A parameter is missing, unknown, of the wrong type or outside its allowed values.",
  NOT_FOUND: "The record the call refers to does not exist.",
  PERMISSION_DENIED: "The acting user's role may not do this.",
  INVALID_TRANSITION: "The record is in a state that does not allow this step.",
  CONFLICT: "The call contradicts what the database already contains.",
  WRITE_DISABLED: "The task or session does not allow changes.",
  LIMIT_EXCEEDED: "The call goes over a limit of the environment.",
};

function literal(value: unknown): string {
  return typeof value === "string" ? value : JSON.stringify(value);
}

/** Every field of an object schema: type, required, allowed values, limits, default and meaning. */
export function SchemaTable({ schema, empty }: { schema: any; empty: string }) {
  const rows = React.useMemo(() => schemaRows(schema), [schema]);
  const rules = React.useMemo(() => schemaRules(schema), [schema]);
  const large = rows.length > 30;
  // Large schemas start folded: the top-level parameters first, details on demand.
  const [toggled, setToggled] = React.useState<Record<string, boolean>>({});
  const isOpen = (row: SchemaRow) => toggled[row.path] ?? !large;
  const visible: SchemaRow[] = [];
  let hiddenBelow: number | null = null;
  for (const row of rows) {
    if (hiddenBelow !== null && row.depth > hiddenBelow) continue;
    hiddenBelow = null;
    visible.push(row);
    if (row.hasChildren && !isOpen(row)) hiddenBelow = row.depth;
  }
  if (rows.length === 0) return <p className="px-3 py-3 text-xs text-muted">{empty}</p>;
  const foldable = rows.filter((row) => row.hasChildren);

  return (
    <div className="@container">
      {(rules.length > 0 || large) && (
        <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-1.5 text-xs">
          <span className="text-warning">{rules.join(" · ")}</span>
          {large && foldable.length > 0 && (
            <Button size="sm" variant="ghost" onClick={() => setToggled(Object.fromEntries(foldable.map((row) => [row.path, !foldable.every(isOpen)])))}>
              {foldable.every(isOpen) ? "Fold nested fields" : `Show all ${rows.length} fields`}
            </Button>
          )}
        </div>
      )}
      <ul className="divide-y divide-border border-t border-border text-xs">
        {visible.map((row) => (
          <li key={`${row.path}${row.variant ?? ""}`} data-param={row.path} className="grid gap-x-4 gap-y-1 px-3 py-2 @md:grid-cols-[minmax(0,15rem)_minmax(0,1fr)]">
            <div style={{ paddingLeft: row.depth * 14 }}>
              <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5">
                {row.hasChildren && (
                  <button type="button" aria-expanded={isOpen(row)} aria-label={`${isOpen(row) ? "Fold" : "Unfold"} ${row.path}`} onClick={() => setToggled({ ...toggled, [row.path]: !isOpen(row) })} className="-ml-1 text-muted hover:text-foreground">
                    {isOpen(row) ? <ChevronDown className="size-3.5" /> : <ChevronRight className="size-3.5" />}
                  </button>
                )}
                <Mono className={cn("break-all text-[12px]", row.required && "font-semibold")}>{row.name}</Mono>
                {row.required ? <Badge tone="danger">required</Badge> : <span className="text-[11px] text-subtle">optional</span>}
              </div>
              <p className="font-mono text-[11px] text-muted">
                {row.type}
                {row.nullable && " or null"}
              </p>
              {row.variant && <p className="text-[11px] text-subtle">{row.variant}</p>}
            </div>
            <div className="flex min-w-0 flex-col gap-1">
              <p className="text-muted">
                {row.description || <span className="text-subtle">No description given by the gym.</span>}
                {row.example !== undefined && (
                  <>
                    {" "}
                    Example: <Mono className="text-[11px]">{literal(row.example)}</Mono>
                  </>
                )}
              </p>
              {row.enumValues.length > 0 && (
                <p className="flex flex-wrap items-center gap-1">
                  <span className="text-subtle">{row.enumValues.length === 1 ? "Only value:" : "One of:"}</span>
                  {row.enumValues.map((item) => (
                    <span key={literal(item.value)} title={item.description} className={cn("rounded border border-border bg-surface px-1 font-mono text-[11px]", item.description && "underline decoration-dotted underline-offset-2")}>
                      {literal(item.value)}
                    </span>
                  ))}
                </p>
              )}
              {(row.limits.length > 0 || row.hasDefault) && (
                <p className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11.5px]">
                  {row.limits.map((limit) => (
                    <span key={limit} className="break-all">
                      {limit}
                    </span>
                  ))}
                  {row.hasDefault && (
                    <span>
                      default <Mono className="text-[11px]">{literal(row.default)}</Mono>
                    </span>
                  )}
                </p>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ToolBadges({ tool }: { tool: ToolInfo }) {
  return (
    <>
      <Badge tone={tool.read_only ? "neutral" : "warning"}>{tool.read_only ? "read-only" : "changes state"}</Badge>
      {tool.paginated && <Badge tone="outline">returns pages</Badge>}
      {(tool.permissions ?? []).map((permission) => (
        <Badge key={permission} tone="outline">
          needs {permission}
        </Badge>
      ))}
    </>
  );
}

/** Everything a person should know before calling a tool: what it takes, what it gives back, how it can refuse. */
export function ToolSchema({ tool, errors, className }: { tool: ToolInfo; errors?: ToolErrorInfo[]; className?: string }) {
  const count = Object.keys(tool.input_schema?.properties ?? {}).length;
  const known = new Map((errors ?? []).map((error) => [error.code, error.when]));
  if (!known.has("VALIDATION_ERROR")) known.set("VALIDATION_ERROR", []);
  if (!tool.read_only && !known.has("WRITE_DISABLED")) known.set("WRITE_DISABLED", []);
  if ((tool.permissions ?? []).length && !known.has("PERMISSION_DENIED")) known.set("PERMISSION_DENIED", []);

  return (
    <div className={cn("rounded-md border border-border", className)} data-testid="tool-schema">
      <Tabs defaultValue="parameters">
        <TabsList className="px-3 pt-1.5">
          <TabsTrigger value="parameters">
            Parameters <Badge tone="neutral">{count}</Badge>
          </TabsTrigger>
          <TabsTrigger value="returns">What it returns</TabsTrigger>
          <TabsTrigger value="errors">When it refuses</TabsTrigger>
          <TabsTrigger value="raw">JSON schema</TabsTrigger>
        </TabsList>
        <TabsContent value="parameters" className="scroll-thin max-h-96 overflow-y-auto pt-0">
          <SchemaTable key={tool.name} schema={tool.input_schema} empty="This tool takes no parameters: call it with an empty object {}." />
        </TabsContent>
        <TabsContent value="returns" className="scroll-thin max-h-96 overflow-y-auto pt-0">
          <p className="px-3 py-2 text-xs text-muted">
            A successful call answers <Mono>{'{"ok": true, "data": {…}}'}</Mono>
            {tool.paginated && (
              <>
                {" "}
                with <Mono>page</Mono>, <Mono>page_size</Mono> and <Mono>total</Mono> under <Mono>meta</Mono>
              </>
            )}
            . The fields below are inside <Mono>data</Mono>.
          </p>
          <SchemaTable key={`${tool.name}-out`} schema={tool.output_schema ?? {}} empty="The gym does not declare the fields of this result. Execute the tool once to see a real one." />
        </TabsContent>
        <TabsContent value="errors" className="scroll-thin max-h-96 overflow-y-auto pt-0">
          <p className="px-3 py-2 text-xs text-muted">
            A refused call answers <Mono>{'{"ok": false, "error": {"code", "message"}}'}</Mono> and changes nothing.
          </p>
          {known.size === 0 ? (
            <Empty className="py-4" title="No refusals are known for this tool" />
          ) : (
            <ul className="divide-y divide-border border-t border-border">
              {[...known].map(([code, when]) => (
                <li key={code} className="px-3 py-2 text-xs">
                  <Mono className="font-medium text-danger">{code}</Mono>
                  <p className="text-muted">{ALWAYS[code] ?? "Reported by this gym's own rules."}</p>
                  {when.filter((item) => !/^an unknown argument is rejected|^invalid$/i.test(item)).length > 0 && (
                    <ul className="mt-1 list-disc pl-4 text-muted">
                      {when
                        .filter((item) => !/^an unknown argument is rejected|^invalid$/i.test(item))
                        .map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          )}
        </TabsContent>
        <TabsContent value="raw" className="flex flex-col gap-2 p-3">
          <JsonPanel label="Input schema (exactly what a model is given)" value={tool.input_schema} defaultOpen maxHeight={300} />
          <JsonPanel label="Output schema" value={tool.output_schema ?? {}} maxHeight={300} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
