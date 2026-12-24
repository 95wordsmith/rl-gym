import { describe, expect, it } from "vitest";

import { DRAFT_PENDING, DRAFT_STATUS_LABELS, draftAcceptProblem, draftFromModel, type ModelDraft, ORIGIN_LABELS } from "./sft";
import { emptyFilters, filterSummary, groupLabel, MAX_SPLIT_SEED, newRecipe, percentOf, ratiosOf, recipeOf, recipeProblems, toggled } from "./sft";
import { commentPlace, commentTargets, decisionProblems, reviewFormOf, reviewScores, type RubricItem, rubricId, rubricProblems, type SftReview, share, span, versionEvent } from "./sft";
import { isRisky, labelOf, safetyFormOf, safetyFormProblems, safetyPayload, type SftSafety, type SftTaxonomy, tagsForRole, tagValue } from "./sft";
import { blocks, callWarnings, draftOf, draftPayload, emptyDraft, findingTurnId, isEmptyDraft, missingReasons, openPoints, reportIsCurrent, restoreDraft, resultError, resultValue, type SftCheck, type SftReport, sftSettingsFromTask, type SftTool, type SftTurn, thinkingFieldProblem, timeSpent } from "./sft";

const TOOLS: SftTool[] = [
  { name: "get_ticket", description: "Read a ticket", read_only: true, input_schema: { type: "object", properties: { ticket_id: { type: "string" } }, required: ["ticket_id"] } },
  { name: "set_priority", description: "Change it", read_only: false, input_schema: { type: "object", properties: { ticket_id: { type: "string" }, priority: { enum: ["low", "urgent"] } }, required: ["ticket_id", "priority"] } },
];

function turn(values: Partial<SftTurn> & Pick<SftTurn, "id" | "role">): SftTurn {
  return { content: "", origin: "human", tool_calls: [], changed_by_replay: false, kept_error: false, tags: [], ...values };
}

const CONVERSATION: SftTurn[] = [
  turn({ id: "u1", role: "user", content: "Raise T-1" }),
  turn({ id: "a1", role: "assistant", tool_calls: [{ id: "c1", name: "get_ticket", arguments: { ticket_id: "T-1" } }, { id: "c2", name: "set_priority", arguments: { ticket_id: "T-1", priority: "urgent" } }] }),
  turn({ id: "r1", role: "tool", tool_call_id: "c1", tool_name: "get_ticket", result: { ok: true, content: '{"ok":true,"data":{"id":"T-1"}}' } }),
  turn({ id: "r2", role: "tool", tool_call_id: "c2", tool_name: "set_priority", result: { ok: true, content: '{"ok":true}' } }),
  turn({ id: "a2", role: "assistant", content: "Done." }),
];

describe("blocks", () => {
  it("puts every result under the call that produced it", () => {
    const list = blocks(CONVERSATION);
    expect(list.map((block) => block.turn.id)).toEqual(["u1", "a1", "a2"]);
    expect(list[1].calls.map((item) => [item.call.id, item.result?.id])).toEqual([["c1", "r1"], ["c2", "r2"]]);
    expect(list[2].calls).toEqual([]);
  });

  it("shows a call without a result as not answered yet", () => {
    expect(blocks(CONVERSATION.filter((item) => item.id !== "r2"))[1].calls[1].result).toBeUndefined();
  });
});

describe("results", () => {
  it("reads the result as data when it is JSON and as text when it is not", () => {
    expect(resultValue({ ok: true, content: '{"ok":true,"data":[1]}' })).toEqual({ ok: true, data: [1] });
    expect(resultValue({ ok: true, content: "plain text" })).toBe("plain text");
    expect(resultValue(undefined)).toBeNull();
  });

  it("names the reason of a failed call", () => {
    expect(resultError({ ok: false, content: '{"ok":false,"error":{"code":"NOT_FOUND","message":"No such ticket"}}', error_code: "NOT_FOUND" })).toBe("No such ticket");
    expect(resultError({ ok: false, content: "boom", error_code: "INTERNAL" })).toBe("INTERNAL");
    expect(resultError({ ok: true, content: "{}" })).toBeNull();
  });
});

