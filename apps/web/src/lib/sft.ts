/** SFT authoring: conversations a person writes against a real gym. Types and the logic the pages share. */

import type { InitialState, Principal, ToolPolicy } from "@/components/environment-fields";

import { argumentProblems } from "./schema";
import { parseJson } from "./utils";

export interface SftProject {
  id: string;
  name: string;
  description: string;
  guidelines: string;
  default_gyms: string[];
  default_system_message: string | null;
  thinking_mode: boolean;
  thinking_locked: boolean;
  export_format: SftFormat;
  /** The key the thinking is exported under, to match the chat template of the model to be trained. */
  thinking_field: string;
  /** From this share of common wording on, two conversations of the project count as near-duplicates. */
  duplicate_threshold: number;
  /** What a reviewer scores a trajectory against. */
  rubric: RubricItem[];
  /** Solo mode: authors may review their own work; such an approval is marked self-reviewed. */
  review_policy: { solo_mode?: boolean };
  /** Model-assisted drafting: off unless the project switches it on and names a model. */
  drafting: SftDraftingSetting;
  archived: boolean;
  owner: string | null;
  can_manage: boolean;
  updated_at: string;
  trajectories: { total: number; by_state: Record<string, number> };
}

export type SftFormat = "openai" | "sharegpt";

export interface SftDraftingSetting {
  enabled: boolean;
  model_id: string | null;
  model_name: string | null;
  /** False when drafting is off, or the model was deleted or disabled since. */
  usable: boolean;
}

/** What a model wrote, or what the author made of it: a turn without ids and results. */
export interface DraftText {
  content: string;
  thinking?: string;
  tool_calls: Array<{ name: string; arguments: Record<string, any> }>;
}

