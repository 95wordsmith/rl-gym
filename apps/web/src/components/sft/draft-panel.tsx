"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Pencil, Sparkles, Square, X } from "lucide-react";
import * as React from "react";

import { api } from "@/lib/api";
import {
  type Draft,
  DRAFT_PENDING,
  DRAFT_STATUS_LABELS,
  draftAcceptProblem,
  draftFromModel,
  type DraftText,
  type ModelDraft,
  ORIGIN_LABELS,
  type SftTool,
  type SftTrajectory,
  type TurnPayload,
} from "@/lib/sft";
import { cn, dateTime, plural } from "@/lib/utils";

import { Empty, InlineError, Loading, Notice } from "../common";
import { Dialog } from "../ui/overlay";
import { Badge, Button } from "../ui/primitives";
import { TurnEditor } from "./turn-editor";

/** A turn as a model wrote it, or as the author took it over. Calls are shown as text: here nothing has run. */
export function DraftTextView({ text, thinkingBy, className }: { text: DraftText; thinkingBy?: string; className?: string }) {
  const empty = !text.content.trim() && !text.tool_calls.length && !(text.thinking ?? "").trim();
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      {text.thinking !== undefined && (
        <div className="rounded-md border border-dashed border-border bg-surface px-3 py-2" data-testid="sft-draft-thinking">
          <p className="mb-1 text-[11px] font-medium text-muted">Thinking{thinkingBy ? ` · ${thinkingBy}` : ""} · written as training data, not a model&apos;s hidden reasoning</p>
          {text.thinking.trim() ? <p className="whitespace-pre-wrap break-words text-[13px] text-muted">{text.thinking}</p> : <p className="text-xs text-warning">None written.</p>}
        </div>
      )}
      {text.content.trim() && (
        <div className="whitespace-pre-wrap break-words rounded-lg border border-border bg-surface px-3 py-2 text-[13px]" data-testid="sft-draft-text">
          {text.content}
        </div>
      )}
      {text.tool_calls.map((call, index) => (
        <div key={index} className="rounded-md border border-border bg-background px-3 py-2" data-testid="sft-draft-call">
          <p className="font-mono text-xs font-medium">{call.name}</p>
          <pre className="scroll-thin mt-1 max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-muted">{JSON.stringify(call.arguments ?? {}, null, 2)}</pre>
        </div>
      ))}
      {empty && <p className="text-xs text-muted">Nothing.</p>}
    </div>
  );
}

/**
 * Ask the project's model for the next assistant turn, and decide what becomes of its draft. A draft is a proposal:
 * it is not part of the conversation, and none of its tool calls runs before it is accepted.
 */
