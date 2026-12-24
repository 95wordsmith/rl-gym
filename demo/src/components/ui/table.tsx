"use client";

import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight } from "lucide-react";
import * as React from "react";

import { cn, num } from "@/lib/utils";

import { Button } from "./primitives";

export function Table({ className, ...props }: React.TableHTMLAttributes<HTMLTableElement>) {
  return (
    <div className="scroll-thin w-full overflow-x-auto">
      <table className={cn("w-full border-collapse text-left text-[13px]", className)} {...props} />
    </div>
  );
}

export function Th({ className, ...props }: React.ThHTMLAttributes<HTMLTableCellElement>) {
  return <th className={cn("whitespace-nowrap border-b border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted", className)} {...props} />;
}

export function Td({ className, ...props }: React.TdHTMLAttributes<HTMLTableCellElement>) {
  return <td className={cn("border-b border-border px-3 py-1.5 align-middle", className)} {...props} />;
}

export function Tr({ className, clickable, ...props }: React.HTMLAttributes<HTMLTableRowElement> & { clickable?: boolean }) {
  return <tr className={cn("last:[&>td]:border-b-0", clickable && "cursor-pointer hover:bg-surface", className)} {...props} />;
}

export interface Column<T> {
  key: string;
  header: React.ReactNode;
  cell: (row: T) => React.ReactNode;
  /** Value used for client-side sorting; omit to make the column unsortable. */
  sort?: (row: T) => string | number | null | undefined;
  align?: "left" | "right";
  className?: string;
}

/** Client-side sortable table for lists that are already loaded (a page of results, a breakdown, …). */
export function DataTable<T>({
  columns,
  rows,
  rowKey,
  onRowClick,
  initialSort,
  empty,
  dense,
}: {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  onRowClick?: (row: T) => void;
  initialSort?: { key: string; direction: "asc" | "desc" };
  empty?: React.ReactNode;
  dense?: boolean;
}) {
  const [sort, setSort] = React.useState(initialSort);
  const sorted = React.useMemo(() => {
    const column = columns.find((item) => item.key === sort?.key);
    if (!sort || !column?.sort) return rows;
    const factor = sort.direction === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const left = column.sort!(a);
      const right = column.sort!(b);
      if (left === right) return 0;
      if (left === null || left === undefined) return 1; // missing values last, whatever the direction
      if (right === null || right === undefined) return -1;
      return (left < right ? -1 : 1) * factor;
    });
  }, [rows, columns, sort]);

  return (
    <Table>
      <thead>
        <tr>
          {columns.map((column) => {
            const active = sort?.key === column.key;
            return (
              <Th key={column.key} className={cn(column.align === "right" && "text-right", column.className)} aria-sort={active ? (sort!.direction === "asc" ? "ascending" : "descending") : undefined}>
                {column.sort ? (
                  <button
                    type="button"
                    className={cn("inline-flex items-center gap-1 hover:text-foreground", active && "text-foreground")}
                    onClick={() => setSort({ key: column.key, direction: active && sort!.direction === "desc" ? "asc" : "desc" })}
                  >
                    {column.header}
                    {active && (sort!.direction === "asc" ? <ArrowUp className="size-3" /> : <ArrowDown className="size-3" />)}
                  </button>
                ) : (
                  column.header
                )}
              </Th>
            );
          })}
        </tr>
      </thead>
      <tbody>
        {sorted.length === 0 && empty ? (
          <tr>
            <td colSpan={columns.length} className="px-3 py-8 text-center text-muted">
              {empty}
            </td>
          </tr>
        ) : (
          sorted.map((row) => (
            <Tr key={rowKey(row)} clickable={!!onRowClick} onClick={onRowClick ? () => onRowClick(row) : undefined}>
              {columns.map((column) => (
                <Td key={column.key} className={cn(column.align === "right" && "tabular text-right", dense && "py-1", column.className)}>
                  {column.cell(row)}
                </Td>
              ))}
            </Tr>
          ))
        )}
      </tbody>
    </Table>
  );
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (page: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize && page === 1) return <div className="px-3 py-2 text-xs text-muted">{num(total)} {total === 1 ? "row" : "rows"}</div>;
  return (
    <div className="flex items-center justify-between gap-3 px-3 py-2 text-xs text-muted">
      <span className="tabular">
        {num((page - 1) * pageSize + 1)}–{num(Math.min(page * pageSize, total))} of {num(total)}
      </span>
      <span className="flex items-center gap-1">
        <Button size="icon" variant="ghost" aria-label="Previous page" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          <ChevronLeft />
        </Button>
        <span className="tabular px-1">
          {page} / {pages}
        </span>
        <Button size="icon" variant="ghost" aria-label="Next page" disabled={page >= pages} onClick={() => onPage(page + 1)}>
          <ChevronRight />
        </Button>
      </span>
    </div>
  );
}
