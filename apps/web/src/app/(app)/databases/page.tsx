"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cable, GitCompareArrows, Plus, Trash2, Upload } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { Empty, ErrorState, InlineError, Loading, Notice, PageHeader } from "@/components/common";
import { DiffView } from "@/components/db-browser";
import { ConfirmDialog, Dialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardHeader, Field, Input, Mono, Select } from "@/components/ui/primitives";
import { Pagination, Table, Td, Th, Tr } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { bytes, dateTime, num, relativeTime, shortHash } from "@/lib/utils";

const KIND_LABEL: Record<string, string> = { sqlite_upload: "Uploaded SQLite", sql_import: "Imported SQL dump", postgres: "External PostgreSQL", gym_template: "Gym template" };

function DatabasesTab() {
  const can = useCan();
  const queryClient = useQueryClient();
  const databases = useQuery({ queryKey: ["databases"], queryFn: () => api("/databases") });
  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const [mode, setMode] = React.useState<null | "upload" | "import" | "connect">(null);
  const [name, setName] = React.useState("");
  const [connection, setConnection] = React.useState({ host: "", port: "5432", database: "", user: "", password: "", sslmode: "" });
  const [remove, setRemove] = React.useState<any>(null);
  const file = React.useRef<HTMLInputElement>(null);

  const done = (message: string) => {
    toast.success(message);
    setMode(null);
    setName("");
    setConnection({ host: "", port: "5432", database: "", user: "", password: "", sslmode: "" });
    queryClient.invalidateQueries({ queryKey: ["databases"] });
  };
  const add = useMutation({
    mutationFn: () => {
      if (mode === "connect") return api("/databases/connect", { body: { name, host: connection.host, port: Number(connection.port), database: connection.database, user: connection.user, password: connection.password, sslmode: connection.sslmode || undefined } });
      const form = new FormData();
      form.set("file", file.current!.files![0]);
      form.set("name", name || file.current!.files![0].name);
      return api(mode === "upload" ? "/databases/upload" : "/databases/import", { form });
    },
    onSuccess: () => done(mode === "connect" ? "Database connected (read-only)" : "Database registered"),
  });
  const drop = useMutation({
    mutationFn: (id: string) => api(`/databases/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setRemove(null);
      toast.success("Database removed");
      queryClient.invalidateQueries({ queryKey: ["databases"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  return (
    <>
      <Card className="mb-4">
        <CardHeader title="Gym template databases" description="Each gym owns a template built from its schema and seed. Runs and environment instances get private copies; the template itself is never modified by an agent." />
        {!gyms.data ? (
          <Loading />
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>Gym</Th>
                <Th>Engine</Th>
                <Th>Version</Th>
                <Th />
              </tr>
            </thead>
            <tbody>
              {gyms.data.items.filter((gym: any) => gym.active_version).map((gym: any) => (
                <Tr key={gym.id}>
                  <Td className="font-medium">{gym.name}</Td>
                  <Td className="text-muted">{gym.database_engine}</Td>
                  <Td className="font-mono text-[12px]">{gym.active_version}</Td>
                  <Td className="text-right">
                    <Button asChild size="sm" variant="ghost">
                      <Link href={`/gyms/${gym.id}?tab=database`}>Browse, query, reset</Link>
                    </Button>
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>

      <Card>
        <CardHeader
          title="Registered databases"
          description="Uploaded SQLite files and imported SQL dumps can be used as a task's initial state or as a gym's database. External PostgreSQL databases are read-only."
          actions={
            can.write && (
              <>
                <Button size="sm" onClick={() => setMode("upload")}>
                  <Upload /> Upload SQLite
                </Button>
                <Button size="sm" onClick={() => setMode("import")}>
                  <Plus /> Import SQL dump
                </Button>
                {can.admin && (
                  <Button size="sm" onClick={() => setMode("connect")}>
                    <Cable /> Connect PostgreSQL
                  </Button>
                )}
              </>
            )
          }
        />
        {databases.error ? (
          <ErrorState error={databases.error} onRetry={() => databases.refetch()} />
        ) : !databases.data ? (
          <Loading />
        ) : databases.data.items.length === 0 ? (
          <Empty title="No databases registered" description="Upload a SQLite file or import a SQL dump to use your own data as the starting state of a task." />
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>Name</Th>
                <Th>Kind</Th>
                <Th>Gym</Th>
                <Th className="text-right">Tables</Th>
                <Th className="text-right">Size</Th>
                <Th>Status</Th>
                <Th>Added</Th>
                <Th />
              </tr>
            </thead>
            <tbody>
              {databases.data.items.map((database: any) => (
                <Tr key={database.id}>
                  <Td>
                    <Link href={`/databases/${database.id}`} className="font-medium hover:underline">
                      {database.name}
                    </Link>
                  </Td>
                  <Td className="text-muted">{KIND_LABEL[database.kind] ?? database.kind}</Td>
                  <Td>{database.gym_id ? <Link href={`/gyms/${database.gym_id}`} className="hover:underline">{database.gym_id}</Link> : <span className="text-subtle">—</span>}</Td>
                  <Td className="tabular text-right">{num(database.table_count)}</Td>
                  <Td className="tabular text-right">{bytes(database.size_bytes)}</Td>
                  <Td>
                    <Badge tone={database.status === "ready" ? "success" : "warning"}>{database.status}</Badge>
                  </Td>
                  <Td className="text-muted">{relativeTime(database.created_at)}</Td>
                  <Td className="text-right">
                    {can.write && (
                      <Button size="icon" variant="ghost" aria-label={`Remove ${database.name}`} onClick={() => setRemove(database)}>
                        <Trash2 />
                      </Button>
                    )}
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>

      <Dialog
        open={mode !== null}
        onOpenChange={(open) => !open && setMode(null)}
        title={mode === "upload" ? "Upload a SQLite database" : mode === "import" ? "Import a SQL dump" : "Connect an external PostgreSQL database"}
        description={
          mode === "connect"
            ? "Read-only access for browsing and querying. The password is stored encrypted and is never shown again."
            : mode === "import"
              ? "The dump is executed into a new, empty SQLite database. Statements that reach outside it (ATTACH, extensions, PRAGMAs) are rejected."
              : "The file is checked (SQLite format, integrity, foreign keys) before it is registered."
        }
        size="sm"
        footer={
          <>
            <Button onClick={() => setMode(null)}>Cancel</Button>
            <Button variant="primary" loading={add.isPending} onClick={() => add.mutate()}>
              {mode === "connect" ? "Connect" : "Upload"}
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-3">
          <Field label="Name" required={mode === "connect"}>
            <Input value={name} onChange={(event) => setName(event.target.value)} placeholder={mode === "connect" ? "Reporting replica" : "Defaults to the file name"} />
          </Field>
          {mode === "connect" ? (
            <>
              <div className="grid grid-cols-3 gap-3">
                <Field label="Host" className="col-span-2">
                  <Input value={connection.host} onChange={(event) => setConnection({ ...connection, host: event.target.value })} />
                </Field>
                <Field label="Port">
                  <Input type="number" value={connection.port} onChange={(event) => setConnection({ ...connection, port: event.target.value })} />
                </Field>
              </div>
              <Field label="Database">
                <Input value={connection.database} onChange={(event) => setConnection({ ...connection, database: event.target.value })} />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="User">
                  <Input autoComplete="off" value={connection.user} onChange={(event) => setConnection({ ...connection, user: event.target.value })} />
                </Field>
                <Field label="Password">
                  <Input type="password" autoComplete="new-password" value={connection.password} onChange={(event) => setConnection({ ...connection, password: event.target.value })} />
                </Field>
              </div>
              <Field label="SSL mode" hint="e.g. require, verify-full">
                <Input value={connection.sslmode} onChange={(event) => setConnection({ ...connection, sslmode: event.target.value })} />
              </Field>
              <Notice tone="warning">Use a database role that only has SELECT rights. The platform additionally opens read-only transactions and validates every statement.</Notice>
            </>
          ) : (
            <Field label="File">
              <input ref={file} type="file" accept={mode === "upload" ? ".sqlite,.sqlite3,.db" : ".sql,.txt"} className="text-[13px]" />
            </Field>
          )}
          <InlineError error={add.error} />
        </div>
      </Dialog>
      <ConfirmDialog
        open={!!remove}
        onOpenChange={(open) => !open && setRemove(null)}
        title={`Remove ${remove?.name}?`}
        description="The registration (and an uploaded file) is removed. Snapshots already taken from it and runs that started from it keep their data."
        confirmLabel="Remove database"
        danger
        loading={drop.isPending}
        onConfirm={() => remove && drop.mutate(remove.id)}
      />
    </>
  );
}

function SnapshotsTab() {
  const can = useCan();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [gymId, setGymId] = React.useState("");
  const [source, setSource] = React.useState("");
  const [page, setPage] = React.useState(1);
  const [picked, setPicked] = React.useState<string[]>([]);
  const [compare, setCompare] = React.useState<null | [string, string]>(null);
  const [remove, setRemove] = React.useState<any>(null);
  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const snapshots = useQuery({ queryKey: ["snapshots", "list", gymId, source, page], queryFn: () => api("/snapshots", { params: { gym_id: gymId, source, page, page_size: 50 } }) });
  const diff = useQuery({ queryKey: ["snapshot-compare", compare], queryFn: () => api("/snapshots/compare", { params: { a: compare![0], b: compare![1] } }), enabled: !!compare, retry: false });

  const restore = useMutation({
    mutationFn: (id: string) => api(`/snapshots/${id}/restore`, { body: {} }),
    onSuccess: (created) => {
      toast.success("Opened as a new environment instance");
      router.push(`/tools?gym=${created.instance.gym_id}&instance=${created.instance.id}`);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const drop = useMutation({
    mutationFn: (id: string) => api(`/snapshots/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setRemove(null);
      toast.success("Snapshot deleted");
      queryClient.invalidateQueries({ queryKey: ["snapshots"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const toggle = (id: string) => setPicked((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current.slice(-1), id]));

  return (
    <Card>
      <CardHeader
        title="Snapshots"
        description="Content-addressed copies of a database state: gym templates, environment instances and the final state of runs. Identical states share one stored copy."
        actions={
          <Button size="sm" variant="primary" disabled={picked.length !== 2} onClick={() => setCompare([picked[0], picked[1]])}>
            <GitCompareArrows /> Compare selected
          </Button>
        }
      />
      <div className="flex flex-wrap items-center gap-2 border-b border-border p-2.5">
        <Select aria-label="Gym" className="w-48" value={gymId} onChange={(event) => { setGymId(event.target.value); setPage(1); }}>
          <option value="">All gyms</option>
          {(gyms.data?.items ?? []).map((gym: any) => (
            <option key={gym.id} value={gym.id}>
              {gym.name}
            </option>
          ))}
        </Select>
        <Select aria-label="Source" className="w-44" value={source} onChange={(event) => { setSource(event.target.value); setPage(1); }}>
          <option value="">Any source</option>
          {(snapshots.data?.sources ?? []).map((item: string) => (
            <option key={item} value={item}>
              {item.replaceAll("_", " ")}
            </option>
          ))}
        </Select>
        <span className="text-xs text-muted">Tick two snapshots to compare them.</span>
      </div>
      {snapshots.error ? (
        <ErrorState error={snapshots.error} onRetry={() => snapshots.refetch()} />
      ) : !snapshots.data ? (
        <Loading />
      ) : snapshots.data.items.length === 0 ? (
        <Empty title="No snapshots" description="Snapshots are created when a run finishes, and on demand from a gym's template or a Tool Explorer instance." />
      ) : (
        <>
          <Table>
            <thead>
              <tr>
                <Th className="w-8" />
                <Th>Label</Th>
                <Th>Gym</Th>
                <Th>Source</Th>
                <Th>State hash</Th>
                <Th className="text-right">Size</Th>
                <Th>Created</Th>
                <Th />
              </tr>
            </thead>
            <tbody>
              {snapshots.data.items.map((snapshot: any) => (
                <Tr key={snapshot.id}>
                  <Td>
                    <input type="checkbox" className="accent-[var(--accent)]" aria-label={`Select ${snapshot.label || snapshot.id}`} checked={picked.includes(snapshot.id)} onChange={() => toggle(snapshot.id)} />
                  </Td>
                  <Td>
                    <Link href={`/snapshots/${snapshot.id}`} className="font-medium hover:underline">
                      {snapshot.label || snapshot.id}
                    </Link>
                    {!snapshot.available && <Badge tone="warning" className="ml-1.5">data removed</Badge>}
                  </Td>
                  <Td className="text-muted">
                    {snapshot.gym_id}@{snapshot.gym_version}
                  </Td>
                  <Td>
                    {snapshot.run_id ? (
                      <Link href={`/runs/${snapshot.run_id}`} className="hover:underline">
                        run final state
                      </Link>
                    ) : (
                      snapshot.source.replaceAll("_", " ")
                    )}
                  </Td>
                  <Td>
                    <Mono>{shortHash(snapshot.snapshot_hash, 12)}</Mono>
                  </Td>
                  <Td className="tabular text-right">{bytes(snapshot.size_bytes)}</Td>
                  <Td className="text-muted">{dateTime(snapshot.created_at)}</Td>
                  <Td className="text-right">
                    {can.write && (
                      <span className="flex justify-end gap-1">
                        <Button size="sm" variant="ghost" disabled={!snapshot.available} loading={restore.isPending && restore.variables === snapshot.id} onClick={() => restore.mutate(snapshot.id)}>
                          Restore
                        </Button>
                        <Button size="icon" variant="ghost" aria-label="Delete snapshot" onClick={() => setRemove(snapshot)}>
                          <Trash2 />
                        </Button>
                      </span>
                    )}
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
          <Pagination page={snapshots.data.page} pageSize={snapshots.data.page_size} total={snapshots.data.total} onPage={setPage} />
        </>
      )}

      <Dialog open={!!compare} onOpenChange={(open) => !open && setCompare(null)} title="Snapshot diff" description={diff.data ? `${diff.data.a.label || diff.data.a.id} → ${diff.data.b.label || diff.data.b.id}` : undefined} size="xl">
        {diff.error ? (
          <ErrorState error={diff.error} />
        ) : !diff.data ? (
          <Loading />
        ) : (
          <div className="flex flex-col gap-3">
            {(diff.data.tables_only_in_a.length > 0 || diff.data.tables_only_in_b.length > 0) && (
              <Notice tone="warning">
                The schemas differ. Only in the first: {diff.data.tables_only_in_a.join(", ") || "—"}. Only in the second: {diff.data.tables_only_in_b.join(", ") || "—"}.
              </Notice>
            )}
            <DiffView diff={diff.data.diff} />
          </div>
        )}
      </Dialog>
      <ConfirmDialog
        open={!!remove}
        onOpenChange={(open) => !open && setRemove(null)}
        title="Delete this snapshot?"
        description="The record is removed. The stored data is kept for as long as a task, run or another snapshot record still refers to the same state. Snapshots used by tasks cannot be deleted."
        confirmLabel="Delete snapshot"
        danger
        loading={drop.isPending}
        onConfirm={() => remove && drop.mutate(remove.id)}
      />
    </Card>
  );
}

export default function DatabasesPage() {
  return (
    <>
      <PageHeader title="Databases" description="Gym templates, your own databases and snapshots of database states. All access from here is read-only; credentials never reach the browser." />
      <Tabs defaultValue="databases">
        <TabsList>
          <TabsTrigger value="databases">Databases</TabsTrigger>
          <TabsTrigger value="snapshots">Snapshots</TabsTrigger>
        </TabsList>
        <TabsContent value="databases">
          <DatabasesTab />
        </TabsContent>
        <TabsContent value="snapshots">
          <SnapshotsTab />
        </TabsContent>
      </Tabs>
    </>
  );
}
