"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, ChevronDown, Download } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { BarList, ChartCard, HeatCell, LinePlot, SERIES } from "@/components/charts";
import { DifficultyBadge, Empty, ErrorState, Loading, Notice, PageHeader, ScriptedBadge, Stat, StatusBadge } from "@/components/common";
import { ConfirmDialog, Dropdown, DropdownContent, DropdownItem, DropdownLabel, DropdownTrigger, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardHeader, Mono } from "@/components/ui/primitives";
import { DataTable, Table, Td, Th } from "@/components/ui/table";
import { api, apiUrl, errorMessage } from "@/lib/api";
import { useBatchStream, useCan } from "@/lib/hooks";
import { cn, cost, dateTime, duration, num, pct, reward } from "@/lib/utils";

function ConsistencyChart({ consistency }: { consistency: any }) {
  const data = (consistency?.pass_at_k ?? []).map((point: any, index: number) => ({ k: point.k, pass_at_k: point.value, pass_hat_k: consistency.pass_hat_k[index]?.value ?? null, tasks: point.tasks }));
  return (
    <ChartCard
      title="Consistency across repeats"
      description="pass@k: at least one of k runs succeeds. pass^k: all k runs succeed. Averaged over tasks with at least k finished runs."
      empty={data.length === 0}
      emptyText="Needs finished runs."
      legend={[
        { label: "pass@k (any of k)", color: SERIES[0] },
        { label: "pass^k (all of k)", color: SERIES[1] },
      ]}
      table={{ columns: ["k", "pass@k", "pass^k", "Tasks"], rows: data.map((point: any) => [point.k, pct(point.pass_at_k, 1), pct(point.pass_hat_k, 1), point.tasks]) }}
    >
      <LinePlot
        data={data}
        x="k"
        xFormat={(value) => `k=${value}`}
        yDomain={[0, 1]}
        yFormat={(value) => pct(value)}
        series={[
          { key: "pass_at_k", label: "pass@k", color: SERIES[0], format: (value) => pct(value, 1) },
          { key: "pass_hat_k", label: "pass^k", color: SERIES[1], format: (value) => pct(value, 1) },
        ]}
      />
    </ChartCard>
  );
}

