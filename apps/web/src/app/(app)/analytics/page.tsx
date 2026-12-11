"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown, Download } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { BarList, BarPlot, ChartCard, HeatCell, LinePlot, SERIES } from "@/components/charts";
import { DifficultyBadge, Empty, Notice, PageHeader, QueryState, ScriptedBadge, Stat } from "@/components/common";
import { Dropdown, DropdownContent, DropdownItem, DropdownLabel, DropdownTrigger, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardHeader, Mono, Select, Switch } from "@/components/ui/primitives";
import { DataTable, Table, Td, Th } from "@/components/ui/table";
import { api, apiUrl } from "@/lib/api";
import { cost, duration, num, pct, reward } from "@/lib/utils";

const SECTIONS: Array<[string, string]> = [
  ["by_model", "Models"],
  ["by_gym", "Gyms"],
  ["by_model_and_gym", "Models × gyms"],
  ["by_difficulty", "Difficulty"],
  ["by_category", "Category"],
  ["by_task", "Tasks"],
  ["verifier_failures", "Verifier failures"],
  ["tools", "Tool usage"],
  ["runs", "All runs"],
];

const metricColumns = (label: string, key: (row: any) => React.ReactNode, sortKey: (row: any) => any) => [
  { key: "name", header: label, cell: key, sort: sortKey },
  { key: "runs", header: "Runs", align: "right" as const, cell: (row: any) => num(row.counted), sort: (row: any) => row.counted },
  { key: "success", header: "Success", align: "right" as const, cell: (row: any) => pct(row.success_rate, 1), sort: (row: any) => row.success_rate },
  { key: "reward", header: "Mean reward", align: "right" as const, cell: (row: any) => reward(row.mean_reward), sort: (row: any) => row.mean_reward },
  { key: "steps", header: "Steps", align: "right" as const, cell: (row: any) => num(row.mean_steps, 1), sort: (row: any) => row.mean_steps },
  { key: "tools", header: "Tool calls", align: "right" as const, cell: (row: any) => num(row.mean_tool_calls, 1), sort: (row: any) => row.mean_tool_calls },
  { key: "tokens", header: "Tokens", align: "right" as const, cell: (row: any) => num(row.mean_tokens), sort: (row: any) => row.mean_tokens },
  { key: "cost", header: "Cost / run", align: "right" as const, cell: (row: any) => cost(row.mean_cost), sort: (row: any) => row.mean_cost },
  { key: "total", header: "Total cost", align: "right" as const, cell: (row: any) => cost(row.total_cost), sort: (row: any) => row.total_cost },
  { key: "duration", header: "Duration", align: "right" as const, cell: (row: any) => duration(row.mean_duration_ms), sort: (row: any) => row.mean_duration_ms },
  { key: "errors", header: "Errors", align: "right" as const, cell: (row: any) => pct(row.error_rate, 1), sort: (row: any) => row.error_rate },
  { key: "timeouts", header: "Timeouts", align: "right" as const, cell: (row: any) => pct(row.timeout_rate, 1), sort: (row: any) => row.timeout_rate },
];

