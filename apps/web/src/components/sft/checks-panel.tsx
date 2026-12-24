"use client";

import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, ListChecks, MinusCircle, Send, XCircle } from "lucide-react";
import * as React from "react";

import { InlineError, Notice } from "@/components/common";
import { Badge, Button, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { findingTurnId, MIN_REASON_CHARS, missingReasons, reportIsCurrent, type SftCheck, type SftTrajectory, type SftVersion, versionEvent } from "@/lib/sft";
import { cn, dateTime, plural } from "@/lib/utils";

const MARK = {
  pass: { icon: CheckCircle2, className: "text-success", label: "passed" },
  warning: { icon: AlertTriangle, className: "text-warning", label: "warning" },
  fail: { icon: XCircle, className: "text-danger", label: "failed" },
} as const;

function CheckRow({ check, trajectory, reason, onReason, onJump, editable }: { check: SftCheck; trajectory: SftTrajectory; reason: string; onReason: (text: string) => void; onJump: (turnId: string) => void; editable: boolean }) {
  // A check with nothing to look at is neither passed nor failed, and is shown as such.
  const idle = check.applicable === false;
  const mark = idle ? { icon: MinusCircle, className: "text-subtle", label: "not applicable" } : MARK[check.status];
  const Icon = mark.icon;
  const short = reason.trim().length < MIN_REASON_CHARS;
  return (
    <li className={cn("rounded-md border border-border px-2.5 py-2", idle && "bg-surface")} data-testid="sft-check" data-check={check.id} data-status={idle ? "not_applicable" : check.status}>
      <div className="flex items-start gap-2">
        <Icon className={cn("mt-0.5 size-4 shrink-0", mark.className)} aria-label={mark.label} />
        <div className="min-w-0 flex-1">
          <p className={cn("text-[13px] font-medium leading-snug", idle && "text-muted")}>
            <span className="mr-1.5 tabular text-subtle">{check.number}</span>
            {check.title}
          </p>
          {idle && <p className="mt-0.5 text-[11px] text-subtle">Not applicable{check.note ? `: ${check.note}` : "."}</p>}
          {check.heuristic && (
            <p className="mt-0.5 text-[11px] text-subtle">
              <Badge tone="outline">pattern matching</Badge> can be wrong, so it only warns
            </p>
          )}
        </div>
      </div>
      {check.findings.length > 0 && (
        <ul className="mt-2 flex flex-col gap-1.5 text-xs">
          {check.findings.map((finding, index) => {
            const target = findingTurnId(trajectory.turns, finding.turn_id);
            return (
              <li key={index} className="flex gap-2">
                {target && finding.turn ? (
                  <button type="button" className="shrink-0 whitespace-nowrap font-medium text-accent underline-offset-2 hover:underline" onClick={() => onJump(target)}>
                    Turn {finding.turn}
                  </button>
                ) : (
                  <span className="shrink-0 whitespace-nowrap font-medium text-muted">Whole</span>
                )}
                <span className="min-w-0 break-words text-muted">{finding.message}</span>
              </li>
            );
          })}
          {check.more_findings > 0 && <li className="text-subtle">… and {plural(check.more_findings, "more finding")}.</li>}
        </ul>
      )}
      {!idle && check.note && (check.status !== "pass" || check.id.startsWith("safety_") || check.id === "verifiers" || check.id === "duplicates") && <p className="mt-2 text-[11px] text-subtle">{check.note}</p>}
      {check.status === "warning" && editable && (
        <div className="mt-2">
          <Textarea
            aria-label={`Reason for handing in despite: ${check.title}`}
            rows={2}
            placeholder="Why this is right as it is. The reviewer reads this."
            value={reason}
            onChange={(event) => onReason(event.target.value)}
          />
          {short && <p className="mt-1 text-[11px] text-subtle">A warning needs a written reason of at least {MIN_REASON_CHARS} characters before the trajectory can be handed in.</p>}
        </div>
      )}
    </li>
  );
}

/**
 * The automatic checks of a trajectory: what passed, what stops the hand-in, and what needs a written reason.
 * The report describes the conversation as it was when the checks ran; after a change it is marked as old.
 */
export function ChecksPanel({
  trajectory,
  reasons,
  onReasons,
  onRun,
  onSubmit,
  onJump,
  running,
  submitting,
  error,
}: {
  trajectory: SftTrajectory;
  reasons: Record<string, string>;
  onReasons: (next: Record<string, string>) => void;
  onRun: () => void;
  onSubmit: () => void;
  onJump: (turnId: string) => void;
  running: boolean;
  submitting: boolean;
  error: unknown;
}) {
  const report = trajectory.checks;
  const editable = trajectory.can_edit;
  // The reviewer who has taken the trajectory runs the checks again after changing tags.
  const reviewing = trajectory.review.can.tag;
  const current = reportIsCurrent(trajectory);
  const missing = missingReasons(current ? report : null, reasons);
  const versions = useQuery<{ items: SftVersion[] }>({
    queryKey: ["sft-versions", trajectory.id, trajectory.version],
    queryFn: () => api(`/sft/trajectories/${trajectory.id}/versions`),
    enabled: trajectory.version > 0,
  });

  return (
    <div className="flex flex-col gap-3" data-testid="sft-checks">
      {editable && (
        <div className="flex flex-wrap items-center gap-2">
          <Button loading={running} disabled={submitting} onClick={onRun}>
            <ListChecks />
            Run the checks
          </Button>
          <Button variant="primary" loading={submitting} disabled={running || (current && (report?.blocked || missing.length > 0))} onClick={onSubmit}>
            <Send />
            Hand in
          </Button>
        </div>
      )}
      {reviewing && (
        <div className="flex flex-wrap items-center gap-2">
          <Button loading={running} onClick={onRun}>
            <ListChecks />
            Run the checks again
          </Button>
        </div>
      )}
      {report?.outdated && (
        <Notice tone="warning">
          <span data-testid="sft-report-outdated">
            A reviewer changed tags after this report was made, so it describes other tags.{reviewing ? " Run the checks again; an approval runs them first in any case." : ""}
          </span>
        </Notice>
      )}
      {editable && <p className="text-[11px] text-subtle">Running the checks makes every tool call again on a fresh copy of the starting database. Handing in runs them first.</p>}
      {error != null && <InlineError error={error} />}

      {!report ? (
        <p className="text-xs text-muted">{editable ? "The checks have not run yet." : "This trajectory has no check report."}</p>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted" data-testid="sft-check-summary">
            <span>
              {report.summary.pass} passed · {plural(report.summary.warning, "warning")} · {report.summary.fail} failed
              {report.summary.not_applicable ? ` · ${report.summary.not_applicable} not applicable` : ""}
            </span>
            <span>· {dateTime(report.ran_at)}</span>
          </div>
          {editable && !current && (
            <Notice tone="warning">
              <span data-testid="sft-report-old">The conversation changed after this report. Run the checks again.</span>
            </Notice>
          )}
          {editable && current && report.blocked && <Notice tone="warning">A failed check stops the hand-in. Fix what it names and run the checks again.</Notice>}
          <ul className="flex flex-col gap-2">
            {report.checks.map((check) => (
              <CheckRow
                key={check.id}
                check={check}
                trajectory={trajectory}
                editable={editable && current}
                reason={reasons[check.id] ?? ""}
                onReason={(text) => onReasons({ ...reasons, [check.id]: text })}
                onJump={onJump}
              />
            ))}
          </ul>
          {(report.not_built ?? []).length > 0 && (
            <p className="text-[11px] text-subtle" data-testid="sft-checks-not-built">
              Not part of this report, because they are not built yet: {report.not_built.map((item) => item.title.toLowerCase()).join("; ")}.
            </p>
          )}
        </>
      )}

      {!editable && trajectory.overrides.length > 0 && (
        <div className="rounded-md border border-border px-2.5 py-2 text-xs" data-testid="sft-overrides">
          <p className="font-medium">Handed in with {plural(trajectory.overrides.length, "warning")}, for these reasons</p>
          <ul className="mt-1 flex flex-col gap-1.5">
            {trajectory.overrides.map((item) => (
              <li key={item.check}>
                <span className="text-muted">{item.title}:</span> {item.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      {trajectory.version > 0 && (
        <div className="text-xs" data-testid="sft-versions">
          <p className="mb-1 font-medium">Versions</p>
          <ul className="flex flex-col gap-1 text-muted">
            {(versions.data?.items ?? []).map((item) => (
              <li key={item.version} data-state={item.state}>
                Version {item.version} · {versionEvent(item)} {dateTime(item.created_at)}
                {item.created_by ? ` by ${item.created_by}` : ""} · {plural(item.counts.tool_calls, "tool call")}
                {item.overrides.length > 0 ? ` · ${plural(item.overrides.length, "warning")} with a reason` : ""}
              </li>
            ))}
          </ul>
          <p className="mt-1 text-[11px] text-subtle">Each hand-in and each decision of a reviewer is kept as the trajectory was at that moment, with its safety tags.</p>
        </div>
      )}
    </div>
  );
}