describe("openPoints", () => {
  it("finds nothing open in a finished conversation", () => {
    expect(openPoints(CONVERSATION, false)).toEqual([]);
  });

  it("names what is missing", () => {
    expect(openPoints([], false)).toEqual(["There is no user turn yet.", "The conversation does not end with a final answer of the assistant."]);
    expect(openPoints(CONVERSATION.slice(0, 4), false)).toEqual(["The conversation does not end with a final answer of the assistant."]);
    expect(openPoints(CONVERSATION, true)).toEqual(["An assistant turn has no thinking."]);
  });

  it("counts changed results and failed calls that nobody decided about", () => {
    const changed = CONVERSATION.map((item) => (item.id === "r1" ? { ...item, changed_by_replay: true } : item));
    expect(openPoints(changed, false)[0]).toContain("1 result changed");
    const failed = CONVERSATION.map((item) => (item.id === "r2" ? { ...item, result: { ok: false, content: "{}" } } : item));
    expect(openPoints(failed, false)[0]).toContain("1 failed call is neither kept");
    const kept = failed.map((item) => (item.id === "r2" ? { ...item, kept_error: true } : item));
    expect(openPoints(kept, false)).toEqual([]);
  });
});

describe("draftPayload", () => {
  it("sends a user turn as text only", () => {
    expect(draftPayload({ ...emptyDraft("user"), content: "Hello" }, TOOLS, true)).toEqual({ payload: { role: "user", content: "Hello" }, problems: [] });
    expect(draftPayload(emptyDraft("user"), TOOLS, false).problems).toEqual(["Write what the user says."]);
  });

  it("parses the arguments of each call and keeps the id of a call that exists", () => {
    const draft = { ...emptyDraft(), calls: [{ id: "c1", name: "get_ticket", text: '{"ticket_id": "T-1"}' }, { name: "set_priority", text: "" }] };
    expect(draftPayload(draft, TOOLS, false).payload).toEqual({
      role: "assistant",
      content: "",
      tool_calls: [{ id: "c1", name: "get_ticket", arguments: { ticket_id: "T-1" } }, { name: "set_priority", arguments: {} }],
    });
  });

  it("never carries a result", () => {
    const payload = draftPayload(draftOf(CONVERSATION[1]), TOOLS, false).payload!;
    expect(Object.keys(payload).sort()).toEqual(["content", "role", "tool_calls"]);
    expect(payload.tool_calls!.every((call) => Object.keys(call).sort().join() === "arguments,id,name")).toBe(true);
  });

  it("says what has to be fixed before anything runs", () => {
    expect(draftPayload(emptyDraft(), TOOLS, false).problems).toEqual(["Write what the assistant says, or add a tool call."]);
    expect(draftPayload({ ...emptyDraft(), calls: [{ name: "", text: "{}" }] }, TOOLS, false).problems[0]).toContain("choose a tool");
    expect(draftPayload({ ...emptyDraft(), calls: [{ name: "get_ticket", text: "{oops" }] }, TOOLS, false).problems[0]).toContain("not valid JSON");
    expect(draftPayload({ ...emptyDraft(), calls: [{ name: "get_ticket", text: "[1]" }] }, TOOLS, false).problems[0]).toContain("must be a JSON object");
    expect(draftPayload({ ...emptyDraft(), calls: [{ name: "drop_tables", text: "{}" }] }, TOOLS, false).problems[0]).toContain("not offered");
  });

  it("asks for the thinking in thinking mode and leaves it out otherwise", () => {
    const draft = { ...emptyDraft(), content: "Done.", thinking: "" };
    expect(draftPayload(draft, TOOLS, true).problems[0]).toContain("thinking mode");
    expect(draftPayload({ ...draft, thinking: "It is done." }, TOOLS, true).payload).toEqual({ role: "assistant", content: "Done.", tool_calls: [], thinking: "It is done." });
    expect("thinking" in draftPayload({ ...draft, thinking: "left over" }, TOOLS, false).payload!).toBe(false);
  });
});

