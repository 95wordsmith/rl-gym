"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { Empty, PageHeader, QueryState } from "@/components/common";
import { TrajectoryTable } from "@/components/sft/trajectory-table";
import { Button, Card, Checkbox, Input, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useCan, useDebounced } from "@/lib/hooks";
import type { SftProject, SftSummary } from "@/lib/sft";

export default function SftAuthoringPage() {
  const can = useCan();
  const [projectId, setProjectId] = React.useState("");
  const [everyone, setEveryone] = React.useState(false);
  const [search, setSearch] = React.useState("");
  const q = useDebounced(search);
  // Viewers have no trajectories of their own.
  const mine = can.sftWrite && !everyone;
  const projects = useQuery<{ items: SftProject[] }>({ queryKey: ["sft-projects", false], queryFn: () => api("/sft/projects") });
  const trajectories = useQuery<{ items: SftSummary[] }>({
    queryKey: ["sft-trajectories", { project: projectId, mine, q }],
    queryFn: () => api("/sft/trajectories", { params: { project_id: projectId, mine, q } }),
    placeholderData: keepPreviousData,
  });
  const hasProjects = (projects.data?.items.length ?? 0) > 0;

  return (
    <div>
      <PageHeader
        title="Authoring"
        description="Your trajectories. Every change is saved at once, so a draft can be closed and picked up again later."
        actions={
          can.sftWrite &&
          hasProjects && (
            <Button asChild variant="primary">
              <Link href={`/sft/authoring/new${projectId ? `?project=${projectId}` : ""}`}>
                <Plus />
                New trajectory
              </Link>
            </Button>
          )
        }
      />
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <div className="relative w-64">
          <Search className="pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-subtle" />
          <Input aria-label="Search trajectories" className="pl-7" placeholder="Search by title or task" value={search} onChange={(event) => setSearch(event.target.value)} />
        </div>
        <Select aria-label="Project" className="w-56" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
          <option value="">All projects</option>
          {(projects.data?.items ?? []).map((project) => (
            <option key={project.id} value={project.id}>
              {project.name}
            </option>
          ))}
        </Select>
        {can.sftWrite && <Checkbox checked={everyone} onChange={setEveryone} label="Show everyone's" />}
      </div>
      <QueryState query={trajectories}>
        {(data) => (
          <Card>
            <TrajectoryTable
              rows={data.items}
              empty={
                <Empty
                  title={q || projectId ? "Nothing matches" : mine ? "You have not written a trajectory yet" : "No trajectories yet"}
                  description={
                    !can.sftWrite
                      ? "Writing trajectories needs the annotator, reviewer or researcher role."
                      : hasProjects
                        ? "Start one: choose a project and a gym, write what the user asks, and play the assistant."
                        : "A trajectory belongs to a project. Create a project first."
                  }
                  action={
                    can.sftWrite && !hasProjects ? (
                      <Button asChild variant="primary">
                        <Link href="/sft">Go to projects</Link>
                      </Button>
                    ) : undefined
                  }
                />
              }
            />
          </Card>
        )}
      </QueryState>
    </div>
  );
}
