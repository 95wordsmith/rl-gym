"use client";

/**
 * Seed databases of a gym (several per gym: browse, upload, choose the default, reset, delete) and the
 * tool-test panel (run every tool against a seed database using the gym's test cases).
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, CheckCircle2, CircleSlash, FlaskConical, RotateCcw, Star, Trash2, Upload, XCircle } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { ApiError, api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { bytes, dateTime, duration, num, relativeTime } from "@/lib/utils";

import { Empty, ErrorState, InlineError, Loading, Notice, Stat } from "./common";
import { ContextPicker, type ContextChoice } from "./context-picker";
import { DbBrowser, type DbSource } from "./db-browser";
import { ConfirmDialog, Dialog } from "./ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Checkbox, Field, Input, Mono, Select, Textarea } from "./ui/primitives";
import { Table, Td, Th, Tr } from "./ui/table";

type SeedAction = { kind: "reset" | "delete" | "default"; seed: any } | { kind: "reset-all" };

function principalLabel(principal: any): string {
  if (!principal) return "—";
  if (principal.error) return "not found";
  return `${principal.name ?? principal.user_id}${principal.role ? ` — ${principal.role}` : ""}`;
}

// ------------------------------------------------------------------------------------------ upload dialog
function CheckResult({ result }: { result: any }) {
  if (!result) return null;
  const filled = Object.entries(result.tables ?? {}).filter(([, count]) => Number(count) > 0);
  return (
    <div className="flex flex-col gap-2">
      {result.compatible ? (
        <Notice tone="success">
          This file fits the gym&apos;s database: {num(result.total_rows)} rows in {filled.length} of {result.table_count} tables. The agent would act as{" "}
          <strong>{principalLabel(result.principal)}</strong>.
        </Notice>
      ) : (
        <div role="alert" className="rounded-md border border-danger/30 bg-danger-soft px-2.5 py-1.5 text-xs text-danger">
          <p className="font-medium">This file does not fit the gym&apos;s database.</p>
          <ul className="mt-1 list-disc pl-4">
            {(result.problems ?? []).slice(0, 12).map((problem: string, index: number) => (
              <li key={index}>{problem}</li>
            ))}
          </ul>
        </div>
      )}
      {(result.notes ?? []).length > 0 && (
        <Notice tone="warning">
          <p className="font-medium">Worth knowing</p>
          <ul className="mt-1 list-disc pl-4">
            {result.notes.slice(0, 12).map((note: string, index: number) => (
              <li key={index}>{note}</li>
            ))}
          </ul>
        </Notice>
      )}
    </div>
  );
}

function UploadSeedDialog({ gymId, open, onOpenChange, formats }: { gymId: string; open: boolean; onOpenChange: (open: boolean) => void; formats: string[] }) {
  const can = useCan();
  const queryClient = useQueryClient();
  const file = React.useRef<HTMLInputElement>(null);
  const [hasFile, setHasFile] = React.useState(false);
  const [draft, setDraft] = React.useState({ name: "", seed_id: "", description: "", initial_time: "", acting_user_ref: "", make_default: false });
  const [checked, setChecked] = React.useState<any>(null);
  const [failure, setFailure] = React.useState<unknown>(null);

  const form = (): FormData => {
    const data = new FormData();
    data.set("file", file.current!.files![0]);
    for (const key of ["name", "seed_id", "description", "initial_time", "acting_user_ref"] as const) {
      if (draft[key].trim()) data.set(key, draft[key].trim());
    }
    return data;
  };
  const reset = () => {
    setDraft({ name: "", seed_id: "", description: "", initial_time: "", acting_user_ref: "", make_default: false });
    setChecked(null);
    setFailure(null);
    setHasFile(false);
  };
  const check = useMutation({
    mutationFn: () => api(`/gyms/${gymId}/seeds/check`, { form: form() }),
    onSuccess: (result) => {
      setChecked(result);
      setFailure(null);
    },
    onError: (error) => setFailure(error),
  });
  const add = useMutation({
    mutationFn: () => {
      const data = form();
      if (draft.make_default) data.set("make_default", "true");
      return api(`/gyms/${gymId}/seeds`, { form: data });
    },
    onSuccess: (created) => {
      toast.success(`Seed database “${created.name}” added (${num(created.template?.total_rows)} rows)`);
      queryClient.invalidateQueries({ queryKey: ["gym-seeds", gymId] });
      queryClient.invalidateQueries({ queryKey: ["gym-tool-tests", gymId] });
      queryClient.invalidateQueries({ queryKey: ["gym", gymId] });
      reset();
      onOpenChange(false);
    },
    onError: (error) => {
      setFailure(error);
      // The API lists every statement that did not load: show them like a failed check.
      if (error instanceof ApiError && error.details?.problems) setChecked({ compatible: false, problems: error.details.problems, notes: error.details.notes ?? [] });
    },
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) reset();
        onOpenChange(next);
      }}
      title="Add a seed database"
      description="Upload data that matches this gym's tables. The file is loaded into a throwaway copy of the schema first and only stored when every row fits."
      size="md"
      footer={
        <>
          <Button onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!hasFile} loading={check.isPending} onClick={() => check.mutate()}>
            Check file
          </Button>
          <Button variant="primary" disabled={!hasFile} loading={add.isPending} onClick={() => add.mutate()}>
            Add database
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <Field label="File" required hint={`A SQL script of INSERT statements, or a SQLite database file (${formats.join(", ")}). Only data is accepted: a script that creates, alters or drops tables is refused.`}>
          <input
            ref={file}
            type="file"
            aria-label="Seed file"
            accept={formats.join(",")}
            className="text-xs file:mr-2 file:rounded-md file:border file:border-border file:bg-background file:px-2 file:py-1 file:text-xs"
            onChange={(event) => {
              setHasFile(!!event.target.files?.length);
              setChecked(null);
              setFailure(null);
            }}
          />
        </Field>
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Name" hint="Shown wherever a database is chosen.">
            <Input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} placeholder="Europe office" />
          </Field>
          <Field label="Short id" hint="Letters, digits, - and _. Derived from the name when left empty.">
            <Input value={draft.seed_id} onChange={(event) => setDraft({ ...draft, seed_id: event.target.value })} placeholder="europe" />
          </Field>
        </div>
        <Field label="Description">
          <Textarea rows={2} value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} placeholder="What is different about this data?" />
        </Field>
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Start time" hint="The frozen clock of episodes on this database. Empty = the gym's own start time.">
            <Input value={draft.initial_time} onChange={(event) => setDraft({ ...draft, initial_time: event.target.value })} placeholder="2026-03-01T09:00:00Z" />
          </Field>
          <Field label="Acting user" hint="table:primary key of the user the agent acts as. Empty = the gym's own rule.">
            <Input value={draft.acting_user_ref} onChange={(event) => setDraft({ ...draft, acting_user_ref: event.target.value })} placeholder="users:12" />
          </Field>
        </div>
        {can.admin && <Checkbox checked={draft.make_default} onChange={(make_default) => setDraft({ ...draft, make_default })} label="Make this the gym's default database" />}
        <CheckResult result={checked} />
        {failure !== null && !(failure instanceof ApiError && failure.details?.problems) && <InlineError error={failure} />}
      </div>
    </Dialog>
  );
}

// --------------------------------------------------------------------------------------- seed databases
export function GymDatabases({ gymId, gym }: { gymId: string; gym: any }) {
  const can = useCan();
  const queryClient = useQueryClient();
  const seeds = useQuery({ queryKey: ["gym-seeds", gymId], queryFn: () => api(`/gyms/${gymId}/seeds`) });
  const [chosen, setChosen] = React.useState("");
  const [uploadOpen, setUploadOpen] = React.useState(false);
  const [confirm, setConfirm] = React.useState<SeedAction | null>(null);

  const items: any[] = seeds.data?.items ?? [];
  const selected: string = items.some((seed) => seed.id === chosen) ? chosen : (seeds.data?.default_seed_id ?? "");
  const current = items.find((seed) => seed.id === selected);
  const database = useQuery({
    queryKey: ["gym-db-schema", gymId, selected, current?.template?.built_at],
    queryFn: () => api(`/gyms/${gymId}/database`, { params: { seed_id: selected } }),
    enabled: !!selected && !!current?.template?.available,
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["gym-seeds", gymId] });
    queryClient.invalidateQueries({ queryKey: ["gym-db", gymId] });
    queryClient.invalidateQueries({ queryKey: ["gym-db-schema", gymId] });
    queryClient.invalidateQueries({ queryKey: ["gym-tool-tests", gymId] });
    queryClient.invalidateQueries({ queryKey: ["gym", gymId] });
  };
  const act = useMutation({
    mutationFn: (action: SeedAction) => {
      if (action.kind === "reset-all") return api(`/gyms/${gymId}/seeds/reset`, { method: "POST" });
      if (action.kind === "reset") return api(`/gyms/${gymId}/seeds/${action.seed.id}/reset`, { method: "POST" });
      if (action.kind === "delete") return api(`/gyms/${gymId}/seeds/${action.seed.id}`, { method: "DELETE" });
      return api(`/gyms/${gymId}/default-seed`, { method: "PUT", body: { seed_id: action.seed.id } });
    },
    onSuccess: (result, action) => {
      if (action.kind === "reset-all" && result.failed) toast.error(`${result.failed} database(s) could not be rebuilt`);
      else {
        const queued = Number(result.tasks_queued_for_validation ?? 0);
        const message = { "reset-all": "Every seed database was rebuilt from its seed", reset: "Database rebuilt from its seed", delete: "Seed database deleted", default: "Default database changed" }[action.kind];
        toast.success(queued > 0 ? `${message} — ${num(queued)} task(s) are being validated again` : message);
      }
      setConfirm(null);
      refresh();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const snapshot = useMutation({
    mutationFn: () => api(`/gyms/${gymId}/snapshots`, { body: { label: `${gym.name} — ${current?.name ?? selected}`, seed_id: selected } }),
    onSuccess: () => toast.success("Snapshot saved (Databases → Snapshots)"),
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (seeds.error && !seeds.data) return <ErrorState error={seeds.error} onRetry={() => seeds.refetch()} />;
  if (!seeds.data) return <Loading />;

  const source: DbSource = {
    key: ["gym-db", gymId, gym.version, selected, current?.template?.built_at],
    tables: database.data?.schema?.tables ?? [],
    rows: (target, page, pageSize) => ({ path: `/gyms/${gymId}/database/tables/${target.table}`, params: { page, page_size: pageSize, seed_id: selected } }),
    queryPath: can.write ? `/gyms/${gymId}/database/query?seed_id=${encodeURIComponent(selected)}` : undefined,
  };
  const confirmSeed = confirm && confirm.kind !== "reset-all" ? confirm.seed : null;

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader
          title={
            <span className="flex items-center gap-2">
              Seed databases <Badge tone="neutral">{items.length}</Badge>
            </span>
          }
          description="Named starting states of this gym. All of them share the gym's tables, so every tool and task works on each. Runs and environment instances always get a private copy — the databases listed here are never changed by an agent."
          actions={
            <>
              {can.admin && items.length > 1 && (
                <Button size="sm" onClick={() => setConfirm({ kind: "reset-all" })}>
                  <RotateCcw /> Reset all
                </Button>
              )}
              {can.write && (
                <Button size="sm" variant="primary" onClick={() => setUploadOpen(true)}>
                  <Upload /> Add seed database
                </Button>
              )}
            </>
          }
        />
        <Table>
          <thead>
            <tr>
              <Th>Database</Th>
              <Th>Origin</Th>
              <Th className="text-right">Rows</Th>
              <Th>Starts at</Th>
              <Th>Agent acts as</Th>
              <Th className="text-right">Tasks</Th>
              <Th />
            </tr>
          </thead>
          <tbody>
            {items.map((seed) => {
              const template = seed.template ?? {};
              return (
                <Tr key={seed.id} className={seed.id === selected ? "bg-accent-soft" : undefined}>
                  <Td>
                    <button type="button" className="text-left" onClick={() => setChosen(seed.id)} aria-label={`Browse ${seed.name}`}>
                      <span className="flex flex-wrap items-center gap-1.5 font-medium">
                        {seed.name}
                        {seed.default && <Badge tone="info">default</Badge>}
                      </span>
                      <Mono className="text-[11.5px] text-muted">{seed.id}</Mono>
                      {seed.description && <span className="block max-w-96 text-xs text-muted">{seed.description}</span>}
                    </button>
                  </Td>
                  <Td>
                    {seed.source?.label === "adversarial" ? (
                      <Badge tone="warning" title="The gym's default data plus a planted instruction, added from the SFT safety files. For safety examples only.">
                        adversarial
                      </Badge>
                    ) : (
                      <Badge tone={seed.origin === "package" ? "outline" : "violet"}>{seed.origin === "package" ? "shipped with the gym" : "uploaded"}</Badge>
                    )}
                    {seed.created_at && <span className="block text-[11px] text-subtle">{relativeTime(seed.created_at)}</span>}
                  </Td>
                  <Td className="tabular text-right">
                    {template.available ? (
                      <>
                        {num(template.total_rows)}
                        <span className="block text-[11px] text-subtle">
                          {template.table_count} tables · {bytes(template.size_bytes)}
                        </span>
                      </>
                    ) : (
                      <Badge tone="warning" title={template.reason}>
                        not built
                      </Badge>
                    )}
                  </Td>
                  <Td className="text-xs text-muted">{template.initial_time ? dateTime(template.initial_time) : "—"}</Td>
                  <Td className="text-xs text-muted">{principalLabel(template.principal)}</Td>
                  <Td className="tabular text-right">{seed.task_count}</Td>
                  <Td className="text-right">
                    <span className="flex justify-end gap-1.5">
                      <Button size="sm" variant={seed.id === selected ? "primary" : "secondary"} onClick={() => setChosen(seed.id)}>
                        Browse
                      </Button>
                      {can.admin && !seed.default && (
                        <Button size="sm" onClick={() => setConfirm({ kind: "default", seed })} title="Use this database wherever “the gym's default” is meant">
                          <Star /> Make default
                        </Button>
                      )}
                      {can.admin && (
                        <Button size="sm" onClick={() => setConfirm({ kind: "reset", seed })}>
                          <RotateCcw /> Reset
                        </Button>
                      )}
                      {can.admin && seed.deletable && (
                        <Button size="sm" variant="danger" onClick={() => setConfirm({ kind: "delete", seed })} aria-label={`Delete ${seed.name}`}>
                          <Trash2 />
                        </Button>
                      )}
                    </span>
                  </Td>
                </Tr>
              );
            })}
          </tbody>
        </Table>
      </Card>

      <div>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <p className="mr-auto text-xs text-muted">
            Browsing <strong>{current?.name ?? selected}</strong>. Required tables: {gym.database.required_tables.join(", ") || "none"}.
          </p>
          {can.write && current?.template?.available && (
            <Button size="sm" onClick={() => snapshot.mutate()} loading={snapshot.isPending}>
              <Camera /> Snapshot this database
            </Button>
          )}
        </div>
        {!current?.template?.available ? (
          <Card>
            <Empty title="This database has not been built yet" description={current?.template?.reason ?? "It is built from the gym's schema and this seed the first time it is needed."} />
          </Card>
        ) : database.error ? (
          <ErrorState error={database.error} onRetry={() => database.refetch()} />
        ) : !database.data ? (
          <Loading />
        ) : (
          <DbBrowser key={selected} source={source} />
        )}
      </div>

      <UploadSeedDialog gymId={gymId} open={uploadOpen} onOpenChange={setUploadOpen} formats={seeds.data.accepted_formats ?? [".sql", ".sqlite"]} />
      <ConfirmDialog
        open={confirm !== null}
        onOpenChange={(open) => !open && setConfirm(null)}
        title={
          confirm?.kind === "reset-all"
            ? "Reset every seed database of this gym?"
            : confirm?.kind === "reset"
              ? `Reset “${confirmSeed?.name}” to its seed?`
              : confirm?.kind === "delete"
                ? `Delete the seed database “${confirmSeed?.name}”?`
                : `Make “${confirmSeed?.name}” the default database?`
        }
        description={
          confirm?.kind === "delete"
            ? "The uploaded file and the database built from it are removed. This cannot be undone. A database that tasks start from cannot be deleted."
            : confirm?.kind === "default"
              ? "Tasks, runs and environment instances that start from “the gym's default” will use this database from now on, and those tasks are validated again on it — one that cannot be solved on this data is marked invalid. Tasks that name a database keep theirs."
              : "The database is rebuilt from the gym's schema and the seed file. Runs and instances that already exist keep their own copies; new ones start from the rebuilt database."
        }
        confirmLabel={confirm?.kind === "delete" ? "Delete database" : confirm?.kind === "default" ? "Make default" : "Reset"}
        danger={confirm?.kind === "delete"}
        loading={act.isPending}
        onConfirm={() => confirm && act.mutate(confirm)}
      />
    </div>
  );
}

// --------------------------------------------------------------------------------------------- tool tests
function ReportView({ report }: { report: any }) {
  const [showAll, setShowAll] = React.useState(false);
  const totals = report.totals ?? {};
  const cases: any[] = report.cases ?? [];
  const failed = cases.filter((item) => !item.passed);
  const skipped = cases.filter((item) => item.skipped);
  const tools: any[] = report.tools ?? [];
  const attention = tools.filter((entry) => entry.status !== "passed");
  const shown = showAll ? tools : attention;
  return (
    <Card>
      <CardHeader
        title={
          <span className="flex flex-wrap items-center gap-2">
            {report.ok ? <CheckCircle2 className="size-4 text-success" /> : <XCircle className="size-4 text-danger" />}
            {report.seed_name ?? report.seed_id}
            <Mono className="text-[11.5px] font-normal text-muted">{report.seed_id}</Mono>
            {report.filtered && <Badge tone="outline">partial run</Badge>}
          </span>
        }
        description={`${num(totals.cases)} cases in ${duration(report.duration_ms)}${report.ran_at ? ` · ${dateTime(report.ran_at)}` : ""}${report.ran_by ? ` · ${report.ran_by}` : ""}`}
      />
      <CardBody className="flex flex-col gap-3">
        {report.error && <InlineError error={report.error} />}
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          <Stat label="Tools passing" value={`${num(totals.tools_passed)} / ${num(totals.tools)}`} tone={totals.tools_failed ? "danger" : "success"} />
          <Stat label="Cases passed" value={num(totals.passed)} tone="success" />
          <Stat label="Cases failed" value={num(totals.failed)} tone={totals.failed ? "danger" : undefined} />
          <Stat label="Cases skipped" value={num(totals.skipped)} hint={totals.skipped ? "The data these cases need is not in this database." : undefined} />
        </div>
        {failed.length > 0 && (
          <div>
            <p className="mb-1 text-xs font-medium text-danger">Failed cases</p>
            <ul className="divide-y divide-border rounded-md border border-danger/30">
              {failed.map((item) => (
                <li key={item.id} className="px-2.5 py-1.5 text-xs">
                  <span className="flex flex-wrap items-center gap-1.5">
                    <Mono className="font-medium">{item.id}</Mono>
                    <Badge tone="outline">{item.tool}</Badge>
                  </span>
                  <ul className="mt-0.5 list-disc pl-4 text-muted">
                    {(item.problems ?? []).map((problem: string, index: number) => (
                      <li key={index} className="break-words">
                        {problem}
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          </div>
        )}
        {skipped.length > 0 && (
          <details className="text-xs">
            <summary className="cursor-pointer text-muted">{skipped.length} skipped case(s)</summary>
            <ul className="mt-1 list-disc pl-4 text-muted">
              {skipped.map((item) => (
                <li key={item.id}>
                  <Mono>{item.id}</Mono> — {item.reason}
                </li>
              ))}
            </ul>
          </details>
        )}
        {attention.length === 0 && tools.length > 0 && <Notice tone="success">Every tested tool passed on this database.</Notice>}
        {shown.length > 0 && (
          <Table>
            <thead>
              <tr>
                <Th>Tool</Th>
                <Th className="text-right">Passed</Th>
                <Th className="text-right">Failed</Th>
                <Th className="text-right">Skipped</Th>
                <Th>Result</Th>
              </tr>
            </thead>
            <tbody>
              {shown.map((entry) => (
                <tr key={entry.tool}>
                  <Td>
                    <Mono>{entry.tool}</Mono>
                  </Td>
                  <Td className="tabular text-right">{entry.passed}</Td>
                  <Td className="tabular text-right">{entry.failed}</Td>
                  <Td className="tabular text-right">{entry.skipped}</Td>
                  <Td>
                    <Badge tone={entry.status === "passed" ? "success" : entry.status === "failed" ? "danger" : "neutral"}>{entry.status === "skipped" ? "not tested" : entry.status}</Badge>
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
        {tools.length > attention.length && (
          <Button size="sm" variant="ghost" className="self-start" onClick={() => setShowAll(!showAll)}>
            {showAll ? "Show only tools that need attention" : `Show all ${tools.length} tool(s)`}
          </Button>
        )}
      </CardBody>
    </Card>
  );
}

const ALL_DATABASES = "__all__";

export function ToolTests({ gymId, gym }: { gymId: string; gym: any }) {
  const can = useCan();
  const queryClient = useQueryClient();
  const overview = useQuery({ queryKey: ["gym-tool-tests", gymId], queryFn: () => api(`/gyms/${gymId}/tool-tests`) });
  const [seedChoice, setSeedChoice] = React.useState("");
  const [tool, setTool] = React.useState("");
  const [principal, setPrincipal] = React.useState<ContextChoice | null>(null);
  const [reports, setReports] = React.useState<any[] | null>(null);
  const oneDatabase = seedChoice !== ALL_DATABASES;

  const run = useMutation({
    mutationFn: () =>
      api(`/gyms/${gymId}/tool-tests`, {
        body: {
          seed_id: seedChoice && oneDatabase ? seedChoice : undefined,
          all_seeds: !oneDatabase,
          tools: tool ? [tool] : undefined,
          principal: oneDatabase && principal ? principal : undefined,
        },
      }),
    onSuccess: (result) => {
      setReports(result.reports);
      queryClient.invalidateQueries({ queryKey: ["gym-tool-tests", gymId] });
      const { passed, failed, skipped } = result.totals;
      if (result.ok) toast.success(`All tool tests passed (${num(passed)} cases${skipped ? `, ${num(skipped)} skipped` : ""})`);
      else toast.error(`${num(failed)} tool test case(s) failed`);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const load = useMutation({
    mutationFn: (seedId: string) => api(`/gyms/${gymId}/tool-tests/report`, { params: { seed_id: seedId } }),
    onSuccess: (result) => setReports(result.report ? [result.report] : []),
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (overview.error && !overview.data) return <ErrorState error={overview.error} onRetry={() => overview.refetch()} />;
  if (!overview.data) return <Loading />;
  const data = overview.data;

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader
          title="Test the tools against a database"
          description={`This gym ships ${num(data.cases)} test cases for its ${data.tools.length} tools. Each case calls a tool on a fresh private copy of the chosen database and checks the answer and the changes it made — nothing here can alter a seed database or a running episode.`}
        />
        <CardBody className="flex flex-col gap-3">
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Database" className="min-w-56">
              <Select
                aria-label="Database to test"
                value={seedChoice}
                onChange={(event) => {
                  setSeedChoice(event.target.value);
                  setPrincipal(null);
                }}
              >
                <option value="">The gym&apos;s default database</option>
                {data.seeds.map((seed: any) => (
                  <option key={seed.seed_id} value={seed.seed_id}>
                    {seed.seed_name || seed.seed_id}
                    {seed.default ? " (default)" : ""}
                  </option>
                ))}
                {data.seeds.length > 1 && <option value={ALL_DATABASES}>Every database ({data.seeds.length})</option>}
              </Select>
            </Field>
            <Field label="Tools" className="min-w-56">
              <Select aria-label="Tools to test" value={tool} onChange={(event) => setTool(event.target.value)}>
                <option value="">All {data.tools.length} tools</option>
                {data.tools.map((entry: any) => (
                  <option key={entry.tool} value={entry.tool}>
                    {entry.tool} ({entry.cases})
                  </option>
                ))}
              </Select>
            </Field>
            {can.write ? (
              <Button variant="primary" loading={run.isPending} onClick={() => run.mutate()}>
                <FlaskConical /> {run.isPending ? "Running…" : "Run tests"}
              </Button>
            ) : (
              <p className="text-xs text-muted">Running tests needs the researcher role.</p>
            )}
          </div>
          {can.write && oneDatabase && (
            <div>
              <ContextPicker gymId={gymId} seedId={seedChoice || null} value={principal} onChange={setPrincipal} label="Context of the test run" />
              {principal && <p className="mt-1 text-xs text-subtle">A run under another context is shown here but does not replace the database&apos;s last complete run.</p>}
            </div>
          )}
          {run.isPending && <Notice>Running the cases — a large gym can take a minute or two. You can keep this tab open and wait.</Notice>}
          {data.untested_tools.length > 0 && (
            <Notice tone="warning">
              {data.untested_tools.length} tool(s) have no test case: {data.untested_tools.join(", ")}
            </Notice>
          )}
          {!gym.trusted && <Notice>This is an uploaded gym: its tools run inside the sandbox, so a test run takes longer.</Notice>}
        </CardBody>
        <Table>
          <thead>
            <tr>
              <Th>Database</Th>
              <Th>Last complete run</Th>
              <Th className="text-right">Passed</Th>
              <Th className="text-right">Failed</Th>
              <Th className="text-right">Skipped</Th>
              <Th>When</Th>
              <Th />
            </tr>
          </thead>
          <tbody>
            {data.seeds.map((seed: any) => (
              <tr key={seed.seed_id}>
                <Td>
                  <span className="font-medium">{seed.seed_name || seed.seed_id}</span> {seed.default && <Badge tone="info">default</Badge>}
                </Td>
                <Td>
                  {seed.last ? (
                    <Badge tone={seed.last.ok ? "success" : "danger"}>{seed.last.ok ? "all tools pass" : "needs attention"}</Badge>
                  ) : (
                    <span className="flex items-center gap-1 text-xs text-muted">
                      <CircleSlash className="size-3.5" /> never tested here
                    </span>
                  )}
                </Td>
                <Td className="tabular text-right">{seed.last ? num(seed.last.totals.passed) : "—"}</Td>
                <Td className="tabular text-right">{seed.last ? num(seed.last.totals.failed) : "—"}</Td>
                <Td className="tabular text-right">{seed.last ? num(seed.last.totals.skipped) : "—"}</Td>
                <Td className="text-xs text-muted">{seed.last ? `${relativeTime(seed.last.ran_at)}${seed.last.ran_by ? ` · ${seed.last.ran_by}` : ""}` : "—"}</Td>
                <Td className="text-right">
                  {seed.last && (
                    <Button size="sm" variant="ghost" loading={load.isPending && load.variables === seed.seed_id} onClick={() => load.mutate(seed.seed_id)}>
                      View report
                    </Button>
                  )}
                </Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
      {reports?.map((report) => <ReportView key={`${report.seed_id}-${report.ran_at}`} report={report} />)}
      {reports?.length === 0 && (
        <Card>
          <Empty title="No stored report" description="Run the tests to produce one." />
        </Card>
      )}
    </div>
  );
}
