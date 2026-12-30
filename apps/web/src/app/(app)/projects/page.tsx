"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { Empty, InlineError, PageHeader, QueryState } from "@/components/common";
import { Dialog } from "@/components/ui/overlay";
import { Button, Card, Field, Input, Textarea } from "@/components/ui/primitives";
import { type Column, DataTable } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan, useDebounced } from "@/lib/hooks";
import type { ClientProject } from "@/lib/projects";
import { relativeTime } from "@/lib/utils";

function NewProject({ onOpenChange }: { onOpenChange: (open: boolean) => void }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [name, setName] = React.useState("");
  const [client, setClient] = React.useState("");
  const [description, setDescription] = React.useState("");
  const create = useMutation({
    mutationFn: () => api<ClientProject>("/projects", { body: { name, client, description } }),
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ["client-projects"] });
      router.push(`/projects/${project.id}`);
    },
  });
  return (
    <Dialog
      open
      onOpenChange={onOpenChange}
      title="New project"
      description="A project is work for one client. On the next page you add its batches, and each batch holds a set of tasks."
      footer={
        <>
          <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button variant="primary" disabled={!name.trim()} loading={create.isPending} onClick={() => create.mutate()}>
            Create project
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <Field label="Name" required>
          <Input aria-label="Project name" value={name} maxLength={200} onChange={(event) => setName(event.target.value)} autoFocus />
        </Field>
        <Field label="Client" hint="Who the work is for.">
          <Input aria-label="Client" value={client} maxLength={200} onChange={(event) => setClient(event.target.value)} />
        </Field>
        <Field label="Description">
          <Textarea aria-label="Description" rows={3} value={description} onChange={(event) => setDescription(event.target.value)} />
        </Field>
        {create.error && <InlineError error={create.error} />}
      </div>
    </Dialog>
  );
}

export default function ProjectsPage() {
  const can = useCan();
  const router = useRouter();
  const [creating, setCreating] = React.useState(false);
  const [search, setSearch] = React.useState("");
  const q = useDebounced(search);
  const projects = useQuery<{ items: ClientProject[] }>({ queryKey: ["client-projects", q], queryFn: () => api("/projects", { params: { q } }) });

  const columns: Column<ClientProject>[] = [
    {
      key: "name",
      header: "Project",
      sort: (row) => row.name.toLowerCase(),
      cell: (row) => (
        <span className="flex flex-col">
          <Link href={`/projects/${row.id}`} className="font-medium hover:underline" onClick={(event) => event.stopPropagation()}>
            {row.name}
          </Link>
          {row.description && <span className="line-clamp-1 text-xs text-muted">{row.description}</span>}
        </span>
      ),
    },
    { key: "client", header: "Client", sort: (row) => row.client.toLowerCase(), cell: (row) => row.client || <span className="text-muted">—</span> },
    {
      key: "batches",
      header: "Batches",
      align: "right",
      sort: (row) => row.batch_count,
      cell: (row) => (
        <span className="tabular">
          {row.batch_count}
          {row.batch_count > 0 && <span className="ml-1 text-xs text-muted">({row.kinds.evals} evals · {row.kinds.sft} SFT)</span>}
        </span>
      ),
    },
    { key: "tasks", header: "Tasks", align: "right", sort: (row) => row.task_count, cell: (row) => <span className="tabular">{row.task_count}</span> },
    { key: "owner", header: "Created by", cell: (row) => <span className="text-muted">{row.created_by ?? "—"}</span> },
    { key: "updated", header: "Changed", sort: (row) => row.updated_at, cell: (row) => <span className="text-muted">{relativeTime(row.updated_at)}</span> },
  ];
  const add = can.write ? (
    <Button variant="primary" onClick={() => setCreating(true)}>
      <Plus />
      New project
    </Button>
  ) : undefined;

  return (
    <div>
      <PageHeader
        title="Projects"
        description="Work for clients. A project belongs to one client and holds batches; a batch is a set of tasks, either evals tasks or SFT trajectories."
        actions={
          <>
            <Input aria-label="Search projects" placeholder="Search name or client" className="w-56" value={search} onChange={(event) => setSearch(event.target.value)} />
            {add}
          </>
        }
      />
      <QueryState query={projects}>
        {(data) => (
          <Card>
            <DataTable
              columns={columns}
              rows={data.items}
              rowKey={(row) => row.id}
              onRowClick={(row) => router.push(`/projects/${row.id}`)}
              empty={
                <Empty
                  title={q ? "No project matches" : "No projects yet"}
                  description={q ? "Try another word." : can.write ? "Create a project for a client, then add batches of tasks to it." : "Researchers and administrators can create projects."}
                  action={q ? undefined : add}
                />
              }
            />
          </Card>
        )}
      </QueryState>
      {creating && <NewProject onOpenChange={setCreating} />}
    </div>
  );
}
