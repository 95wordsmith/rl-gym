"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import * as React from "react";

import { BarList, BarPlot, ChartCard, LinePlot, SERIES, STATUS_COLOR } from "@/components/charts";
import { Empty, Notice, PageHeader, QueryState, ScriptedBadge, Stat, ValidationBadge } from "@/components/common";
import { RunTable } from "@/components/run-table";
import { Button, Card, CardHeader, Select, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { compact, cost, duration, num, pct, relativeTime, reward } from "@/lib/utils";

const day = (value: string) => new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });

export default function DashboardPage() {
  const [days, setDays] = React.useState(30);
  const [scripted, setScripted] = React.useState<boolean | null>(null);
  const query = useQuery({
    queryKey: ["dashboard", days, scripted],
    queryFn: () => api("/dashboard", { params: { days, include_scripted: scripted ?? undefined } }),
    refetchInterval: 15_000,
  });

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Everything on this page is computed from runs stored in this installation."
        actions={
          <>
            <Switch id="scripted" label="Include scripted test runs" checked={scripted ?? query.data?.include_scripted ?? false} onCheckedChange={setScripted} />
            <Select aria-label="Time range" value={days} onChange={(event) => setDays(Number(event.target.value))} className="w-36">
              <option value={7}>Last 7 days</option>
              <option value={30}>Last 30 days</option>
              <option value={90}>Last 90 days</option>
            </Select>
          </>
        }
      />
      <QueryState query={query}>
        {(data) => {
          const overall = data.overall;
          const timeline = (data.timeline as any[]).filter((point) => point.runs > 0 || data.has_data);
          return (
            <div className="flex flex-col gap-4">
              {data.totals.scripted_runs_hidden > 0 && !data.include_scripted && (
                <Notice>
                  {num(data.totals.scripted_runs_hidden)} scripted test {data.totals.scripted_runs_hidden === 1 ? "run is" : "runs are"} not counted here. Scripted runs replay a task&apos;s reference
                  solution and say nothing about a model; switch on &quot;Include scripted test runs&quot; to see them.
                </Notice>
              )}

              <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
                <Stat label="Gyms" value={num(data.totals.gyms)} />
                <Stat label="Tools" value={num(data.totals.tools)} />
                <Stat label="Models" value={num(data.totals.models)} />
                <Stat label="Tasks" value={num(data.totals.tasks)} hint={`${num(data.totals.validated_tasks)} validated`} />
                <Stat label="Runs" value={num(data.totals.runs)} hint={data.active_runs ? `${data.active_runs} active` : undefined} />
                <Stat label="Success rate" value={pct(overall.success_rate)} hint={overall.counted ? `${num(overall.succeeded)} of ${num(overall.counted)}` : "no finished runs"} />
                <Stat label="Failure rate" value={overall.counted ? pct(1 - (overall.success_rate ?? 0)) : "—"} hint={overall.counted ? `${num(overall.errors)} errors · ${num(overall.timeouts)} timeouts` : undefined} />
                <Stat label="Avg. duration" value={duration(overall.mean_duration_ms)} hint={overall.counted ? `mean reward ${reward(overall.mean_reward)}` : undefined} />
              </div>

              {!data.has_data ? (
                <Card>
                  <Empty
                    title="No runs in this period"
                    description="Charts appear once runs have finished. Start with a validated task and a model, or run a benchmark."
                    action={
                      <div className="flex gap-2">
                        <Button asChild variant="primary" size="sm">
                          <Link href="/tasks">Browse tasks</Link>
                        </Button>
                        <Button asChild size="sm">
                          <Link href="/batches">Run a benchmark</Link>
                        </Button>
                      </div>
                    }
                  />
                </Card>
              ) : (
                <>
                  <div className="grid gap-4 lg:grid-cols-2">
                    <ChartCard
                      title="Completion rate over time"
                      description="Share of finished runs per day that passed all required verifiers."
                      empty={!timeline.some((point) => point.success_rate !== null)}
                      table={{ columns: ["Day", "Finished", "Succeeded", "Success rate"], rows: timeline.map((point) => [day(point.date), num(point.counted), num(point.succeeded), pct(point.success_rate)]) }}
                    >
                      <LinePlot data={timeline} x="date" xFormat={day} yDomain={[0, 1]} yFormat={(value) => pct(value)} series={[{ key: "success_rate", label: "Success rate", color: SERIES[0], format: (value) => pct(value) }]} />
                    </ChartCard>
                    <ChartCard
                      title="Execution trend"
                      description="Runs finished per day, by outcome."
                      legend={[
                        { label: "Succeeded", color: STATUS_COLOR.good },
                        { label: "Failed verification", color: STATUS_COLOR.critical },
                        { label: "Error", color: STATUS_COLOR.serious },
                        { label: "Timed out", color: STATUS_COLOR.warning },
                      ]}
                      table={{ columns: ["Day", "Succeeded", "Failed", "Errors", "Timeouts", "Cancelled"], rows: timeline.map((point) => [day(point.date), num(point.succeeded), num(point.failed), num(point.errors), num(point.timeouts), num(point.cancelled)]) }}
                    >
                      <BarPlot
                        data={timeline}
                        x="date"
                        xFormat={day}
                        series={[
                          { key: "succeeded", label: "Succeeded", color: STATUS_COLOR.good },
                          { key: "failed", label: "Failed verification", color: STATUS_COLOR.critical },
                          { key: "errors", label: "Error", color: STATUS_COLOR.serious },
                          { key: "timeouts", label: "Timed out", color: STATUS_COLOR.warning },
                        ]}
                      />
                    </ChartCard>
                  </div>

                  <div className="grid gap-4 lg:grid-cols-3">
                    <ChartCard
                      title="Performance by gym"
                      description="Success rate of finished runs."
                      empty={data.by_gym.length === 0}
                      table={{ columns: ["Gym", "Runs", "Success rate", "Mean reward"], rows: data.by_gym.map((row: any) => [row.gym_id, num(row.counted), pct(row.success_rate), reward(row.mean_reward)]) }}
                    >
                      <BarList max={1} items={data.by_gym.map((row: any) => ({ key: row.gym_id, label: row.gym_id, value: row.success_rate, hint: `${num(row.counted)} runs` }))} />
                    </ChartCard>
                    <ChartCard
                      title="Performance by model"
                      description="Success rate of finished runs."
                      empty={data.by_model.length === 0}
                      table={{ columns: ["Model", "Runs", "Success rate", "Mean reward", "Mean cost"], rows: data.by_model.map((row: any) => [row.model_display_name, num(row.counted), pct(row.success_rate), reward(row.mean_reward), cost(row.mean_cost)]) }}
                    >
                      <BarList
                        max={1}
                        items={data.by_model.map((row: any) => ({ key: row.model_id, label: row.model_display_name ?? row.model_label, value: row.success_rate, hint: `${num(row.counted)} runs`, badge: row.is_scripted ? <ScriptedBadge /> : undefined }))}
                      />
                    </ChartCard>
                    <ChartCard
                      title="Score distribution"
                      description="Terminal reward of evaluated runs."
                      empty={!data.reward_distribution.some((bin: any) => bin.count > 0)}
                      table={{ columns: ["Reward", "Runs"], rows: data.reward_distribution.map((bin: any) => [`${bin.from.toFixed(1)}–${bin.to.toFixed(1)}`, num(bin.count)]) }}
                    >
                      <BarPlot data={data.reward_distribution.map((bin: any) => ({ ...bin, label: `${bin.from.toFixed(1)}–${bin.to.toFixed(1)}` }))} x="label" series={[{ key: "count", label: "Runs", color: SERIES[0] }]} />
                    </ChartCard>
                  </div>
                </>
              )}

              <div className="grid gap-4 xl:grid-cols-3">
                <Card className="xl:col-span-2">
                  <CardHeader
                    title="Recent runs"
                    actions={
                      <Button asChild size="sm" variant="ghost">
                        <Link href="/runs">All runs</Link>
                      </Button>
                    }
                  />
                  {data.recent_runs.length ? <RunTable runs={data.recent_runs} compact /> : <Empty className="py-8" title="No runs yet" description="Runs you start appear here while they execute." />}
                </Card>
                <div className="flex flex-col gap-4">
                  <Card>
                    <CardHeader title="Agent performance" description="Per model, finished runs in this period." />
                    {data.by_model.length ? (
                      <ul className="divide-y divide-border">
                        {data.by_model.map((row: any) => (
                          <li key={row.model_id} className="flex items-center justify-between gap-3 px-3.5 py-2">
                            <span className="min-w-0">
                              <span className="flex items-center gap-1.5">
                                <span className="truncate font-medium">{row.model_display_name ?? row.model_label}</span>
                                {row.is_scripted && <ScriptedBadge />}
                              </span>
                              <span className="text-xs text-muted">
                                {num(row.counted)} runs · {compact(row.mean_tokens)} tokens/run · {duration(row.mean_duration_ms)}
                              </span>
                            </span>
                            <span className="tabular shrink-0 text-right">
                              <span className="block font-semibold">{pct(row.success_rate)}</span>
                              <span className="text-xs text-muted">reward {reward(row.mean_reward)}</span>
                            </span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <Empty className="py-6" title="No model has finished a run yet" />
                    )}
                  </Card>
                  <Card>
                    <CardHeader
                      title="Recent gym registrations"
                      actions={
                        <Button asChild size="sm" variant="ghost">
                          <Link href="/gyms">All gyms</Link>
                        </Button>
                      }
                    />
                    {data.recent_gym_registrations.length ? (
                      <ul className="divide-y divide-border">
                        {data.recent_gym_registrations.map((gym: any) => (
                          <li key={`${gym.gym_id}@${gym.version}`} className="flex items-center justify-between gap-3 px-3.5 py-2">
                            <Link href={`/gyms/${gym.gym_id}`} className="min-w-0 hover:underline">
                              <span className="block truncate font-medium">{gym.name}</span>
                              <span className="text-xs text-muted">
                                v{gym.version} · {num(gym.tool_count)} tools · {relativeTime(gym.created_at)}
                              </span>
                            </Link>
                            <ValidationBadge status={gym.status} />
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <Empty className="py-6" title="No gyms registered" />
                    )}
                  </Card>
                </div>
              </div>
            </div>
          );
        }}
      </QueryState>
    </>
  );
}
