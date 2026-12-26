"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import * as React from "react";

import { api, errorMessage } from "@/lib/api";
import { cn, num } from "@/lib/utils";

import { Dialog } from "./ui/overlay";
import { Badge, Button, Field, Input, Select } from "./ui/primitives";

/** Who the agent acts as: a user of the gym's database, optionally with other context values. */
export interface ContextChoice {
  user_ref: string;
  role?: string | null;
  /** Fields of the user's row that the tools see with another value, e.g. `{ org_id: "…" }`. */
  context?: Record<string, string | number | boolean | null> | null;
}

const PAGE = 8;

/** "Organisation" for `org_id`, "Organization id" for `organizationId`. */
export function fieldLabel(field: string): string {
  if (/^org(_id|Id)?$|^organi[sz]ation(_id|Id)?$/.test(field)) return "Organisation";
  if (/^tenant(_id|Id)?$/.test(field)) return "Tenant";
  if (/^merchant(_id|Id)?$/.test(field)) return "Merchant";
  if (/^workspace(_id|Id)?$/.test(field)) return "Workspace";
  const words = field.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/_/g, " ").replace(/\s+id$/i, "").trim().toLowerCase();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function valueLabel(field: any, value: unknown): string {
  const found = (field?.values ?? []).find((item: any) => String(item.value) === String(value));
  return found?.label ? found.label : value === null || value === undefined ? "none" : String(value);
}

/** One sentence per way the gym's tools use the acting user. */
export function contextEffects(info: any): string[] {
  const lines: string[] = [];
  for (const field of info?.fields ?? []) {
    const label = fieldLabel(field.field).toLowerCase();
    if (field.restricts_records) lines.push(`The tools only read and change records of the acting ${label}. Records of every other ${label} cannot be reached.`);
    if (field.new_record_tools) lines.push(`${field.new_record_tools} tool${field.new_record_tools === 1 ? "" : "s"} give the records they create the acting ${label}.`);
    if (field.filter_tools) lines.push(`${field.filter_tools} tool${field.filter_tools === 1 ? "" : "s"} can filter by the acting ${label}.`);
  }
  const roles = Object.keys(info?.roles ?? {});
  if (roles.length) lines.push(`What a tool may do depends on the acting user's role (${roles.join(", ")}).`);
  if (info && !info.declarative) lines.push("This gym's tools are written as code: some of them only show what the acting user may see (their own groups, projects, channels or accounts).");
  else if (info?.coded_tools) lines.push(`${info.coded_tools} of the ${info.tool_count} tools are written as code and may use the acting user in their own way (for example "my" records).`);
  if (!lines.length) lines.push("The tools of this gym do not limit records by the acting user.");
  return lines;
}

function Reach({ visibility }: { visibility: any }) {
  if (!visibility) return null;
  const share = visibility.total ? Math.round((visibility.visible / visibility.total) * 100) : 100;
  return (
    <span data-testid="context-reach">
      Tools reach <strong className="text-foreground">{num(visibility.visible)}</strong> of {num(visibility.total)} records ({share}%) in {visibility.restricted_tables} tables.
    </span>
  );
}

/** What one resolved context is: user, role, context values and reach. */
export function ContextSummary({ info, preview, className }: { info: any; preview: any; className?: string }) {
  const principal = preview?.principal;
  if (!principal) return null;
  return (
    <div className={cn("space-y-1 text-xs text-muted", className)} data-testid="context-summary">
      <div>
        Acting as <strong className="text-foreground">{principal.name ?? principal.email ?? principal.user_id}</strong>
        {principal.role ? ` (${principal.role})` : ""} <span className="font-mono text-[11px] text-subtle">{principal.user_ref}</span>
      </div>
      {(info?.fields ?? []).map((field: any) => (
        <div key={field.field}>
          {fieldLabel(field.field)}: <strong className="text-foreground">{valueLabel(field, principal.context?.[field.field])}</strong>{" "}
          <span className="font-mono text-[11px] text-subtle">{String(principal.context?.[field.field] ?? "")}</span>
          {(preview.replaced ?? []).includes(field.field) && (
            <Badge tone="warning" className="ml-1">
              not the user&apos;s own
            </Badge>
          )}
        </div>
      ))}
      <Reach visibility={preview.visibility} />
    </div>
  );
}

