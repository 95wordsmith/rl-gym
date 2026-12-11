"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { GitCompareArrows, Search } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";

import { Empty, ErrorState, Loading, PageHeader } from "@/components/common";
import { RunTable } from "@/components/run-table";
import { Button, Card, Input, Select } from "@/components/ui/primitives";
import { Pagination } from "@/components/ui/table";
import { api, apiUrl } from "@/lib/api";
import { useDebounced } from "@/lib/hooks";

const STATUSES = ["active", "finished", "queued", "running", "paused", "succeeded", "failed", "error", "timed_out", "cancelled"];

function RunsPage() {
  const router = useRouter();
  const search = useSearchParams();
  const [filters, setFilters] = React.useState({
    q: "",
    status: search.get("status") ?? "",
    gym_id: search.get("gym_id") ?? "",
    model_id: search.get("model_id") ?? "",
    task_id: search.get("task_id") ?? "",
    batch_id: search.get("batch_id") ?? "",
    difficulty: "",
    success: "",
    scripted: "include",
    sort: "created",
  });
  const [page, setPage] = React.useState(1);
  const [selected, setSelected] = React.useState<string[]>([]);
  const q = useDebounced(filters.q);
  const set = (key: keyof typeof filters, value: string) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  };

  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });
  const params = { ...filters, q, page, page_size: 50 };
  const runs = useQuery({
    queryKey: ["runs", params],
    queryFn: () => api("/runs", { params }),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => ((query.state.data?.items ?? []).some((run: any) => ["queued", "running", "paused"].includes(run.status)) ? 3000 : 20_000),
  });

  const toggle = (id: string) => setSelected((current) => (current.includes(id) ? current.filter((item) => item !== id) : current.length >= 4 ? current : [...current, id]));

  return (
    <>
      <PageHeader
        title="Runs"
        description="Every agent execution with its frozen configuration, trajectory and evaluation. Select 2–4 runs to compare them side by side."
        actions={
          <>
            <Button asChild size="sm">
              <a href={apiUrl("/exports/training", { gym_id: filters.gym_id, model_id: filters.model_id, task_id: filters.task_id, batch_id: filters.batch_id, difficulty: filters.difficulty, include_scripted: filters.scripted !== "exclude", format: "native" })}>Export training data (JSONL)</a>
            </Button>
            <Button variant="primary" size="sm" disabled={selected.length < 2} onClick={() => router.push(`/runs/compare?${selected.map((id) => `ids=${id}`).join("&")}`)}>
              <GitCompareArrows /> Compare{selected.length ? ` (${selected.length})` : ""}
            </Button>
          </>
        }
      />
      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b border-border p-2.5">
          <div className="relative min-w-48 flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2 size-4 text-subtle" />
            <Input aria-label="Search runs" placeholder="Search task name or run id…" className="pl-8" value={filters.q} onChange={(event) => set("q", event.target.value)} />
          </div>
          <Select aria-label="Status" className="w-36" value={filters.status} onChange={(event) => set("status", event.target.value)}>
            <option value="">Any status</option>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {status.replace("_", " ")}
              </option>
            ))}
          </Select>
          <Select aria-label="Gym" className="w-40" value={filters.gym_id} onChange={(event) => set("gym_id", event.target.value)}>
            <option value="">All gyms</option>
            {(gyms.data?.items ?? []).map((gym: any) => (
              <option key={gym.id} value={gym.id}>
                {gym.name}
              </option>
            ))}
          </Select>
          <Select aria-label="Model" className="w-44" value={filters.model_id} onChange={(event) => set("model_id", event.target.value)}>
            <option value="">All models</option>
            {(models.data?.items ?? []).map((model: any) => (
              <option key={model.id} value={model.id}>
                {model.display_name}
              </option>
            ))}
          </Select>
          <Select aria-label="Difficulty" className="w-32" value={filters.difficulty} onChange={(event) => set("difficulty", event.target.value)}>
            <option value="">Any difficulty</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </Select>
          <Select aria-label="Result" className="w-28" value={filters.success} onChange={(event) => set("success", event.target.value)}>
            <option value="">Any result</option>
            <option value="true">Passed</option>
            <option value="false">Failed</option>
          </Select>
          <Select aria-label="Scripted runs" className="w-40" value={filters.scripted} onChange={(event) => set("scripted", event.target.value)}>
            <option value="include">Models + scripted</option>
            <option value="exclude">Models only</option>
            <option value="only">Scripted only</option>
          </Select>
          <Select aria-label="Sort" className="w-36" value={filters.sort} onChange={(event) => set("sort", event.target.value)}>
            <option value="created">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="reward">Highest reward</option>
            <option value="duration">Longest</option>
            <option value="cost">Most expensive</option>
          </Select>
        </div>
        {(filters.task_id || filters.batch_id) && (
          <p className="border-b border-border px-3 py-1.5 text-xs text-muted">
            Filtered to {filters.task_id ? `task ${filters.task_id}` : `batch ${filters.batch_id}`}.{" "}
            <button type="button" className="text-accent hover:underline" onClick={() => setFilters((current) => ({ ...current, task_id: "", batch_id: "" }))}>
              Clear
            </button>
          </p>
        )}
        {runs.error && !runs.data ? (
          <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
        ) : !runs.data ? (
          <Loading />
        ) : runs.data.items.length === 0 ? (
          <Empty title="No runs match" description="Start a run from a task page, or run a batch under Rollouts & Benchmarks." />
        ) : (
          <>
            <RunTable runs={runs.data.items} selected={selected} onToggle={toggle} />
            <Pagination page={runs.data.page} pageSize={runs.data.page_size} total={runs.data.total} onPage={setPage} />
          </>
        )}
      </Card>
    </>
  );
}

export default function Page() {
  return (
    <React.Suspense fallback={<Loading />}>
      <RunsPage />
    </React.Suspense>
  );
}
