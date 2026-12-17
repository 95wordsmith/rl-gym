import type { Tone } from "@/components/ui/primitives";

import { isActive, plural } from "./utils";

/** Mirrors the reviews of the API (`review_mgmt`). */
export interface ReviewCheck {
  id: string;
  group: "solution" | "verifiers" | "request" | "runs";
  label: string;
  status: "pass" | "warn" | "fail" | "skip" | "info";
  detail: string;
  advice?: string;
  data?: unknown;
}

export interface ReviewScore {
  id: string;
  label: string;
  score: number;
  reason: string;
}

export interface ReviewFinding {
  severity: "high" | "medium" | "low";
  area: string;
  problem: string;
  suggestion: string;
}

export interface RunJudgement {
  verdict: "right" | "too_strict" | "too_lenient" | "unclear";
  cause: "none" | "agent" | "request" | "verifiers" | "environment";
  explanation: string;
}

export interface ReviewSummary {
  id: string;
  task_id: string;
  run_id: string | null;
  model_id: string | null;
  model_display_name: string;
  status: "queued" | "running" | "completed" | "error" | "cancelled";
  stage: "checks" | "model" | null;
  verdict: "ready" | "needs_attention" | "not_valid" | null;
  score: number | null;
  checks: Record<ReviewCheck["status"], number>;
  findings: number;
  outdated: boolean;
  tokens_in: number;
  tokens_out: number;
  estimated_cost: number;
  duration_ms: number | null;
  error: { kind: string; message: string } | null;
  created_at: string;
  created_by_name: string | null;
  can_change: boolean;
}

export interface Review extends ReviewSummary {
  report: {
    checks?: ReviewCheck[];
    facts?: any;
    reasons?: string[];
    answer?: { summary: string; scores: ReviewScore[]; findings: ReviewFinding[]; estimated_difficulty: string | null; run: RunJudgement | null; missing: string[] } | null;
  } | null;
  focus: string;
  definition: any;
  shown: { system: string; material: string } | null;
  run: { id: string; success: boolean | null; status: string; model_id: string | null; model_display_name: string | null } | null;
}

export const VERDICTS: Record<string, { label: string; tone: Tone; meaning: string }> = {
  ready: { label: "Ready", tone: "success", meaning: "Nothing speaks against using this task." },
  needs_attention: { label: "Needs attention", tone: "warning", meaning: "The task can be used, but look at these points first." },
  not_valid: { label: "Not valid", tone: "danger", meaning: "A check has proven that results of this task would be wrong. Correct it before you run models." },
};

/** What to write on the badge of a review. */
export function reviewState(review: Pick<ReviewSummary, "status" | "stage" | "verdict">): { label: string; tone: Tone; live?: boolean } {
  if (review.status === "queued") return { label: "Waiting", tone: "neutral" };
  if (review.status === "running") return { label: review.stage === "model" ? "Model is reading" : "Checking", tone: "info", live: true };
  if (review.status === "cancelled") return { label: "Stopped", tone: "neutral" };
  if (review.status === "error") return { label: "Failed", tone: "danger" };
  return VERDICTS[review.verdict ?? ""] ?? { label: "Done", tone: "neutral" };
}

export function scoreTone(score: number): "success" | "warning" | "danger" {
  return score >= 4 ? "success" : score >= 3 ? "warning" : "danger";
}

const GROUPS: Array<[ReviewCheck["group"], string]> = [
  ["solution", "The golden solution"],
  ["verifiers", "The verifiers"],
  ["request", "The request"],
  ["runs", "The runs so far"],
];
const URGENCY: Record<ReviewCheck["status"], number> = { fail: 0, warn: 1, skip: 2, info: 3, pass: 4 };

/** The checks under their headings, what needs attention first. */
export function groupChecks(checks: ReviewCheck[]): Array<{ id: string; title: string; checks: ReviewCheck[] }> {
  return GROUPS.map(([id, title]) => ({ id, title, checks: checks.filter((check) => check.group === id).sort((a, b) => URGENCY[a.status] - URGENCY[b.status]) })).filter((group) => group.checks.length > 0);
}

