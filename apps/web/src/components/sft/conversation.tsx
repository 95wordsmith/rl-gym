"use client";

import { ArrowDown, ArrowUp, CheckCircle2, CornerDownRight, Pencil, Tag, Trash2, XCircle } from "lucide-react";
import * as React from "react";

import { type Block, blocks, type CallWithResult, draftOf, labelOf, resultError, resultValue, type SftTaxonomy, type SftTool, type SftTrajectory, type SftTurn, tagsForRole, type TurnPayload } from "@/lib/sft";
import { cn } from "@/lib/utils";

import { Empty, JsonPanel } from "../common";
import { ConfirmDialog } from "../ui/overlay";
import { Badge, Button, Checkbox } from "../ui/primitives";
import { TurnEditor } from "./turn-editor";

export interface ConversationActions {
  change: (turnId: string, payload: TurnPayload) => Promise<unknown>;
  remove: (turnId: string) => Promise<unknown>;
  /** `after`: the turn to put it behind, or "start". */
  move: (turnId: string, after: string) => Promise<unknown>;
  acknowledge: (turnId: string) => Promise<unknown>;
  keep: (turnId: string, keep: boolean) => Promise<unknown>;
  /** The next new turn goes behind this one instead of to the end. */
  insertAfter: (turnId: string) => void;
  /** The safety tags of a turn, as a whole list. */
  tags: (turnId: string, tags: string[]) => Promise<unknown>;
}

/** What the review adds to a conversation: who may tag, and how many open remarks each turn has. */
const ReviewMarks = React.createContext<{ taggable: boolean; remarks: Record<string, number> }>({ taggable: false, remarks: {} });

/**
 * The safety tags of one turn: what is set, and for the author a list to tick. Only the tags that belong on
 * this kind of turn are offered; a tag the platform sets itself is neither offered nor removed here.
 */
