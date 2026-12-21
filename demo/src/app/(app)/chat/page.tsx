"use client";

import { Bot, ChevronDown, ChevronRight, Database, Loader2, MessagesSquare, RotateCcw, Send, Sparkles, UserRound, Wrench, XCircle } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { DbExplorer } from "@/components/db-explorer";
import { DiffView } from "@/components/diff-view";
import { useQueryParam } from "@/components/gym-picker";
import { Empty, JsonPanel, KeyValue, Loading, Notice } from "@/components/common";
import { Markdown } from "@/components/markdown";
import { Dialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardHeader, Textarea } from "@/components/ui/primitives";
import type { ChatRecord, ChatSummary, ReplayStep } from "@/lib/demo-data";
import { GITHUB_URL, sleep, useCatalog, useChat, useChats, useGym } from "@/lib/demo-data";
import { useGymDb } from "@/lib/use-gym-db";
import { cn, plural } from "@/lib/utils";

type Item =
  | { kind: "user"; text: string }
  | { kind: "thinking"; text: string }
  | { kind: "say"; text: string }
  | { kind: "tool"; step: ReplayStep; done: boolean }
  | { kind: "answer"; text: string; full: string }
  | { kind: "notice"; text: string };

function ToolCard({ step, done }: { step: ReplayStep; done: boolean }) {
  const [open, setOpen] = React.useState(false);
  const failed = done && !step.ok;
  return (
    <div className={cn("rounded-md border border-border bg-surface", failed && "border-danger/40")}>
      <button type="button" className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-xs" onClick={() => setOpen(!open)} aria-expanded={open}>
        {open ? <ChevronDown className="size-3.5 text-muted" /> : <ChevronRight className="size-3.5 text-muted" />}
        <Wrench className="size-3.5 text-violet" />
        <span className="font-mono font-medium">{step.tool_name}</span>
        <span className="min-w-0 flex-1 truncate font-mono text-[11px] text-subtle">{JSON.stringify(step.arguments)}</span>
        {!done ? (
          <Loader2 className="size-3.5 animate-spin text-muted" />
        ) : failed ? (
          <Badge tone="danger">{step.result?.error?.code ?? "error"}</Badge>
        ) : (
          <>
            {step.changes.length > 0 && <Badge tone="warning">{plural(step.changes.length, "row")} changed</Badge>}
            <Badge tone="success">ok</Badge>
          </>
        )}
      </button>
      {failed && step.result?.error && (
        <p className="border-t border-danger/20 px-2.5 py-1 text-[11.5px] text-danger">
          <XCircle className="mr-1 inline size-3" />
          {step.result.error.message}
        </p>
      )}
      {open && done && (
        <div className="flex flex-col gap-2 border-t border-border p-2.5">
          <JsonPanel label="Arguments" value={step.arguments} defaultOpen />
          <JsonPanel label="Result" value={step.result} tone={failed ? "danger" : undefined} />
          {step.changes.length > 0 && <DiffView changes={step.changes} compact />}
        </div>
      )}
    </div>
  );
}

function Conversation({ items, busy }: { items: Item[]; busy: boolean }) {
  const end = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [items]);
  return (
    <div className="flex flex-col gap-3">
      {items.map((item, index) => {
        if (item.kind === "user")
          return (
            <div key={index} className="flex justify-end gap-2">
              <div className="max-w-[85%] whitespace-pre-wrap rounded-lg bg-accent-soft px-3 py-2 text-[13px]">{item.text}</div>
              <UserRound className="mt-1.5 size-4 shrink-0 text-accent" />
            </div>
          );
        if (item.kind === "notice")
          return (
            <Notice key={index} tone="warning">
              {item.text}
            </Notice>
          );
        return (
          <div key={index} className="flex gap-2">
            <Bot className={cn("mt-1 size-4 shrink-0 text-info", index > 0 && items[index - 1].kind !== "user" && "invisible")} />
            <div className="min-w-0 flex-1">
              {item.kind === "thinking" && (
                <div className="rounded-md border border-dashed border-border px-2.5 py-1.5">
                  <p className="text-[10.5px] font-medium uppercase tracking-wide text-subtle">Plan</p>
                  <p className="text-xs italic text-muted">{item.text}</p>
                </div>
              )}
              {item.kind === "say" && <p className="text-[13px] text-muted">{item.text}</p>}
              {item.kind === "tool" && <ToolCard step={item.step} done={item.done} />}
              {item.kind === "answer" && <Markdown source={item.text} className="text-[13.5px] leading-relaxed" />}
            </div>
          </div>
        );
      })}
      {busy && (
        <div className="flex items-center gap-2 pl-6 text-xs text-muted">
          <Loader2 className="size-3.5 animate-spin" /> working…
        </div>
      )}
      <div ref={end} />
    </div>
  );
}

