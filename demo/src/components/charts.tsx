"use client";

import { BarChart3, Table2 } from "lucide-react";
import * as React from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip as ChartTooltip, XAxis, YAxis } from "recharts";

import { cn, num, pct } from "@/lib/utils";

import { Empty } from "./common";
import { Button, Card, CardHeader } from "./ui/primitives";
import { Table, Td, Th } from "./ui/table";

/** Categorical series colours in their fixed order (never cycled; see globals.css). */
export const SERIES = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)", "var(--chart-6)"];
export const STATUS_COLOR = { good: "var(--status-good)", warning: "var(--status-warning)", serious: "var(--status-serious)", critical: "var(--status-critical)", neutral: "var(--status-neutral)" };

const AXIS = { fontSize: 11, fill: "var(--muted)" };
const GRID = "var(--chart-grid)";
const AXIS_LINE = { stroke: "var(--chart-axis)" };

export interface ChartTable {
  columns: string[];
  rows: Array<Array<React.ReactNode>>;
}

/**
 * Frame for every chart: title, the question it answers, an empty state when there is no data, and a
 * table view of exactly the plotted numbers (so nothing is conveyed by colour or shape alone).
 */
export function ChartCard({ title, description, table, empty, emptyText, children, className, legend }: { title: string; description?: string; table?: ChartTable; empty?: boolean; emptyText?: string; children: React.ReactNode; className?: string; legend?: Array<{ label: string; color: string }> }) {
  const [view, setView] = React.useState<"chart" | "table">("chart");
  return (
    <Card className={className}>
      <CardHeader
        title={title}
        description={description}
        actions={
          table && !empty ? (
            <Button size="icon" variant="ghost" aria-label={view === "chart" ? "Show as table" : "Show as chart"} title={view === "chart" ? "Show as table" : "Show as chart"} onClick={() => setView(view === "chart" ? "table" : "chart")}>
              {view === "chart" ? <Table2 /> : <BarChart3 />}
            </Button>
          ) : undefined
        }
      />
      {empty ? (
        <Empty className="py-8" title="No data yet" description={emptyText ?? "This chart fills in as runs finish."} />
      ) : view === "table" && table ? (
        <div className="max-h-72 overflow-auto">
          <Table>
            <thead>
              <tr>{table.columns.map((column, index) => <Th key={column} className={cn(index > 0 && "text-right")}>{column}</Th>)}</tr>
            </thead>
            <tbody>
              {table.rows.map((row, rowIndex) => (
                <tr key={rowIndex}>{row.map((cell, index) => <Td key={index} className={cn(index > 0 && "tabular text-right")}>{cell}</Td>)}</tr>
              ))}
            </tbody>
          </Table>
        </div>
      ) : (
        <div className="px-3 pb-3 pt-3">
          {legend && legend.length > 1 && (
            <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
              {legend.map((item) => (
                <span key={item.label} className="inline-flex items-center gap-1.5">
                  <span className="size-2 rounded-sm" style={{ background: item.color }} />
                  {item.label}
                </span>
              ))}
            </div>
          )}
          {children}
        </div>
      )}
    </Card>
  );
}

function TooltipBox({ title, rows }: { title: React.ReactNode; rows: Array<{ label: string; value: React.ReactNode; color?: string }> }) {
  return (
    <div className="rounded-md border border-border bg-background px-2.5 py-1.5 text-xs shadow-md">
      <p className="mb-1 font-medium">{title}</p>
      {rows.map((row) => (
        <p key={row.label} className="flex items-center justify-between gap-4 text-muted">
          <span className="inline-flex items-center gap-1.5">
            {row.color && <span className="size-2 rounded-sm" style={{ background: row.color }} />}
            {row.label}
          </span>
          <span className="tabular font-medium text-foreground">{row.value}</span>
        </p>
      ))}
    </div>
  );
}

export interface SeriesSpec {
  key: string;
  label: string;
  color: string;
  format?: (value: number | null | undefined) => string;
}