function TurnTags({ turn, what, taxonomy, editable: writing, busy, actions }: { turn: SftTurn; what: string; taxonomy?: SftTaxonomy; editable: boolean; busy: boolean; actions: ConversationActions }) {
  const [open, setOpen] = React.useState(false);
  const review = React.useContext(ReviewMarks);
  // The author tags while writing; the reviewer who has taken the trajectory may change the tags, not the turns.
  const editable = writing || review.taggable;
  const remarks = review.remarks[turn.id] ?? 0;
  const offered = tagsForRole(taxonomy, turn.role);
  const own = (turn.tags ?? []).filter((tag) => offered.some((item) => item.id === tag));
  if (!taxonomy || (own.length === 0 && remarks === 0 && (!editable || offered.length === 0))) return null;
  return (
    <div className="flex flex-col gap-1.5" data-testid="sft-turn-tags">
      <div className="flex flex-wrap items-center gap-1.5">
        {own.map((tag) => (
          <Badge key={tag} tone="info" data-tag={tag}>
            {labelOf(taxonomy.turn_tags, tag)}
          </Badge>
        ))}
        {remarks > 0 && (
          <Badge tone="warning" data-testid="sft-turn-remarks">
            {remarks === 1 ? "1 open remark" : `${remarks} open remarks`}
          </Badge>
        )}
        {editable && (
          <button
            type="button"
            aria-expanded={open}
            aria-label={`Safety tags of ${what}`}
            className="inline-flex items-center gap-1 rounded px-1 py-0.5 text-[11px] text-subtle hover:bg-surface hover:text-foreground"
            onClick={() => setOpen(!open)}
          >
            <Tag className="size-3" />
            {own.length ? "Change tags" : "Tag"}
          </button>
        )}
      </div>
      {open && editable && (
        <div className="flex flex-col gap-1 rounded-md border border-border bg-surface p-2">
          {offered.map((item) => (
            <span key={item.id} className="flex flex-col">
              <Checkbox
                label={item.label}
                disabled={busy}
                checked={own.includes(item.id)}
                onChange={(on) => actions.tags(turn.id, on ? [...own, item.id] : own.filter((tag) => tag !== item.id))}
              />
              <span className="pl-[22px] text-[11px] text-subtle">{item.description}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

/** A call and what the platform wrote down as its result. The result has no input of any kind. */
function CallView({ item, taxonomy, editable, busy, actions }: { item: CallWithResult; taxonomy?: SftTaxonomy; editable: boolean; busy: boolean; actions: ConversationActions }) {
  const { call, result: turn } = item;
  const result = turn?.result;
  const failed = !!result && !result.ok;
  const changed = !!turn?.changed_by_replay;
  return (
    <div
      className={cn("rounded-md border bg-background text-xs", changed ? "border-warning" : failed ? "border-danger/40" : "border-border")}
      data-testid="sft-call"
      data-changed={changed || undefined}
      data-failed={failed || undefined}
    >
      <div className="flex min-w-0 flex-wrap items-center gap-2 px-2 py-1.5">
        {!result ? null : failed ? <XCircle className="size-3.5 shrink-0 text-danger" aria-label="failed" /> : <CheckCircle2 className="size-3.5 shrink-0 text-success" aria-label="ok" />}
        <span className="font-mono font-medium">{call.name}</span>
        {failed && <Badge tone="danger">{result?.error_code ?? "error"}</Badge>}
        {changed && <Badge tone="warning">changed after replay</Badge>}
        {turn?.kept_error && <Badge tone="violet">kept: error recovery</Badge>}
      </div>
      <div className="flex flex-col gap-2 border-t border-border p-2">
        <JsonPanel label="Arguments" value={call.arguments ?? {}} defaultOpen maxHeight={200} />
        {result ? (
          <JsonPanel label="Result (written by the platform)" value={resultValue(result)} defaultOpen tone={failed ? "danger" : undefined} maxHeight={280} />
        ) : (
          <p className="text-muted">Running…</p>
        )}
        {failed && <p className="text-danger">{resultError(result)}</p>}
        {turn && result && <TurnTags turn={turn} what={`the result of ${call.name}`} taxonomy={taxonomy} editable={editable} busy={busy} actions={actions} />}
        {changed && turn && (
          <div className="flex flex-col gap-2 rounded-md bg-warning-soft p-2" data-testid="sft-recheck">
            <p>This call ran again after an earlier turn changed, and it returned something else than before. Read the new result and check that the turns after it still fit.</p>
            {turn.previous_result && <JsonPanel label="Result before" value={resultValue(turn.previous_result)} maxHeight={220} />}
            {editable && (
              <div>
                <Button size="sm" disabled={busy} onClick={() => actions.acknowledge(turn.id)}>
                  I have checked this result
                </Button>
              </div>
            )}
          </div>
        )}
        {failed && editable && turn && (
          <div className="flex flex-wrap items-center gap-2">
            {turn.kept_error ? (
              <Button size="sm" disabled={busy} onClick={() => actions.keep(turn.id, false)}>
                Do not keep it as an example
              </Button>
            ) : (
              <Button size="sm" disabled={busy} onClick={() => actions.keep(turn.id, true)}>
                Keep as an example of recovering from an error
              </Button>
            )}
            <Button size="sm" disabled={busy} onClick={() => actions.remove(turn.id)}>
              Remove this call
            </Button>
            <span className="text-muted">Removing it runs the calls after it again.</span>
          </div>
        )}
      </div>
    </div>
  );
}

function BlockView({
  block,
  index,
  total,
  previousId,
  nextId,
  tools,
  taxonomy,
  thinkingMode,
  draftedBy,
  editable,
  busy,
  actions,
}: {
  block: Block;
  index: number;
  total: number;
  /** Where "move up" puts the turn: behind the turn two places up, or at the start. */
  previousId: string;
  nextId: string | null;
  tools: SftTool[];
  taxonomy?: SftTaxonomy;
  thinkingMode: boolean;
  /** The model whose draft this turn began as. */
  draftedBy?: string;
  editable: boolean;
  busy: boolean;
  actions: ConversationActions;
}) {
  const { turn } = block;
  const [draft, setDraft] = React.useState<ReturnType<typeof draftOf> | null>(null);
  const [error, setError] = React.useState<unknown>(null);
  const [confirmDelete, setConfirmDelete] = React.useState(false);
  const isUser = turn.role === "user";
  const laterCalls = block.calls.length > 0;

  const save = async (payload: TurnPayload) => {
    setError(null);
    try {
      await actions.change(turn.id, { content: payload.content, ...(payload.thinking !== undefined ? { thinking: payload.thinking } : {}), ...(isUser ? {} : { tool_calls: payload.tool_calls ?? [] }) } as TurnPayload);
      setDraft(null);
    } catch (failure) {
      setError(failure);
    }
  };

  return (
    <li id={`sft-turn-${turn.id}`} className="group flex scroll-mt-4 flex-col gap-1.5 rounded-md" data-testid="sft-turn" data-role={turn.role}>
      <div className="flex items-center gap-2 text-[11px] text-subtle">
        <span className="font-semibold uppercase tracking-wide">{isUser ? "User" : "Assistant"}</span>
        <span>turn {index + 1}</span>
        {turn.origin !== "human" && (
          <Badge tone="info" data-testid="sft-turn-origin" title={draftedBy ? `Began as a draft by ${draftedBy}. What the model wrote is kept under “model drafts”.` : undefined}>
            {turn.origin === "model_draft" ? "model draft" : "model draft, edited"}
            {draftedBy ? ` · ${draftedBy}` : ""}
          </Badge>
        )}
        {editable && !draft && (
          <span className="ml-auto flex items-center gap-0.5">
            <Button variant="ghost" size="icon" aria-label={`Edit turn ${index + 1}`} disabled={busy} onClick={() => setDraft(draftOf(turn))}>
              <Pencil />
            </Button>
            <Button variant="ghost" size="icon" aria-label={`Move turn ${index + 1} up`} disabled={busy || index === 0} onClick={() => actions.move(turn.id, previousId)}>
              <ArrowUp />
            </Button>
            <Button variant="ghost" size="icon" aria-label={`Move turn ${index + 1} down`} disabled={busy || !nextId} onClick={() => nextId && actions.move(turn.id, nextId)}>
              <ArrowDown />
            </Button>
            <Button variant="ghost" size="icon" aria-label={`Insert a turn after turn ${index + 1}`} disabled={busy || index === total - 1} onClick={() => actions.insertAfter(turn.id)}>
              <CornerDownRight />
            </Button>
            <Button variant="ghost" size="icon" aria-label={`Delete turn ${index + 1}`} disabled={busy} onClick={() => setConfirmDelete(true)}>
              <Trash2 />
            </Button>
          </span>
        )}
      </div>

      {draft ? (
        <div className="rounded-md border border-accent p-3">
          <TurnEditor
            draft={draft}
            onChange={setDraft}
            tools={tools}
            thinkingMode={thinkingMode}
            fixedRole
            submitLabel="Save the turn"
            onSubmit={save}
            onCancel={() => {
              setDraft(null);
              setError(null);
            }}
            busy={busy}
            error={error}
            note={isUser ? undefined : "When the calls change, every call after them runs again."}
          />
        </div>
      ) : (
        <>
          {!isUser && turn.thinking != null && (
            <div className="rounded-md border border-dashed border-border bg-surface px-3 py-2" data-testid="sft-thinking">
              <p className="mb-1 text-[11px] font-medium text-muted" data-testid="sft-thinking-origin">
                Thinking · written by {turn.thinking_origin === "human" || !turn.thinking_origin ? "a person" : turn.thinking_origin === "model_draft" ? "a model (draft)" : "a model, edited by a person"} · written as training data · not
                shown to the user
              </p>
              <p className="whitespace-pre-wrap break-words text-[13px] text-muted">{turn.thinking}</p>
            </div>
          )}
          {turn.content.trim() && (
            <div className={cn("whitespace-pre-wrap break-words rounded-lg px-3 py-2 text-[13px]", isUser ? "bg-accent-soft" : "border border-border bg-surface")} data-testid="sft-turn-text">
              {turn.content}
            </div>
          )}
          {block.calls.map((item) => (
            <CallView key={item.call.id} item={item} taxonomy={taxonomy} editable={editable} busy={busy} actions={actions} />
          ))}
          <TurnTags turn={turn} what={`turn ${index + 1}`} taxonomy={taxonomy} editable={editable} busy={busy} actions={actions} />
        </>
      )}

      <ConfirmDialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title={`Delete turn ${index + 1}?`}
        description={laterCalls ? "Its tool calls and their results go with it, and every call after it runs again on a fresh copy of the database." : "The turn is removed from the conversation."}
        confirmLabel="Delete the turn"
        danger
        loading={busy}
        onConfirm={async () => {
          await actions.remove(turn.id).catch(() => undefined);
          setConfirmDelete(false);
        }}
      />
    </li>
  );
}

/** The conversation as a model would read it: user turns, assistant turns, and the results of the calls. */
export function Conversation({ trajectory, tools, taxonomy, editable, busy, actions }: { trajectory: SftTrajectory; tools: SftTool[]; taxonomy?: SftTaxonomy; editable: boolean; busy: boolean; actions: ConversationActions }) {
  const list = blocks(trajectory.turns);
  const marks = React.useMemo(() => {
    const remarks: Record<string, number> = {};
    for (const comment of trajectory.review.comments) if (comment.turn_id && !comment.resolved) remarks[comment.turn_id] = (remarks[comment.turn_id] ?? 0) + 1;
    return { taggable: trajectory.review.can.tag, remarks };
  }, [trajectory.review]);
  if (list.length === 0)
    return <Empty className="py-8" title="No turns yet" description={editable ? "Start with what the user asks for." : "Nothing was written in this trajectory."} />;
  return (
    <ReviewMarks.Provider value={marks}>
    <ol className="flex flex-col gap-4" data-testid="sft-conversation">
      {list.map((block, index) => (
        <BlockView
          key={block.turn.id}
          block={block}
          index={index}
          total={list.length}
          previousId={index >= 2 ? list[index - 2].turn.id : "start"}
          nextId={list[index + 1]?.turn.id ?? null}
          tools={tools}
          taxonomy={taxonomy}
          thinkingMode={trajectory.thinking_mode}
          draftedBy={trajectory.drafting?.turns[block.turn.id]?.model_name}
          editable={editable}
          busy={busy}
          actions={actions}
        />
      ))}
    </ol>
    </ReviewMarks.Provider>
  );
}
