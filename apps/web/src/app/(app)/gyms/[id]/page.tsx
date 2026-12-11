"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Camera, ListPlus, RotateCcw, Trash2, Wrench } from "lucide-react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { CodeBlock, DifficultyBadge, Empty, ErrorState, JsonPanel, KeyValue, Loading, Markdown, PageHeader, ValidationBadge } from "@/components/common";
import { DbBrowser, type DbSource } from "@/components/db-browser";
import { ConfirmDialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Mono } from "@/components/ui/primitives";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { bytes, dateTime, num, shortHash } from "@/lib/utils";

export default function GymPage() {
  const { id } = useParams<{ id: string }>();
  const requestedTab = useSearchParams().get("tab");
  const can = useCan();
  const queryClient = useQueryClient();
  const [confirm, setConfirm] = React.useState<null | { kind: "reset" } | { kind: "archive" | "delete"; version: string }>(null);
  const query = useQuery({ queryKey: ["gym", id], queryFn: () => api(`/gyms/${id}`) });
  const gym = query.data;

  const act = useMutation({
    mutationFn: (action: NonNullable<typeof confirm>) =>
      action.kind === "reset" ? api(`/gyms/${id}/database/reset`, { method: "POST" }) : action.kind === "archive" ? api(`/gyms/${id}/versions/${action.version}/archive`, { method: "POST" }) : api(`/gyms/${id}/versions/${action.version}`, { method: "DELETE" }),
    onSuccess: (_, action) => {
      toast.success(action.kind === "reset" ? "Template database rebuilt from the seed" : action.kind === "archive" ? "Version archived" : "Version deleted");
      setConfirm(null);
      queryClient.invalidateQueries({ queryKey: ["gym", id] });
      queryClient.invalidateQueries({ queryKey: ["gyms"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const snapshot = useMutation({
    mutationFn: () => api(`/gyms/${id}/snapshots`, { body: { label: `${gym?.name} template` } }),
    onSuccess: () => toast.success("Snapshot of the template saved (Databases → Snapshots)"),
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (query.error && !gym) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!gym) return <Loading />;

  const environment = gym.environment ?? {};
  const tables = gym.database?.schema?.tables ?? [];
  const source: DbSource = {
    key: ["gym-db", id, gym.version],
    tables,
    rows: (target, page, pageSize) => ({ path: `/gyms/${id}/database/tables/${target.table}`, params: { page, page_size: pageSize } }),
    queryPath: can.write ? `/gyms/${id}/database/query` : undefined,
  };
  const readTools = gym.tools.filter((tool: any) => tool.read_only);
  const writeTools = gym.tools.filter((tool: any) => !tool.read_only);

  return (
    <>
      <PageHeader
        breadcrumb={[{ label: "Gyms", href: "/gyms" }, { label: gym.name }]}
        title={
          <span className="flex flex-wrap items-center gap-2">
            {gym.name}
            <ValidationBadge status={gym.status} />
            <Badge tone="outline">v{gym.version}</Badge>
            {gym.trusted ? <Badge tone="outline">built-in</Badge> : <Badge tone="violet">uploaded · runs in sandbox</Badge>}
          </span>
        }
        description={gym.description}
        actions={
          <>
            <Button asChild size="sm">
              <Link href={`/tools?gym=${id}`}>
                <Wrench /> Tool Explorer
              </Link>
            </Button>
            {can.write && (
              <Button asChild size="sm" variant="primary">
                <Link href={`/tasks/new?gym=${id}`}>
                  <ListPlus /> New task
                </Link>
              </Button>
            )}
          </>
        }
      />

      <Tabs defaultValue={["overview", "tools", "database", "tasks", "readme", "versions"].includes(requestedTab ?? "") ? requestedTab! : "overview"}>
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="tools">
            Tools <Badge tone="neutral">{gym.tools.length}</Badge>
          </TabsTrigger>
          <TabsTrigger value="database">Database</TabsTrigger>
          <TabsTrigger value="tasks">
            Oracle tasks <Badge tone="neutral">{gym.oracle_tasks.length}</Badge>
          </TabsTrigger>
          <TabsTrigger value="readme">Documentation</TabsTrigger>
          <TabsTrigger value="versions">Versions</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="flex flex-col gap-4 lg:col-span-2">
              <Card>
                <CardHeader title="Supported operations" description="What an agent can do here. State-changing tools are marked." />
                <CardBody className="flex flex-col gap-3">
                  <div>
                    <p className="mb-1 text-xs font-medium text-muted">Read ({readTools.length})</p>
                    <div className="flex flex-wrap gap-1">
                      {readTools.map((tool: any) => (
                        <span key={tool.name} title={tool.description} className="rounded border border-border px-1.5 py-px font-mono text-[11.5px] text-muted">
                          {tool.name}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="mb-1 text-xs font-medium text-muted">Change state ({writeTools.length})</p>
                    <div className="flex flex-wrap gap-1">
                      {writeTools.map((tool: any) => (
                        <span key={tool.name} title={tool.description} className="rounded border border-warning/40 px-1.5 py-px font-mono text-[11.5px] text-warning">
                          {tool.name}
                        </span>
                      ))}
                    </div>
                  </div>
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Environment instructions" description="Added to the system message of every task in this gym. State machines and constraints the agent must respect are stated here." />
                <CardBody>
                  <Markdown source={gym.instructions || "_This gym has no environment instructions._"} />
                  {gym.state_machine_tools?.length > 0 && (
                    <p className="mt-2 text-xs text-muted">
                      Tools that enforce a state machine (invalid moves are refused with <Mono>INVALID_TRANSITION</Mono>): {gym.state_machine_tools.map((name: string) => <Mono key={name} className="mr-1.5">{name}</Mono>)}
                    </p>
                  )}
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Roles and permissions" description="Every tool declares the permissions it needs; a role that lacks one is refused with PERMISSION_DENIED." />
                <Table>
                  <thead>
                    <tr>
                      <Th>Role</Th>
                      <Th>Permissions</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(environment.roles ?? {}).map(([role, permissions]) => (
                      <tr key={role}>
                        <Td>
                          <Mono className="font-medium">{role}</Mono> {role === environment.principal?.role && <Badge tone="info">acting principal</Badge>}
                        </Td>
                        <Td className="text-xs text-muted">{(permissions as string[]).join(" · ")}</Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              </Card>
            </div>
            <div className="flex flex-col gap-4">
              <Card>
                <CardHeader title="Facts" />
                <CardBody>
                  <KeyValue
                    columns={1}
                    items={[
                      ["Gym id", <Mono key="id">{gym.id}</Mono>],
                      ["Domain", gym.domain || "—"],
                      ["Author", gym.author || "—"],
                      ["License", gym.license || "—"],
                      ["Acting principal", environment.principal ? `${environment.principal.name ?? environment.principal.user_id} — ${environment.principal.role}` : environment.acting_principal?.user_ref],
                      ["Frozen start time", environment.initial_time],
                      ["Clock advance per step", `${environment.time_advance_per_step_seconds}s`],
                      ["Database", `${gym.database.engine} · ${tables.length} tables · ${num(gym.database.template?.total_rows)} rows · ${bytes(gym.database.template?.size_bytes)}`],
                      ["Tool output limit", `${num(gym.limits?.max_tool_output_chars)} characters`],
                      ["Pagination", `default ${gym.limits?.default_page_size}, max ${gym.limits?.max_page_size} per page`],
                      ["Package hash", <Mono key="hash">{shortHash(gym.package_hash, 16)}</Mono>],
                    ]}
                  />
                </CardBody>
              </Card>
              {gym.views?.length > 0 && (
                <Card>
                  <CardHeader title="Views" description="Gym-aware views used by the state browser." />
                  <ul className="divide-y divide-border">
                    {gym.views.map((view: any) => (
                      <li key={view.id} className="px-3.5 py-2">
                        <p className="font-medium">{view.label}</p>
                        <p className="text-xs text-muted">{view.description}</p>
                      </li>
                    ))}
                  </ul>
                </Card>
              )}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="tools">
          <div className="flex flex-col gap-3">
            {gym.tools.map((tool: any) => (
              <Card key={tool.name} id={`tool-${tool.name}`}>
                <CardHeader
                  title={
                    <span className="flex flex-wrap items-center gap-2">
                      <Mono className="text-[13px]">{tool.name}</Mono>
                      <Badge tone={tool.read_only ? "neutral" : "warning"}>{tool.read_only ? "read-only" : "changes state"}</Badge>
                      {tool.paginated && <Badge tone="outline">paginated</Badge>}
                      {tool.idempotent && <Badge tone="outline">idempotent</Badge>}
                      {gym.state_machine_tools?.includes(tool.name) && <Badge tone="violet">state machine</Badge>}
                    </span>
                  }
                  description={tool.description}
                  actions={
                    <Button asChild size="sm" variant="ghost">
                      <Link href={`/tools?gym=${id}`}>Try</Link>
                    </Button>
                  }
                />
                <CardBody className="flex flex-col gap-2">
                  {tool.parameters.length > 0 ? (
                    <Table>
                      <thead>
                        <tr>
                          <Th>Parameter</Th>
                          <Th>Type</Th>
                          <Th>Required</Th>
                          <Th>Description</Th>
                        </tr>
                      </thead>
                      <tbody>
                        {tool.parameters.map((parameter: any) => (
                          <tr key={parameter.name}>
                            <Td>
                              <Mono>{parameter.name}</Mono>
                            </Td>
                            <Td className="max-w-64 font-mono text-[11.5px] text-muted">{parameter.enum ? parameter.enum.join(" | ") : parameter.type}</Td>
                            <Td>{parameter.required ? "yes" : "no"}</Td>
                            <Td className="text-xs text-muted">{parameter.description}</Td>
                          </tr>
                        ))}
                      </tbody>
                    </Table>
                  ) : (
                    <p className="text-xs text-muted">No parameters.</p>
                  )}
                  <p className="text-xs text-muted">Permissions: {tool.permissions?.length ? tool.permissions.join(", ") : "none"}</p>
                  <div className="grid gap-2 md:grid-cols-2">
                    <JsonPanel label="Input schema" value={tool.input_schema} />
                    <JsonPanel label="Output schema" value={tool.output_schema} />
                  </div>
                  {tool.examples?.map((example: any, index: number) => (
                    <JsonPanel key={index} label={`Example call${example.output_summary ? ` — ${example.output_summary}` : ""}`} value={{ tool_name: tool.name, arguments: example.input }} />
                  ))}
                </CardBody>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="database">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <p className="mr-auto text-xs text-muted">
              The template database: every run and environment instance starts from its own copy. Required tables: {gym.database.required_tables.join(", ")}.
            </p>
            {can.write && (
              <Button size="sm" onClick={() => snapshot.mutate()} loading={snapshot.isPending}>
                <Camera /> Snapshot template
              </Button>
            )}
            {can.admin && (
              <Button size="sm" onClick={() => setConfirm({ kind: "reset" })}>
                <RotateCcw /> Reset to seed
              </Button>
            )}
          </div>
          {gym.database.template?.available ? <DbBrowser source={source} /> : <Card><Empty title="The template database has not been built yet" description="It is built from the package's schema and seed the first time it is needed." /></Card>}
        </TabsContent>

        <TabsContent value="tasks">
          <Card>
            {gym.oracle_tasks.length === 0 ? (
              <Empty title="This gym ships no oracle tasks" />
            ) : (
              <Table>
                <thead>
                  <tr>
                    <Th>Task</Th>
                    <Th>Difficulty</Th>
                    <Th>Category</Th>
                    <Th>Tags</Th>
                  </tr>
                </thead>
                <tbody>
                  {gym.oracle_tasks.map((task: any) => (
                    <Tr key={task.id}>
                      <Td>
                        <Link href={`/tasks/${task.id}`} className="font-medium hover:underline">
                          {task.name}
                        </Link>
                      </Td>
                      <Td>
                        <DifficultyBadge difficulty={task.difficulty} />
                      </Td>
                      <Td className="text-muted">{task.category || "—"}</Td>
                      <Td className="text-xs text-muted">{task.tags?.join(", ")}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </TabsContent>

        <TabsContent value="readme">
          <Card>
            <CardBody>{gym.readme ? <Markdown source={gym.readme} /> : <Empty title="This gym has no README" />}</CardBody>
          </Card>
          <div className="mt-3">
            <JsonPanel label="Manifest (gym.json)" value={gym.manifest} />
          </div>
        </TabsContent>

        <TabsContent value="versions">
          <Card>
            <CardHeader title="Versions" description="An activated version is immutable. Uploading the same gym id again creates a new version; existing runs keep pointing at theirs." />
            <Table>
              <thead>
                <tr>
                  <Th>Version</Th>
                  <Th>Status</Th>
                  <Th className="text-right">Tools</Th>
                  <Th>Package</Th>
                  <Th>Registered</Th>
                  <Th>Activated</Th>
                  <Th />
                </tr>
              </thead>
              <tbody>
                {gym.versions.map((version: any) => (
                  <tr key={version.version}>
                    <Td className="font-mono">{version.version}</Td>
                    <Td>
                      <ValidationBadge status={version.status} />
                    </Td>
                    <Td className="tabular text-right">{version.tool_count}</Td>
                    <Td>
                      <Mono>{shortHash(version.package_hash, 12)}</Mono>
                    </Td>
                    <Td className="text-muted">{dateTime(version.created_at)}</Td>
                    <Td className="text-muted">{dateTime(version.activated_at)}</Td>
                    <Td className="text-right">
                      <span className="flex justify-end gap-1.5">
                        {!["active", "archived"].includes(version.status) && (
                          <Button asChild size="sm">
                            <Link href={`/gyms/register?gym=${id}&version=${version.version}`}>Continue registration</Link>
                          </Button>
                        )}
                        {can.admin && gym.source !== "builtin" && version.status === "active" && (
                          <Button size="sm" onClick={() => setConfirm({ kind: "archive", version: version.version })}>
                            <Archive /> Archive
                          </Button>
                        )}
                        {can.admin && gym.source !== "builtin" && version.status !== "active" && (
                          <Button size="sm" variant="danger" onClick={() => setConfirm({ kind: "delete", version: version.version })}>
                            <Trash2 /> Delete
                          </Button>
                        )}
                      </span>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
          {gym.validation_report && (
            <div className="mt-3">
              <JsonPanel label="Validation report of the active version" value={gym.validation_report} />
            </div>
          )}
          <CodeBlock className="mt-3" maxHeight={120}>{`uv run gymctl validate <path-to-package>            # the same checks from the command line\nuv run gymctl validate <path-to-package> --sandbox  # …inside the sandbox container`}</CodeBlock>
        </TabsContent>
      </Tabs>

      <ConfirmDialog
        open={confirm !== null}
        onOpenChange={(open) => !open && setConfirm(null)}
        title={confirm?.kind === "reset" ? "Rebuild the template database from the seed?" : confirm?.kind === "archive" ? `Archive version ${(confirm as any).version}?` : `Delete version ${(confirm as any)?.version}?`}
        description={
          confirm?.kind === "reset"
            ? "The template is rebuilt from the package's schema and seed. Existing runs and instances keep their own copies; new ones start from the rebuilt template."
            : confirm?.kind === "archive"
              ? "New tasks and runs can no longer use this version. Existing runs remain readable."
              : "The version's package and template are removed. This cannot be undone. Versions that runs refer to cannot be deleted."
        }
        confirmLabel={confirm?.kind === "reset" ? "Rebuild template" : confirm?.kind === "archive" ? "Archive" : "Delete version"}
        danger={confirm?.kind === "delete"}
        loading={act.isPending}
        onConfirm={() => confirm && act.mutate(confirm)}
      />
    </>
  );
}
