"use client";

import { Boxes, Upload } from "lucide-react";
import Link from "next/link";

import { Notice, PageHeader, QueryState } from "@/components/common";
import { Tooltip } from "@/components/ui/overlay";
import { Badge, Button } from "@/components/ui/primitives";
import { useCatalog } from "@/lib/demo-data";
import { bytes, compact, num } from "@/lib/utils";

export default function GymsPage() {
  const catalog = useCatalog();
  return (
    <div>
      <PageHeader
        title="Gyms"
        description="Simulated applications with their own database, tools and rules. Built-in gyms are written for the platform; imported gyms are generated from MCP tool definitions and exported data with gymctl import-mcp."
        actions={
          <Tooltip content="Uploading a gym package (validated in a sandbox) needs the full platform.">
            <span>
              <Button disabled>
                <Upload /> Register gym
              </Button>
            </span>
          </Tooltip>
        }
      />
      <QueryState query={catalog}>
        {(data) => (
          <>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {data.gyms.map((gym) => (
                <Link key={gym.id} href={`/gyms/${gym.id}`} className="flex flex-col rounded-lg border border-border bg-background p-3.5 transition-colors hover:border-accent/50 hover:bg-surface">
                  <div className="flex items-start gap-2">
                    <Boxes className="mt-0.5 size-4 shrink-0 text-accent" />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[13px] font-semibold">{gym.name}</p>
                      <p className="font-mono text-[11px] text-subtle">
                        {gym.id}@{gym.version}
                      </p>
                    </div>
                    <Badge tone={gym.kind === "built-in" ? "info" : "violet"}>{gym.kind}</Badge>
                  </div>
                  <p className="mt-2 line-clamp-2 flex-1 text-xs text-muted">{gym.description}</p>
                  <div className="tabular mt-3 grid grid-cols-4 gap-1 text-center text-[11px] text-muted">
                    <div>
                      <p className="text-[13px] font-semibold text-foreground">{gym.tools}</p>tools
                    </div>
                    <div>
                      <p className="text-[13px] font-semibold text-foreground">{gym.tables}</p>tables
                    </div>
                    <div>
                      <p className="text-[13px] font-semibold text-foreground">{compact(gym.rows)}</p>rows
                    </div>
                    <div>
                      <p className="text-[13px] font-semibold text-foreground">{gym.tasks}</p>tasks
                    </div>
                  </div>
                  <div className="mt-2.5 flex items-center gap-2 border-t border-border pt-2 text-[11px] text-muted">
                    <Badge tone={gym.tool_tests_passed === gym.tool_tests ? "success" : "warning"}>
                      {num(gym.tool_tests_passed)}/{num(gym.tool_tests)} tool tests pass
                    </Badge>
                    <span className="ml-auto">database {bytes(gym.db_gz_bytes)} download</span>
                  </div>
                </Link>
              ))}
            </div>
            <Notice className="mt-4">The full platform also lets you upload your own gym as a ZIP package (validated in a Docker sandbox), add more seed databases to a gym, and activate or archive gym versions.</Notice>
          </>
        )}
      </QueryState>
    </div>
  );
}
