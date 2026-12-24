"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronRight, Pencil, RotateCcw, Send, Settings2, Trash2, Undo2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { InlineError, KeyValue, Notice, PageHeader, QueryState } from "@/components/common";
import { Markdown } from "@/components/markdown";
import { ChecksPanel } from "@/components/sft/checks-panel";
import { Conversation, type ConversationActions } from "@/components/sft/conversation";
import { DraftHistory, DraftPanel } from "@/components/sft/draft-panel";
import { ExportPanel } from "@/components/sft/export-panel";
import { HiddenState } from "@/components/sft/hidden-state";
import { ReviewPanel } from "@/components/sft/review-panel";
import { SafetyPanel, useTaxonomy } from "@/components/sft/safety-panel";
import { SftSettingsForm } from "@/components/sft/settings-form";
import { StateBadge } from "@/components/sft/trajectory-table";
import { TurnEditor } from "@/components/sft/turn-editor";
import { ToolSchema } from "@/components/tool-schema";
import { ConfirmDialog, Dialog, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, Input } from "@/components/ui/primitives";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useDebounced, useCan } from "@/lib/hooks";
import { blocks, type Draft, emptyDraft, isEmptyDraft, openPoints, reportIsCurrent, restoreDraft, type SftReport, type SftSettings, type SftTool, type SftTrajectory, timeSpent, type TurnPayload } from "@/lib/sft";
import { cn, dateTime, plural } from "@/lib/utils";

