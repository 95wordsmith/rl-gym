# Implementation Plan

Status of each item lives in [`PROGRESS.md`](../PROGRESS.md). Non-obvious choices are logged in
[`DECISIONS.md`](DECISIONS.md) (referenced below as **D-nn**).

## 1. Repository layout

```
apps/web/                         Next.js (App Router) frontend
services/api/rlgym_api/           FastAPI app — routers only (thin), deps, error mapping, SSE
services/worker/rlgym_worker/     Arq worker — job wrappers around the agent engine
packages/core/rlgym_core/         Pydantic contracts (Section 4) + JSON Schema export
packages/sdk/rlgym_sdk/           Gym-author SDK: ToolContext, ToolError, GymDatabase, clock, ids
packages/toolexec/rlgym_toolexec/ Tool execution: arg/output validation, dispatch, truncation, sandbox client
packages/envruntime/rlgym_envruntime/  Gym package loader, DB backends, isolation, snapshots, diff, Environment
packages/evaluation/rlgym_evaluation/  Verifier engine (sql/python/tool_output/state_diff/composite/llm_judge), reward, report
packages/providers/rlgym_providers/    Model adapters (Ollama/OpenAI/Anthropic/Gemini/OpenAI-compatible/Scripted) + ReAct fallback
packages/agent/rlgym_agent/       Agent execution engine: episode loop, limits, retries, cancellation, events
packages/platformsvc/rlgym_platform/   ORM models + domain services (one sub-package per management area)
packages/gyms/<gym_id>/           Built-in gyms in the *same* package format as uploaded gyms
sandbox/image/                    Sandbox container image + JSON-RPC harness (stdin/stdout)
sandbox/runner/rlgym_sandbox_runner/   Sandbox runner service (only component with Docker access)
migrations/                       Alembic
tests/                            unit, integration, gyms, security, e2e (Playwright lives in apps/web/e2e)
examples/gym-package/             Example custom gym (source + zip)
docs/                             PLAN, DECISIONS, API, GYM_PACKAGE_SPEC, SECURITY
scripts/dev.py                    Cross-platform task runner (Makefile targets delegate to it — D-03)
```

### Dependency direction (no cycles)

```
core ← sdk ← toolexec ← envruntime ← evaluation ← agent ← platformsvc ← api / worker
core ← providers ← agent
core, sdk, toolexec, envruntime, evaluation → installed in the sandbox image
```

## 2. Required backend separation → modules

| # | Area (spec §2) | Module |
|---|---|---|
| 1 | Platform management (auth, users, settings, audit) | `rlgym_platform.platform_mgmt` (+ `rlgym_platform.security`) |
| 2 | Gym management (registry, manifests, packages, docs) | `rlgym_platform.gym_mgmt` on top of `rlgym_envruntime.package/registry` |
| 3 | Database management (connectors, snapshots, isolation) | `rlgym_platform.db_mgmt` on top of `rlgym_envruntime.backends/snapshots/diff` |
| 4 | Model management (providers, credentials, adapters) | `rlgym_platform.model_mgmt` on top of `rlgym_providers` |
| 5 | Task management (tasks, templates, verifier configs) | `rlgym_platform.task_mgmt` (incl. oracle validation orchestration) |
| 6 | Agent execution (episode loop, limits, streaming) | `rlgym_agent` + `rlgym_platform.run_mgmt` + `services/worker` |
| 7 | Tool execution (validation, dispatch, sandboxing) | `rlgym_toolexec` + `sandbox/` |
| 8 | Evaluation (verifiers, reward, reports) | `rlgym_evaluation` |
| 9 | Rollouts & export (batch runs, metrics, dataset export) | `rlgym_platform.rollouts`, `rlgym_platform.export`, `rlgym_platform.analytics` |

Routers in `services/api` only parse/validate HTTP, call a service function, and map domain errors to HTTP.

## 3. Service boundaries (runtime processes)

| Process | Role | Talks to |
|---|---|---|
| `web` | Next.js UI | `api` (HTTP + SSE, cookie session) |
| `api` | REST + SSE; never runs the agent loop | Postgres, Redis, data volume, `sandbox-runner` |
| `worker` (Arq) | Agent execution, batches, validation, cleanup | Postgres, Redis, data volume, `sandbox-runner`, model providers |
| `sandbox-runner` | Starts hardened containers; proxies JSON-RPC | Docker socket only |
| sandbox containers | Run uploaded gym code / Python verifiers | nothing (no network, no mounts — D-08) |
| `postgres` | Platform metadata | — |
| `gymdb` (Postgres) | Postgres-backed gym databases | — |
| `redis` | Arq queue + run-event pub/sub + control flags + rate limits | — |

