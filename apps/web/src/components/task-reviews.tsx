"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, CheckCircle2, CircleSlash, ClipboardCheck, Info, RotateCcw, Square, Trash2, XCircle } from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { toast } from "sonner";

import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import {
  checkCounts,
  compareReviews,
  describeFacts,
  describeJudgement,
  groupChecks,
  type Review,
  type ReviewCheck,
  reviewableRuns,
  reviewingModels,
  reviewState,
  type ReviewSummary,
  scoreTone,
  VERDICTS,
} from "@/lib/review";
import { cn, cost, dateTime, duration, num, plural, relativeTime, titleCase } from "@/lib/utils";

import { CodeBlock, Empty, ErrorState, InlineError, JsonPanel, KeyValue, Loading, Notice } from "./common";
import { ConfirmDialog, Dialog, Tooltip } from "./ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Field, Mono, Select, Textarea, type Tone } from "./ui/primitives";

const LAST_MODEL = "rlgym.review.model";
const isOpen = (review: Pick<ReviewSummary, "status"> | undefined) => review?.status === "queued" || review?.status === "running";

// ---------------------------------------------------------------------------------------------- small parts
function StateBadge({ review }: { review: Pick<ReviewSummary, "status" | "stage" | "verdict"> }) {
  const state = reviewState(review);
  return (
    <Badge tone={state.tone}>
      <span className={cn("size-1.5 rounded-full bg-current", state.live && "pulse-dot")} />
      {state.label}
    </Badge>
  );
}

/** The result of a task's latest review, for lists. */
export function LastReviewBadge({ taskId, review }: { taskId: string; review: { id: string; verdict: string; score: number | null; outdated: boolean } | null | undefined }) {
  if (!review) return <span className="text-subtle">—</span>;
  const verdict = VERDICTS[review.verdict] ?? { label: review.verdict, tone: "neutral" as Tone };
  return (
    <Tooltip content={review.outdated ? "The task or its gym has changed since this review." : undefined}>
      <Link href={`/tasks/${taskId}?tab=reviews`} className="inline-flex items-center gap-1.5">
        <Badge tone={review.outdated ? "outline" : verdict.tone}>{review.outdated ? "Out of date" : verdict.label}</Badge>
        {review.score !== null && !review.outdated && <span className="tabular text-xs text-muted">{review.score.toFixed(1)}</span>}
      </Link>
    </Tooltip>
  );
}

const FILL = { success: "bg-success", warning: "bg-warning", danger: "bg-danger" };

function ScoreMeter({ score }: { score: number }) {
  return (
    <span className="inline-flex shrink-0 items-center gap-2" role="img" aria-label={`${score} of 5`}>
      <span className="flex gap-0.5" aria-hidden>
        {[1, 2, 3, 4, 5].map((step) => (
          <span key={step} className={cn("h-2 w-3.5 rounded-sm", step <= score ? FILL[scoreTone(score)] : "bg-surface-2")} />
        ))}
      </span>
      <span className="tabular w-3 text-[13px] font-medium" aria-hidden>
        {score}
      </span>
    </span>
  );
}

const CHECK_LOOK: Record<ReviewCheck["status"], { icon: React.ElementType; color: string; word: string }> = {
  pass: { icon: CheckCircle2, color: "text-success", word: "Passed" },
  warn: { icon: AlertTriangle, color: "text-warning", word: "Look at this" },
  fail: { icon: XCircle, color: "text-danger", word: "Failed" },
  skip: { icon: CircleSlash, color: "text-subtle", word: "Not possible" },
  info: { icon: Info, color: "text-info", word: "For information" },
};

