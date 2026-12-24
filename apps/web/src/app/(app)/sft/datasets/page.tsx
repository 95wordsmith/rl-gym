"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { Empty, InlineError, Loading, PageHeader, QueryState } from "@/components/common";
import { RecipeEditor, useDatasetPreview } from "@/components/sft/dataset-recipe";
import { Dialog } from "@/components/ui/overlay";
import { Badge, Button, Card, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { type Column, DataTable } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { newRecipe, recipeProblems, type SftDataset, type SftProject, SPLIT_LABELS, SPLITS } from "@/lib/sft";
import { dateTime, plural, relativeTime } from "@/lib/utils";

/** The form of a new dataset. Mounted when the dialog opens, so every opening starts empty. */
function NewDataset({ projects, initialProject, onClose }: { projects: SftProject[]; initialProject: string; onClose: () => void }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [projectId, setProjectId] = React.useState(initialProject || (projects.length === 1 ? projects[0].id : ""));
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [note, setNote] = React.useState("");
  const [recipe, setRecipe] = React.useState(newRecipe);
  const preview = useDatasetPreview(projectId, recipe);
  const create = useMutation({
    mutationFn: () => api<SftDataset>("/sft/datasets", { method: "POST", body: { project_id: projectId, name: name.trim(), description, recipe, note } }),
    onSuccess: (dataset) => {
      queryClient.invalidateQueries({ queryKey: ["sft-datasets"] });
      toast.success(`Dataset created with ${plural(dataset.latest?.counts.total ?? 0, "example")}`);
      router.push(`/sft/datasets/${dataset.id}`);
    },
  });
  const nothing = preview.data ? preview.data.counts.total === 0 : true;
  const blocked = !projectId || !name.trim() || recipeProblems(recipe).length > 0 || nothing || !!preview.data?.too_many || preview.isFetching;

  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title="New dataset"
      description="A dataset is a frozen selection of a project's approved trajectories. What you create here is its version 1; it never changes afterwards."
      size="lg"
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => create.mutate()} disabled={blocked} loading={create.isPending}>
            Create dataset
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Project" required hint="A dataset draws from one project: thinking mode is a property of the project, and a file holds lines of one kind.">
            <Select
              value={projectId}
              onChange={(event) => {
                setProjectId(event.target.value);
                setRecipe(newRecipe());
              }}
            >
              <option value="">Choose a project…</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name} ({project.trajectories.by_state.approved ?? 0} approved)
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Name" required>
            <Input value={name} onChange={(event) => setName(event.target.value)} maxLength={200} placeholder="Helpdesk conversations" />
          </Field>
        </div>
        <Field label="Description">
          <Textarea rows={2} value={description} onChange={(event) => setDescription(event.target.value)} maxLength={5000} />
        </Field>
        {projectId ? <RecipeEditor recipe={recipe} onChange={setRecipe} preview={preview} /> : <p className="text-xs text-muted">Choose a project to see what it has.</p>}
        <Field label="Note on this version" hint="Optional. Shown in the version history.">
          <Input value={note} onChange={(event) => setNote(event.target.value)} maxLength={2000} />
        </Field>
        {create.error && <InlineError error={create.error} />}
      </div>
    </Dialog>
  );
}

export default function SftDatasetsPage() {
  const can = useCan();
  const router = useRouter();
  const [projectId, setProjectId] = React.useState("");
  const [creating, setCreating] = React.useState(false);
  // The form names how many approved trajectories each project has. Other pages keep this list for a few seconds;
  // here it is asked for again, so that a count never contradicts the preview beside it.
  const projects = useQuery<{ items: SftProject[] }>({ queryKey: ["sft-projects", false], queryFn: () => api("/sft/projects"), staleTime: 0, refetchOnMount: "always" });
  const datasets = useQuery<{ items: SftDataset[] }>({
    queryKey: ["sft-datasets", projectId],
    queryFn: () => api("/sft/datasets", { params: { project_id: projectId } }),
    enabled: can.sftData,
  });
  if (!can.known) return <Loading />;
  if (!can.sftData) return <Empty title="Datasets are not part of authoring" description="Your trajectories and what reviewers wrote about them are under Authoring." />;

  const columns: Column<SftDataset>[] = [
    {
      key: "name",
      header: "Dataset",
      cell: (row) => (
        <span className="flex flex-col">
          <Link href={`/sft/datasets/${row.id}`} className="font-medium hover:underline" onClick={(event) => event.stopPropagation()}>
            {row.name}
          </Link>
          <span className="text-[11px] text-subtle">{row.project_name ?? "—"}</span>
        </span>
      ),
    },
    { key: "versions", header: "Latest version", cell: (row) => <span className="tabular">v{row.latest?.version ?? row.versions}</span> },
    {
      key: "examples",
      header: "Examples",
      align: "right",
      cell: (row) =>
        row.latest ? (
          <span className="flex flex-col items-end">
            <span className="tabular font-medium">{row.latest.counts.total}</span>
            <span className="tabular text-[11px] text-subtle">{SPLITS.map((split) => `${SPLIT_LABELS[split].toLowerCase()} ${row.latest?.counts.splits[split] ?? 0}`).join(" · ")}</span>
          </span>
        ) : (
          "—"
        ),
    },
    {
      key: "kind",
      header: "",
      cell: (row) => (
        <span className="flex flex-wrap gap-1.5">
          {row.latest?.thinking_mode && <Badge tone="info">thinking</Badge>}
          {row.latest && row.latest.counts.safety_relevant > 0 && <Badge tone="violet">{row.latest.counts.safety_relevant} safety</Badge>}
          {row.latest && row.latest.warnings.length > 0 && <Badge tone="warning">{plural(row.latest.warnings.length, "warning")}</Badge>}
        </span>
      ),
    },
    {
      key: "made",
      header: "Made",
      align: "right",
      cell: (row) => (
        <span className="text-muted" title={dateTime(row.latest?.created_at ?? row.created_at)}>
          {relativeTime(row.latest?.created_at ?? row.created_at)}
          {row.latest?.created_by ? ` · ${row.latest.created_by}` : ""}
        </span>
      ),
    },
  ];
  const open = (projects.data?.items ?? []).filter((project) => !project.archived);

  return (
    <div>
      <PageHeader
        title="Datasets"
        description="Frozen, versioned selections of approved trajectories, split into train, validation and test, and written as JSONL with a manifest. A version never changes; a new selection is a new version."
        actions={
          <>
            <Select aria-label="Project" className="w-56" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
              <option value="">All projects</option>
              {(projects.data?.items ?? []).map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </Select>
            {can.sftManage && (
              <Button
                onClick={() => {
                  void projects.refetch(); // approvals made while this page was open
                  setCreating(true);
                }}
                disabled={!projects.data}
              >
                <Plus /> New dataset
              </Button>
            )}
          </>
        }
      />
      <Card>
        <QueryState query={datasets}>
          {(data) => (
            <DataTable
              columns={columns}
              rows={data.items}
              rowKey={(row) => row.id}
              onRowClick={(row) => router.push(`/sft/datasets/${row.id}`)}
              empty={
                <Empty
                  title="No dataset yet"
                  description={can.sftManage ? "A dataset is made of approved trajectories. Create one when a project has approved work." : "Researchers and administrators create datasets from approved trajectories."}
                />
              }
            />
          )}
        </QueryState>
      </Card>
      {creating && <NewDataset projects={open} initialProject={open.some((project) => project.id === projectId) ? projectId : ""} onClose={() => setCreating(false)} />}
    </div>
  );
}
