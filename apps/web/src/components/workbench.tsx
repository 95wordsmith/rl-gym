"use client";

import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, ChevronDown, ChevronRight, Pencil, PlayCircle, RotateCcw, Trash2 } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { api } from "@/lib/api";
import { dependants, linkGenerated, moved, rearrange, referencedSteps, setupKey, type SolutionStep, type StepRun } from "@/lib/solution";
import { cn, duration } from "@/lib/utils";

import { JsonEditor } from "./code-editor";
import { Empty, ErrorState, InlineError, JsonPanel, Loading, Notice } from "./common";
import { ContextValues } from "./context-picker";
import { DbBrowser, DiffView, type DbSource } from "./db-browser";
import { ToolRunner, type ToolCall } from "./tool-runner";
import { ToolSchema, type ToolInfo } from "./tool-schema";
import { Dialog, Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/overlay";
import { Badge, Button, Select } from "./ui/primitives";

type RecordMode = "all" | "changes" | "off";
interface Trace {
  key: string;
  run: StepRun;
}

const keyOf = (step: SolutionStep) => JSON.stringify([step.tool_name, step.arguments ?? {}]);

/**
 * The private copy of a task's starting database, and what the golden solution did on it.
 *
 * The solution itself lives in the form (`definition.oracle_solution`); this keeps track of which of its steps the
 * copy has really seen, so the form can say when the two have drifted apart.
 */
export function useWorkbench({ definition, tools, storageKey, onSteps }: { definition: any; tools: ToolInfo[]; storageKey: string; onSteps: (steps: SolutionStep[]) => void }) {
  const steps: SolutionStep[] = React.useMemo(() => (Array.isArray(definition.oracle_solution) ? definition.oracle_solution : []), [definition.oracle_solution]);
  const setup = setupKey(definition);
  const [copy, setCopy] = React.useState<{ id: string; gymId: string; episode: any; setup: string } | null>(null);
  const [trace, setTrace] = React.useState<Array<Trace | undefined>>([]);
  /** The data-changing calls the copy has seen since it was last started. */
  const [applied, setApplied] = React.useState<string[]>([]);
  const [changes, setChanges] = React.useState(0);
  const [revision, setRevision] = React.useState(0);
  const [starts, setStarts] = React.useState(0);
  const [mode, setMode] = React.useState<RecordMode>("all");

  const readOnly = React.useMemo(() => new Map(tools.map((tool) => [tool.name, tool.read_only])), [tools]);
  const changesData = (name: string) => readOnly.get(name) === false;

  // Several calls can arrive before the next render (a sample that needs other calls first).
  const latest = React.useRef({ steps, trace, applied });
  React.useEffect(() => {
    latest.current = { steps, trace, applied };
  });

  const start = useMutation({
    mutationFn: ({ solution }: { solution: SolutionStep[] | null }) =>
      api("/tasks/workbench", {
        body: { definition: { ...definition, oracle_solution: solution ?? [] }, instance_id: copy?.id ?? window.localStorage.getItem(storageKey), with_solution: solution !== null },
      }),
    onSuccess: (data, { solution }) => {
      window.localStorage.setItem(storageKey, data.instance.id);
      setCopy({ id: data.instance.id, gymId: data.instance.gym_id, episode: data.episode, setup });
      setTrace((solution ?? []).map((step, index) => ({ key: keyOf(step), run: data.solution.steps[index] })));
      setApplied((solution ?? []).slice(0, data.solution.failed_step ?? undefined).filter((step) => changesData(step.tool_name)).map(keyOf));
      setChanges(data.changes.total_changes);
      setRevision((value) => value + 1);
      setStarts((value) => value + 1);
    },
  });

  const record = (result: any, call: ToolCall) => {
    setRevision((value) => value + 1);
    setChanges(result.info?.state_diff?.total_changes ?? 0);
    if (result.info?.tool_status !== "ok") return;
    const now = latest.current;
    const changing = changesData(call.tool_name);
    const wanted = mode === "all" || (mode === "changes" && changing);
    let step: SolutionStep = { tool_name: call.tool_name, arguments: call.arguments };
    if (wanted) {
      const previous = now.steps.map((item, index) => ({ step: item, result: now.trace[index]?.key === keyOf(item) ? now.trace[index]?.run.result : undefined, changesData: changesData(item.tool_name) }));
      step = { ...step, arguments: linkGenerated(call.arguments, previous).arguments };
      const run: StepRun = { status: "ok", result: result.observation?.data, duration_ms: result.info?.duration_ms };
      const nextTrace = [...now.trace];
      nextTrace[now.steps.length] = { key: keyOf(step), run };
      now.trace = nextTrace;
      now.steps = [...now.steps, step];
      setTrace(now.trace);
      onSteps(now.steps);
    }
    if (changing) {
      now.applied = [...now.applied, keyOf(step)];
      setApplied(now.applied);
    }
  };

  // A step's result only counts while everything before it is still what ran before it.
  const firstEdited = steps.findIndex((step, index) => trace[index]?.key !== keyOf(step));
  const runs = steps.map((_, index) => (firstEdited === -1 || index < firstEdited ? trace[index]?.run : undefined));
  const failed = runs.findIndex((run) => run?.status === "error");
  const wanted = steps.filter((step) => changesData(step.tool_name)).map(keyOf);
  const open = !!copy && copy.gymId === definition.gym?.id;

  return {
    steps,
    onSteps,
    copy: open ? copy : null,
    runs,
    failed,
    changes,
    revision,
    starts,
    mode,
    setMode,
    changesData,
    isTool: (name: string) => readOnly.has(name),
    record,
    /** The copy as it was before anything happened. */
    reset: () => start.mutate({ solution: null }),
    /** The copy with the golden solution carried out on it. */
    replay: (solution: SolutionStep[] = steps) => start.mutate({ solution }),
    starting: start.isPending,
    error: start.error,
    outdated: open && copy.setup !== setup,
    inStep: open && failed === -1 && JSON.stringify(wanted) === JSON.stringify(applied),
    untouched: applied.length === 0,
  };
}

export type Workbench = ReturnType<typeof useWorkbench>;

// ------------------------------------------------------------------------------------------------ the section
export function SolutionWorkbench({ bench, gym, startLabel, extra }: { bench: Workbench; gym: any; startLabel: string; extra?: React.ReactNode }) {
  const [tab, setTab] = React.useState("perform");
  const copyId = bench.copy?.id;
  const tools: ToolInfo[] = gym?.tools ?? [];
  const refreshing = { placeholderData: keepPreviousData, staleTime: Infinity };
  const state = useQuery({ queryKey: ["env-state", copyId, bench.revision], queryFn: () => api(`/envs/${copyId}/state`), enabled: !!copyId && tab === "state", ...refreshing });
  const diff = useQuery({ queryKey: ["env-diff", copyId, bench.revision], queryFn: () => api(`/envs/${copyId}/diff`), enabled: !!copyId && tab === "changes", ...refreshing });

  if (!gym) return <Empty title="Choose a gym first" description="The golden solution is made of that gym's tools." />;

  const offered = new Set<string>(bench.copy?.episode?.tools ?? []);
  const principal = bench.copy?.episode?.principal;
  const source: DbSource | null = state.data
    ? {
        key: ["env-rows", copyId, bench.revision],
        tables: state.data.tables,
        views: state.data.views,
        rows: (target, page, pageSize, onlyChanged) => ({ path: `/envs/${copyId}/state`, params: { ...target, page, page_size: pageSize, only_changed: onlyChanged } }),
        diffAware: true,
      }
    : null;

  return (
    <div className="flex flex-col gap-3" data-testid="workbench">
      {bench.copy && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-xs text-muted">
          <span className="flex items-center gap-1.5 font-medium text-foreground">
            <span className="size-1.5 rounded-full bg-success" /> Working copy
          </span>
          <span>{startLabel}</span>
          {principal && (
            <span>
              acting as {principal.name ?? principal.user_id}
              {principal.role ? ` (${principal.role})` : ""}
              <ContextValues context={principal.context} />
            </span>
          )}
          <span data-testid="workbench-changes">{bench.changes === 0 ? "no row changed" : `${bench.changes} row${bench.changes === 1 ? "" : "s"} changed`}</span>
          <span className="ml-auto flex items-center gap-2">
            <Button size="sm" onClick={bench.reset} loading={bench.starting} title="Back to the untouched starting database. The recorded steps stay.">
              <RotateCcw /> Reset database
            </Button>
            <Button size="sm" onClick={() => bench.replay()} loading={bench.starting} disabled={bench.steps.length === 0} title="Reset the database, then carry out the recorded steps">
              <PlayCircle /> Replay solution
            </Button>
          </span>
        </div>
      )}
      <InlineError error={bench.error} />
      {bench.outdated ? (
        <Notice tone="warning" className="flex flex-wrap items-center gap-2">
          <span>The starting database, user, clock, seed or tool rules of this task changed after the copy was made.</span>
          <Button size="sm" onClick={() => bench.replay()} loading={bench.starting}>
            Start again with the new settings
          </Button>
        </Notice>
      ) : (
        bench.copy &&
        bench.steps.length > 0 &&
        !bench.inStep && (
          <Notice tone={bench.untouched && bench.failed === -1 ? "info" : "warning"} className="flex flex-wrap items-center gap-2">
            <span>
              {bench.failed !== -1
                ? `Step ${bench.failed + 1} was refused: ${bench.runs[bench.failed]?.message ?? "see the step"} The steps after it did not run.`
                : bench.untouched
                  ? "The database is in its starting state: the recorded steps have not been carried out on it."
                  : "The database no longer shows exactly what the recorded steps do: steps were edited, or calls were made that are not part of the solution."}
            </span>
            <Button size="sm" onClick={() => bench.replay()} loading={bench.starting}>
              Replay solution
            </Button>
          </Notice>
        )
      )}

      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-3 xl:grid-cols-[minmax(0,1fr)_340px]">
        <Tabs value={tab} onValueChange={setTab} className="min-w-0 rounded-md border border-border">
          <TabsList className="px-3 pt-1">
            <TabsTrigger value="perform">Perform tool calls</TabsTrigger>
            <TabsTrigger value="state" disabled={!bench.copy}>
              Database
            </TabsTrigger>
            <TabsTrigger value="changes" disabled={!bench.copy}>
              Changes {bench.changes > 0 && <Badge tone="warning">{bench.changes}</Badge>}
            </TabsTrigger>
            <TabsTrigger value="json">Edit as JSON</TabsTrigger>
          </TabsList>
          <TabsContent value="perform" forceMount className="pt-0 data-[state=inactive]:hidden">
            {bench.copy ? (
              <ToolRunner key={bench.copy.id} instanceId={bench.copy.id} generation={bench.starts} tools={tools.filter((tool) => offered.has(tool.name))} onExecuted={bench.record} executeLabel={bench.mode === "off" ? "Execute" : "Execute and record"} />
            ) : (
              <Empty
                title="Solve the task yourself"
                description={`You get a private copy of ${startLabel}. Perform the tool calls that fulfil the request; every successful call becomes a step of the golden solution. Nothing else is affected, and you can reset the copy at any time.`}
                action={
                  <Button variant="primary" loading={bench.starting} onClick={() => bench.replay()}>
                    <PlayCircle /> {bench.steps.length ? `Open a working copy and run the ${bench.steps.length} recorded step${bench.steps.length === 1 ? "" : "s"}` : "Open a working copy"}
                  </Button>
                }
              />
            )}
          </TabsContent>
          <TabsContent value="state">{source ? <DbBrowser source={source} /> : state.error ? <ErrorState error={state.error} onRetry={() => state.refetch()} /> : <Loading />}</TabsContent>
          <TabsContent value="changes">{diff.data ? <DiffView diff={diff.data} /> : diff.error ? <ErrorState error={diff.error} onRetry={() => diff.refetch()} /> : <Loading />}</TabsContent>
          <TabsContent value="json" className="flex flex-col gap-3 p-3">
            <JsonEditor value={bench.steps} onChange={(next) => Array.isArray(next) && bench.onSteps(next)} height={340} ariaLabel="Golden solution JSON" />
            <p className="text-xs text-muted">
              Each entry is <code className="font-mono">{'{"tool_name": "…", "arguments": {…}}'}</code>. A value that an earlier step returned is written as <code className="font-mono">{"${steps.0.data.id}"}</code>; steps count from 0.
            </p>
            {extra}
          </TabsContent>
        </Tabs>
        <StepList bench={bench} tools={tools} />
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------------------------- recorded steps
function StepList({ bench, tools }: { bench: Workbench; tools: ToolInfo[] }) {
  const [editing, setEditing] = React.useState<number | null>(null);
  const { steps } = bench;

  const remove = (index: number) => {
    const users = dependants(steps, index);
    const next = rearrange(steps, steps.map((_, position) => position).filter((position) => position !== index));
    if (next) bench.onSteps(next);
    else toast.error(`Step ${users.map((position) => position + 1).join(" and ")} uses the result of step ${index + 1}. Remove or change it first.`);
  };
  const move = (from: number, to: number) => {
    const next = rearrange(steps, moved(steps.length, from, to));
    if (next) bench.onSteps(next);
    else toast.error("A step cannot come before the step whose result it uses.");
  };

  return (
    <div className="rounded-md border border-border xl:sticky xl:top-3" data-testid="solution-steps">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-3 py-2">
        <p className="text-[13px] font-medium">
          Golden solution <span className="font-normal text-muted">· {steps.length === 0 ? "no steps yet" : `${steps.length} step${steps.length === 1 ? "" : "s"}`}</span>
        </p>
        {steps.length > 0 && (
          <Button
            size="sm"
            variant="ghost"
            title="Remove every step and go back to the untouched database"
            onClick={() => {
              bench.onSteps([]);
              if (bench.copy) bench.reset();
            }}
          >
            <Trash2 /> Clear
          </Button>
        )}
      </div>
      <div className="border-b border-border px-3 py-2">
        <label className="flex items-center gap-2 text-xs text-muted">
          <span className="shrink-0">Record</span>
          <Select aria-label="Which calls become steps" className="h-7 text-xs" value={bench.mode} onChange={(event) => bench.setMode(event.target.value as RecordMode)}>
            <option value="all">every successful call</option>
            <option value="changes">only calls that change data</option>
            <option value="off">nothing — just trying things out</option>
          </Select>
        </label>
      </div>
      {steps.length === 0 ? (
        <p className="px-3 py-6 text-center text-xs text-muted">Successful tool calls appear here in order. Refused calls are never recorded.</p>
      ) : (
        <ol className="scroll-thin max-h-[560px] divide-y divide-border overflow-y-auto">
          {steps.map((step, index) => (
            <StepCard
              key={index}
              index={index}
              step={step}
              run={bench.runs[index]}
              known={bench.isTool(step.tool_name)}
              changesData={bench.changesData(step.tool_name)}
              onEdit={() => setEditing(index)}
              onRemove={() => remove(index)}
              onUp={index > 0 ? () => move(index, index - 1) : undefined}
              onDown={index < steps.length - 1 ? () => move(index, index + 1) : undefined}
            />
          ))}
        </ol>
      )}
      {editing !== null && steps[editing] && (
        <StepEditor
          key={editing}
          index={editing}
          step={steps[editing]}
          tool={tools.find((tool) => tool.name === steps[editing].tool_name)}
          onClose={() => setEditing(null)}
          onSave={(step) => {
            bench.onSteps(steps.map((item, position) => (position === editing ? step : item)));
            setEditing(null);
          }}
        />
      )}
    </div>
  );
}

function StepCard({ index, step, run, known, changesData, onEdit, onRemove, onUp, onDown }: { index: number; step: SolutionStep; run?: StepRun; known: boolean; changesData: boolean; onEdit: () => void; onRemove: () => void; onUp?: () => void; onDown?: () => void }) {
  const [open, setOpen] = React.useState(false);
  const uses = referencedSteps(step.arguments);
  const refused = run?.status === "error";
  return (
    <li className={cn("px-3 py-2", refused && "bg-danger-soft")} data-testid="solution-step">
      <button type="button" className="flex w-full min-w-0 items-center gap-1.5 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? <ChevronDown className="size-3.5 shrink-0 text-muted" /> : <ChevronRight className="size-3.5 shrink-0 text-muted" />}
        <span className="tabular w-4 shrink-0 text-right text-xs text-subtle">{index + 1}</span>
        <span className="truncate font-mono text-[12px] font-medium">{step.tool_name}</span>
      </button>
      <div className="flex items-center gap-1.5 pl-9 text-[11px] text-muted">
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
          {!known ? <Badge tone="danger">not a tool of this gym</Badge> : changesData ? <Badge tone="warning">changes data</Badge> : <Badge tone="neutral">look-up</Badge>}
          {run?.status === "ok" && <span className="text-success">ok{run.duration_ms ? ` · ${duration(run.duration_ms)}` : ""}</span>}
          {refused && <span className="text-danger">{run.error_code ?? "refused"}</span>}
          {run?.status === "not_run" && <span>not run</span>}
          {!run && <span>not run since the last edit</span>}
          {uses.length > 0 && <span>uses step {uses.map((source) => source + 1).join(", ")}</span>}
        </div>
        <span className="-mr-1.5 flex shrink-0">
          <Button size="icon" variant="ghost" aria-label={`Move step ${index + 1} up`} disabled={!onUp} onClick={onUp}>
            <ArrowUp />
          </Button>
          <Button size="icon" variant="ghost" aria-label={`Move step ${index + 1} down`} disabled={!onDown} onClick={onDown}>
            <ArrowDown />
          </Button>
          <Button size="icon" variant="ghost" aria-label={`Edit step ${index + 1}`} onClick={onEdit}>
            <Pencil />
          </Button>
          <Button size="icon" variant="ghost" aria-label={`Remove step ${index + 1}`} onClick={onRemove}>
            <Trash2 />
          </Button>
        </span>
      </div>
      {!open && <p className="truncate pl-9 font-mono text-[11px] text-subtle">{JSON.stringify(step.arguments)}</p>}
      {refused && <p className="mt-1 pl-9 text-xs text-danger">{run.message}</p>}
      {open && (
        <div className="mt-1.5 flex flex-col gap-1.5">
          <JsonPanel label="Arguments" value={step.arguments} defaultOpen maxHeight={220} />
          {run?.result !== undefined && <JsonPanel label="Result" value={run.result} maxHeight={260} tone={refused ? "danger" : undefined} />}
        </div>
      )}
    </li>
  );
}

function StepEditor({ index, step, tool, onClose, onSave }: { index: number; step: SolutionStep; tool?: ToolInfo; onClose: () => void; onSave: (step: SolutionStep) => void }) {
  const [args, setArgs] = React.useState<any>(step.arguments);
  const valid = args && typeof args === "object" && !Array.isArray(args);
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={`Step ${index + 1}: ${step.tool_name}`}
      description="Change the arguments. Replay the solution afterwards to see whether it still works."
      size="lg"
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" disabled={!valid} onClick={() => onSave({ ...step, arguments: args })}>
            Apply
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <JsonEditor value={step.arguments} onChange={setArgs} schema={tool?.input_schema} height={240} ariaLabel={`Arguments of step ${index + 1}`} />
        {tool && <ToolSchema tool={tool} />}
      </div>
    </Dialog>
  );
}