function CheckLine({ check }: { check: ReviewCheck }) {
  const { icon: Icon, color, word } = CHECK_LOOK[check.status];
  return (
    <li className="flex items-start gap-2.5 px-3.5 py-2" data-check={check.id} data-status={check.status}>
      <Icon className={cn("mt-0.5 size-4 shrink-0", color)} aria-label={word} />
      <div className="min-w-0 flex-1">
        <p className="font-medium">{check.label}</p>
        {check.detail && <p className="whitespace-pre-wrap break-words text-xs text-muted">{check.detail}</p>}
        {check.advice && check.status !== "pass" && (
          <p className="mt-1 break-words text-xs">
            <span className="font-medium">What to do:</span> {check.advice}
          </p>
        )}
        {check.data !== undefined && check.data !== null && check.status !== "pass" && (
          <div className="mt-1">
            <JsonPanel label="Details" value={check.data} />
          </div>
        )}
      </div>
    </li>
  );
}

const SEVERITY: Record<string, { tone: Tone; label: string }> = {
  high: { tone: "danger", label: "important" },
  medium: { tone: "warning", label: "should improve" },
  low: { tone: "neutral", label: "detail" },
};

function TextPanel({ label, text }: { label: string; text: string }) {
  const [open, setOpen] = React.useState(false);
  return (
    <details className="rounded-md border border-border" open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer px-2.5 py-1.5 text-xs font-medium">{label}</summary>
      {open && (
        <div className="border-t border-border p-2">
          <CodeBlock maxHeight={480}>{text}</CodeBlock>
        </div>
      )}
    </details>
  );
}

// ---------------------------------------------------------------------------------------------- starting one
interface Wish {
  model_id: string;
  run_id: string;
  focus: string;
}

function StartDialog({ taskId, runId, initial, onClose, onStarted }: { taskId: string; runId?: string; initial?: Partial<Wish>; onClose: () => void; onStarted: (review: Review) => void }) {
  const [wish, setWish] = React.useState<Wish>(() => ({
    model_id: initial?.model_id ?? window.localStorage.getItem(LAST_MODEL) ?? "",
    run_id: runId ?? initial?.run_id ?? "",
    focus: initial?.focus ?? "",
  }));
  const set = (change: Partial<Wish>) => setWish((current) => ({ ...current, ...change }));
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });
  const runs = useQuery({ queryKey: ["runs", { task_id: taskId }], queryFn: () => api("/runs", { params: { task_id: taskId, page_size: 20 } }) });
  const offered = reviewingModels(models.data?.items ?? []);
  // The remembered model may have been removed or switched off since.
  const model = offered.find((item) => item.id === wish.model_id);
  const finished = reviewableRuns(runs.data?.items ?? []);
  const run = finished.find((item) => item.id === wish.run_id);
  const start = useMutation({
    mutationFn: () => api<Review>(`/tasks/${taskId}/reviews`, { body: { model_id: model?.id ?? null, run_id: wish.run_id || null, focus: model ? wish.focus : "" } }),
    onSuccess: (review) => {
      window.localStorage.setItem(LAST_MODEL, model?.id ?? "");
      onStarted(review);
    },
  });
  const reads = `It reads the request, the system message, the golden solution, the verifiers${wish.run_id ? ", the changed rows and the run" : " and the changed rows"}.`;

  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={runId ? "Review this run and its task" : "Review this task"}
      description="Automatic checks try the task out on private copies of its database. A model can add its opinion. Neither changes the task."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" loading={start.isPending} disabled={models.isPending} onClick={() => start.mutate()}>
            <ClipboardCheck /> Start review
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <Field
          label="Reviewing model"
          hint={
            !model
              ? "Only the automatic checks: no model is asked and nothing is sent anywhere."
              : `${reads} ${model.provider === "ollama" ? "It runs on your own Ollama server." : "This text is sent to the model's provider and costs tokens."}`
          }
        >
          <Select value={model?.id ?? ""} onChange={(event) => set({ model_id: event.target.value })}>
            <option value="">None: automatic checks only</option>
            {offered.map((item) => (
              <option key={item.id} value={item.id}>
                {item.display_name} ({item.provider})
              </option>
            ))}
          </Select>
        </Field>
        {!runId && (
          <Field label="Look at a run as well" hint={finished.length ? "The review then also says whether that run got the verdict it deserved." : "Finished runs of this task appear here."}>
            <Select value={run ? wish.run_id : ""} disabled={finished.length === 0} onChange={(event) => set({ run_id: event.target.value })}>
              <option value="">No, only the task</option>
              {finished.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.model_display_name ?? item.model_label}: {item.success === true ? "solved" : item.success === false ? "not solved" : item.status.replaceAll("_", " ")}, {relativeTime(item.finished_at ?? item.created_at)}
                </option>
              ))}
            </Select>
          </Field>
        )}
        {model && run && run.model_id === model.id && <Notice tone="warning">This model also made the run. Another model judges it more independently.</Notice>}
        {model && (
          <Field label="Remark for the reviewer" hint="Optional. For example: Is the wording natural for a help desk?">
            <Textarea rows={2} maxLength={2000} value={wish.focus} onChange={(event) => set({ focus: event.target.value })} />
          </Field>
        )}
        {start.error && <InlineError error={start.error} />}
      </div>
    </Dialog>
  );
}

