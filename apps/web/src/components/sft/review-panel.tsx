"use client";

import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, CornerUpLeft, MessageSquarePlus, Trash2, XCircle } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { api, ApiError, errorMessage } from "@/lib/api";
import { useDebounced } from "@/lib/hooks";
import {
  commentPlace,
  commentTargets,
  type Decision,
  decisionProblems,
  DECISIONS,
  type ReviewForm,
  reviewFormOf,
  reviewScores,
  type SftComment,
  type SftReport,
  type SftReview,
  type SftTrajectory,
} from "@/lib/sft";
import { cn, dateTime } from "@/lib/utils";

import { InlineError, Notice } from "../common";
import { ConfirmDialog } from "../ui/overlay";
import { Badge, Button, Checkbox, Field, Input, Select, Textarea } from "../ui/primitives";
import { ModelReview } from "./model-review";

/** One decision that was taken: who, what, why. */
function DecisionCard({ review, trajectory }: { review: SftReview; trajectory: SftTrajectory }) {
  const known = DECISIONS[review.state as Decision];
  return (
    <li className="rounded-md border border-border px-3 py-2 text-xs" data-testid="sft-review-decision" data-decision={review.state}>
      <p className="flex flex-wrap items-center gap-1.5">
        <Badge tone={known?.tone ?? "neutral"}>{known?.done ?? review.state}</Badge>
        <span className="text-muted">
          version {review.version} · {review.reviewer ?? "somebody"} · {dateTime(review.decided_at)}
        </span>
        {review.self_reviewed && <Badge tone="orange">self-reviewed</Badge>}
        {review.tags && <Badge tone="outline">tags {review.tags}</Badge>}
      </p>
      {review.reasons.length > 0 && (
        <p className="mt-1.5 flex flex-wrap gap-1">
          {review.reasons.map((reason) => (
            <Badge key={reason.id} tone="warning">
              {reason.label}
            </Badge>
          ))}
        </p>
      )}
      {review.note && <p className="mt-1.5 whitespace-pre-wrap break-words text-[13px] text-foreground">{review.note}</p>}
      {Object.keys(review.scores).length > 0 && (
        <p className="mt-1.5 text-muted">
          {trajectory.review.rubric
            .filter((item) => item.id in review.scores)
            .map((item) => `${item.label}: ${review.scores[item.id]}/${item.max_score}`)
            .join(" · ")}
        </p>
      )}
    </li>
  );
}

