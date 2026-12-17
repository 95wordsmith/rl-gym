"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Download, MoreHorizontal, Pencil, RotateCcw, Trash2 } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { Composer, Conversation } from "@/components/chat-conversation";
import { ChatSettingsForm } from "@/components/chat-settings";
import { CodeBlock, Empty, ErrorState, InlineError, JsonPanel, Loading, Notice, PageHeader, QueryState } from "@/components/common";
import { DbBrowser, DiffView, type DbSource } from "@/components/db-browser";
import { Timeline } from "@/components/run-parts";
import { SchemaTable } from "@/components/tool-schema";
import { ConfirmDialog, Dialog, Dropdown, DropdownContent, DropdownItem, DropdownSeparator, DropdownTrigger, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Checkbox, Input, Select } from "@/components/ui/primitives";
import { ApiError, api, apiUrl, errorMessage } from "@/lib/api";
import type { ChatDetail, ChatSettings } from "@/lib/chat";
import { useCan, useChatStream } from "@/lib/hooks";
import { num } from "@/lib/utils";

interface ResetChoice {
  database: boolean;
  conversation: boolean;
  settings: boolean;
}

const START_OVER: ResetChoice = { database: true, conversation: true, settings: false };

// ------------------------------------------------------------------------------------------------- resetting
function ResetDialog({ session, choice, onChoice, onDone }: { session: ChatDetail; choice: ResetChoice | null; onChoice: (choice: ResetChoice | null) => void; onDone: (session: ChatDetail) => void }) {
  const reset = useMutation({
    mutationFn: () => api<ChatDetail>(`/chat/sessions/${session.id}/reset`, { body: choice }),
    onSuccess: (data) => {
      onDone(data);
      onChoice(null);
    },
  });
  const close = () => {
    reset.reset();
    onChoice(null);
  };
  const set = (patch: Partial<ResetChoice>) => choice && onChoice({ ...choice, ...patch });
  return (
    <Dialog
      open={choice !== null}
      onOpenChange={(open) => !open && close()}
      title="Reset this session"
      description="Choose what goes back to the beginning. The session itself stays."
      footer={
        <>
          <Button onClick={close}>Cancel</Button>
          <Button variant="danger" loading={reset.isPending} disabled={!choice || !Object.values(choice).some(Boolean)} onClick={() => reset.mutate()}>
            Reset
          </Button>
        </>
      }
    >
      {choice && (
        <div className="flex flex-col gap-3 text-[13px]">
          {(
            [
              ["database", "Database", "Every change the tools made is undone: the session gets a fresh copy of its starting database."],
              ["conversation", "Conversation", "All messages, the trajectory and the counters are deleted."],
              ["settings", "Settings", "Model, system message, tools, limits and the rest go back to what the session was created with."],
            ] as const
          ).map(([key, label, text]) => (
            <div key={key}>
              <Checkbox checked={choice[key]} onChange={(on) => set({ [key]: on })} label={<span className="font-medium">{label}</span>} />
              <p className="pl-[22px] text-xs text-muted">{text}</p>
            </div>
          ))}
          {choice.database && !choice.conversation && session.turns > 0 && <Notice>The model is not told: in its memory the changes it made are still there.</Notice>}
          {reset.error && <InlineError error={reset.error} />}
        </div>
      )}
    </Dialog>
  );
}

// -------------------------------------------------------------------------------------------------- settings
function SettingsTab({ session, onSaved }: { session: ChatDetail; onSaved: (session: ChatDetail) => void }) {
  const [draft, setDraft] = React.useState<ChatSettings | null>(null);
  const [startsOver, setStartsOver] = React.useState<string | null>(null);
  const save = useMutation({
    mutationFn: (start_over: boolean) => api<ChatDetail>(`/chat/sessions/${session.id}`, { method: "PATCH", body: { settings: draft, start_over } }),
    onSuccess: (data, start_over) => {
      setDraft(null);
      setStartsOver(null);
      onSaved(data);
      toast.success(start_over ? "Saved. The session starts over in its new environment." : "Saved. The next message uses these settings.");
    },
    onError: (error) => {
      if (error instanceof ApiError && error.details?.code === "STARTS_OVER") setStartsOver(error.message);
      else toast.error(errorMessage(error));
    },
  });
  const locked = !session.can_change || session.status !== "idle";
  return (
    <fieldset disabled={locked} className="flex min-w-0 flex-col gap-4">
      {locked && <Notice>{session.can_change ? "Settings can be changed when the answer is finished." : "Only the owner of this session can change its settings."}</Notice>}
      {!locked && session.turns > 0 && (
        <p className="text-xs text-muted">Model, system message, tools, limits and sampling can change in the middle of a conversation. Another gym, starting database, seed, clock or acting user means another environment: the session then starts over.</p>
      )}
      <ChatSettingsForm value={draft ?? session.settings} onChange={setDraft} />
      <div className="sticky bottom-0 flex items-center gap-2 border-t border-border bg-background py-3">
        <Button variant="primary" disabled={!draft || locked} loading={save.isPending} onClick={() => save.mutate(false)}>
          Save settings
        </Button>
        <Button variant="ghost" disabled={!draft} onClick={() => setDraft(null)}>
          Discard changes
        </Button>
      </div>
      <ConfirmDialog
        open={startsOver !== null}
        onOpenChange={(open) => !open && setStartsOver(null)}
        title="Start the session over?"
        description={startsOver}
        confirmLabel="Save and start over"
        danger
        loading={save.isPending}
        onConfirm={() => save.mutate(true)}
      />
    </fieldset>
  );
}

