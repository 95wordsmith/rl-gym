"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { CodeEditor } from "@/components/code-editor";
import { Empty, InlineError, Notice, PageHeader, QueryState } from "@/components/common";
import { Markdown } from "@/components/markdown";
import { ProjectSafety } from "@/components/sft/project-safety";
import { TrajectoryTable } from "@/components/sft/trajectory-table";
import { ConfirmDialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Checkbox, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { type RubricItem, rubricId, rubricProblems, type SftFormat, type SftProject, type SftSummary, thinkingFieldProblem } from "@/lib/sft";

type Form = Pick<SftProject, "name" | "description" | "guidelines" | "default_gyms" | "thinking_mode" | "export_format" | "thinking_field"> & {
  default_system_message: string;
  /** In percent, as it is typed. */
  duplicate_percent: string;
  solo_mode: boolean;
  rubric: RubricItem[];
  drafting_enabled: boolean;
  drafting_model: string;
};

/** The share as a fraction, or null when what is typed is not a number from 50 to 100. */
const thresholdOf = (percent: string): number | null => {
  const value = Number(percent);
  return percent.trim() && Number.isFinite(value) && value >= 50 && value <= 100 ? value / 100 : null;
};

const formOf = (project: SftProject): Form => ({
  name: project.name,
  description: project.description,
  guidelines: project.guidelines,
  default_gyms: project.default_gyms,
  default_system_message: project.default_system_message ?? "",
  thinking_mode: project.thinking_mode,
  export_format: project.export_format,
  thinking_field: project.thinking_field,
  duplicate_percent: String(Math.round(project.duplicate_threshold * 100)),
  solo_mode: !!project.review_policy?.solo_mode,
  rubric: project.rubric ?? [],
  drafting_enabled: project.drafting.enabled,
  drafting_model: project.drafting.model_id ?? "",
});

function ProjectSettings({ project }: { project: SftProject }) {
  const queryClient = useQueryClient();
  const [form, setForm] = React.useState<Form>(() => formOf(project));
  const [preview, setPreview] = React.useState(false);
  const set = (patch: Partial<Form>) => setForm((current) => ({ ...current, ...patch }));
  const gyms = useQuery({ queryKey: ["sft-catalog-gyms"], queryFn: () => api("/sft/catalog/gyms") });
  // The list of models is the platform's; only who manages the project chooses from it.
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models"), enabled: project.can_manage });
  // The scripted provider only replays golden solutions: it cannot write a draft.
  const writers: any[] = (models.data?.items ?? []).filter((item: any) => !item.is_scripted && item.enabled);
  const dirty = JSON.stringify(form) !== JSON.stringify(formOf(project));
  const save = useMutation({
    mutationFn: () => {
      const { duplicate_percent, solo_mode, rubric, drafting_enabled, drafting_model, ...rest } = form;
      const body: Record<string, unknown> = {
        ...rest,
        duplicate_threshold: thresholdOf(duplicate_percent),
        review_policy: { solo_mode },
        drafting: { enabled: drafting_enabled, model_id: drafting_model || null },
        rubric: rubric.map((item) => ({ ...item, label: item.label.trim(), description: (item.description ?? "").trim() })),
      };
      if (project.thinking_locked) delete body.thinking_mode;
      return api<SftProject>(`/sft/projects/${project.id}`, { method: "PATCH", body });
    },
    onSuccess: (saved) => {
      queryClient.setQueryData(["sft-project", project.id], saved);
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
      setForm(formOf(saved));
      toast.success("Project saved");
    },
  });
  const readOnly = !project.can_manage;
  const fieldProblem = thinkingFieldProblem(form.thinking_field);
  const threshold = thresholdOf(form.duplicate_percent);
  const rubricIssues = rubricProblems(form.rubric);
  const criterion = (index: number, patch: Partial<RubricItem>) => set({ rubric: form.rubric.map((item, at) => (at === index ? { ...item, ...patch } : item)) });

  return (
    <div className="flex flex-col gap-4">
      {readOnly && <Notice>Only the person who created this project, or an administrator, can change it.</Notice>}
      <Card>
        <CardHeader title="About" />
        <CardBody className="flex flex-col gap-3">
          <Field label="Name" required>
            <Input aria-label="Project name" value={form.name} maxLength={200} disabled={readOnly} onChange={(event) => set({ name: event.target.value })} />
          </Field>
          <Field label="Description">
            <Textarea rows={2} value={form.description} disabled={readOnly} onChange={(event) => set({ description: event.target.value })} />
          </Field>
          <Checkbox
            checked={form.thinking_mode}
            disabled={readOnly || project.thinking_locked}
            onChange={(thinking_mode) => set({ thinking_mode })}
            label={
              <span>
                <span className="font-medium">Thinking mode</span>
                <span className="block text-xs text-muted" data-testid="sft-thinking-note">
                  {project.thinking_locked
                    ? `Fixed: this project has trajectories that were written ${project.thinking_mode ? "with" : "without"} thinking.`
                    : "Every assistant turn carries a thinking text written by the author. Can be changed until the first trajectory exists."}
                </span>
              </span>
            }
          />
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Guidelines"
          description="Markdown. Shown beside the editor while a trajectory is written."
          actions={
            <Button size="sm" onClick={() => setPreview(!preview)}>
              {preview ? "Edit" : "Preview"}
            </Button>
          }
        />
        <CardBody>
          {preview ? (
            form.guidelines.trim() ? <Markdown source={form.guidelines} /> : <p className="text-xs text-muted">Nothing written yet.</p>
          ) : (
            <CodeEditor language="markdown" height={260} value={form.guidelines} readOnly={readOnly} ariaLabel="Guidelines" onChange={(guidelines) => set({ guidelines })} />
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Defaults for new trajectories" description="Suggestions, not limits: a trajectory can use another gym or another system message." />
        <CardBody className="flex flex-col gap-3">
          <div>
            <p className="mb-1.5 text-xs font-medium text-muted">Gyms of this project</p>
            <div className="grid gap-x-4 gap-y-1 sm:grid-cols-2 lg:grid-cols-3">
              {(gyms.data?.items ?? [])
                .filter((gym: any) => gym.active_version)
                .map((gym: any) => (
                  <Checkbox
                    key={gym.id}
                    label={gym.name}
                    disabled={readOnly}
                    checked={form.default_gyms.includes(gym.id)}
                    onChange={(on) => set({ default_gyms: on ? [...form.default_gyms, gym.id] : form.default_gyms.filter((id) => id !== gym.id) })}
                  />
                ))}
            </div>
          </div>
          <Field label="Default system message" hint="Empty = the task's system message, or else the gym's.">
            <Textarea aria-label="Default system message" rows={5} value={form.default_system_message} disabled={readOnly} onChange={(event) => set({ default_system_message: event.target.value })} />
          </Field>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Export" description="How the conversations of this project are written as training data. Both can still be chosen differently when a line is exported." />
        <CardBody className="grid gap-3 sm:grid-cols-2">
          <Field label="Format">
            <Select aria-label="Export format" value={form.export_format} disabled={readOnly} onChange={(event) => set({ export_format: event.target.value as SftFormat })}>
              <option value="openai">OpenAI-style messages</option>
              <option value="sharegpt">ShareGPT</option>
            </Select>
          </Field>
          <Field
            label="Name of the thinking field"
            hint={form.thinking_mode ? "The key the thinking is written under, to match the chat template of the model to be trained." : "Used only with thinking mode: without it no line has such a key."}
            error={fieldProblem ?? undefined}
          >
            <Input aria-label="Name of the thinking field" className="font-mono" value={form.thinking_field} maxLength={64} disabled={readOnly} onChange={(event) => set({ thinking_field: event.target.value })} />
          </Field>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Checks" description="Used by the duplicate check when a trajectory of this project is checked or handed in." />
        <CardBody>
          <Field
            label="Near-duplicate from (percent of common wording)"
            hint="Two conversations with exactly the same text always fail. From this share on, they get a warning that needs a written reason. A risky example and its harmless twin are not compared."
            error={threshold === null ? "A number from 50 to 100." : undefined}
            className="max-w-sm"
          >
            <Input aria-label="Near-duplicate threshold in percent" inputMode="numeric" value={form.duplicate_percent} disabled={readOnly} onChange={(event) => set({ duplicate_percent: event.target.value })} />
          </Field>
        </CardBody>
      </Card>

      <Card data-testid="sft-project-review">
        <CardHeader title="Review" description="Who may approve, and what a reviewer scores a trajectory against." />
        <CardBody className="flex flex-col gap-4">
          <Checkbox
            checked={form.solo_mode}
            disabled={readOnly}
            onChange={(solo_mode) => set({ solo_mode })}
            label={
              <span>
                <span className="font-medium">Solo mode</span>
                <span className="block text-xs text-muted">
                  For a project with one person. Authors may review their own trajectories, and researchers may review here; such an approval is marked “self-reviewed” and exported that way. Without it, nobody approves their own work.
                </span>
              </span>
            }
          />
          <div className="flex flex-col gap-2">
            <p className="text-xs font-medium text-muted">Rubric</p>
            {form.rubric.length === 0 && <p className="text-xs text-muted">No criteria: a reviewer decides without scores. With criteria, an approval needs every one of them scored.</p>}
            {form.rubric.map((item, index) => (
              <div key={item.id} className="grid gap-2 rounded-md border border-border p-2.5 sm:grid-cols-[minmax(0,1fr)_7rem_auto]" data-testid="sft-rubric-item">
                <Field label="Criterion">
                  <Input aria-label={`Criterion ${index + 1}`} value={item.label} maxLength={200} disabled={readOnly} onChange={(event) => criterion(index, { label: event.target.value })} />
                </Field>
                <Field label="Highest score">
                  <Input aria-label={`Highest score of criterion ${index + 1}`} type="number" min={1} max={100} value={item.max_score} disabled={readOnly} onChange={(event) => criterion(index, { max_score: Number(event.target.value) })} />
                </Field>
                <div className="flex items-end">
                  {!readOnly && (
                    <Button variant="ghost" size="sm" onClick={() => set({ rubric: form.rubric.filter((_, at) => at !== index) })}>
                      Remove
                    </Button>
                  )}
                </div>
                <Field label="What it means" className="sm:col-span-3">
                  <Input aria-label={`Meaning of criterion ${index + 1}`} value={item.description ?? ""} maxLength={2000} disabled={readOnly} onChange={(event) => criterion(index, { description: event.target.value })} />
                </Field>
              </div>
            ))}
            {rubricIssues.length > 0 && <p className="text-xs text-danger">{rubricIssues.join(" ")}</p>}
            {!readOnly && (
              <div>
                <Button
                  size="sm"
                  onClick={() => {
                    const label = `Criterion ${form.rubric.length + 1}`;
                    set({ rubric: [...form.rubric, { id: rubricId(label, form.rubric.map((item) => item.id)), label, description: "", max_score: 5 }] });
                  }}
                >
                  Add a criterion
                </Button>
              </div>
            )}
          </div>
        </CardBody>
      </Card>

      <Card data-testid="sft-project-drafting">
        <CardHeader title="Model-assisted drafting" description="Optional, and off unless you switch it on. A model proposes the next assistant turn; the author accepts, changes or rejects it." />
        <CardBody className="flex flex-col gap-3">
          <Checkbox
            checked={form.drafting_enabled}
            disabled={readOnly}
            onChange={(drafting_enabled) => set({ drafting_enabled })}
            label={
              <span>
                <span className="font-medium">Let authors ask a model for a draft</span>
                <span className="block text-xs text-muted">
                  The model is sent what an agent would be sent: the instructions, the tools and the conversation so far, and nothing of the database or the verifiers.
                  {form.thinking_mode ? " In this project it is also asked to write the thinking, as text for training." : ""} Its tool calls run only after the author accepts them. Every turn that began as a draft says so, and
                  what the model wrote is kept beside what the author made of it.
                </span>
              </span>
            }
          />
          {readOnly ? (
            <p className="text-xs text-muted">{project.drafting.enabled ? `Drafts are written by ${project.drafting.model_name ?? "a model that no longer exists"}.` : "Drafting is off."}</p>
          ) : (
            <Field
              label="Model that writes the drafts"
              className="max-w-md"
              error={form.drafting_enabled && !form.drafting_model ? "Choose a model." : undefined}
              hint="From the Models page. Each draft is one call to it; a hosted model is billed by its provider."
            >
              <Select aria-label="Model that writes the drafts" value={form.drafting_model} onChange={(event) => set({ drafting_model: event.target.value })}>
                <option value="">Choose a model…</option>
                {form.drafting_model && !writers.some((item) => item.id === form.drafting_model) && <option value={form.drafting_model}>{project.drafting.model_name ?? "A model that no longer exists"} (not usable)</option>}
                {writers.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.display_name}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          {project.drafting.enabled && !project.drafting.usable && <Notice tone="warning">The model this project drafts with was removed or disabled. Choose another one, or switch drafting off.</Notice>}
          {form.drafting_enabled && (
            <Notice tone="warning">
              <span data-testid="sft-drafting-terms">
                Check the terms of the model&apos;s provider before you train another model on its output. Conversations with drafted turns are exported as “model-assisted”, and a dataset that holds them says so.
              </span>
            </Notice>
          )}
        </CardBody>
      </Card>

      {save.error && <InlineError error={save.error} />}
      {!readOnly && (
        <div className="flex items-center gap-3">
          <Button variant="primary" disabled={!dirty || !form.name.trim() || fieldProblem !== null || threshold === null || rubricIssues.length > 0 || (form.drafting_enabled && !form.drafting_model)} loading={save.isPending} onClick={() => save.mutate()}>
            Save project
          </Button>
          {dirty && <span className="text-xs text-muted">There are changes that are not saved.</span>}
        </div>
      )}
    </div>
  );
}

function ProjectView({ project }: { project: SftProject }) {
  const can = useCan();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [confirmDelete, setConfirmDelete] = React.useState(false);
  const trajectories = useQuery<{ items: SftSummary[] }>({ queryKey: ["sft-trajectories", { project: project.id }], queryFn: () => api("/sft/trajectories", { params: { project_id: project.id } }) });
  const archive = useMutation({
    mutationFn: (archived: boolean) => api<SftProject>(`/sft/projects/${project.id}/archive`, { body: { archived } }),
    onSuccess: (saved) => {
      queryClient.setQueryData(["sft-project", project.id], saved);
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const remove = useMutation({
    mutationFn: () => api(`/sft/projects/${project.id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
      router.push("/sft");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const newHref = `/sft/authoring/new?project=${project.id}`;

  return (
    <div>
      <PageHeader
        breadcrumb={[{ label: "SFT projects", href: "/sft" }, { label: project.name }]}
        title={
          <span className="flex items-center gap-2">
            <span className="truncate">{project.name}</span>
            <Badge tone={project.thinking_mode ? "violet" : "outline"}>thinking mode {project.thinking_mode ? "on" : "off"}</Badge>
            {project.archived && <Badge tone="neutral">archived</Badge>}
          </span>
        }
        description={project.description || undefined}
        actions={
          <>
            {project.can_manage && (
              <Button loading={archive.isPending} onClick={() => archive.mutate(!project.archived)}>
                {project.archived ? "Restore" : "Archive"}
              </Button>
            )}
            {project.can_manage && project.trajectories.total === 0 && <Button onClick={() => setConfirmDelete(true)}>Delete</Button>}
            {can.sftWrite && !project.archived && (
              <Button asChild variant="primary">
                <Link href={newHref}>
                  <Plus />
                  New trajectory
                </Link>
              </Button>
            )}
          </>
        }
      />
      <Tabs defaultValue="trajectories">
        <TabsList>
          <TabsTrigger value="trajectories">Trajectories ({project.trajectories.total})</TabsTrigger>
          <TabsTrigger value="safety">Safety</TabsTrigger>
          <TabsTrigger value="settings">Guidelines and settings</TabsTrigger>
        </TabsList>
        <TabsContent value="trajectories">
          <QueryState query={trajectories}>
            {(data) => (
              <Card>
                <TrajectoryTable
                  rows={data.items}
                  showProject={false}
                  empty={<Empty title="No trajectories in this project yet" description={can.sftWrite && !project.archived ? "Start one: choose a gym, write what the user asks, and play the assistant." : undefined} />}
                />
              </Card>
            )}
          </QueryState>
        </TabsContent>
        <TabsContent value="safety">
          <ProjectSafety projectId={project.id} />
        </TabsContent>
        <TabsContent value="settings">
          <ProjectSettings project={project} />
        </TabsContent>
      </Tabs>
      <ConfirmDialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title="Delete this project?"
        description="The project has no trajectories. Its guidelines and settings are removed."
        confirmLabel="Delete project"
        danger
        loading={remove.isPending}
        onConfirm={() => remove.mutate()}
      />
    </div>
  );
}

export default function SftProjectPage() {
  const { id } = useParams<{ id: string }>();
  const project = useQuery<SftProject>({ queryKey: ["sft-project", id], queryFn: () => api(`/sft/projects/${id}`) });
  return <QueryState query={project}>{(data) => <ProjectView key={data.id} project={data} />}</QueryState>;
}
