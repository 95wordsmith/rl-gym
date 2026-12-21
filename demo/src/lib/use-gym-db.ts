"use client";

import * as React from "react";
import type { Database } from "sql.js";

import type { RowChange } from "./demo-data";
import { applyChanges, openGymDatabase } from "./sqldb";

/** A private working copy of a gym's seed database, with the row changes applied to it so far. */
export function useGymDb(gymId: string | undefined) {
  const [state, setState] = React.useState<{ key?: string; db: Database | null; error?: unknown; changes: RowChange[]; version: number }>({ db: null, changes: [], version: 0 });
  const [generation, setGeneration] = React.useState(0);

  React.useEffect(() => {
    if (!gymId) return;
    let cancelled = false;
    let opened: Database | null = null;
    const key = `${gymId}:${generation}`;
    openGymDatabase(gymId).then(
      (db) => {
        opened = db;
        if (cancelled) db.close();
        else setState({ key, db, changes: [], version: 0 });
      },
      (error) => !cancelled && setState({ key, db: null, error, changes: [], version: 0 }),
    );
    return () => {
      cancelled = true;
      opened?.close();
    };
  }, [gymId, generation]);

  const apply = React.useCallback((changes: RowChange[]) => {
    setState((current) => {
      if (!current.db || !changes.length) return current;
      applyChanges(current.db, changes);
      // Later changes to the same row replace earlier ones in the highlighting.
      const merged = [...current.changes];
      for (const change of changes) {
        const index = merged.findIndex((c) => c.table === change.table && JSON.stringify(c.pk) === JSON.stringify(change.pk));
        if (index >= 0) {
          const first = merged[index];
          merged[index] = { ...change, op: first.op === "insert" ? "insert" : change.op, before: first.before, changed_columns: Array.from(new Set([...first.changed_columns, ...change.changed_columns])) };
        } else merged.push(change);
      }
      return { ...current, changes: merged, version: current.version + 1 };
    });
  }, []);

  const reset = React.useCallback(() => setGeneration((g) => g + 1), []);
  const touch = React.useCallback(() => setState((current) => ({ ...current, version: current.version + 1 })), []);

  const current = state.key === `${gymId}:${generation}`;
  return { db: current ? state.db : null, error: current ? state.error : undefined, changes: current ? state.changes : [], version: current ? state.version : 0, apply, reset, touch };
}
