"use client";

import { CheckCircle2, Pause, Play, RotateCcw, XCircle } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { CodeBlock, DifficultyBadge, Empty, JsonPanel, KeyValue, Notice, PageHeader, QueryState, ScriptedBadge } from "@/components/common";
import { DbExplorer, ResultTable } from "@/components/db-explorer";
import { DiffView } from "@/components/diff-view";
import { EvaluationSummary, Timeline, VerifierResults } from "@/components/run-parts";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import type { RunEvent } from "@/lib/hooks";
import type { TaskRecord } from "@/lib/demo-data";
import { sleep, useGym, useTask } from "@/lib/demo-data";
import { agentEvent, stepEvents, systemEvent, userEvent } from "@/lib/replay";
import { runQuery, type QueryResult } from "@/lib/sqldb";
import { useGymDb } from "@/lib/use-gym-db";
import { cn } from "@/lib/utils";

type Phase = "idle" | "running" | "done";

function LiveQuery({ result }: { result: { results?: QueryResult[]; error?: string } | undefined }) {
  if (!result) return <p className="px-2 py-1.5 text-[11px] text-subtle">—</p>;
  if (result.error) return <p className="px-2 py-1.5 text-[11px] text-danger">{result.error}</p>;
  const first = result.results?.[0];
  return first ? <ResultTable result={{ columns: first.columns, rows: first.rows.slice(0, 5) }} /> : <p className="px-2 py-1.5 text-[11px] text-muted">no rows</p>;
}