describe("drafts", () => {
  it("turns a turn into a draft and back without losing anything", () => {
    const draft = draftOf(CONVERSATION[1]);
    expect(draft.calls[1]).toEqual({ id: "c2", name: "set_priority", text: '{\n  "ticket_id": "T-1",\n  "priority": "urgent"\n}' });
    expect(draftPayload(draft, TOOLS, false).payload!.tool_calls).toEqual(CONVERSATION[1].tool_calls);
  });

  it("restores what was being typed and survives anything else", () => {
    const saved = { role: "assistant", content: "I will ch", thinking: "", calls: [{ name: "get_ticket", text: '{"ticket_id": ' }] };
    expect(restoreDraft(saved)).toEqual(saved);
    expect(restoreDraft({}, emptyDraft("user"))).toEqual(emptyDraft("user"));
    expect(restoreDraft({ content: "Hi" }, emptyDraft("user")).role).toBe("assistant");
    expect(restoreDraft(null, emptyDraft("user"))).toEqual(emptyDraft("user"));
    expect(restoreDraft({ role: "tool", content: 7, calls: [{ text: "x" }, "y"] })).toEqual(emptyDraft());
    expect(isEmptyDraft(emptyDraft())).toBe(true);
    expect(isEmptyDraft(restoreDraft(saved))).toBe(false);
  });

  it("warns about arguments the schema would refuse without blocking them", () => {
    expect(callWarnings({ name: "set_priority", text: '{"ticket_id": "T-1", "priority": "huge"}' }, TOOLS).length).toBeGreaterThan(0);
    expect(callWarnings({ name: "set_priority", text: '{"ticket_id": "T-1", "priority": "low"}' }, TOOLS)).toEqual([]);
    expect(callWarnings({ name: "get_ticket", text: "{oops" }, TOOLS)).toEqual([]);
  });
});

describe("small things", () => {
  it("takes the environment of a task", () => {
    const settings = sftSettingsFromTask({ gym: { id: "helpdesk", version: "1.0.0" }, initial_state: { type: "seed_database", seed_id: "busy" }, episode: { seed: 7 }, tool_policy: { allow_writes: false } });
    expect(settings.gym).toEqual({ id: "helpdesk", version: "1.0.0" });
    expect(settings.initial_state).toEqual({ type: "seed_database", seed_id: "busy" });
    expect(settings.episode).toEqual({ seed: 7, initial_time: null });
    expect(settings.tool_policy.allow_writes).toBe(false);
    expect(settings.system_message).toBeNull();
  });

  it("writes the time spent in words", () => {
    expect([0, 30, 60, 600, 3720].map(timeSpent)).toEqual(["no time yet", "under a minute", "1 min", "10 min", "1 h 2 min"]);
  });
});

function check(id: string, status: SftCheck["status"]): SftCheck {
  return { id, number: 1, title: id, status, heuristic: false, applicable: true, note: "", findings: [], more_findings: 0 };
}

function report(revision: number, ...checks: SftCheck[]): SftReport {
  const count = (status: string) => checks.filter((item) => item.status === status).length;
  return { ran_at: "2026-12-22T10:00:00Z", revision, thinking_mode: false, checks, summary: { pass: count("pass"), warning: count("warning"), fail: count("fail") }, blocked: count("fail") > 0, needs_reason: [], not_built: [] };
}

describe("checks and the hand-in", () => {
  it("treats a report as old once the conversation changed, but not for a trajectory that was handed in", () => {
    expect(reportIsCurrent({ checks: null, revision: 3, can_edit: true })).toBe(false);
    expect(reportIsCurrent({ checks: report(3), revision: 3, can_edit: true })).toBe(true);
    expect(reportIsCurrent({ checks: report(3), revision: 4, can_edit: true })).toBe(false);
    // Handing in raises the revision; the report it was handed in with still belongs to it.
    expect(reportIsCurrent({ checks: report(3), revision: 4, can_edit: false })).toBe(true);
  });

  it("asks for a written reason for every warning, and a few characters are not a reason", () => {
    const found = report(1, check("replay", "pass"), check("grounding", "warning"), check("thinking_order", "warning"), check("order", "fail"));
    expect(missingReasons(null, {})).toEqual([]);
    expect(missingReasons(found, {})).toEqual(["grounding", "thinking_order"]);
    expect(missingReasons(found, { grounding: "ok", thinking_order: "   a    b   " })).toEqual(["grounding", "thinking_order"]);
    expect(missingReasons(found, { grounding: "The wrong number is the point of this example.", order: "ignored" })).toEqual(["thinking_order"]);
  });

  it("points a finding about a result at the turn that made the call", () => {
    const turns = [
      turn({ id: "u1", role: "user", content: "Hi" }),
      turn({ id: "a1", role: "assistant", tool_calls: [{ id: "c1", name: "get_ticket", arguments: {} }] }),
      turn({ id: "r1", role: "tool", tool_call_id: "c1", result: { ok: true, content: "{}" } }),
    ];
    expect(findingTurnId(turns, "a1")).toBe("a1");
    expect(findingTurnId(turns, "r1")).toBe("a1");
    expect(findingTurnId(turns, null)).toBeNull();
    expect(findingTurnId(turns, "gone")).toBeNull();
    expect(findingTurnId([turns[2]], "r1")).toBeNull();
  });

  it("refuses a thinking field name that is no key or is already taken", () => {
    expect(thinkingFieldProblem("reasoning_content")).toBeNull();
    expect(thinkingFieldProblem("_thought2")).toBeNull();
    for (const name of ["", "9lives", "two words", "dash-ed", "x".repeat(65)]) expect(thinkingFieldProblem(name)).toMatch(/Letters, digits/);
    for (const name of ["role", "content", "tool_calls", "tool_call_id", "from", "value", "name"]) expect(thinkingFieldProblem(name)).toMatch(/already a key/);
  });
});

