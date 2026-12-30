"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";

import { Empty, InlineError, KeyValue, PageHeader, QueryState } from "@/components/common";
import { ConfirmDialog, Dialog } from "@/components/ui/overlay";
import { KindBadge } from "@/components/kind-badge";
import { Button, Card, CardBody, CardHeader, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { type Column, DataTable } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { BATCH_KINDS, type BatchKind, type ClientBatch, type ClientBatchDetail, type ClientProject } from "@/lib/projects";
import { relativeTime } from "@/lib/utils";

function EditProject({ project, onOpenChange }: { project: ClientProject; onOpenChange: (open: boolean) => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = React.useState(project.name);
  const [client, setClient] = React.useState(project.client);
  const [description, setDescription] = React.useState(project.description);
  const save = useMutation({
    mutationFn: () => api<ClientProject>(`/projects/${project.id}`, { method: "PATCH", body: { name, client, description } }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["client-projects"] });
      queryClient.invalidateQueries({ queryKey: ["client-project", project.id] });
      onOpenChange(false);
    },
  });
  return (
    <Dialog
      open
      onOpenChange={onOpenChange}
      title="Edit project"
      footer={
        <>
          <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button variant="primary" disabled={!name.trim()} loading={save.isPending} onClick={() => save.mutate()}>
            Save
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <Field label="Name" required>
          <Input aria-label="Project name" value={name} maxLength={200} onChange={(event) => setName(event.target.value)} />
        </Field>
        <Field label="Client">
          <Input aria-label="Client" value={client} maxLength={200} onChange={(event) => setClient(event.target.value)} />
        </Field>
        <Field label="Description">
          <Textarea aria-label="Description" rows={3} value={description} onChange={(event) => setDescription(event.target.value)} />
        </Field>
        {save.error && <InlineError error={save.error} />}
      </div>
    </Dialog>
  );
}

function NewBatch({ projectId, onOpenChange }: { projectId: string; onOpenChange: (open: boolean) => void }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [name, setName] = React.useState("");
  const [kind, setKind] = React.useState<BatchKind>("evals");
  const [description, setDescription] = React.useState("");
  const create = useMutation({
    mutationFn: () => api<ClientBatchDetail>(`/projects/${projectId}/batches`, { body: { name, kind, description } }),
    onSuccess: (batch) => {
      queryClient.invalidateQueries({ queryKey: ["client-projects"] });
      queryClient.invalidateQueries({ queryKey: ["client-project", projectId] });
      router.push(`/projects/${projectId}/batches/${batch.id}`);
    },
  });
  return (
    <Dialog
      open
      onOpenChange={onOpenChange}
      title="New batch"
      description="A batch is a named set of tasks of one kind. The kind is chosen now and stays."
      footer={
        <>
          <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button variant="primary" disabled={!name.trim()} loading={create.isPending} onClick={() => create.mutate()}>
            Create batch
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <Field label="Name" required>
          <Input aria-label="Batch name" value={name} maxLength={200} onChange={(event) => setName(event.target.value)} autoFocus />
        </Field>
        <Field label="Kind" required hint={BATCH_KINDS[kind].holds}>
          <Select aria-label="Kind of batch" value={kind} onChange={(event) => setKind(event.target.value as BatchKind)}>
            <option value="evals">Evals batch</option>
            <option value="sft">SFT batch</option>
          </Select>
        </Field>
        <Field label="Description">
          <Textarea aria-label="Description" rows={2} value={description} onChange={(event) => setDescription(event.target.value)} />
        </Field>
        {create.error && <InlineError error={create.error} />}
      </div>
    </Dialog>
  );
}

export default function ProjectPage() {
  const { id } = useParams<{ id: string }>();
  const can = useCan();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [dialog, setDialog] = React.useState<"edit" | "batch" | "delete" | null>(null);
  const project = useQuery<ClientProject>({ queryKey: ["client-project", id], queryFn: () => api(`/projects/${id}`) });
  const remove = useMutation({
    mutationFn: () => api(`/projects/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["client-projects"] });
      router.push("/projects");
    },
  });

  const columns: Column<ClientBatch>[] = [
    {
      key: "name",
      header: "Batch",
      sort: (row) => row.name.toLowerCase(),
      cell: (row) => (
        <span className="flex flex-col">
          <Link href={`/projects/${id}/batches/${row.id}`} className="font-medium hover:underline" onClick={(event) => event.stopPropagation()}>
            {row.name}
          </Link>
          {row.description && <span className="line-clamp-1 text-xs text-muted">{row.description}</span>}
        </span>
      ),
    },
    { key: "kind", header: "Kind", sort: (row) => row.kind, cell: (row) => <KindBadge kind={row.kind} /> },
    { key: "items", header: "Tasks", align: "right", sort: (row) => row.items, cell: (row) => <span className="tabular">{row.items}</span> },
    { key: "owner", header: "Created by", cell: (row) => <span className="text-muted">{row.created_by ?? "—"}</span> },
    { key: "updated", header: "Changed", sort: (row) => row.updated_at, cell: (row) => <span className="text-muted">{relativeTime(row.updated_at)}</span> },
  ];
  const addBatch = can.write ? (
    <Button variant="primary" onClick={() => setDialog("batch")}>
      <Plus />
      New batch
    </Button>
  ) : undefined;

  return (
    <QueryState query={project}>
      {(data) => (
        <div data-testid="client-project">
          <PageHeader
            breadcrumb={[{ label: "Projects", href: "/projects" }, { label: data.name }]}
            title={data.name}
            description={data.client ? `For ${data.client}` : "No client named yet."}
            actions={
              can.write && (
                <>
                  <Button onClick={() => setDialog("edit")}>
                    <Pencil />
                    Edit
                  </Button>
                  <Button variant="danger" onClick={() => setDialog("delete")}>
                    <Trash2 />
                    Delete
                  </Button>
                </>
              )
            }
          />
          <Card className="mb-4">
            <CardBody>
              <KeyValue
                columns={4}
                items={[
                  ["Client", data.client || "—"],
                  ["Batches", `${data.batch_count} (${data.kinds.evals} evals · ${data.kinds.sft} SFT)`],
                  ["Tasks in all batches", data.task_count],
                  ["Created by", data.created_by ?? "—"],
                ]}
              />
              {data.description && <p className="mt-3 whitespace-pre-wrap text-[13px] text-muted">{data.description}</p>}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Batches" description="Each batch is a set of tasks: an evals batch holds tasks of the platform, an SFT batch holds SFT trajectories." actions={addBatch} />
            <DataTable
              columns={columns}
              rows={data.batches ?? []}
              rowKey={(row) => row.id}
              onRowClick={(row) => router.push(`/projects/${id}/batches/${row.id}`)}
              empty={<Empty title="No batches yet" description={can.write ? "Add the first batch, then put tasks into it." : "Researchers and administrators can add batches."} action={addBatch} />}
            />
          </Card>
          {dialog === "edit" && <EditProject project={data} onOpenChange={() => setDialog(null)} />}
          {dialog === "batch" && <NewBatch projectId={id} onOpenChange={() => setDialog(null)} />}
          <ConfirmDialog
            open={dialog === "delete"}
            onOpenChange={() => setDialog(null)}
            title={`Delete ${data.name}?`}
            description={
              <>
                The project and its {data.batch_count} {data.batch_count === 1 ? "batch" : "batches"} are removed. The tasks and trajectories in them are not touched.
                {remove.error && <InlineError error={remove.error} />}
              </>
            }
            confirmLabel="Delete project"
            danger
            loading={remove.isPending}
            onConfirm={() => remove.mutate()}
          />
        </div>
      )}
    </QueryState>
  );
}