export function DraftPanel({ trajectory, tools, busy, onSaved }: { trajectory: SftTrajectory; tools: SftTool[]; busy: boolean; onSaved: (next: SftTrajectory) => void }) {
  const queryClient = useQueryClient();
  const drafting = trajectory.drafting;
  const open = drafting.open;
  const watching = !!open && DRAFT_PENDING.includes(open.status);
  // While the model writes, only the draft is asked for again, not the whole trajectory.
  const polled = useQuery<ModelDraft>({
    queryKey: ["sft-draft", open?.id],
    queryFn: () => api(`/sft/drafts/${open?.id}`),
    enabled: watching,
    refetchInterval: (query) => (query.state.data && !DRAFT_PENDING.includes(query.state.data.status) ? false : 1500),
  });
  const draft = watching ? (polled.data ?? open) : open;
  const [editing, setEditing] = React.useState<{ id: string; draft: Draft } | null>(null);
  const editor = editing && draft && editing.id === draft.id ? editing.draft : null;

  const request = useMutation({
    mutationFn: () => api<ModelDraft>(`/sft/trajectories/${trajectory.id}/drafts`, { body: { revision: trajectory.revision } }),
    onSuccess: (made) =>
      queryClient.setQueryData<SftTrajectory>(["sft-trajectory", trajectory.id], (current) =>
        current ? { ...current, drafting: { ...current.drafting, open: made, can_request: false, count: current.drafting.count + 1 } } : current,
      ),
  });
  const accept = useMutation({
    mutationFn: (turn?: TurnPayload) =>
      api<SftTrajectory>(`/sft/drafts/${draft?.id}/accept`, {
        body: { revision: trajectory.revision, ...(turn ? { turn: { content: turn.content, tool_calls: turn.tool_calls ?? [], ...(turn.thinking !== undefined ? { thinking: turn.thinking } : {}) } } : {}) },
      }),
    onSuccess: (next) => {
      setEditing(null);
      onSaved(next);
    },
  });
  const reject = useMutation({
    mutationFn: () => api<SftTrajectory>(`/sft/drafts/${draft?.id}/reject`, { body: {} }),
    onSuccess: (next) => {
      setEditing(null);
      onSaved(next);
    },
  });
  const working = busy || request.isPending || accept.isPending || reject.isPending;
  const model = draft?.model_name || drafting.model_name || "the model";
  const over = !!draft && ["failed", "cancelled"].includes(draft.status);
  const canRequest = drafting.usable && (drafting.can_request || over);
  const lastRole = trajectory.turns.length ? trajectory.turns[trajectory.turns.length - 1].role : null;

  if (!draft || over) {
    return (
      <div className="flex flex-col gap-2 rounded-md border border-dashed border-border p-3" data-testid="sft-draft-panel">
        {draft?.status === "failed" && (
          <p className="text-xs text-danger" data-testid="sft-draft-failed">
            The draft failed: {draft.error?.message ?? "unknown error"}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <Button loading={request.isPending} disabled={!canRequest || working} onClick={() => request.mutate()}>
            <Sparkles />
            Draft the next turn with {drafting.model_name ?? "a model"}
          </Button>
          <span className="text-xs text-muted">
            {!drafting.usable
              ? "The model this project drafts with was removed or disabled. Somebody who manages the project has to choose another one."
              : lastRole === "assistant" || lastRole === null
                ? "A model drafts assistant turns only: write what the user says first."
                : "You decide what becomes of the draft. None of its tool calls runs before you accept it."}
          </span>
        </div>
        {request.error && <InlineError error={request.error} />}
      </div>
    );
  }

  if (DRAFT_PENDING.includes(draft.status)) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-md border border-dashed border-accent p-3" data-testid="sft-draft-panel" data-status={draft.status}>
        <Loading className="justify-start py-0" label={draft.status === "queued" ? `Waiting for a worker to ask ${model}…` : `${model} is writing a draft…`} />
        <Button size="sm" loading={reject.isPending} onClick={() => reject.mutate()}>
          <Square />
          Stop
        </Button>
        {reject.error && <InlineError error={reject.error} />}
      </div>
    );
  }

  const original = draft.original ?? { content: "", tool_calls: [] };
  const problem = draftAcceptProblem(draft, trajectory.thinking_mode);
  const calls = original.tool_calls.length;
  return (
    <div className="flex flex-col gap-3 rounded-md border border-accent p-3" data-testid="sft-draft-panel" data-status={draft.status}>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Sparkles className="size-3.5 text-accent" />
        <span className="font-semibold">Draft by {model}</span>
        <Badge tone="info">not part of the conversation yet</Badge>
        {calls > 0 && <Badge tone="outline">{plural(calls, "tool call")} · not run</Badge>}
      </div>
      {draft.stale && (
        <Notice tone="warning">
          <span data-testid="sft-draft-stale">The conversation changed since this draft was asked for, so it answers something that is no longer there. Reject it and ask again.</span>
        </Notice>
      )}
      {editor ? (
        <TurnEditor
          draft={editor}
          onChange={(next) => setEditing({ id: draft.id, draft: next })}
          tools={tools}
          thinkingMode={trajectory.thinking_mode}
          fixedRole
          submitLabel="Accept with these changes"
          onSubmit={(payload) => accept.mutate(payload)}
          onCancel={() => setEditing(null)}
          busy={working}
          error={accept.error}
          note="The turn will say that it began as a model's draft and was changed by a person. What the model wrote is kept beside it."
        />
      ) : (
        <>
          <DraftTextView text={original} thinkingBy="drafted by the model" />
          {(draft.usage.unreadable_calls ?? 0) > 0 && (
            <p className="text-xs text-warning">{plural(draft.usage.unreadable_calls ?? 0, "tool call")} of the model could not be read and was left out.</p>
          )}
          <p className="text-xs text-muted" data-testid="sft-draft-notice">
            {drafting.notice}
          </p>
          {problem && !draft.stale && <p className="text-xs text-warning">{problem}</p>}
          {(accept.error || reject.error) != null && <InlineError error={accept.error ?? reject.error} />}
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="primary" loading={accept.isPending} disabled={working || !!problem} onClick={() => accept.mutate(undefined)}>
              <Check />
              {calls === 0 ? "Accept" : calls === 1 ? "Accept and run the call" : `Accept and run ${calls} calls`}
            </Button>
            <Button disabled={working || draft.stale} onClick={() => setEditing({ id: draft.id, draft: draftFromModel(original) })}>
              <Pencil />
              Edit before accepting
            </Button>
            <Button loading={reject.isPending} disabled={working} onClick={() => reject.mutate()}>
              <X />
              Reject
            </Button>
          </div>
        </>
      )}
    </div>
  );
}