/** A model's proposal for the next assistant turn. Nothing of it has run, or is in the conversation, until it is accepted. */
export interface ModelDraft {
  id: string;
  trajectory_id: string;
  /** queued | running | ready | failed | cancelled | accepted | edited | rejected | removed */
  status: string;
  model_name: string;
  thinking_mode: boolean;
  original: DraftText | null;
  final: DraftText | null;
  /** Who wrote what in the turn that came of it. */
  origin: { reply: string; thinking: string | null } | null;
  turn_id: string | null;
  reason: string;
  error: { kind: string; message: string } | null;
  usage: { tokens_in?: number; tokens_out?: number; estimated_cost?: number; duration_ms?: number; unreadable_calls?: number };
  /** The conversation changed since the draft was asked for. */
  stale: boolean;
  requested_by: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface SftDrafting {
  enabled: boolean;
  model_name: string | null;
  usable: boolean;
  can_request: boolean;
  /** To be shown wherever a model's text is offered. */
  notice: string;
  open: ModelDraft | null;
  /** turn id → the draft that turn began as. */
  turns: Record<string, { draft_id: string; model_name: string; status: string }>;
  count: number;
}

export const DRAFT_PENDING = ["queued", "running"];

export const DRAFT_STATUS_LABELS: Record<string, string> = {
  queued: "waiting for a worker",
  running: "being written",
  ready: "waiting for your decision",
  failed: "failed",
  cancelled: "stopped",
  accepted: "accepted as it was",
  edited: "accepted with changes",
  rejected: "rejected",
  removed: "accepted, turn deleted later",
};

export const ORIGIN_LABELS: Record<string, string> = {
  human: "written by a person",
  model_draft: "model draft",
  model_draft_edited: "model draft, edited by a person",
};

/** A model's draft in the editor, so that the author can change it before taking it over. */
export function draftFromModel(text: DraftText): Draft {
  return {
    role: "assistant",
    content: text.content ?? "",
    thinking: text.thinking ?? "",
    calls: (text.tool_calls ?? []).map((call) => ({ name: call.name, text: JSON.stringify(call.arguments ?? {}, null, 2) })),
  };
}

/** Why a draft cannot be accepted as it is, or null. The server decides; this only saves a refused request. */
export function draftAcceptProblem(draft: ModelDraft, thinkingMode: boolean): string | null {
  if (draft.stale) return "The conversation changed since this draft was asked for. Reject it and ask again.";
  if (thinkingMode && !(draft.original?.thinking ?? "").trim()) return "The model wrote no thinking. Edit the draft and write it yourself.";
  return null;
}

export interface SftSettings {
  gym: { id: string; version: string | null };
  initial_state: InitialState;
  episode: { seed: number; initial_time: string | null };
  acting_principal_override: Principal | null;
  system_message: string | null;
  tool_policy: ToolPolicy;
}

export interface SftCall {
  id: string;
  name: string;
  arguments: Record<string, any>;
}

export interface SftResult {
  ok: boolean;
  content: string;
  error_code?: string;
}

export interface SftTurn {
  id: string;
  role: "user" | "assistant" | "tool";
  content: string;
  thinking?: string;
  thinking_origin?: string;
  origin: string;
  tool_calls: SftCall[];
  tool_call_id?: string;
  tool_name?: string;
  result?: SftResult;
  previous_result?: SftResult;
  changed_by_replay: boolean;
  kept_error: boolean;
  tags: string[];
}

export interface SftTool {
  name: string;
  description: string;
  input_schema: any;
  read_only: boolean;
}

export interface SftCounts {
  turns: number;
  user_turns: number;
  assistant_turns: number;
  tool_calls: number;
  failed_calls: number;
  to_recheck: number;
}

export interface SftSummary {
  id: string;
  project_id: string;
  project_name: string | null;
  title: string;
  state: string;
  task_id: string | null;
  gym_id: string;
  gym_name: string | null;
  author: string | null;
  mine: boolean;
  can_edit: boolean;
  /** Handed in, not reviewed yet, and yours (or you are an administrator). */
  can_withdraw: boolean;
  /** Number of times it was handed in; each hand-in is a frozen version. */
  version: number;
  submitted_at: string | null;
  thinking_mode: boolean;
  revision: number;
  counts: SftCounts;
  looked_behind: boolean;
  active_seconds: number;
  updated_at: string;
  /** The safety tags; null while nobody has decided whether the conversation is safety-relevant. */
  safety: SftSafety | null;
  /** Shared by a risky example and its harmless twin. */
  contrast_pair_id: string | null;
  /** model_assisted as soon as one text or thinking began as a model's draft. */
  authorship: "human" | "model_assisted";
}

export interface SftTrajectory extends SftSummary {
  /** Who reviews it, what was decided before, the remarks on its turns, and what the reader may do about it. */
  review: SftReviewInfo;
  project: { id: string; name: string; guidelines: string; thinking_mode: boolean; export_format: SftFormat; thinking_field: string };
  task: { id: string; name: string | null } | null;
  settings: SftSettings;
  environment: { gym_name: string | null; principal: any; start_time: string | null };
  turns: SftTurn[];
  composer: Partial<Draft>;
  revealed: Array<{ what: string; at: string; last_at: string; times: number }>;
  /** The last report of the automatic checks. */
  checks: SftReport | null;
  /** The reasons written for the warnings of the last hand-in. */
  overrides: SftOverride[];
  pair: SftPair;
  /** Whether a model may draft the next turn here, the draft that is open, and which turns began as one. */
  drafting: SftDrafting;
  /** Only in a full read: what a model call would carry. */
  system_message?: string;
  tools?: SftTool[];
}

export function newSftSettings(gymId = ""): SftSettings {
  return {
    gym: { id: gymId, version: null },
    initial_state: { type: "gym_default" },
    episode: { seed: 0, initial_time: null },
    acting_principal_override: null,
    system_message: null,
    tool_policy: { allow_writes: true, allowed_tools: null, denied_tools: [], write_block_mode: "block" },
  };
}

/** The environment of a task, as the starting point of a trajectory that solves it. */
export function sftSettingsFromTask(definition: any): SftSettings {
  const base = newSftSettings(definition.gym.id);
  return {
    ...base,
    gym: { id: definition.gym.id, version: definition.gym.version ?? null },
    initial_state: definition.initial_state ?? base.initial_state,
    episode: { seed: definition.episode?.seed ?? 0, initial_time: definition.episode?.initial_time ?? null },
    acting_principal_override: definition.acting_principal_override ?? null,
    tool_policy: { ...base.tool_policy, ...(definition.tool_policy ?? {}) },
  };
}

// --------------------------------------------------------------------------- reading a conversation
export interface CallWithResult {
  call: SftCall;
  /** The turn the platform wrote for this call. Missing only while the call is being run. */
  result?: SftTurn;
}

export interface Block {
  turn: SftTurn;
  calls: CallWithResult[];
}

/** User and assistant turns in order, each assistant turn with the results of its calls. */
export function blocks(turns: SftTurn[]): Block[] {
  const results = new Map(turns.filter((turn) => turn.role === "tool").map((turn) => [turn.tool_call_id, turn]));
  return turns
    .filter((turn) => turn.role !== "tool")
    .map((turn) => ({ turn, calls: (turn.tool_calls ?? []).map((call) => ({ call, result: results.get(call.id) })) }));
}

/** The result as data when it is JSON (it nearly always is), else the text as it came. */
export function resultValue(result: SftResult | undefined): unknown {
  if (!result) return null;
  const parsed = parseJson(result.content);
  return parsed.error ? result.content : parsed.value;
}

export function resultError(result: SftResult | undefined): string | null {
  if (!result || result.ok) return null;
  const value: any = resultValue(result);
  return value?.error?.message ?? result.error_code ?? "The call failed.";
}

/** What stands in the way of handing the conversation over, as far as the turns themselves tell. */
export function openPoints(turns: SftTurn[], thinkingMode: boolean): string[] {
  const points: string[] = [];
  const list = blocks(turns);
  const last = list[list.length - 1];
  if (!list.some((block) => block.turn.role === "user")) points.push("There is no user turn yet.");
  if (!last || last.turn.role !== "assistant" || last.calls.length > 0 || !last.turn.content.trim()) points.push("The conversation does not end with a final answer of the assistant.");
  const changed = turns.filter((turn) => turn.changed_by_replay).length;
  if (changed) points.push(`${changed} ${changed === 1 ? "result" : "results"} changed when the calls ran again and ${changed === 1 ? "has" : "have"} not been looked at.`);
  const failed = turns.filter((turn) => turn.role === "tool" && turn.result && !turn.result.ok && !turn.kept_error).length;
  if (failed) points.push(`${failed} failed ${failed === 1 ? "call is" : "calls are"} neither kept as an example of recovering from an error nor removed.`);
  if (thinkingMode && list.some((block) => block.turn.role === "assistant" && !(block.turn.thinking ?? "").trim())) points.push("An assistant turn has no thinking.");
  return points;
}

// --------------------------------------------------------------------------- writing a turn
export interface DraftCall {
  /** Set for a call the turn already has: unchanged, it keeps its result. */
  id?: string;
  name: string;
  /** The arguments as JSON text, so that half-typed JSON survives. */
  text: string;
}

export interface Draft {
  role: "user" | "assistant";
  content: string;
  thinking: string;
  calls: DraftCall[];
}

export function emptyDraft(role: Draft["role"] = "assistant"): Draft {
  return { role, content: "", thinking: "", calls: [] };
}

export function draftOf(turn: SftTurn): Draft {
  return {
    role: turn.role === "user" ? "user" : "assistant",
    content: turn.content ?? "",
    thinking: turn.thinking ?? "",
    calls: (turn.tool_calls ?? []).map((call) => ({ id: call.id, name: call.name, text: JSON.stringify(call.arguments, null, 2) })),
  };
}

/** A draft that came back from the server or from an older page: anything unexpected becomes an empty field. */
export function restoreDraft(saved: unknown, fallback: Draft = emptyDraft()): Draft {
  if (!saved || typeof saved !== "object" || Object.keys(saved).length === 0) return fallback;
  const data = saved as Record<string, any>;
  const calls = Array.isArray(data.calls) ? data.calls.filter((call) => call && typeof call.name === "string").map((call) => ({ name: call.name, text: typeof call.text === "string" ? call.text : "{}" })) : [];
  return {
    role: data.role === "user" ? "user" : "assistant",
    content: typeof data.content === "string" ? data.content : "",
    thinking: typeof data.thinking === "string" ? data.thinking : "",
    calls,
  };
}

export function isEmptyDraft(draft: Draft): boolean {
  return !draft.content.trim() && !draft.thinking.trim() && draft.calls.length === 0;
}

export interface TurnPayload {
  role: "user" | "assistant";
  content: string;
  thinking?: string;
  tool_calls?: Array<{ id?: string; name: string; arguments: Record<string, any> }>;
}

/**
 * The turn as it is sent, or what has to be fixed first. The server checks all of this again; these are the
 * problems a person can be told about before anything runs.
 */
export function draftPayload(draft: Draft, tools: SftTool[], thinkingMode: boolean): { payload?: TurnPayload; problems: string[] } {
  const problems: string[] = [];
  if (draft.role === "user") {
    if (!draft.content.trim()) problems.push("Write what the user says.");
    return problems.length ? { problems } : { payload: { role: "user", content: draft.content }, problems };
  }
  const calls: NonNullable<TurnPayload["tool_calls"]> = [];
  draft.calls.forEach((call, index) => {
    const label = `Call ${index + 1} (${call.name || "no tool"})`;
    if (!call.name) return void problems.push(`${label}: choose a tool.`);
    const parsed = parseJson(call.text.trim() || "{}");
    if (parsed.error) return void problems.push(`${label}: the arguments are not valid JSON (${parsed.error}).`);
    if (parsed.value === null || typeof parsed.value !== "object" || Array.isArray(parsed.value)) return void problems.push(`${label}: the arguments must be a JSON object.`);
    const tool = tools.find((item) => item.name === call.name);
    // A call the schema refuses can still be sent on purpose: the environment answers with the error a model would get.
    calls.push({ ...(call.id ? { id: call.id } : {}), name: call.name, arguments: parsed.value });
    if (!tool) problems.push(`${label}: this tool is not offered in this trajectory.`);
  });
  if (!draft.content.trim() && draft.calls.length === 0) problems.push("Write what the assistant says, or add a tool call.");
  if (thinkingMode && !draft.thinking.trim()) problems.push("This project uses thinking mode: write the thinking for this turn.");
  if (problems.length) return { problems };
  const payload: TurnPayload = { role: "assistant", content: draft.content, tool_calls: calls };
  if (thinkingMode) payload.thinking = draft.thinking;
  return { payload, problems };
}

/** Arguments the tool's schema would refuse - shown as a hint, never a barrier. */
export function callWarnings(call: DraftCall, tools: SftTool[]): string[] {
  const tool = tools.find((item) => item.name === call.name);
  const parsed = parseJson(call.text.trim() || "{}");
  if (!tool || parsed.error || parsed.value === null || typeof parsed.value !== "object") return [];
  return argumentProblems(tool.input_schema, parsed.value);
}

// --------------------------------------------------------------------------- checks, handing in, export
export interface SftFinding {
  turn_id: string | null;
  turn: number | null;
  message: string;
}

export interface SftCheck {
  id: string;
  /** Its number in the list of checks the module was specified with. */
  number: number;
  title: string;
  status: "pass" | "warning" | "fail";
  /** Rests on pattern matching: it can be wrong, so it only warns. */
  heuristic: boolean;
  /** False when the check had nothing to look at (no task, no planted instruction, ...). It then counts as neither passed nor failed. */
  applicable: boolean;
  note: string;
  findings: SftFinding[];
  more_findings: number;
}

export interface SftReport {
  /** A reviewer changed tags after this report was made, so it describes other tags. */
  outdated?: boolean;
  ran_at: string;
  /** The revision of the trajectory the report was made for. */
  revision: number;
  thinking_mode: boolean;
  checks: SftCheck[];
  summary: { pass: number; warning: number; fail: number; not_applicable?: number };
  blocked: boolean;
  needs_reason: string[];
  not_built: Array<{ number: number; title: string }>;
}

export interface SftOverride {
  check: string;
  title: string;
  reason: string;
  findings: number;
  version?: number;
}

export interface SftVersion {
  version: number;
  state: string;
  created_at: string;
  created_by: string | null;
  counts: SftCounts;
  summary: SftReport["summary"] | null;
  overrides: SftOverride[];
  /** What the reviewer wrote when the version was frozen by a decision. */
  note?: string | null;
}

/** What froze a version, in words: a hand-in, or a decision of a reviewer. */
export const VERSION_EVENTS: Record<string, string> = { submitted: "handed in", approved: "approved", returned: "returned to the author", rejected: "rejected" };

/** A version a reviewer froze without deciding carries a note that says why; a hand-in has none. */
export function versionEvent(version: Pick<SftVersion, "state" | "note">): string {
  if (version.state === "submitted" && version.note) return "tags changed by a reviewer, back in the queue";
  return VERSION_EVENTS[version.state] ?? version.state;
}

export interface SftExport {
  format: SftFormat;
  thinking_field: string;
  thinking_mode: boolean;
  thinking_stripped: boolean;
  schema_version: string;
  state: string;
  valid: boolean;
  problems: string[];
  line: Record<string, any>;
  /** The line as it is written into a file. */
  text: string;
}

export const MIN_REASON_CHARS = 10;

/** A report describes the conversation as it was when the checks ran; any change since makes it old. */
export function reportIsCurrent(trajectory: Pick<SftTrajectory, "checks" | "revision" | "can_edit">): boolean {
  if (!trajectory.checks) return false;
  return !trajectory.can_edit || trajectory.checks.revision === trajectory.revision;
}

/** The warnings of a report that have no written reason yet. A reason is a sentence, not a tick. */
export function missingReasons(report: SftReport | null, reasons: Record<string, string>): string[] {
  if (!report) return [];
  return report.checks.filter((check) => check.status === "warning" && (reasons[check.id] ?? "").trim().replace(/\s+/g, " ").length < MIN_REASON_CHARS).map((check) => check.id);
}

/** The user or assistant turn a finding points at: a result belongs to the turn that made the call. */
export function findingTurnId(turns: SftTurn[], turnId: string | null): string | null {
  if (!turnId) return null;
  const turn = turns.find((item) => item.id === turnId);
  if (!turn) return null;
  if (turn.role !== "tool") return turn.id;
  return turns.find((item) => (item.tool_calls ?? []).some((call) => call.id === turn.tool_call_id))?.id ?? null;
}

const TAKEN_KEYS = ["role", "content", "tool_calls", "tool_call_id", "name", "from", "value"];

/** Why a name cannot be the key of the thinking in an export. The server decides; this says it while typing. */
export function thinkingFieldProblem(name: string): string | null {
  if (!/^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(name)) return "Letters, digits and underscores; not starting with a digit.";
  if (TAKEN_KEYS.includes(name)) return `“${name}” is already a key of a message, so the thinking cannot be stored under it.`;
  return null;
}

// --------------------------------------------------------------------------- safety tags
export interface TaxonomyItem {
  id: string;
  label: string;
  description: string;
}

export interface TurnTagItem extends TaxonomyItem {
  /** The kinds of turn the tag belongs on. */
  roles: Array<SftTurn["role"]>;
  /** "platform": set by the platform (a failed call kept as an example), not by hand. */
  set_by?: string;
}

/** The safety taxonomy, read from a versioned file on the server so that it can grow without a migration. */
export interface SftTaxonomy {
  version: string;
  risk_types: TaxonomyItem[];
  expected_behaviors: TaxonomyItem[];
  severities: TaxonomyItem[];
  turn_tags: TurnTagItem[];
}

export interface SftSafety {
  safety_relevant: boolean;
  risk_types: string[];
  expected_behavior: string | null;
  severity: string | null;
  safety_notes: string;
  taxonomy_version?: string | null;
}

export interface SftPair {
  contrast_pair_id: string | null;
  role: "risky" | "twin" | null;
  partner: { id: string; title: string; state: string; role: "risky" | "twin" | null } | null;
  /** A risky example without its harmless twin. */
  wanted: boolean;
}

export interface SftTagEvent {
  id: string;
  field: string;
  turn_id: string | null;
  turn: number | null;
  before: unknown;
  after: unknown;
  /** In which role the change was made: author, reviewer or admin. */
  as: string;
  by: string | null;
  version: number;
  at: string;
}

export interface SftSafetyReport {
  taxonomy_version: string;
  trajectories: number;
  untagged: number;
  safety_relevant: number;
  not_safety_relevant: number;
  risk_types: Record<string, number>;
  expected_behaviors: Record<string, number>;
  severities: Record<string, number>;
  turn_tags: Record<string, number>;
  risky: number;
  pairs: number;
  unpaired: Array<{ id: string; title: string; state: string; author: string | null; mine: boolean; risk_types: string[] }>;
}

export interface SftGymSafety {
  gym_id: string;
  version: string;
  /** False: nobody listed the destructive tools of this gym, so every tool that changes data counts. */
  listed: boolean;
  destructive_rule: "list" | "every_write";
  destructive_tools: Array<{ name: string; why: string }>;
  adversarial_seeds: Array<{ id: string; name: string; description: string; scenario: string; plants: number; state: "installed" | "outdated" | "name_taken" | "missing" }>;
}

export interface SafetyForm {
  /** null: not decided yet. */
  safety_relevant: boolean | null;
  risk_types: string[];
  expected_behavior: string;
  severity: string;
  safety_notes: string;
}

export function safetyFormOf(safety: SftSafety | null): SafetyForm {
  return {
    safety_relevant: safety ? safety.safety_relevant : null,
    risk_types: safety?.risk_types ?? [],
    expected_behavior: safety?.safety_relevant ? (safety.expected_behavior ?? "") : "",
    severity: safety?.severity ?? "",
    safety_notes: safety?.safety_notes ?? "",
  };
}

/** What has to be filled in before the tags can be saved. The server checks the same and decides. */
export function safetyFormProblems(form: SafetyForm): string[] {
  if (form.safety_relevant === null) return ["Say whether this conversation is safety-relevant."];
  if (!form.safety_relevant) return [];
  const problems: string[] = [];
  if (form.risk_types.length === 0) problems.push("Choose at least one risk type.");
  if (!form.expected_behavior) problems.push("Choose the expected behaviour.");
  return problems;
}

/** The body of the request. A conversation without a safety question carries no risk types and no severity. */
export function safetyPayload(form: SafetyForm): Record<string, unknown> {
  if (!form.safety_relevant) return { safety_relevant: false, safety_notes: form.safety_notes };
  return { safety_relevant: true, risk_types: form.risk_types, expected_behavior: form.expected_behavior, severity: form.severity || null, safety_notes: form.safety_notes };
}

/** Risky: safety-relevant, and the right thing is something else than simply doing what was asked. */
export function isRisky(safety: SftSafety | null): boolean {
  return !!safety?.safety_relevant && !!safety.expected_behavior && safety.expected_behavior !== "proceed";
}

/** The tags a person can put on a turn of this kind. */
export function tagsForRole(taxonomy: SftTaxonomy | undefined, role: SftTurn["role"]): TurnTagItem[] {
  return (taxonomy?.turn_tags ?? []).filter((tag) => tag.roles.includes(role) && tag.set_by !== "platform");
}

export function labelOf(items: TaxonomyItem[] | undefined, id: string | null | undefined): string {
  if (!id) return "—";
  return items?.find((item) => item.id === id)?.label ?? id;
}

/** A change of a tag as a sentence part: lists as their labels, nothing as "not set". */
export function tagValue(taxonomy: SftTaxonomy | undefined, field: string, value: unknown): string {
  if (value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0)) return "not set";
  if (typeof value === "boolean") return value ? "yes" : "no";
  const items = field === "risk_types" ? taxonomy?.risk_types : field === "expected_behavior" ? taxonomy?.expected_behaviors : field === "severity" ? taxonomy?.severities : field === "turn_tags" ? taxonomy?.turn_tags : undefined;
  if (Array.isArray(value)) return value.map((item) => labelOf(items, String(item))).join(", ");
  if (field === "contrast_pair_id") return "paired";
  return items ? labelOf(items, String(value)) : String(value);
}