export default function BatchPage() {
  const { id } = useParams<{ id: string }>();
  const can = useCan();
  const queryClient = useQueryClient();
  const [confirm, setConfirm] = React.useState(false);
  const query = useQuery({
    queryKey: ["batch", id],
    queryFn: () => api(`/batches/${id}/results`),
    refetchInterval: (state) => (["queued", "running"].includes(state.state.data?.batch?.status) ? 4000 : false),
  });
  const active = ["queued", "running"].includes(query.data?.batch?.status);
  useBatchStream(id, active, () => queryClient.invalidateQueries({ queryKey: ["batch", id] }));

  const cancel = useMutation({
    mutationFn: () => api(`/batches/${id}/cancel`, { method: "POST" }),
    onSuccess: () => {
      setConfirm(false);
      toast.success("Cancelling: queued runs are dropped, running ones stop after their current step.");
      queryClient.invalidateQueries({ queryKey: ["batch", id] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (query.error && !query.data) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!query.data) return <Loading />;
  const data = query.data;
  const batch = data.batch;
  const overall = data.overall;
  const models: any[] = data.by_model;
  const tasks: any[] = data.by_task;
  const cell = (taskId: string, modelId: string) => data.matrix.find((item: any) => item.task_id === taskId && item.model_id === modelId);

  return (
    <>
      <PageHeader
        breadcrumb={[{ label: "Rollouts & Benchmarks", href: "/batches" }, { label: batch.name || id }]}
        title={
          <span className="flex flex-wrap items-center gap-2">
            {batch.name || batch.config.benchmark || `Batch ${id.slice(-6)}`}
            <StatusBadge status={batch.status} />
            {batch.includes_scripted && <ScriptedBadge />}
          </span>
        }
        description={`${batch.config.benchmark ? `Benchmark ${batch.config.benchmark} · ` : ""}${batch.config.task_ids.length} tasks × ${batch.config.model_ids.length} models × ${batch.config.repeats} repeats · concurrency ${batch.config.concurrency} · seeds ${batch.config.seed_mode} · created ${dateTime(batch.created_at)}`}
        actions={
          <>
            <Button asChild size="sm">
              <Link href={`/runs?batch_id=${id}`}>All runs</Link>
            </Button>
            <Dropdown>
              <DropdownTrigger asChild>
                <Button size="sm">
                  <Download /> Export <ChevronDown />
                </Button>
              </DropdownTrigger>
              <DropdownContent>
                <DropdownLabel>Results</DropdownLabel>
                <DropdownItem asChild>
                  <a href={apiUrl(`/batches/${id}/export`, { format: "csv" })}>Runs (CSV)</a>
                </DropdownItem>
                <DropdownItem asChild>
                  <a href={apiUrl(`/batches/${id}/export`, { format: "json" })}>Runs and metrics (JSON)</a>
                </DropdownItem>
                <DropdownLabel>Training data (JSONL)</DropdownLabel>
                {["native", "openai", "anthropic"].map((format) => (
                  <DropdownItem key={format} asChild>
                    <a href={apiUrl(`/batches/${id}/export`, { format: "jsonl", training_format: format })}>{format} message format</a>
                  </DropdownItem>
                ))}
              </DropdownContent>
            </Dropdown>
            {active && can.write && (
              <Button size="sm" variant="danger" onClick={() => setConfirm(true)}>
                <Ban /> Cancel batch
              </Button>
            )}
          </>
        }
      />

      {batch.error && <Notice tone="warning" className="mb-3">{batch.error}</Notice>}
      {batch.config.unvalidated_task_ids?.length > 0 && <Notice tone="warning" className="mb-3">{batch.config.unvalidated_task_ids.length} task(s) in this batch were not validated when it was created; their results may not be meaningful.</Notice>}
      {batch.includes_scripted && <Notice className="mb-3">This batch includes the scripted testing provider. Those runs replay the oracle solution and are not model results.</Notice>}

      <div className="mb-2 flex items-center gap-3">
        <div className="h-2 flex-1 rounded-full bg-surface-2">
          <div className={cn("h-2 rounded-full", batch.status === "cancelled" ? "bg-subtle" : "bg-accent")} style={{ width: `${Math.round(batch.progress * 100)}%` }} />
        </div>
        <span className="tabular text-xs text-muted">
          {batch.completed_runs} of {batch.total_runs} runs finished{data.partial ? " — partial results" : ""}
        </span>
      </div>

      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        <Stat label="Success rate" value={pct(overall.success_rate, 1)} hint={`${num(overall.succeeded)} of ${num(overall.counted)} counted`} />
        <Stat label="Mean reward" value={reward(overall.mean_reward)} hint={`median ${reward(overall.median_reward)}`} />
        <Stat label="Errors" value={pct(overall.error_rate, 1)} hint={`${num(overall.errors)} runs`} />
        <Stat label="Timeouts" value={pct(overall.timeout_rate, 1)} hint={`${num(overall.timeouts)} runs`} />
        <Stat label="Mean steps" value={num(overall.mean_steps, 1)} hint={`${num(overall.mean_tool_calls, 1)} tool calls`} />
        <Stat label="Mean tokens" value={num(overall.mean_tokens)} hint={`${num(overall.mean_tokens_in)} in · ${num(overall.mean_tokens_out)} out`} />
        <Stat label="Cost" value={cost(overall.total_cost)} hint={`${cost(overall.mean_cost)} per run`} />
        <Stat label="Mean duration" value={duration(overall.mean_duration_ms)} hint={`median ${duration(overall.median_duration_ms)}`} />
      </div>

      {overall.counted === 0 ? (
        <Card>
          <Empty title={active ? "No run has finished yet" : "No counted runs"} description={active ? "Results appear here as runs finish." : "Cancelled runs are not counted, so there is nothing to report."} />
        </Card>
      ) : (
        <Tabs defaultValue="matrix">
          <TabsList>
            <TabsTrigger value="matrix">Task × model</TabsTrigger>
            <TabsTrigger value="models">Models</TabsTrigger>
            <TabsTrigger value="tasks">Tasks</TabsTrigger>
            <TabsTrigger value="failures">Failure breakdown</TabsTrigger>
          </TabsList>

          <TabsContent value="matrix">
            <div className="grid gap-4 xl:grid-cols-3">
              <Card className="xl:col-span-2">
                <CardHeader title="Success per task and model" description="Each square is one repeat, in order: filled = passed. Click a square to open that run." />
                <Table>
                  <thead>
                    <tr>
                      <Th>Task</Th>
                      {models.map((model) => (
                        <Th key={model.model_id} className="text-center">
                          {model.model_display_name}
                        </Th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.map((task) => (
                      <tr key={task.task_id}>
                        <Td className="max-w-72">
                          <Link href={`/tasks/${task.task_id}`} className="block truncate hover:underline">
                            {task.task_name}
                          </Link>
                        </Td>
                        {models.map((model) => {
                          const item = cell(task.task_id, model.model_id);
                          return (
                            <Td key={model.model_id} className="text-center">
                              {!item ? (
                                <span className="text-subtle">—</span>
                              ) : (
                                <span className="inline-flex flex-col items-center gap-1">
                                  <HeatCell value={item.success_rate} title={`${item.succeeded}/${item.counted} passed · mean reward ${reward(item.mean_reward)}`} />
                                  <span className="flex gap-0.5">
                                    {item.run_ids.map((runId: string, index: number) => (
                                      <Link
                                        key={runId}
                                        href={`/runs/${runId}`}
                                        aria-label={`Repeat ${index + 1}: ${item.outcomes[index] === true ? "passed" : item.outcomes[index] === false ? "failed" : "not finished"}`}
                                        title={`Repeat ${index + 1}: ${item.outcomes[index] === true ? "passed" : item.outcomes[index] === false ? "failed" : "not finished"}`}
                                        className={cn("size-2.5 rounded-sm border", item.outcomes[index] === true ? "border-[var(--status-good)] bg-[var(--status-good)]" : item.outcomes[index] === false ? "border-[var(--status-critical)]" : "border-border bg-surface-2")}
                                      />
                                    ))}
                                  </span>
                                </span>
                              )}
                            </Td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </Table>
              </Card>
              <ConsistencyChart consistency={data.consistency} />
            </div>
          </TabsContent>

          <TabsContent value="models">
            <div className="grid gap-4 xl:grid-cols-3">
              <Card className="xl:col-span-2">
                <DataTable
                  rows={models}
                  rowKey={(row) => row.model_id}
                  initialSort={{ key: "success", direction: "desc" }}
                  columns={[
                    { key: "model", header: "Model", cell: (row) => (<span className="flex items-center gap-1.5 font-medium">{row.model_display_name}{row.is_scripted && <ScriptedBadge />}</span>), sort: (row) => row.model_display_name },
                    { key: "runs", header: "Runs", align: "right", cell: (row) => num(row.counted), sort: (row) => row.counted },
                    { key: "success", header: "Success", align: "right", cell: (row) => pct(row.success_rate, 1), sort: (row) => row.success_rate },
                    { key: "reward", header: "Mean reward", align: "right", cell: (row) => reward(row.mean_reward), sort: (row) => row.mean_reward },
                    { key: "passk", header: `pass^${row0k(models)}`, align: "right", cell: (row) => pct(lastValue(row.consistency?.pass_hat_k), 1), sort: (row) => lastValue(row.consistency?.pass_hat_k) },
                    { key: "steps", header: "Steps", align: "right", cell: (row) => num(row.mean_steps, 1), sort: (row) => row.mean_steps },
                    { key: "tokens", header: "Tokens", align: "right", cell: (row) => num(row.mean_tokens), sort: (row) => row.mean_tokens },
                    { key: "cost", header: "Cost / run", align: "right", cell: (row) => cost(row.mean_cost), sort: (row) => row.mean_cost },
                    { key: "duration", header: "Duration", align: "right", cell: (row) => duration(row.mean_duration_ms), sort: (row) => row.mean_duration_ms },
                    { key: "errors", header: "Errors", align: "right", cell: (row) => pct(row.error_rate, 1), sort: (row) => row.error_rate },
                  ]}
                />
              </Card>
              <ChartCard title="Success rate by model" table={{ columns: ["Model", "Success rate", "Runs"], rows: models.map((row) => [row.model_display_name, pct(row.success_rate, 1), num(row.counted)]) }}>
                <BarList max={1} items={models.map((row) => ({ key: row.model_id, label: row.model_display_name, value: row.success_rate, hint: `${num(row.counted)} runs`, badge: row.is_scripted ? <ScriptedBadge /> : undefined }))} />
              </ChartCard>
            </div>
          </TabsContent>

          <TabsContent value="tasks">
            <Card>
              <DataTable
                rows={tasks}
                rowKey={(row) => row.task_id}
                initialSort={{ key: "success", direction: "asc" }}
                columns={[
                  { key: "task", header: "Task", cell: (row) => (<Link href={`/tasks/${row.task_id}`} className="font-medium hover:underline">{row.task_name}</Link>), sort: (row) => row.task_name },
                  { key: "difficulty", header: "Difficulty", cell: (row) => <DifficultyBadge difficulty={data.matrix.find((item: any) => item.task_id === row.task_id)?.difficulty} /> },
                  { key: "runs", header: "Runs", align: "right", cell: (row) => num(row.counted), sort: (row) => row.counted },
                  { key: "success", header: "Success", align: "right", cell: (row) => pct(row.success_rate, 1), sort: (row) => row.success_rate },
                  { key: "reward", header: "Mean reward", align: "right", cell: (row) => reward(row.mean_reward), sort: (row) => row.mean_reward },
                  { key: "steps", header: "Steps", align: "right", cell: (row) => num(row.mean_steps, 1), sort: (row) => row.mean_steps },
                  { key: "duration", header: "Duration", align: "right", cell: (row) => duration(row.mean_duration_ms), sort: (row) => row.mean_duration_ms },
                  { key: "errors", header: "Errors", align: "right", cell: (row) => num(row.errors), sort: (row) => row.errors },
                ]}
              />
            </Card>
          </TabsContent>

          <TabsContent value="failures">
            <Card>
              <CardHeader title="Which requirements are failed most" description="Per verifier: in how many evaluated runs it did not pass. Verifiers that always pass are listed last." />
              {data.verifier_failures.length === 0 ? (
                <Empty className="py-6" title="No verifier results" />
              ) : (
                <DataTable
                  rows={data.verifier_failures}
                  rowKey={(row: any) => `${row.task_id}:${row.verifier_id}`}
                  columns={[
                    { key: "verifier", header: "Verifier", cell: (row: any) => (<><Mono className="font-medium">{row.verifier_id}</Mono> <Badge tone="outline">{row.type}</Badge>{row.required && <Badge tone="neutral">required</Badge>}<p className="text-xs text-muted">{row.description}</p></>) },
                    { key: "task", header: "Task", cell: (row: any) => (<Link href={`/tasks/${row.task_id}`} className="hover:underline">{row.task_name}</Link>), sort: (row: any) => row.task_name },
                    { key: "rate", header: "Failure rate", align: "right", cell: (row: any) => <HeatCell value={row.failure_rate} />, sort: (row: any) => row.failure_rate },
                    { key: "failed", header: "Failed / evaluated", align: "right", cell: (row: any) => `${row.failed} / ${row.evaluated}`, sort: (row: any) => row.failed },
                    { key: "errors", header: "Verifier errors", align: "right", cell: (row: any) => num(row.errors), sort: (row: any) => row.errors },
                  ]}
                />
              )}
            </Card>
          </TabsContent>
        </Tabs>
      )}
      <p className="mt-4 text-xs text-subtle">{data.definitions}</p>

      <ConfirmDialog open={confirm} onOpenChange={setConfirm} title="Cancel this batch?" description="Runs that have not started are cancelled and are not counted. Runs that already finished keep their results." confirmLabel="Cancel batch" danger loading={cancel.isPending} onConfirm={() => cancel.mutate()} />
    </>
  );
}

function lastValue(points: Array<{ value: number | null }> | undefined): number | null {
  return points?.length ? points[points.length - 1].value : null;
}

function row0k(models: any[]): string {
  return String(models[0]?.consistency?.max_k ?? "k");
}