// ---------------------------------------------------------------------------------------------- the result
function Opinion({ review }: { review: Review }) {
  const answer = review.report?.answer;
  if (!answer) return null;
  return (
    <Card>
      <CardHeader
        title={`What ${review.model_display_name} thinks`}
        description="An opinion, not a proof: read the reasons and decide for yourself."
        actions={review.score !== null ? <span className="tabular whitespace-nowrap text-xs text-muted">average {review.score.toFixed(1)} of 5</span> : undefined}
      />
      <CardBody className="flex flex-col gap-3">
        <p className="whitespace-pre-wrap break-words">{answer.summary}</p>
        <ul className="flex flex-col divide-y divide-border rounded-md border border-border" aria-label="Scores">
          {answer.scores.map((score) => (
            <li key={score.id} className="flex flex-col gap-x-4 gap-y-0.5 px-3 py-1.5 @2xl:flex-row @2xl:items-baseline" data-score={score.id}>
              <span className="flex shrink-0 items-center justify-between gap-3 @2xl:w-72">
                <span className="font-medium">{score.label}</span>
                <ScoreMeter score={score.score} />
              </span>
              <span className="min-w-0 break-words text-xs text-muted">{score.reason}</span>
            </li>
          ))}
        </ul>
        {answer.missing.length > 0 && <Notice tone="warning">The model gave no score for: {answer.missing.join(", ")}.</Notice>}
        {answer.estimated_difficulty && (
          <p className="text-xs text-muted">
            The model would call this task <span className="font-medium text-foreground">{answer.estimated_difficulty}</span>
            {review.definition?.difficulty ? `; the task says ${review.definition.difficulty}` : ""}.
          </p>
        )}
        {answer.findings.length > 0 && (
          <div>
            <p className="mb-1.5 font-medium">Suggestions</p>
            <ol className="flex flex-col gap-2">
              {answer.findings.map((finding, index) => (
                <li key={index} className="rounded-md border border-border px-3 py-2">
                  <p className="flex flex-wrap items-center gap-1.5">
                    <Badge tone={SEVERITY[finding.severity]?.tone ?? "neutral"}>{SEVERITY[finding.severity]?.label ?? finding.severity}</Badge>
                    <Badge tone="outline">{titleCase(finding.area)}</Badge>
                  </p>
                  <p className="mt-1 break-words">{finding.problem}</p>
                  {finding.suggestion && (
                    <p className="mt-0.5 break-words text-xs text-muted">
                      <span className="font-medium">Suggestion:</span> {finding.suggestion}
                    </p>
                  )}
                </li>
              ))}
            </ol>
          </div>
        )}
      </CardBody>
    </Card>
  );
}

