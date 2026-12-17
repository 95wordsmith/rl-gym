"use client";

import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, FlaskConical, Lightbulb, ShieldCheck, XCircle } from "lucide-react";
import * as React from "react";

import { api } from "@/lib/api";
import { setupKey } from "@/lib/solution";
import { cn } from "@/lib/utils";

import { Empty, InlineError, JsonPanel, Notice } from "./common";
import { Dialog } from "./ui/overlay";
import { Badge, Button, Checkbox, Select } from "./ui/primitives";
import { ValidationReport } from "./validation-report";
import type { VerifierTrials } from "./verifier-editor";
import type { Workbench } from "./workbench";

type Against = "solution" | "copy";

/** Runs the verifiers of the unsaved task and remembers what each one said, until something it depends on changes. */
export function useVerifierTrials(definition: any, bench: Workbench) {
  const [against, setAgainst] = React.useState<Against>("solution");
  const [results, setResults] = React.useState<Record<string, { entry: any; verifier: string; context: string }>>({});
  const [whole, setWhole] = React.useState<{ task: any; against: Against; key: string } | null>(null);
  const target: Against = against === "copy" && bench.copy ? "copy" : "solution";
  const context = JSON.stringify(target === "copy" ? ["copy", bench.copy?.id, bench.revision] : ["solution", setupKey(definition), bench.steps]);
  const wholeKey = JSON.stringify([context, definition.verifiers, definition.success_criteria]);

  const trial = useMutation({
    mutationFn: ({ id }: { id: string | null; context: string; wholeKey: string }) =>
      api("/tasks/workbench/verifiers", { body: { definition, verifier_ids: id === null ? null : [id], instance_id: target === "copy" ? bench.copy?.id : null } }),
    onSuccess: (data, sent) => {
      const verifiers: any[] = definition.verifiers ?? [];
      setResults((current) => ({ ...current, ...Object.fromEntries(data.results.map((entry: any) => [entry.id, { entry, verifier: JSON.stringify(verifiers[entry.index]), context: sent.context }])) }));
      if (sent.id === null) setWhole({ task: data.task, against: target, key: sent.wholeKey });
    },
  });
  const trials: VerifierTrials = {
    run: (id) => trial.mutate({ id, context, wholeKey }),
    running: trial.isPending ? (trial.variables?.id ?? "*") : null,
    resultOf: (verifier) => {
      const found = results[verifier.id];
      return found ? { entry: found.entry, stale: found.context !== context || found.verifier !== JSON.stringify(verifier) } : null;
    },
  };
  return { against: target, setAgainst, trials, runAll: () => trial.mutate({ id: null, context, wholeKey }), runningAll: trial.isPending && trial.variables?.id === null, error: trial.error, whole: whole && whole.key === wholeKey ? whole : null };
}

type Trials = ReturnType<typeof useVerifierTrials>;

export function TrialControls({ trial, bench, count, onSuggest, suggesting }: { trial: Trials; bench: Workbench; count: number; onSuggest: () => void; suggesting: boolean }) {
  return (
    <span className="flex flex-wrap items-center gap-2">
      <Button size="sm" onClick={onSuggest} loading={suggesting} disabled={bench.steps.length === 0} title={bench.steps.length === 0 ? "Record the golden solution first" : "Describe the changes the golden solution makes as verifiers"}>
        <Lightbulb /> Suggest from the solution
      </Button>
      <Select aria-label="What the verifiers are tried on" className="h-7 w-64 text-xs" value={trial.against} onChange={(event) => trial.setAgainst(event.target.value as Against)}>
        <option value="solution">before and after the golden solution</option>
        <option value="copy" disabled={!bench.copy}>
          on the working copy as it is now
        </option>
      </Select>
      <Button size="sm" variant="primary" onClick={trial.runAll} loading={trial.runningAll} disabled={count === 0 || trial.trials.running !== null}>
        <FlaskConical /> Run all verifiers
      </Button>
    </span>
  );
}

/** What all verifiers together would decide. */
export function TrialSummary({ trial }: { trial: Trials }) {
  const task = trial.whole?.task;
  if (!task) return <InlineError error={trial.error} />;
  if (trial.whole?.against === "copy") {
    return (
      <Notice tone={task.now?.success ? "success" : "warning"}>
        Taken together, the verifiers {task.now?.success ? "accept" : "reject"} the working copy as it is now (reward {task.now?.terminal_reward}).
      </Notice>
    );
  }
  const good = task.before && !task.before.success && task.after?.success;
  return (
    <div data-testid="trial-summary" data-good={!!good}>
      <Notice tone={good ? "success" : "warning"}>
        {good
          ? `Taken together, the verifiers reject the untouched database and accept the golden solution (reward ${task.after.terminal_reward}).`
          : [task.before?.success ? "Taken together, the verifiers accept the untouched database: an agent that does nothing would succeed." : null, task.after ? (task.after.success ? null : "Taken together, the verifiers reject the golden solution.") : "There is no finished golden solution to compare with."].filter(Boolean).join(" ")}
      </Notice>
    </div>
  );
}

