"use client";

import { ArrowRight, Boxes, Database, GitFork, ListChecks, MessagesSquare, Rocket, ShieldCheck, Wrench } from "lucide-react";
import Link from "next/link";

import { BarList } from "@/components/charts";
import { PageHeader, QueryState, Stat } from "@/components/common";
import { Badge, Button, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { GITHUB_URL, useCatalog } from "@/lib/demo-data";
import { compact, num } from "@/lib/utils";

const TRY = [
  { href: "/chat", icon: MessagesSquare, title: "Watch an agent work", text: "Scripted chat sessions in which every tool call ran against a gym's real tools. Watch the database change row by row." },
  { href: "/tasks", icon: ListChecks, title: "Replay a verified task", text: "Ready-made tasks with reference solutions. Replay one and see the verifiers score the final database state." },
  { href: "/tools", icon: Wrench, title: "Call a tool", text: "Pick any tool of any gym, see its schema and call it with recorded arguments that work on the seed database." },
  { href: "/databases", icon: Database, title: "Query a seed database", text: "Every gym's real SQLite database, opened in your browser. Browse tables or run your own SQL." },
];

const PILLARS = [
  { title: "Gyms", text: "Simulated business applications with their own database and tools: helpdesk, CRM, e-commerce, ITSM, HR, payments, food delivery…" },
  { title: "Scored by state, not by words", text: "A task passes when the final database is right: SQL checks, row-level diffs that catch collateral damage, tool-output and Python verifiers." },
  { title: "Self-proving tasks", text: "A task is saved only after its reference solution passes every verifier and the untouched start state fails them." },
  { title: "Any model", text: "Ollama, OpenAI, Anthropic, Gemini or any OpenAI-compatible endpoint, with native tool calling or a ReAct fallback." },
  { title: "Rollouts & training data", text: "Tasks × models × repeats with pass@k / pass^k, failure breakdowns and training exports in native, OpenAI and Anthropic formats." },
  { title: "RL environment contract", text: "reset / step / close with observations, rewards and deterministic seeds — also over HTTP for external trainers." },
];

export default function Dashboard() {
  const catalog = useCatalog();
  return (
    <div>
      <PageHeader
        title="Agentic RL Environment Platform"
        description="Build simulated applications (“gyms”) with their own database and tools, give language-model agents tasks in them, watch them work, and score the result from the final state of the environment."
        actions={
          <>
            <Button asChild variant="primary">
              <Link href="/chat">
                <MessagesSquare /> Try a chat
              </Link>
            </Button>
            <Button asChild>
              <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer">
                <GitFork /> GitHub
              </a>
            </Button>
          </>
        }
      />
      <QueryState query={catalog} loadingLabel="Loading the gym catalog…">
        {(data) => (
          <div className="flex flex-col gap-5">
            <div className="grid grid-cols-2 gap-2.5 md:grid-cols-3 xl:grid-cols-6">
              <Stat label="Gyms" value={data.totals.gyms} hint={`${data.gyms.filter((g) => g.kind === "built-in").length} built-in, ${data.gyms.filter((g) => g.kind === "imported").length} imported`} />
              <Stat label="Tools" value={num(data.totals.tools)} hint="with JSON schemas" />
              <Stat label="Tables" value={num(data.totals.tables)} />
              <Stat label="Seeded rows" value={compact(data.totals.rows)} hint="in the shipped seed databases" />
              <Stat label="Ready-made tasks" value={data.totals.tasks} hint="each with a reference solution" />
              <Stat label="Tool tests" value={num(data.totals.tool_tests)} hint="data-driven, run on real tools" tone="success" />
            </div>

            <section>
              <h2 className="mb-2 text-[13px] font-semibold">Try it here</h2>
              <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
                {TRY.map((item) => (
                  <Link key={item.href} href={item.href} className="group rounded-lg border border-border bg-background p-3.5 transition-colors hover:border-accent/50 hover:bg-surface">
                    <item.icon className="size-5 text-accent" />
                    <p className="mt-2 flex items-center gap-1 text-[13px] font-semibold">
                      {item.title} <ArrowRight className="size-3.5 opacity-0 transition-opacity group-hover:opacity-100" />
                    </p>
                    <p className="mt-0.5 text-xs text-muted">{item.text}</p>
                  </Link>
                ))}
              </div>
            </section>

            <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
              <Card>
                <CardHeader title="Gyms" description="Simulated applications, each with its own seed database and tools." actions={<Button asChild size="sm" variant="ghost"><Link href="/gyms">All gyms <ArrowRight /></Link></Button>} />
                <ul className="divide-y divide-border">
                  {data.gyms.map((gym) => (
                    <li key={gym.id}>
                      <Link href={`/gyms/${gym.id}`} className="flex items-center gap-3 px-3.5 py-2 hover:bg-surface">
                        <Boxes className="size-4 shrink-0 text-muted" />
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-[13px] font-medium">{gym.name}</p>
                          <p className="truncate text-xs text-muted">{gym.description}</p>
                        </div>
                        <Badge tone={gym.kind === "built-in" ? "info" : "violet"}>{gym.kind}</Badge>
                        <span className="tabular hidden w-28 text-right text-xs text-muted sm:block">
                          {gym.tools} tools · {gym.tasks} tasks
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </Card>
              <div className="flex flex-col gap-4">
                <Card>
                  <CardHeader title="Tools per gym" description="Imported gyms are generated from MCP tool definitions." />
                  <CardBody>
                    <BarList items={data.gyms.map((g) => ({ key: g.id, label: g.name, value: g.tools }))} format={(v) => num(v)} max={Math.max(...data.gyms.map((g) => g.tools))} />
                  </CardBody>
                </Card>
                <Card>
                  <CardBody className="flex items-start gap-3">
                    <ShieldCheck className="mt-0.5 size-5 shrink-0 text-success" />
                    <div className="text-xs text-muted">
                      <p className="text-[13px] font-semibold text-foreground">Real data, no server</p>
                      Seed databases, tool results, test reports and evaluations on this site were produced by the platform itself ({data.recorded_at}) and are replayed in your browser. No AI model runs here: chat answers are scripted, the tool calls in them are real.
                    </div>
                  </CardBody>
                </Card>
              </div>
            </div>

            <section>
              <h2 className="mb-2 text-[13px] font-semibold">What the full platform does</h2>
              <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
                {PILLARS.map((p) => (
                  <div key={p.title} className="rounded-lg border border-border px-3.5 py-3">
                    <p className="text-[13px] font-semibold">{p.title}</p>
                    <p className="mt-0.5 text-xs text-muted">{p.text}</p>
                  </div>
                ))}
              </div>
            </section>

            <Card>
              <CardBody className="flex flex-wrap items-center gap-3">
                <Rocket className="size-5 text-accent" />
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] font-semibold">Run the full platform</p>
                  <p className="text-xs text-muted">Live models, real-time runs, rollouts, uploads of your own gyms, users and API keys: one <code className="font-mono">docker compose up</code> on your machine.</p>
                </div>
                <Button asChild variant="primary">
                  <Link href="/get-started">Setup instructions</Link>
                </Button>
              </CardBody>
            </Card>
          </div>
        )}
      </QueryState>
    </div>
  );
}
