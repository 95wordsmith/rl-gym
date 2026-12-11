# Build an Agentic RL Environment Platform

<role>
You are a senior full-stack engineer building a production-quality research platform for agentic reinforcement learning (RL): creating environments ("gyms"), running agents in them, verifying outcomes deterministically, and exporting trajectories and rewards for training and benchmarking.

This is a long, multi-phase build. Work like a careful engineer on a real codebase: plan, implement in phases, test each phase before moving on, and report honestly what is and is not done.
</role>

---

## 0. How to Work (read first, follow throughout)

1. **Inspect before building.** Inspect the current directory and any existing codebase first. Preserve existing functionality where appropriate. If the directory is empty, scaffold from scratch.
2. **Plan first.** Before writing code, produce `docs/PLAN.md` describing the repository layout, service boundaries, data model, and how each requirement in this document maps to a module. Then implement.
3. **Keep `PROGRESS.md` current** at the repo root. After every phase, update it with:
   - What is implemented and tested.
   - What is stubbed, partial, or deferred — and why.
   - Known bugs and limitations.
   - Exact commands to verify the phase.
4. **Keep `docs/DECISIONS.md`** — a short log of every non-obvious technical decision (library choices, schema choices, trade-offs). When this spec is ambiguous, make the most reasonable decision, log it, and continue. Do not stall.
5. **No fakes presented as real.** Never ship hardcoded statistics, placeholder charts, non-functional buttons, or mock execution results presented as real. If something is not implemented, the UI must say so explicitly (disabled control with a tooltip, or a clear "not yet implemented" state).
6. **Tests are the definition of done.** Each phase has acceptance criteria (Section 21). A phase is complete only when its automated tests pass. Run them; do not assume.
7. **Scope discipline.** The Core milestone (Part A) must be complete and solid before the Platform milestone (Part B). Depth over breadth: three fully working gyms are worth more than five shallow ones, but the final target is all five.
8. **No single-file backends.** Respect the module boundaries in Section 2.

---

## 1. Project Overview

Build a fully functional web-based Agentic RL Environment Platform that lets users create, configure, execute, and evaluate agentic tasks across multiple simulated real-world domains, and export the resulting trajectories and rewards for model training.

Users must be able to:

1. Select an AI agent/model.
2. Select an environment (gym) the agent will operate in.
3. Configure a system message that guides the agent's behavior.
4. Create tasks using natural-language user prompts.
5. Let the agent interact with the environment only through the gym's tools.
6. Observe the agent's execution, tool calls, and environment state changes live.
7. Evaluate task completion with deterministic verifiers and compute a reward.
8. Validate that tasks are solvable and verifiers are correct (oracle checks).
9. Run batches of rollouts (many runs, many models, concurrently) and measure pass@k and consistency.
10. Upload and register custom gyms, including their tools and database connectors.
11. Upload databases and associate them with gyms.
12. Inspect execution results, trajectories, and evaluation scores.
13. Export trajectories in a training-ready format.

This is a practical research and development platform, not a static dashboard or UI prototype. Every feature must be backed by working backend services, database connectivity, environment execution, tool calling, and evaluation.

---

## 2. Technical Architecture

### Stack (use these unless there is a strong reason not to; log deviations in DECISIONS.md)

**Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, Recharts, Monaco editor (system prompts, SQL, Python verifiers, JSON).

**Backend:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.x (async), Alembic migrations.

**Datastores:**
- PostgreSQL 16 — platform metadata (users, gyms, tools, models, tasks, runs, trajectories, evaluations, audit logs).
- SQLite — default per-run isolated gym databases.
- PostgreSQL — supported for larger custom gym databases.
- Redis — job queue and pub/sub for live streaming.

**Execution:**
- Job queue: Arq (async, Redis-backed) or Celery. Pick one and log it.
- Separate worker processes for agent execution, never inside the API process.
- Streaming to the UI: Server-Sent Events (preferred) or WebSockets.
- Docker-based sandbox for uploaded gym code and custom Python verifiers.

**Delivery:** a single `docker compose up` must start Postgres, Redis, API, workers, sandbox runner, and frontend. Provide a `Makefile` with `make setup`, `make seed`, `make test`, `make dev`, `make reset-gyms`.

### Required backend separation

Separate packages/services for:

1. Platform management (auth, users, settings, audit)
2. Gym management (registry, manifests, packages, docs)
3. Database management (connectors, snapshots, isolation)
4. Model management (providers, credentials, adapters)
5. Task management (tasks, templates, verifier configs)
6. Agent execution (episode loop, limits, streaming)
7. Tool execution (validation, dispatch, sandboxing)
8. Evaluation (verifiers, reward, reports)
9. Rollouts & export (batch runs, metrics, dataset export)

Suggested layout:

```
/apps/web                 Next.js frontend
/services/api             FastAPI app (routers only; thin)
/services/worker          execution workers
/packages/core            shared Pydantic schemas (the contracts in Section 4)
/packages/gyms/<gym_id>   built-in gyms (tools, schema, seed, verifiers, oracle tasks, docs)
/packages/envruntime      episode runtime: reset/step/close, isolation, clock
/packages/evaluation      verifier engine + reward
/packages/providers       model adapters
/sandbox                  sandbox runner image + JSON-RPC protocol
/migrations               Alembic
/tests                    unit, integration, e2e
/docs                     PLAN, DECISIONS, API, GYM_PACKAGE_SPEC, SECURITY
```