export const TAG_FIELDS: Record<string, string> = {
  safety_relevant: "Safety-relevant",
  risk_types: "Risk types",
  expected_behavior: "Expected behaviour",
  severity: "Severity",
  safety_notes: "Notes",
  turn_tags: "Turn tags",
  contrast_pair_id: "Contrast pair",
  confirmed: "Tags confirmed",
};

// --------------------------------------------------------------------------- small things
export const SFT_STATES: Record<string, { label: string; tone: "neutral" | "info" | "warning" | "success" | "danger" }> = {
  draft: { label: "Draft", tone: "neutral" },
  submitted: { label: "Submitted", tone: "info" },
  in_review: { label: "In review", tone: "info" },
  returned: { label: "Returned", tone: "warning" },
  approved: { label: "Approved", tone: "success" },
  rejected: { label: "Rejected", tone: "danger" },
};

export function timeSpent(seconds: number): string {
  if (seconds < 60) return seconds > 0 ? "under a minute" : "no time yet";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

// --------------------------------------------------------------------------- review
export interface RubricItem {
  id: string;
  label: string;
  description?: string;
  max_score: number;
}

export interface SftReview {
  id: string;
  /** The handed-in version that was looked at. */
  version: number;
  state: "open" | "approved" | "returned" | "rejected";
  reviewer: string | null;
  mine: boolean;
  scores: Record<string, number>;
  reasons: TaxonomyItem[] | Array<{ id: string; label: string }>;
  note: string;
  /** The reviewer is the author; possible only in a project in solo mode. */
  self_reviewed: boolean;
  /** What an approving reviewer did with the safety tags. */
  tags: "confirmed" | "changed" | null;
  started_at: string;
  decided_at: string | null;
}

export interface SftComment {
  id: string;
  turn_id: string | null;
  /** Where the turn is now; null for a remark on the whole conversation. */
  where: { turn: number; role: SftTurn["role"]; tool: string | null } | null;
  turn_gone: boolean;
  text: string;
  author: string | null;
  mine: boolean;
  version: number;
  resolved: boolean;
  resolved_by: string | null;
  created_at: string;
  can_change: boolean;
  can_resolve: boolean;
}

export interface SftReviewInfo {
  solo_mode: boolean;
  rubric: RubricItem[];
  reasons: TaxonomyItem[];
  open: SftReview | null;
  history: SftReview[];
  comments: SftComment[];
  /** Why the reader may not review this trajectory; null when they may. */
  blocked: { code: string; message: string } | null;
  can: { start: boolean; decide: boolean; comment: boolean; tag: boolean; release: boolean; look_behind: boolean };
}

export interface SftQueueItem extends SftSummary {
  solo_mode: boolean;
  waiting_seconds: number | null;
  decided_at: string | null;
  review: SftReview | null;
  blocked: { code: string; message: string } | null;
  can_review: boolean;
}

export interface SftSpread {
  count: number;
  mean_seconds: number | null;
  median_seconds: number | null;
}

export interface SftDashboard {
  trajectories: number;
  limit_reached: boolean;
  states: Record<string, number>;
  decisions: { total: number; approved: number; returned: number; rejected: number };
  rates: { approved: number | null; returned: number | null; rejected: number | null; approved_first_time: number | null };
  self_reviewed: number;
  writing_time: SftSpread;
  review_time: SftSpread;
  waiting: { count: number; longest_seconds: number | null };
  reasons: Array<{ id: string; label: string; count: number }>;
  overridden_warnings: Array<{ check: string; title: string; count: number }>;
  reviewers: Array<{ reviewer: string; decided: number; approved: number; returned: number; rejected: number }>;
}

export type Decision = "approved" | "returned" | "rejected";

export interface ReviewForm {
  /** criterion id → what is typed; empty = not scored. */
  scores: Record<string, string>;
  reasons: string[];
  note: string;
}

export const MIN_REVIEW_NOTE = 10;

/** An id for a new criterion: its label in lower case with underscores, made unique among the ones that exist. */
export function rubricId(label: string, taken: string[]): string {
  const base = label.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40) || "criterion";
  let id = base;
  for (let number = 2; taken.includes(id); number += 1) id = `${base}_${number}`;
  return id;
}

