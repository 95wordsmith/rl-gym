"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Eye, Play, Save, Search, ShieldCheck, XCircle } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { api, errorMessage, fieldErrors } from "@/lib/api";
import { cn, dateTime, num, relativeTime } from "@/lib/utils";

import { CodeBlock, InlineError, JsonPanel, Notice, ScriptedBadge } from "./common";
import { InitialStatePicker, PrincipalFields, ToolPolicyPicker } from "./environment-fields";
import { ListInput } from "./list-input";
import { SystemMessageEditor } from "./system-message";
import { CheckPanel, CheckStatus, TrialControls, TrialSummary, useSuggestion, useTaskCheck, useVerifierTrials } from "./task-trials";
import { Dialog } from "./ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Checkbox, Field, Input, Select, Switch, Textarea } from "./ui/primitives";
import { VerifierList } from "./verifier-editor";
import { SolutionWorkbench, useWorkbench } from "./workbench";

export function emptyDefinition(): any {
  return {
    name: "",
    description: "",
    category: "",
    difficulty: "medium",
    tags: [],
    benchmark: null,
    gym: { id: "", version: null },
    system_message: "",
    system_message_template_id: null,
    user_prompt: "",
    initial_state: { type: "gym_default" },
    acting_principal_override: null,
    episode: { seed: 0, initial_time: null },
    limits: { max_steps: 20, max_tool_calls: 30, max_seconds: 600, max_tokens: 200000 },
    tool_policy: { allow_writes: true, allowed_tools: null, denied_tools: [], write_block_mode: "block" },
    retry_policy: { model_retries: 2, backoff: "exponential", base_delay_seconds: 1, max_delay_seconds: 30 },
    stop_on_completion: true,
    reward: { shaping: { enabled: false, invalid_args: -0.01, tool_error: -0.01, forbidden_action: -0.05, collateral_damage: -0.1 } },
    sampling: { temperature: null, max_output_tokens: null },
    verifiers: [],
    success_criteria: { mode: "all_required", threshold: null },
    oracle_solution: [],
    collateral_check_waived: false,
  };
}

function SectionCard({ letter, title, description, children, actions }: { letter: string; title: string; description?: string; children: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <Card id={`section-${letter}`}>
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            <span className="flex size-5 items-center justify-center rounded bg-surface-2 text-[11px] font-semibold text-muted">{letter}</span>
            {title}
          </span>
        }
        description={description}
        actions={actions}
      />
      <CardBody className="flex flex-col gap-3">{children}</CardBody>
    </Card>
  );
}

const numberOrNull = (value: string) => (value.trim() === "" ? null : Number(value));

interface Draft {
  definition: any;
  modelId: string | null;
  savedAt: string;
}

/**
 * Keeps unsaved work in this browser, so a closed tab or a reload does not lose a recorded solution. A draft is
 * offered, never loaded by itself.
 */
function useDraft(key: string, initial: any, current: { definition: any; modelId: string | null }) {
  const start = React.useRef(JSON.stringify(initial));
  const [found, setFound] = React.useState<Draft | null>(null);
  React.useEffect(() => {
    try {
      const stored: Draft | null = JSON.parse(window.localStorage.getItem(key) ?? "null");
      // eslint-disable-next-line react-hooks/set-state-in-effect -- local storage exists only in the browser
      if (stored?.definition && JSON.stringify(stored.definition) !== start.current) setFound(stored);
    } catch {
      window.localStorage.removeItem(key);
    }
  }, [key]);
  const text = JSON.stringify(current.definition);
  React.useEffect(() => {
    if (text === start.current) return;
    const timer = window.setTimeout(() => {
      try {
        window.localStorage.setItem(key, JSON.stringify({ definition: JSON.parse(text), modelId: current.modelId, savedAt: new Date().toISOString() }));
      } catch {
        // A full or blocked storage only means there is no draft.
      }
    }, 600);
    return () => window.clearTimeout(timer);
  }, [key, text, current.modelId]);
  return {
    found,
    dismiss: () => setFound(null),
    discard: () => {
      window.localStorage.removeItem(key);
      setFound(null);
    },
  };
}

