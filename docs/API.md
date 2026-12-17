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
| `GET|POST /api/models`, `PATCH|DELETE /api/models/{id}`, `POST /api/models/test`, `POST /api/models/{id}/test`, `GET /api/models/ollama/local` | model registry; connection tests make one real provider call; credentials are write-only |
| `GET|POST /api/tasks`, `GET|PUT|DELETE /api/tasks/{id}`, `POST …/duplicate`, `POST …/validate`, `POST /api/tasks/preview`, `POST /api/tasks/test-verifiers`, `GET /api/tasks/facets` | tasks (with `last_review`), oracle validation, the assembled instructions, verifier dry-run |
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

## Platform

| | |
|---|---|
| `POST /api/auth/login` · `/logout` · `GET /api/auth/me` · `POST /api/auth/password` | session |
| `GET|POST /api/auth/api-keys`, `DELETE …/{id}` | API keys (the secret is returned once) |
| `GET|POST /api/users`, `PATCH /api/users/{id}` (admin) | users and roles |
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