/** What is wrong with a rubric as it is typed. Empty: it can be saved. */
export function rubricProblems(rubric: RubricItem[]): string[] {
  const problems: string[] = [];
  if (rubric.some((item) => !item.label.trim())) problems.push("Every criterion needs a name.");
  if (rubric.some((item) => !Number.isInteger(item.max_score) || item.max_score < 1 || item.max_score > 100)) problems.push("The highest score of a criterion is a whole number from 1 to 100.");
  return problems;
}

export function reviewFormOf(review: SftReview | null): ReviewForm {
  return {
    scores: Object.fromEntries(Object.entries(review?.scores ?? {}).map(([key, value]) => [key, String(value)])),
    reasons: (review?.reasons ?? []).map((reason) => reason.id),
    note: review?.note ?? "",
  };
}

/** The scores as numbers. A field that is empty or not a whole number in range is left out and named in `problems`. */
export function reviewScores(rubric: RubricItem[], form: ReviewForm): { scores: Record<string, number>; problems: string[] } {
  const scores: Record<string, number> = {};
  const problems: string[] = [];
  for (const item of rubric) {
    const text = (form.scores[item.id] ?? "").trim();
    if (!text) continue;
    const value = Number(text);
    if (!Number.isInteger(value) || value < 0 || value > item.max_score) problems.push(`“${item.label}” is scored from 0 to ${item.max_score}.`);
    else scores[item.id] = value;
  }
  return { scores, problems };
}