## 4. Data model (platform metadata, Postgres)

`users`, `api_keys`, `settings`, `audit_logs`, `gyms`, `gym_versions`, `databases`, `snapshots`,
`models`, `system_message_templates`, `tasks`, `runs`, `run_events`, `env_instances`, `batches`.

- IDs are ULIDs (string, 26 chars) except `gyms.id` (the manifest slug).
- `tasks.definition` stores the full Section 4.5 task JSON; searchable fields are denormalised columns.
- `runs.config_snapshot` is the frozen config (4.6); `run_events` is the append-only trajectory
  (`run_id`, `seq`) and is the source of truth for SSE replay.
- Gym *state* never lives in the platform DB: it lives in per-instance databases under the data
  volume (`data/envs/<instance>/state.sqlite`) or per-run Postgres databases, and in the
  content-addressed snapshot store (`data/snapshots/<sha256>.sqlite`).

## 5. Key runtime designs

### Environment contract (§3)
`rlgym_envruntime.Environment` implements `reset / step / state_snapshot / close` (+ `truncate`,
`evaluate`). The agent loop (`rlgym_agent.EpisodeRunner`) only ever touches the environment through
this interface; the HTTP API (`/envs/{id}/reset|step|close`) exposes the same object.

- **Clock:** `now = initial_time + step_index × time_advance_per_step_seconds`; constant within a step.
- **IDs:** `ctx.ids.next(name, prefix=…)` is a counter persisted in the run DB (`_rlgym_sequences`),
  lazily initialised from the highest existing ID; `ctx.ids.token(ns)` = SHA-256(seed, ns, counter).
- **RNG:** `ctx.rng = Random(SHA-256(seed, step_index))`.
- **Episode state** (seed, step index, principal, limits, status) is persisted in `_rlgym_meta` inside
  the run DB, so an instance can be re-attached by any process (API replica, worker) — D-06.
- **Principal:** resolved from `table:id`; role → permissions from the manifest; the executor enforces
  each tool's declared `permissions`; tools enforce row-level rules.

### Isolation (§5)
Immutable template per gym package hash → per-instance copy (SQLite file copy / `CREATE DATABASE …
TEMPLATE`). Snapshots are logical-content-addressed (SHA-256 over a canonical dump) — D-07.

### Tool execution (§4.3)
`ToolExecutor`: tool policy → permission check → JSON-Schema argument validation → dispatch (in-process
for trusted built-in gyms, sandbox session for uploaded gyms) inside one DB transaction → error
normalisation (`ToolError` → structured error; anything else → `INTERNAL_ERROR`, sanitized) → output
schema validation (validation mode) → truncation to `max_tool_output_chars`.

### Evaluation (§9) and validation (§10)
Verifiers run on read-only connections to the stored initial and final snapshots, each with a timeout.
`python` verifiers run only through the sandbox client. Oracle validation runs the *real* agent loop
with the scripted adapter: solvable, not trivially passing, deterministic (two runs → same state hash
and verifier results), collateral check present, prompt-hygiene warning.

### Agent engine (§7)
Async loop in the worker: assemble instructions → model call (retries/backoff, timeout, cancel watch)
→ normalised tool calls → `env.step` sequentially → events. Every event is persisted to `run_events`
then published on Redis; SSE replays from the DB after `Last-Event-ID`, then follows pub/sub (D-10).

### Sandbox (§21)
Runner service owns the Docker socket. Containers: `--network none --read-only --user 65534
--cap-drop ALL --security-opt no-new-privileges --pids-limit --memory --cpus --tmpfs /tmp`, no volume
mounts at all; gym package + database bytes are passed over the JSON-RPC channel (D-08).

## 6. Requirement → module map (spec sections)

