# Progress

_Last updated: 2026-12-11. This file states what was actually built and verified, how, and what was not._

Legend: ✅ implemented and verified as described · 🟡 implemented, with the stated gap · ⛔ not built

## Phase status

| Phase | Scope (spec §22) | Status | How the acceptance criteria were checked |
|---|---|---|---|
| 1 | Foundation: monorepo, contracts, platform database, auth, config, compose | ✅ | `docker compose up --build` starts Postgres, Redis, migrations, API, worker, sandbox runner and web UI; auth/RBAC tests |
| 2 | Environment runtime; Helpdesk and E-commerce gyms | ✅ | env-contract tests over HTTP; `gymctl validate --strict` for both gyms |
| 3 | Evaluation engine, oracle validation | ✅ | `tests/unit/evaluation`, validation of all 50 oracle tasks, worked example task present in Helpdesk |
| 4 | Model providers, agent engine, queue, SSE | 🟡 | scripted + **real Ollama run** through queue and SSE; hosted providers tested against wire fixtures only (no API keys here) |
| 5 | Messaging, CRM, Project Management gyms | ✅ | `gymctl validate --strict` for all three; `tests/gyms` |
| 6 | Task UI, templates, live monitoring, Tool Explorer | ✅ | browser tests (`apps/web/e2e`) against an isolated test API |
| 7 | Database management | ✅ | API tests; external PostgreSQL checked against a real server; browser test of the SQL console |
| 8 | History, comparison, rollouts, analytics, dashboard, exports | ✅ | API tests incl. mixed-result metrics and schema-validated exports; browser tests |
| 9 | Custom gym upload, validation, registration | 🟡 | full flow tested through the API with the real sandbox; the wizard UI itself was not driven in a browser test |
| 10 | Hardening, security, docs | 🟡 | containment tests, RBAC matrix test, docs written; gaps listed under "Not done / partial" |

## Core milestone (after Phase 5): what the core consists of

| Gym | Tools | Tables | Seeded rows | Tool test cases | Oracle tasks (easy / medium / hard) |
|---|---|---|---|---|---|
| helpdesk | 20 | 13 | 3,988 | 125 | 10 (3 / 4 / 3) |
| messaging | 24 | 9 | 4,445 | 130 | 10 (3 / 4 / 3) |
| crm | 25 | 8 | 4,627 | 156 | 10 (3 / 4 / 3) |
| projects | 23 | 11 | 4,924 | 130 | 10 (3 / 4 / 3) |
| ecommerce | 23 | 13 | 4,680 | 154 | 10 (3 / 4 / 3) |
| **total** | **115** | | **22,664** | **695** | **50, all validated** |

Every oracle task passes the Section 10 checks (solvable by its oracle solution with reward 1.0, fails when
nothing is done, deterministic across two runs, collateral-damage check present). The spec's worked example
("high-priority ticket for John Doe … Billing", with John Dough as distractor) is a Helpdesk oracle task.

Core pieces: contracts + JSON Schemas (`packages/core`, `schemas/`), environment runtime with per-run database
copies, content-addressed snapshots and diffs, tool execution pipeline, evaluation engine, agent loop,
provider adapters, oracle validation, `gymctl`.

## Verification that was run, and its result

All on this machine (Windows 11, Python 3.12 via uv, Node 26, Docker 29.6), after the last code change unless
noted.

| Command | Result |
|---|---|
| `uv run python scripts/dev.py test` (unit, gyms, integration, security) | **3,992 passed, 1 skipped** (the skip needs `RLGYM_OLLAMA_THINKING_MODEL`) |
| `uv run python scripts/dev.py test-sandbox` (real containers) | **15 passed**: 11 containment tests, 4 upload-flow tests |
| `uv run gymctl validate packages/gyms/<gym> --strict` × 5 | `VALID` for helpdesk, messaging, crm, projects, ecommerce |
| `uv run gymctl validate examples/gym-package/todo_list --sandbox` | `VALID` (39 tool cases, 3 oracle tasks incl. a Python verifier, inside the container) |
| `uv run ruff check .` | All checks passed |
| `uv run python -m rlgym_platform.cli migrate` then `schema-check` on PostgreSQL 16 | at head; "No new upgrade operations detected" |
| `cd apps/web && npm run typecheck && npm run lint && npm test` | clean; 9 unit tests passed |
| `cd apps/web && npm run build` | succeeded (21 routes) |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | **11 passed** |
| `docker compose up -d --build` | all services up; API, sandbox runner healthy; UI `/login` 200 |
| `uv run python scripts/dev.py setup` / `seed` / `reset-gyms` / `dev` | each ran successfully (dev: API + worker + UI came up and executed a run) |

Checks done by script against running stacks (not part of the test-suite):

- **Docker stack, scripted run:** created through the API, executed by the Arq worker, followed over SSE:
  22 events in order, verifiers passed, 7-row diff. First start validated all 50 tasks on the worker.
