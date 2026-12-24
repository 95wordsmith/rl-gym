"use client";

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { KeyRound, Link2, Play, Table2 } from "lucide-react";
import * as React from "react";

import { api } from "@/lib/api";
import { cn, duration, num } from "@/lib/utils";

import { CodeEditor } from "./code-editor";
import { Empty, ErrorState, InlineError, Loading, Notice } from "./common";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/overlay";
import { Badge, Button, Card, Checkbox } from "./ui/primitives";
import { Pagination, Table, Td, Th } from "./ui/table";

export interface DbTableInfo {
  name: string;
  row_count?: number;
  primary_key?: string[];
  columns?: Array<{ name: string; type: string; nullable: boolean; primary_key: boolean; default?: unknown }>;
  foreign_keys?: Array<{ columns: string[]; referred_table: string; referred_columns: string[] }>;
  changes?: { inserted: number; updated: number; deleted: number };
}

export interface DbSource {
  /** Cache key prefix: changes whenever the underlying database does. */
  key: unknown[];
  tables: DbTableInfo[];
  views?: Array<{ id: string; label: string; description?: string }>;
  /** Path that returns one page of rows; `table` / `view` are appended as needed. */
  rows: (target: { table?: string; view?: string }, page: number, pageSize: number, onlyChanged: boolean) => { path: string; params?: Record<string, any>; body?: unknown };
  /** Takes the page of rows out of the answer, when the answer wraps it. */
  unwrap?: (answer: any) => any;
  /** Path of the read-only SQL console, when the user may use it. */
  queryPath?: string;
  /** Rows carry change markers relative to the initial snapshot (run / environment state). */
  diffAware?: boolean;
  /** Poll for new data (a run that is still executing). */
  live?: boolean;
}

function cell(value: unknown): React.ReactNode {
  if (value === null || value === undefined) return <span className="text-subtle">NULL</span>;
  if (typeof value === "object") return <span className="font-mono text-[11.5px]">{JSON.stringify(value)}</span>;
  const text = String(value);
  return text.length > 120 ? <span title={text}>{text.slice(0, 120)}…</span> : text;
}

const OP_STYLE: Record<string, string> = {
  insert: "bg-success-soft",
  update: "bg-warning-soft",
  delete: "bg-danger-soft line-through decoration-danger/50",
};

