"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { BarList } from "@/components/charts";
import { Empty, Loading, Notice, PageHeader, QueryState, Stat } from "@/components/common";
import { StateBadge } from "@/components/sft/trajectory-table";
import { Tabs, TabsContent, TabsList, TabsTrigger, Tooltip } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Select } from "@/components/ui/primitives";
import { type Column, DataTable } from "@/components/ui/table";
import { api } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { DECISIONS, type Decision, type SftDashboard, type SftProject, type SftQueueItem, share, span } from "@/lib/sft";
import { dateTime, plural, relativeTime } from "@/lib/utils";

/** What the rows say about the review. Nothing here is estimated: an empty project shows dashes, not zeros made to look like results. */
function Numbers({ projectId }: { projectId: string }) {
  const query = useQuery<SftDashboard>({
    queryKey: ["sft-review-dashboard", projectId],
    queryFn: () => api("/sft/review/dashboard", { params: { project_id: projectId } }),
    placeholderData: keepPreviousData,
  });
  return (
    <QueryState query={query}>
      {(data) => (
        <div className="flex flex-col gap-4" data-testid="sft-review-dashboard">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <Stat label="Drafts" value={data.states.draft} />
            <Stat label="Waiting for review" value={data.states.submitted} hint={data.waiting.longest_seconds !== null ? `longest wait ${span(data.waiting.longest_seconds)}` : undefined} />
            <Stat label="In review" value={data.states.in_review} />
            <Stat label="Returned" value={data.states.returned} hint="with their authors" />
            <Stat label="Approved" value={data.states.approved} tone={data.states.approved ? "success" : undefined} hint={data.self_reviewed ? `${data.self_reviewed} self-reviewed` : undefined} />
            <Stat label="Rejected" value={data.states.rejected} />
          </div>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <Stat label="Decisions" value={data.decisions.total} hint={`${data.decisions.approved} approved · ${data.decisions.returned} returned · ${data.decisions.rejected} rejected`} />
            <Stat label="Pass rate" value={share(data.rates.approved)} hint="approvals of all decisions" />
            <Stat label="Return rate" value={share(data.rates.returned)} hint="returns of all decisions" />
            <Stat label="Approved first time" value={share(data.rates.approved_first_time)} hint="of the trajectories decided at least once" />
            <Stat label="Writing time" value={span(data.writing_time.median_seconds)} hint={data.writing_time.count ? `median of ${plural(data.writing_time.count, "handed-in trajectory", "handed-in trajectories")} · mean ${span(data.writing_time.mean_seconds)}` : "nothing handed in yet"} />
            <Stat label="Review time" value={span(data.review_time.median_seconds)} hint={data.review_time.count ? `median of ${plural(data.review_time.count, "review")} · mean ${span(data.review_time.mean_seconds)}` : "nothing decided yet"} />
          </div>
          <p className="text-[11px] text-subtle">
            Rates are shares of the decisions taken, so a trajectory that was returned and then approved counts twice. Writing time is what the workspace measured between an author&apos;s changes, leaving out gaps over five minutes; review
            time runs from taking a trajectory to deciding it, breaks included.
            {data.limit_reached ? ` Only the newest ${data.trajectories} trajectories are counted.` : ""}
          </p>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card>
              <CardHeader title="Why trajectories come back" description="Reasons reviewers chose when returning or rejecting." />
              <CardBody>
                {data.reasons.length ? (
                  <BarList items={data.reasons.map((reason) => ({ key: reason.id, label: reason.label, value: reason.count }))} format={(value) => String(value ?? 0)} />
                ) : (
                  <p className="text-xs text-muted">Nothing was returned or rejected yet.</p>
                )}
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Warnings that were overridden" description="Checks whose warning an author answered with a written reason at the hand-in." />
              <CardBody>
                {data.overridden_warnings.length ? (
                  <BarList items={data.overridden_warnings.map((item) => ({ key: item.check, label: item.title, value: item.count }))} format={(value) => String(value ?? 0)} />
                ) : (
                  <p className="text-xs text-muted">No hand-in overrode a warning.</p>
                )}
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Reviewers" description="Decisions per reviewer." />
              <CardBody>
                {data.reviewers.length ? (
                  <ul className="flex flex-col gap-1.5 text-xs">
                    {data.reviewers.map((reviewer) => (
                      <li key={reviewer.reviewer} className="flex items-baseline justify-between gap-3">
                        <span className="truncate font-medium">{reviewer.reviewer}</span>
                        <span className="tabular text-muted">
                          {reviewer.decided} · {reviewer.approved} approved · {reviewer.returned} returned · {reviewer.rejected} rejected
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-muted">Nobody has decided a review yet.</p>
                )}
              </CardBody>
            </Card>
          </div>
        </div>
      )}
    </QueryState>
  );
}

function Queue({ projectId, show }: { projectId: string; show: "waiting" | "decided" }) {
  const router = useRouter();
  const query = useQuery<{ items: SftQueueItem[] }>({
    queryKey: ["sft-review-queue", projectId, show],
    queryFn: () => api("/sft/review/queue", { params: { project_id: projectId, show } }),
    placeholderData: keepPreviousData,
    refetchInterval: show === "waiting" ? 30_000 : false,
    // A queue is looked at to see what is there now, not what was there a minute ago.
    staleTime: 0,
    refetchOnMount: "always",
  });
  const columns: Column<SftQueueItem>[] = [
    {
      key: "title",
      header: "Trajectory",
      cell: (row) => (
        <span className="flex flex-col">
          <Link href={`/sft/authoring/${row.id}`} className="font-medium hover:underline" onClick={(event) => event.stopPropagation()}>
            {row.title || "Untitled trajectory"}
          </Link>
          <span className="text-[11px] text-subtle">
            {row.project_name ?? "—"} · {row.gym_name ?? row.gym_id} · version {row.version}
          </span>
        </span>
      ),
    },
    {
      key: "author",
      header: "Author",
      cell: (row) => (
        <span className="text-muted">
          {row.author ?? "—"} {row.mine && <Badge tone="info">you</Badge>}
        </span>
      ),
    },
    {
      key: "state",
      header: "State",
      cell: (row) => (
        <span className="flex flex-wrap items-center gap-1.5">
          <StateBadge state={row.state} />
          {row.state === "in_review" && row.review && <span className="text-xs text-muted">{row.review.mine ? "by you" : `by ${row.review.reviewer ?? "somebody"}`}</span>}
          {row.state === "submitted" && row.review && <Badge tone="outline">{DECISIONS[row.review.state as Decision]?.done.toLowerCase() ?? row.review.state} before</Badge>}
          {show === "decided" && row.review?.self_reviewed && <Badge tone="orange">self-reviewed</Badge>}
          {row.safety?.safety_relevant && <Badge tone="violet">safety</Badge>}
        </span>
      ),
    },
    show === "waiting"
      ? { key: "waiting", header: "Waiting", align: "right", cell: (row) => <span className="tabular text-muted">{span(row.waiting_seconds)}</span> }
      : {
          key: "decided",
          header: "Decided",
          align: "right",
          cell: (row) => (
            <span className="text-muted" title={dateTime(row.decided_at)}>
              {relativeTime(row.decided_at)}
              {row.review?.reviewer ? ` · ${row.review.reviewer}` : ""}
            </span>
          ),
        },
    {
      key: "action",
      header: "",
      align: "right",
      cell: (row) =>
        show === "decided" ? null : row.can_review ? (
          <Button asChild size="sm" variant={row.state === "submitted" || row.review?.mine ? "primary" : "secondary"}>
            <Link href={`/sft/authoring/${row.id}`} onClick={(event) => event.stopPropagation()}>
              {row.review?.mine && row.state === "in_review" ? "Continue" : row.state === "in_review" ? "Open" : "Review"}
            </Link>
          </Button>
        ) : (
          <Tooltip content={row.blocked?.message ?? "You cannot review this trajectory."}>
            <span className="text-xs text-subtle" data-testid="sft-queue-blocked">
              {row.blocked?.code === "SELF_REVIEW" ? "your own" : row.blocked?.code === "SOLO_ONLY" ? "needs a reviewer" : "not for you"}
            </span>
          </Tooltip>
        ),
    },
  ];
  return (
    <QueryState query={query}>
      {(data) => (
        <div data-testid={`sft-queue-${show}`}>
          <DataTable
            columns={columns}
            rows={data.items}
            rowKey={(row) => row.id}
            onRowClick={(row) => router.push(`/sft/authoring/${row.id}`)}
            empty={
              <Empty
                title={show === "waiting" ? "Nothing is waiting for a review" : "No trajectory was decided yet"}
                description={show === "waiting" ? "A trajectory appears here when its author hands it in." : "Approved, returned and rejected trajectories are listed here."}
              />
            }
          />
        </div>
      )}
    </QueryState>
  );
}

export default function SftReviewPage() {
  const can = useCan();
  const [projectId, setProjectId] = React.useState("");
  const projects = useQuery<{ items: SftProject[] }>({ queryKey: ["sft-projects", false], queryFn: () => api("/sft/projects") });
  if (!can.known) return <Loading />;
  if (!can.sftReview && !can.sftData) return <Empty title="The review queue is for reviewers" description="Your trajectories and what reviewers wrote about them are under Authoring." />;

  return (
    <div>
      <PageHeader
        title="Review queue"
        description="Handed-in trajectories, the longest wait first. A reviewer takes one, looks at the conversation and the database behind it, remarks on turns, scores it against the project's rubric and approves, returns or rejects it."
        actions={
          <Select aria-label="Project" className="w-56" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
            <option value="">All projects</option>
            {(projects.data?.items ?? []).map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </Select>
        }
      />
      <div className="flex flex-col gap-4">
        {can.sftReview ? (
          <Card>
            <Tabs defaultValue="waiting">
              <TabsList className="px-2 pt-1">
                <TabsTrigger value="waiting">Waiting and in review</TabsTrigger>
                <TabsTrigger value="decided">Decided</TabsTrigger>
              </TabsList>
              <TabsContent value="waiting">
                <Queue projectId={projectId} show="waiting" />
              </TabsContent>
              <TabsContent value="decided">
                <Queue projectId={projectId} show="decided" />
              </TabsContent>
            </Tabs>
          </Card>
        ) : (
          <Notice>Reviewing needs the reviewer role. You can read the numbers below.</Notice>
        )}
        {can.role === "researcher" && (
          <p className="text-xs text-muted">Researchers review in projects in solo mode. Elsewhere a reviewer or an administrator decides, and nobody approves their own work.</p>
        )}
        {can.sftData && <Numbers projectId={projectId} />}
      </div>
    </div>
  );
}
