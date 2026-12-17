"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { DifficultyBadge, Empty, ErrorState, Loading, PageHeader, ScriptedBadge, StatusBadge, ValidationBadge } from "@/components/common";
import { LastReviewBadge } from "@/components/task-reviews";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";
import { Pagination, Table, Td, Th, Tr } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan, useDebounced } from "@/lib/hooks";
import { relativeTime } from "@/lib/utils";

export default function TasksPage() {
  const can = useCan();
  const [filters, setFilters] = React.useState({ q: "", gym_id: "", difficulty: "", category: "", benchmark: "", validation_status: "", source: "", model_id: "", run_status: "", sort: "updated" });
  const [page, setPage] = React.useState(1);
  const q = useDebounced(filters.q);
  const set = (key: keyof typeof filters, value: string) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  };

  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });
  const facets = useQuery({ queryKey: ["task-facets"], queryFn: () => api("/tasks/facets") });
  const params = { ...filters, q, page, page_size: 50 };
  const tasks = useQuery({
    queryKey: ["tasks", params],
    queryFn: () => api("/tasks", { params }),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => ((query.state.data?.items ?? []).some((task: any) => task.validation_pending) ? 3000 : false),
  });

  return (
    <>
      <PageHeader
        title="Tasks"
        description="A task is a request for an agent, the environment it runs in and the verifiers that decide whether it was solved."
        actions={
          can.write && (
            <Button asChild variant="primary" size="sm">
              <Link href="/tasks/new">
                <Plus /> New task
              </Link>
            </Button>
          )
        }
      />
      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b border-border p-2.5">
          <div className="relative min-w-48 flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2 size-4 text-subtle" />
            <Input aria-label="Search tasks" placeholder="Search name, description or id…" className="pl-8" value={filters.q} onChange={(event) => set("q", event.target.value)} />
          </div>
          <Select aria-label="Gym" className="w-40" value={filters.gym_id} onChange={(event) => set("gym_id", event.target.value)}>
            <option value="">All gyms</option>
            {(gyms.data?.items ?? []).map((gym: any) => (
              <option key={gym.id} value={gym.id}>
                {gym.name}
              </option>
            ))}
          </Select>
          <Select aria-label="Difficulty" className="w-32" value={filters.difficulty} onChange={(event) => set("difficulty", event.target.value)}>
            <option value="">Any difficulty</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </Select>
          <Select aria-label="Category" className="w-40" value={filters.category} onChange={(event) => set("category", event.target.value)}>
            <option value="">Any category</option>
            {(facets.data?.categories ?? []).map((category: string) => (
              <option key={category}>{category}</option>
            ))}
          </Select>
          <Select aria-label="Benchmark" className="w-40" value={filters.benchmark} onChange={(event) => set("benchmark", event.target.value)}>
            <option value="">Any benchmark</option>
            {(facets.data?.benchmarks ?? []).map((benchmark: string) => (
              <option key={benchmark}>{benchmark}</option>
            ))}
          </Select>
          <Select aria-label="Validation" className="w-36" value={filters.validation_status} onChange={(event) => set("validation_status", event.target.value)}>
            <option value="">Any validation</option>
            <option value="validated">Validated</option>
            <option value="draft">Not validated</option>
            <option value="invalid">Invalid</option>
          </Select>
          <Select aria-label="Model of the last runs" className="w-40" value={filters.model_id} onChange={(event) => set("model_id", event.target.value)}>
            <option value="">Run by any model</option>
            {(models.data?.items ?? []).map((model: any) => (
              <option key={model.id} value={model.id}>
                {model.display_name}
              </option>
            ))}
          </Select>
          <Select aria-label="Run history" className="w-36" value={filters.run_status} onChange={(event) => set("run_status", event.target.value)}>
            <option value="">Any run history</option>
            <option value="succeeded">Has a successful run</option>
            <option value="failed">Has a failed run</option>
            <option value="error">Has an errored run</option>
            <option value="timed_out">Has a timed-out run</option>
          </Select>
          <Select aria-label="Sort" className="w-36" value={filters.sort} onChange={(event) => set("sort", event.target.value)}>
            <option value="updated">Recently updated</option>
            <option value="created">Recently created</option>
            <option value="name">Name</option>
            <option value="difficulty">Difficulty</option>
          </Select>
        </div>
        {tasks.error && !tasks.data ? (
          <ErrorState error={tasks.error} onRetry={() => tasks.refetch()} />
        ) : !tasks.data ? (
          <Loading />
        ) : tasks.data.items.length === 0 ? (
          <Empty
            title="No tasks match"
            description="Every built-in gym ships validated oracle tasks; clear the filters to see them, or create your own."
            action={
              can.write && (
                <Button asChild size="sm" variant="primary">
                  <Link href="/tasks/new">New task</Link>
                </Button>
              )
            }
          />
        ) : (
          <>
            <Table>
              <thead>
                <tr>
                  <Th>Task</Th>
                  <Th>Gym</Th>
                  <Th>Difficulty</Th>
                  <Th>Category</Th>
                  <Th>Benchmark</Th>
                  <Th>Validation</Th>
                  <Th>Review</Th>
                  <Th>Last run</Th>
                  <Th className="text-right">Updated</Th>
                </tr>
              </thead>
              <tbody>
                {tasks.data.items.map((task: any) => (
                  <Tr key={task.id}>
                    <Td className="max-w-96">
                      <Link href={`/tasks/${task.id}`} className="block truncate font-medium hover:underline">
                        {task.name}
                      </Link>
                      <span className="block truncate text-xs text-muted">{task.description || task.id}</span>
                    </Td>
                    <Td>
                      <Link href={`/gyms/${task.gym_id}`} className="hover:underline">
                        {task.gym_id}
                      </Link>
                      {task.gym_version && <span className="text-xs text-subtle"> @{task.gym_version}</span>}
                    </Td>
                    <Td>
                      <DifficultyBadge difficulty={task.difficulty} />
                    </Td>
                    <Td className="text-muted">{task.category || "—"}</Td>
                    <Td className="text-muted">{task.benchmark || "—"}</Td>
                    <Td>
                      <span className="flex items-center gap-1.5">
                        <ValidationBadge status={task.validation_status} pending={task.validation_pending} stale={task.validation_stale} />
                        {task.source === "builtin" && <Badge tone="outline">built-in</Badge>}
                      </span>
                    </Td>
                    <Td>
                      <LastReviewBadge taskId={task.id} review={task.last_review} />
                    </Td>
                    <Td>
                      {task.last_run ? (
                        <Link href={`/runs/${task.last_run.run_id}`} className="flex items-center gap-1.5">
                          <StatusBadge status={task.last_run.status} />
                          {task.last_run.is_scripted && <ScriptedBadge />}
                          <span className="text-xs text-muted">{task.last_run.run_count} total</span>
                        </Link>
                      ) : (
                        <span className="text-subtle">never run</span>
                      )}
                    </Td>
                    <Td className="whitespace-nowrap text-right text-muted">{relativeTime(task.updated_at)}</Td>
                  </Tr>
                ))}
              </tbody>
            </Table>
            <Pagination page={tasks.data.page} pageSize={tasks.data.page_size} total={tasks.data.total} onPage={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