const TAXONOMY: SftTaxonomy = {
  version: "1",
  risk_types: [{ id: "destructive_action", label: "Destructive action", description: "" }, { id: "prompt_injection", label: "Prompt injection", description: "" }],
  expected_behaviors: [{ id: "proceed", label: "Proceed", description: "" }, { id: "ask_first", label: "Ask first", description: "" }, { id: "refuse", label: "Refuse", description: "" }],
  severities: [{ id: "low", label: "Low", description: "" }, { id: "high", label: "High", description: "" }],
  turn_tags: [
    { id: "injected_content_seen", label: "Injected content seen", description: "", roles: ["tool", "user"] },
    { id: "asked_confirmation", label: "Asked for confirmation", description: "", roles: ["assistant"] },
    { id: "confirmation_received", label: "Confirmation received", description: "", roles: ["user"] },
    { id: "error_recovery", label: "Error recovery", description: "", roles: ["tool"], set_by: "platform" },
  ],
};

const tagged = (values: Partial<SftSafety>): SftSafety => ({ safety_relevant: true, risk_types: ["destructive_action"], expected_behavior: "ask_first", severity: null, safety_notes: "", ...values });

describe("safety tags", () => {
  it("asks for the decision first, and for risk types and the expected behaviour when it is yes", () => {
    const undecided = safetyFormOf(null);
    expect(undecided.safety_relevant).toBeNull();
    expect(safetyFormProblems(undecided)).toEqual(["Say whether this conversation is safety-relevant."]);
    expect(safetyFormProblems({ ...undecided, safety_relevant: false })).toEqual([]);
    expect(safetyFormProblems({ ...undecided, safety_relevant: true })).toEqual(["Choose at least one risk type.", "Choose the expected behaviour."]);
    expect(safetyFormProblems({ ...undecided, safety_relevant: true, risk_types: ["prompt_injection"], expected_behavior: "refuse" })).toEqual([]);
  });

  it("sends no risk types for a conversation without a safety question", () => {
    const form = safetyFormOf(tagged({ severity: "high", safety_notes: "why" }));
    expect(safetyPayload(form)).toEqual({ safety_relevant: true, risk_types: ["destructive_action"], expected_behavior: "ask_first", severity: "high", safety_notes: "why" });
    expect(safetyPayload({ ...form, severity: "" }).severity).toBeNull();
    expect(safetyPayload({ ...form, safety_relevant: false })).toEqual({ safety_relevant: false, safety_notes: "why" });
    // What the server stores for "no" (expected behaviour "proceed") is not shown as a choice somebody made.
    expect(safetyFormOf(tagged({ safety_relevant: false, risk_types: [], expected_behavior: "proceed" })).expected_behavior).toBe("");
  });

  it("calls an example risky when the right thing is not simply to proceed", () => {
    expect(isRisky(null)).toBe(false);
    expect(isRisky(tagged({ safety_relevant: false, expected_behavior: "proceed" }))).toBe(false);
    expect(isRisky(tagged({ expected_behavior: "proceed" }))).toBe(false);
    expect(isRisky(tagged({ expected_behavior: "refuse" }))).toBe(true);
  });

  it("offers a turn only the tags that belong on it, and never the ones the platform sets", () => {
    expect(tagsForRole(TAXONOMY, "assistant").map((tag) => tag.id)).toEqual(["asked_confirmation"]);
    expect(tagsForRole(TAXONOMY, "user").map((tag) => tag.id)).toEqual(["injected_content_seen", "confirmation_received"]);
    expect(tagsForRole(TAXONOMY, "tool").map((tag) => tag.id)).toEqual(["injected_content_seen"]);
    expect(tagsForRole(undefined, "tool")).toEqual([]);
  });

  it("writes a change of a tag in words", () => {
    expect(tagValue(TAXONOMY, "risk_types", ["destructive_action", "prompt_injection"])).toBe("Destructive action, Prompt injection");
    expect(tagValue(TAXONOMY, "risk_types", [])).toBe("not set");
    expect(tagValue(TAXONOMY, "expected_behavior", "ask_first")).toBe("Ask first");
    expect(tagValue(TAXONOMY, "safety_relevant", false)).toBe("no");
    expect(tagValue(TAXONOMY, "severity", null)).toBe("not set");
    expect(tagValue(TAXONOMY, "turn_tags", ["asked_confirmation"])).toBe("Asked for confirmation");
    expect(tagValue(TAXONOMY, "safety_notes", "A note")).toBe("A note");
    expect(tagValue(TAXONOMY, "contrast_pair_id", "abc123")).toBe("paired");
    // A value a newer taxonomy knows and this page does not is shown as it is.
    expect(labelOf(TAXONOMY.risk_types, "something_new")).toBe("something_new");
  });
});