/** " · Organisation 05fa…" after an "acting as" line; nothing for gyms without context fields. */
export function ContextValues({ context }: { context: Record<string, unknown> | null | undefined }) {
  const entries = Object.entries(context ?? {}).filter(([, value]) => value !== null && value !== undefined && value !== "");
  if (!entries.length) return null;
  return (
    <span data-testid="context-values">
      {entries.map(([field, value]) => (
        <span key={field}>
          {" · "}
          {fieldLabel(field).toLowerCase()} <span className="font-mono text-foreground">{String(value)}</span>
        </span>
      ))}
    </span>
  );
}

function sameChoice(a: ContextChoice | null, b: ContextChoice | null): boolean {
  return JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
}

function clean(choice: ContextChoice | null): ContextChoice | null {
  if (!choice?.user_ref) return null;
  const context = Object.fromEntries(Object.entries(choice.context ?? {}).filter(([, value]) => value !== undefined && value !== ""));
  return { user_ref: choice.user_ref, role: choice.role || null, ...(Object.keys(context).length ? { context } : {}) };
}

function usePreview(gymId: string | undefined, seedId: string | null | undefined, choice: ContextChoice | null, enabled: boolean) {
  return useQuery({
    queryKey: ["gym-context-preview", gymId, seedId ?? null, choice],
    queryFn: () => api(`/gyms/${gymId}/context/preview`, { body: { seed_id: seedId ?? null, principal: clean(choice) } }),
    enabled: !!gymId && enabled,
    placeholderData: keepPreviousData,
    staleTime: 0,
  });
}

