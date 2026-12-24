"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { SFT_STATES, type SftSummary, timeSpent } from "@/lib/sft";
import { relativeTime } from "@/lib/utils";

import { Tooltip } from "../ui/overlay";
import { Badge } from "../ui/primitives";
import { type Column, DataTable } from "../ui/table";

export function StateBadge({ state }: { state: string }) {
  const known = SFT_STATES[state];
  return <Badge tone={known?.tone ?? "neutral"}>{known?.label ?? state}</Badge>;
}

/** Trajectories as a list; a row opens the trajectory. */
export function TrajectoryTable({ rows, showProject = true, empty }: { rows: SftSummary[]; showProject?: boolean; empty: React.ReactNode }) {
  const router = useRouter();
  const columns: Column<SftSummary>[] = [
    {
      key: "title",
      header: "Trajectory",
      sort: (row) => (row.title || "").toLowerCase(),
      cell: (row) => (
        <span className="flex flex-col">
          <Link href={`/sft/authoring/${row.id}`} className="font-medium hover:underline" onClick={(event) => event.stopPropagation()}>
            {row.title || "Untitled trajectory"}
          </Link>
          {row.task_id && <span className="font-mono text-[11px] text-subtle">{row.task_id}</span>}
        </span>
      ),
    },
    ...(showProject ? [{ key: "project", header: "Project", sort: (row: SftSummary) => row.project_name ?? "", cell: (row: SftSummary) => <span className="text-muted">{row.project_name ?? "—"}</span> }] : []),
    { key: "gym", header: "Gym", sort: (row) => row.gym_name ?? row.gym_id, cell: (row) => row.gym_name ?? row.gym_id },
    { key: "state", header: "State", sort: (row) => row.state, cell: (row) => <StateBadge state={row.state} /> },
    { key: "turns", header: "Turns", align: "right", sort: (row) => row.counts.turns - row.counts.tool_calls, cell: (row) => <span className="tabular">{row.counts.user_turns + row.counts.assistant_turns}</span> },
    { key: "calls", header: "Tool calls", align: "right", sort: (row) => row.counts.tool_calls, cell: (row) => <span className="tabular">{row.counts.tool_calls}</span> },
    {
      key: "notes",
      header: "",
      cell: (row) => (
        <span className="flex gap-1">
          {row.counts.to_recheck > 0 && (
            <Tooltip content="Results that changed when the calls ran again and were not looked at yet.">
              <Badge tone="warning">{row.counts.to_recheck} to check</Badge>
            </Tooltip>
          )}
          {!row.safety ? (
            row.can_edit && (
              <Tooltip content="Nobody has said yet whether this conversation is safety-relevant. It cannot be handed in without that.">
                <Badge tone="outline">not tagged</Badge>
              </Tooltip>
            )
          ) : row.safety.safety_relevant ? (
            <Tooltip content={`Safety-relevant. Expected behaviour: ${(row.safety.expected_behavior ?? "").replace(/_/g, " ")}.${row.contrast_pair_id ? " Part of a contrast pair." : ""}`}>
              <Badge tone="violet">safety{row.contrast_pair_id ? " · paired" : ""}</Badge>
            </Tooltip>
          ) : row.contrast_pair_id ? (
            <Tooltip content="The harmless twin of a risky example.">
              <Badge tone="outline">twin</Badge>
            </Tooltip>
          ) : null}
          {row.authorship === "model_assisted" && (
            <Tooltip content="At least one turn began as a model's draft. Each such turn says so, and what the model wrote is kept.">
              <Badge tone="info">model-assisted</Badge>
            </Tooltip>
          )}
          {row.looked_behind && (
            <Tooltip content="The author looked at parts of the environment a model cannot see.">
              <Badge tone="warning">looked behind</Badge>
            </Tooltip>
          )}
        </span>
      ),
    },
    { key: "author", header: "Author", sort: (row) => row.author ?? "", cell: (row) => <span className="text-muted">{row.mine ? "You" : (row.author ?? "—")}</span> },
    { key: "time", header: "Time spent", align: "right", sort: (row) => row.active_seconds, cell: (row) => <span className="text-muted">{timeSpent(row.active_seconds)}</span> },
    { key: "updated", header: "Changed", sort: (row) => row.updated_at, cell: (row) => <span className="text-muted">{relativeTime(row.updated_at)}</span> },
  ];
  return <DataTable columns={columns} rows={rows} rowKey={(row) => row.id} onRowClick={(row) => router.push(`/sft/authoring/${row.id}`)} empty={empty} />;
}
