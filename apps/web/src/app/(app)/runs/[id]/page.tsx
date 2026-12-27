"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, ChevronDown, ClipboardCheck, Download, Pause, Play, RotateCcw, Square } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { CodeBlock, Empty, ErrorState, JsonPanel, KeyValue, Loading, Notice, PageHeader, ScriptedBadge, Stat, StatusBadge } from "@/components/common";
import { DbBrowser, DiffView, type DbSource } from "@/components/db-browser";
import { EvaluationSummary, Timeline, VerifierResults } from "@/components/run-parts";
import { TaskReviews } from "@/components/task-reviews";
import { ConfirmDialog, Dropdown, DropdownContent, DropdownItem, DropdownLabel, DropdownTrigger, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Mono, Select } from "@/components/ui/primitives";
import { api, apiUrl, errorMessage } from "@/lib/api";
import { useCan, useNow, useRunStream } from "@/lib/hooks";
import { cost, dateTime, duration, isActive, num, reward, shortHash, titleCase } from "@/lib/utils";

const TERMINATION: Record<string, string> = {
  final_answer: "The agent gave a final answer",
  max_steps: "Step limit reached",
  max_tool_calls: "Tool-call limit reached",
  timeout: "Time limit reached",
  token_limit: "Token limit reached",
  cancelled: "Cancelled by a user (not evaluated)",
  stopped: "Stopped by a user (evaluated)",
  error: "Ended with an error",
};

