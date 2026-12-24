"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { Empty, InlineError, PageHeader, QueryState } from "@/components/common";
import { Dialog } from "@/components/ui/overlay";
import { Badge, Button, Card, Checkbox, Field, Input, Textarea } from "@/components/ui/primitives";
import { type Column, DataTable } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import type { SftProject } from "@/lib/sft";
import { relativeTime } from "@/lib/utils";

function NewProject({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [thinking, setThinking] = React.useState(false);
  const create = useMutation({
    mutationFn: () => api<SftProject>("/sft/projects", { body: { name, description, thinking_mode: thinking } }),
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
      router.push(`/sft/projects/${project.id}`);
    },
  });
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="New SFT project"
      description="A project holds conversations that follow the same guidelines. Guidelines, default gyms and the default system message are set on the next page."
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
        <Field label="Description">
          <Textarea rows={2} value={description} onChange={(event) => setDescription(event.target.value)} />
        </Field>
        <Checkbox
          checked={thinking}
          onChange={setThinking}
          label={
            <span>
              <span className="font-medium">Thinking mode</span>
              <span className="block text-xs text-muted">
                Every assistant turn carries a thinking text written by the author, stored apart from the answer. It can be changed until the first
                trajectory exists; after that it is fixed.
              </span>
            </span>
          }
        />
        {create.error && <InlineError error={create.error} />}
      </div>
    </Dialog>
  );
}

export default function SftProjectsPage() {
  const can = useCan();
  const router = useRouter();
  const [archived, setArchived] = React.useState(false);
  const [creating, setCreating] = React.useState(false);
  const projects = useQuery<{ items: SftProject[] }>({ queryKey: ["sft-projects", archived], queryFn: () => api("/sft/projects", { params: { include_archived: archived } }) });

  const columns: Column<SftProject>[] = [
    {
      key: "name",
      header: "Project",
      sort: (row) => row.name.toLowerCase(),
      cell: (row) => (
        <span className="flex flex-col">
          <Link href={`/sft/projects/${row.id}`} className="font-medium hover:underline" onClick={(event) => event.stopPropagation()}>
            {row.name}
          </Link>
          {row.description && <span className="line-clamp-1 text-xs text-muted">{row.description}</span>}
        </span>
      ),
    },
    {
      key: "thinking",
      header: "Thinking mode",
      cell: (row) => <Badge tone={row.thinking_mode ? "violet" : "outline"}>{row.thinking_mode ? "on" : "off"}</Badge>,
    },
    { key: "total", header: "Trajectories", align: "right", sort: (row) => row.trajectories.total, cell: (row) => <span className="tabular">{row.trajectories.total}</span> },
    { key: "drafts", header: "Drafts", align: "right", sort: (row) => row.trajectories.by_state.draft ?? 0, cell: (row) => <span className="tabular">{row.trajectories.by_state.draft ?? 0}</span> },
    { key: "owner", header: "Created by", cell: (row) => <span className="text-muted">{row.owner ?? "—"}</span> },
    { key: "updated", header: "Changed", sort: (row) => row.updated_at, cell: (row) => <span className="text-muted">{relativeTime(row.updated_at)}</span> },
    { key: "state", header: "", cell: (row) => (row.archived ? <Badge tone="neutral">archived</Badge> : null) },
  ];

  return (
    <div>
      <PageHeader
        title="SFT projects"
        description="Training conversations written by people: you play the assistant against a real gym, the platform runs your tool calls and records what they return."
        actions={
          <>
            <Checkbox checked={archived} onChange={setArchived} label="Show archived" />
            {can.sftManage && (
              <Button variant="primary" onClick={() => setCreating(true)}>
                <Plus />
                New project
              </Button>
            )}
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
              onRowClick={(row) => router.push(`/sft/projects/${row.id}`)}
              empty={
                <Empty
                  title="No SFT projects yet"
                  description={can.sftManage ? "Create a project, write its guidelines, and start the first trajectory." : "Researchers and administrators can create projects."}
                  action={
                    can.sftManage ? (
                      <Button variant="primary" onClick={() => setCreating(true)}>
                        <Plus />
                        New project
                      </Button>
                    ) : undefined
                  }
                />
              }
            />
          </Card>
        )}
      </QueryState>
      {creating && <NewProject open onOpenChange={setCreating} />}
    </div>
  );
}
