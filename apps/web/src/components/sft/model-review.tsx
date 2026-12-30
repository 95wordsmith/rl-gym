"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot } from "lucide-react";
import * as React from "react";

import { api } from "@/lib/api";
import type { SftTrajectory } from "@/lib/sft";
import { dateTime } from "@/lib/utils";

import { InlineError } from "../common";
import { Badge, Button, Select } from "../ui/primitives";

export type ModelOpinion = {
  id: string;
  status: "queued" | "running" | "completed" | "failed";
  model: { id: string | null; name: string; label: string };
  requested_by: string | null;
  recommendation: "approve" | "return" | "reject" | null;
  summary: string;
  scores: { criterion: string; score: number; max_score: number; reason: string }[];
  findings: { turn: number | null; severity: "high" | "medium" | "low"; text: string }[];
  error: { kind: string; message: string } | null;
  stale: boolean;
  created_at: string;
  finished_at: string | null;
};
type Listing = { items: ModelOpinion[]; can_ask: boolean; blocked: { code: string; message: string } | null; notice: string };

const RECOMMENDED: Record<string, { label: string; tone: "success" | "warning" | "danger" }> = {
  approve: { label: "would approve", tone: "success" },
  return: { label: "would return", tone: "warning" },
  reject: { label: "would reject", tone: "danger" },
};
const SEVERITY: Record<string, "danger" | "warning" | "neutral"> = { high: "danger", medium: "warning", low: "neutral" };
const PENDING = ["queued", "running"];

function Opinion({ opinion, criteria }: { opinion: ModelOpinion; criteria: Record<string, string> }) {
  const known = opinion.recommendation ? RECOMMENDED[opinion.recommendation] : null;
  return (
    <li className="rounded-md border border-border px-3 py-2 text-xs" data-testid="sft-model-opinion" data-status={opinion.status}>
      <p className="flex flex-wrap items-center gap-1.5">
        <Bot className="size-3.5 text-muted" />
        <span className="font-medium">{opinion.model.name}</span>
        {known && <Badge tone={known.tone}>{known.label}</Badge>}
        {PENDING.includes(opinion.status) && <Badge tone="outline">{opinion.status === "queued" ? "waiting for a worker" : "reading…"}</Badge>}
        {opinion.status === "failed" && <Badge tone="danger">failed</Badge>}
        {opinion.stale && <Badge tone="orange">the conversation changed since</Badge>}
        <span className="ml-auto text-subtle">
          {opinion.requested_by ? `asked by ${opinion.requested_by} · ` : ""}
          {dateTime(opinion.finished_at ?? opinion.created_at)}
        </span>
      </p>
      {opinion.error && <p className="mt-1 text-danger">{opinion.error.message}</p>}
      {opinion.summary && <p className="mt-1 whitespace-pre-wrap">{opinion.summary}</p>}
      {opinion.scores.length > 0 && (
        <ul className="mt-1.5 space-y-0.5">
          {opinion.scores.map((score) => (
            <li key={score.criterion}>
              <span className="tabular font-medium">
                {criteria[score.criterion] ?? score.criterion}: {score.score} of {score.max_score}
              </span>
              {score.reason && <span className="text-muted"> — {score.reason}</span>}
            </li>
          ))}
        </ul>
      )}
      {opinion.findings.length > 0 && (
        <ul className="mt-1.5 space-y-1">
          {opinion.findings.map((finding, index) => (
            <li key={index} className="flex items-start gap-1.5">
              <Badge tone={SEVERITY[finding.severity] ?? "neutral"}>{finding.severity}</Badge>
              <span>
                {finding.turn != null && <span className="text-muted">Turn {finding.turn}: </span>}
                {finding.text}
              </span>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

/** A model's opinion of a handed-in trajectory. It decides nothing: a person approves, returns or rejects. */
export function ModelReview({ trajectory }: { trajectory: SftTrajectory }) {
  const client = useQueryClient();
  const key = ["sft-model-reviews", trajectory.id];
  const listing = useQuery<Listing>({
    queryKey: key,
    queryFn: () => api(`/sft/trajectories/${trajectory.id}/model-reviews`),
    refetchInterval: (query) => (query.state.data?.items.some((item) => PENDING.includes(item.status)) ? 1500 : false),
  });
  const canAsk = !!listing.data?.can_ask;
  const models = useQuery<{ items: { id: string; name: string; label: string }[] }>({ queryKey: ["sft-review-models"], queryFn: () => api("/sft/review/models"), enabled: canAsk });
  const [chosen, setChosen] = React.useState("");
  const modelId = chosen || models.data?.items[0]?.id || "";
  const ask = useMutation({
    mutationFn: () => api(`/sft/trajectories/${trajectory.id}/model-reviews`, { body: { model_id: modelId } }),
    onSuccess: () => client.invalidateQueries({ queryKey: key }),
  });
  const criteria = Object.fromEntries((trajectory.review.rubric ?? []).map((item: { id: string; label: string }) => [item.id, item.label]));
  const items = listing.data?.items ?? [];
  if (!canAsk && items.length === 0) return null;

  return (
    <section className="flex flex-col gap-2" data-testid="sft-model-review">
      <h3 className="text-[13px] font-semibold">Opinion of a model</h3>
      {canAsk && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <Select aria-label="Model to ask" value={modelId} onChange={(event) => setChosen(event.target.value)} className="max-w-64" disabled={!models.data?.items.length}>
              {models.data?.items.length ? (
                models.data.items.map((model) => (
                  <option key={model.id} value={model.id}>
                    {model.name}
                  </option>
                ))
              ) : (
                <option value="">No model can be asked</option>
              )}
            </Select>
            <Button size="sm" loading={ask.isPending} disabled={!modelId} onClick={() => ask.mutate()}>
              Ask this model
            </Button>
          </div>
          <p className="text-[11px] text-subtle">
            The conversation, the project&apos;s guidelines and its rubric are sent to the model&apos;s provider. What comes back is an opinion: it decides nothing and is not part of
            an export. A person approves, returns or rejects.
          </p>
        </>
      )}
      {ask.error != null && <InlineError error={ask.error} />}
      {items.length > 0 && (
        <ul className="flex flex-col gap-2">
          {items.map((item) => (
            <Opinion key={item.id} opinion={item} criteria={criteria} />
          ))}
        </ul>
      )}
    </section>
  );
}
