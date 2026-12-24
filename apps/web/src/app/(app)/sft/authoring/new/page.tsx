"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { Empty, InlineError, Loading, Notice, PageHeader } from "@/components/common";
import { AdversarialSeeds } from "@/components/sft/project-safety";
import { SftSettingsForm } from "@/components/sft/settings-form";
import { Badge, Button, Card, CardBody, CardHeader, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { newSftSettings, type SftProject, type SftSettings, sftSettingsFromTask, type SftTrajectory } from "@/lib/sft";

function NewTrajectory({ projects, initialProject }: { projects: SftProject[]; initialProject: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [projectId, setProjectId] = React.useState(initialProject);
  const project = projects.find((item) => item.id === projectId);
  const [settings, setSettings] = React.useState<SftSettings>(() => newSftSettings(projects.find((item) => item.id === initialProject)?.default_gyms[0] ?? ""));
  const [title, setTitle] = React.useState("");
  const [message, setMessage] = React.useState("");
  const [task, setTask] = React.useState<{ id: string; name: string; system_message: string } | null>(null);
  const can = useCan();
  const gymId = settings.gym.id;
  const tasks = useQuery({ queryKey: ["tasks", "prompts", gymId], queryFn: () => api("/sft/catalog/tasks", { params: { gym_id: gymId } }), enabled: !!gymId });

  const chooseProject = (id: string) => {
    setProjectId(id);
    const chosen = projects.find((item) => item.id === id);
    // A gym nobody chose yet follows the project.
    if (!task && chosen?.default_gyms[0] && (!gymId || !chosen.default_gyms.includes(gymId))) setSettings(newSftSettings(chosen.default_gyms[0]));
  };
  const useTask = useMutation({
    // Of a task, an author gets its environment and its prompt: not how it is checked, and not its solution.
    mutationFn: (id: string) => api(`/sft/catalog/tasks/${id}`),
    onSuccess: (loaded) => {
      setTask({ id: loaded.id, name: loaded.name, system_message: loaded.definition.system_message ?? "" });
      setSettings(sftSettingsFromTask(loaded.definition));
      setMessage(loaded.definition.user_prompt);
      setTitle((current) => current || loaded.name);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const create = useMutation({
    mutationFn: () => api<SftTrajectory>("/sft/trajectories", { body: { project_id: projectId, title, task_id: task?.id ?? null, settings, first_message: message } }),
    onSuccess: (trajectory) => {
      queryClient.setQueryData(["sft-trajectory", trajectory.id], trajectory);
      queryClient.invalidateQueries({ queryKey: ["sft-trajectories"] });
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
      queryClient.invalidateQueries({ queryKey: ["sft-project", projectId] });
      router.push(`/sft/authoring/${trajectory.id}`);
    },
  });
  const missing = !projectId ? "Choose a project first." : !gymId ? "Choose a gym first." : null;

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader title="Project and task" description="The project gives the guidelines. A task is optional: it brings its environment and its prompt." />
        <CardBody className="flex flex-col gap-3">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Project" required hint={project ? <Badge tone={project.thinking_mode ? "violet" : "outline"}>thinking mode {project.thinking_mode ? "on" : "off"}</Badge> : undefined}>
              <Select aria-label="Project" value={projectId} onChange={(event) => chooseProject(event.target.value)}>
                <option value="">Choose a project…</option>
                {projects.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Title" hint="Empty = the name of the task, if there is one.">
              <Input aria-label="Title" value={title} maxLength={200} onChange={(event) => setTitle(event.target.value)} />
            </Field>
          </div>
          <Field
            label="Task"
            hint={
              task ? (
                <>
                  Environment and prompt come from the task <span className="font-medium">{task.name}</span>.{" "}
                  <button type="button" className="underline" onClick={() => setTask(null)}>
                    Detach it
                  </button>{" "}
                  to write a conversation of your own.
                </>
              ) : (
                "No task: you write the user's request yourself. Choosing a task replaces the environment and the first message below."
              )
            }
          >
            <Select aria-label="Task" value={task?.id ?? ""} disabled={!gymId || useTask.isPending} onChange={(event) => (event.target.value ? useTask.mutate(event.target.value) : setTask(null))}>
              <option value="">{gymId ? "A new conversation, without a task" : "Choose a gym first"}</option>
              {(tasks.data?.items ?? []).map((item: any) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="First user turn" hint="What the user asks for. You can also leave it empty and write it in the workspace.">
            <Textarea aria-label="First user turn" rows={4} value={message} onChange={(event) => setMessage(event.target.value)} />
          </Field>
        </CardBody>
      </Card>

      <SftSettingsForm
        value={settings}
        onChange={(next) => {
          // A task belongs to one gym: another gym is a conversation of its own.
          if (task && next.gym.id !== settings.gym.id) setTask(null);
          setSettings(next);
        }}
        fallbackMessage={project?.default_system_message || task?.system_message || null} preferredGyms={project?.default_gyms} platformStates={can.read} />

      <AdversarialSeeds settings={settings} onChange={setSettings} canInstall={can.sftManage} />

      <Notice>
        While you write, you see what a model would see: the system message, the user&apos;s turns, the tool definitions and the results of your calls. The
        database and the verifiers stay closed unless you ask for them, and asking is recorded.
      </Notice>
      {create.error && <InlineError error={create.error} />}
      <div className="sticky bottom-0 flex flex-wrap items-center gap-3 border-t border-border bg-background py-3">
        <Button variant="primary" disabled={!!missing} loading={create.isPending} onClick={() => create.mutate()}>
          Start the trajectory
        </Button>
        <span className="text-xs text-muted">{missing ?? "The trajectory gets its own copy of the starting database. Nothing else is touched."}</span>
      </div>
    </div>
  );
}

function Start() {
  const can = useCan();
  const search = useSearchParams();
  const projects = useQuery<{ items: SftProject[] }>({ queryKey: ["sft-projects", false], queryFn: () => api("/sft/projects") });
  if (!can.known) return <Loading />;
  if (!can.sftWrite) return <Empty title="Writing trajectories needs the annotator, reviewer or researcher role" />;
  if (!projects.data) return <Loading />;
  if (projects.data.items.length === 0)
    return (
      <Empty
        title="Create a project first"
        description="A trajectory belongs to a project, which holds the guidelines and decides whether turns carry thinking."
        action={
          <Button asChild variant="primary">
            <Link href="/sft">Go to projects</Link>
          </Button>
        }
      />
    );
  const wanted = search.get("project") ?? "";
  const initial = projects.data.items.some((item) => item.id === wanted) ? wanted : projects.data.items.length === 1 ? projects.data.items[0].id : "";
  return <NewTrajectory key={initial} projects={projects.data.items} initialProject={initial} />;
}

export default function NewSftTrajectoryPage() {
  return (
    <div>
      <PageHeader
        breadcrumb={[{ label: "Authoring", href: "/sft/authoring" }, { label: "New trajectory" }]}
        title="New trajectory"
        description="Choose where the conversation takes place. Then you write the user's turns and play the assistant; the platform runs your tool calls for real."
      />
      <React.Suspense fallback={<Loading />}>
        <Start />
      </React.Suspense>
    </div>
  );
}
