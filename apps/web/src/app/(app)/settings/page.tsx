"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Plus, Trash2, UserPlus } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { CopyButton, Empty, ErrorState, InlineError, JsonPanel, KeyValue, Loading, Notice, PageHeader, QueryState } from "@/components/common";
import { ConfirmDialog, Dialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Field, Input, Mono, Select, Switch } from "@/components/ui/primitives";
import { Pagination, Table, Td, Th, Tr } from "@/components/ui/table";
import { api, errorMessage, fieldErrors } from "@/lib/api";
import { useCan, useMe } from "@/lib/hooks";
import { bytes, dateTime, num, relativeTime, titleCase } from "@/lib/utils";

// --------------------------------------------------------------------------------------------- account
function AccountTab() {
  const me = useMe();
  const queryClient = useQueryClient();
  const [passwords, setPasswords] = React.useState({ current_password: "", new_password: "", confirm: "" });
  const [keyName, setKeyName] = React.useState("");
  const [expires, setExpires] = React.useState("90");
  const [created, setCreated] = React.useState<any>(null);
  const [revoke, setRevoke] = React.useState<any>(null);
  const keys = useQuery({ queryKey: ["api-keys"], queryFn: () => api("/auth/api-keys") });

  const change = useMutation({
    mutationFn: () => api("/auth/password", { body: { current_password: passwords.current_password, new_password: passwords.new_password } }),
    onSuccess: () => {
      toast.success("Password changed");
      setPasswords({ current_password: "", new_password: "", confirm: "" });
    },
  });
  const createKey = useMutation({
    mutationFn: () => api("/auth/api-keys", { body: { name: keyName, expires_in_days: expires ? Number(expires) : null } }),
    onSuccess: (result) => {
      setCreated(result);
      setKeyName("");
      queryClient.invalidateQueries({ queryKey: ["api-keys"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const revokeKey = useMutation({
    mutationFn: (id: string) => api(`/auth/api-keys/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setRevoke(null);
      toast.success("API key revoked");
      queryClient.invalidateQueries({ queryKey: ["api-keys"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const mismatch = passwords.confirm !== "" && passwords.confirm !== passwords.new_password;
  const user = me.data?.user;

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader title="Your account" />
        <CardBody>
          <KeyValue
            items={[
              ["Name", user?.name || "—"],
              ["Email", user?.email],
              ["Role", <Badge key="r" tone="info">{user?.role}</Badge>],
              ["Signed in with", me.data?.auth_method === "api_key" ? "API key" : "session cookie"],
            ]}
          />
          <p className="mt-3 text-xs text-muted">Viewers can read everything. Researchers can also create tasks, run models, work with databases and register gyms. Administrators also manage users, settings and gym activation.</p>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Change password" />
        <CardBody>
          <form
            className="flex flex-col gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              if (!mismatch) change.mutate();
            }}
          >
            <Field label="Current password" error={fieldErrors(change.error).current_password}>
              <Input type="password" autoComplete="current-password" required value={passwords.current_password} onChange={(event) => setPasswords({ ...passwords, current_password: event.target.value })} />
            </Field>
            <Field label="New password" hint="At least 12 characters." error={fieldErrors(change.error).password ?? fieldErrors(change.error).new_password}>
              <Input type="password" autoComplete="new-password" required value={passwords.new_password} onChange={(event) => setPasswords({ ...passwords, new_password: event.target.value })} />
            </Field>
            <Field label="Repeat the new password" error={mismatch ? "The two entries differ." : undefined}>
              <Input type="password" autoComplete="new-password" required value={passwords.confirm} onChange={(event) => setPasswords({ ...passwords, confirm: event.target.value })} />
            </Field>
            {change.error && !Object.keys(fieldErrors(change.error)).length && <InlineError error={change.error} />}
            <Button type="submit" variant="primary" className="self-start" loading={change.isPending} disabled={mismatch}>
              Change password
            </Button>
          </form>
        </CardBody>
      </Card>

      <Card className="lg:col-span-2">
        <CardHeader title="API keys" description="For scripts and external RL trainers. A key has the permissions of your account. Send it as `Authorization: Bearer <key>` or `X-API-Key`." />
        <div className="flex flex-wrap items-end gap-2 border-b border-border p-3">
          <Field label="Name" className="min-w-56 flex-1">
            <Input value={keyName} onChange={(event) => setKeyName(event.target.value)} placeholder="training cluster" />
          </Field>
          <Field label="Expires" className="w-40">
            <Select value={expires} onChange={(event) => setExpires(event.target.value)}>
              <option value="30">in 30 days</option>
              <option value="90">in 90 days</option>
              <option value="365">in 1 year</option>
              <option value="">never</option>
            </Select>
          </Field>
          <Button variant="primary" disabled={!keyName.trim()} loading={createKey.isPending} onClick={() => createKey.mutate()}>
            <KeyRound /> Create key
          </Button>
        </div>
        <QueryState query={keys}>
          {(data) =>
            data.items.length === 0 ? (
              <Empty className="py-6" title="No API keys" />
            ) : (
              <Table>
                <thead>
                  <tr>
                    <Th>Name</Th>
                    <Th>Key</Th>
                    <Th>Created</Th>
                    <Th>Last used</Th>
                    <Th>Expires</Th>
                    <Th />
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((key: any) => (
                    <Tr key={key.id}>
                      <Td className="font-medium">{key.name}</Td>
                      <Td>
                        <Mono>{key.prefix}_…</Mono> {key.revoked_at && <Badge tone="neutral">revoked</Badge>}
                      </Td>
                      <Td className="text-muted">{dateTime(key.created_at)}</Td>
                      <Td className="text-muted">{key.last_used_at ? relativeTime(key.last_used_at) : "never"}</Td>
                      <Td className="text-muted">{key.expires_at ? dateTime(key.expires_at) : "never"}</Td>
                      <Td className="text-right">
                        {!key.revoked_at && (
                          <Button size="sm" variant="danger" onClick={() => setRevoke(key)}>
                            Revoke
                          </Button>
                        )}
                      </Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
            )
          }
        </QueryState>
      </Card>

      <Dialog open={!!created} onOpenChange={(open) => !open && setCreated(null)} title="Copy your new API key" description="This is the only time the key is shown. Store it somewhere safe; it cannot be recovered." size="md" footer={<Button variant="primary" onClick={() => setCreated(null)}>I have copied it</Button>}>
        {created && (
          <div className="flex items-center gap-2 rounded-md border border-border bg-surface px-3 py-2">
            <Mono className="min-w-0 flex-1 break-all">{created.secret}</Mono>
            <CopyButton value={created.secret} label="Copy API key" />
          </div>
        )}
      </Dialog>
      <ConfirmDialog open={!!revoke} onOpenChange={(open) => !open && setRevoke(null)} title={`Revoke ${revoke?.name}?`} description="Anything using this key stops working immediately. This cannot be undone." confirmLabel="Revoke key" danger loading={revokeKey.isPending} onConfirm={() => revoke && revokeKey.mutate(revoke.id)} />
    </div>
  );
}

// ----------------------------------------------------------------------------------------------- users
function UsersTab() {
  const me = useMe();
  const queryClient = useQueryClient();
  const users = useQuery({ queryKey: ["users"], queryFn: () => api("/users") });
  const [open, setOpen] = React.useState(false);
  const [draft, setDraft] = React.useState({ email: "", name: "", role: "researcher", password: "" });
  const [reset, setReset] = React.useState<any>(null);
  const [newPassword, setNewPassword] = React.useState("");

  const create = useMutation({
    mutationFn: () => api("/users", { body: draft }),
    onSuccess: () => {
      toast.success("User created");
      setOpen(false);
      setDraft({ email: "", name: "", role: "researcher", password: "" });
      queryClient.invalidateQueries({ queryKey: ["users"] });
    },
  });
  const update = useMutation({
    mutationFn: ({ id, changes }: { id: string; changes: Record<string, unknown> }) => api(`/users/${id}`, { method: "PATCH", body: changes }),
    onSuccess: () => {
      toast.success("User updated");
      setReset(null);
      setNewPassword("");
      queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const errors = fieldErrors(create.error);

  return (
    <Card>
      <CardHeader
        title="Users and roles"
        description="Role changes and deactivation take effect on the user's next request."
        actions={
          <Button size="sm" variant="primary" onClick={() => setOpen(true)}>
            <UserPlus /> Add user
          </Button>
        }
      />
      <QueryState query={users}>
        {(data) => (
          <Table>
            <thead>
              <tr>
                <Th>User</Th>
                <Th>Role</Th>
                <Th>Status</Th>
                <Th>Last sign-in</Th>
                <Th>Created</Th>
                <Th />
              </tr>
            </thead>
            <tbody>
              {data.items.map((user: any) => {
                const self = user.id === me.data?.user.id;
                return (
                  <Tr key={user.id}>
                    <Td>
                      <span className="font-medium">{user.name || user.email}</span> {self && <Badge tone="info">you</Badge>}
                      <p className="text-xs text-muted">{user.email}</p>
                    </Td>
                    <Td>
                      <Select aria-label={`Role of ${user.email}`} className="h-7 w-32 text-xs" value={user.role} onChange={(event) => update.mutate({ id: user.id, changes: { role: event.target.value } })}>
                        {data.roles.map((role: string) => (
                          <option key={role}>{role}</option>
                        ))}
                      </Select>
                    </Td>
                    <Td>
                      <Switch id={`active-${user.id}`} label={user.is_active ? "active" : "deactivated"} checked={user.is_active} onCheckedChange={(is_active) => update.mutate({ id: user.id, changes: { is_active } })} />
                    </Td>
                    <Td className="text-muted">{user.last_login_at ? relativeTime(user.last_login_at) : "never"}</Td>
                    <Td className="text-muted">{dateTime(user.created_at)}</Td>
                    <Td className="text-right">
                      <Button size="sm" variant="ghost" onClick={() => setReset(user)}>
                        Set password
                      </Button>
                    </Td>
                  </Tr>
                );
              })}
            </tbody>
          </Table>
        )}
      </QueryState>

      <Dialog
        open={open}
        onOpenChange={setOpen}
        title="Add a user"
        size="sm"
        footer={
          <>
            <Button onClick={() => setOpen(false)}>Cancel</Button>
            <Button variant="primary" loading={create.isPending} onClick={() => create.mutate()}>
              <Plus /> Create user
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-3">
          <Field label="Email" required error={errors.email}>
            <Input type="email" autoComplete="off" value={draft.email} onChange={(event) => setDraft({ ...draft, email: event.target.value })} />
          </Field>
          <Field label="Name">
            <Input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} />
          </Field>
          <Field label="Role" error={errors.role}>
            <Select value={draft.role} onChange={(event) => setDraft({ ...draft, role: event.target.value })}>
              <option value="viewer">viewer — read only</option>
              <option value="researcher">researcher — create and run</option>
              <option value="admin">admin — manage the platform</option>
              <option value="annotator">annotator — write training data only</option>
              <option value="reviewer">reviewer — review training data, read the rest</option>
            </Select>
          </Field>
          <Field label="Initial password" required hint="At least 12 characters. Ask the user to change it after signing in." error={errors.password}>
            <Input type="password" autoComplete="new-password" value={draft.password} onChange={(event) => setDraft({ ...draft, password: event.target.value })} />
          </Field>
          {create.error && !Object.keys(errors).length && <InlineError error={create.error} />}
        </div>
      </Dialog>
      <Dialog
        open={!!reset}
        onOpenChange={(value) => !value && setReset(null)}
        title={`Set a new password for ${reset?.email}`}
        size="sm"
        footer={
          <>
            <Button onClick={() => setReset(null)}>Cancel</Button>
            <Button variant="primary" disabled={newPassword.length < 12} loading={update.isPending} onClick={() => update.mutate({ id: reset.id, changes: { password: newPassword } })}>
              Set password
            </Button>
          </>
        }
      >
        <Field label="New password" hint="At least 12 characters.">
          <Input type="password" autoComplete="new-password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} />
        </Field>
      </Dialog>
    </Card>
  );
}

// -------------------------------------------------------------------------------------------- platform
function PlatformTab({ admin }: { admin: boolean }) {
  const queryClient = useQueryClient();
  const settings = useQuery({ queryKey: ["settings"], queryFn: () => api("/settings") });
  const status = useQuery({ queryKey: ["system-status"], queryFn: () => api("/system/status") });
  const storage = useQuery({ queryKey: ["storage"], queryFn: () => api("/system/storage") });
  const [draft, setDraft] = React.useState<Record<string, any>>({});
  const [preview, setPreview] = React.useState<any>(null);
  const [confirm, setConfirm] = React.useState(false);

  const save = useMutation({
    mutationFn: () => api("/settings", { method: "PATCH", body: draft }),
    onSuccess: () => {
      toast.success("Settings saved");
      setDraft({});
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["storage"] });
    },
  });
  const cleanup = useMutation({
    mutationFn: (dryRun: boolean) => api("/system/cleanup", { body: { dry_run: dryRun } }),
    onSuccess: (result, dryRun) => {
      if (dryRun) setPreview(result);
      else {
        setConfirm(false);
        setPreview(null);
        toast.success(`Clean-up finished: ${bytes(result.bytes_freed)} freed`);
        queryClient.invalidateQueries({ queryKey: ["storage"] });
      }
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader title="Runtime settings" description={admin ? "Changes apply immediately and are recorded in the audit log." : "Only administrators can change these."} />
        <QueryState query={settings}>
          {(data) => (
            <CardBody className="flex flex-col gap-3">
              {data.schema.map((item: any) => {
                const value = draft[item.key] ?? data.values[item.key];
                return (
                  <Field key={item.key} label={titleCase(item.key)} hint={item.description}>
                    {item.type === "bool" ? (
                      <Switch id={item.key} checked={!!value} disabled={!admin} onCheckedChange={(next) => setDraft({ ...draft, [item.key]: next })} label={value ? "on" : "off"} />
                    ) : (
                      <Input type="number" className="w-40" min={item.min} max={item.max} disabled={!admin} value={value} onChange={(event) => setDraft({ ...draft, [item.key]: Number(event.target.value) })} />
                    )}
                  </Field>
                );
              })}
              <InlineError error={save.error} />
              {admin && (
                <Button variant="primary" className="self-start" disabled={Object.keys(draft).length === 0} loading={save.isPending} onClick={() => save.mutate()}>
                  Save settings
                </Button>
              )}
            </CardBody>
          )}
        </QueryState>
      </Card>

      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader title="System status" />
          <QueryState query={status}>
            {(data) => (
              <CardBody>
                <KeyValue
                  items={[
                    ["Environment", data.environment],
                    ["Metadata database", `${data.database.engine}${data.database.development_fallback ? " (development fallback)" : ""} — ${data.database.ok ? "reachable" : "unreachable"}`],
                    ["Redis", data.redis.used ? (data.redis.ok ? "reachable" : "unreachable") : "not used"],
                    ["Job queue", `${data.queue.backend} · ${data.queue.workers_alive ? "worker online" : "no worker online"}`],
                    ["Runs per worker", data.queue.worker_concurrency],
                    ["Sandbox", data.sandbox.available ? `available (${data.sandbox.mode ?? "configured"})` : data.sandbox.detail || "not configured"],
                    ["Gyms loaded", data.gyms.loaded],
                    ["SQL console limits", `${num(data.limits.sql_console_row_limit)} rows · ${data.limits.sql_console_timeout_seconds}s`],
                  ]}
                />
                {Object.keys(data.gyms.load_errors ?? {}).length > 0 && (
                  <div className="mt-3">
                    <JsonPanel label="Gyms that could not be loaded" value={data.gyms.load_errors} defaultOpen tone="danger" />
                  </div>
                )}
              </CardBody>
            )}
          </QueryState>
        </Card>

        <Card>
          <CardHeader
            title="Storage and retention"
            description="Per-run databases are deleted after the retention period; run records, trajectories and final-state snapshots are kept."
            actions={
              admin && (
                <Button size="sm" loading={cleanup.isPending && cleanup.variables === true} onClick={() => cleanup.mutate(true)}>
                  <Trash2 /> Clean up now…
                </Button>
              )
            }
          />
          <QueryState query={storage}>
            {(data) => (
              <CardBody>
                <KeyValue
                  items={[
                    ...Object.entries(data.bytes).map(([key, value]) => [titleCase(key), bytes(value as number)] as [string, React.ReactNode]),
                    ["Total", <span key="t" className="font-semibold">{bytes(data.total_bytes)}</span>],
                    ["Retention", `${data.retention_days} days`],
                  ]}
                />
              </CardBody>
            )}
          </QueryState>
        </Card>
      </div>

      <Dialog
        open={!!preview}
        onOpenChange={(open) => !open && setPreview(null)}
        title="Retention clean-up"
        description={`What would be removed now with a retention of ${preview?.retention_days} days.`}
        size="sm"
        footer={
          <>
            <Button onClick={() => setPreview(null)}>Close</Button>
            <Button variant="danger" disabled={!preview || preview.run_databases + preview.idle_instances + preview.orphan_directories + preview.stale_uploads === 0} onClick={() => setConfirm(true)}>
              Delete these now
            </Button>
          </>
        }
      >
        {preview && (
          <KeyValue
            columns={1}
            items={[
              ["Databases of finished runs past retention", num(preview.run_databases)],
              [`Tool Explorer / API instances idle for more than ${preview.explorer_instance_ttl_hours} hours`, num(preview.idle_instances)],
              ["Left-over directories", num(preview.orphan_directories)],
              ["Abandoned uploads", num(preview.stale_uploads)],
              ["Space that would be freed", bytes(preview.bytes_freed)],
            ]}
          />
        )}
      </Dialog>
      <ConfirmDialog open={confirm} onOpenChange={setConfirm} title="Delete expired data now?" description="The working databases of the listed runs and idle instances are deleted permanently. Run records, trajectories, evaluations and final-state snapshots are kept." confirmLabel="Delete" danger loading={cleanup.isPending && cleanup.variables === false} onConfirm={() => cleanup.mutate(false)} />
    </div>
  );
}

// ---------------------------------------------------------------------------------------------- audit
function AuditTab() {
  const [action, setAction] = React.useState("");
  const [actor, setActor] = React.useState("");
  const [page, setPage] = React.useState(1);
  const query = useQuery({ queryKey: ["audit", action, actor, page], queryFn: () => api("/audit", { params: { action, actor, page, page_size: 50 } }) });
  return (
    <Card>
      <CardHeader title="Audit log" description="Sign-ins, changes to users, models, gyms, tasks and settings, uploads and clean-ups. Secrets are never recorded." />
      <div className="flex flex-wrap items-center gap-2 border-b border-border p-2.5">
        <Select aria-label="Action" className="w-48" value={action} onChange={(event) => { setAction(event.target.value); setPage(1); }}>
          <option value="">All actions</option>
          {["auth.", "user.", "api_key.", "model.", "task.", "gym.", "database.", "snapshot.", "batch.", "run.", "settings.", "system."].map((prefix) => (
            <option key={prefix} value={prefix}>
              {prefix}*
            </option>
          ))}
        </Select>
        <Input aria-label="Actor" className="w-64" placeholder="Filter by user email…" value={actor} onChange={(event) => { setActor(event.target.value); setPage(1); }} />
      </div>
      {query.error ? (
        <ErrorState error={query.error} onRetry={() => query.refetch()} />
      ) : !query.data ? (
        <Loading />
      ) : query.data.items.length === 0 ? (
        <Empty title="No audit entries match" />
      ) : (
        <>
          <Table>
            <thead>
              <tr>
                <Th>When</Th>
                <Th>Who</Th>
                <Th>Action</Th>
                <Th>Target</Th>
                <Th>Details</Th>
                <Th>IP</Th>
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((entry: any) => (
                <Tr key={entry.id}>
                  <Td className="whitespace-nowrap text-muted">{dateTime(entry.at)}</Td>
                  <Td>{entry.actor_email ?? <span className="text-subtle">system</span>}</Td>
                  <Td>
                    <Mono>{entry.action}</Mono>
                  </Td>
                  <Td className="text-muted">
                    {entry.target_type}
                    {entry.target_id && <Mono className="ml-1">{String(entry.target_id).slice(0, 28)}</Mono>}
                  </Td>
                  <Td className="max-w-96 truncate font-mono text-[11.5px] text-muted" title={JSON.stringify(entry.detail)}>
                    {entry.detail && Object.keys(entry.detail).length ? JSON.stringify(entry.detail) : ""}
                  </Td>
                  <Td className="font-mono text-[11.5px] text-subtle">{entry.ip ?? ""}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
          <Pagination page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPage={setPage} />
        </>
      )}
    </Card>
  );
}

export default function SettingsPage() {
  const can = useCan();
  return (
    <>
      <PageHeader title="Settings" description="Your account and API keys; for administrators also users, retention, the audit log and system status." />
      <Tabs defaultValue="account">
        <TabsList>
          <TabsTrigger value="account">Account &amp; API keys</TabsTrigger>
          {can.read && <TabsTrigger value="platform">Platform &amp; retention</TabsTrigger>}
          {can.admin && <TabsTrigger value="users">Users &amp; roles</TabsTrigger>}
          {can.admin && <TabsTrigger value="audit">Audit log</TabsTrigger>}
        </TabsList>
        <TabsContent value="account">
          <AccountTab />
        </TabsContent>
        {can.read && (
          <TabsContent value="platform">
            {!can.admin && <Notice className="mb-3">You can see the platform configuration; changing it requires the administrator role.</Notice>}
            <PlatformTab admin={can.admin} />
          </TabsContent>
        )}
        {can.admin && (
          <TabsContent value="users">
            <UsersTab />
          </TabsContent>
        )}
        {can.admin && (
          <TabsContent value="audit">
            <AuditTab />
          </TabsContent>
        )}
      </Tabs>
    </>
  );
}