function ToolList({ tools }: { tools: SftTool[] }) {
  const [open, setOpen] = React.useState<string | null>(null);
  const [search, setSearch] = React.useState("");
  const visible = tools.filter((tool) => `${tool.name} ${tool.description}`.toLowerCase().includes(search.toLowerCase()));
  return (
    <div className="flex flex-col gap-2" data-testid="sft-tools">
      <Input aria-label="Search tools" placeholder={`Search ${tools.length} tools`} value={search} onChange={(event) => setSearch(event.target.value)} />
      <ul className="flex flex-col gap-1">
        {visible.map((tool) => (
          <li key={tool.name} className="rounded-md border border-border">
            <button type="button" aria-expanded={open === tool.name} onClick={() => setOpen(open === tool.name ? null : tool.name)} className="flex w-full items-center gap-2 px-2 py-1.5 text-left text-xs">
              <ChevronRight className={cn("size-3.5 shrink-0 text-muted transition-transform", open === tool.name && "rotate-90")} />
              <span className="font-mono font-medium">{tool.name}</span>
              {!tool.read_only && <Badge tone="warning">changes data</Badge>}
            </button>
            {open === tool.name && (
              <div className="border-t border-border p-2">
                <p className="mb-2 text-xs text-muted">{tool.description}</p>
                <ToolSchema tool={tool} />
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Workspace({ trajectory }: { trajectory: SftTrajectory }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const can = useCan();
  const id = trajectory.id;
  const url = `/sft/trajectories/${id}`;
  const editable = trajectory.can_edit;
  const tools = React.useMemo(() => trajectory.tools ?? [], [trajectory.tools]);
  const [draft, setDraft] = React.useState<Draft>(() => restoreDraft(trajectory.composer, emptyDraft(trajectory.turns.length ? "assistant" : "user")));
  const [insertAfter, setInsertAfter] = React.useState<string | null>(null);
  const [title, setTitle] = React.useState<string | null>(null);
  const [settings, setSettings] = React.useState<SftSettings | null>(null);
  const [confirm, setConfirm] = React.useState<"delete" | "replay" | "submit" | null>(null);
  const review = trajectory.review;
  const openRemarks = review.comments.filter((comment) => !comment.resolved).length;
  /** The Review tab exists once there is something to review. A reviewer, and an author who got it back, start there. */
  const reviewable = trajectory.version > 0 || trajectory.state !== "draft";
  // Until somebody chooses a tab, the page chooses: what is shown first may be an older copy that is being
  // loaded again, so the choice follows the trajectory instead of being made once.
  const [chosen, setTab] = React.useState<string | null>(null);
  const tab = chosen ?? (reviewable && (review.can.start || review.open?.mine || (trajectory.state === "returned" && trajectory.mine)) ? "review" : "guidelines");
  /** check id → why the author hands in despite its warning. */
  const [reasons, setReasons] = React.useState<Record<string, string>>({});
  const [showSystem, setShowSystem] = React.useState(false);
  const [showDrafts, setShowDrafts] = React.useState(false);
  const [saved, setSaved] = React.useState<"saved" | "saving" | "failed">("saved");

  /** Every change answers with the trajectory as it is now; the instructions and tools come with a full read only. */
  const store = React.useCallback(
    (next: SftTrajectory) => {
      queryClient.setQueryData<SftTrajectory>(["sft-trajectory", id], (current) => ({ ...next, tools: next.tools ?? current?.tools, system_message: next.system_message ?? current?.system_message }));
      queryClient.invalidateQueries({ queryKey: ["sft-trajectories"] });
    },
    [queryClient, id],
  );
  const change = useMutation({
    mutationFn: (request: { path: string; method?: "POST" | "PATCH" | "PUT" | "DELETE"; body?: Record<string, unknown>; params?: Record<string, any> }) =>
      api<SftTrajectory>(`${url}${request.path}`, {
        method: request.method ?? "POST",
        params: request.method === "DELETE" ? { revision: trajectory.revision, ...request.params } : request.params,
        body: request.method === "DELETE" ? undefined : { ...request.body, revision: trajectory.revision },
      }),
    onSuccess: store,
    onError: (error) => {
      // Somebody (another tab) changed it in between: show what is there now instead of overwriting it.
      if (error instanceof ApiError && error.details?.code === "STALE") queryClient.invalidateQueries({ queryKey: ["sft-trajectory", id] });
    },
  });
  const busy = change.isPending;
  const quiet = (promise: Promise<unknown>) => promise.catch((error) => toast.error(errorMessage(error)));

  const actions: ConversationActions = {
    change: (turnId, payload) => change.mutateAsync({ path: `/turns/${turnId}`, method: "PATCH", body: { turn: payload } }),
    remove: (turnId) => quiet(change.mutateAsync({ path: `/turns/${turnId}`, method: "DELETE" })),
    move: (turnId, after) => quiet(change.mutateAsync({ path: `/turns/${turnId}/move`, body: { after } })),
    acknowledge: (turnId) => quiet(change.mutateAsync({ path: "/acknowledge", body: { turn_id: turnId } })),
    keep: (turnId, keep) => quiet(change.mutateAsync({ path: `/turns/${turnId}/keep`, body: { keep } })),
    insertAfter: setInsertAfter,
    tags: (turnId, tags) => quiet(change.mutateAsync({ path: `/turns/${turnId}/tags`, method: "PUT", body: { tags } })),
  };
  const taxonomy = useTaxonomy();

  // What is being typed is saved a moment after the typing stops, so a closed page loses nothing.
  const pending = useDebounced(draft, 800);
  const lastSaved = React.useRef(JSON.stringify(restoreDraft(trajectory.composer, draft)));
  React.useEffect(() => {
    if (!editable) return;
    const text = JSON.stringify(pending);
    if (text === lastSaved.current) return;
    lastSaved.current = text;
    setSaved("saving");
    api(`${url}/composer`, { method: "PUT", body: { composer: pending } })
      .then(() => setSaved("saved"))
      .catch(() => setSaved("failed"));
  }, [pending, editable, url]);

  const add = async (payload: TurnPayload) => {
    await change.mutateAsync({ path: "/turns", body: { turn: payload, ...(insertAfter ? { after: insertAfter } : {}) } });
    setInsertAfter(null);
    // After the user spoke it is the assistant's turn; the assistant often goes on.
    setDraft(emptyDraft("assistant"));
  };
  const remove = useMutation({
    mutationFn: () => api(url, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sft-trajectories"] });
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
      router.push("/sft/authoring");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const saveSettings = useMutation({
    mutationFn: (next: SftSettings) => api<SftTrajectory>(url, { method: "PATCH", body: { settings: next, revision: trajectory.revision } }),
    onSuccess: (next) => {
      store(next);
      setSettings(null);
    },
  });
  const keepReport = (report: SftReport) => queryClient.setQueryData<SftTrajectory>(["sft-trajectory", id], (current) => (current ? { ...current, checks: report } : current));
  const runChecks = useMutation({ mutationFn: () => api<SftReport>(`${url}/checks`, { method: "POST" }), onSuccess: keepReport });
  const submit = useMutation({
    mutationFn: () => api<SftTrajectory>(`${url}/submit`, { body: { reasons, revision: trajectory.revision } }),
    onSuccess: (next) => {
      store(next);
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
      toast.success(`Handed in as version ${next.version}`);
    },
    onError: (error) => {
      // Refused: the report says why, so it is shown instead of the one from before.
      if (error instanceof ApiError && error.details?.report) keepReport(error.details.report);
      if (error instanceof ApiError && error.details?.code === "STALE") queryClient.invalidateQueries({ queryKey: ["sft-trajectory", id] });
    },
  });
  const withdraw = useMutation({
    mutationFn: () => api<SftTrajectory>(`${url}/withdraw`, { body: { revision: trajectory.revision } }),
    onSuccess: (next) => {
      store(next);
      queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const handIn = () => {
    setTab("checks");
    if (isEmptyDraft(draft)) submit.mutate();
    else setConfirm("submit");
  };
  const jump = (turnId: string) => {
    const element = document.getElementById(`sft-turn-${turnId}`);
    if (!element) return;
    element.scrollIntoView({ behavior: "smooth", block: "center" });
    element.animate([{ boxShadow: "0 0 0 2px currentColor" }, { boxShadow: "0 0 0 2px transparent" }], { duration: 1800 });
  };
  const rename = () => {
    if (title !== null && title.trim() !== trajectory.title) quiet(change.mutateAsync({ path: "", method: "PATCH", body: { title } }));
    setTitle(null);
  };

  const list = blocks(trajectory.turns);
  const insertIndex = insertAfter ? list.findIndex((block) => block.turn.id === insertAfter) : -1;
  const points = openPoints(trajectory.turns, trajectory.thinking_mode);
  const principal = trajectory.environment.principal;
  const start = trajectory.settings.initial_state;

  return (
    <div data-testid="sft-workspace">
      <PageHeader
        compact
        breadcrumb={[
          !trajectory.mine && (review.can.start || review.open?.mine) ? { label: "Review queue", href: "/sft/review" } : { label: "Authoring", href: "/sft/authoring" },
          { label: trajectory.project.name, href: `/sft/projects/${trajectory.project.id}` },
        ]}
        title={
          title === null ? (
            <span className="flex min-w-0 items-center gap-1.5">
              <span className="truncate">{trajectory.title || "Untitled trajectory"}</span>
              {editable && (
                <Button variant="ghost" size="icon" aria-label="Rename" onClick={() => setTitle(trajectory.title)}>
                  <Pencil />
                </Button>
              )}
              <StateBadge state={trajectory.state} />
              {trajectory.thinking_mode && <Badge tone="violet">thinking mode</Badge>}
            </span>
          ) : (
            <Input aria-label="Title" autoFocus className="w-80" value={title} maxLength={200} onChange={(event) => setTitle(event.target.value)} onBlur={rename} onKeyDown={(event) => event.key === "Enter" && rename()} />
          )
        }
        description={
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
            <span>{trajectory.mine ? "Written by you" : `Written by ${trajectory.author ?? "somebody else"}`}</span>
            <span>
              {plural(list.length, "turn")} · {plural(trajectory.counts.tool_calls, "tool call")}
            </span>
            <span>Time spent: {timeSpent(trajectory.active_seconds)}</span>
            {trajectory.drafting.count > 0 && (
              <button type="button" className="underline" onClick={() => setShowDrafts(true)} data-testid="sft-drafts-link">
                {plural(trajectory.drafting.count, "model draft")}
              </button>
            )}
            {editable && (
              <span className="flex items-center gap-1" data-testid="sft-saved">
                {saved === "saving" || busy ? "Saving…" : saved === "failed" ? <span className="text-danger">The text being written could not be saved</span> : <><Check className="size-3" /> Saved</>}
              </span>
            )}
          </span>
        }
        actions={
          editable ? (
            <>
              <Button variant="primary" disabled={busy} loading={submit.isPending} onClick={handIn}>
                <Send />
                Hand in
              </Button>
              <Button disabled={busy || trajectory.counts.tool_calls === 0} onClick={() => setConfirm("replay")}>
                <RotateCcw />
                Replay
              </Button>
              <Button disabled={busy} onClick={() => setSettings(trajectory.settings)}>
                <Settings2 />
                Settings
              </Button>
              <Button variant="ghost" size="icon" aria-label="Delete trajectory" disabled={busy} onClick={() => setConfirm("delete")}>
                <Trash2 />
              </Button>
            </>
          ) : (
            trajectory.can_withdraw && (
              <Button loading={withdraw.isPending} onClick={() => withdraw.mutate()}>
                <Undo2 />
                Take back
              </Button>
            )
          )
        }
      />

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1fr)_480px]">
        <div className="flex min-w-0 flex-col gap-4">
          {!editable && (
            <Notice>
              <span data-testid="sft-read-only">
                {trajectory.state === "draft" || trajectory.state === "returned"
                  ? "You are reading somebody else's trajectory."
                  : trajectory.state === "in_review"
                    ? review.open?.mine
                      ? "You are reviewing this trajectory. You can remark on turns and change its safety tags; the conversation itself stays as it was handed in."
                      : `${review.open?.reviewer ?? "Somebody"} is reviewing this trajectory. It cannot be changed meanwhile.`
                    : trajectory.state === "approved"
                      ? `Approved as version ${trajectory.version}. It cannot be changed.`
                      : trajectory.state === "rejected"
                        ? `Rejected as version ${trajectory.version}. It cannot be changed or handed in again.`
                        : `Handed in ${dateTime(trajectory.submitted_at)} as version ${trajectory.version}. It cannot be changed${trajectory.can_withdraw ? " unless you take it back" : ""}.`}
              </span>
            </Notice>
          )}
          {editable && trajectory.state === "returned" && review.history[0] && (
            <Notice tone="warning">
              <span data-testid="sft-returned">
                {review.history[0].reviewer ?? "The reviewer"} returned this trajectory: {review.history[0].reasons.map((reason) => reason.label).join(", ")}. “{review.history[0].note}”{" "}
                <button type="button" className="underline" onClick={() => setTab("review")}>
                  {openRemarks > 0 ? `${plural(openRemarks, "open remark")} on the Review tab` : "See the Review tab"}
                </button>
                . Fix it and hand it in again.
              </span>
            </Notice>
          )}
          <Card>
            <button type="button" aria-expanded={showSystem} onClick={() => setShowSystem(!showSystem)} className="flex w-full items-center gap-2 px-3.5 py-2.5 text-left">
              <ChevronRight className={cn("size-4 shrink-0 text-muted transition-transform", showSystem && "rotate-90")} />
              <span className="text-[13px] font-semibold">System message</span>
              <span className="truncate text-xs text-muted">what the assistant is told before the conversation starts</span>
            </button>
            {showSystem && (
              <CardBody className="border-t border-border">
                <pre className="scroll-thin max-h-96 overflow-auto whitespace-pre-wrap break-words font-mono text-[12px] leading-relaxed" data-testid="sft-system-message">
                  {trajectory.system_message ?? ""}
                </pre>
              </CardBody>
            )}
          </Card>

          <Conversation trajectory={trajectory} tools={tools} taxonomy={taxonomy.data} editable={editable} busy={busy || submit.isPending} actions={actions} />

          {editable && (
            <Card data-testid="sft-composer">
              <CardBody className="flex flex-col gap-3">
                {insertIndex >= 0 && (
                  <Notice tone="warning">
                    The next turn is inserted after turn {insertIndex + 1}, not at the end. Calls after it run again.{" "}
                    <button type="button" className="underline" onClick={() => setInsertAfter(null)}>
                      Add it at the end instead
                    </button>
                  </Notice>
                )}
                {trajectory.drafting.enabled && insertIndex < 0 && <DraftPanel trajectory={trajectory} tools={tools} busy={busy || submit.isPending} onSaved={store} />}
                <TurnEditor draft={draft} onChange={setDraft} tools={tools} thinkingMode={trajectory.thinking_mode} onSubmit={(payload) => add(payload).catch(() => undefined)} busy={busy || submit.isPending} error={change.variables?.path === "/turns" ? change.error : null} />
                {!isEmptyDraft(draft) && (
                  <div>
                    <Button variant="ghost" size="sm" onClick={() => setDraft(emptyDraft(draft.role))}>
                      Clear
                    </Button>
                  </div>
                )}
              </CardBody>
            </Card>
          )}

          {points.length > 0 && (
            <div className="rounded-md border border-border px-3 py-2 text-xs text-muted" data-testid="sft-open-points">
              <p className="font-medium text-foreground">Still open</p>
              <ul className="mt-1 list-disc pl-5">
                {points.map((point) => (
                  <li key={point}>{point}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <aside className="min-w-0 xl:sticky xl:top-4 xl:self-start">
          <Card>
            <Tabs value={tab} onValueChange={setTab}>
              <TabsList className="gap-2 px-2 pt-1">
                <TabsTrigger value="guidelines">Guidelines</TabsTrigger>
                <TabsTrigger value="tools">Tools</TabsTrigger>
                <TabsTrigger value="environment">Environment</TabsTrigger>
                <TabsTrigger value="hidden">Hidden state</TabsTrigger>
                <TabsTrigger value="safety">
                  Safety
                  {(!trajectory.safety && editable) || trajectory.pair.wanted ? (
                    <span className="size-1.5 rounded-full bg-warning" data-testid="sft-safety-open" title={trajectory.safety ? "A risky example without its harmless twin" : "Not decided yet whether this is safety-relevant"} />
                  ) : null}
                </TabsTrigger>
                <TabsTrigger value="checks">
                  Checks
                  {reportIsCurrent(trajectory) && trajectory.checks && trajectory.checks.summary.fail + trajectory.checks.summary.warning > 0 && (
                    <Badge tone={trajectory.checks.summary.fail ? "danger" : "warning"}>{trajectory.checks.summary.fail + trajectory.checks.summary.warning}</Badge>
                  )}
                </TabsTrigger>
                <TabsTrigger value="export">Export</TabsTrigger>
                {reviewable && (
                  <TabsTrigger value="review">
                    Review
                    {review.can.start || (openRemarks > 0 && (editable || review.open?.mine)) ? (
                      <span className="size-1.5 rounded-full bg-warning" data-testid="sft-review-open" title={review.can.start ? "Waiting for a reviewer" : `${plural(openRemarks, "open remark")}`} />
                    ) : null}
                  </TabsTrigger>
                )}
              </TabsList>
              <CardBody className="scroll-thin max-h-[calc(100vh-11rem)] overflow-auto">
                <TabsContent value="guidelines">
                  {trajectory.project.guidelines.trim() ? (
                    <Markdown source={trajectory.project.guidelines} />
                  ) : (
                    <p className="text-xs text-muted">
                      This project has no guidelines yet. They are written on the <Link href={`/sft/projects/${trajectory.project.id}`} className="underline">project&apos;s page</Link>.
                    </p>
                  )}
                </TabsContent>
                <TabsContent value="tools">
                  <ToolList tools={tools} />
                </TabsContent>
                <TabsContent value="environment">
                  <KeyValue
                    columns={1}
                    items={[
                      ["Gym", `${trajectory.environment.gym_name ?? trajectory.gym_id} · version ${trajectory.settings.gym.version ?? "—"}`],
                      ["Starting database", start.type === "seed_database" ? `Seed database “${start.seed_id}”` : start.type.replace(/_/g, " ")],
                      ["Acting user", principal ? `${principal.name ?? principal.user_ref ?? principal.id}${principal.role ? ` (${principal.role})` : ""}` : "—"],
                      ["Clock starts at", dateTime(trajectory.environment.start_time)],
                      ["Seed", String(trajectory.settings.episode.seed)],
                      ["Tools offered", `${tools.length}${trajectory.settings.tool_policy.allow_writes ? "" : " · read-only"}`],
                      ["Task", trajectory.task ? (trajectory.task.name ?? trajectory.task.id) : "None: a conversation of its own"],
                    ]}
                  />
                </TabsContent>
                <TabsContent value="hidden">
                  <HiddenState trajectory={trajectory} onRevealed={() => queryClient.invalidateQueries({ queryKey: ["sft-trajectory", id] })} />
                </TabsContent>
                <TabsContent value="safety">
                  <SafetyPanel trajectory={trajectory} onSaved={store} />
                </TabsContent>
                <TabsContent value="checks">
                  <ChecksPanel
                    trajectory={trajectory}
                    reasons={reasons}
                    onReasons={setReasons}
                    onRun={() => {
                      submit.reset();
                      runChecks.mutate();
                    }}
                    onSubmit={handIn}
                    onJump={jump}
                    running={runChecks.isPending}
                    submitting={submit.isPending}
                    error={submit.error ?? runChecks.error}
                  />
                </TabsContent>
                <TabsContent value="export">{tab === "export" && <ExportPanel trajectory={trajectory} />}</TabsContent>
                {reviewable && (
                  <TabsContent value="review">
                    <ReviewPanel
                      trajectory={trajectory}
                      onSaved={(next) => {
                        store(next);
                        setTab("review"); // stay here after a decision, whatever the page would choose now
                        queryClient.invalidateQueries({ queryKey: ["sft-review-queue"] });
                        queryClient.invalidateQueries({ queryKey: ["sft-review-dashboard"] });
                        queryClient.invalidateQueries({ queryKey: ["sft-projects"] });
                      }}
                      onJump={jump}
                      onReport={(report) => {
                        keepReport(report);
                        setTab("checks");
                      }}
                    />
                  </TabsContent>
                )}
              </CardBody>
            </Tabs>
          </Card>
        </aside>
      </div>

      <Dialog
        open={settings !== null}
        onOpenChange={(open) => !open && setSettings(null)}
        title="Settings of this trajectory"
        description="Changing the gym, the starting database, the clock, the acting user or the tools puts the database copy back to its start and runs every call again. Results that differ are marked."
        size="xl"
        footer={
          <>
            <Button onClick={() => setSettings(null)}>Cancel</Button>
            <Button variant="primary" loading={saveSettings.isPending} onClick={() => settings && saveSettings.mutate(settings)}>
              Save settings
            </Button>
          </>
        }
      >
        {settings && <SftSettingsForm value={settings} onChange={setSettings} platformStates={can.read} />}
        {saveSettings.error && <InlineError error={saveSettings.error} />}
      </Dialog>
      <DraftHistory trajectoryId={id} open={showDrafts} onOpenChange={setShowDrafts} />
      <ConfirmDialog
        open={confirm === "replay"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title="Run every call again?"
        description="The database copy goes back to its start and all tool calls run in order. Results that differ from the ones you saw are marked."
        confirmLabel="Replay"
        loading={busy}
        onConfirm={() => quiet(change.mutateAsync({ path: "/replay" })).then(() => setConfirm(null))}
      />
      <ConfirmDialog
        open={confirm === "submit"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title="Hand in without the turn you are writing?"
        description="The text in the editor below the conversation has not been added as a turn. It is not part of what you hand in; it stays there as a draft."
        confirmLabel="Hand in"
        loading={submit.isPending}
        onConfirm={() => {
          setConfirm(null);
          submit.mutate();
        }}
      />
      <ConfirmDialog
        open={confirm === "delete"}
        onOpenChange={(open) => !open && setConfirm(null)}
        title="Delete this trajectory?"
        description="The conversation and its database copy are removed. This cannot be undone."
        confirmLabel="Delete trajectory"
        danger
        loading={remove.isPending}
        onConfirm={() => remove.mutate()}
      />
    </div>
  );
}

export default function SftTrajectoryPage() {
  const { id } = useParams<{ id: string }>();
  // Its author and its reviewer both change a trajectory, so opening it always asks the server: a copy kept
  // from a moment ago may show a state that is over.
  const trajectory = useQuery<SftTrajectory>({ queryKey: ["sft-trajectory", id], queryFn: () => api(`/sft/trajectories/${id}`), refetchOnWindowFocus: false, refetchOnMount: "always" });
  return <QueryState query={trajectory}>{(data) => <Workspace key={data.id} trajectory={data} />}</QueryState>;
}
