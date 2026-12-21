"use client";

import * as React from "react";

import { BarPlot, ChartCard, LinePlot, SERIES } from "@/components/charts";
import { Notice, PageHeader, QueryState, Stat } from "@/components/common";
import { Badge, Card, CardHeader } from "@/components/ui/primitives";
import { Table, Td, Tr } from "@/components/ui/table";
import { useCatalog, useTasks } from "@/lib/demo-data";
import { pct } from "@/lib/utils";

// Illustrative numbers only: they show what a rollout report looks like. No model was run for this demo.
const ILLUSTRATIVE_MODELS = ["Model A", "Model B", "Model C"];
const PASS_AT_K = [
  { k: 1, a: 0.62, b: 0.48, c: 0.31 },
  { k: 2, a: 0.74, b: 0.6, c: 0.42 },
  { k: 3, a: 0.8, b: 0.67, c: 0.49 },
  { k: 4, a: 0.84, b: 0.71, c: 0.54 },
  { k: 5, a: 0.86, b: 0.74, c: 0.57 },
];
const PASS_HAT_K = [
  { k: 1, a: 0.62, b: 0.48, c: 0.31 },
  { k: 2, a: 0.51, b: 0.36, c: 0.2 },
  { k: 3, a: 0.45, b: 0.29, c: 0.14 },
  { k: 4, a: 0.41, b: 0.25, c: 0.11 },
  { k: 5, a: 0.39, b: 0.22, c: 0.09 },
];
const FAILURES = [
  { reason: "wrong final state", a: 9, b: 14, c: 21 },
  { reason: "collateral damage", a: 4, b: 6, c: 9 },
  { reason: "step limit", a: 2, b: 5, c: 8 },
  { reason: "tool errors", a: 1, b: 3, c: 6 },
];
const SERIES_SPEC = ILLUSTRATIVE_MODELS.map((label, i) => ({ key: ["a", "b", "c"][i], label, color: SERIES[i] }));

export default function AnalyticsPage() {
  const tasks = useTasks();
  const catalog = useCatalog();
  return (
    <div>
      <PageHeader title="Rollouts & Analytics" description="Run tasks × models × repeats as a batch, then compare success rates, pass@k and pass^k, failure reasons, tokens and cost — and export the trajectories as training data." />
      <QueryState query={tasks}>
        {(all) => {
          const byGym = (catalog.data?.gyms ?? []).map((g) => ({
            gym: g.name.split(" ")[0].replace(/[/,]/g, ""),
            easy: all.filter((t) => t.gym_id === g.id && t.difficulty === "easy").length,
            medium: all.filter((t) => t.gym_id === g.id && t.difficulty === "medium").length,
            hard: all.filter((t) => t.gym_id === g.id && t.difficulty === "hard").length,
          }));
          const validated = all.filter((t) => t.validated).length;
          return (
            <div className="flex flex-col gap-5">
              <section>
                <h2 className="mb-2 text-[13px] font-semibold">The task suite (real)</h2>
                <div className="mb-3 grid grid-cols-2 gap-2.5 md:grid-cols-4">
                  <Stat label="Ready-made tasks" value={all.length} />
                  <Stat label="Pass with their reference solution" value={`${validated}/${all.length}`} tone="success" />
                  <Stat label="Verifiers" value={all.reduce((s, t) => s + t.verifiers, 0)} hint="SQL and state-diff" />
                  <Stat label="Hard tasks" value={all.filter((t) => t.difficulty === "hard").length} />
                </div>
                <ChartCard title="Tasks per gym and difficulty" legend={[{ label: "easy", color: SERIES[2] }, { label: "medium", color: SERIES[1] }, { label: "hard", color: SERIES[0] }]}>
                  <BarPlot data={byGym} x="gym" series={[{ key: "easy", label: "easy", color: SERIES[2] }, { key: "medium", label: "medium", color: SERIES[1] }, { key: "hard", label: "hard", color: SERIES[0] }]} height={220} />
                </ChartCard>
              </section>

              <section>
                <div className="mb-2 flex items-center gap-2">
                  <h2 className="text-[13px] font-semibold">What a rollout report looks like</h2>
                  <Badge tone="warning">illustrative numbers</Badge>
                </div>
                <Notice tone="warning" className="mb-3">
                  The figures below are made up to show the report&apos;s layout. They are not measurements of any model. Run a rollout in the full platform to get real ones.
                </Notice>
                <div className="grid gap-4 lg:grid-cols-2">
                  <ChartCard title="pass@k" description="Probability that at least one of k attempts succeeds." legend={SERIES_SPEC.map((s) => ({ label: s.label, color: s.color }))}>
                    <LinePlot data={PASS_AT_K} x="k" series={SERIES_SPEC} yFormat={(v) => pct(v)} yDomain={[0, 1]} />
                  </ChartCard>
                  <ChartCard title="pass^k" description="Probability that all k attempts succeed — consistency." legend={SERIES_SPEC.map((s) => ({ label: s.label, color: s.color }))}>
                    <LinePlot data={PASS_HAT_K} x="k" series={SERIES_SPEC} yFormat={(v) => pct(v)} yDomain={[0, 1]} />
                  </ChartCard>
                  <ChartCard title="Failure reasons" description="Why failed runs failed, from the verifiers and the run outcome." legend={SERIES_SPEC.map((s) => ({ label: s.label, color: s.color }))}>
                    <BarPlot data={FAILURES} x="reason" series={SERIES_SPEC} stacked={false} />
                  </ChartCard>
                  <Card>
                    <CardHeader title="Exports" description="Every batch can be downloaded." />
                    <Table>
                      <tbody>
                        {[
                          ["CSV / JSON", "one row per run: task, model, repeat, success, score, steps, tokens, cost"],
                          ["Training JSONL — native", "full trajectories with tool calls, results and rewards"],
                          ["Training JSONL — OpenAI", "messages with tool_calls, ready for fine-tuning"],
                          ["Training JSONL — Anthropic", "messages with tool_use / tool_result blocks"],
                        ].map(([name, text]) => (
                          <Tr key={name}>
                            <Td className="whitespace-nowrap text-[12.5px] font-medium">{name}</Td>
                            <Td className="text-xs text-muted">{text}</Td>
                          </Tr>
                        ))}
                      </tbody>
                    </Table>
                  </Card>
                </div>
              </section>
            </div>
          );
        }}
      </QueryState>
    </div>
  );
}