const STATUS_TONES: Record<string, "success" | "info" | "warning" | "danger" | "neutral" | "outline"> = {
  accepted: "success",
  edited: "info",
  rejected: "warning",
  removed: "outline",
  failed: "danger",
  cancelled: "outline",
};

/** Every draft of a trajectory: what the model wrote beside what the author made of it. */
export function DraftHistory({ trajectoryId, open, onOpenChange }: { trajectoryId: string; open: boolean; onOpenChange: (open: boolean) => void }) {
  const drafts = useQuery<{ items: ModelDraft[] }>({ queryKey: ["sft-drafts", trajectoryId], queryFn: () => api(`/sft/trajectories/${trajectoryId}/drafts`), enabled: open, staleTime: 0 });
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Model drafts of this trajectory"
      description="What a model proposed, and what the author made of it. Both texts are kept. A rejected draft never entered the conversation, and none of its tool calls ran."
      size="xl"
      footer={<Button onClick={() => onOpenChange(false)}>Close</Button>}
    >
      {drafts.isLoading ? (
        <Loading />
      ) : drafts.error ? (
        <InlineError error={drafts.error} />
      ) : !drafts.data?.items.length ? (
        <Empty title="No drafts" description="No model was asked to draft a turn of this trajectory." />
      ) : (
        <ul className="flex flex-col gap-3" data-testid="sft-draft-history">
          {drafts.data.items.map((draft) => (
            <li key={draft.id} className="rounded-md border border-border p-3" data-status={draft.status}>
              <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
                <Badge tone={STATUS_TONES[draft.status] ?? "neutral"}>{DRAFT_STATUS_LABELS[draft.status] ?? draft.status}</Badge>
                <span className="font-medium">{draft.model_name}</span>
                <span className="text-muted">
                  asked by {draft.requested_by ?? "somebody"} · {dateTime(draft.created_at)}
                  {draft.usage.tokens_in != null ? ` · ${draft.usage.tokens_in} + ${draft.usage.tokens_out ?? 0} tokens` : ""}
                </span>
              </div>
              {draft.error && <p className="text-xs text-danger">{draft.error.message}</p>}
              {draft.reason && <p className="mb-2 text-xs text-muted">Reason: “{draft.reason}”</p>}
              {draft.original && (
                <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                  <div>
                    <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-subtle">What the model wrote</p>
                    <DraftTextView text={draft.original} />
                  </div>
                  <div>
                    <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-subtle">What became of it</p>
                    {draft.final ? (
                      <>
                        <DraftTextView text={draft.final} />
                        {draft.origin && (
                          <p className="mt-1.5 text-xs text-muted">
                            Reply: {ORIGIN_LABELS[draft.origin.reply] ?? draft.origin.reply}
                            {draft.origin.thinking ? ` · thinking: ${ORIGIN_LABELS[draft.origin.thinking] ?? draft.origin.thinking}` : ""}
                          </p>
                        )}
                      </>
                    ) : (
                      <p className="text-xs text-muted">{draft.status === "ready" ? "Not decided yet." : "Nothing: it is not in the conversation."}</p>
                    )}
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </Dialog>
  );
}
