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
  );
}
