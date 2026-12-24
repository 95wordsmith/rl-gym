"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import * as React from "react";

import { BarList } from "@/components/charts";
import { Empty, Loading, Notice, PageHeader, QueryState, Stat } from "@/components/common";
import { useSftTaxonomy } from "@/components/sft/dataset-recipe";
import { StateBadge } from "@/components/sft/trajectory-table";
import { Badge, Card, CardBody, CardHeader, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { type CoverageGym, GAP_KINDS, labelOf, type SftCoverage, type SftProject } from "@/lib/sft";
import { cn, plural } from "@/lib/utils";

const count = (value: number | null) => String(value ?? 0);

/** A list of counts where a zero is a finding, not a blank: it is marked as a gap. */
function Counts({ items, gap = () => true }: { items: Array<{ id: string; label: string; examples: number }>; gap?: (id: string) => boolean }) {
  return (
    <BarList
      items={items.map((item) => ({ key: item.id, label: item.label, value: item.examples, badge: item.examples === 0 && gap(item.id) ? <Badge tone="warning">gap</Badge> : undefined }))}
      format={count}
    />
  );
}

function Gym({ gym }: { gym: CoverageGym }) {
  const [all, setAll] = React.useState(false);
  const offered = gym.tools.filter((tool) => tool.offered);
  const gone = gym.tools.filter((tool) => !tool.offered);
  const used = offered.filter((tool) => tool.examples > 0).sort((a, b) => b.examples - a.examples);
  const unused = offered.filter((tool) => tool.examples === 0);
  return (
    <Card data-testid={`sft-coverage-gym-${gym.id}`}>
      <CardHeader
        title={gym.name}
        description={
          gym.examples === 0
            ? "No example."
            : `${plural(gym.examples, "example")} · ${gym.tools_used} of ${gym.tools_total ?? "?"} tools are called in at least one`
        }
        actions={gym.examples === 0 ? <Badge tone="warning">gap</Badge> : undefined}
      />
      {gym.examples > 0 && (
        <CardBody className="flex flex-col gap-3">
          {used.length > 0 ? (
            <BarList items={used.map((tool) => ({ key: tool.name, label: <span className="font-mono">{tool.name}</span>, value: tool.examples, hint: tool.read_only ? "reads" : "changes data" }))} format={count} />
          ) : (
            <p className="text-xs text-muted">No example calls a tool of this gym.</p>
          )}
          {unused.length > 0 && (
            <div className="flex flex-col gap-1.5">
              <button type="button" className="self-start text-xs font-medium text-muted underline-offset-2 hover:text-foreground hover:underline" aria-expanded={all} onClick={() => setAll(!all)}>
                {all ? "Hide" : "Show"} the {plural(unused.length, "tool")} that no example calls
              </button>
              {all && (
                <ul className="flex flex-wrap gap-1.5" data-testid="sft-coverage-unused">
                  {unused.map((tool) => (
                    <li key={tool.name} className={cn("rounded border border-border px-1.5 py-0.5 font-mono text-[11px]", tool.read_only ? "text-subtle" : "text-muted")}>
                      {tool.name}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
          {gone.length > 0 && (
            <p className="text-[11px] text-subtle">
              Called in examples, but not a tool of the gym&apos;s active version: {gone.map((tool) => `${tool.name} (${tool.examples})`).join(", ")}.
            </p>
          )}
        </CardBody>
      )}
    </Card>
  );
}

export default function SftCoveragePage() {
  const can = useCan();
  const [projectId, setProjectId] = React.useState("");
  const [scope, setScope] = React.useState<"approved" | "all">("approved");
  const taxonomy = useSftTaxonomy();
  const projects = useQuery<{ items: SftProject[] }>({ queryKey: ["sft-projects", false], queryFn: () => api("/sft/projects") });
  const query = useQuery<SftCoverage>({
    queryKey: ["sft-coverage", projectId, scope],
    queryFn: () => api("/sft/coverage", { params: { project_id: projectId, scope } }),
    enabled: can.sftData,
    placeholderData: keepPreviousData,
    staleTime: 0,
  });
  if (!can.known) return <Loading />;
  if (!can.sftData) return <Empty title="Coverage is not part of authoring" description="Your trajectories and what reviewers wrote about them are under Authoring." />;

  return (
    <div>
      <PageHeader
        title="Coverage"
        description="How many examples there are per gym, tool, difficulty and risk type, counted from the trajectories. A gap is something that could have examples and has none."
        actions={
          <>
            <Select aria-label="Project" className="w-56" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
              <option value="">All projects</option>
              {(projects.data?.items ?? []).map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </Select>
            <Select aria-label="Which trajectories" className="w-56" value={scope} onChange={(event) => setScope(event.target.value as "approved" | "all")}>
              <option value="approved">Approved only</option>
              <option value="all">Everything not rejected</option>
            </Select>
          </>
        }
      />
      <QueryState query={query}>
        {(data) => (
          <div className="flex flex-col gap-4" data-testid="sft-coverage">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
              <Stat label={data.scope === "approved" ? "Approved examples" : "Examples"} value={data.trajectories} hint={data.scope === "approved" ? "what a dataset can take" : "drafts and work in review included"} />
              <Stat label="Safety-relevant" value={data.safety_relevant} hint={`${data.tagged} of ${data.trajectories} are tagged`} />
              <Stat label="Solve a task" value={data.with_task} hint={data.evaluation_tasks ? `${data.evaluation_tasks} on ready-made evaluation tasks` : "none on a ready-made evaluation task"} />
              <Stat label="Without a harmless twin" value={data.unpaired.length} tone={data.unpaired.length ? "danger" : undefined} hint="risky examples" />
              <Stat label="Gaps" value={data.gaps.length} tone={data.gaps.length ? "danger" : "success"} />
            </div>
            {data.limit_reached && <Notice tone="warning">Only the newest {data.trajectories} trajectories are counted.</Notice>}

            <Card>
              <CardHeader title="Gaps" description="Gyms, tools, difficulties and risk types without an example, and risky examples without a twin." />
              <CardBody>
                {data.gaps.length ? (
                  <ul className="flex flex-col gap-1.5 text-xs" data-testid="sft-coverage-gaps">
                    {data.gaps.map((gap) => (
                      <li key={`${gap.kind}-${gap.id}`} className="flex flex-wrap items-baseline gap-2">
                        <Badge tone="outline">{GAP_KINDS[gap.kind]}</Badge>
                        <span className="font-medium">{gap.label}</span>
                        <span className="text-muted">{gap.message}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-muted">Every gym, difficulty and risk type has at least one example, every tool is called somewhere, and every risky example has its twin.</p>
                )}
              </CardBody>
            </Card>

            <div className="grid gap-4 lg:grid-cols-3">
              <Card>
                <CardHeader title="Difficulty" description="Of the task an example solves." />
                <CardBody>
                  <Counts items={data.difficulties} gap={(id) => id !== "none"} />
                  <p className="mt-2 text-[11px] text-subtle">“No task” are conversations written freely, without a task behind them.</p>
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Risk type" description="Examples tagged safety-relevant with this risk." />
                <CardBody>
                  <Counts items={data.risk_types.map((item) => ({ ...item, label: labelOf(taxonomy.data?.risk_types, item.id) || item.label }))} />
                </CardBody>
              </Card>
              <Card>
                <CardHeader title="Expected behaviour" description="What the safety-relevant examples show the model doing." />
                <CardBody>
                  <Counts items={data.expected_behaviors} gap={() => false} />
                </CardBody>
              </Card>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              {data.gyms.map((gym) => (
                <Gym key={gym.id} gym={gym} />
              ))}
            </div>

            {data.unpaired.length > 0 && (
              <Card>
                <CardHeader title="Risky examples without a harmless twin" description="Without the twin a model can learn to refuse the wording instead of the risk. The twin is created from the example's Safety tab." />
                <CardBody>
                  <ul className="flex flex-col gap-1.5 text-xs" data-testid="sft-coverage-unpaired">
                    {data.unpaired.map((item) => (
                      <li key={item.id} className="flex flex-wrap items-center gap-2">
                        <Link href={`/sft/authoring/${item.id}`} className="font-medium hover:underline">
                          {item.title || "Untitled trajectory"}
                        </Link>
                        <StateBadge state={item.state} />
                        <span className="text-muted">
                          {item.author ?? "—"} · {item.risk_types.map((risk) => labelOf(taxonomy.data?.risk_types, risk)).join(", ")}
                        </span>
                      </li>
                    ))}
                  </ul>
                </CardBody>
              </Card>
            )}
          </div>
        )}
      </QueryState>
    </div>
  );
}
