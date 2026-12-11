"use client";

import Link from "next/link";
import * as React from "react";

import { cost, duration, num, relativeTime, reward } from "@/lib/utils";

import { ScriptedBadge, StatusBadge, SuccessMark } from "./common";
import { Checkbox } from "./ui/primitives";
import { Table, Td, Th, Tr } from "./ui/table";

/** The run list used on the dashboard, the runs page, task pages and batch pages. */
export function RunTable({ runs, selected, onToggle, compact, showTask = true }: { runs: any[]; selected?: string[]; onToggle?: (id: string) => void; compact?: boolean; showTask?: boolean }) {
  return (
    <Table>
      <thead>
        <tr>
          {onToggle && <Th className="w-8" />}
          <Th>Status</Th>
          {showTask && <Th>Task</Th>}
          <Th>Model</Th>
          <Th>Result</Th>
          <Th className="text-right">Reward</Th>
          {!compact && <Th className="text-right">Steps</Th>}
          {!compact && <Th className="text-right">Tool calls</Th>}
          {!compact && <Th className="text-right">Tokens</Th>}
          {!compact && <Th className="text-right">Cost</Th>}
          <Th className="text-right">Duration</Th>
          <Th className="text-right">Started</Th>
        </tr>
      </thead>
      <tbody>
        {runs.map((run) => (
          <Tr key={run.id}>
            {onToggle && (
              <Td>
                <Checkbox checked={selected?.includes(run.id) ?? false} onChange={() => onToggle(run.id)} />
              </Td>
            )}
            <Td>
              <Link href={`/runs/${run.id}`} className="inline-flex" aria-label={`Open run ${run.id}`}>
                <StatusBadge status={run.status} />
              </Link>
            </Td>
            {showTask && (
              <Td className="max-w-72">
                <Link href={`/runs/${run.id}`} className="block truncate font-medium hover:underline">
                  {run.task_name ?? run.task_id}
                </Link>
                <span className="text-xs text-muted">
                  {run.gym_id}
                  {run.difficulty ? ` · ${run.difficulty}` : ""}
                </span>
              </Td>
            )}
            <Td>
              <span className="flex items-center gap-1.5">
                <span className="max-w-48 truncate">{run.model_display_name ?? run.model_label}</span>
                {run.is_scripted && <ScriptedBadge />}
              </span>
            </Td>
            <Td>
              <SuccessMark success={run.success} />
            </Td>
            <Td className="tabular text-right">{reward(run.terminal_reward)}</Td>
            {!compact && <Td className="tabular text-right">{num(run.steps)}</Td>}
            {!compact && <Td className="tabular text-right">{num(run.tool_calls)}</Td>}
            {!compact && <Td className="tabular text-right">{num((run.tokens_in ?? 0) + (run.tokens_out ?? 0))}</Td>}
            {!compact && <Td className="tabular text-right">{cost(run.estimated_cost)}</Td>}
            <Td className="tabular text-right">{duration(run.duration_ms)}</Td>
            <Td className="whitespace-nowrap text-right text-muted">{relativeTime(run.started_at ?? run.created_at)}</Td>
          </Tr>
        ))}
      </tbody>
    </Table>
  );
}