function RowsView({ source, target }: { source: DbSource; target: { table?: string; view?: string } }) {
  const [page, setPage] = React.useState(1);
  const [onlyChanged, setOnlyChanged] = React.useState(false);
  const pageSize = 50;
  const request = source.rows(target, page, pageSize, onlyChanged);
  const query = useQuery({
    queryKey: [...source.key, "rows", target, page, onlyChanged],
    queryFn: async () => {
      const answer = await api(request.path, { params: request.params, body: request.body });
      return source.unwrap ? source.unwrap(answer) : answer;
    },
    placeholderData: keepPreviousData,
    refetchInterval: source.live ? 2500 : false,
  });

  if (query.error && !query.data) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!query.data) return <Loading />;
  const data = query.data;
  const columns: string[] = data.columns ?? [];
  const markers: Array<any | null> = data.markers ?? [];
  const deleted: any[] = data.deleted_rows ?? [];

  return (
    <div>
      {source.diffAware && target.table && (
        <div className="flex flex-wrap items-center gap-3 border-b border-border px-3 py-1.5 text-xs text-muted">
          <Checkbox
            checked={onlyChanged}
            onChange={(value) => {
              setOnlyChanged(value);
              setPage(1);
            }}
            label="Only rows changed in this episode"
          />
          <span className="ml-auto flex items-center gap-2">
            <span className="rounded bg-success-soft px-1.5 py-px text-success">inserted</span>
            <span className="rounded bg-warning-soft px-1.5 py-px text-warning">updated</span>
            <span className="rounded bg-danger-soft px-1.5 py-px text-danger">deleted</span>
          </span>
        </div>
      )}
      {data.rows.length === 0 && deleted.length === 0 ? (
        <Empty className="py-8" title={onlyChanged ? "No changed rows in this table" : "This table is empty"} />
      ) : (
        <div className="max-h-[520px] overflow-auto">
          <Table>
            <thead className="sticky top-0 z-10">
              <tr>
                {source.diffAware && <Th className="w-16">Change</Th>}
                {columns.map((column) => (
                  <Th key={column}>
                    <span className="inline-flex items-center gap-1">
                      {data.primary_key?.includes(column) && <KeyRound className="size-3 text-subtle" aria-label="primary key" />}
                      {column}
                    </span>
                  </Th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows.map((row: any[], rowIndex: number) => {
                const marker = markers[rowIndex];
                return (
                  <tr key={rowIndex} className={cn(marker && OP_STYLE[marker.op])}>
                    {source.diffAware && <Td className="text-xs">{marker ? <Badge tone={marker.op === "insert" ? "success" : "warning"}>{marker.op}</Badge> : null}</Td>}
                    {row.map((value, index) => {
                      const changed = marker?.op === "update" && marker.changed_columns?.includes(columns[index]);
                      return (
                        <Td key={index} className={cn("max-w-80 truncate whitespace-nowrap", changed && "font-medium")} title={changed ? `before: ${JSON.stringify(marker.before?.[columns[index]])}` : undefined}>
                          {cell(value)}
                          {changed && <span className="ml-1.5 text-xs font-normal text-muted line-through">{String(marker.before?.[columns[index]] ?? "NULL")}</span>}
                        </Td>
                      );
                    })}
                  </tr>
                );
              })}
              {deleted.map((row: any, index: number) => (
                <tr key={`deleted-${index}`} className={OP_STYLE.delete}>
                  <Td className="text-xs">
                    <Badge tone="danger">delete</Badge>
                  </Td>
                  {columns.map((column, columnIndex) => (
                    <Td key={column} className="max-w-80 truncate whitespace-nowrap">
                      {cell(Array.isArray(row) ? row[columnIndex] : row?.[column])}
                    </Td>
                  ))}
                </tr>
              ))}
            </tbody>
          </Table>
        </div>
      )}
      <Pagination page={data.page ?? page} pageSize={data.page_size ?? pageSize} total={data.total ?? data.rows.length} onPage={setPage} />
    </div>
  );
}

function SqlConsole({ path, tables }: { path: string; tables: DbTableInfo[] }) {
  const [sql, setSql] = React.useState(() => (tables[0] ? `SELECT *\nFROM ${tables[0].name}\nLIMIT 20;` : "SELECT 1;"));
  const run = useMutation({ mutationFn: () => api(path, { body: { sql } }) });
  const result = run.data;
  return (
    <div className="flex flex-col gap-2 p-3">
      <Notice>
        Read-only: the statement runs on a read-only connection and is checked first (one <code className="font-mono">SELECT</code> / <code className="font-mono">WITH</code> statement), with a row limit and a time limit.
      </Notice>
      <CodeEditor language="sql" value={sql} onChange={setSql} height={130} onSubmit={() => run.mutate()} ariaLabel="SQL query" />
      <div className="flex items-center gap-3">
        <Button variant="primary" size="sm" loading={run.isPending} onClick={() => run.mutate()}>
          <Play /> Run query
        </Button>
        <span className="text-xs text-subtle">Ctrl/⌘ + Enter</span>
        {result && (
          <span className="tabular ml-auto text-xs text-muted">
            {num(result.row_count)} rows · {duration(result.duration_ms)}
            {result.truncated && ` · truncated at ${num(result.row_limit)} rows`}
          </span>
        )}
      </div>
      <InlineError error={run.error} />
      {result && (
        <div className="max-h-96 overflow-auto rounded-md border border-border">
          {result.rows.length === 0 ? (
            <Empty className="py-6" title="The query returned no rows" />
          ) : (
            <Table>
              <thead className="sticky top-0">
                <tr>{result.columns.map((column: string, index: number) => <Th key={index}>{column}</Th>)}</tr>
              </thead>
              <tbody>
                {result.rows.map((row: any[], rowIndex: number) => (
                  <tr key={rowIndex}>{row.map((value, index) => <Td key={index} className="max-w-80 truncate whitespace-nowrap">{cell(value)}</Td>)}</tr>
                ))}
              </tbody>
            </Table>
          )}
        </div>
      )}
    </div>
  );
}

/** Tables, columns and relationships: the "ER view" as a readable list (who references whom). */
export function SchemaView({ tables }: { tables: DbTableInfo[] }) {
  const referencedBy = React.useMemo(() => {
    const map = new Map<string, string[]>();
    for (const table of tables) for (const key of table.foreign_keys ?? []) map.set(key.referred_table, [...(map.get(key.referred_table) ?? []), `${table.name}.${key.columns.join(", ")}`]);
    return map;
  }, [tables]);
  if (!tables.some((table) => table.columns)) return <Empty title="Schema details are not available for this source" />;
  return (
    <div className="grid gap-3 p-3 lg:grid-cols-2 2xl:grid-cols-3">
      {tables.map((table) => (
        <div key={table.name} className="rounded-md border border-border">
          <div className="flex items-center justify-between gap-2 border-b border-border bg-surface px-2.5 py-1.5">
            <span className="font-mono text-[12.5px] font-medium">{table.name}</span>
            {table.row_count !== undefined && <span className="tabular text-xs text-muted">{num(table.row_count)} rows</span>}
          </div>
          <ul className="px-2.5 py-1.5">
            {(table.columns ?? []).map((column) => {
              const reference = table.foreign_keys?.find((key) => key.columns.includes(column.name));
              return (
                <li key={column.name} className="flex items-center gap-2 py-0.5 text-xs">
                  {column.primary_key ? <KeyRound className="size-3 shrink-0 text-warning" aria-label="primary key" /> : reference ? <Link2 className="size-3 shrink-0 text-info" aria-label="foreign key" /> : <span className="size-3 shrink-0" />}
                  <span className="font-mono">{column.name}</span>
                  <span className="text-subtle">{column.type || "any"}{column.nullable ? "" : " · not null"}</span>
                  {reference && <span className="ml-auto truncate text-info">→ {reference.referred_table}.{reference.referred_columns.join(", ")}</span>}
                </li>
              );
            })}
          </ul>
          {referencedBy.get(table.name) && <p className="border-t border-border px-2.5 py-1.5 text-xs text-muted">Referenced by {referencedBy.get(table.name)!.join(" · ")}</p>}
        </div>
      ))}
    </div>
  );
}

export function DbBrowser({ source, defaultTab = "data" }: { source: DbSource; defaultTab?: "data" | "schema" | "sql" }) {
  const first = source.views?.[0] ? { view: source.views[0].id } : source.tables[0] ? { table: source.tables[0].name } : {};
  const [target, setTarget] = React.useState<{ table?: string; view?: string }>(first);
  const exists = (target.table && source.tables.some((table) => table.name === target.table)) || (target.view && source.views?.some((view) => view.id === target.view));
  const current = exists ? target : first;

  if (source.tables.length === 0) return <Empty title="This database has no tables" />;
  return (
    <Card>
      <Tabs defaultValue={defaultTab}>
        <TabsList className="px-3 pt-1.5">
          <TabsTrigger value="data">Data</TabsTrigger>
          <TabsTrigger value="schema">Schema &amp; relationships</TabsTrigger>
          {source.queryPath && <TabsTrigger value="sql">SQL console</TabsTrigger>}
        </TabsList>
        <TabsContent value="data" className="pt-0">
          <div className="flex min-h-64 flex-col md:flex-row">
            <nav aria-label="Tables" className="scroll-thin max-h-[560px] shrink-0 overflow-y-auto border-b border-border p-1.5 md:w-56 md:border-b-0 md:border-r">
              {source.views && source.views.length > 0 && (
                <>
                  <p className="px-2 pb-0.5 pt-1 text-[11px] font-medium uppercase tracking-wide text-subtle">Views</p>
                  {source.views.map((view) => (
                    <button key={view.id} type="button" title={view.description} onClick={() => setTarget({ view: view.id })} className={cn("flex w-full items-center gap-2 rounded px-2 py-1 text-left text-[13px] hover:bg-surface-2", current.view === view.id && "bg-surface-2 font-medium")}>
                      {view.label}
                    </button>
                  ))}
                  <p className="px-2 pb-0.5 pt-2 text-[11px] font-medium uppercase tracking-wide text-subtle">Tables</p>
                </>
              )}
              {source.tables.map((table) => {
                const changes = table.changes ? table.changes.inserted + table.changes.updated + table.changes.deleted : 0;
                return (
                  <button key={table.name} type="button" onClick={() => setTarget({ table: table.name })} className={cn("flex w-full items-center gap-2 rounded px-2 py-1 text-left hover:bg-surface-2", current.table === table.name && "bg-surface-2 font-medium")}>
                    <Table2 className="size-3.5 shrink-0 text-subtle" />
                    <span className="min-w-0 flex-1 truncate font-mono text-[12px]">{table.name}</span>
                    {changes > 0 ? <Badge tone="warning">{changes} changed</Badge> : table.row_count !== undefined && <span className="tabular text-[11px] text-subtle">{num(table.row_count)}</span>}
                  </button>
                );
              })}
            </nav>
            <div className="min-w-0 flex-1">{(current.table || current.view) && <RowsView key={`${current.table ?? ""}|${current.view ?? ""}`} source={source} target={current} />}</div>
          </div>
        </TabsContent>
        <TabsContent value="schema" className="pt-0">
          <SchemaView tables={source.tables} />
        </TabsContent>
        {source.queryPath && (
          <TabsContent value="sql" className="pt-0">
            <SqlConsole path={source.queryPath} tables={source.tables} />
          </TabsContent>
        )}
      </Tabs>
    </Card>
  );
}

/** Row-level diff (insert / update / delete) between two states. */
export function DiffView({ diff }: { diff: { changes: any[]; summary: { tables: Record<string, { inserted: number; updated: number; deleted: number }>; total_changes: number }; truncated?: boolean } }) {
  if (!diff.summary.total_changes) return <Empty className="py-8" title="No differences" description="The two database states are identical." />;
  const byTable = new Map<string, any[]>();
  for (const change of diff.changes) byTable.set(change.table, [...(byTable.get(change.table) ?? []), change]);
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2 text-xs">
        {Object.entries(diff.summary.tables).map(([table, counts]) => (
          <span key={table} className="rounded-md border border-border px-2 py-1">
            <span className="font-mono">{table}</span>
            {counts.inserted > 0 && <span className="ml-2 text-success">+{counts.inserted}</span>}
            {counts.updated > 0 && <span className="ml-2 text-warning">~{counts.updated}</span>}
            {counts.deleted > 0 && <span className="ml-2 text-danger">−{counts.deleted}</span>}
          </span>
        ))}
      </div>
      {diff.truncated && <Notice tone="warning">The diff is large; only the first changes are listed.</Notice>}
      {[...byTable.entries()].map(([table, changes]) => (
        <div key={table} className="overflow-hidden rounded-md border border-border">
          <p className="border-b border-border bg-surface px-2.5 py-1.5 font-mono text-[12.5px] font-medium">{table}</p>
          <ul className="divide-y divide-border">
            {changes.map((change, index) => {
              const row = change.after ?? change.before ?? {};
              const fields = change.op === "update" ? change.changed_columns : Object.keys(row);
              return (
                <li key={index} className="px-2.5 py-1.5 text-xs">
                  <div className="mb-1 flex items-center gap-2">
                    <Badge tone={change.op === "insert" ? "success" : change.op === "delete" ? "danger" : "warning"}>{change.op}</Badge>
                    <span className="font-mono text-muted">pk {JSON.stringify(change.pk)}</span>
                  </div>
                  <dl className="grid grid-cols-1 gap-x-6 gap-y-0.5 sm:grid-cols-2">
                    {fields.map((field: string) => (
                      <div key={field} className="flex min-w-0 gap-2">
                        <dt className="shrink-0 font-mono text-muted">{field}</dt>
                        <dd className="min-w-0 break-words">
                          {change.op === "update" ? (
                            <>
                              <span className="text-danger line-through">{String(change.before?.[field] ?? "NULL")}</span> <span className="text-success">{String(change.after?.[field] ?? "NULL")}</span>
                            </>
                          ) : (
                            <span className={change.op === "delete" ? "text-danger" : undefined}>{String(row[field] ?? "NULL")}</span>
                          )}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}