/** One or more lines over an ordered x axis (time, k). One y scale only. */
export function LinePlot({ data, x, series, height = 200, yFormat = (value) => num(value), yDomain, xFormat }: { data: any[]; x: string; series: SeriesSpec[]; height?: number; yFormat?: (value: number) => string; yDomain?: [number, number]; xFormat?: (value: any) => string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 6, right: 12, bottom: 0, left: -8 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey={x} tick={AXIS} tickLine={false} axisLine={AXIS_LINE} tickFormatter={xFormat} minTickGap={24} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={yFormat} domain={yDomain ?? [0, "auto"]} width={44} />
        <ChartTooltip
          cursor={{ stroke: "var(--chart-axis)", strokeDasharray: "3 3" }}
          content={({ active, payload, label }: any) =>
            active && payload?.length ? (
              <TooltipBox
                title={xFormat ? xFormat(label) : label}
                rows={series.map((item) => ({ label: item.label, color: item.color, value: (item.format ?? ((value) => yFormat(value as number)))(payload[0].payload[item.key]) }))}
              />
            ) : null
          }
        />
        {series.map((item) => (
          <Line key={item.key} type="monotone" dataKey={item.key} name={item.label} stroke={item.color} strokeWidth={2} dot={{ r: 3, strokeWidth: 0, fill: item.color }} activeDot={{ r: 5, stroke: "var(--background)", strokeWidth: 2 }} connectNulls={false} isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

/** Vertical bars; several series are stacked (parts of one total), never placed on a second axis. */
export function BarPlot({ data, x, series, height = 200, yFormat = (value) => num(value), xFormat, stacked = true }: { data: any[]; x: string; series: SeriesSpec[]; height?: number; yFormat?: (value: number) => string; xFormat?: (value: any) => string; stacked?: boolean }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 6, right: 12, bottom: 0, left: -8 }} barCategoryGap="28%">
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey={x} tick={AXIS} tickLine={false} axisLine={AXIS_LINE} tickFormatter={xFormat} minTickGap={16} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={yFormat} allowDecimals={false} width={44} />
        <ChartTooltip
          cursor={{ fill: "var(--surface-2)" }}
          content={({ active, payload, label }: any) =>
            active && payload?.length ? (
              <TooltipBox title={xFormat ? xFormat(label) : label} rows={series.map((item) => ({ label: item.label, color: item.color, value: (item.format ?? ((value) => yFormat(value as number)))(payload[0].payload[item.key]) }))} />
            ) : null
          }
        />
        {series.map((item, index) => (
          <Bar
            key={item.key}
            dataKey={item.key}
            name={item.label}
            stackId={stacked ? "total" : undefined}
            fill={item.color}
            stroke="var(--background)"
            strokeWidth={series.length > 1 ? 1.5 : 0}
            maxBarSize={28}
            radius={index === series.length - 1 || !stacked ? [3, 3, 0, 0] : 0}
            isAnimationActive={false}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

/**
 * Ranked horizontal bars with the value written next to each bar — the right form for "how do a handful of
 * named things compare on one measure" (success rate by gym, by model, by difficulty…).
 */
export function BarList({ items, format = (value) => pct(value), max, color = SERIES[0], onSelect }: { items: Array<{ key: string; label: React.ReactNode; value: number | null; hint?: string; badge?: React.ReactNode }>; format?: (value: number | null) => string; max?: number; color?: string; onSelect?: (key: string) => void }) {
  const top = max ?? Math.max(1e-9, ...items.map((item) => item.value ?? 0));
  return (
    <ul className="flex flex-col gap-2">
      {items.map((item) => {
        const width = item.value === null ? 0 : Math.max(0, Math.min(100, (item.value / top) * 100));
        const row = (
          <>
            <div className="flex items-baseline justify-between gap-3 text-xs">
              <span className="flex min-w-0 items-center gap-1.5 truncate">
                <span className="truncate">{item.label}</span>
                {item.badge}
              </span>
              <span className="tabular shrink-0 font-medium">
                {format(item.value)}
                {item.hint && <span className="ml-1.5 font-normal text-subtle">{item.hint}</span>}
              </span>
            </div>
            <div className="mt-1 h-1.5 rounded-full bg-surface-2">
              {item.value !== null && <div className="h-1.5 rounded-full" style={{ width: `${width}%`, minWidth: width > 0 ? 3 : 0, background: color }} />}
            </div>
          </>
        );
        return (
          <li key={item.key}>
            {onSelect ? (
              <button type="button" className="w-full rounded text-left hover:opacity-80" onClick={() => onSelect(item.key)}>
                {row}
              </button>
            ) : (
              row
            )}
          </li>
        );
      })}
    </ul>
  );
}

/** Table cell shaded by a rate in [0, 1] (single hue, light → dark); the number is always printed. */
export function HeatCell({ value, label, title }: { value: number | null | undefined; label?: React.ReactNode; title?: string }) {
  if (value === null || value === undefined) return <span className="text-subtle">—</span>;
  const strength = Math.round(12 + value * 58);
  return (
    <span
      title={title}
      className="tabular inline-block min-w-12 rounded px-1.5 py-0.5 text-center text-xs font-medium"
      style={{ background: `color-mix(in oklab, var(--chart-1) ${strength}%, transparent)`, color: value > 0.6 ? "#ffffff" : "var(--foreground)" }}
    >
      {label ?? pct(value)}
    </span>
  );
}