/** Verifiers read off the golden solution's changes, to be looked through before they are added. */
export function useSuggestion(definition: any, onAdd: (verifiers: any[]) => void) {
  const [chosen, setChosen] = React.useState<string[]>([]);
  const suggestion = useMutation({
    mutationFn: () => api("/tasks/workbench/suggestion", { body: { definition } }),
    onSuccess: (data) => setChosen(data.verifiers.map((verifier: any) => verifier.id)),
  });
  const existing = new Set((definition.verifiers ?? []).map((verifier: any) => verifier.id));
  const verifiers: any[] = suggestion.data?.verifiers ?? [];
  const add = () => {
    const picked = verifiers.filter((verifier) => chosen.includes(verifier.id));
    const replaced = new Map(picked.map((verifier) => [verifier.id, verifier]));
    onAdd([...(definition.verifiers ?? []).map((verifier: any) => replaced.get(verifier.id) ?? verifier), ...picked.filter((verifier) => !existing.has(verifier.id))]);
    suggestion.reset();
  };
  const dialog = (
    <Dialog
      open={suggestion.isSuccess || suggestion.isError}
      onOpenChange={(open) => !open && suggestion.reset()}
      title="Verifiers suggested by the golden solution"
      description="Read off the changes the solution makes. Time stamps, generated ids and free text are left out, because another correct solution would have different ones. Look them through: they are a starting point."
      size="lg"
      footer={
        <>
          <Button onClick={() => suggestion.reset()}>Cancel</Button>
          <Button variant="primary" disabled={chosen.length === 0} onClick={add}>
            Add {chosen.length || ""} verifier{chosen.length === 1 ? "" : "s"}
          </Button>
        </>
      }
    >
      <InlineError error={suggestion.error} />
      {suggestion.data && verifiers.length === 0 && <Empty title="Nothing to suggest" description="The golden solution neither changes nor looks up anything." />}
      <div className="flex flex-col gap-3">
        {verifiers.map((verifier) => (
          <div key={verifier.id} className="flex flex-col gap-1.5 rounded-md border border-border p-2.5">
            <Checkbox
              checked={chosen.includes(verifier.id)}
              onChange={(checked) => setChosen(checked ? [...chosen, verifier.id] : chosen.filter((id) => id !== verifier.id))}
              label={
                <span className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[12.5px] font-medium">{verifier.id}</span>
                  {existing.has(verifier.id) && <Badge tone="warning">replaces the present one</Badge>}
                  <span className="text-xs text-muted">{verifier.description}</span>
                </span>
              }
            />
            <JsonPanel label={verifier.expected_changes?.length ? "Must happen" : verifier.allowed_changes ? "May change (everything else is collateral damage)" : "Expects"} value={verifier.expected_changes?.length ? verifier.expected_changes : (verifier.allowed_changes ?? { tool_name: verifier.tool_name, arguments_match: verifier.arguments_match })} defaultOpen maxHeight={240} />
          </div>
        ))}
      </div>
    </Dialog>
  );
  return { suggest: () => suggestion.mutate(), pending: suggestion.isPending, dialog };
}

/** The complete validation, carried out on what is in the form right now. */
export function useTaskCheck(definition: any) {
  const key = JSON.stringify(definition);
  const [checked, setChecked] = React.useState<{ key: string; report: any } | null>(null);
  const check = useMutation({
    mutationFn: () => api("/tasks/workbench/check", { body: { definition } }),
    onMutate: () => key,
    onSuccess: (report, _, sentKey) => setChecked({ key: sentKey, report }),
  });
  const current = checked?.key === key;
  const problems = (checked?.report.checks ?? []).filter((item: any) => item.blocking && item.status !== "pass").length;
  const state: "never" | "outdated" | "passed" | "failed" = !checked ? "never" : !current ? "outdated" : checked.report.valid ? "passed" : "failed";
  return { run: () => check.mutate(), pending: check.isPending, error: check.error, report: checked?.report ?? null, state, problems };
}

type TaskCheck = ReturnType<typeof useTaskCheck>;

export function CheckPanel({ check }: { check: TaskCheck }) {
  return (
    <>
      <InlineError error={check.error} />
      {check.report ? (
        <div className={cn("rounded-md border border-border", check.state === "outdated" && "opacity-60")}>
          {check.state === "outdated" && <p className="border-b border-border px-3.5 py-2 text-xs text-warning">The task was changed since this check. Run it again.</p>}
          <ValidationReport report={check.report} />
        </div>
      ) : (
        <p className="text-xs text-muted">
          Three rehearsals with the real agent loop, each on its own copy of the database: the golden solution must reach reward 1.0, doing nothing must fail, and a second pass must give the same result. A hint is shown when the prompt gives away values the agent should look up.
        </p>
      )}
    </>
  );
}

export function CheckStatus({ check }: { check: TaskCheck }) {
  const looks = {
    never: { icon: ShieldCheck, color: "text-muted", text: "Not checked yet" },
    outdated: { icon: ShieldCheck, color: "text-warning", text: "Changed since the last check" },
    passed: { icon: CheckCircle2, color: "text-success", text: "All checks passed" },
    failed: { icon: XCircle, color: "text-danger", text: `${check.problems} check${check.problems === 1 ? "" : "s"} failed` },
  }[check.state];
  return (
    <a href="#section-J" className={cn("flex items-center gap-1.5 text-xs hover:underline", looks.color)} data-testid="check-status" data-state={check.state}>
      <looks.icon className="size-3.5" /> {looks.text}
    </a>
  );
}
