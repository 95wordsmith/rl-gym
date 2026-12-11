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
- **Long work is asynchronous:** runs, batches and validations are queued (`201` / `202`) and executed by
  workers. Poll the resource or follow its event stream.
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
| `POST /envs/{id}/close` | end the episode (the instance stays inspectable) |
| `GET /envs/{id}` · `/state` · `/diff` · `/trajectory` | episode status; tables and rows with change markers; row-level diff against the initial snapshot; recorded calls (and the successful ones as an oracle solution) |
| `POST /envs/{id}/snapshot` · `/snapshots` | the contract's `state_snapshot()`; save a named snapshot |
| `DELETE /envs/{id}` | delete the instance and its database copy |

With `task_id`, the task's initial state, acting principal, tool policy and limits apply, and the final step's
`reward` and `info.evaluation` come from the task's verifiers. Same seed + same actions ⇒ same state hash.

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
| `GET /api/gyms/{id}/database` · `…/tables/{table}` · `POST …/query` · `POST …/reset` (admin) | template schema, rows, read-only SQL, rebuild from seed |
| `POST /api/gyms/upload` → `…/versions/{v}/tools` → `…/database` (+ `/check`, `PUT`) → `POST …/validate` → `POST …/activate` (admin) | the registration flow of an uploaded package |
| `GET /api/gyms/example-package` | the example gym as a ZIP |
| `GET|POST /api/models`, `PATCH|DELETE /api/models/{id}`, `POST /api/models/test`, `POST /api/models/{id}/test`, `GET /api/models/ollama/local` | model registry; connection tests make one real provider call; credentials are write-only |
| `GET|POST /api/tasks`, `GET|PUT|DELETE /api/tasks/{id}`, `POST …/duplicate`, `POST …/validate`, `POST /api/tasks/preview`, `POST /api/tasks/test-verifiers`, `GET /api/tasks/facets` | tasks, oracle validation, the assembled instructions, verifier dry-run |
| `GET|POST /api/templates`, `PUT|DELETE /api/templates/{id}` | system-message templates |
| `GET /api/databases`, `POST /api/databases/upload|import|connect`, `GET …/{id}`, `…/tables/{t}`, `POST …/query|test|snapshot`, `GET …/compatibility?gym_id=` | registered databases |
| `GET /api/snapshots`, `GET …/{id}`, `GET /api/snapshots/compare?a=&b=`, `POST …/{id}/restore`, `DELETE …/{id}` | snapshots: browse, diff, open as a new instance |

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
