"use client";

import { useQuery } from "@tanstack/react-query";
import { Download, Upload } from "lucide-react";
import Link from "next/link";

import { Empty, PageHeader, QueryState, ValidationBadge } from "@/components/common";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { api, apiUrl } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { num, relativeTime } from "@/lib/utils";

export default function GymsPage() {
  const can = useCan();
  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms"), refetchInterval: 15_000 });
  return (
    <>
      <PageHeader
        title="Gyms"
        description="A gym is a simulated application: its own database, a set of tools an agent can call, and the rules those tools enforce."
        actions={
          <>
            <Button asChild size="sm">
              <a href={apiUrl("/gyms/example-package")}>
                <Download /> Example gym package
              </a>
            </Button>
            {can.write && (
              <Button asChild size="sm" variant="primary">
                <Link href="/gyms/register">
                  <Upload /> Register gym
                </Link>
              </Button>
            )}
          </>
        }
      />
      <QueryState query={gyms}>
        {(data) =>
          data.items.length === 0 ? (
            <Card>
              <Empty title="No gyms are registered" description="Built-in gyms are registered when the platform starts. Check the API logs if this list stays empty." />
            </Card>
          ) : (
            <Card>
              <Table>
                <thead>
                  <tr>
                    <Th>Gym</Th>
                    <Th>Domain</Th>
                    <Th>Status</Th>
                    <Th>Version</Th>
                    <Th className="text-right">Tools</Th>
                    <Th className="text-right">Tasks</Th>
                    <Th>Database</Th>
                    <Th>Source</Th>
                    <Th className="text-right">Updated</Th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((gym: any) => {
                    const pending = gym.versions.filter((version: any) => !["active", "archived"].includes(version.status));
                    return (
                      <Tr key={gym.id}>
                        <Td className="max-w-[30rem]">
                          <Link href={`/gyms/${gym.id}`} className="font-medium hover:underline">
                            {gym.name}
                          </Link>
                          <p className="truncate text-xs text-muted">{gym.description}</p>
                        </Td>
                        <Td className="text-muted">{gym.domain || "—"}</Td>
                        <Td>
                          <span className="flex flex-wrap items-center gap-1">
                            <ValidationBadge status={gym.status} />
                            {pending.map((version: any) => (
                              <Link key={version.version} href={`/gyms/register?gym=${gym.id}&version=${version.version}`}>
                                <Badge tone="info">
                                  v{version.version} {version.status}
                                </Badge>
                              </Link>
                            ))}
                          </span>
                        </Td>
                        <Td className="font-mono text-[12px]">{gym.active_version ?? "—"}</Td>
                        <Td className="tabular text-right">{num(gym.tool_count)}</Td>
                        <Td className="tabular text-right">
                          <Link href={`/tasks?gym_id=${gym.id}`} className="hover:underline">
                            {num(gym.task_count)}
                          </Link>
                        </Td>
                        <Td className="text-muted">{gym.database_engine}</Td>
                        <Td>{gym.source === "builtin" ? <Badge tone="outline">built-in</Badge> : <Badge tone="violet">uploaded · sandboxed</Badge>}</Td>
                        <Td className="whitespace-nowrap text-right text-muted">{relativeTime(gym.updated_at)}</Td>
                      </Tr>
                    );
                  })}
                </tbody>
              </Table>
            </Card>
          )
        }
      </QueryState>
    </>
  );
}