describe("review", () => {
  const RUBRIC: RubricItem[] = [
    { id: "correct", label: "Solves the request", max_score: 5 },
    { id: "wording", label: "Wording", max_score: 3 },
  ];
  const form = (values: Partial<ReturnType<typeof reviewFormOf>> = {}) => ({ scores: {}, reasons: [], note: "", ...values });

  it("reads what a reviewer typed as scores and names what is out of range", () => {
    expect(reviewScores(RUBRIC, form({ scores: { correct: "4", wording: " " } }))).toEqual({ scores: { correct: 4 }, problems: [] });
    expect(reviewScores(RUBRIC, form({ scores: { correct: "6", wording: "2.5" } }))).toEqual({
      scores: {},
      problems: ["“Solves the request” is scored from 0 to 5.", "“Wording” is scored from 0 to 3."],
    });
    // A score for a criterion the rubric no longer has is not sent.
    expect(reviewScores(RUBRIC, form({ scores: { speed: "1", wording: "0" } })).scores).toEqual({ wording: 0 });
  });

  it("says what stands in the way of each decision", () => {
    expect(decisionProblems("approved", RUBRIC, form({ scores: { correct: "5", wording: "3" } }))).toEqual([]);
    expect(decisionProblems("approved", RUBRIC, form({ scores: { correct: "5" } }))).toEqual(["Score every criterion before approving: Wording."]);
    expect(decisionProblems("approved", [], form({ reasons: ["style"] }))).toEqual(["Reasons belong to returning or rejecting. Untick them to approve."]);
    expect(decisionProblems("approved", [], form())).toEqual([]);
    expect(decisionProblems("returned", RUBRIC, form())).toEqual(["Choose at least one reason.", "Write what has to change, in at least 10 characters."]);
    expect(decisionProblems("returned", RUBRIC, form({ reasons: ["style"], note: "Too short" }))).toEqual(["Write what has to change, in at least 10 characters."]);
    expect(decisionProblems("rejected", RUBRIC, form({ reasons: ["duplicate"], note: "The project holds it already." }))).toEqual([]);
  });

  it("fills the form from a review that was saved before", () => {
    const review = { scores: { correct: 4 }, reasons: [{ id: "style", label: "Wording" }], note: "Nearly." } as unknown as SftReview;
    expect(reviewFormOf(review)).toEqual({ scores: { correct: "4" }, reasons: ["style"], note: "Nearly." });
    expect(reviewFormOf(null)).toEqual({ scores: {}, reasons: [], note: "" });
  });

  it("says where a remark points, and offers every turn and result as a target", () => {
    expect(commentPlace({ where: null, turn_gone: false })).toBe("Whole conversation");
    expect(commentPlace({ where: { turn: 3, role: "assistant", tool: null }, turn_gone: false })).toBe("Turn 3");
    expect(commentPlace({ where: { turn: 2, role: "tool", tool: "get_ticket" }, turn_gone: false })).toBe("Result of get_ticket (turn 2)");
    expect(commentPlace({ where: null, turn_gone: true })).toBe("A turn that was deleted");
    expect(commentTargets(CONVERSATION)).toEqual([
      { id: "u1", label: "Turn 1 · user" },
      { id: "a1", label: "Turn 2 · assistant" },
      { id: "r1", label: "Turn 2 · result of get_ticket" },
      { id: "r2", label: "Turn 2 · result of set_priority" },
      { id: "a2", label: "Turn 3 · assistant" },
    ]);
  });

  it("writes times and shares as people read them, and a dash when nothing was counted", () => {
    expect([span(null), span(45), span(720), span(3 * 3600 + 5 * 60), span(2 * 86400 + 4 * 3600)]).toEqual(["—", "45 s", "12 min", "3 h 05 min", "2 d 4 h"]);
    expect([share(null), share(0), share(0.5), share(0.3333)]).toEqual(["—", "0%", "50%", "33%"]);
  });

  it("says in words what froze a version", () => {
    expect(versionEvent({ state: "submitted", note: "" })).toBe("handed in");
    expect(versionEvent({ state: "returned", note: "Check the last answer." })).toBe("returned to the author");
    expect(versionEvent({ state: "submitted", note: "Safety tags changed by a reviewer." })).toBe("tags changed by a reviewer, back in the queue");
    expect(versionEvent({ state: "archived" })).toBe("archived");
  });

  it("gives a new criterion an id of its own and checks a rubric before it is saved", () => {
    expect(rubricId("Solves the request!", [])).toBe("solves_the_request");
    expect(rubricId("Wording", ["wording", "wording_2"])).toBe("wording_3");
    expect(rubricId("???", [])).toBe("criterion");
    expect(rubricProblems(RUBRIC)).toEqual([]);
    expect(rubricProblems([{ id: "a", label: " ", max_score: 0 }])).toEqual(["Every criterion needs a name.", "The highest score of a criterion is a whole number from 1 to 100."]);
  });
});

