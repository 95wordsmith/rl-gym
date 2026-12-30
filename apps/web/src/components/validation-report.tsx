"use client";

import { AlertTriangle, CheckCircle2, CircleSlash, XCircle } from "lucide-react";

import { cn } from "@/lib/utils";

import { Empty, JsonPanel, Loading } from "./common";
import { Badge } from "./ui/primitives";

const LOOK: Record<string, { icon: React.ElementType; color: string; text: string }> = {
  pass: { icon: CheckCircle2, color: "text-success", text: "text-muted" },
  warn: { icon: AlertTriangle, color: "text-warning", text: "text-warning" },
  skip: { icon: CircleSlash, color: "text-subtle", text: "text-muted" },
};
const PROBLEM = { icon: XCircle, color: "text-danger", text: "text-danger" };

/** The checks of a validation: what was looked at, and what to repair. */
export function ValidationReport({ report }: { report: any }) {
  if (!report) return <Empty className="py-6" title="Not validated yet" description="Validation replays the golden solution through the real agent loop and checks that the task is solvable, non-trivial and deterministic." />;
  if (report.pending) return <Loading label="Validation is running…" />;
  return (
    <>
    <ul className="divide-y divide-border" data-testid="validation-report">
      {report.checks.map((check: any) => {
        const { icon: Icon, color, text } = LOOK[check.status] ?? PROBLEM;
        return (
          <li key={check.id} className="flex items-start gap-2.5 px-3.5 py-2" data-check={check.id} data-status={check.status}>
            <Icon className={cn("mt-0.5 size-4 shrink-0", color)} />
            <div className="min-w-0">
              <p className="font-medium">
                {check.label} {!check.blocking && <Badge tone="outline">advisory</Badge>}
              </p>
              {check.detail && <p className={cn("whitespace-pre-wrap break-words text-xs", text)}>{check.detail}</p>}
              {check.data && (
                <div className="mt-1">
                  <JsonPanel label="Details" value={check.data} />
                </div>
              )}
            </div>
          </li>
        );
      })}
    </ul>
    <GoldenRun run={report.golden_run} />
    </>
  );
}

/** The golden solution as validation replayed it: every call, what was sent and what the tool returned. */
export function GoldenRun({ run }: { run: any }) {
  if (!run) return null;
  const steps: any[] = run.steps ?? [];
  return (
    <div className="border-t border-border px-3.5 py-3" data-testid="golden-run">
      <p className="font-medium">The golden solution as it was replayed</p>
      <p className="mb-2 text-xs text-muted">
        Each call with the arguments sent and the output the tool returned, on a private copy of the starting database. Final state{" "}
        <span className="font-mono">{String(run.final_state_hash ?? "").slice(0, 16)}…</span>, reward {run.terminal_reward ?? "none"}
        {run.verifier_results?.length ? `, ${run.verifier_results.filter((v: any) => v.passed).length} of ${run.verifier_results.length} verifiers passed` : ""}.
      </p>
      {steps.length === 0 ? (
        <p className="text-xs text-muted">The golden solution has no steps.</p>
      ) : (
        <ol className="space-y-2">
          {steps.map((step) => (
            <li key={step.step} className="rounded-md border border-border p-2" data-testid="golden-step">
              <p className="mb-1 flex flex-wrap items-center gap-2 text-xs">
                <span className="tabular text-muted">Step {step.step}</span>
                <span className="font-mono font-medium">{step.tool_name}</span>
                <Badge tone={step.status === "ok" ? "success" : "danger"}>{step.status}</Badge>
                {step.output_truncated && <Badge tone="outline">output cut at {step.output_text?.length ?? 0} of {step.output_chars} characters</Badge>}
              </p>
              <div className="space-y-1">
                <JsonPanel label="Arguments" value={step.arguments} />
                <JsonPanel label="Output" value={step.output_truncated ? step.output_text : step.output} />
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