export function TaskForm({ initial, taskId, initialModelId }: { initial: any; taskId?: string; initialModelId?: string | null }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [definition, setDefinition] = React.useState<any>(initial);
  const [modelId, setModelId] = React.useState<string | null>(initialModelId ?? null);
  const [modelSearch, setModelSearch] = React.useState("");
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const [failure, setFailure] = React.useState<unknown>(null);
  const [preview, setPreview] = React.useState<any>(null);
  const [templateName, setTemplateName] = React.useState("");
  const draft = useDraft(`rlgym.task-draft.${taskId ?? "new"}`, initial, { definition, modelId });

  const set = (patch: any) => setDefinition((current: any) => ({ ...current, ...patch }));
  const setIn = (key: string, patch: any) => setDefinition((current: any) => ({ ...current, [key]: { ...current[key], ...patch } }));
  const gymId: string = definition.gym?.id ?? "";

  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const gym = useQuery({ queryKey: ["gym", gymId], queryFn: () => api(`/gyms/${gymId}`), enabled: !!gymId });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });
  const templates = useQuery({ queryKey: ["templates"], queryFn: () => api("/templates") });
  const instances = useQuery({ queryKey: ["envs"], queryFn: () => api("/envs"), enabled: !!gymId });

  /** A new gym brings its own default system message, unless the current text was written by hand. */
  const chooseGym = async (id: string) => {
    const previousDefault: string | undefined = gym.data?.system_message?.content;
    const untouched = (text: string) => !text.trim() || text === previousDefault;
    setDefinition((current: any) => ({
      ...current,
      gym: { id, version: null },
      tool_policy: { ...current.tool_policy, allowed_tools: null, denied_tools: [] },
      initial_state: { type: "gym_default" },
      acting_principal_override: null,
    }));
    if (!id) return;
    const detail = await queryClient.fetchQuery({ queryKey: ["gym", id], queryFn: () => api(`/gyms/${id}`) }).catch(() => null);
    if (!detail) return;
    setDefinition((current: any) => (current.gym?.id === id && untouched(current.system_message ?? "") ? { ...current, system_message: detail.system_message.content, system_message_template_id: null } : current));
  };

  const toolNames: string[] = (gym.data?.tools ?? []).map((tool: any) => tool.name);
  const tableNames: string[] = (gym.data?.database?.schema?.tables ?? []).map((table: any) => table.name);
  const gymInstances = (instances.data?.items ?? []).filter((instance: any) => instance.gym_id === gymId && instance.status !== "deleted" && instance.kind !== "run");
  const filteredModels = (models.data?.items ?? []).filter((model: any) => `${model.display_name} ${model.provider} ${model.model_identifier}`.toLowerCase().includes(modelSearch.toLowerCase()));

  const testModel = useMutation({
    mutationFn: (id: string) => api(`/models/${id}/test`, { method: "POST" }),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["models"] });
      if (result.ok) toast.success(result.message);
      else toast.error(result.message);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const previewMutation = useMutation({ mutationFn: () => api("/tasks/preview", { body: { definition } }), onSuccess: setPreview, onError: (error) => toast.error(errorMessage(error)) });
  const bench = useWorkbench({ definition, tools: gym.data?.tools ?? [], storageKey: `rlgym.workbench.${taskId ?? "new"}`, onSteps: (oracle_solution) => set({ oracle_solution }) });
  const trial = useVerifierTrials(definition, bench);
  const suggestion = useSuggestion(definition, (verifiers) => set({ verifiers }));
  const check = useTaskCheck(definition);
  const saveTemplate = useMutation({
    mutationFn: () => api("/templates", { body: { name: templateName, content: definition.system_message } }),
    onSuccess: () => {
      toast.success("Template saved");
      setTemplateName("");
      queryClient.invalidateQueries({ queryKey: ["templates"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const loadOracle = useMutation({
    mutationFn: (instanceId: string) => api(`/envs/${instanceId}/trajectory`),
    onSuccess: (data) => {
      set({ oracle_solution: data.oracle_solution });
      toast.success(`Loaded ${data.oracle_solution.length} tool call(s)${data.skipped_failed_calls ? `; ${data.skipped_failed_calls} failed call(s) were left out` : ""}`);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const save = useMutation({
    mutationFn: async (mode: "save" | "run" | "validate") => {
      const body = { definition, default_model_id: modelId, validate_now: mode !== "save" };
      const saved = taskId ? await api(`/tasks/${taskId}`, { method: "PUT", body }) : await api("/tasks", { body });
      if (mode === "run") {
        if (!modelId) throw new Error("Choose a model in section B to run the task.");
        const run = await api("/runs", { body: { task_id: saved.id, model_id: modelId } });
        return { saved, run };
      }
      return { saved, run: null };
    },
    onSuccess: ({ saved, run }, mode) => {
      draft.discard();
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["task", saved.id] });
      toast.success(mode === "validate" ? "Saved. Validation is running." : mode === "run" ? "Saved. The run was queued." : "Task saved");
      router.push(run ? `/runs/${run.id}` : `/tasks/${saved.id}`);
    },
    onError: (error) => {
      setFailure(error);
      setErrors(fieldErrors(error));
      window.scrollTo({ top: 0, behavior: "smooth" });
    },
  });
  const submit = (mode: "save" | "run" | "validate") => {
    setFailure(null);
    setErrors({});
    save.mutate(mode);
  };

  const initialType: string = definition.initial_state?.type ?? "gym_default";
  const seeds: any[] = gym.data?.database?.seeds ?? [];
  const seed = initialType === "seed_database" ? seeds.find((item) => item.id === definition.initial_state.seed_id) : seeds.find((item) => item.default);
  const startLabel = { gym_default: `the gym's default database${seed ? ` (${seed.name || seed.id})` : ""}`, seed_database: `the seed database ${seed?.name || seed?.id || ""}`.trim(), snapshot: "the chosen snapshot", uploaded_database: "the uploaded database", previous_run_final_state: "the final state of the chosen run" }[initialType] ?? "the starting database";
  const shaping = definition.reward?.shaping ?? {};
  const hasCollateralCheck = (definition.verifiers ?? []).some((verifier: any) => verifier.type === "state_diff" && verifier.allowed_changes !== null && verifier.allowed_changes !== undefined);

  return (
    <div className="flex flex-col gap-4">
      <InlineError error={failure} />
      {draft.found && (
        <Notice className="flex flex-wrap items-center gap-2">
          <span>
            This browser kept unsaved work from {dateTime(draft.found.savedAt)}
            {draft.found.definition.name ? `: “${draft.found.definition.name}”` : ""}.
          </span>
          <Button
            size="sm"
            onClick={() => {
              setDefinition(draft.found!.definition);
              setModelId(draft.found!.modelId);
              draft.dismiss();
            }}
          >
            Continue with it
          </Button>
          <Button size="sm" variant="ghost" onClick={draft.discard}>
            Discard
          </Button>
        </Notice>
      )}

      <SectionCard letter="A" title="Task info">
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Name" required error={errors["definition.name"] ?? errors.name}>
            <Input value={definition.name} onChange={(event) => set({ name: event.target.value })} placeholder="Close the duplicate ticket" />
          </Field>
          <Field label="Category">
            <Input value={definition.category ?? ""} onChange={(event) => set({ category: event.target.value })} placeholder="ticket_triage" />
          </Field>
        </div>
        <Field label="Description" hint="For people browsing tasks. The agent never sees it.">
          <Textarea rows={2} value={definition.description ?? ""} onChange={(event) => set({ description: event.target.value })} />
        </Field>
        <div className="grid gap-3 md:grid-cols-3">
          <Field label="Difficulty">
            <Select value={definition.difficulty} onChange={(event) => set({ difficulty: event.target.value })}>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </Select>
          </Field>
          <Field label="Tags" hint="Comma separated">
            <ListInput value={definition.tags ?? []} onChange={(tags) => set({ tags })} />
          </Field>
          <Field label="Benchmark / project" hint="Optional. Benchmarks only run validated tasks.">
            <Input value={definition.benchmark ?? ""} onChange={(event) => set({ benchmark: event.target.value || null })} />
          </Field>
        </div>
      </SectionCard>

      <SectionCard letter="B" title="Agent" description="The default model for this task. Any model can be chosen again when a run or a batch is started.">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-2 size-4 text-subtle" />
          <Input aria-label="Search models" className="pl-8" placeholder="Search by name, provider or model id…" value={modelSearch} onChange={(event) => setModelSearch(event.target.value)} />
        </div>
        {filteredModels.length === 0 ? (
          <p className="text-xs text-muted">
            No models match.{" "}
            <Link href="/models" className="text-accent hover:underline">
              Register a model
            </Link>
          </p>
        ) : (
          <ul className="scroll-thin max-h-64 divide-y divide-border overflow-y-auto rounded-md border border-border">
            {filteredModels.map((model: any) => {
              const test = model.last_test;
              return (
                <li key={model.id} className={cn("flex items-center gap-3 px-3 py-2", modelId === model.id && "bg-accent-soft")}>
                  <input type="radio" name="model" className="accent-[var(--accent)]" aria-label={`Use ${model.display_name}`} checked={modelId === model.id} onChange={() => setModelId(model.id)} disabled={!model.enabled} />
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-1.5">
                      <span className="truncate font-medium">{model.display_name}</span>
                      {model.is_scripted && <ScriptedBadge />}
                      {!model.enabled && <Badge tone="neutral">disabled</Badge>}
                    </p>
                    <p className="truncate text-xs text-muted">
                      {model.provider} · <span className="font-mono">{model.model_identifier}</span> · tools: {model.tool_mode}
                      {model.temperature !== null && ` · temperature ${model.temperature}`}
                      {model.context_window ? ` · ${num(model.context_window)} ctx` : ""}
                    </p>
                  </div>
                  <span className="flex shrink-0 items-center gap-1.5 text-xs">
                    {test ? (
                      <span className={cn("flex items-center gap-1", test.ok ? "text-success" : "text-danger")} title={test.message}>
                        {test.ok ? <CheckCircle2 className="size-3.5" /> : <XCircle className="size-3.5" />}
                        {test.ok ? "connected" : "unreachable"} · {relativeTime(test.checked_at)}
                      </span>
                    ) : (
                      <span className="text-subtle">not tested</span>
                    )}
                    <Button size="sm" variant="ghost" loading={testModel.isPending && testModel.variables === model.id} onClick={() => testModel.mutate(model.id)}>
                      Test now
                    </Button>
                  </span>
                </li>
              );
            })}
          </ul>
        )}
        {modelId && (
          <button type="button" className="self-start text-xs text-muted hover:underline" onClick={() => setModelId(null)}>
            Clear default model
          </button>
        )}
      </SectionCard>

      <SectionCard letter="C" title="Gym" description="The environment the agent works in. Only this gym's tools are available to the task.">
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Gym" required error={errors["definition.gym"] ?? errors.gym}>
            <Select
              value={gymId}
              onChange={(event) => chooseGym(event.target.value)}
              disabled={!!taskId && !!gymId}
            >
              <option value="">Choose a gym…</option>
              {(gyms.data?.items ?? []).filter((item: any) => item.active_version).map((item: any) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Version" hint="Empty = the active version when the task is saved.">
            <Select value={definition.gym?.version ?? ""} onChange={(event) => set({ gym: { id: gymId, version: event.target.value || null } })} disabled={!gym.data}>
              <option value="">Active version{gym.data ? ` (${gym.data.active_version})` : ""}</option>
              {(gym.data?.versions ?? []).filter((version: any) => ["active", "archived"].includes(version.status)).map((version: any) => (
                <option key={version.version} value={version.version}>
                  {version.version} · {version.status}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        {gym.data && (
          <div className="rounded-md border border-border bg-surface p-3 text-[13px]">
            <p className="flex flex-wrap items-center gap-2">
              <Link href={`/gyms/${gym.data.id}`} className="font-medium hover:underline">
                {gym.data.name}
              </Link>
              <Badge tone="success">{gym.data.status}</Badge>
              <Badge tone="outline">v{gym.data.version}</Badge>
              {!gym.data.trusted && <Badge tone="violet">uploaded · runs in sandbox</Badge>}
            </p>
            <p className="mt-1 text-xs text-muted">{gym.data.description}</p>
            <p className="mt-2 text-xs text-muted">
              Database: {gym.data.database.engine} · {num(gym.data.database.schema?.tables?.length)} tables · {num(gym.data.database.template?.total_rows)} rows · acting as{" "}
              <span className="text-foreground">
                {gym.data.environment.principal?.name ?? gym.data.environment.acting_principal?.user_ref} ({gym.data.environment.principal?.role})
              </span>
            </p>
            <div className="mt-2 flex flex-wrap gap-1">
              {gym.data.tools.map((tool: any) => (
                <span key={tool.name} title={tool.description} className={cn("rounded border px-1.5 py-px font-mono text-[11px]", tool.read_only ? "border-border text-muted" : "border-warning/40 text-warning")}>
                  {tool.name}
                </span>
              ))}
            </div>
            <p className="mt-1 text-[11px] text-subtle">{gym.data.tools.length} tools · outlined in amber = changes state</p>
          </div>
        )}
      </SectionCard>

      <SectionCard
        letter="D"
        title="System message"
        description="The agent's job description. It starts as the gym's default; change whatever this task needs. The gym's environment instructions and the tool list are added automatically."
        actions={
          <Button size="sm" onClick={() => previewMutation.mutate()} loading={previewMutation.isPending} disabled={!gymId}>
            <Eye /> Preview assembled instructions
          </Button>
        }
      >
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Start from a template" className="min-w-56 flex-1">
            <Select
              value=""
              onChange={(event) => {
                const template = (templates.data?.items ?? []).find((item: any) => item.id === event.target.value);
                if (template) set({ system_message: template.content, system_message_template_id: template.id });
              }}
            >
              <option value="">Choose a saved template…</option>
              {(templates.data?.items ?? []).map((template: any) => (
                <option key={template.id} value={template.id}>
                  {template.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Save the current text as a template" className="min-w-56 flex-1">
            <Input value={templateName} onChange={(event) => setTemplateName(event.target.value)} placeholder="Template name" />
          </Field>
          <Button size="sm" disabled={!templateName.trim() || !definition.system_message?.trim()} loading={saveTemplate.isPending} onClick={() => saveTemplate.mutate()}>
            Save as template
          </Button>
        </div>
        <SystemMessageEditor
          value={definition.system_message ?? ""}
          onChange={(system_message) => set({ system_message, system_message_template_id: null })}
          gymName={gym.data?.name}
          gymDefault={gym.data?.system_message?.content}
        />
      </SectionCard>

      <SectionCard letter="E" title="User task prompt" description="The request in natural language, as a user would phrase it. Do not include identifiers the agent is supposed to look up.">
        <Textarea aria-label="User prompt" rows={7} value={definition.user_prompt ?? ""} onChange={(event) => set({ user_prompt: event.target.value })} aria-invalid={!!errors["definition.user_prompt"]} placeholder="A customer wrote in about …" />
        {errors["definition.user_prompt"] && <p className="text-xs text-danger">{errors["definition.user_prompt"]}</p>}
      </SectionCard>

      <SectionCard letter="F" title="Initial state" description="The database every episode of this task starts from. Each run gets its own isolated copy.">
        <InitialStatePicker gym={gym.data} gymId={gymId} value={definition.initial_state} onChange={(initial_state) => set({ initial_state })} error={errors["initial_state.seed_id"] ?? errors["definition.initial_state"]} />
      </SectionCard>

      <SectionCard letter="G" title="Execution">
        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Max steps" hint="Agent turns">
            <Input type="number" min={1} value={definition.limits.max_steps} onChange={(event) => setIn("limits", { max_steps: Number(event.target.value) })} />
          </Field>
          <Field label="Max tool calls">
            <Input type="number" min={0} value={definition.limits.max_tool_calls} onChange={(event) => setIn("limits", { max_tool_calls: Number(event.target.value) })} />
          </Field>
          <Field label="Max time (seconds)">
            <Input type="number" min={1} value={definition.limits.max_seconds} onChange={(event) => setIn("limits", { max_seconds: Number(event.target.value) })} />
          </Field>
          <Field label="Max tokens">
            <Input type="number" min={1} value={definition.limits.max_tokens} onChange={(event) => setIn("limits", { max_tokens: Number(event.target.value) })} />
          </Field>
          <Field label="Temperature" hint="Empty = the model's setting">
            <Input type="number" step={0.1} min={0} max={2} value={definition.sampling?.temperature ?? ""} onChange={(event) => setIn("sampling", { temperature: numberOrNull(event.target.value) })} />
          </Field>
          <Field label="Max output tokens" hint="Empty = the model's setting">
            <Input type="number" min={1} value={definition.sampling?.max_output_tokens ?? ""} onChange={(event) => setIn("sampling", { max_output_tokens: numberOrNull(event.target.value) })} />
          </Field>
          <Field label="Seed">
            <Input type="number" value={definition.episode?.seed ?? 0} onChange={(event) => setIn("episode", { seed: Number(event.target.value) })} />
          </Field>
          <Field label="Frozen start time" hint="ISO 8601; empty = the gym's default">
            <Input value={definition.episode?.initial_time ?? ""} onChange={(event) => setIn("episode", { initial_time: event.target.value || null })} placeholder={gym.data?.environment?.initial_time} />
          </Field>
          <Field label="Model retries" hint="On provider errors">
            <Input type="number" min={0} max={10} value={definition.retry_policy?.model_retries ?? 2} onChange={(event) => setIn("retry_policy", { model_retries: Number(event.target.value) })} />
          </Field>
          <Field label="Retry backoff">
            <Select value={definition.retry_policy?.backoff ?? "exponential"} onChange={(event) => setIn("retry_policy", { backoff: event.target.value })}>
              <option value="exponential">Exponential</option>
              <option value="fixed">Fixed</option>
              <option value="none">None</option>
            </Select>
          </Field>
          <PrincipalFields gymId={gymId} initialState={definition.initial_state} value={definition.acting_principal_override} onChange={(acting_principal_override) => set({ acting_principal_override })} />
        </div>
        <div className="flex flex-wrap gap-x-8 gap-y-2">
          <Switch id="allow-writes" label="Allow state-changing tools" checked={definition.tool_policy.allow_writes} onCheckedChange={(allow_writes) => setIn("tool_policy", { allow_writes })} />
          <Switch id="stop-on-completion" label="Stop when the agent answers without a tool call" checked={definition.stop_on_completion} onCheckedChange={(stop_on_completion) => set({ stop_on_completion })} />
        </div>
        <ToolPolicyPicker tools={toolNames} value={definition.tool_policy} onChange={(patch) => setIn("tool_policy", patch)} />
      </SectionCard>

      <SectionCard
        letter="H"
        title="Golden solution"
        description="Also called the oracle solution. Solve the task yourself on a private copy of its starting database: your successful calls are recorded, and validation replays them and requires reward 1.0. The agent never sees them."
      >
        <SolutionWorkbench
          bench={bench}
          gym={gym.data}
          startLabel={startLabel}
          extra={
            gymInstances.length > 0 && (
              <Field label="Take over the successful calls of a Tool Explorer session" hint="Replaces the steps above.">
                <Select value="" onChange={(event) => event.target.value && loadOracle.mutate(event.target.value)}>
                  <option value="">Choose a session…</option>
                  {gymInstances.map((instance: any) => (
                    <option key={instance.id} value={instance.id}>
                      {instance.label || instance.id} · {instance.kind} · {relativeTime(instance.last_used_at)}
                    </option>
                  ))}
                </Select>
              </Field>
            )
          }
        />
      </SectionCard>

      <SectionCard
        letter="I"
        title="Verifiers"
        description="They decide success from the final database and the calls that were made — never from what the agent says. Run each one as soon as it is written: a good verifier fails on the untouched database and passes after the golden solution."
        actions={<TrialControls trial={trial} bench={bench} count={(definition.verifiers ?? []).length} onSuggest={suggestion.suggest} suggesting={suggestion.pending} />}
      >
        <TrialSummary trial={trial} />
        <VerifierList verifiers={definition.verifiers ?? []} onChange={(verifiers) => set({ verifiers })} context={{ tools: toolNames, tables: tableNames }} trials={trial.trials} />
        {!hasCollateralCheck && (
          <Notice tone="warning">
            No state-diff verifier with an allowed-changes list: side effects on other records would go unnoticed, and validation will not pass unless you waive the check.
            <span className="mt-1 block">
              <Checkbox checked={!!definition.collateral_check_waived} onChange={(collateral_check_waived) => set({ collateral_check_waived })} label="Waive the collateral-damage check for this task" />
            </span>
          </Notice>
        )}
        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Success when">
            <Select value={definition.success_criteria?.mode ?? "all_required"} onChange={(event) => setIn("success_criteria", { mode: event.target.value, threshold: event.target.value === "all_required" ? null : (definition.success_criteria?.threshold ?? 0.8) })}>
              <option value="all_required">All required verifiers pass</option>
              <option value="score_threshold">Weighted score ≥ threshold</option>
              <option value="both">Both</option>
            </Select>
          </Field>
          {definition.success_criteria?.mode !== "all_required" && (
            <Field label="Score threshold (0–1)">
              <Input type="number" step={0.05} min={0} max={1} value={definition.success_criteria?.threshold ?? 0.8} onChange={(event) => setIn("success_criteria", { threshold: Number(event.target.value) })} />
            </Field>
          )}
        </div>
        <div className="rounded-md border border-border p-3">
          <Switch id="shaping" label="Reward shaping (penalties during the episode; the terminal reward is unaffected)" checked={!!shaping.enabled} onCheckedChange={(enabled) => set({ reward: { shaping: { ...shaping, enabled } } })} />
          {shaping.enabled && (
            <div className="mt-3 grid gap-3 md:grid-cols-4">
              {[
                ["invalid_args", "Invalid arguments"],
                ["tool_error", "Tool error"],
                ["forbidden_action", "Forbidden action"],
                ["collateral_damage", "Collateral damage"],
              ].map(([key, label]) => (
                <Field key={key} label={label}>
                  <Input type="number" step={0.01} max={0} value={shaping[key] ?? 0} onChange={(event) => set({ reward: { shaping: { ...shaping, [key]: Number(event.target.value) } } })} />
                </Field>
              ))}
            </div>
          )}
        </div>
      </SectionCard>

      <SectionCard
        letter="J"
        title="Check the whole task"
        description="The complete validation, carried out on what is in the form right now. Nothing is saved and no model is called."
        actions={
          <Button size="sm" variant="primary" onClick={check.run} loading={check.pending} disabled={!gymId}>
            <ShieldCheck /> Check everything
          </Button>
        }
      >
        <CheckPanel check={check} />
      </SectionCard>

      <div className="sticky bottom-0 z-10 -mx-4 flex flex-wrap items-center justify-end gap-2 border-t border-border bg-background/95 px-4 py-2.5 backdrop-blur lg:-mx-6 lg:px-6">
        <span className="mr-auto">
          <CheckStatus check={check} />
        </span>
        <Button onClick={() => submit("save")} loading={save.isPending && save.variables === "save"}>
          <Save /> Save task
        </Button>
        <Button onClick={() => submit("validate")} loading={save.isPending && save.variables === "validate"}>
          <ShieldCheck /> Save and validate
        </Button>
        <Button variant="primary" onClick={() => submit("run")} loading={save.isPending && save.variables === "run"} disabled={!modelId} title={modelId ? undefined : "Choose a model in section B"}>
          <Play /> Save and run
        </Button>
      </div>

      <Dialog open={!!preview} onOpenChange={(open) => !open && setPreview(null)} title="Assembled instructions" description="Exactly what the model receives at the start of an episode." size="xl">
        {preview && (
          <div className="flex flex-col gap-3">
            <p className="text-xs text-muted">
              Acting as {preview.principal?.name ?? preview.principal?.user_id} ({preview.principal?.role}) · environment time {preview.current_time} · {preview.gym.id}@{preview.gym.version}
            </p>
            <div>
              <p className="mb-1 text-xs font-medium text-muted">System message</p>
              <CodeBlock maxHeight={320}>{preview.system_message}</CodeBlock>
            </div>
            <div>
              <p className="mb-1 text-xs font-medium text-muted">User prompt</p>
              <CodeBlock maxHeight={200}>{preview.user_prompt}</CodeBlock>
            </div>
            <div>
              <p className="mb-1 text-xs font-medium text-muted">Tools ({preview.tools.length})</p>
              <div className="flex flex-col gap-1.5">
                {preview.tools.map((tool: any) => (
                  <JsonPanel key={tool.name} label={tool.name} value={tool} />
                ))}
              </div>
            </div>
          </div>
        )}
      </Dialog>

      {suggestion.dialog}
    </div>
  );
}
