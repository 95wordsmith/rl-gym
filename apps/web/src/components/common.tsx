"use client";

import { AlertTriangle, ChevronDown, ChevronRight, Copy, Inbox, Loader2, RefreshCw } from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { toast } from "sonner";

import { ApiError, errorMessage } from "@/lib/api";
import { cn, pretty } from "@/lib/utils";

import { Badge, Button, type Tone } from "./ui/primitives";
import { Tooltip } from "./ui/overlay";

// ----------------------------------------------------------------------------------------- page structure
export function PageHeader({ title, description, actions, breadcrumb }: { title: React.ReactNode; description?: React.ReactNode; actions?: React.ReactNode; breadcrumb?: Array<{ label: string; href?: string }> }) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        {breadcrumb && (
          <nav aria-label="Breadcrumb" className="mb-1 flex items-center gap-1 text-xs text-muted">
            {breadcrumb.map((item, index) => (
              <React.Fragment key={index}>
                {index > 0 && <ChevronRight className="size-3" />}
                {item.href ? (
                  <Link href={item.href} className="hover:text-foreground">
                    {item.label}
                  </Link>
                ) : (
                  <span>{item.label}</span>
                )}
              </React.Fragment>
            ))}
          </nav>
        )}
        <h1 className="truncate text-lg font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-0.5 max-w-3xl text-[13px] text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Section({ title, description, actions, children, className }: { title: React.ReactNode; description?: React.ReactNode; actions?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn("mb-6", className)}>
      <div className="mb-2 flex items-end justify-between gap-3">
        <div>
          <h2 className="text-[13px] font-semibold">{title}</h2>
          {description && <p className="text-xs text-muted">{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}

// ---------------------------------------------------------------------------- loading / empty / error
export function Loading({ label = "Loading…", className }: { label?: string; className?: string }) {
  return (
    <div role="status" className={cn("flex items-center justify-center gap-2 py-10 text-[13px] text-muted", className)}>
      <Loader2 className="size-4 animate-spin" />
      {label}
    </div>
  );
}

export function Empty({ title, description, action, icon, className }: { title: string; description?: React.ReactNode; action?: React.ReactNode; icon?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-1.5 px-4 py-10 text-center", className)}>
      <div className="text-subtle [&_svg]:size-6">{icon ?? <Inbox />}</div>
      <p className="text-[13px] font-medium">{title}</p>
      {description && <p className="max-w-md text-xs text-muted">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  const requestId = error instanceof ApiError ? error.requestId : undefined;
  return (
    <div role="alert" className={cn("flex flex-col items-center justify-center gap-1.5 px-4 py-10 text-center", className)}>
      <AlertTriangle className="size-6 text-danger" />
      <p className="text-[13px] font-medium">{errorMessage(error)}</p>
      {requestId && <p className="font-mono text-[11px] text-subtle">request {requestId}</p>}
      {onRetry && (
        <Button size="sm" className="mt-2" onClick={onRetry}>
          <RefreshCw /> Try again
        </Button>
      )}
    </div>
  );
}

/** Renders the right state for a query: loading, error (with retry) or the content. */
export function QueryState<T>({ query, children, loadingLabel }: { query: { data: T | undefined; error: unknown; isPending: boolean; refetch: () => unknown }; children: (data: T) => React.ReactNode; loadingLabel?: string }) {
  if (query.data !== undefined) return <>{children(query.data)}</>;
  if (query.error) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  return <Loading label={loadingLabel} />;
}

export function InlineError({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="flex items-start gap-1.5 rounded-md border border-danger/30 bg-danger-soft px-2.5 py-1.5 text-xs text-danger">
      <AlertTriangle className="mt-px size-3.5 shrink-0" />
      <span>{typeof error === "string" ? error : errorMessage(error)}</span>
    </p>
  );
}

export function Notice({ tone = "info", children, className }: { tone?: "info" | "warning" | "success"; children: React.ReactNode; className?: string }) {
  const tones = { info: "border-info/30 bg-info-soft text-info", warning: "border-warning/40 bg-warning-soft text-warning", success: "border-success/30 bg-success-soft text-success" };
  return <div className={cn("rounded-md border px-2.5 py-1.5 text-xs", tones[tone], className)}>{children}</div>;
}

// ------------------------------------------------------------------------------------------------- stats
export function Stat({ label, value, hint, tone }: { label: string; value: React.ReactNode; hint?: React.ReactNode; tone?: "success" | "danger" }) {
  return (
    <div className="rounded-lg border border-border px-3 py-2.5">
      <p className="text-xs text-muted">{label}</p>
      <p className={cn("tabular mt-0.5 text-xl font-semibold tracking-tight", tone === "success" && "text-success", tone === "danger" && "text-danger")}>{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-subtle">{hint}</p>}
    </div>
  );
}

export function KeyValue({ items, columns = 2 }: { items: Array<[string, React.ReactNode]>; columns?: 1 | 2 | 3 | 4 }) {
  const grid = { 1: "grid-cols-1", 2: "sm:grid-cols-2", 3: "sm:grid-cols-2 lg:grid-cols-3", 4: "sm:grid-cols-2 lg:grid-cols-4" }[columns];
  return (
    <dl className={cn("grid grid-cols-1 gap-x-6 gap-y-2", grid)}>
      {items.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-xs text-muted">{label}</dt>
          <dd className="break-words text-[13px]">{value ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

// ---------------------------------------------------------------------------------------------- statuses
const RUN_STATUS: Record<string, { label: string; tone: Tone; live?: boolean }> = {
  queued: { label: "Queued", tone: "neutral" },
  running: { label: "Running", tone: "info", live: true },
  paused: { label: "Paused", tone: "warning" },
  succeeded: { label: "Succeeded", tone: "success" },
  failed: { label: "Failed", tone: "danger" },
  error: { label: "Error", tone: "danger" },
  cancelled: { label: "Cancelled", tone: "neutral" },
  timed_out: { label: "Timed out", tone: "orange" },
  completed: { label: "Completed", tone: "success" },
};

export function StatusBadge({ status }: { status: string | null | undefined }) {
  const meta = RUN_STATUS[status ?? ""] ?? { label: status ?? "Unknown", tone: "neutral" as Tone };
  return (
    <Badge tone={meta.tone}>
      <span className={cn("size-1.5 rounded-full bg-current", meta.live && "pulse-dot")} />
      {meta.label}
    </Badge>
  );
}

const VALIDATION: Record<string, { label: string; tone: Tone }> = {
  validated: { label: "Validated", tone: "success" },
  invalid: { label: "Invalid", tone: "danger" },
  draft: { label: "Not validated", tone: "neutral" },
  uploaded: { label: "Uploaded", tone: "neutral" },
  validating: { label: "Validating…", tone: "info" },
  active: { label: "Active", tone: "success" },
  archived: { label: "Archived", tone: "neutral" },
};

export function ValidationBadge({ status, pending, stale }: { status: string; pending?: boolean; stale?: boolean }) {
  if (pending) return <Badge tone="info">Validating…</Badge>;
  const meta = VALIDATION[status] ?? { label: status, tone: "neutral" as Tone };
  return (
    <Tooltip content={stale ? "The task or its gym changed since the last validation." : undefined}>
      <Badge tone={stale ? "warning" : meta.tone}>{stale ? "Validation stale" : meta.label}</Badge>
    </Tooltip>
  );
}

export function DifficultyBadge({ difficulty }: { difficulty: string | null | undefined }) {
  if (!difficulty) return <span className="text-subtle">—</span>;
  const tone: Tone = difficulty === "easy" ? "success" : difficulty === "medium" ? "warning" : difficulty === "hard" ? "danger" : "neutral";
  return <Badge tone={tone}>{difficulty}</Badge>;
}

/** Marks scripted (oracle-replay) results wherever they appear, so they are never mistaken for model output. */
export function ScriptedBadge() {
  return (
    <Tooltip content="Scripted oracle replay — a testing provider that replays the task's reference solution. Not a model result.">
      <Badge tone="violet">scripted · test</Badge>
    </Tooltip>
  );
}

export function SuccessMark({ success }: { success: boolean | null | undefined }) {
  if (success === null || success === undefined) return <span className="text-subtle">—</span>;
  return <Badge tone={success ? "success" : "danger"}>{success ? "pass" : "fail"}</Badge>;
}

// ------------------------------------------------------------------------------------------------- JSON
export function CopyButton({ value, label = "Copy" }: { value: string; label?: string }) {
  return (
    <Button
      size="icon"
      variant="ghost"
      aria-label={label}
      title={label}
      onClick={(event) => {
        event.stopPropagation();
        navigator.clipboard.writeText(value).then(
          () => toast.success("Copied"),
          () => toast.error("Could not copy"),
        );
      }}
    >
      <Copy />
    </Button>
  );
}

/** Expandable JSON panel for tool arguments, results and configuration. */
export function JsonPanel({ label, value, defaultOpen = false, maxHeight = 320, tone }: { label: string; value: unknown; defaultOpen?: boolean; maxHeight?: number; tone?: "danger" }) {
  const [open, setOpen] = React.useState(defaultOpen);
  const text = React.useMemo(() => pretty(value), [value]);
  const summary = text.length > 90 ? `${text.replace(/\s+/g, " ").slice(0, 90)}…` : text.replace(/\s+/g, " ");
  return (
    <div className={cn("rounded-md border border-border bg-surface", tone === "danger" && "border-danger/30")}>
      <div className="flex items-center gap-1 px-2 py-1">
        <button type="button" className="flex min-w-0 flex-1 items-center gap-1.5 text-left text-xs" onClick={() => setOpen(!open)} aria-expanded={open}>
          {open ? <ChevronDown className="size-3.5 shrink-0 text-muted" /> : <ChevronRight className="size-3.5 shrink-0 text-muted" />}
          <span className="shrink-0 font-medium text-muted">{label}</span>
          {!open && <span className="truncate font-mono text-[11px] text-subtle">{summary}</span>}
        </button>
        <CopyButton value={text} label={`Copy ${label.toLowerCase()}`} />
      </div>
      {open && (
        <pre className="scroll-thin overflow-auto border-t border-border px-2.5 py-2 font-mono text-[11.5px] leading-relaxed" style={{ maxHeight }}>
          {text}
        </pre>
      )}
    </div>
  );
}

export function CodeBlock({ children, maxHeight = 400, className }: { children: string; maxHeight?: number; className?: string }) {
  return (
    <pre className={cn("scroll-thin overflow-auto whitespace-pre-wrap break-words rounded-md border border-border bg-surface px-3 py-2 font-mono text-[12px] leading-relaxed", className)} style={{ maxHeight }}>
      {children}
    </pre>
  );
}

/** A small Markdown renderer for gym READMEs (headings, lists, tables, code). Text is escaped; no raw HTML. */
export function Markdown({ source }: { source: string }) {
  const blocks = React.useMemo(() => parseMarkdown(source), [source]);
  return <div className="prose-doc max-w-none text-[13px]">{blocks}</div>;
}

function inline(text: string, keyPrefix: string): React.ReactNode[] {
  const parts: React.ReactNode[] = [];
  const pattern = /(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]+\]\([^)\s]+\))/g;
  let last = 0;
  let match: RegExpExecArray | null;
  let index = 0;
  while ((match = pattern.exec(text))) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    const token = match[0];
    const key = `${keyPrefix}-${index++}`;
    if (token.startsWith("`")) parts.push(<code key={key}>{token.slice(1, -1)}</code>);
    else if (token.startsWith("**")) parts.push(<strong key={key}>{token.slice(2, -2)}</strong>);
    else {
      const [, label, href] = /\[([^\]]+)\]\(([^)\s]+)\)/.exec(token)!;
      const safe = /^(https?:\/\/|\/|#)/.test(href);
      parts.push(
        safe ? (
          <a key={key} href={href} target={href.startsWith("http") ? "_blank" : undefined} rel="noreferrer noopener">
            {label}
          </a>
        ) : (
          label
        ),
      );
    }
    last = match.index + token.length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

function parseMarkdown(source: string): React.ReactNode[] {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const out: React.ReactNode[] = [];
  let i = 0;
  let key = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (line.startsWith("```")) {
      const code: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].startsWith("```")) code.push(lines[i++]);
      i += 1;
      out.push(
        <pre key={key++}>
          <code>{code.join("\n")}</code>
        </pre>,
      );
    } else if (/^#{1,4}\s/.test(line)) {
      const level = line.match(/^#+/)![0].length;
      const text = inline(line.replace(/^#+\s*/, ""), `h${key}`);
      out.push(level === 1 ? <h1 key={key++}>{text}</h1> : level === 2 ? <h2 key={key++}>{text}</h2> : <h3 key={key++}>{text}</h3>);
      i += 1;
    } else if (line.trim().startsWith("|") && lines[i + 1]?.trim().match(/^\|?\s*:?-{2,}/)) {
      const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
      const header = cells(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(cells(lines[i++]));
      out.push(
        <table key={key++}>
          <thead>
            <tr>{header.map((cell, index) => <th key={index}>{inline(cell, `th${key}-${index}`)}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={rowIndex}>{row.map((cell, index) => <td key={index}>{inline(cell, `td${key}-${rowIndex}-${index}`)}</td>)}</tr>
            ))}
          </tbody>
        </table>,
      );
    } else if (/^\s*([-*]|\d+\.)\s+/.test(line)) {
      const ordered = /^\s*\d+\./.test(line);
      const items: string[] = [];
      while (i < lines.length && (/^\s*([-*]|\d+\.)\s+/.test(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && items.length > 0))) {
        if (/^\s*([-*]|\d+\.)\s+/.test(lines[i])) items.push(lines[i].replace(/^\s*([-*]|\d+\.)\s+/, ""));
        else items[items.length - 1] += ` ${lines[i].trim()}`;
        i += 1;
      }
      const children = items.map((item, index) => <li key={index}>{inline(item, `li${key}-${index}`)}</li>);
      out.push(ordered ? <ol key={key++}>{children}</ol> : <ul key={key++}>{children}</ul>);
    } else if (!line.trim()) {
      i += 1;
    } else {
      const paragraph: string[] = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|```|\s*([-*]|\d+\.)\s+|\|)/.test(lines[i])) paragraph.push(lines[i++]);
      out.push(<p key={key++}>{inline(paragraph.join(" "), `p${key}`)}</p>);
    }
  }
  return out;
}