function Session({ record, onNew }: { record: ChatRecord; onNew: () => void }) {
  const gym = useGym(record.gym_id);
  const work = useGymDb(record.gym_id);
  const [items, setItems] = React.useState<Item[]>([]);
  const [turn, setTurn] = React.useState(0);
  const [busy, setBusy] = React.useState(false);
  const [draft, setDraft] = React.useState(record.turns[0]?.user ?? "");
  const alive = React.useRef(true);
  React.useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const push = (item: Item) => setItems((current) => [...current, item]);
  const update = (fn: (items: Item[]) => Item[]) => setItems(fn);

  const play = async (text: string) => {
    if (busy) return;
    const script = record.turns[turn];
    push({ kind: "user", text });
    setDraft("");
    if (!script || text.trim() !== script.user.trim()) {
      setBusy(true);
      await sleep(600);
      push({
        kind: "notice",
        text: script
          ? "This demo has no model behind it: it replays recorded sessions. Send the suggested message to continue, or set up the full platform to talk to a real model about anything."
          : "This session's script is complete. Start another scripted session, or set up the full platform to keep talking to a real model.",
      });
      setBusy(false);
      if (script) setDraft(script.user);
      return;
    }
    setBusy(true);
    await sleep(700);
    if (script.thinking) push({ kind: "thinking", text: script.thinking });
    for (const step of script.steps) {
      if (!alive.current) return;
      await sleep(500);
      if (step.say) push({ kind: "say", text: step.say });
      await sleep(300);
      push({ kind: "tool", step, done: false });
      await sleep(450 + Math.min(step.duration_ms, 400));
      work.apply(step.changes);
      update((current) => current.map((item) => (item.kind === "tool" && item.step === step ? { ...item, done: true } : item)));
    }
    await sleep(500);
    // Stream the answer word by word, like a model would.
    const words = script.answer.split(/(\s+)/);
    push({ kind: "answer", text: "", full: script.answer });
    for (let i = 0; i < words.length; i += 3) {
      if (!alive.current) return;
      await sleep(28);
      const text = words.slice(0, i + 3).join("");
      update((current) => current.map((item, index) => (index === current.length - 1 && item.kind === "answer" ? { ...item, text } : item)));
    }
    setBusy(false);
    setTurn(turn + 1);
    setDraft(record.turns[turn + 1]?.user ?? "");
  };

  const reset = () => {
    setItems([]);
    setTurn(0);
    setDraft(record.turns[0]?.user ?? "");
    work.reset();
  };

  const next = record.turns[turn];
  const calls = record.turns.reduce((n, t) => n + t.steps.length, 0);

  return (
    <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1fr)_400px]">
      <Card className="flex min-h-[560px] flex-col">
        <CardHeader
          title={record.title}
          description={`${gym.data?.name ?? record.gym_id} · ${record.model}`}
          actions={
            <>
              <Button size="sm" onClick={reset} disabled={busy}>
                <RotateCcw /> Reset
              </Button>
              <Button size="sm" onClick={onNew}>
                <Sparkles /> New session
              </Button>
            </>
          }
        />
        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto px-4 py-4">
          {items.length ? (
            <Conversation items={items} busy={busy} />
          ) : (
            <Empty
              icon={<MessagesSquare />}
              title="Ask the agent"
              description={`This session has ${plural(record.turns.length, "message")} scripted and ${plural(calls, "tool call")}. The suggested message is already in the box below — press Send.`}
            />
          )}
        </div>
        <div className="border-t border-border p-3">
          {next && !busy && (
            <button type="button" onClick={() => setDraft(next.user)} className="mb-2 flex w-full items-start gap-1.5 rounded-md border border-dashed border-accent/40 px-2.5 py-1.5 text-left text-xs text-muted hover:bg-accent-soft">
              <Sparkles className="mt-px size-3.5 shrink-0 text-accent" />
              <span>
                <span className="font-medium text-foreground">Suggested{turn > 0 ? " follow-up" : ""}:</span> {next.user}
              </span>
            </button>
          )}
          <form
            className="flex items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (draft.trim()) play(draft);
            }}
          >
            <Textarea
              className="min-h-14 flex-1"
              value={draft}
              placeholder={next ? "Message the agent…" : "The scripted conversation is complete."}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (draft.trim()) play(draft);
                }
              }}
              aria-label="Message"
            />
            <Button type="submit" variant="primary" disabled={busy || !draft.trim()}>
              <Send /> Send
            </Button>
          </form>
        </div>
      </Card>
      <Card className="flex min-h-[560px] flex-col">
        <Tabs defaultValue="changes" className="flex min-h-0 flex-1 flex-col">
          <TabsList className="px-3 pt-1.5">
            <TabsTrigger value="changes">
              Changes {work.changes.length > 0 && <Badge tone="warning">{work.changes.length}</Badge>}
            </TabsTrigger>
            <TabsTrigger value="db">
              <Database className="size-3.5" /> Database
            </TabsTrigger>
            <TabsTrigger value="settings">Session</TabsTrigger>
          </TabsList>
          <TabsContent value="changes" className="scroll-thin min-h-0 flex-1 overflow-y-auto p-3">
            <DiffView changes={work.changes} empty="Nothing changed yet. Rows the agent changes appear here." compact />
          </TabsContent>
          <TabsContent value="db" className="scroll-thin min-h-0 flex-1 overflow-y-auto p-3">
            <DbExplorer db={work.db} error={work.error} changes={work.changes} version={work.version} height={300} />
          </TabsContent>
          <TabsContent value="settings" className="scroll-thin min-h-0 flex-1 overflow-y-auto p-3">
            <KeyValue
              columns={1}
              items={[
                ["Model", <span key="m">{record.model} <Badge tone="violet">scripted</Badge></span>],
                ["Gym", <Link key="g" href={`/gyms/${record.gym_id}`} className="text-accent hover:underline">{gym.data?.name ?? record.gym_id}</Link>],
                ["Acting as", `${record.principal?.name ?? record.principal?.user_id ?? "—"} (${record.principal?.role ?? "—"})`],
                ["Database", "a private copy of the gym's seed database, in your browser"],
                ["Writes", "allowed"],
              ]}
            />
            <Notice className="mt-3">
              The assistant&apos;s words are scripted for this demo. Every tool call was executed by the gym&apos;s real tool code, so the results and row changes are genuine. The full platform runs Ollama, OpenAI, Anthropic, Gemini or any OpenAI-compatible model here, with
              per-session settings, duplicate and reset.{" "}
              <a href={GITHUB_URL} className="underline" target="_blank" rel="noopener noreferrer">
                Set it up
              </a>
              .
            </Notice>
            {gym.data?.system_message && (
              <div className="mt-3">
                <JsonPanel label="System message" value={gym.data.system_message} />
              </div>
            )}
          </TabsContent>
        </Tabs>
      </Card>
    </div>
  );
}