function VerifierDefinitions({ record, before, after }: { record: TaskRecord; before: Record<string, any>; after: Record<string, any> | null }) {
  const verifiers: any[] = record.definition.verifiers ?? [];
  const recorded = new Map<string, any>((record.oracle_run.evaluation?.verifier_results ?? []).map((r: any) => [r.id, r]));
  return (
    <ul className="divide-y divide-border">
      {verifiers.map((v) => {
        const outcome = recorded.get(v.id);
        return (
          <li key={v.id} className="px-3.5 py-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-[12.5px] font-semibold">{v.id}</span>
              <Badge tone="outline">{v.type}</Badge>
              {v.required !== false ? <Badge>required</Badge> : <Badge tone="outline">optional</Badge>}
              {outcome && (
                <span className="ml-auto flex items-center gap-1 text-xs">
                  {outcome.passed ? <CheckCircle2 className="size-3.5 text-success" /> : <XCircle className="size-3.5 text-danger" />}
                  {outcome.passed ? "passes" : "fails"} after the reference solution
                </span>
              )}
            </div>
            {v.description && <p className="mt-1 text-xs text-muted">{v.description}</p>}
            {v.type === "sql" ? (
              <div className="mt-2 flex flex-col gap-2">
                <CodeBlock maxHeight={140} className="text-[11.5px]">
                  {v.query}
                </CodeBlock>
                <div className="grid gap-2 md:grid-cols-3">
                  <div className="rounded-md border border-border">
                    <p className="border-b border-border px-2 py-1 text-[11px] font-medium text-muted">Expected</p>
                    <pre className="px-2 py-1 font-mono text-[11px]">{JSON.stringify(v.expect)}</pre>
                  </div>
                  <div className="rounded-md border border-border">
                    <p className="border-b border-border px-2 py-1 text-[11px] font-medium text-muted">Live on the start state</p>
                    <LiveQuery result={before[v.id]} />
                  </div>
                  <div className={cn("rounded-md border border-border", after && "border-success/40")}>
                    <p className="border-b border-border px-2 py-1 text-[11px] font-medium text-muted">Live after the replay</p>
                    {after ? <LiveQuery result={after[v.id]} /> : <p className="px-2 py-1.5 text-[11px] text-subtle">replay the solution to see it</p>}
                  </div>
                </div>
              </div>
            ) : (
              <div className="mt-2">
                <JsonPanel label="Definition" value={Object.fromEntries(Object.entries(v).filter(([k]) => !["id", "type", "description", "required", "weight"].includes(k)))} />
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function Workspace({ record }: { record: TaskRecord }) {
  const def = record.definition;
  const gym = useGym(def.gym.id);
  const work = useGymDb(def.gym.id);
  const [phase, setPhase] = React.useState<Phase>("idle");
  const [events, setEvents] = React.useState<RunEvent[]>([]);
  const [speed, setSpeed] = React.useState(1);
  const cancel = React.useRef(false);
  const run = record.oracle_run;

  const params = React.useMemo(
    () => ({ episode_start: def.episode?.initial_time ?? gym.data?.initial_time ?? "", principal_id: run.principal?.user_id ?? "" }),
    [def, gym.data, run.principal],
  );

  const db = work.db;
  const evaluate = React.useCallback(() => {
    if (!db) return {};
    const out: Record<string, any> = {};
    for (const v of def.verifiers ?? []) {
      if (v.type !== "sql") continue;
      try {
        out[v.id] = { results: runQuery(db, v.query, { ...params, ...(v.params ?? {}) }) };
      } catch (error) {
        out[v.id] = { error: error instanceof Error ? error.message : String(error) };
      }
    }
    return out;
  }, [db, def, params]);

  // The verifiers on the untouched start state (a good task fails them here) and after the replay.
  const [startState, setStartState] = React.useState<{ db: unknown; result: Record<string, any> }>({ db: null, result: {} });
  if (db && startState.db !== db && work.version === 0) setStartState({ db, result: evaluate() });
  const before = startState.result;
  const after = React.useMemo(() => (phase === "done" && work.version >= 0 ? evaluate() : null), [phase, work.version, evaluate]);

  const replay = async () => {
    cancel.current = false;
    setPhase("running");
    const pace = (ms: number) => sleep(ms / speed);
    const out: RunEvent[] = [systemEvent(`Episode started · seed ${def.episode?.seed ?? 0} · ${def.initial_state?.type === "seed_database" ? def.initial_state.seed_id : "gym default database"}`, "reset"), userEvent(def.user_prompt)];
    setEvents([...out]);
    for (let i = 0; i < run.steps.length; i++) {
      if (cancel.current) break;
      const step = run.steps[i];
      await pace(450);
      out.push(agentEvent(null, [step.tool_name], i + 1));
      const [call, result] = stepEvents(step, i);
      out.push(call);
      setEvents([...out]);
      await pace(350 + Math.min(step.duration_ms, 300));
      out.push(result);
      work.apply(step.changes);
      setEvents([...out]);
    }
    if (!cancel.current) {
      await pace(400);
      out.push(agentEvent(run.final_answer), systemEvent("Episode finished: final answer. Verifiers evaluated on the final state.", "terminated"));
      setEvents([...out]);
      setPhase("done");
    } else setPhase("idle");
  };

  const stop = () => {
    cancel.current = true;
  };

  const restart = () => {
    cancel.current = true;
    setEvents([]);
    setPhase("idle");
    work.reset();
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_360px]">
        <Card>
          <CardHeader title="Request to the agent" />
          <CardBody>
            <p className="whitespace-pre-wrap text-[13.5px] leading-relaxed">{def.user_prompt}</p>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Episode" />
          <CardBody>
            <KeyValue
              columns={1}
              items={[
                ["Gym", <Link key="g" href={`/gyms/${def.gym.id}`} className="text-accent hover:underline">{gym.data?.name ?? def.gym.id}</Link>],
                ["Start state", def.initial_state?.type === "seed_database" ? `seed ${def.initial_state.seed_id}` : "the gym's default database"],
                ["Acting user", run.principal ? `${run.principal.name ?? run.principal.user_id} (${run.principal.role})` : "—"],
                ["Limits", `${def.limits?.max_steps ?? "—"} steps · ${def.limits?.max_tool_calls ?? "—"} tool calls · ${def.limits?.max_seconds ?? "—"} s`],
                ["Success rule", def.success_criteria?.mode === "threshold" ? `score ≥ ${def.success_criteria.threshold}` : "all required verifiers pass"],
              ]}
            />
          </CardBody>
        </Card>
      </div>

      <Tabs defaultValue="replay">
        <TabsList>
          <TabsTrigger value="replay">Reference solution</TabsTrigger>
          <TabsTrigger value="verifiers">Verifiers ({(def.verifiers ?? []).length})</TabsTrigger>
          <TabsTrigger value="state">Environment state</TabsTrigger>
          <TabsTrigger value="definition">Definition</TabsTrigger>
        </TabsList>
        <TabsContent value="replay" className="flex flex-col gap-4">
          <Card>
            <CardHeader
              title={
                <span className="flex items-center gap-2">
                  Trajectory <ScriptedBadge />
                </span>
              }
              description="The task's reference solution, replayed step by step. Tool results and row changes were recorded from the real tools; the database below changes as it plays."
              actions={
                <>
                  <select aria-label="Speed" className="h-7 rounded-md border border-border bg-background px-1.5 text-xs" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
                    <option value={0.5}>0.5×</option>
                    <option value={1}>1×</option>
                    <option value={3}>3×</option>
                  </select>
                  {phase === "running" ? (
                    <Button size="sm" onClick={stop}>
                      <Pause /> Stop
                    </Button>
                  ) : (
                    <Button size="sm" variant="primary" onClick={phase === "done" ? restart : replay} disabled={!work.db}>
                      {phase === "done" ? <RotateCcw /> : <Play />} {phase === "done" ? "Reset" : "Replay solution"}
                    </Button>
                  )}
                </>
              }
            />
            <CardBody>
              {events.length ? <Timeline events={events} live={phase === "running"} /> : <Empty title="Not started" description={`${run.steps.length} tool calls. Press “Replay solution” to watch them run against your copy of the database.`} />}
            </CardBody>
          </Card>
          {phase === "done" && run.evaluation && (
            <>
              <Card>
                <CardHeader title="Evaluation" description="Produced by the platform's evaluator on the final state of the recorded episode." />
                <EvaluationSummary evaluation={run.evaluation} />
                <div className="border-t border-border">
                  <VerifierResults results={run.evaluation.verifier_results} />
                </div>
              </Card>
              <Card>
                <CardHeader title="Row changes of the episode" description="The state diff the state-diff verifiers compare against the allowed changes." />
                <CardBody>
                  <DiffView changes={run.diff.changes} />
                </CardBody>
              </Card>
            </>
          )}
        </TabsContent>
        <TabsContent value="verifiers">
          <Notice className="mb-3">
            SQL verifiers run live here on your copy of the database: on the start state (where a good task must <em>fail</em>) and after the replay (where it must pass). Parameters <code>:episode_start</code> = {params.episode_start || "—"}, <code>:principal_id</code> = {params.principal_id || "—"}.
          </Notice>
          <Card>
            <VerifierDefinitions record={record} before={before} after={after} />
          </Card>
        </TabsContent>
        <TabsContent value="state">
          <DbExplorer db={work.db} error={work.error} changes={work.changes} version={work.version} height={420} />
        </TabsContent>
        <TabsContent value="definition">
          <JsonPanel label="Task definition (JSON)" value={def} defaultOpen maxHeight={640} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

export function TaskView({ id }: { id: string }) {
  const task = useTask(id);
  return (
    <QueryState query={task} loadingLabel="Loading the task…">
      {(record) => (
        <div>
          <PageHeader
            title={record.definition.name}
            breadcrumb={[{ label: "Tasks", href: "/tasks" }, { label: record.definition.gym.id }, { label: record.file }]}
            description={record.definition.description}
            actions={
              <>
                <DifficultyBadge difficulty={record.definition.difficulty} />
                {record.oracle_run.evaluation?.success ? <Badge tone="success">Validated</Badge> : <Badge tone="danger">Invalid</Badge>}
                {(record.definition.tags ?? []).map((tag: string) => (
                  <Badge key={tag} tone="outline">
                    {tag}
                  </Badge>
                ))}
              </>
            }
          />
          <Workspace key={record.id} record={record} />
        </div>
      )}
    </QueryState>
  );
}