/** "12 passed, 1 to look at, 1 not possible" */
export function checkCounts(counts: Partial<Record<ReviewCheck["status"], number>>): string {
  const parts = [
    counts.fail ? `${counts.fail} failed` : "",
    counts.warn ? `${counts.warn} to look at` : "",
    counts.pass ? `${counts.pass} passed` : "",
    counts.skip ? `${counts.skip} not possible` : "",
  ].filter(Boolean);
  return parts.join(", ") || "no checks yet";
}

/** Scripted models only replay golden solutions; they have no opinion. */
export function reviewingModels(models: any[]): any[] {
  return models.filter((model) => model.enabled && !model.is_scripted);
}

/** Runs that can be judged: finished, and with something an agent did. */
export function reviewableRuns(runs: any[]): any[] {
  return runs.filter((run) => !isActive(run.status) && run.status !== "cancelled");
}

export function describeJudgement(judgement: RunJudgement): { label: string; tone: Tone; cause: string | null } {
  const verdicts = {
    right: { label: "The run got the verdict it deserved", tone: "success" as Tone },
    too_strict: { label: "Judged too strictly: good work was refused", tone: "warning" as Tone },
    too_lenient: { label: "Judged too leniently: bad work was accepted", tone: "warning" as Tone },
    unclear: { label: "Not clear whether the verdict is right", tone: "neutral" as Tone },
  };
  const causes = { none: null, agent: "a mistake of the agent", request: "the wording of the request", verifiers: "the verifiers", environment: "the environment or its tools" };
  return { ...verdicts[judgement.verdict], cause: causes[judgement.cause] };
}

const STATUS_WORDS: Record<ReviewCheck["status"], string> = { pass: "passed", warn: "to look at", fail: "failed", skip: "not possible", info: "for information" };

export interface Difference {
  id: string;
  label: string;
  before: string;
  after: string;
  better: boolean;
}

/** What has changed since an earlier review: scores and checks that came out differently. */
export function compareReviews(earlier: Review["report"], later: Review["report"]): Difference[] {
  const found: Difference[] = [];
  const oldScores = new Map((earlier?.answer?.scores ?? []).map((score) => [score.id, score.score]));
  for (const score of later?.answer?.scores ?? []) {
    const before = oldScores.get(score.id);
    if (before !== undefined && before !== score.score) found.push({ id: `score:${score.id}`, label: score.label, before: `${before} of 5`, after: `${score.score} of 5`, better: score.score > before });
  }
  const oldChecks = new Map((earlier?.checks ?? []).map((check) => [check.id, check.status]));
  for (const check of later?.checks ?? []) {
    const before = oldChecks.get(check.id);
    if (before !== undefined && before !== check.status) found.push({ id: `check:${check.id}`, label: check.label, before: STATUS_WORDS[before], after: STATUS_WORDS[check.status], better: URGENCY[check.status] > URGENCY[before] });
  }
  return found;
}

/** The figures of a task in plain words. */
export function describeFacts(facts: any): Array<[string, string]> {
  if (!facts || facts.solution_calls === undefined) return [];
  const runs = facts.runs ?? {};
  return [
    ["Golden solution", `${plural(facts.solution_calls, "call")}, ${facts.changing_calls} ${facts.changing_calls === 1 ? "changes" : "change"} data`],
    ["Tools", `${facts.tools_used} used of ${facts.tools_offered} offered`],
    ["Changes", facts.rows_changed ? `${plural(facts.rows_changed, "row")} in ${plural(facts.tables_changed, "table")}` : "none"],
    ["Verifiers", `${facts.verifiers_required} required${facts.verifiers_optional ? `, ${facts.verifiers_optional} optional` : ""}`],
    [
      "Runs of this version",
      runs.count ? `${runs.solved} of ${runs.count} solved${runs.average_tool_calls ? `, ${Math.round(runs.average_tool_calls * 10) / 10} calls on average` : ""}` : runs.of_older_versions ? `none (${runs.of_older_versions} of older versions)` : "none",
    ],
  ];
}