// ------------------------------------------------------------------------------------- what the model sees
function ModelView({ session }: { session: ChatDetail }) {
  const query = useQuery({
    queryKey: ["chat-context", session.id, session.generation, session.last_seq, session.instance_id, JSON.stringify(session.settings)],
    queryFn: () => api(`/chat/sessions/${session.id}/context`),
    placeholderData: keepPreviousData,
    retry: false,
  });
  return (
    <QueryState query={query}>
      {(data: any) => (
        <div className="flex flex-col gap-4">
          <p className="text-xs text-muted">Exactly what the next message would be sent with. A model has no other memory: it reads all of this again in every step.</p>
          <Card>
            <CardHeader title="Instructions" description="Your system message, followed by the gym's own rules." />
            <CardBody>
              <CodeBlock maxHeight={420}>{data.system_message}</CodeBlock>
            </CardBody>
          </Card>
          <Card>
            <CardHeader title={`Tools (${data.tools.length})`} description="Names, descriptions and parameters, as the model receives them." />
            <ul className="scroll-thin max-h-[420px] divide-y divide-border overflow-y-auto">
              {data.tools.map((tool: any) => (
                <li key={tool.name}>
                  <details className="group px-3.5 py-2">
                    <summary className="flex cursor-pointer flex-wrap items-center gap-2 text-[13px]">
                      <span className="font-mono font-medium">{tool.name}</span>
                      {!tool.read_only && <Badge tone="warning">changes state</Badge>}
                      <span className="min-w-0 flex-1 truncate text-xs text-muted">{tool.description}</span>
                    </summary>
                    <p className="my-2 text-[13px] text-muted">{tool.description}</p>
                    <div className="rounded-md border border-border">
                      <SchemaTable schema={tool.input_schema} empty="This tool takes no parameters." />
                    </div>
                  </details>
                </li>
              ))}
            </ul>
          </Card>
          <Card>
            <CardHeader title={`Messages (${data.messages.length})`} description="The conversation so far, with the results of the tools." />
            <CardBody className="flex flex-col gap-2">
              {data.messages.length === 0 ? <p className="text-[13px] text-muted">Nothing was said yet.</p> : data.messages.map((message: any, index: number) => <JsonPanel key={index} label={`${index + 1}. ${message.role}`} value={message} />)}
            </CardBody>
          </Card>
        </div>
      )}
    </QueryState>
  );
}