function headline(review: Review): string {
  if (review.verdict && VERDICTS[review.verdict]) return VERDICTS[review.verdict].meaning;
  if (review.status === "queued") return "Waiting for a free worker…";
  if (review.status === "running") return review.stage === "model" ? `${review.model_display_name} is reading the task…` : "Trying the task out on copies of its database…";
  return review.status === "cancelled" ? "This review was stopped." : "This review could not be finished.";
}

function Detail({ id, before, onAgain, onDeleted }: { id: string; before?: ReviewSummary; onAgain: (wish: Partial<Wish>) => void; onDeleted: () => void }) {
  const can = useCan();
  const queryClient = useQueryClient();
  const [deleting, setDeleting] = React.useState(false);
  const query = useQuery({ queryKey: ["review", id], queryFn: () => api<Review>(`/reviews/${id}`), refetchInterval: (state) => (isOpen(state.state.data) ? 1500 : false) });
  const review = query.data;
  const earlier = useQuery({ queryKey: ["review", before?.id], queryFn: () => api<Review>(`/reviews/${before!.id}`), enabled: !!before && review?.status === "completed" });
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["reviews", review?.task_id] });
    queryClient.invalidateQueries({ queryKey: ["tasks"] });
  };
  const stop = useMutation({
    mutationFn: () => api<Review>(`/reviews/${id}/cancel`, { method: "POST" }),
    onSuccess: (stopped) => {
      queryClient.setQueryData(["review", id], stopped);
      refresh();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const remove = useMutation({
    mutationFn: () => api(`/reviews/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      toast.success("Review deleted");
      refresh();
      onDeleted();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (query.error && !review) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (!review) return <Loading />;
  const open = isOpen(review);
  const report = review.report;
  const judgement = report?.answer?.run ? describeJudgement(report.answer.run) : null;
  const differences = earlier.data ? compareReviews(earlier.data.report, report) : [];
  const figures = describeFacts(report?.facts);

  return (
    <div className="flex min-w-0 flex-col gap-4" data-testid="review-detail" data-status={review.status} data-verdict={review.verdict ?? ""}>
      <Card>
        <CardBody className="flex flex-col gap-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 flex-1 basis-72">
              <p className="flex flex-wrap items-center gap-2">
                <StateBadge review={review} />
                <span className="font-medium">{headline(review)}</span>
              </p>
              <p className="mt-1 text-xs text-muted">
                {review.model_display_name ? `Checks and the opinion of ${review.model_display_name}` : "Automatic checks only"} · {dateTime(review.created_at)}
                {review.created_by_name && ` · ${review.created_by_name}`}
                {review.run && (
                  <>
                    {" · with "}
                    <Link href={`/runs/${review.run.id}`} className="text-accent hover:underline">
                      a run of {review.run.model_display_name ?? "a model"}
                    </Link>
                  </>
                )}
              </p>
            </div>
            {can.write && (
              <div className="flex flex-wrap items-center gap-2">
                {open && review.can_change && (
                  <Button size="sm" loading={stop.isPending} onClick={() => stop.mutate()}>
                    <Square /> Stop
                  </Button>
                )}
                {!open && (
                  <Button size="sm" onClick={() => onAgain({ model_id: review.model_id ?? "", run_id: review.run_id ?? "", focus: review.focus })}>
                    <RotateCcw /> Review again
                  </Button>
                )}
                {!open && review.can_change && (
                  <Button size="sm" variant="ghost" aria-label="Delete this review" title="Delete this review" onClick={() => setDeleting(true)}>
                    <Trash2 />
                  </Button>
                )}
              </div>
            )}
          </div>
          {review.outdated && <Notice tone="warning">The task or its gym has changed since this review. It says nothing about the present version; review the task again.</Notice>}
          {review.error && <InlineError error={review.error.message} />}
          {(report?.reasons?.length ?? 0) > 0 && (
            <ul className="flex list-disc flex-col gap-1 pl-5" aria-label="Reasons">
              {report!.reasons!.map((reason, index) => (
                <li key={index} className="break-words">
                  {reason}
                </li>
              ))}
            </ul>
          )}
          {review.focus && (
            <p className="text-xs text-muted">
              <span className="font-medium">Remark for the reviewer:</span> {review.focus}
            </p>
          )}
        </CardBody>
      </Card>

      {differences.length > 0 && (
        <Card>
          <CardHeader title="Compared with the review before" description={`From ${dateTime(before!.created_at)}`} />
          <ul className="divide-y divide-border" aria-label="Differences">
            {differences.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-x-2 gap-y-0.5 px-3.5 py-1.5">
                <span className="min-w-0 flex-1 basis-60">{item.label}</span>
                <span className="flex items-center gap-1.5 text-xs text-muted">
                  {item.before} <ArrowRight className="size-3" aria-label="now" /> <Badge tone={item.better ? "success" : "warning"}>{item.after}</Badge>
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {judgement && (
        <Card>
          <CardHeader title="The run" />
          <CardBody>
            <p className="flex flex-wrap items-center gap-2">
              <Badge tone={judgement.tone}>{judgement.label}</Badge>
              {judgement.cause && <span className="text-xs text-muted">What was behind it: {judgement.cause}</span>}
            </p>
            {report!.answer!.run!.explanation && <p className="mt-1.5 break-words">{report!.answer!.run!.explanation}</p>}
          </CardBody>
        </Card>
      )}

      <Opinion review={review} />

      {report?.checks ? (
        <Card>
          <CardHeader title="Automatic checks" description={`Tried out by the platform, without a model: ${checkCounts(review.checks)}.`} />
          <div data-testid="review-checks">
            {groupChecks(report.checks).map((group) => (
              <section key={group.id} aria-label={group.title}>
                <h3 className="border-y border-border bg-surface px-3.5 py-1 text-xs font-medium text-muted">{group.title}</h3>
                <ul className="divide-y divide-border">
                  {group.checks.map((check) => (
                    <CheckLine key={check.id} check={check} />
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </Card>
      ) : (
        open && <Loading label="The checks take a few seconds…" />
      )}

      {figures.length > 0 && (
        <Card>
          <CardHeader title="Figures" />
          <CardBody>
            <KeyValue
              columns={3}
              items={[
                ...figures,
                ["Duration of the review", duration(review.duration_ms)],
                ...(review.model_display_name
                  ? ([
                      ["Tokens of the reviewer", `${num(review.tokens_in)} in · ${num(review.tokens_out)} out`],
                      ["Estimated cost", cost(review.estimated_cost)],
                    ] as Array<[string, React.ReactNode]>)
                  : []),
                ["Review id", <Mono key="id">{review.id}</Mono>],
              ]}
            />
          </CardBody>
        </Card>
      )}

      <div className="flex flex-col gap-1.5">
        {review.shown && (
          <>
            <TextPanel label="What the reviewer was told to do" text={review.shown.system} />
            <TextPanel label="What the reviewer was shown" text={review.shown.material} />
          </>
        )}
        {review.definition && <JsonPanel label="The version of the task that was reviewed (JSON)" value={review.definition} maxHeight={480} />}
      </div>

      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title="Delete this review?"
        description="It disappears from the history of this task for everyone. The task and its runs stay as they are. This cannot be undone."
        confirmLabel="Delete review"
        danger
        loading={remove.isPending}
        onConfirm={() => remove.mutate()}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------------------------- the module
/** The reviews of a task, or of one run: the history, the chosen review, and a way to start another. */
export function TaskReviews({ taskId, runId, initialReview, starting, onStarting }: { taskId: string; runId?: string; initialReview?: string | null; starting: boolean; onStarting: (open: boolean) => void }) {
  const can = useCan();
  const queryClient = useQueryClient();
  const [chosen, setChosen] = React.useState<string | null>(initialReview ?? null);
  const [again, setAgain] = React.useState<Partial<Wish> | undefined>();
  const history = useQuery({
    queryKey: ["reviews", taskId, runId ?? null],
    queryFn: () => api<{ items: ReviewSummary[] }>(`/tasks/${taskId}/reviews`, { params: { run_id: runId } }),
    refetchInterval: (state) => (state.state.data?.items.some(isOpen) ? 1500 : false),
  });
  const working = !!history.data?.items.some(isOpen);
  const wasWorking = React.useRef(false);
  React.useEffect(() => {
    // The task list shows the latest result.
    if (wasWorking.current && !working) queryClient.invalidateQueries({ queryKey: ["tasks"] });
    wasWorking.current = working;
  }, [working, queryClient]);

  if (history.error && !history.data) return <ErrorState error={history.error} onRetry={() => history.refetch()} />;
  if (!history.data) return <Loading />;
  const items = history.data.items;
  const current = items.find((item) => item.id === chosen) ?? items[0];
  // Only a review of the same thing can be compared: the task alone, or the same run.
  const before = current && items.find((item) => item.id < current.id && item.status === "completed" && item.run_id === current.run_id);
  const close = () => {
    setAgain(undefined);
    onStarting(false);
  };

  return (
    <div className="@container">
      {items.length === 0 ? (
        <Card>
          <Empty
            icon={<ClipboardCheck className="size-5" />}
            title={runId ? "This run has not been reviewed" : "This task has not been reviewed"}
            description={
              runId
                ? "A review tells you whether the run got the verdict it deserved, and whether the request or the verifiers were to blame for a failure."
                : "A review tries the task out, looks for unclear requests, weak verifiers and tight limits, and can ask a model of your choice for its opinion. It is optional and changes nothing."
            }
            action={
              can.write && (
                <Button size="sm" variant="primary" onClick={() => onStarting(true)}>
                  <ClipboardCheck /> Start a review
                </Button>
              )
            }
          />
        </Card>
      ) : (
        <div className="grid items-start gap-4 @3xl:grid-cols-[17rem_minmax(0,1fr)]">
          <Card className="min-w-0">
            <CardHeader
              title="History"
              description={plural(items.length, "review")}
              actions={
                can.write && (
                  <Button size="sm" variant="primary" onClick={() => onStarting(true)}>
                    <ClipboardCheck /> New review
                  </Button>
                )
              }
            />
            <ol className="scroll-thin max-h-60 divide-y divide-border overflow-y-auto @3xl:max-h-[70vh]" aria-label="Reviews" data-testid="review-history">
              {items.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    aria-current={item.id === current?.id}
                    onClick={() => setChosen(item.id)}
                    className={cn("flex w-full flex-col gap-1 px-3.5 py-2 text-left hover:bg-surface", item.id === current?.id && "bg-surface-2")}
                  >
                    <span className="flex flex-wrap items-center gap-1.5">
                      <StateBadge review={item} />
                      {item.score !== null && <span className="tabular text-xs font-medium">{item.score.toFixed(1)}</span>}
                      {item.run_id && !runId && <Badge tone="outline">with a run</Badge>}
                      {item.outdated && <Badge tone="outline">out of date</Badge>}
                    </span>
                    <span className="max-w-full truncate text-xs">{item.model_display_name || "Automatic checks only"}</span>
                    <span className="max-w-full truncate text-xs text-muted">
                      {relativeTime(item.created_at)}
                      {item.created_by_name && ` · ${item.created_by_name}`}
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          </Card>
          {current && (
            <Detail
              key={current.id}
              id={current.id}
              before={before}
              onAgain={(wish) => {
                setAgain(wish);
                onStarting(true);
              }}
              onDeleted={() => setChosen(null)}
            />
          )}
        </div>
      )}

      {starting && (
        <StartDialog
          taskId={taskId}
          runId={runId}
          initial={again}
          onClose={close}
          onStarted={(review) => {
            queryClient.setQueryData(["review", review.id], review);
            queryClient.invalidateQueries({ queryKey: ["reviews", taskId] });
            setChosen(review.id);
            close();
          }}
        />
      )}
    </div>
  );
}