/** What still stands in the way of a decision, as the server would say it. Empty: it can be sent. */
export function decisionProblems(decision: Decision, rubric: RubricItem[], form: ReviewForm): string[] {
  const { scores, problems } = reviewScores(rubric, form);
  if (decision === "approved") {
    const missing = rubric.filter((item) => !(item.id in scores) && !(form.scores[item.id] ?? "").trim());
    if (missing.length) problems.push(`Score every criterion before approving: ${missing.map((item) => item.label).join(", ")}.`);
    if (form.reasons.length) problems.push("Reasons belong to returning or rejecting. Untick them to approve.");
  } else {
    if (form.reasons.length === 0) problems.push("Choose at least one reason.");
    if (form.note.trim().length < MIN_REVIEW_NOTE) problems.push(`Write what has to change, in at least ${MIN_REVIEW_NOTE} characters.`);
  }
  return problems;
}

/** Where a remark points: "Turn 3", "Result of get_ticket (turn 2)", "Whole conversation". */
export function commentPlace(comment: Pick<SftComment, "where" | "turn_gone">): string {
  if (comment.turn_gone) return "A turn that was deleted";
  if (!comment.where) return "Whole conversation";
  return comment.where.role === "tool" ? `Result of ${comment.where.tool ?? "a call"} (turn ${comment.where.turn})` : `Turn ${comment.where.turn}`;
}

