"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2, X } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";

import { DifficultyBadge, Empty, InlineError, KeyValue, Loading, PageHeader, QueryState, ValidationBadge } from "@/components/common";
import { KindBadge } from "@/components/kind-badge";
import { StateBadge } from "@/components/sft/trajectory-table";
import { ConfirmDialog, Dialog } from "@/components/ui/overlay";
import { Badge, Button, Card, CardHeader, Checkbox, Field, Input, Mono, Select, Textarea } from "@/components/ui/primitives";
import { type Column, DataTable } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan, useDebounced } from "@/lib/hooks";
import { BATCH_KINDS, type BatchTask, type ClientBatchDetail } from "@/lib/projects";
import { relativeTime } from "@/lib/utils";

interface Candidate {
  id: string;
  name: string;
  detail: string;
}

/** What can go into the batch: tasks of the platform for an evals batch, SFT trajectories for an SFT batch. */
function AddTasks({ batch, onOpenChange }: { batch: ClientBatchDetail; onOpenChange: (open: boolean) => void }) {
  const queryClient = useQueryClient();
  const evals = batch.kind === "evals";
  const [search, setSearch] = React.useState("");
  const [gym, setGym] = React.useState("");
  const [picked, setPicked] = React.useState<string[]>([]);
  const q = useDebounced(search);
  const gyms = useQuery<{ items: Array<{ id: string; name: string }> }>({ queryKey: ["gyms"], queryFn: () => api("/gyms"), enabled: evals });
  const found = useQuery<Candidate[]>({
    queryKey: ["batch-candidates", batch.kind, q, gym],
    placeholderData: keepPreviousData,
    queryFn: async () => {
      if (evals) {
        const data = await api<{ items: any[] }>("/tasks", { params: { q, gym_id: gym, page_size: 100, sort: "updated" } });
        return data.items.map((task) => ({ id: task.id, name: task.name, detail: [task.gym_id, task.difficulty, task.validation_status].filter(Boolean).join(" · ") }));
      }
      const data = await api<{ items: any[] }>("/sft/trajectories", { params: { q } });
      return data.items.map((row) => ({ id: row.id, name: row.title || "Untitled trajectory", detail: [row.project_name, row.state, row.author].filter(Boolean).join(" · ") }));
    },
  });
  const inBatch = React.useMemo(() => new Set(batch.tasks.map((task) => task.ref_id)), [batch.tasks]);
  const free = (found.data ?? []).filter((item) => !inBatch.has(item.id));
  const add = useMutation({
    mutationFn: () => api(`/projects/${batch.project_id}/batches/${batch.id}/tasks`, { body: { ids: picked } }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["client-batch", batch.id] });
      queryClient.invalidateQueries({ queryKey: ["client-project", batch.project_id] });
      queryClient.invalidateQueries({ queryKey: ["client-projects"] });
      onOpenChange(false);
    },
  });
  const toggle = (id: string, on: boolean) => setPicked((current) => (on ? [...current, id] : current.filter((item) => item !== id)));
  const what = evals ? "tasks" : "trajectories";

  return (
    <Dialog
      open
      onOpenChange={onOpenChange}
      size="lg"
      title={evals ? "Add tasks to the batch" : "Add SFT trajectories to the batch"}
      description={`${BATCH_KINDS[batch.kind].holds} The batch points at them; nothing is copied.`}
      footer={
        <>
          <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button variant="primary" disabled={picked.length === 0} loading={add.isPending} onClick={() => add.mutate()}>
            {picked.length === 0 ? "Add" : `Add ${picked.length} selected`}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3" data-testid="batch-add">
        <div className="flex flex-wrap items-center gap-2">
          <Input aria-label={`Search ${what}`} placeholder={evals ? "Search by name or id" : "Search by title"} className="min-w-48 flex-1" value={search} onChange={(event) => setSearch(event.target.value)} autoFocus />
          {evals && (
            <Select aria-label="Gym" className="w-44" value={gym} onChange={(event) => setGym(event.target.value)}>
              <option value="">All gyms</option>
              {(gyms.data?.items ?? []).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </Select>
          )}
          {free.length > 0 && (
            <Button onClick={() => setPicked((current) => Array.from(new Set([...current, ...free.map((item) => item.id)])))}>Select the {free.length} shown</Button>
          )}
        </div>
        {found.isPending ? (
          <Loading />
        ) : found.error ? (
          <InlineError error={found.error} />
        ) : (found.data ?? []).length === 0 ? (
          <p className="py-6 text-center text-[13px] text-muted">{evals ? "No task matches." : "No trajectory matches."}</p>
        ) : (
          <ul className="max-h-[46vh] divide-y divide-border overflow-auto rounded border border-border">
            {(found.data ?? []).map((item) => (
              <li key={item.id} className="flex items-center gap-3 px-3 py-2" data-testid="batch-candidate">
                {inBatch.has(item.id) ? (
                  <Badge tone="outline">in the batch</Badge>
                ) : (
                  <Checkbox checked={picked.includes(item.id)} onChange={(on) => toggle(item.id, on)} label={<span className="sr-only">Select {item.name}</span>} />
                )}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-medium">{item.name}</span>
                  <span className="block truncate text-xs text-muted">{item.detail}</span>
                </span>
              </li>
            ))}
          </ul>
        )}
        {add.error && <InlineError error={add.error} />}
      </div>
    </Dialog>
  );
}

function EditBatch({ batch, onOpenChange }: { batch: ClientBatchDetail; onOpenChange: (open: boolean) => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = React.useState(batch.name);
  const [description, setDescription] = React.useState(batch.description);
  const save = useMutation({
    mutationFn: () => api(`/projects/${batch.project_id}/batches/${batch.id}`, { method: "PATCH", body: { name, description } }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["client-batch", batch.id] });
      queryClient.invalidateQueries({ queryKey: ["client-project", batch.project_id] });
      onOpenChange(false);
    },
  });
  return (
    <Dialog
      open
      onOpenChange={onOpenChange}
      title="Edit batch"
      description="The kind of a batch does not change."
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
          <Input aria-label="Batch name" value={name} maxLength={200} onChange={(event) => setName(event.target.value)} />
        </Field>
        <Field label="Description">
          <Textarea aria-label="Description" rows={3} value={description} onChange={(event) => setDescription(event.target.value)} />
        </Field>
        {save.error && <InlineError error={save.error} />}
      </div>
    </Dialog>
  );
}

