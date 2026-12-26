"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as React from "react";
import { toast } from "sonner";

import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { num } from "@/lib/utils";

import { ErrorState, Loading, Notice } from "./common";
import { ContextPicker, ContextSummary, contextEffects, fieldLabel, type ContextChoice } from "./context-picker";
import { ConfirmDialog } from "./ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Field, Select } from "./ui/primitives";
import { Table, Td, Th, Tr } from "./ui/table";

const SOURCES: Record<string, string> = {
  configured: "Chosen on this page for this database.",
  seed: "The user this database was registered with.",
  gym: "The gym's own default user.",
  fallback: "The gym's own default user is not in this database, so the gym picked a user by rule. Choose one below to make it deliberate.",
};

/** The Context tab of a gym: what its tools take from the acting user, per seed database, and the default. */
export function GymContext({ gymId, gym }: { gymId: string; gym: any }) {
  const can = useCan();
  const queryClient = useQueryClient();
  const seeds: any[] = gym.database?.seeds ?? [];
  const [seedId, setSeedId] = React.useState<string>("");
  const [choice, setChoice] = React.useState<ContextChoice | null>(null);
  const [confirm, setConfirm] = React.useState<"save" | "clear" | null>(null);
  const info = useQuery({ queryKey: ["gym-context", gymId, seedId || null], queryFn: () => api(`/gyms/${gymId}/context`, { params: { seed_id: seedId || undefined } }) });

  const save = useMutation({
    mutationFn: (principal: ContextChoice | null) => api(`/gyms/${gymId}/context/default`, { method: "PUT", body: { seed_id: info.data?.seed_id ?? null, principal } }),
    onSuccess: (result) => {
      setChoice(null);
      setConfirm(null);
      for (const key of ["gym-context", "gym-context-preview", "gym-seeds", "gym", "tasks"]) queryClient.invalidateQueries({ queryKey: [key] });
      const queued = result.tasks_queued_for_validation;
      toast.success(result.configured ? "Default context saved" : "Default context cleared", { description: queued ? `${queued} task(s) are being validated again.` : undefined });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (info.error && !info.data) return <ErrorState error={info.error} onRetry={() => info.refetch()} />;
  if (!info.data) return <Loading />;
  const data = info.data;
  const roles = Object.entries(data.roles ?? {}) as Array<[string, string[]]>;

  return (
    <div className="flex flex-col gap-4" data-testid="gym-context">
      <Card>
        <CardHeader
          title="What the tools take from the acting user"
          description="Every tool call is made as one user of the gym's database. Depending on the gym, that user decides which records can be reached, which values new records get, and which actions are allowed."
          actions={
            seeds.length > 1 ? (
              <Field label="Database" className="min-w-56">
                <Select
                  aria-label="Database"
                  value={seedId}
                  onChange={(event) => {
                    setSeedId(event.target.value);
                    setChoice(null);
                  }}
                >
                  <option value="">The gym&apos;s default database</option>
                  {seeds.map((seed) => (
                    <option key={seed.id} value={seed.id}>
                      {seed.name || seed.id}
                      {seed.default ? " (default)" : ""}
                    </option>
                  ))}
                </Select>
              </Field>
            ) : undefined
          }
        />
        <CardBody className="flex flex-col gap-2">
          <ul className="list-disc space-y-1 pl-4 text-[13px] text-muted" data-testid="context-effects">
            {contextEffects(data).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <p className="text-xs text-subtle">
            Acting users come from the table <span className="font-mono">{data.principal_table}</span> ({num(data.user_count)} users in {data.seed_name || data.seed_id}).
          </p>
        </CardBody>
      </Card>

      {data.fields.map((field: any) => (
        <Card key={field.field}>
          <CardHeader
            title={`${fieldLabel(field.field)} (${field.field})`}
            description={
              field.restricts_records
                ? `The tools only reach records whose ${field.column} is the acting ${fieldLabel(field.field).toLowerCase()}. Choose the context to work in another one.`
                : `Records the tools create get the acting ${fieldLabel(field.field).toLowerCase()}. Reading is not limited by it.`
            }
          />
          <Table>
            <thead>
              <tr>
                <Th>{fieldLabel(field.field)}</Th>
                <Th>Value</Th>
                <Th className="text-right">Users</Th>
                {field.restricts_records && <Th className="text-right">Records</Th>}
                <Th />
              </tr>
            </thead>
            <tbody>
              {field.values.map((item: any) => (
                <Tr key={String(item.value)}>
                  <Td className="font-medium">{item.label ?? "—"}</Td>
                  <Td className="font-mono text-xs text-muted">{String(item.value)}</Td>
                  <Td className="tabular text-right">{num(item.users)}</Td>
                  {field.restricts_records && <Td className="tabular text-right">{num(item.records ?? 0)}</Td>}
                  <Td className="text-right">{String(data.default?.context?.[field.field]) === String(item.value) && <Badge tone="info">default context</Badge>}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
          {field.value_count > field.values.length && <CardBody className="text-xs text-subtle">Showing {field.values.length} of {num(field.value_count)} values.</CardBody>}
        </Card>
      ))}

      {roles.length > 0 && (
        <Card>
          <CardHeader title="Roles" description="A tool that needs a permission the acting user's role does not grant answers with a permission error." />
          <Table>
            <thead>
              <tr>
                <Th>Role</Th>
                <Th>Permissions</Th>
              </tr>
            </thead>
            <tbody>
              {roles.map(([role, permissions]) => (
                <Tr key={role}>
                  <Td className="font-medium">{role}</Td>
                  <Td className="text-xs text-muted">{permissions.includes("*") ? "everything" : permissions.join(", ")}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        </Card>
      )}

      <Card>
        <CardHeader
          title="Default context of this database"
          description="Used by every task, chat, tool session and test on this database that does not choose a context itself."
        />
        <CardBody className="flex flex-col gap-3">
          {data.default?.error ? (
            <Notice tone="warning">{data.default.error}</Notice>
          ) : (
            <div className="rounded-md border border-border p-2.5">
              <ContextSummary info={data} preview={{ principal: data.default, visibility: data.default.visibility, replaced: Object.keys(data.configured?.context ?? {}) }} />
              <p className="mt-1.5 text-xs text-subtle">{SOURCES[data.default.source] ?? ""}</p>
            </div>
          )}
          {can.admin ? (
            <>
              <ContextPicker gymId={gymId} seedId={data.seed_id} value={choice} onChange={setChoice} label="New default" defaultLabel="no change" />
              <div className="flex flex-wrap gap-2">
                <Button variant="primary" disabled={!choice} onClick={() => setConfirm("save")}>
                  Save as default
                </Button>
                {data.configured && (
                  <Button variant="secondary" onClick={() => setConfirm("clear")}>
                    Clear the saved default
                  </Button>
                )}
              </div>
            </>
          ) : (
            <p className="text-xs text-muted">Changing the default needs the administrator role. Tasks, chats and tool sessions can choose their own context in their settings.</p>
          )}
        </CardBody>
      </Card>

      <ConfirmDialog
        open={confirm !== null}
        onOpenChange={(open) => !open && setConfirm(null)}
        title={confirm === "clear" ? "Clear the saved default context?" : "Save this context as the default?"}
        description="Tasks that start from this database without choosing a context were validated with the current default. They are marked as not validated and validated again with the new one; tasks written for the old context may fail."
        confirmLabel={confirm === "clear" ? "Clear" : "Save"}
        loading={save.isPending}
        onConfirm={() => save.mutate(confirm === "clear" ? null : choice)}
      />
    </div>
  );
}
