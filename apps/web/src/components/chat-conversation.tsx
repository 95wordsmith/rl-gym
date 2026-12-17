"use client";

import { ArrowUp, CheckCircle2, ChevronRight, CircleSlash, Loader2, Play, Square, XCircle } from "lucide-react";
import * as React from "react";

import { briefArguments, type ChatCall, type ChatDetail, type ChatItem, conversation, unfinished } from "@/lib/chat";
import type { RunEvent } from "@/lib/hooks";
import { cn, compact, cost, duration, num, plural, rowsChanged, timeOfDay } from "@/lib/utils";

import { Empty, JsonPanel } from "./common";
import { Markdown } from "./markdown";
import { Tooltip } from "./ui/overlay";
import { Badge, Button } from "./ui/primitives";

function CallRow({ call, busy }: { call: ChatCall; busy: boolean }) {
  const [open, setOpen] = React.useState(false);
  const result = call.result;
  const error = result?.result?.ok === false ? result.result.error : null;
  const failed = !!result && (result.status === "error" || !!error);
  const changes = rowsChanged(result?.data).own ?? 0;
  return (
    <div className="rounded-md border border-border bg-background text-xs" data-testid="chat-call">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="flex w-full min-w-0 items-center gap-2 px-2 py-1.5 text-left">
        <ChevronRight className={cn("size-3.5 shrink-0 text-muted transition-transform", open && "rotate-90")} />
        {!result ? (
          busy ? <Loader2 className="size-3.5 shrink-0 animate-spin text-info" aria-label="running" /> : <CircleSlash className="size-3.5 shrink-0 text-subtle" aria-label="not carried out" />
        ) : failed ? (
          <XCircle className="size-3.5 shrink-0 text-danger" aria-label="failed" />
        ) : (
          <CheckCircle2 className="size-3.5 shrink-0 text-success" aria-label="ok" />
        )}
        <span className="shrink-0 font-mono font-medium">{call.name}</span>
        <span className="min-w-0 flex-1 truncate font-mono text-subtle">{briefArguments(call.arguments)}</span>
        {changes > 0 && <Badge tone="warning">{plural(changes, "row")} changed</Badge>}
        {failed && <Badge tone="danger">{error?.code ?? "error"}</Badge>}
        {result?.duration_ms != null && <span className="tabular hidden shrink-0 text-subtle sm:inline">{duration(result.duration_ms)}</span>}
      </button>
      {open && (
        <div className="flex flex-col gap-2 border-t border-border p-2">
          {error?.message && <p className="text-danger">{error.message}</p>}
          <JsonPanel label="Arguments" value={call.arguments ?? {}} defaultOpen maxHeight={220} />
          {result ? <JsonPanel label="Result" value={result.result ?? result.content} defaultOpen tone={failed ? "danger" : undefined} /> : <p className="text-muted">{busy ? "Waiting for the result…" : "This call was never carried out."}</p>}
        </div>
      )}
    </div>
  );
}

const Item = React.memo(function Item({ item, busy }: { item: ChatItem; busy: boolean }) {
  switch (item.kind) {
    case "user":
      return (
        <li className="flex justify-end" data-item="user">
          <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-lg rounded-br-sm bg-accent-soft px-3 py-2 text-[13px]" title={timeOfDay(item.at)}>
            {item.text}
          </div>
        </li>
      );
    case "assistant":
      return (
        <li className="flex flex-col gap-1.5" data-item="assistant">
          {item.reasoning && (
            <details className="text-xs text-muted">
              <summary className="cursor-pointer select-none">Reasoning summary supplied by the model provider</summary>
              <p className="mt-1 whitespace-pre-wrap border-l-2 border-border pl-2">{item.reasoning}</p>
            </details>
          )}
          {item.text.trim() ? (
            <div className="break-words">
              <Markdown source={item.text} breaks />
            </div>
          ) : (
            item.calls.length === 0 && <p className="text-[13px] text-muted">(The model answered with an empty message.)</p>
          )}
          {item.cutOff && <p className="text-xs text-warning">This reply was cut off at the model&apos;s output limit. Raise “Max output tokens” in the settings for longer replies.</p>}
          {item.calls.map((call, index) => (
            <CallRow key={`${call.id}-${index}`} call={call} busy={busy} />
          ))}
        </li>
      );
    case "note":
      return (
        <li className="flex items-center gap-3 text-xs text-subtle" data-item="note">
          <span className="h-px flex-1 bg-border" />
          {item.text}
          <span className="h-px flex-1 bg-border" />
        </li>
      );
    case "error":
      return (
        <li className="whitespace-pre-wrap break-words rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-[13px] text-danger" data-item="error">
          {item.text}
        </li>
      );
  }
});