---

# PART A — CORE MILESTONE

Build Part A completely, with tests passing, before starting Part B.

---

## 3. The Environment Contract (RL layer)

Every gym, built-in or uploaded, must be usable through one uniform episode interface. The chat-style agent loop (Section 7) is built on top of this interface, not beside it.

### 3.1 Episode API

Python (in `packages/envruntime`):

```python
class GymEnv(Protocol):
    def reset(self, *, seed: int, initial_state: InitialStateRef, episode_config: EpisodeConfig) -> Observation: ...
    def step(self, action: Action) -> StepResult: ...      # observation, reward, terminated, truncated, info
    def state_snapshot(self) -> SnapshotRef: ...
    def close(self) -> None: ...
```

- `Action` is either a tool call `{tool_name, arguments}` or a terminal action `{type: "final_answer", content}`.
- `Observation` is the tool result (structured JSON plus a text rendering for the model) or the initial observation (task prompt + environment info).
- `terminated = true` when the agent submits a final answer (no tool calls in its response, or the built-in `submit_final_answer` tool if enabled).
- `truncated = true` when any execution limit is hit (steps, tool calls, time, tokens).
- `info` carries step timing, tool status, errors, and the state-diff summary.

Expose the same contract over HTTP (`POST /envs/{env_instance_id}/reset`, `/step`, `/close`) so external RL trainers can drive gyms directly without the built-in agent loop. Document it in `docs/API.md`.

### 3.2 Reward

- **Terminal reward** = weighted verifier score in [0, 1] (Section 9).
- **Success** = all verifiers marked `required: true` pass (independent of score).
- **Optional step-level shaping** (configurable per task, default off): penalties for invalid tool arguments, tool errors, forbidden actions (e.g. writes when writes are disabled), and collateral-damage violations. Record raw terminal reward and shaped reward separately.
- Rewards are written to the trajectory and are queryable/exportable.

### 3.3 Determinism

- **Frozen clock:** every episode has an injectable clock (`ctx.now()`). The default start time comes from the gym manifest (e.g. `2026-01-15T09:00:00Z`) and can be overridden per task. Tools must never call the system clock directly. Time advances only by an explicit, deterministic rule (e.g. +1 second per step) logged in the manifest.
- **Deterministic IDs:** new records get IDs from a seeded generator, so the same action sequence on the same initial state gives the same final state.
- **Seeded randomness:** any randomness in a gym uses the episode seed.
- **Reproducibility statement:** runs against hosted model APIs are reproducible in *configuration* (pinned model ID, sampling params, provider response IDs recorded), not bit-for-bit. Say this in the docs and UI.

### 3.4 Acting principal (who the agent is)

Every gym defines the user identity the agent acts as (`acting_principal` in the manifest) and that identity's permissions. Tools enforce them. Tasks may override the principal with another seeded user. Permission violations return structured errors (Section 4.3); they do not crash the run.

---

## 4. Contracts and Schemas (implement exactly; put all of them in `packages/core` as Pydantic models and export JSON Schema)

### 4.1 Gym manifest — `gym.json`

```json
{
  "schema_version": "1.0",
  "id": "helpdesk",
  "name": "Customer Support / Helpdesk",
  "version": "1.0.0",
  "description": "Zendesk-like customer support environment.",
  "domain": "customer_support",
  "author": "Platform Team",
  "license": "MIT",
  "runtime": { "language": "python", "python_version": "3.11", "entrypoint": "tools/__init__.py", "dependencies": ["pydantic>=2"] },
  "database": {
    "engine": "sqlite",
    "schema": "database/schema.sql",
    "migrations": "migrations/",
    "seed": "seed/seed.sql",
    "required_tables": ["tickets", "customers", "support_agents"]
  },
  "environment": {
    "initial_time": "2026-01-15T09:00:00Z",
    "time_advance_per_step_seconds": 1,
    "acting_principal": { "user_ref": "support_agents:agent_007", "role": "tier2_agent" },
    "init_script": "environment/init.py",
    "instructions": "environment/INSTRUCTIONS.md"
  },
  "tools": "tools/tools.json",
  "verifiers": "verifiers/",
  "oracle_tasks": "tests/oracle_tasks/",
  "docs": "README.md",
  "limits": { "max_tool_output_chars": 8000, "default_page_size": 20 }
}
```

### 4.2 Tool definition — `tools/tools.json` entries

```json
{
  "name": "update_ticket_status",
  "description": "Change the status of a ticket. Valid transitions: new→open, open→pending, pending→open, open|pending→solved, solved→closed, solved→open. Closed tickets are immutable.",
  "input_schema": {
    "type": "object",
    "properties": {
      "ticket_id": { "type": "string" },
      "status": { "type": "string", "enum": ["open", "pending", "solved", "closed"] },
      "note": { "type": "string", "description": "Optional internal note recorded with the change." }
    },
    "required": ["ticket_id", "status"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": { "ticket": { "$ref": "#/definitions/Ticket" }, "previous_status": { "type": "string" } },
    "required": ["ticket", "previous_status"]
  },
  "read_only": false,
  "permissions": ["tickets:write"],
  "idempotent": false,
  "paginated": false,
  "examples": [ { "input": { "ticket_id": "T-1042", "status": "solved" }, "output_summary": "Ticket T-1042 moved from pending to solved." } ]
}
```