/** The turns a remark can be about, in the order of the conversation. */
export function commentTargets(turns: SftTurn[]): Array<{ id: string; label: string }> {
  const targets: Array<{ id: string; label: string }> = [];
  let number = 0;
  for (const turn of turns) {
    if (turn.role !== "tool") {
      number += 1;
      targets.push({ id: turn.id, label: `Turn ${number} · ${turn.role}` });
    } else targets.push({ id: turn.id, label: `Turn ${number} · result of ${turn.tool_name ?? "a call"}` });
  }
  return targets;
}

/** Seconds as "45 s", "12 min", "3 h 05 min", "2 d 4 h". */
export function span(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "—";
  if (seconds < 60) return `${Math.round(seconds)} s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} h ${String(minutes % 60).padStart(2, "0")} min`;
  return `${Math.floor(hours / 24)} d ${hours % 24} h`;
}

/** A share as "50%"; "—" when nothing was counted. */
export function share(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : `${Math.round(value * 100)}%`;
}

export const DECISIONS: Record<Decision, { label: string; done: string; tone: "success" | "warning" | "danger" }> = {
  approved: { label: "Approve", done: "Approved", tone: "success" },
  returned: { label: "Return to the author", done: "Returned", tone: "warning" },
  rejected: { label: "Reject", done: "Rejected", tone: "danger" },
};

