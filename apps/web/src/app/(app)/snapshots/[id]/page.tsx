"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { ErrorState, KeyValue, Loading, Notice, PageHeader } from "@/components/common";
import { DbBrowser, type DbSource } from "@/components/db-browser";
import { Card, CardBody, Mono } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { bytes, dateTime } from "@/lib/utils";

export default function SnapshotPage() {
  const { id } = useParams<{ id: string }>();
  const can = useCan();
  const query = useQuery({ queryKey: ["snapshot", id], queryFn: () => api(`/snapshots/${id}`) });
  if (query.error && !query.data) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!query.data) return <Loading />;
  const snapshot = query.data;
  const source: DbSource = {
    key: ["snapshot-rows", id],
    tables: snapshot.schema?.tables ?? [],
    rows: (target, page, pageSize) => ({ path: `/snapshots/${id}/tables/${target.table}`, params: { page, page_size: pageSize } }),
    queryPath: can.write ? `/snapshots/${id}/query` : undefined,
  };
  return (
    <>
      <PageHeader breadcrumb={[{ label: "Databases", href: "/databases" }, { label: "Snapshots" }, { label: snapshot.label || id }]} title={snapshot.label || id} description="An immutable database state. Opening it never changes it; 'Restore' creates a new environment instance from it." />
      <Card className="mb-4">
        <CardBody>
          <KeyValue
            columns={4}
            items={[
              ["Gym", `${snapshot.gym_id}@${snapshot.gym_version}`],
              ["Source", snapshot.run_id ? <Link key="r" href={`/runs/${snapshot.run_id}`} className="hover:underline">final state of run {snapshot.run_id.slice(-8)}</Link> : snapshot.source.replaceAll("_", " ")],
              ["State hash", <Mono key="h">{snapshot.snapshot_hash.slice(0, 24)}…</Mono>],
              ["Size", bytes(snapshot.size_bytes)],
              ["Created", dateTime(snapshot.created_at)],
              ["Used by tasks", snapshot.references?.task_ids?.length ? snapshot.references.task_ids.map((taskId: string) => <Link key={taskId} href={`/tasks/${taskId}`} className="mr-2 hover:underline">{taskId}</Link>) : "none"],
              ["Runs that started here", snapshot.references?.runs ?? 0],
            ]}
          />
        </CardBody>
      </Card>
      {snapshot.available ? <DbBrowser source={source} /> : <Notice tone="warning">The stored data of this snapshot is no longer available.</Notice>}
    </>
  );
}
