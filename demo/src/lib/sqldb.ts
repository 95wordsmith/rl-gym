"use client";

/**
 * The gyms' seed databases, opened in the browser with sql.js (SQLite compiled to WebAssembly).
 *
 * Each gym's database is downloaded once (gzipped) and kept as bytes; every place that needs a working copy
 * (a chat session, a task replay, the database browser) opens its own copy from those bytes, so changes never
 * leak from one to another. Recorded row changes from the real tools are applied to such a copy.
 */

import type { Database, SqlJsStatic } from "sql.js";

import type { RowChange } from "./demo-data";

let engine: Promise<SqlJsStatic> | null = null;
const bytes = new Map<string, Promise<Uint8Array>>();

function sql(): Promise<SqlJsStatic> {
  if (!engine) {
    engine = import("sql.js").then((module) => (module.default as any)({ locateFile: () => "/sql-wasm.wasm" }));
  }
  return engine;
}

async function download(gymId: string): Promise<Uint8Array> {
  const response = await fetch(`/data/db/${gymId}.sqlite.gz`);
  if (!response.ok || !response.body) throw new Error(`Could not load the ${gymId} database (${response.status}).`);
  // Some hosts already decompress .gz files on the way; SQLite files start with "SQLite format 3".
  const raw = new Uint8Array(await response.clone().arrayBuffer());
  if (raw[0] === 0x53 && raw[1] === 0x51) return raw;
  const stream = new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

export async function openGymDatabase(gymId: string): Promise<Database> {
  if (!bytes.has(gymId)) {
    const promise = download(gymId);
    bytes.set(gymId, promise);
    promise.catch(() => bytes.delete(gymId));
  }
  const [SQL, data] = await Promise.all([sql(), bytes.get(gymId)!]);
  return new SQL.Database(data);
}

export interface QueryResult {
  columns: string[];
  rows: any[][];
}

export function runQuery(db: Database, query: string, params?: Record<string, any>): QueryResult[] {
  const bound = params ? Object.fromEntries(Object.entries(params).map(([key, value]) => [`:${key}`, value])) : undefined;
  if (!bound) return db.exec(query).map((r) => ({ columns: r.columns, rows: r.values }));
  const statement = db.prepare(query);
  try {
    const names = Object.keys(bound).filter((name) => query.includes(name));
    statement.bind(Object.fromEntries(names.map((name) => [name, bound[name]])));
    const rows: any[][] = [];
    while (statement.step()) rows.push(statement.get());
    return [{ columns: statement.getColumnNames(), rows }];
  } finally {
    statement.free();
  }
}

export interface TableInfo {
  name: string;
  columns: Array<{ name: string; type: string; pk: number; notnull: boolean }>;
  rows: number;
}

export function tables(db: Database): TableInfo[] {
  const names = db.exec("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")[0]?.values.map((v) => String(v[0])) ?? [];
  return names.map((name) => {
    const columns = (db.exec(`PRAGMA table_info("${name.replaceAll('"', '""')}")`)[0]?.values ?? []).map((v) => ({ name: String(v[1]), type: String(v[2] ?? ""), notnull: !!v[3], pk: Number(v[5]) }));
    const rows = Number(db.exec(`SELECT COUNT(*) FROM "${name.replaceAll('"', '""')}"`)[0]?.values[0][0] ?? 0);
    return { name, columns, rows };
  });
}

const quote = (name: string) => `"${name.replaceAll('"', '""')}"`;

function pkColumns(db: Database, table: string): string[] {
  const info = db.exec(`PRAGMA table_info(${quote(table)})`)[0]?.values ?? [];
  return info.filter((v) => Number(v[5]) > 0).sort((a, b) => Number(a[5]) - Number(b[5])).map((v) => String(v[1]));
}

function sqlValue(value: any): any {
  if (value === undefined) return null;
  if (typeof value === "boolean") return value ? 1 : 0;
  if (value !== null && typeof value === "object") return JSON.stringify(value);
  return value;
}

/** Where-clause that finds the row a change is about: by primary key, or by all of its old values. */
function locate(db: Database, change: RowChange): { where: string; params: any[] } {
  const keys = pkColumns(db, change.table);
  if (keys.length) {
    const values = Array.isArray(change.pk) && keys.length > 1 ? change.pk : [change.pk];
    return { where: keys.map((k) => `${quote(k)} IS ?`).join(" AND "), params: values.map(sqlValue) };
  }
  const row = change.before ?? change.after ?? {};
  const cols = Object.keys(row);
  return { where: cols.map((k) => `${quote(k)} IS ?`).join(" AND ") || "0", params: cols.map((k) => sqlValue(row[k])) };
}

/** Apply recorded row changes of the real tools to a working copy. */
export function applyChanges(db: Database, changes: RowChange[]): void {
  for (const change of changes) {
    try {
      if (change.op === "insert" && change.after) {
        const cols = Object.keys(change.after);
        db.run(`INSERT OR REPLACE INTO ${quote(change.table)} (${cols.map(quote).join(", ")}) VALUES (${cols.map(() => "?").join(", ")})`, cols.map((c) => sqlValue(change.after![c])));
      } else if (change.op === "update" && change.after) {
        const cols = change.changed_columns.length ? change.changed_columns : Object.keys(change.after);
        const { where, params } = locate(db, change);
        db.run(`UPDATE ${quote(change.table)} SET ${cols.map((c) => `${quote(c)} = ?`).join(", ")} WHERE ${where}`, [...cols.map((c) => sqlValue(change.after![c])), ...params]);
      } else if (change.op === "delete") {
        const { where, params } = locate(db, change);
        db.run(`DELETE FROM ${quote(change.table)} WHERE ${where}`, params);
      }
    } catch (error) {
      console.warn("could not apply a recorded change", change, error);
    }
  }
}

export function keyOf(pk: any): string {
  return JSON.stringify(pk);
}

export { pkColumns };
