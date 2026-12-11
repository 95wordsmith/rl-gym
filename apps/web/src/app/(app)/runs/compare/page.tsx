"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import * as React from "react";

import { Empty, JsonPanel, Loading, Notice, PageHeader, QueryState, ScriptedBadge, StatusBadge, SuccessMark } from "@/components/common";
import { DiffView } from "@/components/db-browser";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Card, CardHeader, Mono } from "@/components/ui/primitives";
import { Table, Td, Th } from "@/components/ui/table";
import { api } from "@/lib/api";
import { cn, cost, duration, num, pretty, reward, shortHash } from "@/lib/utils";

const LETTERS = ["A", "B", "C", "D"];

function ComparePage() {
  const ids = useSearchParams().getAll("ids");
  const query = useQuery({ queryKey: ["compare", ids], queryFn: () => api("/runs/compare", { params: { ids } }), enabled: ids.length >= 2 });

  if (ids.length < 2) return <Empty title="Select 2 to 4 runs to compare" description="Tick the runs on the Runs page and press Compare." />;
  return (
    <>
      <PageHeader breadcrumb={[{ label: "Runs", href: "/runs" }, { label: "Compare" }]} title={`Compare ${ids.length} runs`} description="Configuration differences, the trajectories aligned step by step, verifier results and final database states." />
      <QueryState query={query}>
        {(data) => {
          const runs: any[] = data.runs;
          return (
            <div className="flex flex-col gap-4">
              <Card>
                <Table>
                  <thead>
                    <tr>
                      <Th className="w-40" />
                      {runs.map((run, index) => (
                        <Th key={run.id}>
                          <Link href={`/runs/${run.id}`} className="hover:underline">
                            <Badge tone="info">{LETTERS[index]}</Badge> <Mono>{run.id.slice(-8)}</Mono>
                          </Link>
                        </Th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(
                      [
                        ["Task", (run: any) => run.task_name],
                        ["Model", (run: any) => (<span className="flex items-center gap-1.5">{run.model_display_name}{run.is_scripted && <ScriptedBadge />}</span>)],
                        ["Status", (run: any) => <StatusBadge status={run.status} />],
                        ["Result", (run: any) => <SuccessMark success={run.success} />],
                        ["Terminal reward", (run: any) => reward(run.terminal_reward)],
                        ["Shaped reward", (run: any) => reward(run.shaped_reward)],
                        ["Steps", (run: any) => num(run.steps)],
                        ["Tool calls", (run: any) => num(run.tool_calls)],
                        ["Tokens", (run: any) => num((run.tokens_in ?? 0) + (run.tokens_out ?? 0))],
                        ["Cost", (run: any) => cost(run.estimated_cost)],
                        ["Duration", (run: any) => duration(run.duration_ms)],
                        ["Seed", (run: any) => <Mono>{run.seed}</Mono>],
                        ["Final state", (run: any) => <Mono>{shortHash(run.final_state_hash, 12)}</Mono>],
                      ] as Array<[string, (run: any) => React.ReactNode]>
                    ).map(([label, render]) => (
                      <tr key={label}>
                        <Td className="text-muted">{label}</Td>
                        {runs.map((run) => (
                          <Td key={run.id} className="tabular">
                            {render(run)}
                          </Td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </Table>
              </Card>

              <Tabs defaultValue="steps">
                <TabsList>
                  <TabsTrigger value="steps">Trajectory by step</TabsTrigger>
                  <TabsTrigger value="verifiers">Verifier results</TabsTrigger>
                  <TabsTrigger value="config">
                    Configuration diff <Badge tone={data.config_diff.different.length ? "warning" : "neutral"}>{data.config_diff.different.length}</Badge>
                  </TabsTrigger>
                  <TabsTrigger value="state">Final state diff</TabsTrigger>
                </TabsList>

                <TabsContent value="steps">
                  {data.steps.length === 0 ? (
                    <Empty title="None of these runs recorded a step" />
                  ) : (
                    <Card>
                      <Table>
                        <thead>
                          <tr>
                            <Th className="w-16">Step</Th>
                            {runs.map((run, index) => (
                              <Th key={run.id}>Run {LETTERS[index]}</Th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {data.steps.map((row: any) => (
                            <tr key={row.step} className={cn(!row.same_actions && "bg-warning-soft/40")}>
                              <Td className="align-top">
                                <span className="tabular font-medium">{row.step}</span>
                                {!row.same_actions && <p className="text-[11px] text-warning">differs</p>}
                              </Td>
                              {row.runs.map((cell: any, index: number) => (
                                <Td key={index} className="max-w-96 align-top">
                                  {!cell ? (
                                    <span className="text-subtle">— no step —</span>
                                  ) : (
                                    <div className="flex flex-col gap-1.5">
                                      {cell.content && <p className="whitespace-pre-wrap break-words text-xs">{cell.content}</p>}
                                      {cell.tool_calls.map((call: any, callIndex: number) => (
                                        <div key={callIndex} className="rounded border border-border bg-surface px-1.5 py-1">
                                          <p className="flex items-center gap-1.5 text-xs">
                                            <Mono className="font-medium">{call.tool_name}</Mono>
                                            <Badge tone={call.status === "ok" ? "success" : call.status ? "danger" : "neutral"}>{call.error_code ?? call.status ?? "no result"}</Badge>
                                          </p>
                                          <pre className="mt-0.5 overflow-x-auto whitespace-pre-wrap break-all font-mono text-[11px] text-muted">{pretty(call.arguments)}</pre>
                                        </div>
                                      ))}
                                      {cell.errors.map((error: any, errorIndex: number) => (
                                        <p key={errorIndex} className="text-xs text-danger">
                                          {error.content}
                                        </p>
                                      ))}
                                    </div>
                                  )}
                                </Td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </Table>
                    </Card>
                  )}
                </TabsContent>

                <TabsContent value="verifiers">
                  {data.verifiers.length === 0 ? (
                    <Empty title="No verifier results to compare" description="Runs that were cancelled or ended with an error are not evaluated." />
                  ) : (
                    <Card>
                      <Table>
                        <thead>
                          <tr>
                            <Th>Verifier</Th>
                            {runs.map((run, index) => (
                              <Th key={run.id}>Run {LETTERS[index]}</Th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {data.verifiers.map((row: any) => (
                            <tr key={row.id} className={cn(row.differs && "bg-warning-soft/40")}>
                              <Td className="align-top">
                                <Mono className="font-medium">{row.id}</Mono> <Badge tone="outline">{row.type}</Badge>
                                {row.required && <Badge tone="neutral">required</Badge>}
                                <p className="text-xs text-muted">{row.description}</p>
                              </Td>
                              {row.runs.map((cell: any, index: number) => (
                                <Td key={index} className="max-w-80 align-top">
                                  {!cell ? (
                                    <span className="flex items-center gap-1 text-subtle">
                                      <MinusCircle className="size-3.5" /> not evaluated
                                    </span>
                                  ) : (
                                    <>
                                      <span className={cn("flex items-center gap-1 font-medium", cell.passed ? "text-success" : "text-danger")}>
                                        {cell.passed ? <CheckCircle2 className="size-3.5" /> : <XCircle className="size-3.5" />} {cell.passed ? "passed" : "failed"}
                                      </span>
                                      <p className="text-xs text-muted">{cell.error ? `error: ${pretty(cell.error)}` : cell.explanation}</p>
                                    </>
                                  )}
                                </Td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </Table>
                    </Card>
                  )}
                </TabsContent>

                <TabsContent value="config">
                  {data.config_diff.different.length === 0 ? (
                    <Empty title="The frozen configurations are identical" description={`${data.config_diff.identical_fields} fields compared.`} />
                  ) : (
                    <Card>
                      <CardHeader title={`${data.config_diff.different.length} differing fields`} description={`${data.config_diff.identical_fields} other fields are identical.`} />
                      <Table>
                        <thead>
                          <tr>
                            <Th>Field</Th>
                            {runs.map((run, index) => (
                              <Th key={run.id}>Run {LETTERS[index]}</Th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {data.config_diff.different.map((row: any) => (
                            <tr key={row.path}>
                              <Td className="align-top">
                                <Mono>{row.path}</Mono>
                              </Td>
                              {row.values.map((value: any, index: number) => (
                                <Td key={index} className="max-w-96 align-top">
                                  {typeof value === "object" && value !== null ? <JsonPanel label="value" value={value} /> : <span className="whitespace-pre-wrap break-words font-mono text-[12px]">{value === null || value === undefined ? "—" : String(value)}</span>}
                                </Td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </Table>
                    </Card>
                  )}
                </TabsContent>

                <TabsContent value="state">
                  <div className="flex flex-col gap-4">
                    {!data.final_state.same_initial_state && <Notice tone="warning">These runs did not start from the same initial state, so differences in the final state are not only due to the agents.</Notice>}
                    {data.final_state.against_first.map((pair: any, index: number) => (
                      <Card key={pair.b}>
                        <CardHeader title={`Run A → Run ${LETTERS[index + 1]}`} description={pair.available ? (pair.identical ? "Identical final states." : "Rows that differ between the two final states.") : pair.reason} />
                        {pair.available && !pair.identical && (
                          <div className="p-3.5">
                            <DiffView diff={pair.diff} />
                          </div>
                        )}
                      </Card>
                    ))}
                  </div>
                </TabsContent>
              </Tabs>
            </div>
          );
        }}
      </QueryState>
    </>
  );
}

export default function Page() {
  return (
    <React.Suspense fallback={<Loading />}>
      <ComparePage />
    </React.Suspense>
  );
}
