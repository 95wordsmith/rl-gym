"use client";

import { useMutation } from "@tanstack/react-query";
import { EyeOff } from "lucide-react";
import * as React from "react";

import { api } from "@/lib/api";
import type { SftTrajectory } from "@/lib/sft";
import { dateTime, plural } from "@/lib/utils";

import { InlineError, JsonPanel, Notice } from "../common";
import { DbBrowser, type DbSource, DiffView } from "../db-browser";
import { ConfirmDialog, Dialog } from "../ui/overlay";
import { Button } from "../ui/primitives";

type Part = "database" | "diff" | "verifiers";

const PARTS: Array<{ id: Part; label: string; description: string }> = [
  { id: "database", label: "The database", description: "Every table of the trajectory's database copy, as it is now." },
  { id: "diff", label: "What changed", description: "The rows the tool calls added, changed or removed." },
  { id: "verifiers", label: "The verifiers", description: "How the task decides whether it was solved." },
];

/**
 * The parts of the environment a model cannot see. While a trajectory is being written they stay closed; opening
 * one is the author's decision, it is asked for explicitly and it is written down on the trajectory.
 */
export function HiddenState({ trajectory, onRevealed }: { trajectory: SftTrajectory; onRevealed: () => void }) {
  const [asking, setAsking] = React.useState<Part | null>(null);
  const [shown, setShown] = React.useState<{ part: Part; data: any } | null>(null);
  const path = `/sft/trajectories/${trajectory.id}/reveal`;
  const recorded = trajectory.mine && trajectory.can_edit;
  const reveal = useMutation({
    mutationFn: (part: Part) => api(path, { body: { what: part } }),
    onSuccess: (answer, part) => {
      setShown({ part, data: answer.data });
      setAsking(null);
      if (answer.recorded) onRevealed();
    },
  });
  const open = (part: Part) => {
    reveal.reset();
    // Somebody who is not writing this trajectory looks without leaving a mark on it.
    if (recorded) setAsking(part);
    else reveal.mutate(part);
  };
  const parts = PARTS.filter((part) => part.id !== "verifiers" || trajectory.task);
  const source: DbSource | null =
    shown?.part === "database"
      ? {
          key: ["sft-hidden-rows", trajectory.id, trajectory.revision],
          tables: shown.data.tables ?? [],
          rows: (target, page, pageSize, onlyChanged) => ({ path, body: { what: "database", table: target.table, page, page_size: pageSize, only_changed: onlyChanged } }),
          unwrap: (answer) => answer.data,
          diffAware: true,
        }
      : null;

  return (
    <div className="flex flex-col gap-3" data-testid="sft-hidden-state">
      <Notice tone="warning">
        <span className="flex items-start gap-2">
          <EyeOff className="mt-0.5 size-4 shrink-0" />
          <span>
            A model sees the instructions, the user&apos;s turns, the tools and their results. It does not see what is below.
            {recorded
              ? " If you look, the trajectory says so and the reviewer is told."
              : trajectory.review.can.look_behind
                ? " You are not writing this trajectory, so looking leaves no mark on it."
                : " It is open to the author, to whoever reviews the trajectory, and to administrators."}
          </span>
        </span>
      </Notice>
      <ul className="flex flex-col gap-2">
        {parts.map((part) => (
          <li key={part.id} className="flex items-center gap-3 rounded-md border border-border px-3 py-2">
            <span className="min-w-0 flex-1">
              <span className="block text-[13px] font-medium">{part.label}</span>
              <span className="block text-xs text-muted">{part.description}</span>
            </span>
            <Button size="sm" disabled={!trajectory.review.can.look_behind} loading={reveal.isPending && reveal.variables === part.id} onClick={() => open(part.id)}>
              {recorded ? "Reveal…" : "Open"}
            </Button>
          </li>
        ))}
      </ul>
      {reveal.error && !asking && <InlineError error={reveal.error} />}
      {trajectory.revealed.length > 0 && (
        <div className="text-xs text-muted" data-testid="sft-revealed">
          <p className="font-medium">The author has looked at:</p>
          <ul className="mt-1 list-disc pl-5">
            {trajectory.revealed.map((entry) => (
              <li key={entry.what}>
                {PARTS.find((part) => part.id === entry.what)?.label.toLowerCase() ?? entry.what} · {plural(entry.times, "time")} · first on {dateTime(entry.at)}
              </li>
            ))}
          </ul>
        </div>
      )}

      <ConfirmDialog
        open={asking !== null}
        onOpenChange={(next) => !next && setAsking(null)}
        title={`Reveal ${PARTS.find((part) => part.id === asking)?.label.toLowerCase() ?? ""}?`}
        description={
          <>
            A model that solves this task cannot see this. A conversation written with knowledge the model does not have teaches it to guess. If you
            reveal it, that is recorded on the trajectory and it is flagged for the reviewer.
            {reveal.error ? <span className="mt-2 block text-danger">{(reveal.error as Error).message}</span> : null}
          </>
        }
        confirmLabel="Reveal and record it"
        loading={reveal.isPending}
        onConfirm={() => asking && reveal.mutate(asking)}
      />

      <Dialog open={shown !== null} onOpenChange={(next) => !next && setShown(null)} title={PARTS.find((part) => part.id === shown?.part)?.label ?? ""} description="Not visible to a model." size="xl">
        {shown?.part === "database" && source && <DbBrowser source={source} />}
        {shown?.part === "diff" && <DiffView diff={shown.data} />}
        {shown?.part === "verifiers" && (
          <div className="flex flex-col gap-2">
            <JsonPanel label="Verifiers" value={shown.data.verifiers} defaultOpen maxHeight={420} />
            <JsonPanel label="Success criteria" value={shown.data.success_criteria} defaultOpen />
          </div>
        )}
      </Dialog>
    </div>
  );
}
