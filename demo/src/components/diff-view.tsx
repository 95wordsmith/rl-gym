"use client";

import * as React from "react";

import type { RowChange } from "@/lib/demo-data";
import { summarize } from "@/lib/demo-data";
import { cn, plural } from "@/lib/utils";

import { Empty, JsonPanel } from "./common";
import { Badge } from "./ui/primitives";

function value(v: any): string {
  if (v === null || v === undefined) return "NULL";
  const text = typeof v === "object" ? JSON.stringify(v) : String(v);
  return text.length > 140 ? `${text.slice(0, 140)}…` : text;
}

const OP_TONE = { insert: "success", update: "warning", delete: "danger" } as const;

/** Row-level changes, as the platform shows them: what was inserted, which columns changed, what was deleted. */
export function DiffView({ changes, empty = "No rows changed.", compact }: { changes: RowChange[]; empty?: string; compact?: boolean }) {
  if (!changes.length) return <Empty className="py-6" title={empty} />;
  const summary = summarize(changes);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-1.5">
        {Object.entries(summary).map(([table, s]) => (
          <Badge key={table} tone="outline" className="font-mono">
            {table}
            {s.inserted > 0 && <span className="text-success">+{s.inserted}</span>}
            {s.updated > 0 && <span className="text-warning">{s.updated} updated</span>}
            {s.deleted > 0 && <span className="text-danger">−{s.deleted}</span>}
          </Badge>
        ))}
      </div>
      <ul className="flex flex-col gap-1.5">
        {changes.map((change, index) => (
          <li key={index} className={cn("rounded-md border border-border px-2.5 py-1.5", compact && "py-1")}>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge tone={OP_TONE[change.op]}>{change.op}</Badge>
              <span className="font-mono font-medium">{change.table}</span>
              <span className="font-mono text-muted">{value(change.pk)}</span>
              {change.op === "update" && <span className="text-subtle">{plural(change.changed_columns.length, "column")}</span>}
            </div>
            {change.op === "update" && change.before && change.after ? (
              <table className="mt-1 text-[11.5px]">
                <tbody>
                  {change.changed_columns.map((column) => (
                    <tr key={column}>
                      <td className="pr-3 align-top font-mono text-muted">{column}</td>
                      <td className="pr-2 align-top font-mono text-danger line-through decoration-danger/50">{value(change.before![column])}</td>
                      <td className="align-top font-mono text-success">→ {value(change.after![column])}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="mt-1">
                <JsonPanel label={change.op === "insert" ? "New row" : "Deleted row"} value={change.after ?? change.before} />
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