export default function AnalyticsPage() {
  const [filters, setFilters] = React.useState({ gym_id: "", model_id: "", benchmark: "", difficulty: "", category: "" });
  const [scripted, setScripted] = React.useState<boolean | null>(null);
  const set = (key: keyof typeof filters, value: string) => setFilters((current) => ({ ...current, [key]: value }));
  const params = { ...filters, include_scripted: scripted ?? undefined };

  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });
  const facets = useQuery({ queryKey: ["task-facets"], queryFn: () => api("/tasks/facets") });
  const query = useQuery({ queryKey: ["analytics", params], queryFn: () => api("/analytics", { params }) });

  return (
    <>
      <PageHeader
        title="Analytics"
        description="Compare models, gyms and tasks over the runs stored in this installation. Cancelled runs are never counted; errors and timeouts count as failures."
        actions={
          <Dropdown>
            <DropdownTrigger asChild>
              <Button size="sm">
                <Download /> Export <ChevronDown />
              </Button>
            </DropdownTrigger>
            <DropdownContent className="max-h-96 overflow-y-auto">
              {(["csv", "json"] as const).map((format) => (
                <React.Fragment key={format}>
                  <DropdownLabel>{format.toUpperCase()}</DropdownLabel>
                  {SECTIONS.map(([section, label]) => (
                    <DropdownItem key={section} asChild>
                      <a href={apiUrl("/analytics/export", { ...params, section, format })}>{label}</a>
                    </DropdownItem>
                  ))}
                </React.Fragment>
              ))}
            </DropdownContent>
          </Dropdown>
        }
      />
      <Card className="mb-4">
        <div className="flex flex-wrap items-center gap-2 p-2.5">
          <Select aria-label="Gym" className="w-44" value={filters.gym_id} onChange={(event) => set("gym_id", event.target.value)}>
            <option value="">All gyms</option>
            {(gyms.data?.items ?? []).map((gym: any) => (
              <option key={gym.id} value={gym.id}>
                {gym.name}
              </option>
            ))}
          </Select>
          <Select aria-label="Model" className="w-48" value={filters.model_id} onChange={(event) => set("model_id", event.target.value)}>
            <option value="">All models</option>
            {(models.data?.items ?? []).map((model: any) => (
              <option key={model.id} value={model.id}>
                {model.display_name}
              </option>
            ))}
          </Select>
          <Select aria-label="Benchmark" className="w-44" value={filters.benchmark} onChange={(event) => set("benchmark", event.target.value)}>
            <option value="">Any benchmark</option>
            {(facets.data?.benchmarks ?? []).map((benchmark: string) => (
              <option key={benchmark}>{benchmark}</option>
            ))}
          </Select>
          <Select aria-label="Difficulty" className="w-36" value={filters.difficulty} onChange={(event) => set("difficulty", event.target.value)}>
            <option value="">Any difficulty</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </Select>
          <Select aria-label="Category" className="w-44" value={filters.category} onChange={(event) => set("category", event.target.value)}>
            <option value="">Any category</option>
            {(facets.data?.categories ?? []).map((category: string) => (
              <option key={category}>{category}</option>
            ))}
          </Select>
          <span className="ml-auto">
            <Switch id="analytics-scripted" label="Include scripted test runs" checked={scripted ?? query.data?.include_scripted ?? false} onCheckedChange={setScripted} />
          </span>
        </div>
      </Card>

      <QueryState query={query}>
        {(data) => {
          if (!data.has_data)
            return (
              <Card>
                <Empty
                  title="No finished runs match these filters"
                  description={data.include_scripted ? "Run tasks or a benchmark first; analytics are computed from stored runs only." : "Scripted test runs are excluded. Switch them on above to include them, or run a real model."}
                  action={
                    <Button asChild size="sm" variant="primary">
                      <Link href="/batches">Run a benchmark</Link>
                    </Button>
                  }
                />
              </Card>
            );
          const overall = data.overall;
          const matrix = data.model_task_matrix;
          const gymsInData: string[] = Array.from(new Set<string>(data.by_model_and_gym.map((row: any) => row.gym_id))).sort();
          const modelsInData: any[] = data.by_model;
          const consistency = (data.consistency.pass_at_k as any[]).map((point, index) => ({ k: point.k, pass_at_k: point.value, pass_hat_k: data.consistency.pass_hat_k[index]?.value ?? null, tasks: point.tasks }));
          return (
            <div className="flex flex-col gap-4">
              {data.truncated && <Notice tone="warning">There are more runs than can be analysed at once; these figures cover the most recent ones. Narrow the filters for exact numbers.</Notice>}
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
                <Stat label="Finished runs" value={num(overall.counted)} hint={`${num(overall.cancelled)} cancelled, not counted`} />
                <Stat label="Success rate" value={pct(overall.success_rate, 1)} hint={`${num(overall.succeeded)} passed`} />
                <Stat label="Mean reward" value={reward(overall.mean_reward)} hint={`median ${reward(overall.median_reward)}`} />
                <Stat label="Error rate" value={pct(overall.error_rate, 1)} hint={`timeouts ${pct(overall.timeout_rate, 1)}`} />
                <Stat label="Mean steps" value={num(overall.mean_steps, 1)} hint={`${num(overall.mean_tool_calls, 1)} tool calls`} />
                <Stat label="Mean tokens" value={num(overall.mean_tokens)} />
                <Stat label="Total cost" value={cost(overall.total_cost)} hint={`${cost(overall.mean_cost)} per run`} />
                <Stat label="Mean duration" value={duration(overall.mean_duration_ms)} hint={`median ${duration(overall.median_duration_ms)}`} />
              </div>

              <Tabs defaultValue="models">
                <TabsList>
                  <TabsTrigger value="models">Models</TabsTrigger>
                  <TabsTrigger value="tasks">Same task, different models</TabsTrigger>
                  <TabsTrigger value="gyms">Gyms</TabsTrigger>
                  <TabsTrigger value="difficulty">Difficulty &amp; category</TabsTrigger>
                  <TabsTrigger value="tools">Tool usage</TabsTrigger>
                  <TabsTrigger value="consistency">Consistency</TabsTrigger>
                  <TabsTrigger value="failures">Failure breakdown</TabsTrigger>
                </TabsList>

                <TabsContent value="models">
                  <div className="grid gap-4 xl:grid-cols-3">
                    <Card className="xl:col-span-2">
                      <CardHeader title="Model comparison" description="Quality, cost and time per model over the filtered runs. Click a column to sort." />
                      <DataTable
                        rows={modelsInData}
                        rowKey={(row) => row.model_id}
                        initialSort={{ key: "success", direction: "desc" }}
                        columns={metricColumns("Model", (row) => (<span className="flex items-center gap-1.5 font-medium">{row.model_display_name}{row.is_scripted && <ScriptedBadge />}</span>), (row) => row.model_display_name)}
                      />
                    </Card>
                    <ChartCard title="Success rate by model" table={{ columns: ["Model", "Success rate", "Runs"], rows: modelsInData.map((row) => [row.model_display_name, pct(row.success_rate, 1), num(row.counted)]) }}>
                      <BarList max={1} items={modelsInData.map((row) => ({ key: row.model_id, label: row.model_display_name, value: row.success_rate, hint: `${num(row.counted)} runs`, badge: row.is_scripted ? <ScriptedBadge /> : undefined }))} />
                    </ChartCard>
                  </div>
                </TabsContent>

                <TabsContent value="tasks">
                  <Card>
                    <CardHeader title="Success rate per task and model" description="Each cell: share of that model's finished runs of the task that passed. Darker = higher." />
                    <Table>
                      <thead>
                        <tr>
                          <Th>Task</Th>
                          <Th>Gym</Th>
                          <Th>Difficulty</Th>
                          {matrix.models.map((model: any) => (
                            <Th key={model.model_id} className="text-center">
                              {model.model_display_name}
                              {model.is_scripted && <span className="ml-1"><ScriptedBadge /></span>}
                            </Th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {matrix.tasks.map((task: any) => (
                          <tr key={task.task_id}>
                            <Td className="max-w-80">
                              <Link href={`/tasks/${task.task_id}`} className="block truncate hover:underline">
                                {task.task_name}
                              </Link>
                            </Td>
                            <Td className="text-muted">{task.gym_id}</Td>
                            <Td>
                              <DifficultyBadge difficulty={task.difficulty} />
                            </Td>
                            {matrix.models.map((model: any) => {
                              const cell = task.cells[model.model_id];
                              return (
                                <Td key={model.model_id} className="text-center">
                                  {cell ? <HeatCell value={cell.success_rate} label={`${pct(cell.success_rate)} · ${cell.succeeded}/${cell.counted}`} title={`mean reward ${reward(cell.mean_reward)} · ${num(cell.mean_steps, 1)} steps · ${duration(cell.mean_duration_ms)}`} /> : <span className="text-subtle">—</span>}
                                </Td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </Table>
                  </Card>
                </TabsContent>

                <TabsContent value="gyms">
                  <div className="flex flex-col gap-4">
                    <Card>
                      <CardHeader title="Models across gyms" description="Read across a row for one model across gyms, down a column for models on one gym." />
                      <Table>
                        <thead>
                          <tr>
                            <Th>Model</Th>
                            {gymsInData.map((gym) => (
                              <Th key={gym} className="text-center">
                                {gym}
                              </Th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {modelsInData.map((model) => (
                            <tr key={model.model_id}>
                              <Td className="font-medium">{model.model_display_name}</Td>
                              {gymsInData.map((gym) => {
                                const cell = data.by_model_and_gym.find((row: any) => row.model_id === model.model_id && row.gym_id === gym);
                                return (
                                  <Td key={gym} className="text-center">
                                    {cell ? <HeatCell value={cell.success_rate} label={`${pct(cell.success_rate)} · ${cell.succeeded}/${cell.counted}`} title={`mean reward ${reward(cell.mean_reward)}`} /> : <span className="text-subtle">—</span>}
                                  </Td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </Table>
                    </Card>
                    <Card>
                      <CardHeader title="Per gym" />
                      <DataTable rows={data.by_gym} rowKey={(row: any) => row.gym_id} initialSort={{ key: "success", direction: "desc" }} columns={metricColumns("Gym", (row) => <Link href={`/gyms/${row.gym_id}`} className="font-medium hover:underline">{row.gym_id}</Link>, (row) => row.gym_id)} />
                    </Card>
                  </div>
                </TabsContent>

                <TabsContent value="difficulty">
                  <div className="grid gap-4 lg:grid-cols-2">
                    <ChartCard title="Success rate by difficulty" table={{ columns: ["Difficulty", "Success rate", "Runs", "Mean reward"], rows: data.by_difficulty.map((row: any) => [row.difficulty ?? "—", pct(row.success_rate, 1), num(row.counted), reward(row.mean_reward)]) }}>
                      <BarList max={1} items={data.by_difficulty.map((row: any) => ({ key: String(row.difficulty), label: row.difficulty ?? "not set", value: row.success_rate, hint: `${num(row.counted)} runs` }))} />
                    </ChartCard>
                    <ChartCard title="Success rate by category" table={{ columns: ["Category", "Success rate", "Runs", "Mean reward"], rows: data.by_category.map((row: any) => [row.category ?? "—", pct(row.success_rate, 1), num(row.counted), reward(row.mean_reward)]) }}>
                      <BarList max={1} items={data.by_category.map((row: any) => ({ key: String(row.category), label: row.category ?? "not set", value: row.success_rate, hint: `${num(row.counted)} runs` }))} />
                    </ChartCard>
                    <ChartCard
                      className="lg:col-span-2"
                      title="Score distribution"
                      description="Terminal reward of evaluated runs."
                      empty={!data.reward_distribution.some((bin: any) => bin.count > 0)}
                      table={{ columns: ["Reward", "Runs"], rows: data.reward_distribution.map((bin: any) => [`${bin.from.toFixed(1)}–${bin.to.toFixed(1)}`, num(bin.count)]) }}
                    >
                      <BarPlot data={data.reward_distribution.map((bin: any) => ({ ...bin, label: `${bin.from.toFixed(1)}–${bin.to.toFixed(1)}` }))} x="label" series={[{ key: "count", label: "Runs", color: SERIES[0] }]} />
                    </ChartCard>
                  </div>
                </TabsContent>

                <TabsContent value="tools">
                  {data.tool_usage.tools.length === 0 ? (
                    <Card>
                      <Empty title="No tool calls in these runs" />
                    </Card>
                  ) : (
                    <div className="grid gap-4 xl:grid-cols-3">
                      <Card className="xl:col-span-2">
                        <CardHeader title="Tool usage" description={`Across ${num(data.tool_usage.runs)} runs. Error rate = calls that returned an error.`} />
                        <DataTable
                          rows={data.tool_usage.tools}
                          rowKey={(row: any) => row.tool_name}
                          initialSort={{ key: "calls", direction: "desc" }}
                          columns={[
                            { key: "tool", header: "Tool", cell: (row: any) => <Mono className="font-medium">{row.tool_name}</Mono>, sort: (row: any) => row.tool_name },
                            { key: "calls", header: "Calls", align: "right", cell: (row: any) => num(row.calls), sort: (row: any) => row.calls },
                            { key: "runs", header: "Runs using it", align: "right", cell: (row: any) => num(row.runs), sort: (row: any) => row.runs },
                            { key: "errors", header: "Errors", align: "right", cell: (row: any) => num(row.errors), sort: (row: any) => row.errors },
                            { key: "rate", header: "Error rate", align: "right", cell: (row: any) => (row.errors ? <Badge tone={row.error_rate > 0.25 ? "danger" : "warning"}>{pct(row.error_rate, 1)}</Badge> : pct(row.error_rate)), sort: (row: any) => row.error_rate },
                            { key: "duration", header: "Mean duration", align: "right", cell: (row: any) => duration(row.mean_duration_ms), sort: (row: any) => row.mean_duration_ms },
                          ]}
                        />
                      </Card>
                      <div className="flex flex-col gap-4">
                        {(["bigrams", "trigrams"] as const).map((kind) => (
                          <Card key={kind}>
                            <CardHeader title={kind === "bigrams" ? "Common pairs of consecutive calls" : "Common sequences of three calls"} />
                            {data.tool_usage[kind].length === 0 ? (
                              <Empty className="py-6" title="Not enough calls" />
                            ) : (
                              <ul className="divide-y divide-border">
                                {data.tool_usage[kind].slice(0, 8).map((item: any, index: number) => (
                                  <li key={index} className="flex items-center justify-between gap-3 px-3.5 py-1.5">
                                    <span className="min-w-0 truncate font-mono text-[11.5px]">{item.sequence.join(" → ")}</span>
                                    <span className="tabular shrink-0 text-xs text-muted">
                                      {num(item.count)}× in {num(item.runs)} runs
                                    </span>
                                  </li>
                                ))}
                              </ul>
                            )}
                          </Card>
                        ))}
                      </div>
                    </div>
                  )}
                </TabsContent>

                <TabsContent value="consistency">
                  <div className="grid gap-4 xl:grid-cols-3">
                    <ChartCard
                      title="pass@k and pass^k"
                      description="pass@k: at least one of k repeats succeeds. pass^k: all k repeats succeed. Averaged over (task, model) pairs with at least k finished runs."
                      empty={consistency.length === 0}
                      emptyText="Needs repeated runs of the same task and model (run a batch with repeats)."
                      legend={[
                        { label: "pass@k (any of k)", color: SERIES[0] },
                        { label: "pass^k (all of k)", color: SERIES[1] },
                      ]}
                      table={{ columns: ["k", "pass@k", "pass^k", "Pairs"], rows: consistency.map((point) => [point.k, pct(point.pass_at_k, 1), pct(point.pass_hat_k, 1), point.tasks]) }}
                    >
                      <LinePlot
                        data={consistency}
                        x="k"
                        xFormat={(value) => `k=${value}`}
                        yDomain={[0, 1]}
                        yFormat={(value) => pct(value)}
                        series={[
                          { key: "pass_at_k", label: "pass@k", color: SERIES[0], format: (value) => pct(value, 1) },
                          { key: "pass_hat_k", label: "pass^k", color: SERIES[1], format: (value) => pct(value, 1) },
                        ]}
                      />
                    </ChartCard>
                    <Card className="xl:col-span-2">
                      <CardHeader title="Consistency per model" description="A model whose pass^k falls quickly with k solves tasks only some of the time." />
                      <Table>
                        <thead>
                          <tr>
                            <Th>Model</Th>
                            <Th className="text-right">Success rate</Th>
                            {Array.from({ length: Math.min(data.consistency.max_k, 5) }, (_, index) => index + 1).map((k) => (
                              <Th key={k} className="text-right">
                                pass^{k}
                              </Th>
                            ))}
                            <Th className="text-right">Tasks with repeats</Th>
                          </tr>
                        </thead>
                        <tbody>
                          {modelsInData.map((model) => (
                            <tr key={model.model_id}>
                              <Td className="font-medium">{model.model_display_name}</Td>
                              <Td className="tabular text-right">{pct(model.success_rate, 1)}</Td>
                              {Array.from({ length: Math.min(data.consistency.max_k, 5) }, (_, index) => index).map((index) => (
                                <Td key={index} className="tabular text-right">
                                  {pct(model.consistency?.pass_hat_k?.[index]?.value, 1)}
                                </Td>
                              ))}
                              <Td className="tabular text-right">{num(model.consistency?.tasks)}</Td>
                            </tr>
                          ))}
                        </tbody>
                      </Table>
                    </Card>
                  </div>
                </TabsContent>

                <TabsContent value="failures">
                  <Card>
                    <CardHeader title="Which requirements do agents fail most?" description="Per verifier: the share of evaluated runs in which it did not pass. Verifier errors (the check itself could not run) are listed separately." />
                    {data.verifier_failures.length === 0 ? (
                      <Empty className="py-6" title="No evaluated runs" />
                    ) : (
                      <DataTable
                        rows={data.verifier_failures}
                        rowKey={(row: any) => `${row.task_id}:${row.verifier_id}`}
                        columns={[
                          { key: "verifier", header: "Verifier", cell: (row: any) => (<><Mono className="font-medium">{row.verifier_id}</Mono> <Badge tone="outline">{row.type}</Badge> {row.required && <Badge tone="neutral">required</Badge>}<p className="max-w-xl truncate text-xs text-muted">{row.description}</p></>) },
                          { key: "task", header: "Task", cell: (row: any) => (<Link href={`/tasks/${row.task_id}`} className="hover:underline">{row.task_name}</Link>), sort: (row: any) => row.task_name },
                          { key: "rate", header: "Failure rate", align: "right", cell: (row: any) => <HeatCell value={row.failure_rate} />, sort: (row: any) => row.failure_rate },
                          { key: "failed", header: "Failed / evaluated", align: "right", cell: (row: any) => `${row.failed} / ${row.evaluated}`, sort: (row: any) => row.failed },
                          { key: "errors", header: "Verifier errors", align: "right", cell: (row: any) => num(row.errors), sort: (row: any) => row.errors },
                        ]}
                      />
                    )}
                  </Card>
                </TabsContent>
              </Tabs>
              <p className="text-xs text-subtle">{data.definitions}</p>
            </div>
          );
        }}
      </QueryState>
    </>
  );
}