### 4.3 Tool runtime contract

Every tool implementation (built-in or uploaded) has this signature:

```python
def update_ticket_status(ctx: ToolContext, *, ticket_id: str, status: str, note: str | None = None) -> dict: ...
```

`ToolContext` provides:
- `ctx.db` — a connection scoped to *this run's isolated database only*.
- `ctx.now()` — the frozen clock.
- `ctx.principal` — the acting user and their permissions.
- `ctx.ids` — the deterministic ID generator.
- `ctx.rng` — the seeded RNG.
- `ctx.log(event)` — structured event logging (written to `ticket_events`-style audit tables where the gym defines them, and to the trajectory).

Tools must raise `ToolError(code, message, details)` for expected failures. The engine turns these into structured tool results sent back to the model:

```json
{ "ok": false, "error": { "code": "INVALID_TRANSITION", "message": "Cannot move a closed ticket to open.", "details": { "current_status": "closed" } } }
```

Standard error codes: `VALIDATION_ERROR`, `NOT_FOUND`, `PERMISSION_DENIED`, `INVALID_TRANSITION`, `CONFLICT`, `LIMIT_EXCEEDED`, `WRITE_DISABLED`, `INTERNAL_ERROR`. Unexpected exceptions become `INTERNAL_ERROR` with a sanitized message. Stack traces go to logs, never to the model.

Successful results: `{ "ok": true, "data": { ... }, "meta": { "page": 1, "page_size": 20, "total": 134, "truncated": false } }`.

Rules:
- List and search tools must paginate.
- Outputs over `max_tool_output_chars` are truncated with `meta.truncated = true` and a note telling the model how to narrow the query.
- Arguments are validated against `input_schema` *before* execution. Outputs are validated against `output_schema` after execution (in development/validation mode; failures are recorded as gym bugs).

### 4.4 Verifier definition — `verifiers/*.json` or inline in a task

```json
{
  "id": "ticket_created_for_john_doe",
  "type": "sql",
  "description": "A new high-priority ticket exists for customer John Doe (cust_118), assigned to the billing group.",
  "required": true,
  "weight": 0.4,
  "query": "SELECT priority, group_name, status FROM tickets t JOIN groups g ON g.id = t.group_id WHERE t.customer_id = 'cust_118' AND t.created_at >= :episode_start ORDER BY t.created_at DESC LIMIT 1",
  "expect": { "row_count": 1, "values": { "priority": "high", "group_name": "Billing", "status": "new" } },
  "failure_message": "No new high-priority billing ticket found for John Doe."
}
```