- **Real model (API + worker on the host, PostgreSQL + Redis in Docker):** `ollama/qwen3:14b` registered through
  the API; connection test reported native tool calling; run of `helpdesk.easy_raise_priority` **succeeded**
  (reward 1.0, 1 tool call, 6,487 input / 209 output tokens, 24.7 s), streamed live. This is one run of one
  easy task — it shows the path works, not how good the model is.
- **External PostgreSQL:** connected the compose Postgres as a read-only database: schema and rows readable,
  `SELECT` works, `DELETE` / `UPDATE` / `CREATE` / multi-statement rejected, `pg_sleep(30)` stopped by the 5 s
  limit, password never returned.

What the browser tests cover: sign-in and redirects, role-dependent UI, gym documentation page, SQL console
(read and refused write), Tool Explorer (create instance, call tools, validation error, diff, reset), running a
task and reading trajectory / state / diff / evaluation / configuration, run history filters and comparison,
task duplicate → edit → preview → verifier dry-run → save and validate, a rollout with repeats and its
metrics, dashboard and analytics with the scripted-run toggle, model connection test failure.

## Not done / partial — read this before relying on it

1. **Hosted providers were never called.** No OpenAI / Anthropic / Gemini keys exist on this machine. Their
   adapters are tested against hand-written wire fixtures that follow the providers' documented formats
   (`tests/unit/providers`). Treat them as unverified against the real services until a connection test passes
   with a real key. Live provider tests exist only for Ollama: its native API and its OpenAI-compatible `/v1`
   endpoint (`tests/unit/providers/test_providers_ollama_live.py`, run when Ollama is reachable).
2. **LLM-judge verifier (optional, Part B): not wired.** The contract and the evaluation hook exist, but the
   platform configures no judge model. Such a verifier is reported as not evaluated, is labelled
   non-deterministic and never affects success. The UI no longer offers it for new verifiers.
3. **Gym registration wizard UI not browser-tested.** The isolated browser-test stack has no sandbox. The flow
   behind the wizard (upload → tool discovery → database check → validation → activation → run, plus hostile
   and malformed packages) is tested through the API with real containers (`tests/sandbox`).
4. **No real model was driven from the browser.** UI tests use the scripted provider; the real-model run above
   went through the API.
5. **Gyms backed by PostgreSQL are not supported** (decision D-41). Gym databases are SQLite with per-run copies;
   an external PostgreSQL database can be connected read-only for inspection only.
6. **A batch runs on the worker that picked it up** (D-27); it does not spread over several worker processes.
7. **Sessions are stateless**: signing out does not invalidate a token that was copied beforehand (it expires
   after 12 h; deactivating the user takes effect immediately). See docs/SECURITY.md.
8. **Thin direct tests for parts of the agent loop.** Pause / resume / stop / cancel, step and tool-call limits,
   ReAct recovery from malformed actions and HTTP-level retries are tested; termination by token limit and by
   wall-clock time, and retries of a failing model call inside the loop, have no dedicated tests.
9. **Ollama from inside Docker** needs Ollama to listen on a non-loopback address (`OLLAMA_HOST=0.0.0.0`);
   documented in the README, not changed on this machine. The real-model run used the host-side dev setup.
10. **Not verified by eye or test:** dark theme beyond the sign-in page, narrow (mobile) layouts, and a full
    accessibility audit. Form labels are associated with their inputs (the browser tests depend on it).
11. **`make` itself was not run** (not installed here); each target was run as
    `uv run python scripts/dev.py <target>`, which is all the Makefile does.
12. **No git commits were made.**

## How this was built (relevant for trust)

The four gyms other than Helpdesk, the provider adapters and the unit tests for core / sdk / toolexec /
envruntime were written by parallel agents working from the specification and the Helpdesk gym as a pattern.
Their output was accepted on evidence — the strict validator, the tool test cases, oracle validation and the
test-suite above — not by reading every line. One of them also edited engine code while writing tests
(identifier validation, parameter-name collisions in the query builder, crash containment and output-size edge
cases in the tool executor, cross-platform package hashing); those edits were read and kept.

## Known issues

- Uploaded gyms pay one container start per tool call (about 2–4 s here); built-in gyms run in-process.
- The first start validates 50 tasks one every two seconds (about two minutes) so that runs started meanwhile
  are not stuck behind them.
- Rate limits use fixed one-minute windows.
- `apps/web/AGENTS.md` is generated by `next dev`; it is not part of the application.

## Where to look

- Start and use: [README.md](README.md)
- Decisions and their reasons: [docs/DECISIONS.md](docs/DECISIONS.md)
- Security model and residual risks: [docs/SECURITY.md](docs/SECURITY.md)
- API map: [docs/API.md](docs/API.md) · gym package format: [docs/GYM_PACKAGE_SPEC.md](docs/GYM_PACKAGE_SPEC.md)