export default function BatchPage() {
  const { id, batchId } = useParams<{ id: string; batchId: string }>();
  const can = useCan();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [dialog, setDialog] = React.useState<"add" | "edit" | "delete" | null>(null);
  const batch = useQuery<ClientBatchDetail>({ queryKey: ["client-batch", batchId], queryFn: () => api(`/projects/${id}/batches/${batchId}`) });
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["client-batch", batchId] });
    queryClient.invalidateQueries({ queryKey: ["client-project", id] });
    queryClient.invalidateQueries({ queryKey: ["client-projects"] });
  };
  const takeOut = useMutation({
    mutationFn: (ref: string) => api(`/projects/${id}/batches/${batchId}/tasks/remove`, { body: { ids: [ref] } }),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: () => api(`/projects/${id}/batches/${batchId}`, { method: "DELETE" }),
    onSuccess: () => {
      refresh();
      router.push(`/projects/${id}`);
    },
  });

  return (
    <QueryState query={batch}>
      {(data) => {
        const evals = data.kind === "evals";
        const href = (task: BatchTask) => (evals ? `/tasks/${task.ref_id}` : `/sft/authoring/${task.ref_id}`);
        const columns: Column<BatchTask>[] = [
          {
            key: "name",
            header: evals ? "Task" : "Trajectory",
            sort: (row) => (row.name ?? "").toLowerCase(),
            cell: (row) =>
              row.exists ? (
                <span className="flex flex-col">
                  <Link href={href(row)} className="font-medium hover:underline" onClick={(event) => event.stopPropagation()}>
                    {row.name}
                  </Link>
                  <Mono className="text-xs text-muted">{row.ref_id}</Mono>
                </span>
              ) : (
                <span className="flex flex-col">
                  <span className="text-muted">No longer exists</span>
                  <Mono className="text-xs text-muted">{row.ref_id}</Mono>
                </span>
              ),
          },
          { key: "gym", header: "Gym", sort: (row) => row.gym_id ?? "", cell: (row) => row.gym_id ?? <span className="text-muted">—</span> },
          ...(evals
            ? ([
                { key: "difficulty", header: "Difficulty", sort: (row) => row.difficulty ?? "", cell: (row) => (row.exists ? <DifficultyBadge difficulty={row.difficulty} /> : null) },
                {
                  key: "validation",
                  header: "Validation",
                  sort: (row) => row.validation_status ?? "",
                  cell: (row) => (row.exists ? <ValidationBadge status={row.validation_status ?? "unvalidated"} stale={row.validation_stale} /> : <Badge tone="danger">deleted</Badge>),
                },
              ] as Column<BatchTask>[])
            : ([
                { key: "state", header: "State", sort: (row) => row.state ?? "", cell: (row) => (row.exists ? <StateBadge state={row.state ?? ""} /> : <Badge tone="danger">deleted</Badge>) },
                { key: "sft_project", header: "SFT project", cell: (row) => <span className="text-muted">{row.sft_project ?? "—"}</span> },
                { key: "author", header: "Author", cell: (row) => <span className="text-muted">{row.author ?? "—"}</span> },
              ] as Column<BatchTask>[])),
          { key: "added", header: "Added", sort: (row) => row.added_at, cell: (row) => <span className="text-muted">{relativeTime(row.added_at)}</span> },
          ...(can.write
            ? ([
                {
                  key: "remove",
                  header: "",
                  align: "right",
                  cell: (row) => (
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Take ${row.name ?? row.ref_id} out of the batch`}
                      disabled={takeOut.isPending}
                      onClick={(event) => {
                        event.stopPropagation();
                        takeOut.mutate(row.ref_id);
                      }}
                    >
                      <X />
                    </Button>
                  ),
                },
              ] as Column<BatchTask>[])
            : []),
        ];
        const add = can.write ? (
          <Button variant="primary" onClick={() => setDialog("add")}>
            <Plus />
            {evals ? "Add tasks" : "Add trajectories"}
          </Button>
        ) : undefined;
        const gone = data.tasks.filter((task) => !task.exists).length;

        return (
          <div data-testid="client-batch">
            <PageHeader
              breadcrumb={[{ label: "Projects", href: "/projects" }, { label: data.project.name, href: `/projects/${id}` }, { label: data.name }]}
              title={
                <span className="flex items-center gap-2">
                  {data.name}
                  <KindBadge kind={data.kind} />
                </span>
              }
              description={data.description || BATCH_KINDS[data.kind].holds}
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
            <Card className="mb-4 p-4">
              <KeyValue
                columns={4}
                items={[
                  ["Project", data.project.name],
                  ["Client", data.project.client || "—"],
                  [evals ? "Tasks" : "Trajectories", data.items],
                  ["Created by", data.created_by ?? "—"],
                ]}
              />
            </Card>
            <Card>
              <CardHeader
                title={evals ? "Tasks in this batch" : "Trajectories in this batch"}
                description={
                  gone > 0
                    ? `${gone} of them ${gone === 1 ? "was" : "were"} deleted after being added; take ${gone === 1 ? "it" : "them"} out or leave the gap visible.`
                    : "Each row is shown as it is now. Taking one out of the batch does not delete it."
                }
                actions={add}
              />
              <DataTable
                columns={columns}
                rows={data.tasks}
                rowKey={(row) => row.id}
                onRowClick={(row) => row.exists && router.push(href(row))}
                empty={
                  <Empty
                    title={evals ? "No tasks in this batch yet" : "No trajectories in this batch yet"}
                    description={can.write ? `Choose ${evals ? "tasks from the Tasks page" : "trajectories from the SFT module"} to put into it.` : undefined}
                    action={add}
                  />
                }
              />
              {takeOut.error && (
                <div className="p-3">
                  <InlineError error={takeOut.error} />
                </div>
              )}
            </Card>
            {dialog === "add" && <AddTasks batch={data} onOpenChange={() => setDialog(null)} />}
            {dialog === "edit" && <EditBatch batch={data} onOpenChange={() => setDialog(null)} />}
            <ConfirmDialog
              open={dialog === "delete"}
              onOpenChange={() => setDialog(null)}
              title={`Delete ${data.name}?`}
              description={
                <>
                  The batch is removed. The {data.items} {evals ? "tasks" : "trajectories"} it points at are not touched.
                  {remove.error && <InlineError error={remove.error} />}
                </>
              }
              confirmLabel="Delete batch"
              danger
              loading={remove.isPending}
              onConfirm={() => remove.mutate()}
            />
          </div>
        );
      }}
    </QueryState>
  );
}
