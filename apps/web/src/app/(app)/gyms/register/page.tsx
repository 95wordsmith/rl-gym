"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, CheckCircle2, Download, Play, Upload, XCircle } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { Empty, ErrorState, InlineError, JsonPanel, Loading, Notice, PageHeader, ValidationBadge } from "@/components/common";
import { SchemaView } from "@/components/db-browser";
import { ToolRunner } from "@/components/tool-runner";
import { Dialog } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Field, Input, Mono, Select, Textarea } from "@/components/ui/primitives";
import { Table, Td, Th } from "@/components/ui/table";
import { api, apiUrl, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { bytes, cn, num } from "@/lib/utils";

const STEPS = ["Info", "Upload package", "Tools", "Database", "Validation"];

function Stepper({ step, reached, onStep }: { step: number; reached: number; onStep: (step: number) => void }) {
  return (
    <ol className="mb-4 flex flex-wrap items-center gap-2">
      {STEPS.map((label, index) => {
        const done = index < reached;
        return (
          <li key={label} className="flex items-center gap-2">
            <button
              type="button"
              disabled={index > reached}
              onClick={() => onStep(index)}
              aria-current={index === step ? "step" : undefined}
              className={cn("flex items-center gap-2 rounded-md border px-2.5 py-1.5 text-[13px] disabled:opacity-50", index === step ? "border-accent bg-accent-soft font-medium" : "border-border hover:bg-surface-2")}
            >
              <span className={cn("flex size-5 items-center justify-center rounded-full text-[11px] font-semibold", done ? "bg-success text-background" : "bg-surface-2 text-muted")}>{done ? <Check className="size-3" /> : index + 1}</span>
              {label}
            </button>
            {index < STEPS.length - 1 && <span className="h-px w-4 bg-border" />}
          </li>
        );
      })}
    </ol>
  );
}

function ToolsStep({ gymId, version, canWrite }: { gymId: string; version: string; canWrite: boolean }) {
  const tools = useQuery({ queryKey: ["gym-version-tools", gymId, version], queryFn: () => api(`/gyms/${gymId}/versions/${version}/tools`) });
  const [instance, setInstance] = React.useState<string | null>(null);
  const [tool, setTool] = React.useState<string | undefined>();
  const open = useMutation({
    mutationFn: (name: string) => (instance ? Promise.resolve({ instance: { id: instance }, name }) : api("/envs", { body: { gym_id: gymId, version, kind: "explorer", label: `Registration test · ${gymId}@${version}` } }).then((created) => ({ ...created, name }))),
    onSuccess: (created: any) => {
      setInstance(created.instance.id);
      setTool(created.name);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (tools.error) return <ErrorState error={tools.error} onRetry={() => tools.refetch()} />;
  if (!tools.data) return <Loading label="Discovering tools in the sandbox…" />;
  const discovery = tools.data.discovery;
  const status: Record<string, { tone: "success" | "danger" | "warning" | "neutral"; label: string }> = { found: { tone: "success", label: "found" }, missing: { tone: "danger", label: "missing" }, failing: { tone: "warning", label: "failing tests" }, unknown: { tone: "neutral", label: "not checked" } };
  return (
    <div className="flex flex-col gap-3">
      {!discovery.available && (
        <Notice tone="warning">
          Implementations could not be checked: {discovery.reason ?? discovery.import_error ?? "the sandbox is not available"}. The tool definitions below come from <Mono>tools.json</Mono>.
        </Notice>
      )}
      {discovery.import_error && <InlineError error={`The package's tool module could not be imported: ${discovery.import_error}`} />}
      <Card>
        <CardHeader title={`${tools.data.tools.length} tools declared`} description="Discovered from the package. Implementations are imported inside the sandbox; nothing from the package runs in the platform itself." />
        <Table>
          <thead>
            <tr>
              <Th>Tool</Th>
              <Th>Parameters (* required)</Th>
              <Th>Returns</Th>
              <Th>Kind</Th>
              <Th>Permissions</Th>
              <Th>Implementation</Th>
              <Th />
            </tr>
          </thead>
          <tbody>
            {tools.data.tools.map((item: any) => {
              const meta = status[item.implementation] ?? status.unknown;
              return (
                <tr key={item.name}>
                  <Td className="max-w-72 align-top">
                    <Mono className="font-medium">{item.name}</Mono>
                    <p className="text-xs text-muted">{item.description}</p>
                  </Td>
                  <Td className="max-w-72 align-top font-mono text-[11.5px] text-muted">{item.parameters.map((parameter: any) => `${parameter.name}${parameter.required ? "*" : ""}: ${parameter.enum ? "enum" : parameter.type}`).join(", ") || "—"}</Td>
                  <Td className="max-w-48 align-top font-mono text-[11.5px] text-muted">{Object.keys(item.output_schema?.properties ?? {}).join(", ") || item.output_schema?.type || "—"}</Td>
                  <Td className="align-top">
                    <Badge tone={item.read_only ? "neutral" : "warning"}>{item.read_only ? "read-only" : "changes state"}</Badge>
                  </Td>
                  <Td className="align-top text-xs text-muted">{item.permissions?.join(", ") || "—"}</Td>
                  <Td className="align-top">
                    <Badge tone={meta.tone}>{meta.label}</Badge>
                    {item.failing_cases?.length > 0 && <p className="mt-0.5 text-xs text-warning">{item.failing_cases.slice(0, 3).join(", ")}</p>}
                  </Td>
                  <Td className="text-right align-top">
                    {canWrite && discovery.available && item.implementation !== "missing" && (
                      <Button size="sm" variant="ghost" loading={open.isPending && open.variables === item.name} onClick={() => open.mutate(item.name)}>
                        <Play /> Test run
                      </Button>
                    )}
                  </Td>
                </tr>
              );
            })}
          </tbody>
        </Table>
      </Card>
      <Dialog open={!!instance && !!tool} onOpenChange={(value) => !value && setTool(undefined)} title="Test run in a sandboxed instance" description="A private copy of this version's database. Each call runs in its own container, so expect a few seconds per call." size="xl">
        {instance && tool && <ToolRunner key={tool} instanceId={instance} tools={tools.data.tools} initialTool={tool} />}
      </Dialog>
    </div>
  );
}

function DatabaseStep({ gymId, version, canWrite, isAdmin }: { gymId: string; version: string; canWrite: boolean; isAdmin: boolean }) {
  const queryClient = useQueryClient();
  const options = useQuery({ queryKey: ["gym-version-db", gymId, version], queryFn: () => api(`/gyms/${gymId}/versions/${version}/database`) });
  const databases = useQuery({ queryKey: ["databases"], queryFn: () => api("/databases") });
  const [selected, setSelected] = React.useState("");
  const [uploadKind, setUploadKind] = React.useState<"upload" | "import">("upload");
  const [name, setName] = React.useState("");
  const file = React.useRef<HTMLInputElement>(null);
  const check = useQuery({ queryKey: ["gym-db-check", gymId, version, selected], queryFn: () => api(`/gyms/${gymId}/versions/${version}/database/check`, { body: { database_id: selected } }), enabled: !!selected, retry: false });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["gym-version-db", gymId, version] });
    queryClient.invalidateQueries({ queryKey: ["gym-version", gymId, version] });
  };
  const use = useMutation({
    mutationFn: (databaseId: string | null) => api(`/gyms/${gymId}/versions/${version}/database`, { method: "PUT", body: { database_id: databaseId } }),
    onSuccess: (_, databaseId) => {
      toast.success(databaseId ? "This database is now the gym's template. Run validation again." : "Back to the package's own schema and seed.");
      refresh();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const upload = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.set("file", file.current!.files![0]);
      form.set("name", name || file.current!.files![0].name);
      return api(uploadKind === "upload" ? "/databases/upload" : "/databases/import", { form });
    },
    onSuccess: (database) => {
      toast.success("Database registered");
      queryClient.invalidateQueries({ queryKey: ["databases"] });
      setSelected(database.id);
      setName("");
      if (file.current) file.current.value = "";
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (options.error) return <ErrorState error={options.error} onRetry={() => options.refetch()} />;
  if (!options.data) return <Loading />;
  const data = options.data;
  const report = check.data;
  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader title="Current database" description={`Engine: ${data.engine}. Required tables: ${data.required_tables.join(", ") || "none declared"}.`} />
        <CardBody className="flex flex-col gap-2">
          <p className="text-[13px]">
            {data.current.source === "database" ? (
              <>
                Using the registered database <span className="font-medium">{data.current.database_name}</span> as the template.
              </>
            ) : (
              <>
                Created from the package: schema <Mono>{data.package_seed.schema}</Mono>
                {data.package_seed.seed && (
                  <>
                    , seed <Mono>{data.package_seed.seed}</Mono>
                  </>
                )}
                {data.package_seed.migrations && (
                  <>
                    , migrations <Mono>{data.package_seed.migrations}</Mono>
                  </>
                )}
                .
              </>
            )}
          </p>
          {data.template.available ? (
            <p className="text-xs text-muted">
              Built: {num(data.template.schema.tables.length)} tables · {num(data.template.total_rows)} rows · {bytes(data.template.size_bytes)}
            </p>
          ) : (
            <p className="text-xs text-muted">Not built yet. It is built in the sandbox during validation (step 5).</p>
          )}
          {data.current.source === "database" && data.editable && canWrite && (
            <Button size="sm" className="self-start" onClick={() => use.mutate(null)} loading={use.isPending}>
              Go back to the package&apos;s schema and seed
            </Button>
          )}
        </CardBody>
        {data.template.available && <SchemaView tables={data.template.schema.tables} />}
      </Card>

      <Card>
        <CardHeader title="Use another database" description="Optional. Upload a SQLite file or a SQL dump, or pick a registered database, and check it against what the gym expects." />
        <CardBody className="flex flex-col gap-3">
          {!data.editable && <Notice>This version is {data.status}; its database can no longer be changed.</Notice>}
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Registered database">
              <Select value={selected} onChange={(event) => setSelected(event.target.value)}>
                <option value="">Choose…</option>
                {(databases.data?.items ?? []).map((database: any) => (
                  <option key={database.id} value={database.id}>
                    {database.name} · {database.kind} · {bytes(database.size_bytes)}
                  </option>
                ))}
              </Select>
            </Field>
            {canWrite && (
              <div className="flex flex-wrap items-end gap-2">
                <Field label="Add one" className="w-36">
                  <Select value={uploadKind} onChange={(event) => setUploadKind(event.target.value as "upload" | "import")}>
                    <option value="upload">SQLite file</option>
                    <option value="import">SQL dump</option>
                  </Select>
                </Field>
                <Field label="Name" className="min-w-32 flex-1">
                  <Input value={name} onChange={(event) => setName(event.target.value)} placeholder="optional" />
                </Field>
                <input ref={file} type="file" className="hidden" accept={uploadKind === "upload" ? ".sqlite,.sqlite3,.db" : ".sql,.txt"} onChange={() => upload.mutate()} />
                <Button size="sm" loading={upload.isPending} onClick={() => file.current?.click()}>
                  <Upload /> Choose file
                </Button>
              </div>
            )}
          </div>
          <p className="text-xs text-subtle">
            Episodes always run on per-run SQLite copies. {isAdmin ? "An external PostgreSQL database can be connected under Databases for inspection, but not used as a gym template." : "Connecting an external PostgreSQL database is an administrator action (Databases)."}
          </p>
          {check.error && <InlineError error={check.error} />}
          {report && (
            <div className="rounded-md border border-border p-3">
              <p className="flex items-center gap-2 font-medium">
                {report.compatible ? <CheckCircle2 className="size-4 text-success" /> : <XCircle className="size-4 text-danger" />}
                {report.compatible ? "Compatible with this gym" : "Not compatible with this gym"}
              </p>
              {report.missing_tables?.length > 0 && <p className="mt-1 text-xs text-danger">Missing required tables: {report.missing_tables.join(", ")}</p>}
              {report.missing_template_tables?.length > 0 && <p className="mt-1 text-xs text-danger">Tables the tools use but this database lacks: {report.missing_template_tables.join(", ")}</p>}
              {report.column_gaps?.length > 0 && <div className="mt-2"><JsonPanel label={`Column differences (${report.column_gaps.length})`} value={report.column_gaps} defaultOpen tone="danger" /></div>}
              {report.note && <p className="mt-1 text-xs text-muted">{report.note}</p>}
              <div className="mt-2">
                <SchemaView tables={report.schema.tables} />
              </div>
              {canWrite && data.editable && (
                <Button size="sm" variant="primary" className="mt-2" disabled={!report.usable_as_template || report.missing_tables?.length > 0} loading={use.isPending} onClick={() => use.mutate(selected)}>
                  Use this database for the gym
                </Button>
              )}
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}

function ValidationStep({ gymId, version, canWrite, isAdmin }: { gymId: string; version: string; canWrite: boolean; isAdmin: boolean }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["gym-version", gymId, version], queryFn: () => api(`/gyms/${gymId}/versions/${version}`), refetchInterval: (state) => (state.state.data?.status === "validating" ? 2000 : false) });
  const status = useQuery({ queryKey: ["system-status"], queryFn: () => api("/system/status") });
  const validate = useMutation({
    mutationFn: () => api(`/gyms/${gymId}/versions/${version}/validate`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["gym-version", gymId, version] }),
    onError: (error) => toast.error(errorMessage(error)),
  });
  const activate = useMutation({
    mutationFn: () => api(`/gyms/${gymId}/versions/${version}/activate`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Gym activated. Its oracle tasks are being validated.");
      queryClient.invalidateQueries({ queryKey: ["gyms"] });
      router.push(`/gyms/${gymId}`);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (query.error) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!query.data) return <Loading />;
  const row = query.data;
  const report = row.validation_report;
  const validating = row.status === "validating";
  const sandbox = status.data?.sandbox;
  return (
    <div className="flex flex-col gap-4">
      {sandbox && !sandbox.available && <Notice tone="warning">The sandbox is not available ({sandbox.detail || "not configured"}). Uploaded gyms can only be validated and run inside it.</Notice>}
      <Card>
        <CardHeader
          title={
            <span className="flex items-center gap-2">
              {gymId}@{version} <ValidationBadge status={row.status} />
            </span>
          }
          description="Manifest, tool schemas, database, environment start-up, every tool test case and every oracle task are checked inside the sandbox. All required checks must pass before the gym can be activated."
          actions={
            canWrite && row.status !== "active" ? (
              <Button size="sm" variant={report ? "secondary" : "primary"} loading={validate.isPending || validating} onClick={() => validate.mutate()}>
                <Play /> {report ? "Validate again" : "Run validation"}
              </Button>
            ) : undefined
          }
        />
        {validating ? (
          <Loading label="Validating in the sandbox… this takes from a few seconds to a few minutes." />
        ) : !report ? (
          <Empty className="py-8" title="Not validated yet" description="Run validation to see every check with its result." />
        ) : (
          <>
            <ul className="divide-y divide-border">
              {report.checks.map((check: any) => (
                <li key={check.id} className="flex items-start gap-2.5 px-3.5 py-2">
                  {check.status === "pass" ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" /> : check.status === "warning" ? <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" /> : <XCircle className="mt-0.5 size-4 shrink-0 text-danger" />}
                  <div className="min-w-0">
                    <p className="font-medium">
                      {check.label} {check.blocking === false && <Badge tone="outline">advisory</Badge>}
                    </p>
                    {check.detail && <p className="whitespace-pre-wrap break-words text-xs text-muted">{check.detail}</p>}
                    {(check.problems ?? []).length > 0 && (
                      <ul className="mt-1 list-disc pl-4 text-xs text-danger">
                        {check.problems.slice(0, 30).map((problem: string, index: number) => (
                          <li key={index} className="break-words">
                            {problem}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </li>
              ))}
            </ul>
            {report.stats && (
              <p className="border-t border-border px-3.5 py-2 text-xs text-muted">
                {num(report.stats.tools)} tools · {num(report.stats.total_rows)} seeded rows · {num(report.stats.tool_cases)} tool cases · {num(report.stats.oracle_tasks)} oracle tasks
              </p>
            )}
          </>
        )}
      </Card>
      {row.status === "validated" && (
        <Card>
          <CardBody className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-medium">Ready to activate</p>
              <p className="text-xs text-muted">Activation makes the gym and its oracle tasks available to everyone. An activated version is immutable. Validation shows that the package behaves as its own tests say; review the code and tasks before activating.</p>
            </div>
            {isAdmin ? (
              <Button variant="primary" loading={activate.isPending} onClick={() => activate.mutate()}>
                Activate gym
              </Button>
            ) : (
              <Badge tone="neutral">An administrator must activate it</Badge>
            )}
          </CardBody>
        </Card>
      )}
      {row.status === "invalid" && <Notice tone="warning">Fix the package and upload it again with the same id and version (versions that were never activated can be replaced), or adjust the database in step 4.</Notice>}
    </div>
  );
}

function Wizard() {
  const can = useCan();
  const search = useSearchParams();
  const router = useRouter();
  const [gymId, setGymId] = React.useState(search.get("gym") ?? "");
  const [version, setVersion] = React.useState(search.get("version") ?? "");
  const uploaded = !!gymId && !!version;
  const [step, setStep] = React.useState(uploaded ? 2 : 0);
  const [info, setInfo] = React.useState({ name: "", description: "", domain: "", version: "", author: "", license: "", documentation: "", instructions: "" });
  const file = React.useRef<HTMLInputElement>(null);
  const [fileName, setFileName] = React.useState("");

  const upload = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.set("file", file.current!.files![0]);
      for (const [key, value] of Object.entries(info)) if (value.trim()) form.set(key, value);
      return api("/gyms/upload", { form });
    },
    onSuccess: (result) => {
      setGymId(result.gym_id);
      setVersion(result.version);
      router.replace(`/gyms/register?gym=${result.gym_id}&version=${result.version}`);
      toast.success(`Uploaded ${result.gym_id}@${result.version} (${result.tools} tools)`);
      setStep(2);
    },
  });

  return (
    <>
      <PageHeader
        breadcrumb={[{ label: "Gyms", href: "/gyms" }, { label: "Register gym" }]}
        title={uploaded ? `Register ${gymId}@${version}` : "Register a gym"}
        description="Upload a gym package, check its tools and database, validate it in the sandbox, then activate it."
        actions={
          <Button asChild size="sm">
            <a href={apiUrl("/gyms/example-package")}>
              <Download /> Example package (ZIP)
            </a>
          </Button>
        }
      />
      <Stepper step={step} reached={uploaded ? 4 : Math.max(step, 1)} onStep={setStep} />

      {step === 0 && (
        <Card>
          <CardHeader title="Gym information" description="Optional. Everything here can also come from the package's gym.json and README; values you enter override the package." />
          <CardBody className="flex flex-col gap-3">
            <div className="grid gap-3 md:grid-cols-2">
              <Field label="Name">
                <Input value={info.name} onChange={(event) => setInfo({ ...info, name: event.target.value })} placeholder="from gym.json" />
              </Field>
              <Field label="Domain">
                <Input value={info.domain} onChange={(event) => setInfo({ ...info, domain: event.target.value })} placeholder="e.g. customer_support" />
              </Field>
              <Field label="Version" hint="Semantic version. An activated version can never be replaced.">
                <Input value={info.version} onChange={(event) => setInfo({ ...info, version: event.target.value })} placeholder="from gym.json" />
              </Field>
              <Field label="Author">
                <Input value={info.author} onChange={(event) => setInfo({ ...info, author: event.target.value })} />
              </Field>
            </div>
            <Field label="Description">
              <Textarea rows={2} value={info.description} onChange={(event) => setInfo({ ...info, description: event.target.value })} />
            </Field>
            <Field label="Documentation (Markdown)" hint="Replaces the package's README: overview, supported operations, constraints.">
              <Textarea rows={5} value={info.documentation} onChange={(event) => setInfo({ ...info, documentation: event.target.value })} />
            </Field>
            <Field label="Environment instructions" hint="Added to the system message of every task of this gym.">
              <Textarea rows={4} value={info.instructions} onChange={(event) => setInfo({ ...info, instructions: event.target.value })} />
            </Field>
            <Button variant="primary" className="self-end" onClick={() => setStep(1)}>
              Continue
            </Button>
          </CardBody>
        </Card>
      )}

      {step === 1 && (
        <Card>
          <CardHeader title="Upload the package" description="A ZIP with gym.json at its root (or inside one top-level folder)." />
          <CardBody className="flex flex-col gap-3">
            <pre className="rounded-md border border-border bg-surface px-3 py-2 font-mono text-[12px] leading-relaxed text-muted">{`gym-package/
  gym.json   README.md
  tools/ (tools.json + implementation)   environment/   database/   migrations/
  seed/   verifiers/   tests/tool_cases.json   tests/oracle_tasks/`}</pre>
            <p className="text-xs text-muted">
              The full format is described in <Mono>docs/GYM_PACKAGE_SPEC.md</Mono>. Check a package before uploading with <Mono>uv run gymctl validate &lt;path&gt;</Mono>, and build the ZIP with <Mono>uv run gymctl pack &lt;path&gt;</Mono>.
            </p>
            <Notice>The archive is unpacked with path, size and entry-count checks. Its code is never executed by the platform itself: tools, seed and verifiers run only inside sandbox containers without network access.</Notice>
            {!can.write ? (
              <Notice tone="warning">Your role cannot upload gyms.</Notice>
            ) : (
              <div className="flex flex-wrap items-center gap-3">
                <input ref={file} type="file" accept=".zip,application/zip" className="hidden" onChange={(event) => setFileName(event.target.files?.[0]?.name ?? "")} />
                <Button onClick={() => file.current?.click()}>
                  <Upload /> Choose ZIP file
                </Button>
                <span className="text-[13px] text-muted">{fileName || "No file chosen"}</span>
                <Button variant="primary" className="ml-auto" disabled={!fileName} loading={upload.isPending} onClick={() => upload.mutate()}>
                  Upload package
                </Button>
              </div>
            )}
            <InlineError error={upload.error} />
            {upload.error && (upload.error as any).details?.problems && <JsonPanel label="Problems found in the package" value={(upload.error as any).details.problems} defaultOpen tone="danger" />}
            {uploaded && (
              <p className="text-xs text-muted">
                Already uploaded: {gymId}@{version}.{" "}
                <button type="button" className="text-accent hover:underline" onClick={() => setStep(2)}>
                  Continue with it
                </button>{" "}
                or upload a corrected package to replace it.
              </p>
            )}
          </CardBody>
        </Card>
      )}

      {step >= 2 && !uploaded && <Card><Empty title="Upload a package first" action={<Button size="sm" onClick={() => setStep(1)}>Go to upload</Button>} /></Card>}
      {step === 2 && uploaded && <ToolsStep gymId={gymId} version={version} canWrite={can.write} />}
      {step === 3 && uploaded && <DatabaseStep gymId={gymId} version={version} canWrite={can.write} isAdmin={can.admin} />}
      {step === 4 && uploaded && <ValidationStep gymId={gymId} version={version} canWrite={can.write} isAdmin={can.admin} />}

      {step >= 2 && uploaded && (
        <div className="mt-4 flex items-center justify-between">
          <Button onClick={() => setStep(step - 1)}>Back</Button>
          {step < 4 ? (
            <Button variant="primary" onClick={() => setStep(step + 1)}>
              Continue
            </Button>
          ) : (
            <Button asChild variant="ghost">
              <Link href="/gyms">Back to gyms</Link>
            </Button>
          )}
        </div>
      )}
    </>
  );
}

export default function Page() {
  return (
    <React.Suspense fallback={<Loading />}>
      <Wizard />
    </React.Suspense>
  );
}