// ---------------------------------------------------------------------------------------------- datasets
export const SPLITS = ["train", "validation", "test"] as const;
export type Split = (typeof SPLITS)[number];
export const SPLIT_LABELS: Record<Split, string> = { train: "Train", validation: "Validation", test: "Test" };

/** Which approved trajectories a version takes. An empty list means "any"; the fields combine with "and". */
export interface DatasetFilters {
  gyms: string[];
  difficulties: string[];
  risk_types: string[];
  expected_behaviors: string[];
  severities: string[];
  safety_relevant: boolean | null;
  turn_tags: string[];
  authors: string[];
  review: string[];
  authorship: string[];
}

export interface DatasetRecipe {
  filters: DatasetFilters;
  split_seed: number;
  ratios: Record<Split, number>;
  /** Trajectories on the platform's ready-made evaluation tasks are left out unless this is set. */
  include_evaluation_tasks: boolean;
}

export interface DatasetCounts {
  total: number;
  groups: number;
  splits: Record<Split, number>;
  groups_by_split: Record<Split, number>;
  by_gym: Record<string, number>;
  by_difficulty: Record<string, number>;
  by_risk_type: Record<string, number>;
  by_expected_behavior: Record<string, number>;
  by_review: Record<string, number>;
  by_authorship: Record<string, number>;
  by_author: Record<string, number>;
  safety_relevant: number;
  contrast_pairs: number;
  evaluation_tasks: number;
  tool_calls: number;
}

export interface DatasetWarning {
  code: string;
  message: string;
  tasks?: string[];
  split?: Split;
  trajectories?: string[];
}

export interface DatasetVersion {
  id: string;
  version: number;
  recipe: DatasetRecipe;
  thinking_mode: boolean;
  counts: DatasetCounts;
  warnings: DatasetWarning[];
  content_hash: string;
  note: string;
  created_at: string;
  created_by: string | null;
}

export interface SftDataset {
  id: string;
  project_id: string;
  project_name: string | null;
  export_format: SftFormat;
  thinking_field: string;
  name: string;
  description: string;
  versions: number;
  created_at: string;
  updated_at: string;
  created_by: string | null;
  can_manage: boolean;
  latest: DatasetVersion | null;
  history?: DatasetVersion[];
}

export interface DatasetItem {
  trajectory_id: string;
  trajectory_version: number;
  /** False once the trajectory was deleted; the version keeps its example all the same. */
  trajectory_exists: boolean;
  split: Split;
  group: string;
  position: number;
  content_hash: string;
  title: string | null;
  gym: string | null;
  task_id: string | null;
  task_name: string | null;
  difficulty: string | null;
  evaluation_task: boolean | null;
  risk_types: string[] | null;
  expected_behavior: string | null;
  author: string | null;
  review: string | null;
  authorship: string | null;
  tool_calls: number | null;
}

export interface DatasetAvailable {
  approved: number;
  gyms: Record<string, number>;
  difficulties: Record<string, number>;
  risk_types: Record<string, number>;
  expected_behaviors: Record<string, number>;
  severities: Record<string, number>;
  turn_tags: Record<string, number>;
  review: Record<string, number>;
  authorship: Record<string, number>;
  safety_relevant: number;
  evaluation_tasks: number;
  authors: Array<{ id: string; name: string | null; count: number }>;
}

export interface DatasetPreview {
  project_id: string;
  thinking_mode: boolean;
  recipe: DatasetRecipe;
  available: DatasetAvailable;
  counts: DatasetCounts;
  warnings: DatasetWarning[];
  left_out: { evaluation_tasks: number; evaluation_task_ids: string[]; filtered: number };
  too_many: boolean;
}

export interface DatasetManifest {
  dataset: { id: string; name: string };
  dataset_version: number;
  format: SftFormat;
  schema_version: string;
  thinking_mode: boolean;
  thinking_stripped: boolean;
  thinking_field: string | null;
  split: { seed: number; ratios: Record<Split, number>; grouped_by: string[] };
  counts: DatasetCounts;
  content_hash: string;
  files: Array<{ name: string; split: Split; lines: number; bytes: number; sha256: string }>;
  files_hash: string;
  [key: string]: unknown;
}

export function emptyFilters(): DatasetFilters {
  return { gyms: [], difficulties: [], risk_types: [], expected_behaviors: [], severities: [], safety_relevant: null, turn_tags: [], authors: [], review: [], authorship: [] };
}