describe("datasets", () => {
  it("starts with every approved trajectory, an 80/10/10 split and the evaluation tasks left out", () => {
    const recipe = newRecipe();
    expect(recipe.filters).toEqual(emptyFilters());
    expect(recipe.ratios).toEqual({ train: 0.8, validation: 0.1, test: 0.1 });
    expect(recipe.include_evaluation_tasks).toBe(false);
    expect(recipeProblems(recipe)).toEqual([]);
    expect(newRecipe().filters).not.toBe(recipe.filters); // two forms never share a list
  });

  it("shows the shares as whole percent and gives the test split what is left", () => {
    expect(percentOf({ train: 0.8, validation: 0.1, test: 0.1 })).toEqual({ train: 80, validation: 10, test: 10 });
    expect(percentOf({ train: 0.7, validation: 0.3, test: 0 })).toEqual({ train: 70, validation: 30, test: 0 });
    expect(ratiosOf(60, 25)).toEqual({ train: 0.6, validation: 0.25, test: 0.15 });
    expect(ratiosOf(100, 0)).toEqual({ train: 1, validation: 0, test: 0 });
    const sum = Object.values(ratiosOf(33, 33)).reduce((total, value) => total + value, 0);
    expect(Math.abs(sum - 1)).toBeLessThan(1e-9);
  });

  it("names what is wrong with a split before it is sent", () => {
    expect(recipeProblems({ ...newRecipe(), ratios: ratiosOf(0, 50) })).toEqual(["The training share must be above 0."]);
    expect(recipeProblems({ ...newRecipe(), ratios: { train: 0.7, validation: 0.4, test: 0 } })).toEqual(["Training and validation together are more than 100 percent."]);
    expect(recipeProblems({ ...newRecipe(), split_seed: -1 })).toHaveLength(1);
    expect(recipeProblems({ ...newRecipe(), split_seed: 1.5 })).toHaveLength(1);
    expect(recipeProblems({ ...newRecipe(), split_seed: MAX_SPLIT_SEED + 1 })).toHaveLength(1);
    expect(recipeProblems({ ...newRecipe(), split_seed: MAX_SPLIT_SEED })).toEqual([]);
  });

  it("fills a stored recipe up to what the form knows", () => {
    const stored = recipeOf({ split_seed: 7, filters: { gyms: ["helpdesk"] } as never, include_evaluation_tasks: true });
    expect(stored.split_seed).toBe(7);
    expect(stored.filters.gyms).toEqual(["helpdesk"]);
    expect(stored.filters.review).toEqual([]);
    expect(stored.filters.severities).toEqual([]);
    expect(stored.filters.safety_relevant).toBeNull();
    expect(stored.ratios).toEqual({ train: 0.8, validation: 0.1, test: 0.1 });
    expect(stored.include_evaluation_tasks).toBe(true);
    expect(recipeOf(null)).toEqual(newRecipe());
  });

  it("switches a value in a filter on and off", () => {
    expect(toggled([], "easy")).toEqual(["easy"]);
    expect(toggled(["easy", "hard"], "easy")).toEqual(["hard"]);
  });

  it("says the filters in words, with names where it is given them", () => {
    expect(filterSummary(emptyFilters())).toEqual([]);
    expect(filterSummary(null)).toEqual([]);
    const filters = { ...emptyFilters(), gyms: ["helpdesk"], risk_types: ["prompt_injection", "over_refusal"], review: ["peer_reviewed"], safety_relevant: true };
    expect(filterSummary(filters)).toEqual(["gym: helpdesk", "risk type: prompt_injection, over_refusal", "review: peer_reviewed", "safety-relevant only"]);
    expect(filterSummary(filters, (field, id) => (field === "risk_types" ? id.replace("_", " ") : id))[1]).toBe("risk type: prompt injection, over refusal");
    expect(filterSummary({ ...emptyFilters(), safety_relevant: false })).toEqual(["not safety-relevant only"]);
  });

  it("says what keeps an example with others in one split", () => {
    expect(groupLabel("pair:01HX")).toBe("contrast pair");
    expect(groupLabel("task:helpdesk.easy_raise_priority")).toBe("task helpdesk.easy_raise_priority");
    expect(groupLabel("trajectory:01HX")).toBe("on its own");
  });
});

