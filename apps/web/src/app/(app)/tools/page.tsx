"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, Plus, RotateCcw, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { CopyButton, Empty, ErrorState, JsonPanel, Loading, Notice, PageHeader } from "@/components/common";
import { DbBrowser, DiffView, type DbSource } from "@/components/db-browser";
import { ToolRunner } from "@/components/tool-runner";
import { ToolBadges, ToolSchema } from "@/components/tool-schema";
import { ContextPicker, ContextValues, type ContextChoice } from "@/components/context-picker";
import { ConfirmDialog, Dialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardHeader, Field, Input, Mono, Select } from "@/components/ui/primitives";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import { useCan, useDebounced } from "@/lib/hooks";
import { dateTime, relativeTime, shortHash } from "@/lib/utils";

function Explorer() {
  const search = useSearchParams();
  const can = useCan();
  const queryClient = useQueryClient();
  const [chosenGym, setGymId] = React.useState(search.get("gym") ?? "");
  /** `null` until the user chooses: then the most recently used instance of the gym is open. */
  const [picked, setPicked] = React.useState<string | null>(search.get("instance"));
  const [createOpen, setCreateOpen] = React.useState(false);
  const [deleteOpen, setDeleteOpen] = React.useState(false);
  const [draft, setDraft] = React.useState({ label: "", kind: search.get("kind") === "recording" ? "recording" : "explorer", source: "default", snapshot_id: "", seed_id: "", seed: "", principal: null as ContextChoice | null });
  const [revision, setRevision] = React.useState(0);

  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  // Until a gym is chosen, the first active one is shown.
  const gymId: string = chosenGym || (gyms.data?.items ?? []).find((item: any) => item.active_version)?.id || "";
  const gym = useQuery({ queryKey: ["gym", gymId], queryFn: () => api(`/gyms/${gymId}`), enabled: !!gymId });
  const instances = useQuery({ queryKey: ["envs", gymId], queryFn: () => api("/envs", { params: { gym_id: gymId } }), enabled: !!gymId });
  const list: any[] = instances.data?.items ?? [];
  const instanceId: string = picked ?? list[0]?.id ?? "";
  const snapshots = useQuery({ queryKey: ["snapshots", gymId], queryFn: () => api("/snapshots", { params: { gym_id: gymId, page_size: 100 } }), enabled: !!gymId && createOpen });
  // `revision` changes after every tool call. The previous data stays on screen while the new state loads,
  // so the tool form and its result are not torn down by a refresh.
  const refreshing = { enabled: !!instanceId, retry: false, placeholderData: keepPreviousData } as const;
  const instance = useQuery({ queryKey: ["env", instanceId, revision], queryFn: () => api(`/envs/${instanceId}`), ...refreshing });
  const state = useQuery({ queryKey: ["env-state", instanceId, revision], queryFn: () => api(`/envs/${instanceId}/state`), ...refreshing });
  const diff = useQuery({ queryKey: ["env-diff", instanceId, revision], queryFn: () => api(`/envs/${instanceId}/diff`), ...refreshing });
  const trajectory = useQuery({ queryKey: ["env-trajectory", instanceId, revision], queryFn: () => api(`/envs/${instanceId}/trajectory`), ...refreshing });

  const refresh = () => {
    setRevision((value) => value + 1);
    queryClient.invalidateQueries({ queryKey: ["envs", gymId] });
  };
  const create = useMutation({
    mutationFn: () =>
      api("/envs", {
        body: {
          gym_id: gymId,
          kind: draft.kind,
          label: draft.label,
          seed: draft.seed.trim() === "" ? undefined : Number(draft.seed),
          initial_state:
            draft.source === "snapshot" && draft.snapshot_id
              ? { type: "snapshot", snapshot_id: draft.snapshot_id }
              : draft.source === "seed" && draft.seed_id
                ? { type: "seed_database", seed_id: draft.seed_id }
                : undefined,
          episode_config: draft.principal ? { acting_principal_override: draft.principal } : undefined,
        },
      }),
    onSuccess: (created) => {
      setPicked(created.instance.id);
      setCreateOpen(false);
      refresh();
      toast.success("Environment instance created");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const reset = useMutation({
    mutationFn: () => api(`/envs/${instanceId}/reset`, { body: {} }),
    onSuccess: () => {
      refresh();
      toast.success("Reset to the initial state");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const remove = useMutation({
    mutationFn: () => api(`/envs/${instanceId}`, { method: "DELETE" }),
    onSuccess: () => {
      setPicked(null);
      setDeleteOpen(false);
      refresh();
      toast.success("Instance deleted");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const snapshot = useMutation({
    mutationFn: () => api(`/envs/${instanceId}/snapshots`, { body: { label: `${instance.data?.instance?.label || instanceId} @ step ${instance.data?.episode?.step_index ?? 0}` } }),
    onSuccess: () => toast.success("Snapshot saved. Tasks can start from it (Task form → Initial state)."),
    onError: (error) => toast.error(errorMessage(error)),
  });

  const episode = instance.data?.episode;
  const ended = episode && episode.status !== "active" && episode.status !== "running";
  const source: DbSource | null = state.data
    ? {
        key: ["env-rows", instanceId, revision],
        tables: state.data.tables,
        views: state.data.views,
        rows: (target, page, pageSize, onlyChanged) => ({ path: `/envs/${instanceId}/state`, params: { ...target, page, page_size: pageSize, only_changed: onlyChanged } }),
        diffAware: true,
      }
    : null;

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <div className="flex flex-wrap items-end gap-3 p-3">
          <Field label="Gym" className="w-56">
            <Select
              value={gymId}
              onChange={(event) => {
                setGymId(event.target.value);
                setPicked(null);
              }}
            >
              <option value="">Choose a gym…</option>
              {(gyms.data?.items ?? []).filter((item: any) => item.active_version).map((item: any) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Environment instance" className="min-w-64 flex-1" hint="An isolated copy of the gym's database. Explorer instances never touch a run.">
            <Select value={instanceId} onChange={(event) => setPicked(event.target.value)} disabled={!gymId}>
              <option value="">{list.length ? "Choose an instance…" : "No instances yet — create one"}</option>
              {list.map((item: any) => (
                <option key={item.id} value={item.id}>
                  {item.label || item.id} · {item.kind} · used {relativeTime(item.last_used_at)}
                </option>
              ))}
            </Select>
          </Field>
          {can.write && (
            <div className="flex items-center gap-2 pb-[18px]">
              <Button size="sm" variant="primary" disabled={!gymId} onClick={() => setCreateOpen(true)}>
                <Plus /> New instance
              </Button>
              <Button size="sm" disabled={!instanceId} loading={reset.isPending} onClick={() => reset.mutate()}>
                <RotateCcw /> Reset
              </Button>
              <Button size="sm" disabled={!instanceId} loading={snapshot.isPending} onClick={() => snapshot.mutate()}>
                <Camera /> Save snapshot
              </Button>
              <Button size="sm" variant="danger" disabled={!instanceId} onClick={() => setDeleteOpen(true)}>
                <Trash2 /> Delete
              </Button>
            </div>
          )}
        </div>
        {instance.data && episode && (
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-border px-3 py-2 text-xs text-muted">
            <Badge tone={ended ? "neutral" : "success"}>{episode.status}</Badge>
            <span>
              acting as <span className="text-foreground">{episode.principal?.name ?? episode.principal?.user_id}</span> ({episode.principal?.role})
              <ContextValues context={episode.principal?.context} />
            </span>
            <span>environment time {episode.current_time}</span>
            <span>step {episode.step_index}</span>
            <span>seed {episode.seed}</span>
            <span>
              initial state <Mono>{shortHash(episode.initial_snapshot_hash)}</Mono>
            </span>
            {!episode.writes_allowed && <Badge tone="warning">writes disabled</Badge>}
          </div>
        )}
      </Card>

      {!gymId ? (
        <Card>
          <Empty title="Choose a gym to explore its tools" />
        </Card>
      ) : !instanceId ? (
        <Card>
          <Empty
            title="Create or choose an environment instance"
            description="Tools run against an explicit instance: a private copy of the gym's database that you can reset or delete at any time."
            action={can.write ? <Button size="sm" variant="primary" onClick={() => setCreateOpen(true)}>New instance</Button> : undefined}
          />
        </Card>
      ) : instance.error ? (
        <Card>
          <ErrorState error={instance.error} onRetry={refresh} />
        </Card>
      ) : !gym.data || !instance.data ? (
        <Loading />
      ) : (
        <>
          <Card>
            <ToolRunner
              key={instanceId}
              instanceId={instanceId}
              tools={gym.data.tools}
              initialTool={gym.data.tools.some((item: any) => item.name === search.get("tool")) ? (search.get("tool") ?? undefined) : undefined}
              onExecuted={refresh}
              disabled={!can.write ? "Your role can view environments but not execute tools." : ended ? "This episode has ended. Reset the instance to continue." : undefined}
            />
          </Card>
          <Tabs defaultValue="state">
            <TabsList>
              <TabsTrigger value="state">Database state</TabsTrigger>
              <TabsTrigger value="diff">
                Changes since reset {diff.data && <Badge tone={diff.data.summary.total_changes ? "warning" : "neutral"}>{diff.data.summary.total_changes}</Badge>}
              </TabsTrigger>
              <TabsTrigger value="trajectory">
                Recorded calls {trajectory.data && <Badge tone="neutral">{trajectory.data.steps.length}</Badge>}
              </TabsTrigger>
            </TabsList>
            <TabsContent value="state">{source ? <DbBrowser source={source} /> : state.error ? <ErrorState error={state.error} onRetry={refresh} /> : <Loading />}</TabsContent>
            <TabsContent value="diff">{diff.data ? <DiffView diff={diff.data} /> : diff.error ? <ErrorState error={diff.error} onRetry={refresh} /> : <Loading />}</TabsContent>
            <TabsContent value="trajectory">
              {!trajectory.data ? (
                <Loading />
              ) : trajectory.data.steps.length === 0 ? (
                <Empty title="No tool calls yet" description="Calls you execute are recorded here and can be used as a task's oracle solution." />
              ) : (
                <div className="flex flex-col gap-3">
                  <Card>
                    <CardHeader
                      title="Oracle solution from this session"
                      description={`The ${trajectory.data.oracle_solution.length} successful call(s), in order${trajectory.data.skipped_failed_calls ? `; ${trajectory.data.skipped_failed_calls} failed call(s) left out` : ""}. To use it in a task, take it over in the task form (Golden solution → Edit as JSON).`}
                      actions={<CopyButton value={JSON.stringify(trajectory.data.oracle_solution, null, 2)} label="Copy oracle solution JSON" />}
                    />
                    <div className="p-3">
                      <JsonPanel label="oracle_solution" value={trajectory.data.oracle_solution} defaultOpen />
                    </div>
                  </Card>
                  <Card>
                    <Table>
                      <thead>
                        <tr>
                          <Th className="w-12">#</Th>
                          <Th>Tool</Th>
                          <Th>Status</Th>
                          <Th>Arguments</Th>
                          <Th>Environment time</Th>
                        </tr>
                      </thead>
                      <tbody>
                        {trajectory.data.steps.map((step: any) => (
                          <Tr key={step.step}>
                            <Td className="tabular">{step.step}</Td>
                            <Td>
                              <Mono>{step.tool_name}</Mono>
                            </Td>
                            <Td>
                              <Badge tone={step.status === "ok" ? "success" : "danger"}>{step.error_code ?? step.status}</Badge>
                            </Td>
                            <Td className="max-w-96 truncate font-mono text-[11.5px] text-muted">{JSON.stringify(step.arguments)}</Td>
                            <Td className="text-muted">{step.env_time}</Td>
                          </Tr>
                        ))}
                      </tbody>
                    </Table>
                  </Card>
                </div>
              )}
            </TabsContent>
          </Tabs>
        </>
      )}

      <Dialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        title="New environment instance"
        description={`A private copy of ${gym.data?.name ?? "the gym"}'s database.`}
        size="sm"
        footer={
          <>
            <Button onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button variant="primary" loading={create.isPending} disabled={(draft.source === "snapshot" && !draft.snapshot_id) || (draft.source === "seed" && !draft.seed_id)} onClick={() => create.mutate()}>
              Create
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-3">
          <Field label="Label" hint="So you can find it again.">
            <Input value={draft.label} onChange={(event) => setDraft({ ...draft, label: event.target.value })} placeholder="Refund flow experiments" />
          </Field>
          <Field label="Purpose">
            <Select value={draft.kind} onChange={(event) => setDraft({ ...draft, kind: event.target.value })}>
              <option value="explorer">Explore tools</option>
              <option value="recording">Record an oracle solution</option>
            </Select>
          </Field>
          <Field label="Start from">
            <Select value={draft.source} onChange={(event) => setDraft({ ...draft, source: event.target.value, principal: null })}>
              <option value="default">The gym&apos;s default database</option>
              {(gym.data?.database?.seeds ?? []).length > 1 && <option value="seed">Another seed database of this gym</option>}
              <option value="snapshot">A saved snapshot</option>
            </Select>
          </Field>
          {draft.source === "seed" && (
            <Field label="Seed database" required hint="Every seed database has the gym's tables; the data differs.">
              <Select value={draft.seed_id} onChange={(event) => setDraft({ ...draft, seed_id: event.target.value, principal: null })}>
                <option value="">Choose…</option>
                {(gym.data?.database?.seeds ?? []).map((item: any) => (
                  <option key={item.id} value={item.id}>
                    {item.name || item.id}
                    {item.default ? " (default)" : ""}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          {draft.source === "snapshot" && (
            <Field label="Snapshot" required>
              <Select value={draft.snapshot_id} onChange={(event) => setDraft({ ...draft, snapshot_id: event.target.value })}>
                <option value="">{snapshots.data?.items?.length === 0 ? "No snapshots for this gym" : "Choose…"}</option>
                {(snapshots.data?.items ?? []).map((item: any) => (
                  <option key={item.id} value={item.id}>
                    {item.label || item.id} · {item.source} · {dateTime(item.created_at)}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Field label="Seed" hint="Empty = 0. The same seed gives the same generated ids.">
            <Input type="number" value={draft.seed} onChange={(event) => setDraft({ ...draft, seed: event.target.value })} />
          </Field>
          <ContextPicker
            gymId={gymId || undefined}
            seedId={draft.source === "seed" ? draft.seed_id || null : null}
            seedBased={draft.source === "default" || (draft.source === "seed" && !!draft.seed_id)}
            value={draft.principal}
            onChange={(principal) => setDraft({ ...draft, principal })}
          />
        </div>
      </Dialog>
      <ConfirmDialog open={deleteOpen} onOpenChange={setDeleteOpen} title="Delete this instance?" description="Its database copy and recorded calls are removed. Snapshots saved from it are kept." confirmLabel="Delete instance" danger loading={remove.isPending} onConfirm={() => remove.mutate()} />
    </div>
  );
}

/** One tool of the catalogue: schema, what it returns, how it refuses, and a sample call from the gym's database. */
function CatalogueEntry({ tool }: { tool: any }) {
  const samples = useQuery({ queryKey: ["catalogue-samples", tool.gym_id, tool.name], queryFn: () => api(`/gyms/${tool.gym_id}/tools/${tool.name}/samples`), retry: false, staleTime: 60_000 });
  const sample = samples.data?.samples?.[0];
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <ToolBadges tool={tool} />
      </div>
      <p className="whitespace-pre-line text-[13px]">{tool.description}</p>
      <ToolSchema tool={tool} errors={samples.data?.errors} />
      {sample && <JsonPanel label={`Sample call — ${sample.label}`} value={sample.arguments} defaultOpen maxHeight={260} />}
      <Button asChild size="sm" variant="primary" className="self-start">
        <Link href={`/tools?gym=${tool.gym_id}&tool=${tool.name}`}>Try it in the Tool Explorer</Link>
      </Button>
    </div>
  );
}

function Catalogue() {
  const [q, setQ] = React.useState("");
  const [gymId, setGymId] = React.useState("");
  const [mode, setMode] = React.useState("");
  const [open, setOpen] = React.useState<any>(null);
  const needle = useDebounced(q);
  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const tools = useQuery({ queryKey: ["tools", needle, gymId, mode], queryFn: () => api("/tools", { params: { q: needle, gym_id: gymId, read_only: mode === "" ? undefined : mode === "read" } }) });

  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2 border-b border-border p-2.5">
        <div className="relative min-w-48 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2 size-4 text-subtle" />
          <Input aria-label="Search tools" className="pl-8" placeholder="Search tool names and descriptions…" value={q} onChange={(event) => setQ(event.target.value)} />
        </div>
        <Select aria-label="Gym" className="w-44" value={gymId} onChange={(event) => setGymId(event.target.value)}>
          <option value="">All gyms</option>
          {(gyms.data?.items ?? []).map((gym: any) => (
            <option key={gym.id} value={gym.id}>
              {gym.name}
            </option>
          ))}
        </Select>
        <Select aria-label="Kind" className="w-40" value={mode} onChange={(event) => setMode(event.target.value)}>
          <option value="">Read and write</option>
          <option value="read">Read-only</option>
          <option value="write">State-changing</option>
        </Select>
      </div>
      {tools.error ? (
        <ErrorState error={tools.error} onRetry={() => tools.refetch()} />
      ) : !tools.data ? (
        <Loading />
      ) : tools.data.items.length === 0 ? (
        <Empty title="No tools match" />
      ) : (
        <Table>
          <thead>
            <tr>
              <Th>Tool</Th>
              <Th>Gym</Th>
              <Th>Kind</Th>
              <Th>Parameters</Th>
              <Th>Permissions</Th>
            </tr>
          </thead>
          <tbody>
            {tools.data.items.map((tool: any) => (
              <Tr key={`${tool.gym_id}.${tool.name}`} clickable onClick={() => setOpen(tool)}>
                <Td className="max-w-[28rem]">
                  <Mono className="font-medium">{tool.name}</Mono>
                  <p className="truncate text-xs text-muted">{tool.description}</p>
                </Td>
                <Td>
                  <Link href={`/gyms/${tool.gym_id}`} className="hover:underline" onClick={(event) => event.stopPropagation()}>
                    {tool.gym_name}
                  </Link>
                </Td>
                <Td>
                  <Badge tone={tool.read_only ? "neutral" : "warning"}>{tool.read_only ? "read-only" : "changes state"}</Badge>
                </Td>
                <Td className="max-w-72 truncate font-mono text-[11.5px] text-muted">{tool.parameters.map((parameter: any) => `${parameter.name}${parameter.required ? "*" : ""}`).join(", ") || "—"}</Td>
                <Td className="text-xs text-muted">{tool.permissions.join(", ") || "—"}</Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
      <Dialog open={!!open} onOpenChange={(value) => !value && setOpen(null)} title={open?.name ?? ""} description={open ? open.gym_name : undefined} size="xl">
        {open && (
<CatalogueEntry tool={open} />
        )}
      </Dialog>
    </Card>
  );
}

function ToolsPage() {
  const search = useSearchParams();
  return (
    <>
      <PageHeader title="Tools" description="Call any gym tool by hand in an isolated environment instance, inspect what it returns and what it changed, or browse the tools of every gym." />
      <Tabs key={search.toString()} defaultValue={search.get("view") === "catalogue" ? "catalogue" : "explorer"}>
        <TabsList>
          <TabsTrigger value="explorer">Tool Explorer</TabsTrigger>
          <TabsTrigger value="catalogue">All tools</TabsTrigger>
        </TabsList>
        <TabsContent value="explorer">
          {search.get("kind") === "recording" && <Notice className="mb-3">Recording an oracle solution: create an instance, execute the tool calls that solve the task, then take the session over in the task form (Golden solution → Edit as JSON). It is quicker to solve the task in the task form itself.</Notice>}
          <Explorer />
        </TabsContent>
        <TabsContent value="catalogue">
          <Catalogue />
        </TabsContent>
      </Tabs>
    </>
  );
}

export default function Page() {
  return (
    <React.Suspense fallback={<Loading />}>
      <ToolsPage />
    </React.Suspense>
  );
}