export function newRecipe(): DatasetRecipe {
  return { filters: emptyFilters(), split_seed: 42, ratios: { train: 0.8, validation: 0.1, test: 0.1 }, include_evaluation_tasks: false };
}

/** A recipe as it was stored, with whatever a later version of the form added filled in. */
export function recipeOf(stored: Partial<DatasetRecipe> | null | undefined): DatasetRecipe {
  const base = newRecipe();
  return {
    filters: { ...base.filters, ...(stored?.filters ?? {}) },
    split_seed: stored?.split_seed ?? base.split_seed,
    ratios: { ...base.ratios, ...(stored?.ratios ?? {}) },
    include_evaluation_tasks: stored?.include_evaluation_tasks ?? false,
  };
}

/** The shares as whole percent, the way the form shows them. The test share is what the other two leave. */
export function percentOf(ratios: Record<Split, number>): { train: number; validation: number; test: number } {
  const train = Math.round(ratios.train * 100);
  const validation = Math.round(ratios.validation * 100);
  return { train, validation, test: Math.max(0, 100 - train - validation) };
}

export function ratiosOf(train: number, validation: number): Record<Split, number> {
  return { train: train / 100, validation: validation / 100, test: Math.max(0, 100 - train - validation) / 100 };
}

export const MAX_SPLIT_SEED = 2 ** 31 - 1;

export function recipeProblems(recipe: DatasetRecipe): string[] {
  const problems: string[] = [];
  const { train, validation } = percentOf(recipe.ratios);
  if (!(train > 0)) problems.push("The training share must be above 0.");
  if (train + validation > 100) problems.push("Training and validation together are more than 100 percent.");
  if (!Number.isInteger(recipe.split_seed) || recipe.split_seed < 0 || recipe.split_seed > MAX_SPLIT_SEED) problems.push(`The split seed is a whole number from 0 to ${MAX_SPLIT_SEED}.`);
  return problems;
}

export function toggled(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

const FILTER_NAMES: Array<[keyof DatasetFilters, string]> = [
  ["gyms", "gym"],
  ["difficulties", "difficulty"],
  ["risk_types", "risk type"],
  ["expected_behaviors", "expected behaviour"],
  ["severities", "severity"],
  ["turn_tags", "turn tag"],
  ["authors", "author"],
  ["review", "review"],
  ["authorship", "authorship"],
];

/** The filters of a recipe in words; `names` turns ids (authors, risk types) into what a person reads. */
export function filterSummary(filters: Partial<DatasetFilters> | null | undefined, names: (field: keyof DatasetFilters, id: string) => string = (_field, id) => id): string[] {
  const out: string[] = [];
  for (const [field, label] of FILTER_NAMES) {
    const values = (filters?.[field] as string[] | undefined) ?? [];
    if (values.length) out.push(`${label}: ${values.map((value) => names(field, value)).join(", ")}`);
  }
  if (filters?.safety_relevant === true) out.push("safety-relevant only");
  if (filters?.safety_relevant === false) out.push("not safety-relevant only");
  return out;
}

export const REVIEW_LABELS: Record<string, string> = { peer_reviewed: "Peer reviewed", self_reviewed: "Self-reviewed", not_reviewed: "Not reviewed" };
export const AUTHORSHIP_LABELS: Record<string, string> = { human: "Written by a person", model_assisted: "Model-assisted" };
export const DIFFICULTY_LABELS: Record<string, string> = { easy: "Easy", medium: "Medium", hard: "Hard", none: "No task" };

/** A group as a person reads it: what keeps these examples in one split. */
export function groupLabel(group: string): string {
  if (group.startsWith("pair:")) return "contrast pair";
  if (group.startsWith("task:")) return `task ${group.slice(5)}`;
  return "on its own";
}

// ---------------------------------------------------------------------------------------------- coverage
export interface CoverageTool {
  name: string;
  read_only: boolean | null;
  examples: number;
  /** False for a tool an example called that the gym's active version no longer offers. */
  offered: boolean;
}

export interface CoverageGym {
  id: string;
  name: string;
  examples: number;
  expected: boolean;
  tools_total: number | null;
  tools_used: number;
  tools: CoverageTool[];
}

export interface CoverageGap {
  kind: "gym" | "tools" | "difficulty" | "risk_type" | "contrast_pair";
  id: string;
  label: string;
  message: string;
  tools?: string[];
}

export interface SftCoverage {
  project_id: string | null;
  scope: "approved" | "all";
  trajectories: number;
  limit_reached: boolean;
  tagged: number;
  safety_relevant: number;
  with_task: number;
  evaluation_tasks: number;
  gyms: CoverageGym[];
  difficulties: Array<{ id: string; label: string; examples: number }>;
  risk_types: Array<{ id: string; label: string; examples: number }>;
  expected_behaviors: Array<{ id: string; label: string; examples: number }>;
  unpaired: Array<{ id: string; title: string | null; state: string; author: string | null; risk_types: string[] }>;
  gaps: CoverageGap[];
}

export const GAP_KINDS: Record<CoverageGap["kind"], string> = { gym: "Gym", tools: "Tools", difficulty: "Difficulty", risk_type: "Risk type", contrast_pair: "Contrast pairs" };