function NewSessionDialog({ open, onOpenChange, sessions, onPick }: { open: boolean; onOpenChange: (open: boolean) => void; sessions: ChatSummary[]; onPick: (id: string) => void }) {
  const catalog = useCatalog();
  const names = Object.fromEntries((catalog.data?.gyms ?? []).map((g) => [g.id, g.name]));
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="New chat session" description="Pick a scripted session. Each runs in its own copy of the gym's database.">
      <ul className="flex flex-col gap-1.5">
        {sessions.map((s) => (
          <li key={s.id}>
            <button
              type="button"
              className="w-full rounded-md border border-border px-3 py-2 text-left hover:border-accent/50 hover:bg-surface"
              onClick={() => {
                onPick(s.id);
                onOpenChange(false);
              }}
            >
              <p className="flex items-center gap-2 text-[13px] font-medium">
                {s.title} <Badge tone="outline">{names[s.gym_id] ?? s.gym_id}</Badge>
              </p>
              <p className="line-clamp-2 text-xs text-muted">{s.first_message}</p>
            </button>
          </li>
        ))}
      </ul>
    </Dialog>
  );
}

export default function ChatPage() {
  const chats = useChats();
  const catalog = useCatalog();
  const [sessionParam, setSessionParam] = useQueryParam("session", "");
  const [gymParam] = useQueryParam("gym", "");
  const [dialog, setDialog] = React.useState(false);
  const list = chats.data ?? [];
  const selected = sessionParam || list.find((c) => c.gym_id === gymParam)?.id || list[0]?.id;
  const record = useChat(selected);
  const names = Object.fromEntries((catalog.data?.gyms ?? []).map((g) => [g.id, g.name]));
  const noScriptForGym = gymParam && !sessionParam && list.length > 0 && !list.some((c) => c.gym_id === gymParam);

  return (
    <div className="flex h-[calc(100dvh-8.5rem)] min-h-[620px] flex-col">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Chat</h1>
          <p className="text-[13px] text-muted">Talk to a model inside a gym and watch every step: each tool call, its result and every row it changes.</p>
        </div>
      </div>
      {noScriptForGym && <Notice className="mb-3">There is no scripted session for {names[gymParam] ?? gymParam} yet; showing another gym. The full platform chats in any gym.</Notice>}
      <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[240px_minmax(0,1fr)]">
        <Card className="hidden min-h-0 flex-col lg:flex">
          <div className="flex items-center justify-between border-b border-border px-3 py-2">
            <span className="text-xs font-medium text-muted">Sessions</span>
            <Button size="sm" variant="ghost" onClick={() => setDialog(true)}>
              <Sparkles /> New
            </Button>
          </div>
          <ul className="scroll-thin min-h-0 flex-1 overflow-y-auto p-1">
            {list.map((c) => (
              <li key={c.id}>
                <button type="button" onClick={() => setSessionParam(c.id)} className={cn("w-full rounded px-2 py-1.5 text-left hover:bg-surface-2", c.id === selected && "bg-surface-2")}>
                  <p className={cn("truncate text-[12.5px]", c.id === selected && "font-medium")}>{c.title}</p>
                  <p className="truncate text-[11px] text-subtle">
                    {names[c.gym_id] ?? c.gym_id} · {c.tool_calls} calls
                  </p>
                </button>
              </li>
            ))}
          </ul>
        </Card>
        <div className="flex min-h-0 flex-col">
          {record.data ? <Session key={record.data.id} record={record.data} onNew={() => setDialog(true)} /> : <Loading label="Loading the session…" />}
        </div>
      </div>
      <NewSessionDialog open={dialog} onOpenChange={setDialog} sessions={list} onPick={setSessionParam} />
    </div>
  );
}