function Remarks({ trajectory, onSaved, onJump }: { trajectory: SftTrajectory; onSaved: (next: SftTrajectory) => void; onJump: (turnId: string) => void }) {
  const review = trajectory.review;
  const [target, setTarget] = React.useState("");
  const [text, setText] = React.useState("");
  const targets = React.useMemo(() => commentTargets(trajectory.turns), [trajectory.turns]);
  const add = useMutation({
    mutationFn: () => api<SftTrajectory>(`/sft/trajectories/${trajectory.id}/comments`, { body: { turn_id: target || null, text } }),
    onSuccess: (next) => {
      onSaved(next);
      setText("");
    },
  });
  const change = useMutation({
    mutationFn: (request: { comment: SftComment; resolved: boolean }) => api<SftTrajectory>(`/sft/comments/${request.comment.id}`, { method: "PATCH", body: { resolved: request.resolved } }),
    onSuccess: onSaved,
    onError: (error) => toast.error(errorMessage(error)),
  });
  const remove = useMutation({
    mutationFn: async (comment: SftComment) => {
      await api(`/sft/comments/${comment.id}`, { method: "DELETE" });
      return api<SftTrajectory>(`/sft/trajectories/${trajectory.id}`);
    },
    onSuccess: onSaved,
    onError: (error) => toast.error(errorMessage(error)),
  });
  const open = review.comments.filter((comment) => !comment.resolved).length;

  return (
    <section className="flex flex-col gap-2" data-testid="sft-remarks">
      <h3 className="text-[13px] font-semibold">
        Remarks {review.comments.length > 0 && <span className="font-normal text-muted">· {open} open of {review.comments.length}</span>}
      </h3>
      {review.comments.length === 0 && <p className="text-xs text-muted">{review.can.comment ? "No remark yet. A remark points at a turn, a tool result, or the whole conversation." : "The reviewer wrote no remarks."}</p>}
      <ul className="flex flex-col gap-2">
        {review.comments.map((comment) => (
          <li key={comment.id} className={cn("rounded-md border border-border px-3 py-2 text-xs", comment.resolved && "opacity-70")} data-testid="sft-remark" data-resolved={comment.resolved}>
            <p className="flex flex-wrap items-center gap-1.5">
              {comment.turn_id && !comment.turn_gone ? (
                <button type="button" className="font-medium underline" onClick={() => onJump(comment.turn_id as string)}>
                  {commentPlace(comment)}
                </button>
              ) : (
                <span className="font-medium">{commentPlace(comment)}</span>
              )}
              <span className="text-muted">
                · {comment.author ?? "somebody"} · on version {comment.version}
              </span>
              {comment.resolved && <Badge tone="success">dealt with{comment.resolved_by ? ` by ${comment.resolved_by}` : ""}</Badge>}
            </p>
            <p className="mt-1 whitespace-pre-wrap break-words text-[13px]">{comment.text}</p>
            {(comment.can_resolve || comment.can_change) && (
              <p className="mt-1.5 flex gap-2">
                {comment.can_resolve && (
                  <Button size="sm" disabled={change.isPending} onClick={() => change.mutate({ comment, resolved: !comment.resolved })}>
                    {comment.resolved ? "Open it again" : "Mark as dealt with"}
                  </Button>
                )}
                {comment.can_change && (
                  <Button size="sm" variant="ghost" aria-label="Delete this remark" disabled={remove.isPending} onClick={() => remove.mutate(comment)}>
                    <Trash2 />
                  </Button>
                )}
              </p>
            )}
          </li>
        ))}
      </ul>
      {review.can.comment && (
        <div className="flex flex-col gap-2 rounded-md border border-dashed border-border p-2.5">
          <Field label="A remark about">
            <Select aria-label="A remark about" value={target} onChange={(event) => setTarget(event.target.value)}>
              <option value="">The whole conversation</option>
              {targets.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </Select>
          </Field>
          <Textarea aria-label="Remark" rows={3} placeholder="What should change here, and why?" value={text} maxLength={5000} onChange={(event) => setText(event.target.value)} />
          {add.error && <InlineError error={add.error} />}
          <div>
            <Button size="sm" disabled={!text.trim()} loading={add.isPending} onClick={() => add.mutate()}>
              <MessageSquarePlus />
              Add the remark
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}

/** The form of the reviewer who has taken the trajectory: scores, reasons, a note, and the three decisions. */
function DecisionForm({ trajectory, onSaved, onReport }: { trajectory: SftTrajectory; onSaved: (next: SftTrajectory) => void; onReport: (report: SftReport) => void }) {
  const review = trajectory.review;
  const url = `/sft/trajectories/${trajectory.id}`;
  const [form, setForm] = React.useState<ReviewForm>(() => reviewFormOf(review.open));
  const [asking, setAsking] = React.useState<Decision | null>(null);
  const [refused, setRefused] = React.useState<string[]>([]);
  const set = (patch: Partial<ReviewForm>) => {
    setForm((current) => ({ ...current, ...patch }));
    setRefused([]); // what was missing a moment ago may be there now
  };
  const { scores, problems: scoreProblems } = reviewScores(review.rubric, form);

  // What is filled in is kept on the server a moment after the typing stops, so a closed page loses nothing.
  const pending = useDebounced(form, 800);
  const lastSaved = React.useRef(JSON.stringify(reviewFormOf(review.open)));
  React.useEffect(() => {
    const text = JSON.stringify(pending);
    if (text === lastSaved.current) return;
    const numbers = reviewScores(review.rubric, pending);
    if (numbers.problems.length) return;
    lastSaved.current = text;
    api(`${url}/review`, { method: "PUT", body: { scores: numbers.scores, reasons: pending.reasons, note: pending.note } }).catch(() => undefined);
  }, [pending, review.rubric, url]);

  const decide = useMutation({
    mutationFn: (decision: Decision) =>
      api<SftTrajectory>(`${url}/review/decision`, { body: { decision, scores, reasons: decision === "approved" ? [] : form.reasons, note: form.note, revision: trajectory.revision } }),
    onSuccess: (next, decision) => {
      onSaved(next);
      toast.success(`${DECISIONS[decision].done} as version ${next.version}`);
    },
    onError: (error) => {
      // An approval that was refused because a check fails with the reviewer's tags: show that report.
      if (error instanceof ApiError && error.details?.report) onReport(error.details.report);
    },
    onSettled: () => setAsking(null),
  });
  const release = useMutation({
    mutationFn: () => api<SftTrajectory>(`${url}/review/release`, { method: "POST" }),
    onSuccess: onSaved,
    onError: (error) => toast.error(errorMessage(error)),
  });
  /** What is missing is said beside the buttons; the question is asked only when the decision can be sent. */
  const ask = (decision: Decision) => {
    const problems = decisionProblems(decision, review.rubric, form);
    decide.reset();
    setRefused(problems);
    if (problems.length === 0) setAsking(decision);
  };
  const own = trajectory.mine;

  return (
    <section className="flex flex-col gap-3" data-testid="sft-review-form">
      <h3 className="text-[13px] font-semibold">Your review</h3>
      {own && (
        <Notice tone="warning">
          <span data-testid="sft-self-review">You wrote this trajectory. This project is in solo mode, so you may review it; an approval is marked “self-reviewed” in the export.</span>
        </Notice>
      )}
      {review.rubric.length > 0 ? (
        <div className="flex flex-col gap-2">
          {review.rubric.map((item) => (
            <Field key={item.id} label={`${item.label} (0–${item.max_score})`} hint={item.description || undefined}>
              <Input
                aria-label={`Score: ${item.label}`}
                type="number"
                min={0}
                max={item.max_score}
                className="w-24"
                value={form.scores[item.id] ?? ""}
                onChange={(event) => set({ scores: { ...form.scores, [item.id]: event.target.value } })}
              />
            </Field>
          ))}
        </div>
      ) : (
        <p className="text-xs text-muted">This project has no rubric, so there is nothing to score. A rubric is written on the project&apos;s page.</p>
      )}
      <fieldset className="flex flex-col gap-1" data-testid="sft-review-reasons">
        <legend className="mb-1 text-xs font-medium text-muted">Reasons, when it is returned or rejected</legend>
        {review.reasons.map((reason) => (
          <span key={reason.id} title={reason.description}>
            <Checkbox
              checked={form.reasons.includes(reason.id)}
              onChange={(checked) => set({ reasons: checked ? [...form.reasons, reason.id] : form.reasons.filter((id) => id !== reason.id) })}
              label={reason.label}
            />
          </span>
        ))}
      </fieldset>
      <Field label="Note" hint="For returning or rejecting: what has to change. The author reads it.">
        <Textarea aria-label="Review note" rows={4} value={form.note} maxLength={5000} onChange={(event) => set({ note: event.target.value })} />
      </Field>
      {(refused.length > 0 || scoreProblems.length > 0) && (
        <p className="text-xs text-danger" data-testid="sft-review-problems">
          {(refused.length > 0 ? refused : scoreProblems).join(" ")}
        </p>
      )}
      {decide.error != null && <InlineError error={decide.error} />}
      <div className="flex flex-wrap gap-2">
        <Button variant="primary" disabled={decide.isPending} onClick={() => ask("approved")}>
          <CheckCircle2 />
          Approve
        </Button>
        <Button disabled={decide.isPending} onClick={() => ask("returned")}>
          <CornerUpLeft />
          Return to the author
        </Button>
        <Button disabled={decide.isPending} onClick={() => ask("rejected")}>
          <XCircle />
          Reject
        </Button>
        <Button variant="ghost" loading={release.isPending} disabled={decide.isPending} onClick={() => release.mutate()}>
          Give back to the queue
        </Button>
      </div>
      <p className="text-[11px] text-subtle">
        Approving confirms the safety tags as they stand on the Safety tab; change them there first if they are wrong. Every decision freezes the trajectory as a version of its own.
      </p>

      <ConfirmDialog
        open={asking !== null}
        onOpenChange={(open) => !open && setAsking(null)}
        title={asking === "approved" ? "Approve this trajectory?" : asking === "returned" ? "Return this trajectory to its author?" : "Reject this trajectory?"}
        description={
          asking === "approved"
            ? `It becomes training data${own ? ", marked as self-reviewed" : ""}. It cannot be changed afterwards.`
            : asking === "returned"
              ? "The author gets it back with your reasons, your note and your remarks, and can hand it in again."
              : "A rejected trajectory is final: it cannot be changed or handed in again."
        }
        confirmLabel={asking ? DECISIONS[asking].label : "Decide"}
        danger={asking === "rejected"}
        loading={decide.isPending}
        onConfirm={() => asking && decide.mutate(asking)}
      />
    </section>
  );
}

/**
 * The review of a trajectory. A reviewer takes it, writes remarks, scores it and decides; its author reads the
 * decision and the remarks and marks them as dealt with while fixing it. Nobody approves their own work, unless
 * the project is in solo mode or they are an administrator. A model can be asked for an opinion; it decides nothing.
 */
export function ReviewPanel({
  trajectory,
  onSaved,
  onJump,
  onReport,
}: {
  trajectory: SftTrajectory;
  onSaved: (next: SftTrajectory) => void;
  onJump: (turnId: string) => void;
  onReport: (report: SftReport) => void;
}) {
  const review = trajectory.review;
  const start = useMutation({
    mutationFn: () => api<SftTrajectory>(`/sft/trajectories/${trajectory.id}/review/start`, { body: { revision: trajectory.revision } }),
    onSuccess: onSaved,
  });
  const release = useMutation({
    mutationFn: () => api<SftTrajectory>(`/sft/trajectories/${trajectory.id}/review/release`, { method: "POST" }),
    onSuccess: onSaved,
    onError: (error) => toast.error(errorMessage(error)),
  });
  const state = trajectory.state;
  const last = review.history[0];

  return (
    <div className="flex flex-col gap-4" data-testid="sft-review">
      <div className="text-xs" data-testid="sft-review-status">
        {state === "draft" && <p className="text-muted">{trajectory.version > 0 ? "Taken back by its author. It is reviewed once it is handed in again." : "Not handed in yet. A reviewer sees it once it is."}</p>}
        {state === "submitted" && (
          <p>
            Handed in {dateTime(trajectory.submitted_at)} as version {trajectory.version}. <span className="text-muted">Waiting for a reviewer.</span>
          </p>
        )}
        {state === "in_review" && review.open && (
          <p>
            {review.open.mine ? "You are reviewing this trajectory" : `${review.open.reviewer ?? "Somebody"} is reviewing this trajectory`}{" "}
            <span className="text-muted">since {dateTime(review.open.started_at)}.</span>
          </p>
        )}
        {state === "returned" && <p>{trajectory.mine ? "Returned to you. Fix what the reviewer names, then hand it in again." : "Returned to its author."}</p>}
        {state === "approved" && <p>Approved{last?.self_reviewed ? " by its author (self-reviewed)" : ""}. It can be part of a dataset and cannot be changed.</p>}
        {state === "rejected" && <p>Rejected. It is kept for the record and cannot be changed or handed in again.</p>}
      </div>

      {state === "submitted" &&
        (review.can.start ? (
          <div className="flex flex-col gap-2">
            {start.error != null && <InlineError error={start.error} />}
            <div>
              <Button variant="primary" loading={start.isPending} onClick={() => start.mutate()}>
                Take it for review
              </Button>
            </div>
            <p className="text-[11px] text-subtle">
              Taking it shows you the database behind the conversation (Hidden state tab), lets you remark on turns and change the safety tags, and keeps others from reviewing it at the same time.
            </p>
          </div>
        ) : review.blocked && review.blocked.code !== "NOT_A_REVIEWER" ? (
          <Notice>
            <span data-testid="sft-review-blocked">{review.blocked.message}</span>
          </Notice>
        ) : null)}

      {state === "in_review" && review.open && !review.open.mine && review.can.release && (
        <div>
          <Button size="sm" loading={release.isPending} onClick={() => release.mutate()}>
            Give it back to the queue
          </Button>
          <p className="mt-1 text-[11px] text-subtle">As an administrator you can free a trajectory somebody took and left.</p>
        </div>
      )}

      {state !== "draft" && <ModelReview trajectory={trajectory} />}

      {review.can.decide && <DecisionForm key={review.open?.id} trajectory={trajectory} onSaved={onSaved} onReport={onReport} />}
      {state === "in_review" && review.open?.mine && !review.can.decide && review.blocked && <Notice tone="warning">{review.blocked.message}</Notice>}

      {(review.comments.length > 0 || review.can.comment) && <Remarks trajectory={trajectory} onSaved={onSaved} onJump={onJump} />}

      {review.history.length > 0 && (
        <section className="flex flex-col gap-2">
          <h3 className="text-[13px] font-semibold">Decisions</h3>
          <ul className="flex flex-col gap-2">
            {review.history.map((item) => (
              <DecisionCard key={item.id} review={item} trajectory={trajectory} />
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