// --------------------------------------------------------------------------------------------------- session
function SessionView({ session }: { session: ChatDetail }) {
  const { id } = session;
  const router = useRouter();
  const queryClient = useQueryClient();
  const can = useCan();
  const [tab, setTab] = React.useState("conversation");
  const [filter, setFilter] = React.useState("all");
  const [resetChoice, setResetChoice] = React.useState<ResetChoice | null>(null);
  const [deleteOpen, setDeleteOpen] = React.useState(false);
  const [newName, setNewName] = React.useState<string | null>(null);
  const busy = session.status !== "idle";

  const { events, state: streamState } = useChatStream(session, (progress) => {
    const before = queryClient.getQueryData<ChatDetail>(["chat", id]);
    // A stream that was opened before a reset may still deliver an old status.
    if (!before || progress.generation < before.generation) return;
    queryClient.setQueryData(["chat", id], { ...before, ...progress });
    if (progress.status !== before.status) queryClient.invalidateQueries({ queryKey: ["chats"] });
  });

  const accept = (data: ChatDetail) => {
    queryClient.setQueryData(["chat", id], data);
    queryClient.invalidateQueries({ queryKey: ["chats"] });
  };
  const failed = (error: unknown) => {
    toast.error(errorMessage(error));
    queryClient.invalidateQueries({ queryKey: ["chat", id] });
  };
  const act = useMutation({
    mutationFn: ({ path, body, method }: { path: string; body?: unknown; method?: "POST" | "PATCH" }) => api<ChatDetail>(`/chat/sessions/${id}${path}`, { method: method ?? "POST", body }),
    onSuccess: accept,
    onError: failed,
  });
  const duplicate = useMutation({
    mutationFn: () => api<ChatDetail>(`/chat/sessions/${id}/duplicate`, { method: "POST" }),
    onSuccess: (copy) => {
      queryClient.invalidateQueries({ queryKey: ["chats"] });
      toast.success("New session with the same settings and an untouched database");
      router.push(`/chat/${copy.id}`);
    },
    onError: failed,
  });
  const remove = useMutation({
    mutationFn: () => api(`/chat/sessions/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["chats"] });
      toast.success("Session deleted");
      router.push("/chat");
    },
    onError: failed,
  });

  // The database is read again after every tool result and after a reset.
  const instanceId = session.instance_id;
  const revision = events.reduce((count, event) => count + (event.type === "tool_result" ? 1 : 0), 0);
  const reading = { placeholderData: keepPreviousData, retry: false } as const;
  const database = useQuery({ queryKey: ["env-state", instanceId, revision], queryFn: () => api(`/envs/${instanceId}/state`), enabled: !!instanceId && tab === "database", ...reading });
  const diff = useQuery({ queryKey: ["env-diff", instanceId, revision], queryFn: () => api(`/envs/${instanceId}/diff`), enabled: !!instanceId && (!busy || tab === "changes"), ...reading });
  const source: DbSource | null = database.data
    ? {
        key: ["env-rows", instanceId, revision],
        tables: database.data.tables,
        views: database.data.views,
        rows: (target, page, pageSize, onlyChanged) => ({ path: `/envs/${instanceId}/state`, params: { ...target, page, page_size: pageSize, only_changed: onlyChanged } }),
        diffAware: true,
      }
    : null;

  const principal = session.environment.principal;
  const start = session.settings.initial_state;
  const rename = () => {
    if (newName !== null && newName.trim() !== session.name) act.mutate({ path: "", method: "PATCH", body: { name: newName } });
    setNewName(null);
  };

  return (
    <div data-testid="chat-session">
      <PageHeader
        compact
        title={
          newName === null ? (
            <span className="flex min-w-0 items-center gap-1.5">
              <span className="truncate">{session.name || "Untitled session"}</span>
              {session.can_change && (
                <Button variant="ghost" size="icon" aria-label="Rename this session" onClick={() => setNewName(session.name)}>
                  <Pencil />
                </Button>
              )}
            </span>
          ) : (
            <Input
              autoFocus
              aria-label="Name of the session"
              className="w-80 max-w-full"
              maxLength={200}
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
              onBlur={rename}
              onKeyDown={(event) => {
                if (event.key === "Enter") rename();
                if (event.key === "Escape") setNewName(null);
              }}
            />
          )
        }
        description={
          <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
            <span>
              {session.gym_name} {session.gym_version}
            </span>
            <span>· {session.model_name ?? "no model"}</span>
            <span>· {start.type === "seed_database" ? `database “${start.seed_id}”` : start.type.replace(/_/g, " ")}</span>
            {principal && (
              <span>
                · acting as {principal.name ?? principal.user_id}
                {principal.role ? ` (${principal.role})` : ""}
              </span>
            )}
            {!session.can_change && session.created_by_name && <span>· by {session.created_by_name}</span>}
            {session.settings_changed.length > 0 && <Badge tone="info">settings changed</Badge>}
          </span>
        }
        actions={
          <>
            {session.can_change && (
              <Button size="sm" disabled={busy} onClick={() => setResetChoice(START_OVER)}>
                <RotateCcw /> Reset…
              </Button>
            )}
            {can.write && (
              <Button size="sm" loading={duplicate.isPending} onClick={() => duplicate.mutate()}>
                <Copy /> Duplicate
              </Button>
            )}
            <Dropdown>
              <DropdownTrigger asChild>
                <Button size="sm" aria-label="More actions">
                  <MoreHorizontal />
                </Button>
              </DropdownTrigger>
              <DropdownContent>
                <DropdownItem asChild>
                  <a href={apiUrl(`/chat/sessions/${id}/export`)}>
                    <Download /> Export as JSON
                  </a>
                </DropdownItem>
                {session.can_change && (
                  <>
                    <DropdownSeparator />
                    <DropdownItem danger disabled={busy} onSelect={() => setDeleteOpen(true)}>
                      <Trash2 /> Delete session
                    </DropdownItem>
                  </>
                )}
              </DropdownContent>
            </Dropdown>
          </>
        }
      />

      {session.problems.map((problem) => (
        <Notice key={problem} tone="warning" className="mb-3">
          {problem}
        </Notice>
      ))}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="conversation">Conversation</TabsTrigger>
          <TabsTrigger value="trajectory">
            Trajectory <Badge tone="neutral">{events.length}</Badge>
          </TabsTrigger>
          <TabsTrigger value="database">Database</TabsTrigger>
          <TabsTrigger value="changes">
            Changes {diff.data && <Badge tone={diff.data.summary.total_changes ? "warning" : "neutral"}>{num(diff.data.summary.total_changes)}</Badge>}
          </TabsTrigger>
          <TabsTrigger value="model">What the model sees</TabsTrigger>
          <TabsTrigger value="settings">Settings</TabsTrigger>
        </TabsList>

        {/* Stays mounted: the place in the conversation and an unsent message survive a look at another tab. */}
        <TabsContent value="conversation" forceMount className="pt-3 data-[state=inactive]:hidden">
          <Card className="flex h-[72dvh] min-h-[420px] flex-col lg:h-[calc(100dvh-14.75rem)]">
            <Conversation
              session={session}
              events={events}
              loading={streamState === "connecting"}
              empty={`The model can use ${session.settings.tool_policy.allowed_tools?.length ?? "all"} tools of ${session.gym_name}. Every message continues the same conversation on the same database.`}
            />
            <Composer
              key={`${id}:${session.generation}`}
              session={session}
              pending={act.isPending}
              onSend={(content) => act.mutateAsync({ path: "/messages", body: { content } })}
              onStop={() => act.mutate({ path: "/stop" })}
              onContinue={() => act.mutate({ path: "/continue" })}
              blocked={session.can_change ? undefined : <p className="text-xs text-muted">{can.write ? "This session belongs to someone else. Duplicate it to go on with its settings." : "Your role can read chat sessions but not write messages."}</p>}
            />
          </Card>
        </TabsContent>

        <TabsContent value="trajectory">
          <div className="mb-3 flex items-center gap-2">
            <Select aria-label="Filter events" className="w-48" value={filter} onChange={(event) => setFilter(event.target.value)}>
              <option value="all">Everything</option>
              <option value="user_message">Your messages</option>
              <option value="agent_message">Replies of the model</option>
              <option value="tools">Tool calls and results</option>
              <option value="errors">Errors</option>
            </Select>
            <span className="text-xs text-muted">Everything that happened, in order, with times, tokens and full contents.</span>
          </div>
          <Timeline events={events} live={busy} filter={filter} />
        </TabsContent>

        <TabsContent value="database">
          {!instanceId ? (
            <Empty title="This session has no database copy" description="Reset the database to make a new one." />
          ) : source ? (
            <DbBrowser source={source} />
          ) : database.error ? (
            <ErrorState error={database.error} onRetry={() => database.refetch()} />
          ) : (
            <Loading />
          )}
        </TabsContent>

        <TabsContent value="changes">
          <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-muted">
            Every row that differs from the starting database.
            {session.can_change && (
              <Button size="sm" disabled={busy} onClick={() => setResetChoice({ database: true, conversation: false, settings: false })}>
                <RotateCcw /> Reset the database
              </Button>
            )}
          </div>
          {diff.data ? <DiffView diff={diff.data} /> : diff.error ? <ErrorState error={diff.error} onRetry={() => diff.refetch()} /> : <Loading />}
        </TabsContent>

        <TabsContent value="model">{session.instance_id ? <ModelView session={session} /> : <Empty title="This session has no database copy" description="Reset the database to make a new one." />}</TabsContent>

        <TabsContent value="settings">
          <SettingsTab key={session.generation} session={session} onSaved={accept} />
        </TabsContent>
      </Tabs>

      <ResetDialog session={session} choice={resetChoice} onChoice={setResetChoice} onDone={accept} />
      <ConfirmDialog
        open={deleteOpen}
        onOpenChange={setDeleteOpen}
        title="Delete this session?"
        description="Its messages, its trajectory and its database copy are deleted for good. Other sessions are not affected."
        confirmLabel="Delete"
        danger
        loading={remove.isPending}
        onConfirm={() => remove.mutate()}
      />
    </div>
  );
}

export default function ChatSessionPage() {
  const { id } = useParams<{ id: string }>();
  const query = useQuery<ChatDetail>({
    queryKey: ["chat", id],
    queryFn: () => api(`/chat/sessions/${id}`),
    // The live stream reports progress; this is the safety net for a connection that was lost.
    refetchInterval: (state) => (state.state.data && state.state.data.status !== "idle" ? 5000 : false),
  });
  if (query.error && !query.data) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!query.data) return <Loading />;
  return <SessionView key={id} session={query.data} />;
}
