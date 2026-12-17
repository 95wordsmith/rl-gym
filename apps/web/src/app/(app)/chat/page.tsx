"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUp, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { ChatSettingsForm } from "@/components/chat-settings";
import { Empty, ErrorState, InlineError, Loading, Notice, PageHeader } from "@/components/common";
import { Button, Card, CardBody, CardHeader, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { type ChatSettings, newChatSettings, settingsFromTask } from "@/lib/chat";
import { useCan } from "@/lib/hooks";

const LAST_USED = "rlgym.chat.last-used";

function lastUsed(): { model_id?: string; gym_id?: string } {
  if (typeof window === "undefined") return {};
  try {
    return JSON.parse(window.localStorage.getItem(LAST_USED) ?? "{}");
  } catch {
    return {};
  }
}

function NewSession({ initial, firstMessage, fromTask }: { initial: ChatSettings; firstMessage: string; fromTask?: { id: string; name: string } }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [settings, setSettings] = React.useState(initial);
  const [name, setName] = React.useState("");
  const [message, setMessage] = React.useState(firstMessage);
  const gymId = settings.gym.id;
  const tasks = useQuery({ queryKey: ["tasks", "prompts", gymId], queryFn: () => api("/tasks", { params: { gym_id: gymId, page_size: 200, sort: "name" } }), enabled: !!gymId });
  const insert = useMutation({
    mutationFn: (id: string) => api(`/tasks/${id}`),
    onSuccess: (task) => setMessage(task.definition.user_prompt),
    onError: (error) => toast.error(errorMessage(error)),
  });
  const create = useMutation({
    mutationFn: () => api("/chat/sessions", { body: { name, settings, message: message.trim() || null } }),
    onSuccess: (session) => {
      window.localStorage.setItem(LAST_USED, JSON.stringify({ model_id: settings.model_id, gym_id: gymId }));
      queryClient.setQueryData(["chat", session.id], session);
      queryClient.invalidateQueries({ queryKey: ["chats"] });
      router.push(`/chat/${session.id}`);
    },
  });
  const missing = !settings.model_id ? "Choose a model first." : !gymId ? "Choose a gym first." : null;

  return (
    <div className="flex flex-col gap-4">
      {fromTask && (
        <Notice>
          Filled in from the task{" "}
          <Link href={`/tasks/${fromTask.id}`} className="underline">
            {fromTask.name}
          </Link>
          . Nothing you do here changes the task, and nothing is scored.
        </Notice>
      )}
      <ChatSettingsForm value={settings} onChange={setSettings} />
      <Card>
        <CardHeader title="First message" description="What you ask the model to do. You can also leave it empty and write it in the session." />
        <CardBody className="flex flex-col gap-3">
          <Textarea aria-label="First message" rows={4} value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Please look at the oldest open ticket and …" />
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Or take the prompt of a task" hint="Replaces the text above.">
              <Select value="" disabled={!gymId || insert.isPending} onChange={(event) => event.target.value && insert.mutate(event.target.value)}>
                <option value="">{gymId ? "Choose a task of this gym…" : "Choose a gym first"}</option>
                {(tasks.data?.items ?? []).map((task: any) => (
                  <option key={task.id} value={task.id}>
                    {task.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Name of the session" hint="Empty = the first line of your first message.">
              <Input value={name} maxLength={200} onChange={(event) => setName(event.target.value)} />
            </Field>
          </div>
        </CardBody>
      </Card>
      {create.error && <InlineError error={create.error} />}
      <div className="sticky bottom-0 flex flex-wrap items-center gap-3 border-t border-border bg-background py-3">
        <Button variant="primary" disabled={!!missing} loading={create.isPending} onClick={() => create.mutate()}>
          {!create.isPending && (message.trim() ? <ArrowUp /> : <Plus />)}
          {message.trim() ? "Create and send" : "Create session"}
        </Button>
        <span className="text-xs text-muted">{missing ?? "The session gets its own copy of the starting database. Nothing else is touched."}</span>
      </div>
    </div>
  );
}

function ChatStart() {
  const can = useCan();
  const search = useSearchParams();
  const taskId = search.get("task");
  const task = useQuery({ queryKey: ["task", taskId], queryFn: () => api(`/tasks/${taskId}`), enabled: !!taskId && can.write });
  const base = React.useMemo(() => {
    const last = lastUsed();
    const settings = newChatSettings();
    return { ...settings, model_id: search.get("model") ?? last.model_id ?? "", gym: { id: search.get("gym") ?? last.gym_id ?? "", version: null } };
  }, [search]);

  if (!can.write)
    return (
      <Card>
        <Empty title="Choose a session to read it" description="Your role can read every chat session. Writing messages needs the researcher role." />
      </Card>
    );
  if (taskId && task.error) return <ErrorState error={task.error} onRetry={() => task.refetch()} />;
  if (taskId && !task.data) return <Loading />;
  return (
    <NewSession
      // Another link to this page (another gym or task) starts with a fresh form.
      key={search.toString()}
      initial={task.data ? settingsFromTask(task.data.definition, base) : base}
      firstMessage={task.data?.definition.user_prompt ?? ""}
      fromTask={task.data && { id: task.data.id, name: task.data.name }}
    />
  );
}

export default function ChatPage() {
  return (
    <div>
      <PageHeader title="New chat session" description="Talk to a model that works with the tools of a gym, on a database copy of its own. A place to try prompts and environments: nothing here is scored." />
      <React.Suspense fallback={<Loading />}>
        <ChatStart />
      </React.Suspense>
    </div>
  );
}
