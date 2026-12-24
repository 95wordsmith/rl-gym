"use client";

import { CheckCircle2, MinusCircle, Play, RotateCcw, XCircle } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { DbExplorer } from "@/components/db-explorer";
import { DifficultyBadge, KeyValue, PageHeader, QueryState, Stat } from "@/components/common";
import { Markdown } from "@/components/markdown";
import { ToolBadges } from "@/components/tool-schema";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Input } from "@/components/ui/primitives";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import type { GymDetail } from "@/lib/demo-data";
import { useGym } from "@/lib/demo-data";
import { useGymDb } from "@/lib/use-gym-db";
import { bytes, duration, num } from "@/lib/utils";

function Overview({ gym }: { gym: GymDetail }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader title="Instructions for the agent" description="Added to the system message of every task and chat in this gym." />
          <CardBody>
            <Markdown source={gym.instructions || "_none_"} className="text-[13px] leading-relaxed" />
          </CardBody>
        </Card>
        {gym.readme && (
          <Card>
            <CardHeader title="README" />
            <CardBody>
              <Markdown source={gym.readme} className="text-[13px] leading-relaxed" />
            </CardBody>
          </Card>
        )}
      </div>
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader title="Environment" />
          <CardBody>
            <KeyValue
              columns={1}
              items={[
                ["Domain", gym.domain],
                ["Author", gym.author],
                ["Start time of every episode", gym.initial_time ?? "real time"],
                ["Acting user", gym.acting_principal ? `${gym.acting_principal.user_ref} (${gym.acting_principal.role})` : "—"],
                ["Seed database", `${gym.database.seed_id} · ${bytes(gym.database.bytes)}`],
              ]}
            />
          </CardBody>
        </Card>
        {Object.keys(gym.roles).length > 0 && (
          <Card>
            <CardHeader title="Roles and permissions" description="Tools refuse what the acting user's role may not do." />
            <ul className="divide-y divide-border">
              {Object.entries(gym.roles).map(([role, perms]) => (
                <li key={role} className="px-3.5 py-2">
                  <p className="font-mono text-[12px] font-medium">{role}</p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {perms.map((p) => (
                      <Badge key={p} tone="outline">
                        {p}
                      </Badge>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        )}
        <Card>
          <CardHeader title="System message" description="The default first message a model receives." />
          <CardBody>
            <p className="whitespace-pre-wrap text-xs text-muted">{gym.system_message}</p>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

function Tools({ gym }: { gym: GymDetail }) {
  const [query, setQuery] = React.useState("");
  const shown = gym.tools.filter((t) => !query || `${t.name} ${t.description}`.toLowerCase().includes(query.toLowerCase()));
  return (
    <Card>
      <CardHeader
        title={`${gym.tools.length} tools`}
        description="What a model is given: name, description and JSON schema. Open one in the Tool Explorer to call it."
        actions={<Input className="h-7 w-56" placeholder="Filter tools…" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Filter tools" />}
      />
      <ul className="divide-y divide-border">
        {shown.map((tool) => (
          <li key={tool.name} className="flex items-start gap-3 px-3.5 py-2">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-mono text-[12.5px] font-semibold">{tool.name}</span>
                <ToolBadges tool={tool} />
                {gym.samples[tool.name]?.length ? <Badge tone="info">{gym.samples[tool.name].length} recorded calls</Badge> : null}
              </div>
              <p className="mt-0.5 line-clamp-2 text-xs text-muted">{tool.description}</p>
            </div>
            <Button asChild size="sm" variant="ghost">
              <Link href={`/tools?gym=${gym.id}&tool=${tool.name}`}>
                <Play /> Try it
              </Link>
            </Button>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function ToolTests({ gym }: { gym: GymDetail }) {
  const t = gym.tool_tests;
  const [tool, setTool] = React.useState<string | null>(null);
  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4">
        <Stat label="Test cases" value={num(t.total)} />
        <Stat label="Passed" value={num(t.passed)} tone="success" />
        <Stat label="Failed" value={num(t.failed)} tone={t.failed ? "danger" : undefined} />
        <Stat label="Run time" value={duration(t.duration_ms)} hint="each case on a fresh copy of the database" />
      </div>
      <Card>
        <CardHeader title="Per tool" description="The gym's data-driven tool tests (tests/tool_cases.json), run against its seed database by the real platform. Click a tool to see its cases." />
        <Table>
          <thead>
            <tr>
              <Th>Tool</Th>
              <Th className="text-right">Passed</Th>
              <Th className="text-right">Failed</Th>
              <Th className="text-right">Skipped</Th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(t.per_tool).map(([name, s]) => (
              <React.Fragment key={name}>
                <Tr clickable onClick={() => setTool(tool === name ? null : name)}>
                  <Td className="font-mono text-[12px]">{name}</Td>
                  <Td className="tabular text-right text-success">{s.passed}</Td>
                  <Td className="tabular text-right">{s.failed ? <span className="text-danger">{s.failed}</span> : 0}</Td>
                  <Td className="tabular text-right text-muted">{s.skipped}</Td>
                </Tr>
                {tool === name &&
                  t.cases
                    .filter((c) => c.tool === name)
                    .map((c) => (
                      <tr key={c.id} className="bg-surface">
                        <Td className="pl-8 font-mono text-[11.5px]" colSpan={2}>
                          <span className="inline-flex items-center gap-1.5">
                            {c.skipped ? <MinusCircle className="size-3.5 text-subtle" /> : c.passed ? <CheckCircle2 className="size-3.5 text-success" /> : <XCircle className="size-3.5 text-danger" />}
                            {c.id}
                          </span>
                        </Td>
                        <Td className="font-mono text-[11px] text-muted">{c.outcome}</Td>
                        <Td className="tabular text-right text-[11px] text-muted">{c.ms} ms</Td>
                      </tr>
                    ))}
              </React.Fragment>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  );
}

function DatabaseTab({ gym }: { gym: GymDetail }) {
  const work = useGymDb(gym.id);
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
        <span>
          Seed database <span className="font-mono text-foreground">{gym.database.seed_id}</span>, opened in your browser with SQLite (WebAssembly).
        </span>
        <Button size="sm" className="ml-auto" onClick={work.reset}>
          <RotateCcw /> Reset to seed
        </Button>
      </div>
      <DbExplorer db={work.db} error={work.error} version={work.version} />
    </div>
  );
}

function Tasks({ gym }: { gym: GymDetail }) {
  return (
    <Card>
      <Table>
        <thead>
          <tr>
            <Th>Task</Th>
            <Th>Difficulty</Th>
            <Th className="text-right">Verifiers</Th>
            <Th className="text-right">Solution steps</Th>
            <Th>Oracle check</Th>
          </tr>
        </thead>
        <tbody>
          {gym.tasks.map((task) => (
            <Tr key={task.id}>
              <Td>
                <Link href={`/tasks/${task.id}`} className="font-medium hover:text-accent hover:underline">
                  {task.name}
                </Link>
                <p className="line-clamp-1 text-xs text-muted">{task.user_prompt}</p>
              </Td>
              <Td>
                <DifficultyBadge difficulty={task.difficulty} />
              </Td>
              <Td className="tabular text-right">{task.verifiers}</Td>
              <Td className="tabular text-right">{task.solution_steps}</Td>
              <Td>{task.validated ? <Badge tone="success">passes</Badge> : <Badge tone="danger">fails</Badge>}</Td>
            </Tr>
          ))}
        </tbody>
      </Table>
    </Card>
  );
}

export function GymView({ id }: { id: string }) {
  const gym = useGym(id);
  return (
    <QueryState query={gym} loadingLabel="Loading the gym…">
      {(g) => (
        <div>
          <PageHeader
            title={g.name}
            breadcrumb={[{ label: "Gyms", href: "/gyms" }, { label: g.id }]}
            description={g.description}
            actions={
              <>
                <Badge tone={g.kind === "built-in" ? "info" : "violet"}>{g.kind}</Badge>
                <Badge tone="success">active · v{g.version}</Badge>
                <Button asChild variant="primary" size="sm">
                  <Link href={`/chat?gym=${g.id}`}>Chat in this gym</Link>
                </Button>
              </>
            }
          />
          <div className="mb-4 grid grid-cols-2 gap-2.5 md:grid-cols-5">
            <Stat label="Tools" value={g.tools.length} />
            <Stat label="Tables" value={g.database.tables.filter((t) => !t.internal).length} />
            <Stat label="Seeded rows" value={num(g.database.tables.filter((t) => !t.internal).reduce((s, t) => s + t.rows, 0))} />
            <Stat label="Tasks" value={g.tasks.length} />
            <Stat label="Tool tests" value={`${g.tool_tests.passed}/${g.tool_tests.total}`} tone={g.tool_tests.failed ? "danger" : "success"} />
          </div>
          <Tabs defaultValue="overview">
            <TabsList>
              <TabsTrigger value="overview">Overview</TabsTrigger>
              <TabsTrigger value="database">Database</TabsTrigger>
              <TabsTrigger value="tools">Tools</TabsTrigger>
              <TabsTrigger value="tests">Tool tests</TabsTrigger>
              <TabsTrigger value="tasks">Tasks</TabsTrigger>
            </TabsList>
            <TabsContent value="overview">
              <Overview gym={g} />
            </TabsContent>
            <TabsContent value="database">
              <DatabaseTab gym={g} />
            </TabsContent>
            <TabsContent value="tools">
              <Tools gym={g} />
            </TabsContent>
            <TabsContent value="tests">
              <ToolTests gym={g} />
            </TabsContent>
            <TabsContent value="tasks">
              <Tasks gym={g} />
            </TabsContent>
          </Tabs>
        </div>
      )}
    </QueryState>
  );
}
