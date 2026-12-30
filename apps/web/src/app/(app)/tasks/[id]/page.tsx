"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardCheck, Copy, Download, MessagesSquare, Pencil, Play, ShieldCheck, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { CodeBlock, DifficultyBadge, Empty, ErrorState, JsonPanel, KeyValue, Loading, Notice, PageHeader, ScriptedBadge, ValidationBadge } from "@/components/common";
import { RunTable } from "@/components/run-table";
import { TaskReviews } from "@/components/task-reviews";
import { ConfirmDialog, Dialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Field, Input, Mono, Select } from "@/components/ui/primitives";
import { ValidationReport } from "@/components/validation-report";
import { api, apiUrl, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { dateTime, duration, num, shortHash } from "@/lib/utils";

const TABS = ["overview", "evaluation", "validation", "reviews", "runs", "json"];

export default function TaskPage() {
  const { id } = useParams<{ id: string }>();
  const search = useSearchParams();
  const router = useRouter();
  const queryClient = useQueryClient();
  const can = useCan();
  const [runOpen, setRunOpen] = React.useState(false);
  const [deleteOpen, setDeleteOpen] = React.useState(false);
  const [modelId, setModelId] = React.useState("");
  const [seed, setSeed] = React.useState("");
  const [tab, setTab] = React.useState(() => (TABS.includes(search.get("tab") ?? "") ? search.get("tab")! : "overview"));
  const [reviewing, setReviewing] = React.useState(false);

  const query = useQuery({ queryKey: ["task", id], queryFn: () => api(`/tasks/${id}`), refetchInterval: (state) => (state.state.data?.validation_pending ? 2000 : false) });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models"), enabled: runOpen });
  const runs = useQuery({ queryKey: ["runs", { task_id: id }], queryFn: () => api("/runs", { params: { task_id: id, page_size: 20 } }) });
  const task = query.data;

  const openRun = () => {
    if (!modelId) setModelId(task?.default_model_id ?? "");
    setRunOpen(true);
  };

  const validate = useMutation({
    mutationFn: () => api(`/tasks/${id}/validate`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Validation queued");
      queryClient.invalidateQueries({ queryKey: ["task", id] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const duplicate = useMutation({
    mutationFn: () => api(`/tasks/${id}/duplicate`, { method: "POST", body: {} }),
    onSuccess: (copy) => {
      toast.success("Duplicated. The copy is not validated and is not part of the benchmark.");
      router.push(`/tasks/${copy.id}/edit`);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const remove = useMutation({
    mutationFn: () => api(`/tasks/${id}`, { method: "DELETE" }),
    onSuccess: (result) => {
      toast.success(result.archived ? "Archived: the task has runs, which keep their frozen copy." : "Task deleted");
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      router.push("/tasks");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const start = useMutation({
    mutationFn: () => api("/runs", { body: { task_id: id, model_id: modelId, seed: seed.trim() === "" ? undefined : Number(seed) } }),
    onSuccess: (run) => router.push(`/runs/${run.id}`),
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (query.error && !task) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!task) return <Loading />;
  const definition = task.definition;
  const builtin = task.source === "builtin";

  return (
    <>
      <PageHeader
        breadcrumb={[{ label: "Tasks", href: "/tasks" }, { label: task.name }]}
        title={
          <span className="flex flex-wrap items-center gap-2">
            {task.name}
            <ValidationBadge status={task.validation_status} pending={task.validation_pending} stale={task.validation_stale} />
            <DifficultyBadge difficulty={task.difficulty} />
            {builtin && <Badge tone="outline">built-in</Badge>}
            {task.archived && <Badge tone="neutral">archived</Badge>}
          </span>
        }
        description={task.description}
        actions={
          <>
            <Button asChild size="sm">
              <a href={apiUrl(`/tasks/${id}/export`)}>
                <Download /> Export JSON
              </a>
            </Button>
            {task.validation_report?.golden_run && (
              <Button asChild size="sm" title="The task together with every golden-solution call, the output each tool returned, and the validation verdict">
                <a href={apiUrl(`/tasks/${id}/export?proof=true`)}>
                  <Download /> Export with proof
                </a>
              </Button>
            )}
            {can.write && (
              <>
                <Button size="sm" onClick={() => duplicate.mutate()} loading={duplicate.isPending}>
                  <Copy /> Duplicate
                </Button>
                <Button asChild size="sm" title="Play with this prompt and environment in a chat session. Nothing is scored.">
                  <Link href={`/chat?task=${id}`}>
                    <MessagesSquare /> Try in chat
                  </Link>
                </Button>
                {!builtin && (
                  <Button asChild size="sm">
                    <Link href={`/tasks/${id}/edit`}>
                      <Pencil /> Edit
                    </Link>
                  </Button>
                )}
                <Button size="sm" onClick={() => validate.mutate()} loading={validate.isPending || task.validation_pending}>
                  <ShieldCheck /> Validate
                </Button>
                <Button
                  size="sm"
                  title="Let the platform, and a model if you like, judge how good this task is."
                  onClick={() => {
                    setTab("reviews");
                    setReviewing(true);
                  }}
                >
                  <ClipboardCheck /> Review
                </Button>
                {!builtin && (
                  <Button size="sm" variant="danger" onClick={() => setDeleteOpen(true)}>
                    <Trash2 /> Delete
                  </Button>
                )}
                <Button size="sm" variant="primary" onClick={openRun}>
                  <Play /> Run
                </Button>
              </>
            )}
          </>
        }
      />

      {task.validation_status !== "validated" && !task.validation_pending && (
        <Notice tone="warning" className="mb-3">
          {task.validation_stale ? "This task or its gym changed after the last validation. " : task.validation_status === "invalid" ? "The last validation failed. " : "This task has not been validated. "}
          Unvalidated tasks can be run individually but are excluded from benchmarks.
        </Notice>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="evaluation">
            Verifiers <Badge tone="neutral">{definition.verifiers.length}</Badge>
          </TabsTrigger>
          <TabsTrigger value="validation">Validation report</TabsTrigger>
          <TabsTrigger value="reviews">Reviews</TabsTrigger>
          <TabsTrigger value="runs">
            Runs <Badge tone="neutral">{num(runs.data?.total ?? 0)}</Badge>
          </TabsTrigger>
          <TabsTrigger value="json">Definition (JSON)</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <div className="flex flex-col gap-4">
            <Card>
              <CardBody>
                <KeyValue
                  columns={4}
                  items={[
                    ["Gym", <Link key="g" href={`/gyms/${task.gym_id}`} className="hover:underline">{task.gym_version ? `${task.gym_id}@${task.gym_version}` : `${task.gym_id} (newest version)`}</Link>],
                    ["Category", task.category || "—"],
                    ["Benchmark", task.benchmark || "—"],
                    ["Tags", definition.tags?.length ? definition.tags.join(", ") : "—"],
                    ["Initial state", definition.initial_state.type.replaceAll("_", " ")],
                    ["Limits", `${definition.limits.max_steps} steps · ${definition.limits.max_tool_calls} tool calls · ${definition.limits.max_seconds}s`],
                    ["Seed", <Mono key="s">{definition.episode.seed}</Mono>],
                    ["Writes", definition.tool_policy.allow_writes ? "allowed" : "disabled"],
                    ["Tools", definition.tool_policy.allowed_tools ? `${definition.tool_policy.allowed_tools.length} allowed` : "all of the gym"],
                    ["Oracle solution", task.has_oracle ? `${definition.oracle_solution.length} step(s)` : "none"],
                    ["Validated", task.validated_at ? dateTime(task.validated_at) : "never"],
                    ["Task id", <Mono key="i">{task.id}</Mono>],
                  ]}
                />
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="User prompt" description="What the agent is asked to do." />
              <CardBody>
                <CodeBlock>{definition.user_prompt}</CodeBlock>
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="System message" description="The gym's instructions and the tool list are added when an episode starts." />
              <CardBody>
                <CodeBlock>{definition.system_message || "(none)"}</CodeBlock>
              </CardBody>
            </Card>
            {task.has_oracle && (
              <Card>
                <CardHeader title="Oracle solution" description="Reference tool calls used only for validation; never shown to an agent." />
                <CardBody>
                  <ol className="flex flex-col gap-1.5">
                    {definition.oracle_solution.map((action: any, index: number) => (
                      <li key={index}>
                        <JsonPanel label={`${index + 1}. ${action.tool_name}`} value={action.arguments} />
                      </li>
                    ))}
                  </ol>
                </CardBody>
              </Card>
            )}
          </div>
        </TabsContent>

        <TabsContent value="evaluation">
          <Card>
            <CardHeader
              title="Verifiers"
              description={`Success: ${definition.success_criteria.mode === "all_required" ? "all required verifiers pass" : definition.success_criteria.mode === "both" ? `all required pass and score ≥ ${definition.success_criteria.threshold}` : `weighted score ≥ ${definition.success_criteria.threshold}`}. Reward shaping ${definition.reward.shaping.enabled ? "on" : "off"}.`}
            />
            {definition.verifiers.length === 0 ? (
              <Empty className="py-6" title="This task has no verifiers" />
            ) : (
              <ul className="divide-y divide-border">
                {definition.verifiers.map((verifier: any) => (
                  <li key={verifier.id} className="px-3.5 py-2.5">
                    <p className="flex flex-wrap items-center gap-2">
                      <Mono className="font-medium">{verifier.id}</Mono>
                      <Badge tone="outline">{verifier.type}</Badge>
                      {verifier.required ? <Badge tone="neutral">required</Badge> : <Badge tone="outline">optional</Badge>}
                      <span className="tabular ml-auto text-xs text-muted">weight {verifier.weight}</span>
                    </p>
                    {verifier.description && <p className="mt-0.5 text-xs text-muted">{verifier.description}</p>}
                    <div className="mt-1.5">{verifier.query ? <CodeBlock maxHeight={160}>{verifier.query}</CodeBlock> : null}</div>
                    <div className="mt-1.5">
                      <JsonPanel label="Definition" value={verifier} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </TabsContent>

        <TabsContent value="validation">
          <Card>
            <CardHeader
              title="Oracle validation"
              description={task.validation_report && !task.validation_report.pending ? `${task.validation_report.valid ? "Passed" : "Failed"} in ${duration(task.validation_report.duration_ms)} · definition ${shortHash(task.validation_report.definition_hash)} · gym package ${shortHash(task.validation_report.gym_package_hash)}` : undefined}
            />
            <ValidationReport report={task.validation_report} />
          </Card>
        </TabsContent>

        <TabsContent value="reviews">
          <TaskReviews taskId={id} initialReview={search.get("review")} starting={reviewing} onStarting={setReviewing} />
        </TabsContent>

        <TabsContent value="runs">
          <Card>
            {runs.error ? (
              <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
            ) : !runs.data ? (
              <Loading />
            ) : runs.data.items.length === 0 ? (
              <Empty title="This task has not been run" action={can.write && <Button size="sm" variant="primary" onClick={openRun}>Run it</Button>} />
            ) : (
              <>
                <RunTable runs={runs.data.items} showTask={false} />
                {runs.data.total > runs.data.items.length && (
                  <p className="px-3 py-2 text-xs">
                    <Link href={`/runs?task_id=${id}`} className="text-accent hover:underline">
                      All {num(runs.data.total)} runs of this task
                    </Link>
                  </p>
                )}
              </>
            )}
          </Card>
        </TabsContent>

        <TabsContent value="json">
          <CodeBlock maxHeight={640}>{JSON.stringify(definition, null, 2)}</CodeBlock>
        </TabsContent>
      </Tabs>

      <Dialog
        open={runOpen}
        onOpenChange={setRunOpen}
        title="Run this task"
        description="The task and model configuration are frozen with the run."
        size="sm"
        footer={
          <>
            <Button onClick={() => setRunOpen(false)}>Cancel</Button>
            <Button variant="primary" disabled={!modelId} loading={start.isPending} onClick={() => start.mutate()}>
              <Play /> Start run
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-3">
          <Field label="Model" required>
            <Select value={modelId} onChange={(event) => setModelId(event.target.value)}>
              <option value="">Choose a model…</option>
              {(models.data?.items ?? []).filter((model: any) => model.enabled).map((model: any) => (
                <option key={model.id} value={model.id}>
                  {model.display_name} ({model.provider}){model.is_scripted ? " — scripted, testing only" : ""}
                </option>
              ))}
            </Select>
          </Field>
          {(models.data?.items ?? []).find((model: any) => model.id === modelId)?.is_scripted && (
            <Notice tone="warning">
              <span className="flex items-center gap-1.5">
                <ScriptedBadge /> This replays the task&apos;s oracle solution. It checks the pipeline, not a model.
              </span>
            </Notice>
          )}
          <Field label="Seed" hint={`Empty = the task's seed (${definition.episode.seed}).`}>
            <Input type="number" value={seed} onChange={(event) => setSeed(event.target.value)} />
          </Field>
        </div>
      </Dialog>

      <ConfirmDialog
        open={deleteOpen}
        onOpenChange={setDeleteOpen}
        title="Delete this task?"
        description="A task that has runs is archived instead: its runs stay available with their frozen copy of the task. A task without runs is removed permanently."
        confirmLabel="Delete task"
        danger
        loading={remove.isPending}
        onConfirm={() => remove.mutate()}
      />
    </>
  );
}
