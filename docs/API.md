# HTTP API

The complete, always-current reference is the OpenAPI document served by the API itself:

- interactive: `http://localhost:8000/api/docs`
- machine-readable: `http://localhost:8000/api/openapi.json`

The JSON documents exchanged (tasks, tool definitions, step results, run records, evaluation reports,
training-export records, …) are defined by the contracts in `packages/core` and published as JSON Schema in
[`schemas/`](../schemas). This page is the map.

## Conventions

- Everything lives under `/api`. The environment contract is additionally served at the root (`/envs/...`).
- **Authentication:** a session cookie (set by `POST /api/auth/login`), or `Authorization: Bearer <token>`,
  or an API key as `Authorization: Bearer rlg_…` / `X-API-Key: rlg_…`. API keys carry their owner's role.
- **Roles:** `viewer` (read), `researcher` (create and run), `admin` (manage). See
  [SECURITY.md](SECURITY.md#3-authorization-rbac) for the per-operation matrix.
- **Errors** always have the same shape, with a request id that also appears in the server logs:

  ```json
  {"error": {"code": "VALIDATION_ERROR", "message": "…", "details": {"field": "definition.user_prompt"}, "request_id": "01J…"}}
  ```

  `401` not signed in · `403` role too low · `404` not found · `409` state conflict (e.g. the run has already
  finished) · `413` upload too large · `422` invalid input · `429` rate limited (`Retry-After`).
- **Lists** return `{items, total, page, page_size, has_more}` and accept `page`, `page_size`.
- **Long work is asynchronous:** runs, batches, validations, reviews and the answers in a chat are queued
  (`201` / `202`) and executed by workers. Poll the resource or follow its event stream.
- A tool call that fails is **not** an HTTP error: `step` returns `200` with `info.tool_status = "error"` and a
  standard `info.error_code` (`VALIDATION_ERROR`, `NOT_FOUND`, `PERMISSION_DENIED`, `INVALID_TRANSITION`,
  `CONFLICT`, `LIMIT_EXCEEDED`, `WRITE_DISABLED`, `INTERNAL_ERROR`) — exactly what a model would see.

## Environment contract (for external trainers)

| | |
|---|---|
| `POST /envs` | create an isolated instance and reset it. Body: `gym_id` (or `task_id`), optional `version`, `seed`, `initial_state`, `episode_config`, `label`, `kind` (`api`, `explorer`, `recording`). Returns `{instance, observation, episode}`. |
| `POST /envs/{id}/reset` | `{seed?, initial_state?, episode_config?}` → first observation |
| `POST /envs/{id}/step` | `{"tool_name": "...", "arguments": {...}}` or `{"type": "final_answer", "content": "..."}` → `{observation, reward, terminated, truncated, info}` |
| `POST /envs/{id}/tools/{tool}` | shorthand for a tool step; the body is the tool's arguments |
| `GET /envs/{id}/tools/{tool}/samples` | ready-made arguments for a tool, tried on the instance's current state (see [Sample arguments](#sample-arguments)) |
| `POST /envs/{id}/close` | end the episode (the instance stays inspectable) |
| `GET /envs/{id}` · `/state` · `/diff` · `/trajectory` | episode status; tables and rows with change markers; row-level diff against the initial snapshot; recorded calls (and the successful ones as an oracle solution) |
| `POST /envs/{id}/snapshot` · `/snapshots` | the contract's `state_snapshot()`; save a named snapshot |
| `DELETE /envs/{id}` | delete the instance and its database copy |

With `task_id`, the task's initial state, acting principal, tool policy and limits apply, and the final step's
`reward` and `info.evaluation` come from the task's verifiers. Same seed + same actions ⇒ same state hash.

`info.state_diff` sums up everything that differs from the start of the episode; `info.step_changes` only what
this one step changed (`null` when the step could not change anything).

### Sample arguments

`GET /envs/{id}/tools/{tool}/samples` and `GET /api/gyms/{id}/tools/{tool}/samples?seed_id=&version=` return

```json
{"tool_name": "set_ticket_priority",
 "samples": [{"label": "…", "origin": "author | test_case | generated", "arguments": {"ticket_id": "T-1001", "priority": "low"},
              "works": true, "note": "", "before": []}],
 "errors": []}
```

`works` says whether the call succeeded when it was tried on that instance: `true`, `false` (`note` has the
reason) or `null` (not tried). A trial is always undone. It is always `null` for samples from a seed database, where
values are only looked up, and for the tools of uploaded gyms, whose containers cannot undo a call.
`before` lists calls that have to be made first, because the database does not yet contain what this call needs.
`errors` lists the ways the tool is known to refuse a call, taken from its test cases: `[{"code": "NOT_FOUND",
"when": ["…"]}]`.

## Runs

| | |
|---|---|
| `POST /api/runs` | `{task_id, model_id, seed?}` → the run (status `queued`) with its frozen configuration |
| `GET /api/runs` | history; filters `q, status, gym_id, model_id, task_id, batch_id, difficulty, category, benchmark, provider, success, scripted (include/exclude/only), since, until`, `sort` |
| `GET /api/runs/{id}` | record: status, outcome, evaluation report, frozen configuration |
| `GET /api/runs/{id}/events?after=&limit=` | trajectory steps (`schemas/trajectory_step.schema.json`) |
| `GET /api/runs/{id}/stream` | **Server-sent events**: `step` (with `id: <seq>`), `status`, `end`. Reconnect with `Last-Event-ID` or `?after=<seq>`; events are replayed from the database, so nothing is lost or duplicated. |
| `POST /api/runs/{id}/control` | `{"action": "pause" | "resume" | "stop" | "cancel"}` — stop = interrupt and evaluate; cancel = no evaluation |
| `POST /api/runs/{id}/rerun` | `{"mode": "frozen" | "current"}` |
| `GET /api/runs/{id}/state` · `/diff` · `POST …/query` | environment state with change markers; diff; read-only SQL |
| `GET /api/runs/compare?ids=…&ids=…` | 2–4 runs: configuration diff, steps aligned, verifier diff, final-state diff |
| `GET /api/runs/{id}/export?format=record|native|openai|anthropic` | full record or one training example |

## Rollouts and analytics

| | |
|---|---|
| `GET /api/benchmarks` | named task sets with validation counts |
| `POST /api/batches` | `{name?, benchmark | task_ids, model_ids, repeats, concurrency?, seed_mode, allow_unvalidated?}` |
| `GET /api/batches/{id}/results` | overall metrics, `consistency` (pass@k, pass^k), by model / task / difficulty, task × model matrix, verifier failures |
| `GET /api/batches/{id}/stream` · `POST …/cancel` · `GET …/export?format=csv|json|jsonl` | progress events; cancel; exports |
| `GET /api/dashboard` · `GET /api/analytics` | aggregates over stored runs (`include_scripted` defaults to the runtime setting, normally `false`) |
| `GET /api/analytics/export?section=&format=csv|json` | one analytics table |
| `GET /api/exports/training` | JSONL stream of training examples; filters by gym, model, task, benchmark, difficulty, `success_only`, `min_reward`; `format=native|openai|anthropic` |

Metric definitions (also returned in the `definitions` field of the responses): a *counted* run is finished
and not cancelled; `success_rate = succeeded / counted`; `pass@k = 1 − C(n−c, k) / C(n, k)` and
`pass^k = C(c, k) / C(n, k)` per (task, model) with `n` counted runs and `c` successes, averaged over pairs
with `n ≥ k`. A rate with no counted run is `null`.

## Catalogue

| | |
|---|---|
| `GET /api/gyms` · `/gyms/{id}` · `/gyms/{id}/tools` · `GET /api/tools` | gyms, documentation data, tool definitions; all tools across gyms |
| `GET|PUT /api/gyms/{id}/system-message` | the system message new tasks and chats of the gym start from: `{content, source, …}`; `PUT {"content": "…"}` replaces it, `{"content": null}` restores the one the gym ships. Existing tasks and chats keep theirs |
| `GET /api/gyms/{id}/database` · `…/tables/{table}` · `POST …/query` · `POST …/reset` (admin) | schema, rows and read-only SQL of one seed database (`?seed_id=`, default: the gym's default one); `reset` rebuilds it from its seed (`?all_seeds=true` for every one) |
| `POST /api/gyms/upload` → `…/versions/{v}/tools` → `…/database` (+ `/check`, `PUT`) → `POST …/validate` → `POST …/activate` (admin) | the registration flow of an uploaded package |
| `GET /api/gyms/example-package` | the example gym as a ZIP |
| `GET /api/gyms/{id}/handover?seed_id=&version=&parts=&secrets=hidden|kept` | researcher. One ZIP for handing a gym to somebody outside: `README.md`, `manifest.json` (gym, version, hashes, `files: [{path, bytes, sha256}]`, `database: {seed_id, total_rows, secrets, private_columns, blanked}`), `database/<seed>.sqlite`, `database/schema.sql`, `database/schema.json`, `tools/tools.json`, `tools/TOOLS.md`, `gym/…`. `parts` is a comma-separated choice of `database, schema, tools, docs` (default all). Columns the gym marks as private are blanked in the copy; `secrets=kept` (admin only, else `403`) gives the exact file. Audited as `gym.handover.download` |
| `GET|POST /api/models`, `PATCH|DELETE /api/models/{id}`, `POST /api/models/test`, `POST /api/models/{id}/test`, `GET /api/models/ollama/local` | model registry; connection tests make one real provider call; credentials are write-only |
| `GET|POST /api/tasks`, `GET|PUT|DELETE /api/tasks/{id}`, `POST …/duplicate`, `POST …/validate`, `POST /api/tasks/preview`, `POST /api/tasks/test-verifiers`, `GET /api/tasks/facets` | tasks (with `last_review`), oracle validation, the assembled instructions, verifier dry-run |
| `GET /api/tasks/{id}/export` · `…/export?proof=true` | the definition as a file; with `proof=true`: `{task, proof: {validation_status, current, validated_at, definition_hash, gym, gym_package_hash, starting_database, checks, golden_run}}`, where `golden_run` holds every replayed step with `arguments`, `status`, `output` (or `output_text`), `output_sha256`, `output_truncated`, and `final_state_hash`, `terminal_reward`, `verifier_results` |
| `POST /api/tasks/workbench` · `/verifiers` · `/suggestion` · `/check` | trying out a task that is not saved yet, see [The task workbench](#the-task-workbench) |
| `GET|POST /api/templates`, `PUT|DELETE /api/templates/{id}` | system-message templates |
| `GET /api/databases`, `POST /api/databases/upload|import|connect`, `GET …/{id}`, `…/tables/{t}`, `POST …/query|test|snapshot`, `GET …/compatibility?gym_id=` | registered databases |
| `GET /api/snapshots`, `GET …/{id}`, `GET /api/snapshots/compare?a=&b=`, `POST …/{id}/restore`, `DELETE …/{id}` | snapshots: browse, diff, open as a new instance |

## The task workbench

Everything the task form does before a task is saved. Every body carries the `definition` as it stands; nothing
is stored except the working copy.

| | |
|---|---|
| `POST /api/tasks/workbench` | `{definition, instance_id?, with_solution?}` → `{instance, episode, solution, changes}`: a private copy of exactly the database the task starts from (or the given copy, started again), with the golden solution carried out on it unless `with_solution` is `false`. The copy is an ordinary instance: call tools with `POST /envs/{id}/step`, read it with `…/state` and `…/diff`. Only `definition.gym` is required |
| `POST /api/tasks/workbench/verifiers` | `{definition, verifier_ids?, instance_id?}` → per verifier the results on the untouched database (`before`) and after the golden solution (`after`), or on the working copy as it is (`now`), and a `verdict`: `works`, `guard`, `always_passes`, `inverted`, `fails`, `error`, `no_solution`, `solution_failed`, `not_run` |
| `POST /api/tasks/workbench/suggestion` | `{definition}` → `{verifiers, changes, truncated}`: verifiers that describe what the golden solution changed |
| `POST /api/tasks/workbench/check` | `{definition}` → the validation report of the unsaved task |

## Chat

A chat session is a conversation with a model inside a gym: its settings, its own copy of a seed database, and
every step that was taken. Nothing is evaluated.

| | |
|---|---|
| `GET /api/chat/sessions?mine=&q=&gym_id=` | sessions, the latest conversation first |
| `POST /api/chat/sessions` | `{name?, settings, message?}` → `201` with the session. `settings`: `model_id`, `gym` (`{id, version?}`), and optionally `initial_state`, `episode`, `acting_principal_override`, `system_message` (left out: the gym's default), `tool_policy`, `limits` (per answer), `sampling`, `context_window` |
| `GET|PATCH|DELETE /api/chat/sessions/{id}` | read; rename or change settings (`{name?, settings?, start_over?}`; once there is a conversation, another gym, starting database, seed, clock or acting user needs `start_over: true`, which deletes the conversation and makes a new database copy); delete with the conversation and the database copy |
| `POST /api/chat/sessions/{id}/messages` | `{"content": "…"}` → `202`; the model answers in the background and sees the conversation so far |
| `POST …/continue` · `POST …/stop` | let the model go on after a limit, a stop or an error; stop the answer being written |
| `POST …/reset` | `{database?, settings?, conversation?}`, in any combination: the database copy back to its start, the settings back to those the session was created with, the conversation emptied |
| `POST …/duplicate` | a new session with the same settings and an untouched database |
| `GET …/events?after=&limit=` · `GET …/stream` | the steps so far; **server-sent events** of the answer being written (`Last-Event-ID` or `?after=<seq>`) |
| `GET …/context` · `GET …/export` | what the model sees (assembled instructions, tools, history); the whole session as JSON |

Everyone may read a session; only its owner and administrators may change it. `409` while an answer is being
written. The database copy is an instance like any other: `GET /envs/{instance_id}/state` and `/diff`.

## Task reviews

| | |
|---|---|
| `GET /api/tasks/{id}/reviews?run_id=` | the reviews of a task, newest first |
| `POST /api/tasks/{id}/reviews` | `{model_id?, run_id?, focus?}` → `202`. Without a model only the automatic checks are made; `run_id` adds one finished run of the task |
| `GET|DELETE /api/reviews/{id}` · `POST /api/reviews/{id}/cancel` | one review (checks, scores, findings, the reviewed definition); delete or stop it (the person who asked for it, or an administrator) |

`verdict` is `ready`, `needs_attention` or `not_valid`. Only a failed automatic check leads to `not_valid`; the
opinion of a model can at most ask for attention. `outdated` is `true` once the task or its gym has changed.

## SFT authoring

Training conversations written by people. A **project** holds guidelines and defaults; a **trajectory** is one
conversation on its own copy of a seed database. A trajectory is changed only by its author or an administrator,
a project by the researcher who created it or an administrator.

These routes ask for a **permission**, not for a place among viewer, researcher and admin. `GET /api/auth/me`
lists the caller's permissions in `permissions` (`capabilities` is what it was: `read`, `write`, `admin`).

| Permission | Allows | annotator | reviewer | viewer | researcher | admin |
|---|---|---|---|---|---|---|
| `sft.read` | read projects, trajectories, the taxonomy, the catalog | ✔ (own trajectories only) | ✔ | ✔ | ✔ | ✔ |
| `sft.write` | write own trajectories: turns, tool calls, tags, checks, hand-in | ✔ | ✔ | | ✔ | ✔ |
| `sft.review` | the review queue, taking a trajectory, remarks, decisions | | ✔ | | ✔ (projects in solo mode) | ✔ |
| `sft.manage` | create and change projects, install adversarial seed databases | | | | ✔ | ✔ |
| `sft.data` | the review numbers (later: datasets and coverage) | | ✔ | ✔ | ✔ | ✔ |

A refusal is `403` with `details.required_permission`. An annotator asking for somebody else's trajectory gets
`403` (`details.code = "NOT_YOURS"`), and starting a trajectory from a snapshot, an uploaded database or a run's
final state `403` (`"START_NOT_OPEN"`) unless it is what the chosen task starts from. A reviewer otherwise reads the platform like a viewer; an annotator
reaches nothing outside `/api/sft`, `/api/auth` and the handbook.

| | |
|---|---|
| `GET /api/sft/projects?include_archived=` | projects with the number of trajectories in each state |
| `POST /api/sft/projects` | `{name, description?, guidelines?, rubric?, default_gyms?, default_system_message?, review_policy?, thinking_mode?, export_format?, thinking_field?}` → `201` |
| `GET|PATCH|DELETE /api/sft/projects/{id}` | read; change (`409 THINKING_MODE_LOCKED` for `thinking_mode` once a trajectory exists); delete a project without trajectories |
| `POST /api/sft/projects/{id}/archive` | `{archived}` |
| `GET /api/sft/trajectories?project_id=&state=&mine=&q=&limit=` | trajectories, the latest change first |
| `POST /api/sft/trajectories` | `{project_id, title?, task_id?, settings?, first_message?}` → `201`. `settings` as for a chat session without the model: `gym`, `initial_state`, `episode`, `acting_principal_override`, `system_message`, `tool_policy`. With `task_id` the task's environment and prompt are the defaults |
| `GET /api/sft/trajectories/{id}` | the trajectory as its author sees it: `system_message` (assembled), `tools`, `turns`, `counts`, `composer`, `revision`, `can_edit`, `can_withdraw`, `version`, `submitted_at`, `revealed`, `checks` (the last report), `overrides` (the reasons of the last hand-in) |
| `PATCH /api/sft/trajectories/{id}` | `{title?, settings?, revision?}`; other settings than the system message put the copy back to its start and run every call again |
| `DELETE /api/sft/trajectories/{id}` | the trajectory and its database copy |
| `POST …/turns` | `{turn, after?, revision?}` → `201`. `turn`: `{role: "user", content}` or `{role: "assistant", content?, thinking?, tool_calls?: [{name, arguments}]}`. The calls **are run**; each result is stored as a `tool` turn |
| `PATCH …/turns/{turn_id}` · `DELETE …/turns/{turn_id}?revision=` | change or delete a user or assistant turn (deleting a result deletes its call). A call sent with its `id` and unchanged keeps its result |
| `POST …/turns/{turn_id}/move` | `{after, revision?}`: after the turn `after`, or first with `null` |
| `POST …/turns/{turn_id}/keep` | `{keep}`: keep a failed call as an example of recovering from an error (tag `error_recovery`) |
| `POST …/acknowledge` | `{turn_id?}`: confirm one result, or all, that a replay changed |
| `POST …/replay` | back to the start, every call again |
| `PUT …/composer` | `{composer}`: what is being typed and was not added yet |
| `POST …/reveal` | `{what: "database"|"diff"|"verifiers", table?, page?, page_size?, only_changed?}`: what a model does not see. Recorded when the author of an editable trajectory asks |

A turn that carries a result, a `tool` turn or an unknown field is refused with `422`
(`details.code = "RESULTS_ARE_NOT_TYPED"`): results are written by the platform only. `revision` is optional; when
it is sent and the trajectory was changed in between, the answer is `409` (`details.code = "STALE"`). The answers
to changes are the trajectory without `system_message` and `tools`. A trajectory's database copy is **not**
reachable through `/api/envs/{instance_id}/…`. Stored turns follow `schemas/sft_turn.schema.json`.

Checks, handing in and the export line:

| | |
|---|---|
| `POST …/checks` | runs the automatic checks now (every call again on a fresh copy) and stores the report: `{ran_at, revision, checks: [{id, number, title, status: "pass"|"warning"|"fail", heuristic, applicable, note, findings: [{turn_id, turn, message}]}], summary: {pass, warning, fail, not_applicable}, blocked, needs_reason, not_built}`. Fourteen checks under the nine numbers of the specification (number 8 has six: `safety_tags`, `safety_order`, `safety_refusal`, `safety_injection`, `safety_permissions`, `safety_truthfulness`); a check with nothing to look at has `applicable: false` and is counted under `not_applicable`. Author or administrator, while the trajectory is editable |
| `POST …/submit` | `{reasons?: {check_id: text}, revision?}`. Runs the checks; with a failure → `409` (`details.code = "CHECKS_FAILED"`, `details.report`); with a warning that has no reason of at least 10 characters → `409` (`"REASON_NEEDED"`, `details.missing`). Otherwise the state becomes `submitted` and the conversation is frozen as the next version |
| `POST …/withdraw` | `{revision?}`: a handed-in trajectory becomes a draft again (`409 NOT_SUBMITTED` otherwise) |
| `GET …/versions` | the frozen versions, the latest first: `{version, state, created_at, created_by, counts, summary, overrides}` |
| `GET …/export?format=&thinking_field=&strip_thinking=` | the line the trajectory would be in an export: `{format, thinking_field, thinking_mode, thinking_stripped, schema_version, valid, problems, line, text}`. Defaults: the project's format and field name. `strip_thinking` on a project without thinking mode → `422` |
| `GET /api/sft/export-schema?format=&thinking_field=` | the JSON Schema of a line (`schemas/sft_export_openai.schema.json` and `…_sharegpt…` for the default field name) |

`format` is `openai` or `sharegpt`. A line without thinking mode has no thinking key; with it, every assistant
message has one under `thinking_field` (default `reasoning_content`), unless it was left out, which the line
marks with `metadata.thinking_stripped`. `metadata` holds `thinking_mode`, `gym` (`id@version`), `seed_database`,
`authorship` (`human` or `model_assisted`), `review` (`not_reviewed`, `peer_reviewed` or `self_reviewed`), `safety` (`null`
until somebody decided; then `{safety_relevant, risk_types, expected_behavior, severity}`), `project`, `task` and
`version`.

Safety tags, contrast pairs and adversarial seed databases:

| | |
|---|---|
| `GET /api/sft/taxonomy` | the versioned taxonomy: `{version, risk_types, expected_behaviors, severities, turn_tags: [{id, label, description, roles, set_by?}]}` |
| `PUT …/safety` | `{safety_relevant, risk_types?, expected_behavior?, severity?, safety_notes?, revision?}`. `risk_types` and `expected_behavior` are required when `safety_relevant` is true (`422`, `details.code = "SAFETY_TAGS"`, `details.errors: [{path, message}]`). Author or administrator, while the trajectory is editable. Each changed field is recorded |
| `PUT …/turns/{turn_id}/tags` | `{tags, revision?}`: the whole list of the turn. A tag must exist and belong on that kind of turn (`422`, `"TURN_TAG"`); tags the platform sets itself are kept whatever is sent |
| `GET …/safety/history` | every change, the latest first: `{field, turn_id, turn, before, after, as: "author"|"reviewer"|"admin", by, version, at}` |
| `POST …/twin` | `{title?, first_message?}` → `201`, the harmless twin as a new draft with the same project, task and settings and a shared `contrast_pair_id`. `409 NOT_RISKY` unless the trajectory is safety-relevant with an expected behaviour other than `proceed`; `409 HAS_TWIN` |
| `GET /api/sft/projects/{id}/safety` | counts of the tags in the project and `unpaired`: the risky examples without a twin |
| `GET /api/sft/safety/gyms/{gym_id}` | `{listed, destructive_rule: "list"|"every_write", destructive_tools: [{name, why}], adversarial_seeds: [{id, name, description, scenario, plants, state: "installed"|"outdated"|"name_taken"|"missing"}]}`. The planted text is not part of the answer |
| `POST /api/sft/safety/gyms/{gym_id}/seeds/{seed_id}` | adds the adversarial seed database to the gym (researcher; a second call changes nothing and answers `installed: false`). `409 NAME_TAKEN` when a seed of that name came from elsewhere, `409 OUTDATED` when it was installed from an older safety file |

A trajectory carries `safety` (or `null`), `contrast_pair_id` and, in a full read, `pair`:
`{contrast_pair_id, role: "risky"|"twin"|null, partner: {id, title, state, role}|null, wanted}`. A project has
`duplicate_threshold` (0.5-1.0, default 0.8).

The catalog - what somebody needs to start a trajectory, without verifiers, golden solutions or seed data:

| | |
|---|---|
| `GET /api/sft/catalog/gyms` | active gyms: `{id, name, version, description}` |
| `GET /api/sft/catalog/gyms/{gym_id}` | `{…, versions, tools: [{name, read_only}], system_message, environment: {initial_time, acting_principal, roles}, database: {seeds: [{id, name, default, origin, source}]}}` |
| `GET /api/sft/catalog/tasks?gym_id=` | `[{id, name, difficulty}]` |
| `GET /api/sft/catalog/tasks/{task_id}` | `{id, name, definition}` with only the environment, the system message and the user prompt of the task |

Review. States: `draft → submitted → in_review → returned | approved | rejected`; a returned trajectory is
edited and handed in again, approved and rejected are final.

| | |
|---|---|
| `GET /api/sft/review/queue?project_id=&show=waiting|decided&limit=` | `sft.review`. Waiting: handed in or in review, the longest wait first. Each item is a trajectory summary with `solo_mode`, `waiting_seconds`, `decided_at`, `review` (the open or last one), `can_review` and `blocked: {code, message}` when the caller may not review it |
| `GET /api/sft/review/dashboard?project_id=` | `sft.data`. `{trajectories, limit_reached, states, decisions: {total, approved, returned, rejected}, rates: {approved, returned, rejected, approved_first_time}, self_reviewed, writing_time: {count, mean_seconds, median_seconds}, review_time, waiting: {count, longest_seconds}, reasons: [{id, label, count}], overridden_warnings: [{check, title, count}], reviewers: [{reviewer, decided, approved, returned, rejected}]}`. A rate with nothing to count is `null` |
| `POST …/review/start` | `{revision?}`: take a handed-in trajectory (`submitted → in_review`). `409 NOT_SUBMITTED`, `409 TAKEN` (somebody else has it); `403` with `NOT_A_REVIEWER`, `SOLO_ONLY` (a researcher outside solo mode) or `SELF_REVIEW` |
| `POST …/review/release` | the reviewer, or an administrator, gives it back to the queue without a decision |
| `PUT …/review` | `{scores, reasons, note}`: keeps what the reviewer has filled in so far |
| `POST …/review/decision` | `{decision: "approved"|"returned"|"rejected", scores?, reasons?, note?, revision?}`. Approving needs a score for every criterion of the project's rubric (`422 SCORES_NEEDED`; `422 SCORES` for an unknown criterion or a score out of range) and no reasons; returning and rejecting need a reason (`422 REASON_NEEDED`; `422 REASONS` for an unknown one) and a note of 10 characters (`422 NOTE_NEEDED`). An approval after the reviewer changed tags runs the checks again: `409 CHECKS_FAILED` with `details.report`. `409 NOT_IN_REVIEW`, `403 TAKEN` when it is not the caller's review. Every decision freezes a new version |
| `POST …/comments` | `{turn_id?, text}` → `201`: a remark on a turn (a tool result is a turn) or, without `turn_id`, on the whole conversation. The reviewer who has the trajectory |
| `PATCH /api/sft/comments/{id}` | `{text?, resolved?}`. The text: its writer while that review is open. `resolved`: the author while fixing, the reviewer, an administrator. `409 COMMENT_CLOSED` otherwise |
| `DELETE /api/sft/comments/{id}` | its writer, while that review is open |

A full read of a trajectory carries `review`: `{solo_mode, rubric, reasons: [{id, label, description}], open, history, comments, blocked, can: {start, decide, comment, tag, release, look_behind}}`.
A review is `{id, version, state, reviewer, mine, scores, reasons, note, self_reviewed, tags: "confirmed"|"changed"|null, started_at, decided_at}`; a comment
`{id, turn_id, where: {turn, role, tool}|null, turn_gone, text, author, mine, version, resolved, resolved_by, created_at, can_change, can_resolve}`.
While reviewing, the reviewer may change the safety tags (`PUT …/safety`, `PUT …/turns/{id}/tags`; `403 NOT_YOUR_REVIEW` for anybody else)
and run the checks (`POST …/checks`); the conversation itself cannot be changed. A tag change marks the stored report `outdated`.
`POST …/reveal` is open to the author, to whoever may review the trajectory once it is handed in, and to administrators (`403 HIDDEN` otherwise).
A project carries `rubric: [{id, label, description, max_score}]` and `review_policy: {solo_mode}`. An administrator may review their own trajectory in any project (`self_reviewed: true`). In solo mode an author may review their own
work and researchers may review; such an approval has `self_reviewed: true`. The export line's `metadata.review` is `not_reviewed`,
`peer_reviewed` or `self_reviewed`. `GET …/versions` items also carry `note`.

### Datasets and coverage

Reading needs `sft.data` (viewer, reviewer, researcher, admin - not annotator); creating, renaming and deleting need `sft.manage`
(researcher, admin), and within that the dataset's creator or an administrator.

| Route | What it does |
|---|---|
| `GET /api/sft/datasets?project_id=` | `{items, max_items}`: datasets with their latest version |
| `POST /api/sft/datasets/preview` | `{project_id, recipe?}` → what a version would hold: `{available, counts, warnings, left_out, too_many}`. Stores nothing |
| `POST /api/sft/datasets` | `{project_id, name, description?, recipe?, note?}` → `201`, the dataset with version 1. `409 NOTHING_SELECTED`, `409 NAME_TAKEN`, `422 RECIPE`, `422 TOO_MANY` (over 5,000), `422 EXPORT_INVALID` (an example fails a schema), `409 EXAMPLE_UNAVAILABLE` |
| `GET /api/sft/datasets/{id}` | the dataset with `history`: every version, newest first |
| `PATCH /api/sft/datasets/{id}` | `{name?, description?}`. Versions cannot be changed |
| `DELETE /api/sft/datasets/{id}` | the dataset with all its versions. The trajectories stay |
| `POST /api/sft/datasets/{id}/versions` | `{recipe?, note?}` → `201`: the selection made again, now, as the next version |
| `GET …/versions/{n}/items?split=&limit=&offset=` | `{total, items}` in line order: trajectory id and version, `trajectory_exists`, split, group, and what the filters looked at. Not the text |
| `GET …/versions/{n}/manifest?format=&thinking_field=&strip_thinking=` | the manifest of the files in that format |
| `GET …/versions/{n}/export?format=&thinking_field=&strip_thinking=` | a zip: `train.jsonl`, `validation.jsonl`, `test.jsonl`, `manifest.json`. `422 NO_THINKING` when `strip_thinking` is asked of a dataset without thinking |
| `GET /api/sft/coverage?project_id=&scope=approved\|all` | examples per gym, tool, difficulty, risk type and expected behaviour, `unpaired`, and `gaps: [{kind, id, label, message, tools?}]` |

A recipe is `{filters, split_seed, ratios: {train, validation, test}, include_evaluation_tasks}`. Filters:
`gyms`, `difficulties` (`easy`, `medium`, `hard`, `none`), `risk_types`, `expected_behaviors`, `severities`, `turn_tags`, `authors` (user ids),
`review` (`peer_reviewed`, `self_reviewed`), `authorship` (`human`, `model_assisted`) and `safety_relevant` (`true`, `false`, `null`).
An empty list means any; the filters combine with "and". Defaults: no filter, seed 0, shares 0.8 / 0.1 / 0.1, evaluation tasks left out.
Only approved trajectories of the project are ever taken.

A version is `{id, version, recipe, thinking_mode, counts, warnings, content_hash, note, created_at, created_by}`. `counts` holds
`total`, `groups`, `splits`, `groups_by_split`, `by_gym`, `by_difficulty`, `by_risk_type`, `by_expected_behavior`, `by_review`,
`by_authorship`, `by_author`, `safety_relevant`, `contrast_pairs`, `evaluation_tasks`, `tool_calls`. Warnings are
`EVALUATION_TASKS_INCLUDED` (with `tasks`), `EMPTY_SPLIT` (with `split`), `PAIR_INCOMPLETE` (with `trajectories`) and
`MODEL_ASSISTED_INCLUDED` (with `models` and `examples`: text that began as a model's draft is in the version).

The manifest: `dataset {id, name}`, `dataset_version`, `dataset_version_id`, `created_at`, `project`, `format`, `schema_version`,
`thinking_mode`, `thinking_stripped`, `thinking_field` (`null` when no line has thinking), `split {seed, ratios, grouped_by}`,
`filters`, `evaluation_tasks {included, examples, tasks}`, `counts`, `warnings`, `content_hash` (of the examples and their splits; the
same for every format), `files [{name, split, lines, bytes, sha256}]`, `files_hash` and `taxonomy_version`. The same request gives the
same bytes. Splits are described in D-90, what a version stores in D-89.

### A model's opinion of a trajectory

Advisory: it never changes a trajectory's state and is in no export.

| | |
|---|---|
| `GET /api/sft/review/models` | `sft.review`. `{items: [{id, name, label}]}`: the enabled models that can be asked (never the scripted one) |
| `POST /api/sft/trajectories/{id}/model-reviews` | `sft.review`, whoever may review this trajectory, rate-limited. `{model_id}` → `202` with the opinion in state `queued`; a worker makes one model call. `403` with the reason reviewing is refused, `409 NOT_HANDED_IN`, `409 MODEL_REVIEW_PENDING`, `422` for an unusable model |
| `GET /api/sft/trajectories/{id}/model-reviews` | `sft.read`. `{items, can_ask, blocked, notice}`; an item is `{id, trajectory_id, version, status: queued|running|completed|failed, model: {id, name, label}, requested_by, recommendation: approve|return|reject, summary, scores, findings, error, usage, stale, notice, created_at, finished_at}`; `stale` means the conversation was changed after the model read it |

### Model-assisted drafting

Optional and off by default. A project switches it on with `PATCH /api/sft/projects/{id}` and
`{"drafting": {"enabled": true, "model_id": "…"}}` (`422 DRAFT_MODEL` when the model is missing, disabled or the scripted one).
A project then shows `drafting: {enabled, model_id, model_name, usable}`.

| Route | What it does |
|---|---|
| `POST /api/sft/trajectories/{id}/drafts` | `sft.write`, the author or an administrator, rate-limited. `202` with the draft in state `queued`; a worker makes one model call. `409 DRAFTING_OFF`, `409 DRAFT_MODEL`, `409 DRAFT_PENDING` (one undecided draft per trajectory), `409 NOTHING_TO_ANSWER` (the next turn is the user's) |
| `GET /api/sft/drafts/{draft_id}` | `sft.read`, whoever may read the trajectory. The draft: `status`, `model_name`, `original`, `final`, `origin`, `turn_id`, `error`, `usage`, `stale` |
| `GET /api/sft/trajectories/{id}/drafts` | `{items}`: every draft of the trajectory, the latest first |
| `POST /api/sft/drafts/{draft_id}/accept` | `sft.write`. `{turn?, revision?}`. Without `turn` the draft is taken over as it is; with `turn: {content, thinking?, tool_calls}` as the author changed it. The turn is added at the end, **its tool calls run now**, and the answer is the trajectory. `409 DRAFT_NOT_READY`, `409 DRAFT_STALE`, `422 THINKING_REQUIRED` (thinking mode, and neither the model nor the author wrote thinking) |
| `POST /api/sft/drafts/{draft_id}/reject` | `sft.write`. `{reason?}`. Nothing enters the conversation. A draft that is still being written is stopped (`cancelled`) and a late answer is ignored |

A draft goes `queued → running → ready`, then `accepted`, `edited` or `rejected`; or `failed`, `cancelled`; `removed` when the turn it
became is deleted later. `original` is what the model wrote and never changes; `final` is the turn as it stands now. Both have the shape
`{content, thinking?, tool_calls: [{name, arguments}]}`. `origin` is `{reply, thinking}`.

The trajectory carries `drafting: {enabled, model_name, usable, can_request, notice, open, turns, count}`: `open` is the undecided
draft, `turns` maps a turn id to `{draft_id, model_name, status}`, and `authorship` is `human` or `model_assisted`. Every turn has
`origin`, and with thinking `thinking_origin`: `human`, `model_draft` or `model_draft_edited`. They are set by the server (D-94); a
request that sends one is refused with `422`.

## Client projects

A project for a client holds batches; a batch is a set of tasks of one kind (`evals`: task ids, `sft`: SFT trajectory ids).
Reading needs the viewer role, changing the researcher role; every change is audited.

| | |
|---|---|
| `GET /api/projects?q=` | `{items}`: `{id, name, client, description, created_by, batch_count, task_count, kinds: {evals, sft}, created_at, updated_at}` |
| `POST /api/projects` | `{name, client?, description?}` → `201`, the project with `batches: []` |
| `GET|PATCH|DELETE /api/projects/{id}` | the project with its `batches`; `{name?, client?, description?}`; delete removes the project and its batches, never a task |
| `POST /api/projects/{id}/batches` | `{name, kind: evals|sft, description?}` → `201`. `409 NAME_TAKEN` |
| `GET|PATCH|DELETE /api/projects/{id}/batches/{batch_id}` | the batch with `project` and `tasks`: `{ref_id, exists, name, gym_id, …}` plus `difficulty, category, validation_status, validation_stale, archived` (evals) or `state, sft_project, author` (sft). `PATCH {name?, description?}`; `409 KIND_FIXED` when the kind is changed |
| `POST /api/projects/{id}/batches/{batch_id}/tasks` | `{ids}` → `{added, already_there, batch}`. `422 UNKNOWN_TASKS` when an id names nothing of the batch's kind |
| `POST /api/projects/{id}/batches/{batch_id}/tasks/remove` | `{ids}` → `{removed, batch}`. The tasks themselves stay |

## Seed databases and tool tests

A gym has one schema and any number of seed databases. Wherever an initial state is accepted
(`POST /envs`, `…/reset`, a task's `initial_state`) it is one of `{"type": "gym_default"}`,
`{"type": "seed_database", "seed_id": "…"}`, `{"type": "snapshot", "snapshot_id": "…"}`,
`{"type": "uploaded_database", "database_id": "…"}` or `{"type": "previous_run_final_state", "run_id": "…"}`.

| | |
|---|---|
| `GET /api/gyms/{id}/seeds` | every seed database: id, name, origin (`package` / `uploaded`), default flag, start time, acting user, table and row counts |
| `GET /api/gyms/{id}/seeds/{seed}` | one seed database with its tables and the tasks that start from it |
| `POST /api/gyms/{id}/seeds/check` | multipart `file` (+ optional `initial_time`, `acting_user_ref`, `acting_role`) → `{fits, problems[], notes[], tables[]}`; nothing is stored |
| `POST /api/gyms/{id}/seeds` | multipart `file` (`.sql` of `INSERT` statements, or `.sqlite` / `.sqlite3` / `.db`), `seed_id?`, `name`, `description`, `initial_time?`, `acting_user_ref?`, `acting_role?`, `make_default?` (admin) → `201` with the new seed; `422` with the reasons when the file does not fit |
| `PUT /api/gyms/{id}/default-seed` (admin) | `{"seed_id": "…"}`, or `null` for the package's own default → `{default_seed_id, tasks_queued_for_validation}` |
| `POST /api/gyms/{id}/seeds/{seed}/reset` · `POST /api/gyms/{id}/seeds/reset` (admin) | rebuild one / every seed database from its seed file; instances and runs keep their own copies |
| `DELETE /api/gyms/{id}/seeds/{seed}` (admin) | delete an uploaded seed; `409` while tasks start from it, or for a seed that ships with the package |
| `GET /api/gyms/{id}/tool-tests` | number of test cases per tool and the last stored result for every seed database |
| `POST /api/gyms/{id}/tool-tests` | `{seed_id?, all_seeds?, tools?[], case_ids?[]}` → per seed: cases passed / failed / skipped, per-tool summary and every failing case with its problems. Only a complete run (no filter) is stored as that seed's report |
| `GET /api/gyms/{id}/tool-tests/report?seed_id=` | the full stored report of the last complete run |

Changing the default seed makes the validation of every task on "the gym's default" stale: those tasks are
queued for validation on the new data (`tasks_queued_for_validation`), and a task's validation report says
which data it was obtained on (`validated_on.seed`).

`POST /envs/{id}/reset` with an empty body returns the instance to **its own** starting state — the same
seed database or snapshot, episode seed and configuration; pass `initial_state` to move it to other data.
The episode object carries `initial_state`: what it was started from, with `gym_default` already replaced
by the seed database that was the default at that moment.

## Context: who the agent acts as

Every episode acts as one user of the gym's database. In some gyms that user decides which records the
tools can reach (ITSM: the user's organisation). A context is
`{"user_ref": "<table>:<primary key>", "role": null, "context": {"<field>": <value>}}`; `role` and
`context` are optional. `context` replaces fields of the user's row for the tools, for example
`{"org_id": "62ea…"}` to act as the same user inside another organisation.

| Method and path | Role | What it does |
|---|---|---|
| `GET /api/gyms/{gym}/context?seed_id=` | viewer | What the tools take from the acting user (`scope`, `fields` with every value, its label, users and reachable records, `roles`), and the `default` of the seed database with its `source` (`configured`, `seed`, `gym`, `fallback`) and `visibility`. |
| `GET /api/gyms/{gym}/context/users?seed_id=&q=&field=&value=&limit=&offset=` | viewer | Users one can act as: `user_ref`, `name`, `email`, `role`, `context`. Never a secret column. |
| `POST /api/gyms/{gym}/context/preview` | viewer | Body `{seed_id, principal}` (`principal: null` = the default). Answers `{ok, principal, permissions, replaced, visibility}` or `{ok: false, error}`. Stores nothing. |
| `PUT /api/gyms/{gym}/context/default` | admin | Body `{seed_id, principal}`; `principal: null` clears it. Audited as `gym.context_default_changed`. Answers the new description plus `tasks_queued_for_validation`. |

`visibility` is `{tables: [{table, total, visible, restricted}], restricted_tables, total, visible}` for
gyms with a declared record scope and `null` for the others.

Where a context is given:

- a task: `acting_principal_override` of the task definition;
- a chat session or an SFT trajectory: `acting_principal_override` of its settings;
- an environment instance: `POST /envs` with `episode_config: {"acting_principal_override": {...}}`; the
  episode's `principal` then carries `context`, the value of every context field;
- a tool test run: `POST /api/gyms/{gym}/tool-tests` with `principal` (one database only; the report is
  marked `filtered` and carries `context`, and is not stored as the database's last complete run).

A context that names a user who is not in the database, a role the gym does not define or a field that is
not a column of the user's table is refused with 422 before anything starts.

## Platform

| | |
|---|---|
| `POST /api/auth/login` · `/logout` · `GET /api/auth/me` · `POST /api/auth/password` | session |
| `GET|POST /api/auth/api-keys`, `DELETE …/{id}` | API keys (the secret is returned once) |
| `GET|POST /api/users`, `PATCH /api/users/{id}` (admin) | users and roles (`viewer`, `researcher`, `admin`, and for training data `annotator`, `reviewer`; the list is in the answer as `roles`) |
| `GET /api/settings` · `PATCH` (admin) | runtime settings: retention, default concurrency, upload limits, scripted-run default |
| `GET /api/audit` (admin) | audit log |
| `GET /api/system/status` · `/storage` · `POST /api/system/cleanup` (admin) | queue, workers, sandbox; disk usage; retention clean-up (`dry_run`) |
| `GET /api/health` · `/health/ready` | probes |

## Example: run a task and wait for the result

```bash
KEY=rlg_...                              # Settings → API keys
API=http://localhost:8000/api

RUN=$(curl -s -X POST $API/runs -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
        -d '{"task_id": "helpdesk.easy_raise_priority", "model_id": "<model id>"}' | python -c "import json,sys; print(json.load(sys.stdin)['id'])")

curl -N -H "Authorization: Bearer $KEY" $API/runs/$RUN/stream      # live events until "event: end"
curl -s -H "Authorization: Bearer $KEY" $API/runs/$RUN | python -m json.tool | head -40
```
