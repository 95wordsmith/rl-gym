"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Play } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { Empty, ErrorState, InlineError, Loading, Notice, PageHeader, QueryState, ScriptedBadge, StatusBadge } from "@/components/common";
import { Dialog } from "@/components/ui/overlay";
import { Badge, Button, Card, CardHeader, Checkbox, Field, Input, Select } from "@/components/ui/primitives";
import { Pagination, Table, Td, Th, Tr } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { cn, num, pct, relativeTime } from "@/lib/utils";

function NewBatch({ initialBenchmark, onClose }: { initialBenchmark?: string; onClose: () => void }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [source, setSource] = React.useState<"benchmark" | "tasks">(initialBenchmark ? "benchmark" : "benchmark");
  const [benchmark, setBenchmark] = React.useState(initialBenchmark ?? "");
  const [taskIds, setTaskIds] = React.useState<string[]>([]);
  const [modelIds, setModelIds] = React.useState<string[]>([]);
  const [name, setName] = React.useState("");
  const [repeats, setRepeats] = React.useState(3);
  const [concurrency, setConcurrency] = React.useState("");
  const [seedMode, setSeedMode] = React.useState("increment");
  const [allowUnvalidated, setAllowUnvalidated] = React.useState(false);
  const [taskFilter, setTaskFilter] = React.useState("");

  const benchmarks = useQuery({ queryKey: ["benchmarks"], queryFn: () => api("/benchmarks") });
  const tasks = useQuery({ queryKey: ["tasks", "all"], queryFn: () => api("/tasks", { params: { page_size: 200, sort: "name" } }), enabled: source === "tasks" });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });
  const status = useQuery({ queryKey: ["system-status"], queryFn: () => api("/system/status") });

  const selectedBenchmark = (benchmarks.data?.items ?? []).find((item: any) => item.name === benchmark);
  const taskCount = source === "benchmark" ? (selectedBenchmark?.tasks ?? 0) : taskIds.length;
  const total = taskCount * modelIds.length * repeats;
  const scriptedChosen = (models.data?.items ?? []).some((model: any) => model.is_scripted && modelIds.includes(model.id));
  const visibleTasks = (tasks.data?.items ?? []).filter((task: any) => `${task.name} ${task.gym_id} ${task.difficulty}`.toLowerCase().includes(taskFilter.toLowerCase()));
  const toggle = (list: string[], set: (value: string[]) => void, id: string) => set(list.includes(id) ? list.filter((item) => item !== id) : [...list, id]);

  const create = useMutation({
    mutationFn: () =>
      api("/batches", {
        body: {
          name,
          benchmark: source === "benchmark" ? benchmark : undefined,
          task_ids: source === "tasks" ? taskIds : undefined,
          model_ids: modelIds,
          repeats,
          concurrency: concurrency.trim() === "" ? undefined : Number(concurrency),
          seed_mode: seedMode,
          allow_unvalidated: source === "tasks" ? allowUnvalidated : undefined,
        },
      }),
    onSuccess: (batch) => {
      queryClient.invalidateQueries({ queryKey: ["batches"] });
      router.push(`/batches/${batch.id}`);
    },
  });

  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title="New rollout"
      description="Runs every selected task with every selected model, several times each, and reports success rate and consistency."
      size="lg"
      footer={
        <>
          <span className="tabular mr-auto text-xs text-muted">
            {num(taskCount)} task{taskCount === 1 ? "" : "s"} × {modelIds.length} model{modelIds.length === 1 ? "" : "s"} × {repeats} repeat{repeats === 1 ? "" : "s"} = <span className="font-semibold text-foreground">{num(total)} runs</span>
          </span>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" disabled={total === 0} loading={create.isPending} onClick={() => create.mutate()}>
            <Play /> Start {num(total)} runs
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {status.data && !status.data.queue.workers_alive && <Notice tone="warning">No worker is online. The batch will be queued and start when a worker comes up.</Notice>}
        <Field label="Name" hint="Optional; shown in the batch list.">
          <Input value={name} onChange={(event) => setName(event.target.value)} placeholder="qwen3 vs llama3.2 on helpdesk-v1" />
        </Field>

        <div>
          <div className="mb-2 flex gap-2">
            {(["benchmark", "tasks"] as const).map((value) => (
              <button key={value} type="button" onClick={() => setSource(value)} className={cn("rounded-md border px-2.5 py-1.5 text-[13px]", source === value ? "border-accent bg-accent-soft font-medium" : "border-border hover:bg-surface-2")}>
                {value === "benchmark" ? "A benchmark" : "Selected tasks"}
              </button>
            ))}
          </div>
          {source === "benchmark" ? (
            <Field label="Benchmark" hint="A named set of tasks. Benchmarks only run when every task in them is validated.">
              <Select value={benchmark} onChange={(event) => setBenchmark(event.target.value)}>
                <option value="">Choose a benchmark…</option>
                {(benchmarks.data?.items ?? []).map((item: any) => (
                  <option key={item.name} value={item.name}>
                    {item.name} — {item.tasks} tasks ({item.validated} validated) · {item.gyms.join(", ")}
                  </option>
                ))}
              </Select>
              {selectedBenchmark && selectedBenchmark.validated < selectedBenchmark.tasks && (
                <p className="text-xs text-danger">{selectedBenchmark.tasks - selectedBenchmark.validated} task(s) of this benchmark are not validated; it cannot run until they are.</p>
              )}
            </Field>
          ) : (
            <div>
              <div className="mb-1.5 flex items-center gap-2">
                <Input aria-label="Filter tasks" placeholder="Filter tasks…" value={taskFilter} onChange={(event) => setTaskFilter(event.target.value)} />
                <Button size="sm" onClick={() => setTaskIds(Array.from(new Set([...taskIds, ...visibleTasks.filter((task: any) => allowUnvalidated || task.validation_status === "validated").map((task: any) => task.id)])))}>
                  Select shown
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setTaskIds([])}>
                  Clear
                </Button>
              </div>
              <div className="scroll-thin max-h-56 overflow-y-auto rounded-md border border-border">
                {!tasks.data ? (
                  <Loading className="py-6" />
                ) : (
                  visibleTasks.map((task: any) => {
                    const validated = task.validation_status === "validated";
                    return (
                      <label key={task.id} className={cn("flex cursor-pointer items-center gap-2 border-b border-border px-2.5 py-1.5 last:border-b-0 hover:bg-surface", !validated && !allowUnvalidated && "cursor-not-allowed opacity-50")}>
                        <input type="checkbox" className="accent-[var(--accent)]" disabled={!validated && !allowUnvalidated} checked={taskIds.includes(task.id)} onChange={() => toggle(taskIds, setTaskIds, task.id)} />
                        <span className="min-w-0 flex-1 truncate">{task.name}</span>
                        <span className="text-xs text-muted">
                          {task.gym_id} · {task.difficulty}
                        </span>
                        {!validated && <Badge tone="warning">not validated</Badge>}
                      </label>
                    );
                  })
                )}
              </div>
              <div className="mt-1.5">
                <Checkbox checked={allowUnvalidated} onChange={setAllowUnvalidated} label="Allow tasks that have not passed validation (their results may be meaningless)" />
              </div>
            </div>
          )}
        </div>

        <div>
          <p className="mb-1 text-xs font-medium text-muted">Models</p>
          <div className="scroll-thin max-h-44 overflow-y-auto rounded-md border border-border">
            {(models.data?.items ?? []).filter((model: any) => model.enabled).map((model: any) => (
              <label key={model.id} className="flex cursor-pointer items-center gap-2 border-b border-border px-2.5 py-1.5 last:border-b-0 hover:bg-surface">
                <input type="checkbox" className="accent-[var(--accent)]" checked={modelIds.includes(model.id)} onChange={() => toggle(modelIds, setModelIds, model.id)} />
                <span className="min-w-0 flex-1 truncate">{model.display_name}</span>
                {model.is_scripted && <ScriptedBadge />}
                <span className="text-xs text-muted">{model.provider}</span>
              </label>
            ))}
          </div>
          {scriptedChosen && <p className="mt-1 text-xs text-violet">The scripted provider replays each task&apos;s oracle solution. Its runs are labelled and excluded from statistics by default.</p>}
        </div>

        <div className="grid gap-3 md:grid-cols-3">
          <Field label="Repeats per task and model" hint="pass@k and pass^k need k repeats (max 50).">
            <Input type="number" min={1} max={50} value={repeats} onChange={(event) => setRepeats(Math.max(1, Math.min(50, Number(event.target.value) || 1)))} />
          </Field>
          <Field label="Concurrency" hint={`Empty = default. Limit ${status.data?.limits?.max_batch_concurrency ?? "…"}.`}>
            <Input type="number" min={1} value={concurrency} onChange={(event) => setConcurrency(event.target.value)} />
          </Field>
          <Field label="Seeds" hint="Per repeat: task seed + repeat number, or the same seed every time.">
            <Select value={seedMode} onChange={(event) => setSeedMode(event.target.value)}>
              <option value="increment">Different seed per repeat</option>
              <option value="fixed">Same seed for every repeat</option>
            </Select>
          </Field>
        </div>
        <InlineError error={create.error} />
      </div>
    </Dialog>
  );
}