/** The dialog in which a user and context values are chosen. */
function ChooseDialog({
  gymId,
  seedId,
  info,
  value,
  open,
  onOpenChange,
  onApply,
}: {
  gymId: string;
  seedId: string | null | undefined;
  info: any;
  value: ContextChoice | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onApply: (value: ContextChoice | null) => void;
}) {
  const [draft, setDraft] = React.useState<ContextChoice | null>(value);
  const [search, setSearch] = React.useState("");
  const [filter, setFilter] = React.useState<{ field: string; value: string } | null>(null);
  const [page, setPage] = React.useState(0);
  const users = useQuery({
    queryKey: ["gym-context-users", gymId, seedId ?? null, search, filter, page],
    queryFn: () =>
      api(`/gyms/${gymId}/context/users`, {
        params: { seed_id: seedId ?? undefined, q: search || undefined, field: filter?.field, value: filter?.value, limit: PAGE, offset: page * PAGE },
      }),
    enabled: open,
    placeholderData: keepPreviousData,
  });
  const preview = usePreview(gymId, seedId, draft, open);
  const roles = Object.keys(info?.roles ?? {});
  const total = users.data?.total ?? 0;
  const chosenRef = draft?.user_ref ?? info?.default?.user_ref;

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      size="lg"
      title="Who the agent acts as"
      description="Every tool call is made as one user of this database. Choose the user and, if needed, the context values the tools see."
      footer={
        <>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            variant="primary"
            disabled={preview.data?.ok === false}
            onClick={() => {
              onApply(clean(draft));
              onOpenChange(false);
            }}
          >
            Use this context
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Field label="Search users" hint="Part of a name, e-mail address or id">
            <Input
              value={search}
              placeholder="Search…"
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(0);
              }}
            />
          </Field>
          {(info?.fields ?? []).slice(0, 1).map((field: any) => (
            <Field key={field.field} label={`${fieldLabel(field.field)} of the user`} hint={`${field.value_count} in this database`}>
              <Select
                aria-label={`${fieldLabel(field.field)} of the user`}
                value={filter?.field === field.field ? filter!.value : ""}
                onChange={(event) => {
                  setFilter(event.target.value === "" ? null : { field: field.field, value: event.target.value });
                  setPage(0);
                }}
              >
                <option value="">All</option>
                {field.values.map((item: any) => (
                  <option key={String(item.value)} value={String(item.value)}>
                    {item.label ?? String(item.value)} — {num(item.users)} users{item.records != null ? `, ${num(item.records)} records` : ""}
                  </option>
                ))}
              </Select>
            </Field>
          ))}
        </div>

        <div className="overflow-hidden rounded-md border border-border">
          <table className="w-full text-left text-xs" data-testid="context-users">
            <thead className="bg-surface-2 text-subtle">
              <tr>
                <th className="px-2 py-1.5 font-medium">User</th>
                <th className="px-2 py-1.5 font-medium">Role</th>
                {(info?.fields ?? []).map((field: any) => (
                  <th key={field.field} className="px-2 py-1.5 font-medium">
                    {fieldLabel(field.field)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(users.data?.items ?? []).map((user: any) => {
                const chosen = user.user_ref === chosenRef;
                return (
                  <tr
                    key={user.user_ref}
                    role="button"
                    tabIndex={0}
                    aria-pressed={chosen}
                    onClick={() => setDraft({ user_ref: user.user_ref, role: null, context: draft?.context ?? null })}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        setDraft({ user_ref: user.user_ref, role: null, context: draft?.context ?? null });
                      }
                    }}
                    className={cn("cursor-pointer border-t border-border hover:bg-surface-2", chosen && "bg-accent/10")}
                  >
                    <td className="px-2 py-1.5">
                      <div className="font-medium text-foreground">{user.name ?? user.id}</div>
                      <div className="font-mono text-[11px] text-subtle">{user.email ?? user.user_ref}</div>
                    </td>
                    <td className="px-2 py-1.5 text-muted">{user.role ?? "—"}</td>
                    {(info?.fields ?? []).map((field: any) => (
                      <td key={field.field} className="px-2 py-1.5 text-muted">
                        {valueLabel(field, user.context?.[field.field])}
                      </td>
                    ))}
                  </tr>
                );
              })}
              {users.data && total === 0 && (
                <tr>
                  <td colSpan={2 + (info?.fields ?? []).length} className="px-2 py-4 text-center text-subtle">
                    No user matches.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-between text-xs text-subtle">
          <span>
            {total === 0 ? "0" : `${page * PAGE + 1}–${Math.min(total, (page + 1) * PAGE)}`} of {num(total)} users
          </span>
          <span className="flex gap-1">
            <Button size="sm" variant="ghost" disabled={page === 0} onClick={() => setPage(page - 1)}>
              Previous
            </Button>
            <Button size="sm" variant="ghost" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>
              Next
            </Button>
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {roles.length > 0 && (
            <Field label="Role" hint="Decides which tools the user may use">
              <Select aria-label="Role" value={draft?.role ?? ""} disabled={!draft} onChange={(event) => draft && setDraft({ ...draft, role: event.target.value || null })}>
                <option value="">The user&apos;s own role</option>
                {roles.map((role) => (
                  <option key={role}>{role}</option>
                ))}
              </Select>
            </Field>
          )}
          {(info?.fields ?? []).map((field: any) => (
            <Field key={field.field} label={`${fieldLabel(field.field)} the tools see`} hint={`Replaces the user's own ${field.field}`}>
              <Select
                aria-label={`${fieldLabel(field.field)} the tools see`}
                value={draft?.context?.[field.field] != null ? String(draft.context[field.field]) : ""}
                onChange={(event) => {
                  const base: ContextChoice = draft ?? { user_ref: chosenRef, role: null };
                  const context = { ...(base.context ?? {}) };
                  if (event.target.value === "") delete context[field.field];
                  else context[field.field] = event.target.value;
                  setDraft({ ...base, context });
                }}
              >
                <option value="">The user&apos;s own</option>
                {field.values.map((item: any) => (
                  <option key={String(item.value)} value={String(item.value)}>
                    {item.label ?? String(item.value)}
                    {item.records != null ? ` — ${num(item.records)} records` : ""}
                  </option>
                ))}
              </Select>
            </Field>
          ))}
        </div>

        <div className="rounded-md border border-border bg-surface-2 p-2.5">
          {preview.data?.ok === false ? (
            <p className="text-xs text-danger">{preview.data.error}</p>
          ) : (
            <ContextSummary info={info} preview={preview.data} />
          )}
          {draft && (
            <button type="button" className="mt-1.5 text-xs text-accent hover:underline" onClick={() => setDraft(null)}>
              Back to the default of this database
            </button>
          )}
        </div>
      </div>
    </Dialog>
  );
}