/** The messages, with every tool call where it happened. Follows new events unless the reader scrolled up. */
export function Conversation({ session, events, loading, empty }: { session: ChatDetail; events: RunEvent[]; loading: boolean; empty: React.ReactNode }) {
  const items = React.useMemo(() => conversation(events), [events]);
  const busy = session.status !== "idle";
  const box = React.useRef<HTMLDivElement>(null);
  const atEnd = React.useRef(true);
  React.useEffect(() => {
    if (atEnd.current) box.current?.scrollTo({ top: box.current.scrollHeight });
  }, [items, busy]);

  return (
    <div
      ref={box}
      className="scroll-thin min-h-0 flex-1 overflow-y-auto px-4 py-3"
      onScroll={(event) => {
        const { scrollTop, scrollHeight, clientHeight } = event.currentTarget;
        atEnd.current = scrollHeight - scrollTop - clientHeight < 60;
      }}
    >
      {items.length === 0 ? (
        loading && session.last_seq > 0 ? null : (
          <Empty className="h-full" title="Nothing was said yet" description={empty} />
        )
      ) : (
        <ol className="mx-auto flex max-w-3xl flex-col gap-3" aria-label="Conversation" aria-live="polite">
          {items.map((item, index) => (
            <Item key={item.seq} item={item} busy={busy && index >= items.length - 2} />
          ))}
        </ol>
      )}
      {busy && (
        <p className="mx-auto mt-3 flex max-w-3xl items-center gap-2 text-xs text-muted" role="status">
          <Loader2 className="size-3.5 animate-spin" />
          {session.stopping ? "Stopping…" : session.status === "queued" ? "Waiting for a worker…" : `${session.model_name ?? "The model"} is working…`}
        </p>
      )}
    </div>
  );
}

/** How much of what the model can read at once the conversation takes up. */
function ContextMeter({ session }: { session: ChatDetail }) {
  const used = session.context_tokens;
  const total = session.context_window;
  if (used === null) return null;
  const share = total ? Math.min(1, used / total) : null;
  const tone = share === null || share < 0.7 ? "bg-accent" : share < 0.9 ? "bg-warning" : "bg-danger";
  return (
    <Tooltip content={total ? `The last step used ${num(used)} of the ${num(total)} tokens this model can read at once. When it is full, start over or raise the context window in the settings.` : `The last step used ${num(used)} tokens.`}>
      <span className="inline-flex items-center gap-1.5">
        context {compact(used)}
        {total && ` of ${compact(total)}`}
        {share !== null && (
          <span className="h-1.5 w-16 overflow-hidden rounded-full bg-surface-2" role="meter" aria-label="Context used" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(share * 100)}>
            <span className={cn("block h-full", tone)} style={{ width: `${Math.max(2, share * 100)}%` }} />
          </span>
        )}
      </span>
    </Tooltip>
  );
}

/** Messages that were typed but not sent, kept while switching between sessions. */
const drafts = new Map<string, string>();

export function Composer({ session, onSend, onStop, onContinue, pending, blocked }: { session: ChatDetail; onSend: (text: string) => Promise<unknown>; onStop: () => void; onContinue: () => void; pending: boolean; blocked?: React.ReactNode }) {
  const [text, setText] = React.useState(() => drafts.get(session.id) ?? "");
  const write = (value: string) => {
    drafts.set(session.id, value);
    setText(value);
  };
  const busy = session.status !== "idle";
  const open = unfinished(session);
  const send = () => {
    if (busy || pending || !text.trim()) return;
    onSend(text).then(
      () => write(""),
      () => undefined, // the text stays, the error is shown as a message
    );
  };

  return (
    <div className="border-t border-border px-3 py-2.5">
      <div className="mx-auto flex max-w-3xl flex-col gap-2">
        {open && session.can_change && (
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
            {open} {session.last_turn?.status === "error" ? "Try again, or write the next message." : "Let it go on, or write the next message."}
            <Button size="sm" loading={pending} onClick={onContinue}>
              <Play /> {session.last_turn?.status === "error" ? "Try again" : "Continue"}
            </Button>
          </div>
        )}
        {blocked ?? (
          <div className="flex items-end gap-2">
            <textarea
              aria-label="Message"
              rows={2}
              value={text}
              placeholder={session.turns ? "Write a follow-up…" : "Write the first message…"}
              onChange={(event) => write(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  send();
                }
              }}
              className="field-sizing-content max-h-60 min-h-[52px] w-full resize-none rounded-md border border-border bg-background px-2.5 py-1.5 text-[13px] leading-relaxed placeholder:text-subtle"
            />
            {busy ? (
              <Button variant="danger" onClick={onStop} disabled={session.stopping}>
                <Square /> Stop
              </Button>
            ) : (
              <Button variant="primary" onClick={send} loading={pending} disabled={!text.trim()}>
                {!pending && <ArrowUp />} Send
              </Button>
            )}
          </div>
        )}
        <div className="tabular flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-subtle">
          <ContextMeter session={session} />
          {session.steps > 0 && (
            <span>
              {num(session.steps)} steps · {num(session.tool_calls)} tool calls · {compact(session.tokens_in)} tokens in, {compact(session.tokens_out)} out
            </span>
          )}
          {session.estimated_cost > 0 && <span>about {cost(session.estimated_cost)}</span>}
          {!blocked && <span className="ml-auto hidden sm:inline">Enter sends · Shift + Enter starts a new line</span>}
        </div>
      </div>
    </div>
  );
}
