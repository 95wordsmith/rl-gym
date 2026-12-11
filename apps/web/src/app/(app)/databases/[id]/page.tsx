"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Camera, PlugZap } from "lucide-react";
import { useParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { ErrorState, KeyValue, Loading, Notice, PageHeader } from "@/components/common";
import { DbBrowser, type DbSource } from "@/components/db-browser";
import { Badge, Button, Card, CardBody, CardHeader, Select } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { bytes, dateTime, num } from "@/lib/utils";

export default function DatabasePage() {
  const { id } = useParams<{ id: string }>();
  const can = useCan();
  const [gymId, setGymId] = React.useState("");
  const query = useQuery({ queryKey: ["database", id], queryFn: () => api(`/databases/${id}`) });
  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const compatibility = useQuery({ queryKey: ["database-compat", id, gymId], queryFn: () => api(`/databases/${id}/compatibility`, { params: { gym_id: gymId } }), enabled: !!gymId, retry: false });
  const test = useMutation({
    mutationFn: () => api(`/databases/${id}/test`, { method: "POST" }),
    onSuccess: (result) => (result.ok ? toast.success(result.message ?? "Connection works") : toast.error(result.message ?? "Connection failed")),
    onError: (error) => toast.error(errorMessage(error)),
  });
  const snapshot = useMutation({
    mutationFn: () => api(`/databases/${id}/snapshot`, { body: { label: query.data?.name, gym_id: gymId || undefined } }),
    onSuccess: () => toast.success("Snapshot saved. Tasks can now start from it."),
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (query.error && !query.data) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!query.data) return <Loading />;
  const database = query.data;
  const source: DbSource = {
    key: ["database-rows", id],
    tables: database.schema?.tables ?? [],
    rows: (target, page, pageSize) => ({ path: `/databases/${id}/tables/${target.table}`, params: { page, page_size: pageSize } }),
    queryPath: can.write ? `/databases/${id}/query` : undefined,
  };

  return (
    <>
      <PageHeader
        breadcrumb={[{ label: "Databases", href: "/databases" }, { label: database.name }]}
        title={
          <span className="flex items-center gap-2">
            {database.name} <Badge tone={database.status === "ready" ? "success" : "warning"}>{database.status}</Badge>
          </span>
        }
        actions={
          can.write && (
            <>
              <Button size="sm" onClick={() => test.mutate()} loading={test.isPending}>
                <PlugZap /> Test connection
              </Button>
              {database.usable_as_initial_state && (
                <Button size="sm" onClick={() => snapshot.mutate()} loading={snapshot.isPending}>
                  <Camera /> Save as snapshot
                </Button>
              )}
            </>
          )
        }
      />
      <div className="mb-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardBody>
            <KeyValue
              items={[
                ["Kind", database.kind.replaceAll("_", " ")],
                ["Engine", database.engine],
                ["Tables", num(database.table_count)],
                ["Size", bytes(database.size_bytes)],
                ["Associated gym", database.gym_id ?? "—"],
                ["Added", dateTime(database.created_at)],
                ["Usable as a task's initial state", database.usable_as_initial_state ? "yes" : "no (external databases are read-only)"],
                ["Reachable", database.reachable === false ? "no" : "yes"],
              ]}
            />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Compatibility with a gym" description="Does this database have the tables and columns a gym's tools expect?" />
          <CardBody className="flex flex-col gap-2">
            <Select aria-label="Gym" value={gymId} onChange={(event) => setGymId(event.target.value)}>
              <option value="">Choose a gym…</option>
              {(gyms.data?.items ?? []).filter((gym: any) => gym.active_version).map((gym: any) => (
                <option key={gym.id} value={gym.id}>
                  {gym.name}
                </option>
              ))}
            </Select>
            {compatibility.error && <ErrorState error={compatibility.error} className="py-4" />}
            {compatibility.data && (
              <Notice tone={compatibility.data.compatible ? "success" : "warning"}>
                {compatibility.data.compatible
                  ? `Compatible with ${compatibility.data.gym_id}@${compatibility.data.gym_version}: all ${compatibility.data.required_tables.length} required tables are present.`
                  : `Not compatible: missing ${compatibility.data.missing_tables.join(", ") || "expected columns"}${compatibility.data.column_gaps?.length ? ` · ${compatibility.data.column_gaps.length} column difference(s)` : ""}.`}
              </Notice>
            )}
          </CardBody>
        </Card>
      </div>
      <DbBrowser source={source} />
    </>
  );
}