/**
 * Shows who the agent acts as and lets it be changed. `value` is `null` for the default of the
 * database. `seedId` is the seed database the episode starts from (`null` = the gym's default one);
 * `seedBased` is false for starting states that are not a seed database (a snapshot, an upload).
 */
export function ContextPicker({
  gymId,
  seedId,
  seedBased = true,
  value,
  onChange,
  label = "Context: who the agent acts as",
  defaultLabel = "default of this database",
  className,
}: {
  gymId: string | undefined;
  seedId?: string | null;
  seedBased?: boolean;
  value: ContextChoice | null | undefined;
  onChange: (value: ContextChoice | null) => void;
  label?: string;
  defaultLabel?: string;
  className?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const info = useQuery({
    queryKey: ["gym-context", gymId, seedId ?? null],
    queryFn: () => api(`/gyms/${gymId}/context`, { params: { seed_id: seedId ?? undefined } }),
    enabled: !!gymId && seedBased,
    retry: false,
  });
  const choice = value ?? null;
  const preview = usePreview(gymId, seedId, choice, seedBased && !!info.data);

  // Not a seed database, or this account may not look into the gym's databases: plain fields.
  if (!seedBased || info.isError) {
    return (
      <div className={cn("col-span-full grid grid-cols-1 gap-3 sm:grid-cols-2", className)}>
        <Field label="Acting user (table:id)" hint={seedBased ? "Empty = the default of the database" : "Empty = the default. Users cannot be listed for this kind of starting state."}>
          <Input className="font-mono" value={choice?.user_ref ?? ""} placeholder="users:user_id" onChange={(event) => onChange(event.target.value ? { ...(choice ?? {}), user_ref: event.target.value } : null)} />
        </Field>
        <Field label="Role" hint="Empty = the user's own role">
          <Input value={choice?.role ?? ""} disabled={!choice} onChange={(event) => choice && onChange({ ...choice, role: event.target.value || null })} />
        </Field>
      </div>
    );
  }

  return (
    <div className={cn("col-span-full", className)} data-testid="context-picker">
      <div className="mb-1 flex items-center gap-2">
        <span className="text-xs font-medium text-foreground">{label}</span>
        <Badge tone={choice ? "info" : undefined}>{choice ? "chosen here" : defaultLabel}</Badge>
      </div>
      <div className="flex flex-wrap items-start justify-between gap-3 rounded-md border border-border p-2.5">
        <div className="min-w-0 flex-1">
          {info.isLoading || !preview.data ? (
            <p className="text-xs text-subtle">Loading…</p>
          ) : preview.data.ok === false ? (
            <p className="text-xs text-danger">{preview.data.error}</p>
          ) : (
            <ContextSummary info={info.data} preview={preview.data} />
          )}
          {preview.isError && <p className="text-xs text-danger">{errorMessage(preview.error)}</p>}
        </div>
        <div className="flex shrink-0 gap-1.5">
          {choice && (
            <Button size="sm" variant="ghost" onClick={() => onChange(null)}>
              Use the default
            </Button>
          )}
          <Button size="sm" variant="secondary" disabled={!info.data} onClick={() => setOpen(true)}>
            Change…
          </Button>
        </div>
      </div>
      {info.data && gymId && open && (
        <ChooseDialog
          gymId={gymId}
          seedId={seedId}
          info={info.data}
          value={choice}
          open={open}
          onOpenChange={setOpen}
          onApply={(next) => {
            if (!sameChoice(next, choice)) onChange(next);
          }}
        />
      )}
    </div>
  );
}
