import { describe, expect, it } from "vitest";

import { checkCounts, compareReviews, describeFacts, describeJudgement, groupChecks, reviewableRuns, reviewingModels, reviewState, type ReviewCheck, scoreTone } from "./review";

const check = (id: string, group: ReviewCheck["group"], status: ReviewCheck["status"]): ReviewCheck => ({ id, group, status, label: id, detail: "" });

describe("reviews", () => {
  it("names every state of a review", () => {
    const label = (status: any, stage: any = null, verdict: any = null) => reviewState({ status, stage, verdict }).label;
    expect([label("queued"), label("running", "checks"), label("running", "model"), label("cancelled"), label("error")]).toEqual(["Waiting", "Checking", "Model is reading", "Stopped", "Failed"]);
    expect([label("completed", null, "ready"), label("completed", null, "needs_attention"), label("completed", null, "not_valid")]).toEqual(["Ready", "Needs attention", "Not valid"]);
    expect(reviewState({ status: "running", stage: "checks", verdict: null }).live).toBe(true);
  });

  it("puts what needs attention first and leaves empty groups out", () => {
    const groups = groupChecks([check("a", "request", "pass"), check("b", "solution", "pass"), check("c", "solution", "warn"), check("d", "solution", "fail"), check("e", "solution", "skip")]);
    expect(groups.map((group) => group.id)).toEqual(["solution", "request"]);
    expect(groups[0].checks.map((item) => item.id)).toEqual(["d", "c", "e", "b"]);
  });

  it("counts the checks in words", () => {
    expect(checkCounts({ pass: 12, warn: 1, fail: 0, skip: 2, info: 1 })).toBe("1 to look at, 12 passed, 2 not possible");
    expect(checkCounts({})).toBe("no checks yet");
  });

  it("offers only models and runs that make sense", () => {
    const models = [{ id: "a", enabled: true }, { id: "b", enabled: false }, { id: "c", enabled: true, is_scripted: true }];
    expect(reviewingModels(models).map((model) => model.id)).toEqual(["a"]);
    const runs = ["succeeded", "running", "queued", "failed", "cancelled", "error", "timed_out"].map((status) => ({ status }));
    expect(reviewableRuns(runs).map((run) => run.status)).toEqual(["succeeded", "failed", "error", "timed_out"]);
  });

  it("explains how a run was judged", () => {
    expect(describeJudgement({ verdict: "right", cause: "none", explanation: "" })).toMatchObject({ tone: "success", cause: null });
    expect(describeJudgement({ verdict: "too_strict", cause: "verifiers", explanation: "" })).toMatchObject({ tone: "warning", cause: "the verifiers" });
    expect([scoreTone(5), scoreTone(4), scoreTone(3), scoreTone(2), scoreTone(1)]).toEqual(["success", "success", "warning", "danger", "danger"]);
  });

  it("shows what changed since the review before", () => {
    const score = (id: string, value: number) => ({ id, label: id, score: value, reason: "" });
    const answer = (scores: any[]) => ({ summary: "", scores, findings: [], estimated_difficulty: null, run: null, missing: [] });
    const earlier = { checks: [check("x", "request", "fail"), check("y", "request", "pass"), check("gone", "request", "warn")], answer: answer([score("clarity", 2), score("realism", 4)]) };
    const later = { checks: [check("x", "request", "pass"), check("y", "request", "warn"), check("new", "request", "warn")], answer: answer([score("clarity", 5), score("realism", 4)]) };
    expect(compareReviews(earlier, later)).toEqual([
      { id: "score:clarity", label: "clarity", before: "2 of 5", after: "5 of 5", better: true },
      { id: "check:x", label: "x", before: "failed", after: "passed", better: true },
      { id: "check:y", label: "y", before: "passed", after: "to look at", better: false },
    ]);
    // A review without a model has no scores to compare.
    expect(compareReviews({ checks: [] }, later)).toEqual([]);
    expect(compareReviews(null, null)).toEqual([]);
  });

  it("describes the figures in plain words", () => {
    const facts = { solution_calls: 1, changing_calls: 1, tools_used: 1, tools_offered: 20, rows_changed: 2, tables_changed: 2, verifiers_required: 3, verifiers_optional: 0, runs: { count: 0, solved: 0, of_older_versions: 4 } };
    expect(Object.fromEntries(describeFacts(facts))).toEqual({
      "Golden solution": "1 call, 1 changes data",
      Tools: "1 used of 20 offered",
      Changes: "2 rows in 2 tables",
      Verifiers: "3 required",
      "Runs of this version": "none (4 of older versions)",
    });
    expect(Object.fromEntries(describeFacts({ ...facts, runs: { count: 4, solved: 1, average_tool_calls: 3.25 } }))["Runs of this version"]).toBe("1 of 4 solved, 3.3 calls on average");
    // The gym could not be opened, so there is nothing to count.
    expect(describeFacts({ validation: "new" })).toEqual([]);
  });
});