| Spec | Where |
|---|---|
| §3.1 Episode API | `rlgym_envruntime/environment.py`, `rlgym_api/routers/envs.py` |
| §3.2 Reward | `rlgym_evaluation/reward.py`, shaping deltas in `environment.py` |
| §3.3 Determinism | `rlgym_sdk/clock.py`, `ids.py`; tests `tests/integration/test_determinism.py` |
| §3.4 Principal | `rlgym_sdk/principal.py`, `rlgym_toolexec/executor.py` |
| §4.1–4.7 Contracts | `rlgym_core/*` + `schemas/*.schema.json` (exported) |
| §5 Isolation/state | `rlgym_envruntime/backends/*`, `snapshots.py`, `diff.py`, `manager.py` |
| §6 Providers | `rlgym_providers/*` |
| §7 Engine | `rlgym_agent/*`, `rlgym_worker/*`, `rlgym_platform/run_mgmt/*` |
| §8 Gyms | `packages/gyms/{helpdesk,ecommerce,slack,crm,projects}` |
| §9 Evaluation | `rlgym_evaluation/*` |
| §10 Validation | `rlgym_platform/task_mgmt/validation.py` (uses `rlgym_agent`) |
| §11 Rollouts | `rlgym_platform/rollouts/*`, `rlgym_platform/export/*` |
| §12–20 UI | `apps/web/app/(app)/*` |
| §18 Gym upload | `rlgym_platform/gym_mgmt/upload.py`, `validation.py`, `gymctl` CLI |
| §19 Databases | `rlgym_platform/db_mgmt/*` |
| §21 Security | `rlgym_platform/security/*`, `sandbox/*`, `docs/SECURITY.md` |

## 7. Phases and acceptance tests

Phases follow spec §22 exactly; each phase's tests are listed in `PROGRESS.md` with the command that
ran them and the result. Order of work:

1. **Phase 1** — workspace, contracts, ORM + Alembic, auth/RBAC, API skeleton, compose, base UI.
2. **Phase 2** — SDK, tool executor, env runtime, Helpdesk + E-commerce gyms, HTTP episode API.
3. **Phase 3** — verifier engine, reward, scripted adapter, oracle validation.
4. **Phase 4** — provider adapters, ReAct fallback, engine limits/retries/cancel, Arq worker, SSE.
5. **Phase 5** — Slack, CRM, Project-management gyms. *(Authoring of these gyms may run in parallel
   with Phase 4 because they depend only on Phase 2–3 contracts; the phase is only recorded complete
   after Phase 4's tests pass — D-12.)*
6. **Phases 6–9** — backend endpoints first, then UI pages against the frozen OpenAPI contract.
7. **Phase 10** — security tests, docs, fresh-clone verification.

## 8. Testing strategy

- `tests/unit` — pure logic (contracts, clock/ids, validators, verifier operators, adapters with
  recorded provider payloads, metrics).
- `tests/gyms` — data-driven tool cases shipped inside every gym (`tests/tool_cases.json`), a coverage
  meta-test (every tool has success + validation-error cases, permissioned tools have
  permission-denied cases, state-machine tools have invalid-transition cases), isolation,
  determinism, and oracle validation for every gym.
- `tests/integration` — API (ASGI transport) + engine + worker jobs, on SQLite by default and on
  Postgres/Redis when `RLGYM_TEST_DATABASE_URL` / `RLGYM_TEST_REDIS_URL` are set (D-04).
- `tests/security` — upload hardening, sandbox containment (marker `docker`), SQL console read-only.
- `apps/web/e2e` — Playwright against the running stack.
- Tests needing Docker, Ollama, Postgres or Redis are marked and **skipped with a visible reason**
  when the dependency is absent; PROGRESS.md records which were actually executed.

## 9. Later additions

This plan describes the original build. What came afterwards, with the decision that explains it:

| Addition | Where | Decisions |
|---|---|---|
| Importer for MCP tool definitions; seven imported gyms | `packages/agent/rlgym_agent/importer/`, `packages/sdk/rlgym_sdk/declarative/` | D-53 – D-56 |
| Several seed databases per gym; tool tests | `rlgym_envruntime/{seeds,seedsql,testing}.py`, `db_mgmt/seeds.py`, `gym_mgmt/tooltests.py` | D-42 – D-52 |
| Ready-made arguments for every tool | `rlgym_envruntime/samples.py` | D-66 |
| Default system message per gym | `gym_mgmt/system_messages.py`, `packages/gyms/*/environment/system_message.md` | D-67 |
| Task workbench: solve and verify inside the task form | `task_mgmt/workbench.py` | D-68 |
| Chat sessions | `rlgym_agent/conversation.py`, `chat_mgmt/`, migration `0002` | D-69 |
| Task reviews | `review_mgmt/`, migration `0002` | D-70 |
| Handbook in the application | `scripts/gen_web_handbook.py`, `apps/web/src/{content,lib/handbook.ts}` | D-71 |
