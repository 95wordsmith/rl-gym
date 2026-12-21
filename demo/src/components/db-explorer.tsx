"use client";

import { Play, Table2, TerminalSquare } from "lucide-react";
import * as React from "react";
import type { Database } from "sql.js";

import type { RowChange } from "@/lib/demo-data";
import { keyOf, runQuery, type QueryResult, type TableInfo, tables as listTables } from "@/lib/sqldb";
import { cn, num } from "@/lib/utils";

import { Empty, InlineError, Loading } from "./common";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/overlay";
import { Badge, Button, Card, Checkbox, Input, Textarea } from "./ui/primitives";

const PAGE = 25;

function cell(value: any): string {
  if (value === null || value === undefined) return "NULL";
  if (value instanceof Uint8Array) return `<${value.length} bytes>`;
  const text = String(value);
  return text.length > 120 ? `${text.slice(0, 120)}…` : text;
}

export function ResultTable({ result, highlight }: { result: QueryResult; highlight?: (row: any[]) => { op: string; columns: string[] } | undefined }) {
  if (!result.rows.length) return <p className="px-3 py-4 text-xs text-muted">No rows.</p>;
  return (
    <div className="scroll-thin overflow-auto">
      <table className="w-full border-collapse text-[12px]">
        <thead className="sticky top-0 bg-surface">
          <tr>
            {result.columns.map((column) => (
              <th key={column} className="whitespace-nowrap border-b border-border px-2 py-1.5 text-left font-medium text-muted">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.rows.map((row, index) => {
            const mark = highlight?.(row);
            return (
              <tr key={index} className={cn("border-b border-border/60", mark?.op === "insert" && "bg-success-soft", mark?.op === "update" && "bg-warning-soft")}>
                {row.map((value, column) => (
                  <td
                    key={column}
                    className={cn(
                      "max-w-[320px] truncate whitespace-nowrap px-2 py-1 font-mono text-[11.5px]",
                      value === null && "text-subtle",
                      mark?.op === "update" && mark.columns.includes(result.columns[column]) && "font-semibold text-warning",
                    )}
                    title={value === null ? "NULL" : String(value)}
                  >
                    {cell(value)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Database browser and SQL console for a working copy of a gym's database, in the browser.
 * `changes` are the row changes made so far (they are highlighted); `version` changes when the copy changed.
 */
export function DbExplorer({
  db,
  error,
  changes = [],
  version = 0,
  initialTable,
  height = 460,
  sampleQuery,
}: {
  db: Database | null;
  error?: unknown;
  changes?: RowChange[];
  version?: number;
  initialTable?: string;
  height?: number;
  sampleQuery?: string;
}) {
  const [showInternal, setShowInternal] = React.useState(false);
  const [onlyChanged, setOnlyChanged] = React.useState(false);
  const [table, setTable] = React.useState<string | undefined>(initialTable);
  const [page, setPage] = React.useState(0);
  const [filter, setFilter] = React.useState("");
  const [sqlText, setSqlText] = React.useState(sampleQuery ?? "");
  const [sqlResult, setSqlResult] = React.useState<{ results?: QueryResult[]; error?: string; ms?: number }>({});

  const all: TableInfo[] = React.useMemo(() => (db ? listTables(db) : []), [db, version]); // eslint-disable-line react-hooks/exhaustive-deps
  const changedBy = React.useMemo(() => {
    const map = new Map<string, Map<string, RowChange>>();
    for (const change of changes) {
      if (!map.has(change.table)) map.set(change.table, new Map());
      map.get(change.table)!.set(keyOf(change.pk), change);
    }
    return map;
  }, [changes]);
  const shown = all.filter((t) => showInternal || !t.name.startsWith("_"));
  const current = all.find((t) => t.name === table) ?? shown.find((t) => changedBy.has(t.name)) ?? shown[0];

  const rows = React.useMemo(() => {
    if (!db || !current) return null;
    const pk = current.columns.filter((c) => c.pk > 0).sort((a, b) => a.pk - b.pk);
    const q = `"${current.name.replaceAll('"', '""')}"`;
    const order = pk.length ? `ORDER BY ${pk.map((c) => `"${c.name}"`).join(", ")}` : "";
    const textCols = current.columns.map((c) => `"${c.name}"`);
    const where = filter.trim() ? `WHERE (${textCols.map((c) => `CAST(${c} AS TEXT) LIKE :f`).join(" OR ")})` : "";
    const changed = changedBy.get(current.name);
    let result: QueryResult;
    let total: number;
    try {
      if (onlyChanged) {
        const all = runQuery(db, `SELECT * FROM ${q} ${where} ${order}`, filter.trim() ? { f: `%${filter.trim()}%` } : undefined)[0] ?? { columns: [], rows: [] };
        const pkIndex = pk.map((c) => all.columns.indexOf(c.name));
        const keep = all.rows.filter((row) => changed?.has(keyOf(pkIndex.length > 1 ? pkIndex.map((i) => row[i]) : row[pkIndex[0]])));
        total = keep.length;
        result = { columns: all.columns, rows: keep.slice(page * PAGE, page * PAGE + PAGE) };
      } else {
        const params = filter.trim() ? { f: `%${filter.trim()}%` } : undefined;
        total = Number(runQuery(db, `SELECT COUNT(*) FROM ${q} ${where}`, params)[0]?.rows[0][0] ?? 0);
        result = runQuery(db, `SELECT * FROM ${q} ${where} ${order} LIMIT ${PAGE} OFFSET ${page * PAGE}`, params)[0] ?? { columns: current.columns.map((c) => c.name), rows: [] };
      }
    } catch (err) {
      return { error: String(err) };
    }
    const pkIndex = pk.map((c) => result.columns.indexOf(c.name));
    const highlight = (row: any[]) => {
      if (!changed || !pkIndex.length) return undefined;
      const change = changed.get(keyOf(pkIndex.length > 1 ? pkIndex.map((i) => row[i]) : row[pkIndex[0]]));
      return change ? { op: change.op, columns: change.changed_columns } : undefined;
    };
    return { result, total, highlight };
  }, [db, current, page, filter, onlyChanged, changedBy, version]); // eslint-disable-line react-hooks/exhaustive-deps

  const runSql = () => {
    if (!db || !sqlText.trim()) return;
    const started = performance.now();
    try {
      const results = runQuery(db, sqlText);
      setSqlResult({ results, ms: performance.now() - started });
    } catch (err) {
      setSqlResult({ error: err instanceof Error ? err.message : String(err) });
    }
  };

  if (error) return <InlineError error={error} />;
  if (!db) return <Loading label="Opening the database in your browser…" />;

  return (
    <Tabs defaultValue="browse">
      <TabsList>
        <TabsTrigger value="browse">
          <Table2 className="size-3.5" /> Browse
        </TabsTrigger>
        <TabsTrigger value="sql">
          <TerminalSquare className="size-3.5" /> SQL console
        </TabsTrigger>
      </TabsList>
      <TabsContent value="browse">
        <div className="grid grid-cols-[minmax(0,1fr)] gap-3 md:grid-cols-[220px_minmax(0,1fr)]">
          <Card className="scroll-thin overflow-y-auto" style={{ maxHeight: height + 60 }}>
            <ul className="p-1">
              {shown.map((t) => {
                const changed = changedBy.get(t.name)?.size ?? 0;
                return (
                  <li key={t.name}>
                    <button
                      type="button"
                      onClick={() => {
                        setTable(t.name);
                        setPage(0);
                      }}
                      className={cn("flex w-full items-center gap-2 rounded px-2 py-1 text-left text-[12.5px] hover:bg-surface-2", current?.name === t.name && "bg-surface-2 font-medium")}
                    >
                      <span className="min-w-0 flex-1 truncate font-mono text-[12px]">{t.name}</span>
                      {changed > 0 && <Badge tone="warning">{changed}</Badge>}
                      <span className="tabular text-[11px] text-subtle">{num(t.rows)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
            <div className="border-t border-border px-2 py-1.5">
              <Checkbox checked={showInternal} onChange={setShowInternal} label={<span className="text-xs text-muted">Internal tables</span>} />
            </div>
          </Card>
          <Card className="min-w-0">
            {current && rows && "result" in rows && rows.result ? (
              <>
                <div className="flex flex-wrap items-center gap-2 border-b border-border px-3 py-2">
                  <span className="font-mono text-[13px] font-semibold">{current.name}</span>
                  <span className="text-xs text-muted">
                    {num(rows.total)} row{rows.total === 1 ? "" : "s"} · {current.columns.length} columns
                  </span>
                  <div className="ml-auto flex items-center gap-2">
                    {changedBy.has(current.name) && <Checkbox checked={onlyChanged} onChange={(v) => { setOnlyChanged(v); setPage(0); }} label={<span className="text-xs">Changed rows only</span>} />}
                    <Input className="h-7 w-44" placeholder="Filter rows…" value={filter} onChange={(e) => { setFilter(e.target.value); setPage(0); }} aria-label="Filter rows" />
                  </div>
                </div>
                <div style={{ maxHeight: height }} className="scroll-thin overflow-auto">
                  <ResultTable result={rows.result} highlight={rows.highlight} />
                </div>
                <div className="flex items-center justify-between gap-2 border-t border-border px-3 py-1.5 text-xs text-muted">
                  <span>
                    {rows.total ? `${page * PAGE + 1}–${Math.min(rows.total, page * PAGE + PAGE)} of ${num(rows.total)}` : "no rows"}
                    {changedBy.has(current.name) && (
                      <span className="ml-3">
                        <span className="mr-1 inline-block size-2 rounded-sm bg-success-soft ring-1 ring-success/40" /> inserted
                        <span className="ml-2 mr-1 inline-block size-2 rounded-sm bg-warning-soft ring-1 ring-warning/40" /> updated
                      </span>
                    )}
                  </span>
                  <span className="flex gap-1">
                    <Button size="sm" disabled={page === 0} onClick={() => setPage(page - 1)}>
                      Previous
                    </Button>
                    <Button size="sm" disabled={(page + 1) * PAGE >= rows.total} onClick={() => setPage(page + 1)}>
                      Next
                    </Button>
                  </span>
                </div>
              </>
            ) : rows && "error" in rows ? (
              <InlineError error={rows.error} />
            ) : (
              <Empty title="No tables" />
            )}
          </Card>
        </div>
      </TabsContent>
      <TabsContent value="sql">
        <Card>
          <div className="flex flex-col gap-2 p-3">
            <Textarea
              className="min-h-28 font-mono text-[12px]"
              spellCheck={false}
              value={sqlText}
              placeholder="SELECT * FROM … LIMIT 20"
              onChange={(e) => setSqlText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) runSql();
              }}
              aria-label="SQL query"
            />
            <div className="flex items-center gap-2">
              <Button variant="primary" size="sm" onClick={runSql}>
                <Play /> Run <span className="text-[10px] opacity-70">Ctrl+Enter</span>
              </Button>
              <span className="text-xs text-muted">Runs on your browser&apos;s copy of the database. Anything you change stays in this tab.</span>
              {sqlResult.ms !== undefined && <span className="ml-auto text-xs text-subtle">{sqlResult.ms.toFixed(1)} ms</span>}
            </div>
            {sqlResult.error && <InlineError error={sqlResult.error} />}
          </div>
          {sqlResult.results?.map((result, index) => (
            <div key={index} className="border-t border-border" style={{ maxHeight: height }}>
              <ResultTable result={result} />
            </div>
          ))}
          {sqlResult.results && !sqlResult.results.length && <p className="border-t border-border px-3 py-3 text-xs text-muted">The statement returned no rows.</p>}
        </Card>
      </TabsContent>
    </Tabs>
  );
}