Verifier types:
1. **`sql`** — read-only query on the final state; `expect` supports `row_count`, exact `values`, and operators (`eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `in`, `contains`, `regex`, `is_null`, `not_null`).
2. **`python`** — `def verify(initial_db, final_db, trajectory, task) -> VerifierResult`, run in the sandbox with read-only DB copies.
3. **`tool_output`** — asserts that a given tool was or was not called, with matching arguments or outputs (e.g. "`send_customer_response` called exactly once for T-1042").
4. **`state_diff`** — compares initial and final snapshots: expected inserts/updates/deletes per table, and **`allowed_changes`**: any change outside the allowed set is a collateral-damage failure.
5. **`composite`** — `all_of`, `any_of`, `n_of`, and `not`, nesting other verifiers.
6. **`llm_judge`** (optional, Part B) — rubric-based, clearly labelled **non-deterministic**. It can never count toward `required` success, only toward a separate, separately reported score.

Every verifier result records: `id`, `passed`, `score`, `expected`, `actual`, `explanation`, `duration_ms`, `error` (if the verifier itself crashed — this is distinct from a fail).

**Every task must include a `state_diff` collateral-damage verifier by default.** The author may relax it explicitly.

### 4.5 Task definition

```json
{
  "id": "task_01H...",
  "name": "Escalate John Doe's double-charge complaint",
  "description": "...",
  "category": "ticket_triage",
  "difficulty": "medium",
  "tags": ["billing", "multi-step"],
  "benchmark": "helpdesk-v1",
  "gym": { "id": "helpdesk", "version": "1.0.0" },
  "system_message": "...",
  "system_message_template_id": null,
  "user_prompt": "...",
  "initial_state": { "type": "gym_default" },
  "acting_principal_override": null,
  "episode": { "seed": 42, "initial_time": null },
  "limits": { "max_steps": 30, "max_tool_calls": 40, "max_seconds": 300, "max_tokens": 100000 },
  "tool_policy": { "allow_writes": true, "allowed_tools": null, "denied_tools": [] },
  "retry_policy": { "model_retries": 3, "backoff": "exponential" },
  "stop_on_completion": true,
  "reward": { "shaping": { "enabled": false, "invalid_args": -0.02, "tool_error": -0.01, "forbidden_action": -0.1 } },
  "verifiers": [ "..." ],
  "success_criteria": { "mode": "all_required" },
  "oracle_solution": [ { "tool_name": "search_tickets", "arguments": { "query": "double charge", "customer_id": "cust_118" } } ],
  "validation_status": "validated"
}
```

`initial_state.type` options: `gym_default`, `snapshot` (by snapshot ID), `uploaded_database` (by database ID), `previous_run_final_state` (by run ID).

### 4.6 Trajectory and run record

Each run has a unique `run_id` (ULID) and stores:

- **Frozen config snapshot:** the full task JSON as executed, model config (provider, model ID, resolved version if the provider reports one, sampling params), gym ID + version + manifest hash, system message as assembled, initial-state snapshot hash, and verifier definitions + hashes.
- **Steps:** `{step, timestamp, type: system_event|agent_message|tool_call|tool_result|error, content, tool_name, arguments, result, status, duration_ms, tokens_in, tokens_out, provider_response_id, reward_shaping_delta}`.
- **Outcome:** termination reason (`final_answer`, `max_steps`, `max_tool_calls`, `timeout`, `token_limit`, `cancelled`, `error`), final answer text, terminal reward, shaped reward, success, verifier results, state diff summary, total tokens, estimated cost, duration.

Never fabricate or display hidden chain-of-thought. Record only observable model outputs: visible text, tool calls, provider-supplied reasoning summaries if the provider returns them explicitly, and tool results.

### 4.7 Training export format (JSONL, one run per line)

```json
{
  "run_id": "...", "task_id": "...", "gym": "helpdesk@1.0.0", "model": "ollama/qwen2.5:14b",
  "messages": [ {"role": "system", "content": "..."}, {"role": "user", "content": "..."},
                {"role": "assistant", "content": "...", "tool_calls": [ ... ]},
                {"role": "tool", "tool_call_id": "...", "content": "..."} ],
  "tools": [ "...tool schemas exposed in this run..." ],
  "rewards": { "terminal": 0.8, "shaped": 0.76, "success": false, "per_step": [0, 0, -0.01, 0] },
  "verifier_results": [ ... ],
  "metadata": { "seed": 42, "difficulty": "medium", "category": "ticket_triage", "termination": "final_answer" }
}
```

Also support OpenAI-style and Anthropic-style message formats as export options, and filters (success only, reward ≥ threshold, by model/gym/task/benchmark).

---

## 5. Isolation and State Management

- **Template + per-run copy.** Each gym version has an immutable *template* database (schema + seed). Every run gets its own copy:
  - SQLite: file copy into a per-run directory.
  - PostgreSQL: `CREATE DATABASE run_<id> TEMPLATE gym_<id>_<version>` (or a per-run schema if template DBs are unavailable; log the decision).
- Runs never share a writable database. Tool Explorer sessions (Part B) get their own explicitly created environment instances, never a live run's database.
- **Snapshots:** capture the initial state (hash recorded on the run) and the final state of every run. Snapshots are content-addressed and can be used as the initial state of new tasks.
- **State diff:** compute per-table inserts/updates/deletes between the initial and final snapshots. Store a summary on the run; compute the full diff on demand.
- **Lifecycle:** per-run databases are kept for a configurable retention window (default 7 days), then garbage-collected (final-state snapshot kept). Add a cleanup job and an admin action.
- **Concurrency:** a configurable worker concurrency limit (default 4). Isolation must hold under concurrent runs of the same task (tested).

---

## 6. Model Providers

Support, through one adapter interface:

- Ollama (local) — including listing available local models.
- OpenAI API.
- Anthropic API.
- Google Gemini API.
- Any OpenAI-compatible endpoint (vLLM, LM Studio, OpenRouter, etc.).
- **Scripted provider (testing only)** — replays a fixed list of actions (e.g. a task's oracle solution). Runs from it are flagged `is_scripted = true`, visibly labelled in every UI surface, and excluded from analytics and leaderboards by default. It exists so the loop, verifiers, and isolation can be tested deterministically without an LLM. It must never be presented as a real model.

Adapter interface:

```python
class ModelAdapter(Protocol):
    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse: ...
    async def test_connection(self) -> ConnectionStatus: ...
    def capabilities(self) -> Capabilities: ...   # native_tool_calling, parallel_tool_calls, max_context, reasoning_summaries
```

- Normalize every provider's tool-calling format into one internal `ToolCall` representation and back.
- **Fallback for models without native tool calling:** a ReAct-style text protocol (documented format, strict parser, parse errors returned to the model as structured errors and counted). Selected automatically from `capabilities()` or forced in the model config.
- Per-model config: display name, provider, model identifier, API endpoint, API key or local connection config, context window, temperature, max output tokens, timeout, extra provider params (JSON), and **pricing** (input/output price per 1M tokens) for cost estimates.
- "Test connection" before saving: makes a minimal real call and reports latency and tool-calling support.
- Credentials are encrypted at rest (Fernet/AES-GCM with a key from the environment), never returned to the frontend after saving (masked), and never logged.
- Document a recommended local test model with good tool calling (e.g. Qwen2.5 7B/14B Instruct or Llama 3.1 8B Instruct via Ollama) in the README.

---

## 7. Agent Execution Engine

Runs in worker processes. For each run:

1. Load and freeze the task, model, and gym config (Section 4.6).
2. Create the isolated environment instance and call `reset()` (initial state, seed, clock, principal).
3. Load the gym's tools, filtered by the task's tool policy (allowed/denied tools; write tools removed or blocked when `allow_writes = false` — configurable as "hide" or "block with `WRITE_DISABLED`").
4. Assemble the agent instructions: system message + gym environment instructions + acting-principal context. The user prompt stays a separate message. The assembled form is previewable in the UI and stored on the run.
5. Loop: call the model → parse tool calls → validate arguments → `step()` each call (parallel tool calls executed sequentially in order, deterministically) → return results → repeat.
6. Stop on final answer, any limit, cancellation, or a fatal error.
7. Snapshot the final state, compute the diff, run the verifiers, compute the reward, and write the evaluation report.
8. Stream every event live (Section 13) and persist it.

Required behavior:
- Step, tool-call, time, and token limits, all enforced and reported as `truncated` with a reason.
- Model call retries with exponential backoff for transient errors (429/5xx/timeouts); non-transient errors end the run with `error`.
- Cancellation at any point (cooperative, checked between steps and during model calls with a timeout). Pause/resume between steps where supported.
- Token usage and estimated cost per step and per run.
- The agent has **no direct database access**. It interacts only through registered tools, unless the gym explicitly defines a database-access tool (which must itself respect read-only/permission flags).
- Structured logs (JSON) with run ID correlation; no secrets in logs.

---

## 8. The Five Built-in Gyms

Each gym must have: its own isolated database and schema; its own tool definitions and implementations following Section 4.3; its own API endpoints; seeded realistic data; a defined initial state and frozen start time; an acting principal with permissions; enforced constraints and state transitions; a documentation page; an inspectable schema; at least **8 oracle tasks** (3 easy, 3 medium, 2 hard) with oracle solutions and verifiers, all passing validation (Section 10).

**Seed data quality requirements (all gyms):**
- Realistic volume (hundreds of records in the main entities, not a handful).
- Coherent relationships (threads reference real messages, orders reference real products and customers, etc.).
- Deliberate **distractors** that make tasks non-trivial: people with similar names (two "John"s), near-duplicate records, stale vs. current discussions, closed vs. open items, records the principal has no permission to see.
- Fixed timestamps relative to the gym's `initial_time`.
- Seeds are deterministic SQL or a deterministic generator script with a fixed seed.

### Gym 1 — Messaging & Collaboration (Slack-like)

Capabilities: list workspaces; list channels; read channel messages; search messages; send messages; reply in threads; create channels; update channel details; add/remove users to/from channels; retrieve user profiles; send direct messages; manage channel membership; add reactions.

Entities: users, workspaces, channels, messages, threads, reactions, channel memberships, direct messages.

Constraints to enforce: private channels visible only to members; the principal can only post in channels they belong to; only channel admins can rename channels or remove members; archived channels are read-only; channel names unique per workspace and lowercase-hyphenated; DMs only between users in the same workspace.

### Gym 2 — CRM (Salesforce-like)

Capabilities: retrieve customer/account records; search contacts; create contacts; update customer information; create leads; update lead status; assign leads to sales reps; create and update opportunities; add notes; retrieve account history; schedule follow-up tasks.

Entities: accounts, contacts, leads, opportunities, activities, notes, sales representatives, tasks.

Constraints: lead status `new → contacted → qualified → converted | disqualified`; converting a lead creates or links an account, contact, and opportunity; opportunity stages with probability rules; closed-won/closed-lost opportunities are immutable except notes; only managers can reassign leads owned by other reps; contact emails unique per account; follow-ups cannot be scheduled in the past (relative to the frozen clock).

### Gym 3 — Project Management (Jira/Asana-like)

Capabilities: list projects; retrieve project details; create projects; create tasks/issues; assign tasks; update task status; change priority; add comments; create subtasks; set deadlines; retrieve sprint information; manage project members; search tasks.

Entities: projects, tasks, issues, users, teams, comments, sprints, labels, attachments (metadata only), project memberships.

Constraints: workflow `todo → in_progress → in_review → done` (plus `blocked`); a parent cannot be `done` while it has open subtasks; assignees must be project members; deadlines must fall on or after creation time; only one active sprint per project; issue keys follow `PROJ-123` and are generated deterministically.

### Gym 4 — E-commerce & Order Management

Capabilities: search products; retrieve product info; create products; update inventory; retrieve customers; search orders; create orders; update order status; cancel orders; process simulated refunds; retrieve payment records; manage shipments; update shipping information.

Entities: products, categories, customers, orders, order items, payments, refunds, inventory, shipments, addresses.

Constraints: order status `pending → paid → fulfilled → shipped → delivered` (plus `cancelled`, `returned`); cancellation only before `shipped`; creating/cancelling orders adjusts inventory atomically and cannot drive stock negative; total refunds cannot exceed the captured payment; refunds above a threshold (e.g. $500) by the principal go to `pending_approval` instead of `processed`; the shipping address can only change before `shipped`; prices and totals use integer minor units (cents).

### Gym 5 — Customer Support / Helpdesk (Zendesk-like)

Capabilities: list tickets; search tickets; retrieve ticket details; create tickets; update ticket status; assign tickets to agents/groups; change priority; add internal notes; send customer responses (public comments); manage tags; retrieve customer history; search knowledge-base articles; create and update KB articles.

Entities: tickets, customers, support agents, groups, ticket comments (public/internal), ticket events (audit trail), KB articles, categories, tags, organizations, SLA policies.

Constraints: status `new → open → pending → solved → closed` with the transitions in Section 4.2; closed tickets immutable; internal notes never visible to customers (a verifier must be able to check this); SLA due times computed from priority and the frozen clock; every mutation writes a `ticket_events` row; only agents in a group can be assigned that group's tickets; KB articles have `draft → published → archived` states.

---

## 9. Evaluation and Verification Engine

- Never evaluate an agent only on its final natural-language response. Verify the actual environment state and the observable trajectory.
- Verifiers run after the episode ends, on **read-only** copies of the initial and final state, with a per-verifier timeout. Python verifiers run only in the sandbox.
- The agent never sees verifier definitions, expected values, or the verifier's database access. No tool may expose verifier data.
- Support multiple conditions per task, partial credit via weights, required vs. optional conditions, and overall success criteria (`all_required`, `score_threshold`, or both).
- **Evaluation report** per run: overall success/failure, total score, terminal and shaped reward, each verifier's result with expected vs. actual values and an explanation, collateral-damage findings from the state diff, duration, tool-call count, token usage, and estimated cost.

Worked example (must exist as an oracle task in the Helpdesk gym):

Task: *"Create a high-priority support ticket for customer John Doe about the duplicate charge on his March invoice, and assign it to the Billing group."* (The seed includes a second customer named John — John Dough — as a distractor.)

Verifiers: a new ticket exists (`state_diff`); it belongs to John Doe, not John Dough (`sql`); priority is high (`sql`); assigned group is Billing (`sql`); status is `new` or `open` (`sql`); no other tickets were modified (`state_diff` allowed_changes); `create_ticket` was called exactly once (`tool_output`). Each condition reports its own result.

---

## 10. Task and Verifier Validation (oracle checks)

A task cannot be marked `validated` (and cannot be used in benchmarks) unless the platform automatically confirms:

1. **Solvable:** running the task's `oracle_solution` through the scripted provider ends with `success = true` and terminal reward = 1.0.
2. **Not trivially passing:** evaluating the verifiers against the *unmodified initial state* (no actions) gives `success = false`.
3. **Deterministic:** running the oracle twice gives identical final-state hashes and identical verifier results.
4. **Collateral-damage check is active:** the default `state_diff` verifier is present, or its removal is explicitly acknowledged.
5. **Prompt hygiene warning (non-blocking):** flag if the user prompt contains verifier expected values verbatim.

Show validation results in the task UI. Re-validate automatically when the task, its verifiers, or the gym version changes.

---

## 11. Rollouts and Benchmarking (core functionality, UI in Part B)

- **Batch runs:** run a task or a benchmark (set of tasks) × N repeats × M models with a concurrency limit, as one tracked batch job with progress, cancellation, and partial results.
- **Metrics:** success rate, mean/median reward, pass@k, pass^k (all k runs succeed — consistency), mean steps, mean tool calls, mean tokens, mean cost, mean duration, error/timeout rates, and per-verifier failure frequency.
- **Export:** CSV and JSON for results; JSONL (Section 4.7) for trajectories.

---

# PART B — PLATFORM MILESTONE

---

## 12. Application Modules and Navigation

Sidebar navigation with: Dashboard · Gyms · Databases · Tools · Models · Tasks · Runs · Rollouts & Benchmarks · Analytics · Settings (users, roles, API keys, retention, audit log).

## 13. Live Execution Monitoring

**Overview:** task name, model, gym, status, start time, elapsed time, current step, tool-call count, token usage, estimated cost.

**Trajectory timeline** (chronological, streamed live via SSE): for each step — step number, model response text, any provider-supplied reasoning summary (clearly labelled as such; never fabricated chain-of-thought), selected tool, arguments, execution status, output, duration, and errors. Visually distinguish agent messages, tool calls, tool results, system events, and errors. Arguments and outputs are in expandable JSON panels.

**Environment state panel:** browse the run's live database through gym-aware views (messages, tasks, tickets, orders, contacts, …) and raw tables; highlight rows changed so far (live diff against the initial snapshot).

**Controls:** start, pause/resume (between steps), stop (graceful, then evaluate), cancel (no evaluation). Reconnecting to a running run must resume the stream without losing events.

## 14. Task Creation

Fields and sections:

- **A. Task info:** name, description, category, difficulty, tags, optional benchmark/project.
- **B. Agent selection:** searchable model picker showing name, provider, key config, and live connection status.
- **C. Gym selection:** name, description, version, status, associated database, and the gym's tools (only the selected gym's tools are shown).
- **D. System message:** Monaco editor; write from scratch or start from a saved template; save as a template; **preview the fully assembled instructions** exactly as the model will receive them. Kept separate from the user prompt.
- **E. User task prompt:** large editor, natural language.
- **F. Initial state:** gym default seed, existing snapshot, uploaded database, or a previous run's final state.
- **G. Execution config:** max steps, max tool calls, max time, max tokens, temperature, retry policy, tool allow/deny list, write permission, stop on completion, seed, frozen start-time override, acting-principal override.
- **H. Evaluation config:** add/edit verifiers of every type (form builders for SQL/tool-output/state-diff/composite; Monaco for SQL and Python), weights, required flags, success criteria, reward shaping, upload verifier JSON files; a **"Test verifiers against current state"** button and a **"Validate task"** button that runs Section 10.
- **I. Oracle solution:** record one by running tools manually in a Tool Explorer session tied to this task, or write it as JSON.
- **Actions:** Save Task, Save and Run, Save and Validate.

## 15. Task and Run History

View/search all tasks; filter by gym, model, status, difficulty, category, benchmark, validation status; view details; re-run (with the exact frozen config, or with the current config — the user chooses); duplicate; edit; compare 2–4 runs side by side (config diff, trajectory alignment by step, verifier result diff, final state diff); export results.

## 16. Dashboard

All statistics come from real application data (empty states when there is no data — no placeholder numbers): total gyms, tools, models, tasks, runs; success and failure rates; average duration; recent runs; recent gym registrations; agent performance overview. Charts: completion rate over time, performance by gym, performance by model, execution trends, score distribution. Scripted runs are excluded by default (toggle).

## 17. Analytics

Compare models on the same task, models across a gym, one model across gyms, performance by difficulty and category, tool-usage patterns (frequency, error rate per tool, common sequences), cost and time, consistency across repeats (pass@k / pass^k), and a **failure breakdown** showing which verifiers/requirements agents fail most. Export CSV/JSON.

## 18. Gyms: Documentation, Tool Explorer, Upload

**Gym documentation page:** overview, supported operations, acting principal and permissions, state machines/constraints, database schema (tables, columns, relationships, ER view), tool list with descriptions, input/output schemas and example calls, initialization instructions, known constraints, oracle tasks.

**Tool Explorer:** pick a gym → create (or pick) an explicit environment instance (from default seed or a snapshot) → pick a tool → fill a form generated from its JSON Schema → execute → inspect the result and the resulting state diff. Instances are labelled, resettable, and deletable. They never touch a live run.

**Gym Registration Wizard:**
1. **Info:** name, description, domain, version, author, documentation, environment instructions, supported operations.
2. **Upload package:** a ZIP with the layout below, plus `gym.json` per Section 4.1. Write the full package spec to `docs/GYM_PACKAGE_SPEC.md` and ship a downloadable **example gym package** (a small working gym) and a `gymctl validate <path>` CLI.
   ```
   gym-package/
     gym.json  README.md
     tools/ (tools.json + implementation)  environment/  database/  migrations/
     seed/  verifiers/  tests/oracle_tasks/
   ```
3. **Tool registration:** auto-discover tools and show name, description, parameters and types, required parameters, return schema, implementation status (found/missing/failing), permissions, read-only vs. state-modifying. Each tool can be test-run in a sandboxed instance.
4. **Database connection:** upload SQLite; connect external PostgreSQL; upload a SQL dump; import schema; import seed data; or create a new database from the gym's schema. Validate schema compatibility against `required_tables` and the tools' expectations, and show tables, relationships, columns, and sample rows.
5. **Validation:** manifest validation; tool registration; tool input/output schema validation; database connection; schema compatibility; environment initialization; tool execution smoke tests; verifier loading; and running the package's oracle tasks (Section 10). Show every check with pass/fail and errors. The gym can be activated only when all required checks pass.

Gym versions are immutable once activated. A new upload with the same ID creates a new version; old runs keep pointing at their version.

## 19. Database Management

View all registered databases; associate them with gyms; upload SQLite; import SQL dumps; connect PostgreSQL; inspect schemas and relationships; browse tables; preview records; execute **read-only** SQL (enforced by a read-only connection/role plus statement validation, with a row limit and timeout); reset a gym's template to its seed; create, list, restore, and delete snapshots; compare two snapshots (diff view). Credentials are never exposed to the frontend or logs.

## 20. UI/UX

Professional research-tool feel (references: Linear, Vercel, Cursor). Clean sidebar, compact information-dense layouts, consistent spacing, professional typography, dark and light themes, responsive layouts, sortable/filterable tables, searchable dropdowns, expandable detail panels, code editors, clear status indicators (queued, running, paused, succeeded, failed, error, cancelled, timed out). Avoid landing-page aesthetics, heavy gradients, oversized cards, gratuitous animation, fake stats, non-functional buttons, placeholder charts, and mock results presented as real. Every list view has proper loading, empty, and error states.

---

# CROSS-CUTTING

## 21. Security and Isolation

Treat uploaded gyms, tools, database files, and verifiers as untrusted.

- **Auth:** email/password with hashed passwords (argon2/bcrypt) and session or JWT auth; first-run admin bootstrap via CLI/env.
- **RBAC:** `admin` (everything, including settings and gym activation), `researcher` (create gyms/tasks/runs, upload), `viewer` (read-only). Enforce in the API, not just the UI.
- **Secrets:** encrypted at rest with a key from the environment; masked in API responses; redacted from logs and trajectories.
- **Uploads:** file type allowlist, size limits (configurable), ZIP-bomb protection (limits on entry count and total uncompressed size), path-traversal protection (reject absolute paths, `..`, and symlinks in archives), SQLite file integrity check.
- **Sandbox:** uploaded tool code and Python verifiers run only in Docker containers started by the sandbox runner, never in the API or worker process. Containers: no network by default (an internal-only network to the run's Postgres database when needed), read-only root filesystem, non-root user, dropped capabilities, `no-new-privileges`, CPU/memory/PID limits, wall-clock timeout, and a writable tmpfs only. Communication over a JSON-RPC protocol on stdin/stdout. Document the threat model in `docs/SECURITY.md`, including the residual risk of Docker-socket access by the runner.
- **SQL safety:** parameterized queries everywhere; read-only roles/connections for query consoles and verifiers.
- **Isolation:** per-gym and per-run database isolation (Section 5), proven by tests.
- **Audit log:** auth events, gym uploads/activations, credential changes, database connections, run starts/cancellations, and admin actions.
- Rate limits on auth and on expensive endpoints.

## 22. Testing and Acceptance Criteria by Phase

Phases, in order. Each phase's tests must pass before the next phase starts. Record results in PROGRESS.md.

**Phase 1 — Foundation:** repo structure, docker compose, Postgres/Redis, Alembic, auth + RBAC, the shared schemas package (Section 4), base UI layout with sidebar and themes.
- ✅ `docker compose up` starts all services. `make test` runs. Login works. Role-restricted endpoints return 403 for the wrong role. JSON Schemas are exported for every contract.

**Phase 2 — Environment runtime + first two gyms (Helpdesk, E-commerce):** episode API, tool context, frozen clock, deterministic IDs, isolation, snapshots, diff, structured tool errors.
- ✅ Unit tests for every tool (success, validation error, permission denied, invalid transition). Isolation test: 4 concurrent runs of the same task with different actions → no cross-contamination. Determinism test: the same action sequence → identical final-state hash. The reset/step/close HTTP API works.

**Phase 3 — Evaluation engine + oracle validation:** all verifier types except `llm_judge`; reward; evaluation report; scripted provider; Section 10 validation.
- ✅ All oracle tasks for the first two gyms pass validation (solvable, not trivially passing, deterministic). A deliberately broken verifier is caught. A collateral-damage action is caught.

**Phase 4 — Model providers + agent execution engine:** adapters, ReAct fallback, limits, retries, cancellation, token/cost tracking, worker queue, SSE streaming.
- ✅ An end-to-end run with the scripted provider. An end-to-end run with a real local Ollama model if one is available (otherwise documented as skipped — never faked). Limit, timeout, and cancellation tests. Adapter unit tests with recorded provider responses for each provider's tool-call format.

**Phase 5 — Remaining three gyms (Slack, CRM, Project Management):** to the same standard as Phase 2–3.
- ✅ The same tool, isolation, determinism, and oracle-validation tests pass for all five gyms.

**— Core milestone complete. Update PROGRESS.md with a core-milestone summary before continuing. —**

**Phase 6 — Task creation UI, system-message templates, live monitoring UI, Tool Explorer.**
- ✅ Playwright e2e: create a task in the UI → validate it → run it with the scripted provider → watch the live trajectory → see the evaluation report.

**Phase 7 — Database management module.**
- ✅ Upload a SQLite file, import a SQL dump, connect Postgres (in compose), browse it, run a read-only query; write statements are rejected.

**Phase 8 — History, run comparison, rollouts/batches, analytics, dashboard, exports.**
- ✅ A batch of 2 tasks × 3 repeats × 2 models completes with correct pass@k/pass^k. Exports validate against the schemas. The dashboard shows real numbers and empty states.

**Phase 9 — Custom gym upload, validation, and registration.**
- ✅ The example gym package uploads, validates, activates, and runs end to end. Malicious-package tests are rejected or contained: path traversal, ZIP bomb, a tool that attempts network access, a tool that attempts to read host files, a verifier that loops forever.

**Phase 10 — Hardening and docs.**
- ✅ Security tests pass. README, API docs (OpenAPI + `docs/API.md`), `GYM_PACKAGE_SPEC.md`, `SECURITY.md`, and setup instructions are complete. A fresh clone → `make setup && docker compose up` → a working platform with five seeded gyms and validated oracle tasks.

## 23. Deliverables

- A working monorepo meeting all of the above.
- Alembic migrations, seed scripts, `.env.example` (no real secrets), Makefile, docker compose.
- README: architecture overview, setup, running frontend/backend/workers/sandbox/databases, configuring model providers (including Ollama), running tests, the gym package format, and limitations.
- `PROGRESS.md`, `docs/PLAN.md`, `docs/DECISIONS.md`, `docs/API.md`, `docs/GYM_PACKAGE_SPEC.md`, `docs/SECURITY.md`.
- An example custom gym package (ZIP + source).
- Automated tests: gym tools, isolation, determinism, agent execution, verifiers and reward, oracle validation, custom gym registration, security cases, e2e UI flow.

## 24. Non-negotiables (summary)

1. All five gyms are functional, with their own tools and databases, realistic seeds, enforced constraints, and validated oracle tasks.
2. Tools perform real operations against the run's isolated database; changes persist across tool calls within a run.
3. Every run is isolated, resettable, deterministic given the same actions, and reproducible from its frozen config.
4. The agent actually executes tool calls through a unified provider layer; trajectories are fully recorded.
5. Evaluation inspects the actual environment state and includes collateral-damage checks; rewards are computed and exportable.
6. Tasks are validated with oracle solutions before use in benchmarks.
7. Uploaded code and Python verifiers run only in the sandbox.
8. No mock data, fake statistics, or simulated model runs are presented as real. If an API key or local model is unavailable, say so clearly and use the scripted provider only for clearly labelled testing.

**Final objective:** a working platform where a researcher can select a model and a gym, write a system message and a natural-language task, run the agent against a realistic simulated environment, watch every tool interaction live, objectively verify (with validated verifiers) whether the task was completed, and export rewarded trajectories for training and benchmarking.