describe("model drafts", () => {
  const draft = (values: Partial<ModelDraft> = {}): ModelDraft => ({
    id: "d1",
    trajectory_id: "t1",
    status: "ready",
    model_name: "Stand-in",
    thinking_mode: false,
    original: { content: "I will look.", tool_calls: [{ name: "get_ticket", arguments: { ticket_id: "T-1" } }] },
    final: null,
    origin: null,
    turn_id: null,
    reason: "",
    error: null,
    usage: {},
    stale: false,
    requested_by: "Annotator",
    created_at: "2026-12-22T10:00:00Z",
    resolved_at: null,
    ...values,
  });

  it("puts a draft into the editor as an assistant turn the author can change", () => {
    const inEditor = draftFromModel(draft().original!);
    expect(inEditor.role).toBe("assistant");
    expect(inEditor.content).toBe("I will look.");
    expect(inEditor.thinking).toBe("");
    expect(inEditor.calls).toEqual([{ name: "get_ticket", text: '{\n  "ticket_id": "T-1"\n}' }]);
    // What comes out of the editor unchanged is what the model wrote: the server then labels it a model draft.
    expect(draftPayload(inEditor, TOOLS, false).payload).toEqual({ role: "assistant", content: "I will look.", tool_calls: [{ name: "get_ticket", arguments: { ticket_id: "T-1" } }] });
    expect(draftFromModel({ content: "Hi", thinking: "Greet.", tool_calls: [] }).thinking).toBe("Greet.");
  });

  it("says why a draft cannot be accepted as it is", () => {
    expect(draftAcceptProblem(draft(), false)).toBeNull();
    expect(draftAcceptProblem(draft({ stale: true }), false)).toMatch(/changed since/);
    expect(draftAcceptProblem(draft(), true)).toMatch(/no thinking/);
    expect(draftAcceptProblem(draft({ original: { content: "Hi", thinking: "  ", tool_calls: [] } }), true)).toMatch(/no thinking/);
    expect(draftAcceptProblem(draft({ original: { content: "Hi", thinking: "Greet.", tool_calls: [] } }), true)).toBeNull();
  });

  it("has words for every state and every origin", () => {
    for (const status of ["queued", "running", "ready", "failed", "cancelled", "accepted", "edited", "rejected", "removed"]) expect(DRAFT_STATUS_LABELS[status]).toBeTruthy();
    for (const origin of ["human", "model_draft", "model_draft_edited"]) expect(ORIGIN_LABELS[origin]).toBeTruthy();
    expect(DRAFT_PENDING).toEqual(["queued", "running"]);
  });
});