export default function RunPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const can = useCan();
  const [filter, setFilter] = React.useState("all");
  const [confirm, setConfirm] = React.useState<null | "stop" | "cancel">(null);
  const [tab, setTab] = React.useState("timeline");
  const [reviewing, setReviewing] = React.useState(false);

  const runQuery = useQuery({
    queryKey: ["run", id],
    queryFn: () => api(`/runs/${id}`),
    refetchInterval: (query) => (isActive(query.state.data?.status) ? 3000 : false),
  });
  const run = runQuery.data;
  const active = isActive(run?.status);

  const { events, state: streamState } = useRunStream(id, (update) => {
    // Status events carry the run's headline fields; fetch the full record when it changes state.
    if (update?.status && update.status !== queryClient.getQueryData<any>(["run", id])?.status) queryClient.invalidateQueries({ queryKey: ["run", id] });
  });
  React.useEffect(() => {
    if (streamState === "ended") {
      queryClient.invalidateQueries({ queryKey: ["run", id] });
      queryClient.invalidateQueries({ queryKey: ["run-state", id] });
    }
  }, [streamState, id, queryClient]);

  const now = useNow(1000, active);
  const live = React.useMemo(() => {
    let tokensIn = 0;
    let tokensOut = 0;
    let estimated = 0;
    let toolCalls = 0;
    let step = 0;
    for (const event of events) {
      if (event.type === "agent_message") {
        tokensIn += event.tokens_in ?? 0;
        tokensOut += event.tokens_out ?? 0;
        estimated += event.data?.estimated_cost ?? 0;
      }
      if (event.type === "tool_call") toolCalls += 1;
      if (event.step !== null && event.step > step) step = event.step;
    }
    return { tokensIn, tokensOut, estimated, toolCalls, step };
  }, [events]);

  const control = useMutation({
    mutationFn: (action: string) => api(`/runs/${id}/control`, { body: { action } }),
    onSuccess: (_, action) => {
      toast.success(action === "pause" ? "Pause requested: the run stops before its next step." : action === "resume" ? "Resumed." : action === "stop" ? "Stop requested: the run will be evaluated as it is." : "Cancel requested.");
      setConfirm(null);
      queryClient.invalidateQueries({ queryKey: ["run", id] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const rerun = useMutation({
    mutationFn: (mode: "frozen" | "current") => api(`/runs/${id}/rerun`, { body: { mode } }),
    onSuccess: (created) => router.push(`/runs/${created.id}`),
    onError: (error) => toast.error(errorMessage(error)),
  });

  const stateQuery = useQuery({ queryKey: ["run-state", id, events.length > 0 && active ? Math.floor(events.length / 4) : "final"], queryFn: () => api(`/runs/${id}/state`), enabled: !!run && run.status !== "queued", retry: false, placeholderData: keepPreviousData });
  const diffQuery = useQuery({ queryKey: ["run-diff", id, active ? Math.floor(events.length / 4) : "final"], queryFn: () => api(`/runs/${id}/diff`), enabled: !!run && run.status !== "queued", retry: false, placeholderData: keepPreviousData });

  if (runQuery.error && !run) return <ErrorState error={runQuery.error} onRetry={() => runQuery.refetch()} />;
  if (!run) return <Loading />;

  const config = run.config ?? {};
  const evaluation = run.evaluation;
  const reviewable = !active && run.status !== "cancelled";
  const elapsed = run.started_at ? (run.finished_at ? new Date(run.finished_at).getTime() : now) - new Date(run.started_at).getTime() : null;
  const tokensIn = active ? live.tokensIn : (run.tokens_in ?? 0);
  const tokensOut = active ? live.tokensOut : (run.tokens_out ?? 0);

  const source: DbSource | null = stateQuery.data
    ? {
        key: ["run-state-rows", id, stateQuery.data.diff_summary?.total_changes ?? 0, run.status],
        tables: stateQuery.data.tables,
        views: stateQuery.data.views,
        rows: (target, page, pageSize, onlyChanged) => ({ path: `/runs/${id}/state`, params: { ...target, page, page_size: pageSize, only_changed: onlyChanged } }),
        queryPath: can.write ? `/runs/${id}/query` : undefined,
        diffAware: true,
        live: active,
      }
    : null;

  return (
    <>
      <PageHeader
        breadcrumb={[{ label: "Runs", href: "/runs" }, { label: id }]}
        title={
          <span className="flex flex-wrap items-center gap-2">
            {run.task_name ?? run.task_id}
            <StatusBadge status={run.status} />
            {run.is_scripted && <ScriptedBadge />}
            {run.control && run.control !== "none" && active && <Badge tone="warning">{run.control} requested</Badge>}
          </span>
        }
        description={
          <>
            <Link href={`/tasks/${run.task_id}`} className="hover:underline">
              {run.task_id}
            </Link>{" "}
            · {run.gym_id}@{run.gym_version} · {run.model_display_name ?? run.model_label}
            {run.batch_id && (
              <>
                {" "}
                ·{" "}
                <Link href={`/batches/${run.batch_id}`} className="hover:underline">
                  batch repeat {run.repeat_index + 1}
                </Link>
              </>
            )}
            {run.rerun_of && (
              <>
                {" "}
                · re-run of{" "}
                <Link href={`/runs/${run.rerun_of}`} className="hover:underline">
                  {run.rerun_of}
                </Link>
              </>
            )}
          </>
        }
        actions={
          <>
            {active && can.write && (
              <>
                {run.status === "paused" ? (
                  <Button size="sm" onClick={() => control.mutate("resume")} loading={control.isPending}>
                    <Play /> Resume
                  </Button>
                ) : (
                  <Button size="sm" disabled={run.status !== "running"} onClick={() => control.mutate("pause")} loading={control.isPending}>
                    <Pause /> Pause
                  </Button>
                )}
                <Button size="sm" disabled={run.status === "queued"} onClick={() => setConfirm("stop")}>
                  <Square /> Stop &amp; evaluate
                </Button>
                <Button size="sm" variant="danger" onClick={() => setConfirm("cancel")}>
                  <Ban /> Cancel
                </Button>
              </>
            )}
            {reviewable && can.write && (
              <Button
                size="sm"
                title="Did this run get the verdict it deserved? Let the platform, and a model if you like, look at it."
                onClick={() => {
                  setTab("reviews");
                  setReviewing(true);
                }}
              >
                <ClipboardCheck /> Review
              </Button>
            )}
            {!active && can.write && (
              <Dropdown>
                <DropdownTrigger asChild>
                  <Button size="sm" loading={rerun.isPending}>
                    <RotateCcw /> Re-run <ChevronDown />
                  </Button>
                </DropdownTrigger>
                <DropdownContent className="w-80">
                  <DropdownItem onSelect={() => rerun.mutate("frozen")} className="flex-col items-start gap-0">
                    <span className="font-medium">With the exact frozen configuration</span>
                    <span className="text-xs text-muted">Same task text, tools, model settings, seed and initial state as this run.</span>
                  </DropdownItem>
                  <DropdownItem onSelect={() => rerun.mutate("current")} className="flex-col items-start gap-0">
                    <span className="font-medium">With the current configuration</span>
                    <span className="text-xs text-muted">The task and model as they are defined now.</span>
                  </DropdownItem>
                </DropdownContent>
              </Dropdown>
            )}
            <Dropdown>
              <DropdownTrigger asChild>
                <Button size="sm">
                  <Download /> Export <ChevronDown />
                </Button>
              </DropdownTrigger>
              <DropdownContent>
                <DropdownLabel>Full record</DropdownLabel>
                <DropdownItem asChild>
                  <a href={apiUrl(`/runs/${id}/export`, { format: "record" })}>Run record (JSON)</a>
                </DropdownItem>
                <DropdownLabel>Training example</DropdownLabel>
                {["native", "openai", "anthropic"].map((format) => (
                  <DropdownItem key={format} asChild>
                    <a href={apiUrl(`/runs/${id}/export`, { format })}>{titleCase(format)} message format</a>
                  </DropdownItem>
                ))}
              </DropdownContent>
            </Dropdown>
          </>
        }
      />

      {run.status === "queued" && <Notice className="mb-3">Waiting for a worker. The run starts as soon as a run slot is free; this page updates on its own.</Notice>}
      {streamState === "reconnecting" && active && <Notice tone="warning" className="mb-3">Connection to the live stream was lost. Reconnecting — no events are skipped.</Notice>}
      {run.error && (
        <div role="alert" className="mb-3 rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-[13px] text-danger">
          <p className="font-medium">{run.error.message ?? "The run ended with an error."}</p>
          {(run.error.kind || run.error.code) && <p className="font-mono text-xs opacity-80">{run.error.kind ?? run.error.code}</p>}
        </div>
      )}

      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        <Stat label="Result" value={run.success === null || run.success === undefined ? (active ? "running" : "—") : run.success ? "Pass" : "Fail"} tone={run.success === true ? "success" : run.success === false ? "danger" : undefined} hint={run.termination_reason ? TERMINATION[run.termination_reason] : undefined} />
        <Stat label="Reward" value={reward(run.terminal_reward)} hint={run.shaped_reward !== null && run.shaped_reward !== undefined ? `shaped ${reward(run.shaped_reward)}` : undefined} />
        <Stat label="Elapsed" value={duration(elapsed)} hint={run.started_at ? `started ${dateTime(run.started_at)}` : "not started"} />
        <Stat label="Step" value={num(active ? live.step : run.steps)} hint={`limit ${num(config.task?.limits?.max_steps)}`} />
        <Stat label="Tool calls" value={num(active ? live.toolCalls : run.tool_calls)} hint={`limit ${num(config.task?.limits?.max_tool_calls)}`} />
        <Stat label="Tokens" value={num(tokensIn + tokensOut)} hint={`${num(tokensIn)} in · ${num(tokensOut)} out`} />
        <Stat label="Estimated cost" value={cost(active ? live.estimated : run.estimated_cost)} hint={config.model?.price_input_per_million || config.model?.price_output_per_million ? "from the model's configured prices" : "no price configured"} />
        <Stat label="Seed" value={<Mono className="text-base">{run.seed}</Mono>} hint={`stream ${streamState}`} />
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="timeline">
            Trajectory <Badge tone="neutral">{events.length}</Badge>
          </TabsTrigger>
          <TabsTrigger value="state">Environment state</TabsTrigger>
          <TabsTrigger value="diff">
            State diff {diffQuery.data && <Badge tone={diffQuery.data.summary.total_changes ? "warning" : "neutral"}>{diffQuery.data.summary.total_changes}</Badge>}
          </TabsTrigger>
          <TabsTrigger value="evaluation">Evaluation</TabsTrigger>
          {reviewable && <TabsTrigger value="reviews">Reviews</TabsTrigger>}
          <TabsTrigger value="config">Configuration</TabsTrigger>
        </TabsList>

        <TabsContent value="timeline">
          <div className="mb-3 flex items-center gap-2">
            <Select aria-label="Filter events" className="w-44" value={filter} onChange={(event) => setFilter(event.target.value)}>
              <option value="all">All events</option>
              <option value="agent_message">Agent messages</option>
              <option value="tools">Tool calls and results</option>
              <option value="errors">Errors</option>
              <option value="system_event">System events</option>
            </Select>
            {active && (
              <span className="flex items-center gap-1.5 text-xs text-muted">
                <span className="pulse-dot size-1.5 rounded-full bg-info" /> live
              </span>
            )}
          </div>
          <Timeline events={events} live={active} filter={filter} />
        </TabsContent>

        <TabsContent value="state">
          {run.status === "queued" ? (
            <Empty title="The environment is created when the run starts" />
          ) : stateQuery.error ? (
            <ErrorState error={stateQuery.error} onRetry={() => stateQuery.refetch()} />
          ) : !source ? (
            <Loading />
          ) : (
            <>
              {stateQuery.data.source !== "run_database" && <Notice className="mb-3">The run&apos;s working database was removed by the retention clean-up; this is its final-state snapshot.</Notice>}
              <DbBrowser source={source} />
            </>
          )}
        </TabsContent>

        <TabsContent value="diff">
          {run.status === "queued" ? (
            <Empty title="Nothing has changed yet" />
          ) : diffQuery.error ? (
            <ErrorState error={diffQuery.error} onRetry={() => diffQuery.refetch()} />
          ) : !diffQuery.data ? (
            <Loading />
          ) : (
            <>
              <p className="mb-3 text-xs text-muted">
                Changes relative to the initial snapshot <Mono>{shortHash(diffQuery.data.initial_hash)}</Mono>
                {diffQuery.data.final_hash && (
                  <>
                    {" "}
                    → <Mono>{shortHash(diffQuery.data.final_hash)}</Mono>
                  </>
                )}
                {active && " (so far)"}.
              </p>
              <DiffView diff={diffQuery.data} />
            </>
          )}
        </TabsContent>

        <TabsContent value="evaluation">
          {!evaluation ? (
            <Empty title={active ? "The run is evaluated when it ends" : run.status === "cancelled" ? "Cancelled runs are not evaluated" : "This run was not evaluated"} description={!active && run.error ? "It ended before the verifiers could run." : undefined} />
          ) : (
            <div className="flex flex-col gap-4">
              <Card>
                <CardHeader title="Evaluation report" description="Verifiers check the final database state and the trajectory; the agent's own claims are never trusted." />
                <EvaluationSummary evaluation={evaluation} />
              </Card>
              {evaluation.has_verifier_errors && <Notice tone="warning">At least one verifier could not be evaluated. A verifier error counts as not passed.</Notice>}
              {evaluation.collateral_damage?.length > 0 && (
                <Card>
                  <CardHeader title="Collateral damage" description="Changes outside the set this task allows." />
                  <CardBody>
                    <JsonPanel label={`${evaluation.collateral_damage.length} unexpected change(s)`} value={evaluation.collateral_damage} defaultOpen tone="danger" />
                  </CardBody>
                </Card>
              )}
              <Card>
                <CardHeader title="Verifier results" />
                <VerifierResults results={evaluation.verifier_results} />
              </Card>
              {run.outcome?.final_answer && (
                <Card>
                  <CardHeader title="Final answer" description="What the agent said at the end. Not used as evidence of success." />
                  <CardBody>
                    <p className="whitespace-pre-wrap text-[13px]">{run.outcome.final_answer}</p>
                  </CardBody>
                </Card>
              )}
            </div>
          )}
        </TabsContent>

        <TabsContent value="reviews">
          <TaskReviews taskId={run.task_id} runId={id} starting={reviewing} onStarting={setReviewing} />
        </TabsContent>

        <TabsContent value="config">
          <div className="flex flex-col gap-4">
            <Notice>This is the configuration frozen when the run was created ({dateTime(config.frozen_at)}). Later edits to the task or the model do not change it.</Notice>
            <Card>
              <CardHeader title="Model and environment" />
              <CardBody>
                <KeyValue
                  columns={4}
                  items={[
                    ["Model", config.model?.display_name],
                    ["Provider", config.model?.provider],
                    ["Model identifier", <Mono key="m">{config.model?.model_id}</Mono>],
                    ["Resolved version", <Mono key="v">{config.model?.resolved_version ?? "—"}</Mono>],
                    ["Tool calling", config.model?.effective_tool_mode ?? config.model?.tool_mode],
                    ...(config.model?.tool_mode_note ? [["Why", config.model.tool_mode_note] as [string, React.ReactNode]] : []),
                    ["Temperature", config.task?.sampling?.temperature ?? config.model?.temperature ?? "provider default"],
                    ["Max output tokens", config.task?.sampling?.max_output_tokens ?? config.model?.max_output_tokens ?? "provider default"],
                    ["Endpoint", config.model?.endpoint ?? "provider default"],
                    ["Gym", `${config.gym?.id}@${config.gym?.version}`],
                    ["Acting as", config.principal ? `${config.principal.name ?? config.principal.user_id} (${config.principal.role})` : "—"],
                    ["Initial state", <Mono key="i">{shortHash(config.initial_state_hash, 16)}</Mono>],
                    ["Gym package", <Mono key="p">{shortHash(config.gym?.package_hash, 16)}</Mono>],
                    ["Max steps / tool calls", `${config.task?.limits?.max_steps} / ${config.task?.limits?.max_tool_calls}`],
                    ["Time / token limit", `${config.task?.limits?.max_seconds}s / ${num(config.task?.limits?.max_tokens)}`],
                    ["Writes allowed", config.task?.tool_policy?.allow_writes ? "yes" : "no"],
                    ["Stop on completion", config.task?.stop_on_completion ? "yes" : "no"],
                  ]}
                />
                {config.reproducibility_note && <p className="mt-3 text-xs text-muted">{config.reproducibility_note}</p>}
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="System message" description="Exactly as sent to the model." />
              <CardBody>
                <CodeBlock>{config.system_message_assembled ?? ""}</CodeBlock>
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="User prompt" />
              <CardBody>
                <CodeBlock>{config.user_prompt ?? ""}</CodeBlock>
              </CardBody>
            </Card>
            <Card>
              <CardHeader title={`Tools exposed (${config.tools_exposed?.length ?? 0})`} />
              <CardBody className="flex flex-col gap-1.5">
                {(config.tools_exposed ?? []).map((tool: any) => (
                  <JsonPanel key={tool.name} label={tool.name} value={tool} />
                ))}
              </CardBody>
            </Card>
            <JsonPanel label="Complete frozen configuration (JSON)" value={config} maxHeight={480} />
          </div>
        </TabsContent>
      </Tabs>

      <ConfirmDialog
        open={confirm !== null}
        onOpenChange={(open) => !open && setConfirm(null)}
        title={confirm === "stop" ? "Stop this run and evaluate it?" : "Cancel this run?"}
        description={
          confirm === "stop"
            ? "The agent is interrupted after its current step. The verifiers then run on the state it reached, and the run counts in statistics."
            : "The run ends immediately and is not evaluated. Cancelled runs are excluded from statistics and exports. This cannot be undone."
        }
        confirmLabel={confirm === "stop" ? "Stop and evaluate" : "Cancel run"}
        danger={confirm === "cancel"}
        loading={control.isPending}
        onConfirm={() => confirm && control.mutate(confirm)}
      />
    </>
  );
}