export default function BatchesPage() {
  const can = useCan();
  const [page, setPage] = React.useState(1);
  const [create, setCreate] = React.useState<null | { benchmark?: string }>(null);
  const benchmarks = useQuery({ queryKey: ["benchmarks"], queryFn: () => api("/benchmarks") });
  const batches = useQuery({
    queryKey: ["batches", page],
    queryFn: () => api("/batches", { params: { page, page_size: 30 } }),
    refetchInterval: (query) => ((query.state.data?.items ?? []).some((batch: any) => ["queued", "running"].includes(batch.status)) ? 3000 : 20_000),
  });

  return (
    <>
      <PageHeader
        title="Rollouts & Benchmarks"
        description="Run tasks × models × repeats as one batch and measure success rate, reward and consistency (pass@k, pass^k)."
        actions={
          can.write && (
            <Button variant="primary" size="sm" onClick={() => setCreate({})}>
              <FlaskConical /> New rollout
            </Button>
          )
        }
      />
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader title="Benchmarks" description="Named sets of validated tasks. Every built-in gym ships one." />
          <QueryState query={benchmarks}>
            {(data) =>
              data.items.length === 0 ? (
                <Empty className="py-6" title="No benchmarks" description="Give tasks a benchmark name in the task form to group them." />
              ) : (
                <Table>
                  <thead>
                    <tr>
                      <Th>Benchmark</Th>
                      <Th>Gyms</Th>
                      <Th className="text-right">Tasks</Th>
                      <Th>Difficulty mix</Th>
                      <Th>Validation</Th>
                      <Th />
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((benchmark: any) => (
                      <Tr key={benchmark.name}>
                        <Td>
                          <Link href={`/tasks?benchmark=${encodeURIComponent(benchmark.name)}`} className="font-medium hover:underline">
                            {benchmark.name}
                          </Link>
                        </Td>
                        <Td className="text-muted">{benchmark.gyms.join(", ")}</Td>
                        <Td className="tabular text-right">{benchmark.tasks}</Td>
                        <Td className="text-xs text-muted">
                          {["easy", "medium", "hard"].filter((level) => benchmark.difficulties[level]).map((level) => `${benchmark.difficulties[level]} ${level}`).join(" · ")}
                        </Td>
                        <Td>{benchmark.validated === benchmark.tasks ? <Badge tone="success">all validated</Badge> : <Badge tone="warning">{benchmark.tasks - benchmark.validated} not validated</Badge>}</Td>
                        <Td className="text-right">
                          {can.write && (
                            <Button size="sm" variant="ghost" disabled={benchmark.validated !== benchmark.tasks} onClick={() => setCreate({ benchmark: benchmark.name })}>
                              <Play /> Run
                            </Button>
                          )}
                        </Td>
                      </Tr>
                    ))}
                  </tbody>
                </Table>
              )
            }
          </QueryState>
        </Card>

        <Card>
          <CardHeader title="Batches" />
          {batches.error && !batches.data ? (
            <ErrorState error={batches.error} onRetry={() => batches.refetch()} />
          ) : !batches.data ? (
            <Loading />
          ) : batches.data.items.length === 0 ? (
            <Empty title="No batches yet" description="A rollout runs a set of tasks with one or more models, several times each." action={can.write && <Button size="sm" variant="primary" onClick={() => setCreate({})}>New rollout</Button>} />
          ) : (
            <>
              <Table>
                <thead>
                  <tr>
                    <Th>Batch</Th>
                    <Th>Status</Th>
                    <Th>Progress</Th>
                    <Th>Tasks × models × repeats</Th>
                    <Th>Outcomes</Th>
                    <Th className="text-right">Created</Th>
                  </tr>
                </thead>
                <tbody>
                  {batches.data.items.map((batch: any) => {
                    const succeeded = batch.status_counts?.succeeded ?? 0;
                    const finished = batch.completed_runs - (batch.status_counts?.cancelled ?? 0);
                    return (
                      <Tr key={batch.id}>
                        <Td>
                          <Link href={`/batches/${batch.id}`} className="font-medium hover:underline">
                            {batch.name || batch.config.benchmark || `Batch ${batch.id.slice(-6)}`}
                          </Link>
                          {batch.includes_scripted && <span className="ml-1.5"><ScriptedBadge /></span>}
                        </Td>
                        <Td>
                          <StatusBadge status={batch.status} />
                        </Td>
                        <Td>
                          <div className="flex items-center gap-2">
                            <div className="h-1.5 w-28 rounded-full bg-surface-2">
                              <div className="h-1.5 rounded-full bg-accent" style={{ width: `${Math.round(batch.progress * 100)}%` }} />
                            </div>
                            <span className="tabular text-xs text-muted">
                              {batch.completed_runs}/{batch.total_runs}
                            </span>
                          </div>
                        </Td>
                        <Td className="tabular text-muted">
                          {batch.config.task_ids.length} × {batch.config.model_ids.length} × {batch.config.repeats}
                        </Td>
                        <Td className="tabular text-xs text-muted">{finished > 0 ? `${pct(succeeded / finished)} passed (${succeeded}/${finished})` : "—"}</Td>
                        <Td className="whitespace-nowrap text-right text-muted">{relativeTime(batch.created_at)}</Td>
                      </Tr>
                    );
                  })}
                </tbody>
              </Table>
              <Pagination page={batches.data.page} pageSize={batches.data.page_size} total={batches.data.total} onPage={setPage} />
            </>
          )}
        </Card>
      </div>
      {create && <NewBatch initialBenchmark={create.benchmark} onClose={() => setCreate(null)} />}
    </>
  );
}
