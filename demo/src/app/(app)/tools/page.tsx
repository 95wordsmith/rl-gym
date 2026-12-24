"use client";

import { Play, RotateCcw, Search } from "lucide-react";
import * as React from "react";

import { DbExplorer } from "@/components/db-explorer";
import { DiffView } from "@/components/diff-view";
import { GymPicker, useQueryParam } from "@/components/gym-picker";
import { Empty, InlineError, JsonPanel, Notice, PageHeader, QueryState } from "@/components/common";
import { ToolBadges, ToolSchema } from "@/components/tool-schema";
import { Badge, Button, Card, CardBody, CardHeader, Input, Textarea } from "@/components/ui/primitives";
import type { GymDetail, ToolSample } from "@/lib/demo-data";
import { sleep, useGym } from "@/lib/demo-data";
import { useGymDb } from "@/lib/use-gym-db";
import { cn, parseJson, pretty } from "@/lib/utils";

function canonical(value: any): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object")
    return `{${Object.keys(value)
      .sort()
      .map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`)
      .join(",")}}`;
  return JSON.stringify(value);
}

interface CallLog {
  id: number;
  tool: string;
  sample: ToolSample;
}

function Explorer({ gym, initialTool }: { gym: GymDetail; initialTool?: string }) {
  const [query, setQuery] = React.useState("");
  const [toolName, setToolName] = React.useState(initialTool && gym.tools.some((t) => t.name === initialTool) ? initialTool : (gym.tools.find((t) => gym.samples[t.name]?.length)?.name ?? gym.tools[0]?.name));
  const tool = gym.tools.find((t) => t.name === toolName)!;
  const samples = gym.samples[toolName] ?? [];
  const [args, setArgs] = React.useState(() => pretty(samples[0]?.arguments ?? {}));
  const [running, setRunning] = React.useState(false);
  const [problem, setProblem] = React.useState<string | null>(null);
  const [log, setLog] = React.useState<CallLog[]>([]);
  const work = useGymDb(gym.id);

  const selectTool = (name: string) => {
    setToolName(name);
    setArgs(pretty((gym.samples[name] ?? [])[0]?.arguments ?? {}));
    setProblem(null);
  };

  const call = async () => {
    const parsed = parseJson(args);
    if (parsed.error) return setProblem(`The arguments are not valid JSON: ${parsed.error}`);
    const match = samples.find((s) => canonical(s.arguments) === canonical(parsed.value ?? {}));
    if (!match) {
      return setProblem(
        "The demo can only replay calls that were recorded from the real tool. Pick one of the recorded argument sets below (you can still edit whitespace). In the full platform any arguments go straight to the tool.",
      );
    }
    setProblem(null);
    setRunning(true);
    await sleep(250 + Math.random() * 300);
    work.apply(match.diff.changes);
    setLog((current) => [{ id: Date.now(), tool: toolName, sample: match }, ...current]);
    setRunning(false);
  };

  const shown = gym.tools.filter((t) => !query || `${t.name} ${t.description}`.toLowerCase().includes(query.toLowerCase()));
  const last = log[0];

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
        <Card className="flex max-h-[720px] flex-col">
          <div className="relative border-b border-border p-2">
            <Search className="pointer-events-none absolute left-4 top-4 size-3.5 text-subtle" />
            <Input className="pl-7" placeholder={`Search ${gym.tools.length} tools…`} value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search tools" />
          </div>
          <ul className="scroll-thin min-h-0 flex-1 overflow-y-auto p-1">
            {shown.map((t) => (
              <li key={t.name}>
                <button
                  type="button"
                  onClick={() => selectTool(t.name)}
                  className={cn("flex w-full items-center gap-1.5 rounded px-2 py-1 text-left hover:bg-surface-2", t.name === toolName && "bg-surface-2")}
                >
                  <span className={cn("size-1.5 shrink-0 rounded-full", t.read_only ? "bg-subtle" : "bg-warning")} />
                  <span className={cn("min-w-0 flex-1 truncate font-mono text-[12px]", t.name === toolName && "font-semibold")}>{t.name}</span>
                  {!gym.samples[t.name]?.length && <span className="text-[10px] text-subtle">schema</span>}
                </button>
              </li>
            ))}
          </ul>
        </Card>
        <div className="flex min-w-0 flex-col gap-3">
          <Card>
            <CardBody>
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-mono text-[15px] font-semibold">{tool.name}</span>
                <ToolBadges tool={tool} />
              </div>
              <p className="mt-1 text-[13px] text-muted">{tool.description}</p>
            </CardBody>
          </Card>
          <ToolSchema tool={tool} />
          <Card>
            <CardHeader
              title="Call it"
              description={samples.length ? "Arguments recorded from the gym's tool tests; the result and the row changes are what the real tool produced on the seed database." : undefined}
              actions={
                <Button variant="primary" size="sm" onClick={call} loading={running} disabled={!samples.length}>
                  <Play /> Execute
                </Button>
              }
            />
            <CardBody className="flex flex-col gap-2.5">
              {samples.length ? (
                <>
                  <div className="flex flex-wrap gap-1.5">
                    {samples.map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        title={s.description}
                        onClick={() => setArgs(pretty(s.arguments))}
                        className={cn("rounded-md border border-border px-2 py-1 text-left text-[11.5px] hover:bg-surface-2", canonical(parseJson(args).value) === canonical(s.arguments) && "border-accent bg-accent-soft")}
                      >
                        <span className="font-mono">{s.id}</span> {!s.ok && <Badge tone="danger">refused</Badge>}
                      </button>
                    ))}
                  </div>
                  <Textarea className="min-h-24 font-mono text-[12px]" spellCheck={false} value={args} onChange={(e) => setArgs(e.target.value)} aria-label="Arguments (JSON)" />
                  {problem && <InlineError error={problem} />}
                </>
              ) : (
                <Empty className="py-4" title="No recorded call for this tool" description="Its tests need setup steps or another acting user, so the demo shows only its schema. The full platform calls any tool with any arguments." />
              )}
            </CardBody>
          </Card>
          {last && (
            <Card>
              <CardHeader
                title={
                  <span className="flex items-center gap-2">
                    Result of <span className="font-mono">{last.tool}</span>
                    <Badge tone={last.sample.ok ? "success" : "danger"}>{last.sample.ok ? "ok" : (last.sample.result?.error?.code ?? "error")}</Badge>
                  </span>
                }
                description={last.sample.description}
              />
              <CardBody className="flex flex-col gap-3">
                {!last.sample.ok && last.sample.result?.error && (
                  <p className="text-xs text-danger">
                    <span className="font-mono font-medium">{last.sample.result.error.code}</span> — {last.sample.result.error.message}
                  </p>
                )}
                <JsonPanel label="Output" value={last.sample.result} defaultOpen maxHeight={360} tone={last.sample.ok ? undefined : "danger"} />
                <div>
                  <p className="mb-1.5 text-xs font-medium text-muted">State changes</p>
                  <DiffView changes={last.sample.diff.changes} empty={last.sample.ok ? "No state change: a read-only call." : "Nothing changed: a refused call never leaves a partial write."} />
                </div>
              </CardBody>
            </Card>
          )}
        </div>
      </div>
      <Card>
        <CardHeader
          title="Environment state"
          description={`Your working copy of the ${gym.name} seed database. Rows changed by your calls are highlighted.`}
          actions={
            <Button
              size="sm"
              onClick={() => {
                work.reset();
                setLog([]);
              }}
            >
              <RotateCcw /> Reset environment
            </Button>
          }
        />
        <CardBody>
          <DbExplorer db={work.db} error={work.error} changes={work.changes} version={work.version} height={340} />
        </CardBody>
      </Card>
      {log.length > 1 && (
        <Card>
          <CardHeader title="Call history" />
          <ul className="divide-y divide-border">
            {log.map((entry) => (
              <li key={entry.id} className="flex items-center gap-2 px-3.5 py-1.5 text-xs">
                <span className="font-mono font-medium">{entry.tool}</span>
                <span className="font-mono text-muted">{entry.sample.id}</span>
                <Badge tone={entry.sample.ok ? "success" : "danger"}>{entry.sample.ok ? "ok" : "refused"}</Badge>
                <span className="ml-auto text-muted">{entry.sample.diff.changes.length} row change(s)</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

export default function ToolsPage() {
  const [gymId, setGymId] = useQueryParam("gym", "helpdesk");
  const [initialTool] = useQueryParam("tool", "");
  const gym = useGym(gymId);
  return (
    <div>
      <PageHeader
        title="Tool Explorer"
        description="Call any tool of a gym by hand and see exactly what it returns and which rows it changes, in an isolated copy of the environment."
        actions={<GymPicker value={gymId} onChange={setGymId} className="w-64" />}
      />
      <Notice className="mb-4">
        Each recorded call was executed by the gym&apos;s real tool code on a fresh copy of the seed database; its row changes are applied to your copy here. Calls made one after another were recorded independently.
      </Notice>
      <QueryState query={gym} loadingLabel="Loading the gym's tools…">
        {(g) => <Explorer key={`${g.id}:${initialTool}`} gym={g} initialTool={initialTool || undefined} />}
      </QueryState>
    </div>
  );
}
