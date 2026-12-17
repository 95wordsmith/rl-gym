# Progress

_Last updated: 2026-12-17. This file states what was actually built and verified, how, and what was not._

Legend: ✅ implemented and verified as described · 🟡 implemented, with the stated gap · ⛔ not built

## Phase status

| Phase | Scope (spec §22) | Status | How the acceptance criteria were checked |
|---|---|---|---|
| 1 | Foundation: monorepo, contracts, platform database, auth, config, compose | ✅ | `docker compose up --build` starts Postgres, Redis, migrations, API, worker, sandbox runner and web UI; auth/RBAC tests |
| 2 | Environment runtime; Helpdesk and E-commerce gyms | ✅ | env-contract tests over HTTP; `gymctl validate --strict` for both gyms |
| 3 | Evaluation engine, oracle validation | ✅ | `tests/unit/evaluation`, validation of all oracle tasks, worked example task present in Helpdesk |
| 4 | Model providers, agent engine, queue, SSE | 🟡 | scripted + **real Ollama run** through queue and SSE; hosted providers tested against wire fixtures only (no API keys here) |
| 5 | Messaging, CRM, Project Management gyms | ✅ | `gymctl validate --strict` for all three; `tests/gyms` |
| 6 | Task UI, templates, live monitoring, Tool Explorer | ✅ | browser tests (`apps/web/e2e`) against an isolated test API |
| 7 | Database management | ✅ | API tests; external PostgreSQL checked against a real server; browser test of the SQL console |
| 8 | History, comparison, rollouts, analytics, dashboard, exports | ✅ | API tests incl. mixed-result metrics and schema-validated exports; browser tests |
| 9 | Custom gym upload, validation, registration | 🟡 | full flow tested through the API with the real sandbox; the wizard UI itself was not driven in a browser test |
| 10 | Hardening, security, docs | 🟡 | containment tests, RBAC matrix test, docs written; gaps listed under "Not done / partial" |
| 11 | Later request: seven imported gyms, several seed databases per gym, reset, tool tests against any database, handbook | 🟡 | see "Imported gyms, seed databases, tool tests, handbook" below; one short live model run on an imported gym succeeded with 3 of its 89 tools exposed — no run with a gym's full tool list completed on this machine |
| 12 | Second later request: solving and verifying a task inside its form, default system messages, understandable tools, chat, task reviews, handbook in the UI | ✅ | see "The seven changes of 2026-12-17" below; the Docker installation runs this version since 2026-12-17 |

## What the platform consists of

| Gym | Origin | Tools | Tables | Seed databases | Rows (default seed) | Tool test cases | Oracle tasks (easy / medium / hard) |
|---|---|---:|---:|---:|---:|---:|---|
| helpdesk | written for the platform | 20 | 13 | 1 | 3,988 | 125 | 10 (3 / 4 / 3) |
| messaging | written for the platform | 24 | 9 | 1 | 4,445 | 130 | 10 (3 / 4 / 3) |
| crm | written for the platform | 25 | 8 | 1 | 4,627 | 156 | 10 (3 / 4 / 3) |
| projects | written for the platform | 23 | 11 | 1 | 4,924 | 130 | 10 (3 / 4 / 3) |
| ecommerce | written for the platform | 23 | 13 | 1 | 4,680 | 154 | 10 (3 / 4 / 3) |
| itsm | imported | 93 | 24 | 2 | 6,666 | 220 | 8 (3 / 3 / 2) |
| hr | imported | 89 | 26 | 3 | 1,388 | 209 | 8 (3 / 3 / 2) |
| freshdesk | imported | 84 | 63 | 2 | 18,096 | 220 | 8 (3 / 3 / 2) |
| jibble | imported | 65 | 21 | 3 | 3,723 | 209 | 8 (3 / 3 / 2) |
| doordash | imported | 80 | 57 | 1 | 64,229 | 219 | 8 (3 / 3 / 2) |
| paypal | imported | 115 | 53 | 1 | 518 | 374 | 8 (3 / 3 / 2) |
| workday | imported | 85 | 147 | 1 | 1,947 | 303 | 8 (3 / 3 / 2) |
| **total** | | **726** | **445** | **18** | **119,231** | **2,449** | **106** |

Every oracle task passes the Section 10 checks (solvable by its oracle solution with reward 1.0, fails when
nothing is done, deterministic across two runs, collateral-damage check present). The spec's worked example
("high-priority ticket for John Doe … Billing", with John Dough as distractor) is a Helpdesk oracle task.

Core pieces: contracts + JSON Schemas (`packages/core`, `schemas/`), environment runtime with per-run database
copies, content-addressed snapshots and diffs, tool execution pipeline, evaluation engine, agent loop,
provider adapters, oracle validation, `gymctl`.

## The seven changes of 2026-12-17

| Asked for | Built | Where |
|---|---|---|
| 1. Record the golden solution and try verifiers inside the task form, on a clone of the seed database that can be reset there | Section H of the form opens a working copy of exactly the task's starting state; the calls made there become the steps (reorder, edit, remove, replay; values that came from an earlier step are linked). Section I runs each verifier, or all, before and after the golden solution and says what that proves; verifiers can be drafted from the changes the solution made. Section J runs the whole validation on the unsaved task. | `task_mgmt/workbench.py`, `/api/tasks/workbench*`, `components/{workbench,task-trials,verifier-editor}.tsx` |
| 2. A fitting default system message per gym | `environment/system_message.md` in each of the twelve gyms (and in the example package); shown and editable on the gym's page, used by new tasks and chats. None names a tool (a test checks that). | `gym_mgmt/system_messages.py`, `/api/gyms/{id}/system-message` |
| 3. Understand a tool before using it; "Edit as JSON" starts with a correct object | A description of every parameter (type, allowed values, limits, default, required), of the result and of the ways a tool refuses; arguments filled in with a call that was tried on the open database and undone. In the Tool Explorer, the task form and the list of all tools. | `rlgym_envruntime/samples.py`, `…/tools/{tool}/samples`, `components/{tool-schema,tool-runner}.tsx` |
| 4. A chat module with sessions, and follow-up messages | Sessions with model, system message, gym, seed database, clock, acting user, tools and limits; any number of messages; every step, the database and its changes beside the conversation; stop, continue, reset of database / settings / conversation in any combination, duplicate, export, delete. | `chat_mgmt/`, `rlgym_agent/conversation.py`, `/api/chat/sessions*`, `app/(app)/chat/` |
| 5. Automatic review of a task, before or after a run, with a history | 18 automatic checks (among them: leave out one step of the solution at a time and see whether a verifier notices), optionally the opinion of a chosen model with scores and findings, optionally about one run; compared with the review before; the latest verdict in the task list. | `review_mgmt/`, `/api/tasks/{id}/reviews`, `/api/reviews/{id}`, `components/task-reviews.tsx` |
| 6. The documentation in the UI | **Handbook** in the menu: 16 chapters and a glossary, with a search, and a book symbol on every page that opens the fitting chapter. Same source as `docs/handbook`; what concerns installing and the command line is left out. | `scripts/gen_web_handbook.py`, `app/(app)/handbook/` |
| 7. Never use the OpenAI model for testing; only `ornith`, small context, one model at a time | No hosted model was called. Everything was tested on throwaway platforms with a stand-in for a model (`tests/stub_model.py`, a local endpoint with fixed rules); the one real check is described below. | |

Found and fixed while doing this (each has a test):

- `remove_child_incident` (ITSM) crashed instead of answering `NOT_FOUND` when the link did not exist. Found by
  trying ready-made arguments on all 726 tools. The ITSM package therefore has a new identity: its eight tasks are
  validated again at the next start, and *exact re-runs* of older ITSM runs are refused (a normal re-run works).
- The number shown at a step of a trajectory was the total difference since the start, not what the step had
  changed. Steps now carry both (D-72).

### What is limited

- **Chat is not evaluated and not part of any statistics** — on purpose (D-69). A long conversation is not
  shortened automatically; a meter shows how full the model's context is.
- **A review is as good as its model.** The automatic checks are facts; the opinion is an opinion. Small local
  models may return an unusable answer: the review then keeps its automatic checks and says what went wrong.
- **Ready-made arguments of uploaded (sandboxed) gyms are not tried beforehand** and are marked so: a call in a
  container cannot be undone. Everything else — the task form, verifiers, chat, reviews — works with them; the
  sandbox tests cover it with the example gym.
- **Suggested verifiers are a draft.** They describe what the golden solution changed, not what the request meant.

## Imported gyms, seed databases, tool tests, handbook

What was asked for after the original build, and what exists now:

| Asked for | Built | Where |
|---|---|---|
| Incorporate the seven gyms in `new-gyms/`, staying extensible | An importer (`gymctl import-mcp`) that turns MCP tool definitions + data-only seed SQL into a normal gym package: schema inferred from the data, each tool bound to a declarative table operation or a hand-written handler, every binding and every guess listed in `IMPORT_REPORT.md`, all human decisions in `import.json`. The seven gyms are its output plus their `import.json` / `tools/handlers.py`. 0 unresolved tools in each. | `packages/agent/rlgym_agent/importer/`, `packages/sdk/rlgym_sdk/declarative/`, `packages/gyms/{itsm,hr,freshdesk,jibble,doordash,paypal,workday}` |
| Several databases per gym; adding one = uploading a seed that matches the schema | One schema, any number of named seed databases per gym (`database.seeds[]`); upload of a `.sql` script or SQLite file with a fit check that explains every refusal; per-seed start time and acting user; default seed selectable; tasks can name a seed. | `packages/envruntime/rlgym_envruntime/{seeds,seedsql}.py`, `db_mgmt/seeds.py`, `/api/gyms/{id}/seeds*`, `cli add-seed / list-seeds / set-default-seed / remove-seed`, *Gyms → gym → Databases* |
| Reset any of these databases at any time | Reset one seed, every seed of a gym, or every gym (rebuild from the seed file); reset of a single working instance to its own starting state. | `POST /api/gyms/{id}/seeds/{seed}/reset`, `…/seeds/reset`, `cli reset-gyms [GYM…] [--database SEED]`, `gymctl reset-db`, **Reset** in the Databases tab and the Tool Explorer |
| A module that tests the tools executing against their databases | Data-driven test runner with look-ups, so the same cases run on every seed database, including uploaded ones; reports per case and per tool; skipped ≠ failed. | `packages/envruntime/rlgym_envruntime/testing.py`, `gym_mgmt/tooltests.py`, `/api/gyms/{id}/tool-tests*`, `cli test-tools`, `gymctl test-tools`, **Run tool tests** in the Databases tab |
| Documentation a non-professional can read, covering every feature and workflow | A handbook (17 chapters since 2026-12-17), a glossary and one generated reference page per gym. | `docs/handbook/` |

Found and fixed while doing this (each has a test):

- Changing a gym's default seed did not mark tasks on "the gym's default" as needing validation → they are now
  re-validated on the new data, and a task that cannot be solved there becomes `invalid` (D-47).
- **Reset** in the Tool Explorer moved a session started from another seed or a snapshot onto the gym default
  → a plain reset now returns an instance to its own starting state (D-48).
- Tool tests of a sandboxed (uploaded) gym crashed on a closed connection (D-51).
- Closing an environment while a tool call was still running on another thread could crash the whole process
  (seen as an access violation in a test worker) → operations on one environment now take turns (D-59).
- The server accepted 10-character passwords while the UI said 12 (D-60).
- The shared test database was published with a rename that could fail on Windows when several test workers
  built it at once.
- **The test-suite loaded an AI model by itself.** Its live Ollama tests ran whenever a server answered and
  picked the smallest installed model; the server loaded it at its maximum context (131,072 tokens, 18.5 GB)
  and the machine nearly ran out of memory. They are opt-in now and always request a small context (D-61).
  `dev.py test` also no longer starts one worker per CPU core (24 here, over 4 GB): at most 8 (D-63).
- A first-administrator password shorter than the new minimum stopped the platform from starting → it starts,
  and the log says what to do (D-62).
- The "Database to test" list of the Tool tests tab was not refreshed after a seed database was added, deleted
  or made the default (it caught up only after ten seconds) → refreshed with the change.
- A browser test looked for the field labelled "Name" and found two once the task form gained the option
  "A named seed database" → the test now asks for the text box.
- **Updating an existing installation left its older tasks as drafts for good.** Found when the running Docker
  stack was rebuilt on the new code: the task format had gained fields, so the stored definitions of the 50
  tasks of the five original gyms were replaced and set to *draft* — but they kept the finished report of the
  old definition, and start-up only queued drafts that had no finished report. A replaced task now loses its
  old report, and start-up validates every draft that has a reference solution (D-64,
  `tests/integration/test_startup.py`; two of its tests fail without the fix).
- **Validating many tasks at once was far slower than one after another.** Seen on the same occasion: the
  worker held 12 validations at a time and none finished for the first eight minutes. A validation is
  processor work inside one Python process — eight at once took 358 s for the DoorDash gym, against about 100 s
  one after another. Bulk validation is now a single job that goes through its tasks in turn, and it occupies
  one worker slot instead of all of them, so a run started meanwhile does not wait behind it (D-65).

## Verification that was run, and its result

All on this machine (Windows 11, Python 3.12 via uv, Node 26, Docker 29.6).

**After the seven changes (2026-12-17):**

| Command | Result |
|---|---|
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,211 passed, 6 skipped (the tests with a live model, which are opt-in), 6 minutes |
| `uv run ruff check .` | All checks passed |
| `uv run python scripts/gen_gym_docs.py --check`, `scripts/gen_web_handbook.py --check` | up to date; no link of the handbook leads nowhere |
| `cd apps/web && npm run typecheck && npm run lint && npm test` | no findings; 61 passed |
| `cd apps/web && npm run build` | succeeds |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 18 passed (12 before). New: solving and verifying a task in its form, a verifier that proves nothing, chat, reviews, handbook, system messages |
| `RLGYM_TEST_SANDBOX=1 uv run pytest tests/sandbox` | 15 passed with an image built from this code; the upload test now also uses the task form, a chat and a review with an uploaded gym |
| The automatic review checks on all 106 ready-made tasks (script) | every check passes on every task: no false alarms |
| One short check with a real local model | `ornith:9b-q8_0` with a context of 8,192 tokens and three tools, on a throwaway platform: a chat with a follow-up (87 s including loading the model, then 23 s) and one review (172 s). The model was unloaded afterwards |

**The update was rehearsed on a throwaway Docker stack** (PostgreSQL, Redis, API and worker in containers of their own, removed afterwards). It was installed with the images of 2026-12-15 (106 tasks validated, two runs) and then migrated and started with the new backend image: migration `0002` ran, only the eight ITSM tasks were validated again (5 seconds), the old runs open, an exact re-run works for Helpdesk and is refused with an explanation for ITSM, and a chat (live events, follow-up, stop), reviews and the task form worked through the real job queue, without a warning in the logs. The new web image was built separately and serves the new pages. **The installed stack was then updated the same day**, with its owner's approval: all 106 tasks, 16 runs, the models and the account are as before, the eight ITSM tasks were validated again, the sandbox runs code with the new images, and the logs show no warning. The new pages were only opened without signing in there; signed in, they were tested on throwaway platforms. Way back: the earlier images are kept as `rlgym-*:before-20261217`, and the database as it was before in `data/backups/platform-before-update-2026-12-17.dump` (not in git). The old version does not start on the migrated database, so going back needs both.

**Before that, for the imported gyms, seed databases and tool tests (2026-12-15):**

| Command | Result |
|---|---|
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` — the tests that `dev.py test` runs, here with 4 worker processes | **6,109 passed, 6 skipped** in 4 min 11 s (the six skips are the opt-in live-model tests, see D-61) |
| `RLGYM_TEST_SANDBOX=1 uv run pytest tests/sandbox` — real containers, on `rlgym-sandbox:latest` as rebuilt from the current code for the stack | **15 passed** in 2 min 33 s (final code, after the two start-up fixes; no container left behind). An earlier run the same day, before those fixes: 15 passed in 1 min 44 s |
| `uv run ruff check .` | All checks passed |
| `uv run python scripts/gen_gym_docs.py --check` | 13 gym reference pages are up to date |
| `uv run pytest tests/gyms/test_gym_docs.py` — every relative link and anchor of the handbook, generated pages current | 14 passed |
| `uv run python -m rlgym_platform.cli export-schemas schemas` | 23 schema files written |
| `cd apps/web && npm run typecheck && npm run lint && npm test` | clean; 9 unit tests passed |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | **12 passed** in 1.0 min (final code, alone, after the two start-up fixes and the Models-page label). Earlier runs the same day: 12 passed in 1.9 min before those changes; before that 9 of 11 passed — one selector made ambiguous by the new task-form option, and a second test that failed only as a consequence (fixed in the test); then 11 of 12 — the SQL-console test lost typed text while a Docker build was running (see known issue 12; the test now enters its text in one step) |
| `cd apps/web && npm run build` | succeeded (22 routes) |
| `docker build -f docker/backend.Dockerfile -t rlgym-backend:current-check .` (a separate tag; the running stack and its images were not touched), then commands inside that image | built; inside it, without network: 12 gym folders, `migrate` at head, `seed` registered all gyms with no load errors and 106 tasks awaiting validation, `list-seeds` showed every seed database built; `gymctl test-tools` passed for HR (2 tools, 5 cases) and for Jibble on each of its three seed databases (65 tools, 209 cases each). The image was removed afterwards |
| One live episode with a local model on an imported gym | succeeded — details under "Not done / partial" |

`tests/gyms` is where the gyms themselves are checked, for all twelve: the strict package checks, every tool
test case on every seed database, and oracle validation of every ready-made task.

**Run for the original build (2026-12-11) and not repeated after the later work.** The platform's own
database layout (`models.py`, migrations) did not change since, so the migration results still apply; the
others are stated for completeness and should be treated as "was true then":

| Command | Result then |
|---|---|
| `uv run gymctl validate examples/gym-package/todo_list --sandbox` | `VALID` (39 tool cases, 3 oracle tasks incl. a Python verifier, inside the container) |
| `uv run python -m rlgym_platform.cli migrate` then `schema-check` on PostgreSQL 16 | at head; "No new upgrade operations detected" |
| `docker compose up -d --build` | all services up; API, sandbox runner healthy; UI `/login` 200 |
| `uv run python scripts/dev.py setup` / `seed` / `reset-gyms` / `dev` | each ran successfully (dev: API + worker + UI came up and executed a run) |

Checks done by script against running stacks for the original build (not part of the test-suite, not repeated):

- **Docker stack, scripted run:** created through the API, executed by the Arq worker, followed over SSE:
  22 events in order, verifiers passed, 7-row diff. First start validated all 50 tasks of the five gyms that
  existed then on the worker.
- **Real model (API + worker on the host, PostgreSQL + Redis in Docker):** `ollama/qwen3:14b` registered through
  the API; connection test reported native tool calling; run of `helpdesk.easy_raise_priority` **succeeded**
  (reward 1.0, 1 tool call, 6,487 input / 209 output tokens, 24.7 s), streamed live. This is one run of one
  easy task — it shows the path works, not how good the model is.
- **External PostgreSQL:** connected the compose Postgres as a read-only database: schema and rows readable,
  `SELECT` works, `DELETE` / `UPDATE` / `CREATE` / multi-statement rejected, `pg_sleep(30)` stopped by the 5 s
  limit, password never returned.

What the browser tests cover: sign-in and redirects, role-dependent UI, gym documentation page, SQL console
(read and refused write), Tool Explorer (create instance, call tools, validation error, diff, reset), seed
databases (refused file, upload, reset, tool tests on the new database, delete), running a
task and reading trajectory / state / diff / evaluation / configuration, run history filters and comparison,
task duplicate → edit → preview → verifier dry-run → save and validate, a rollout with repeats and its
metrics, dashboard and analytics with the scripted-run toggle, model connection test failure.

## Not done / partial — read this before relying on it

About the imported gyms, seed databases and tool tests:

- **The imported gyms are reconstructions.** Their tools do what the tool *descriptions* in `new-gyms/` say,
  on the exported data. The original services' code was not available; where a description is silent (exact
  error wording, ordering of unsorted lists, rare corners) the behaviour was chosen and recorded in each gym's
  `IMPORT_REPORT.md`. They are practice versions of those applications, not copies of them.
- **Tool tests show self-consistency, not fidelity.** Most cases of the imported gyms were generated from the
  bindings ("a valid call succeeds", "an unknown id is refused", …) and then reviewed; they prove that the tools
  behave as bound on every seed database, not that the binding matches the original product.
- **Live model on an imported gym: one short run, kept deliberately small.** `ornith:9b-q8_0` (local Ollama,
  native tool calling, context window 8192, thinking off) ran a copy of the HR task *Raise the priority of an
  HR case* limited to 3 of the gym's 89 tools, on a throwaway local instance. Connection test: "native tool
  calling works" (29 s including loading the model). Run: **succeeded** — reward 1.0, 2 tool calls
  (`find_hr_case_by_number`, `update_hr_case`), all three verifiers passed, no collateral damage, 6,898 input /
  222 output tokens, 18 s. This shows the path works end to end on an imported gym. It says nothing about how
  models do with a gym's full tool list: three earlier attempts with `qwen3:14b` and all 65–93 tools exposed
  ended `timed_out` at the 300 s limit on this machine and were not repeated.
- **The running Docker stack was rebuilt and restarted on the new code (2026-12-15), at the user's request.**
  Before: a backup of the platform database, `data/backups/platform-before-rebuild-2026-12-15.sql` (restoring
  it into a scratch database gave the exact earlier counts; the scratch database was dropped). The four images
  were rebuilt one at a time and the stack restarted; the backend image was rebuilt once more with the two
  start-up fixes listed above. After: API and readiness checks answer, 12 gyms are registered, `list-seeds`
  shows their seed databases, **all 106 tasks are validated** by the live worker (the 56 new ones in 22
  minutes under the old twelve-at-once scheme, the 50 older ones in 28 seconds after the fix), no errors in
  the API or worker log. Unchanged: 8 runs, 8 snapshots, 9 tool sessions, 1 user, 3 models. **Not done:** the
  live application was not opened signed-in (no account was available to the assistant), and no run was
  started on it. **No way back by image:** Docker deleted the previous images when the new ones were built, so
  going back means the last commit's code plus the backup. The two Ollama models registered there have no
  context window set (the Models page marks them).
- **Browser tests cover the seed databases with one scenario.** A Playwright test, on the Helpdesk gym: a seed
  file that does not fit is refused with the reason; one that fits is uploaded, reset, used for tool tests (a
  ticket tool passes on it, a knowledge-base tool fails because that data has no knowledge base) and deleted.
  "Make default", "Reset all", the start time / acting user fields and the stored-report list are covered by
  API tests only. The imported gyms are not opened in a browser test: the test platform holds the Helpdesk gym
  only.
- **Seed upload accepts SQLite and SQL files only.** CSV / spreadsheet import was not built.
- **A PostgreSQL-backed gym database is still not supported** (D-41); the seed mechanism is SQLite.

About the original build:

1. **Hosted providers were never called.** No OpenAI / Anthropic / Gemini keys exist on this machine. Their
   adapters are tested against hand-written wire fixtures that follow the providers' documented formats
   (`tests/unit/providers`). Treat them as unverified against the real services until a connection test passes
   with a real key. Live provider tests exist only for Ollama: its native API and its OpenAI-compatible `/v1`
   endpoint (`tests/unit/providers/test_providers_ollama_live.py`). They are **opt-in** since 2026-12-15
   (`RLGYM_OLLAMA_MODEL=<model>`): run by default they loaded the smallest installed model at the server's
   default context, which on this machine was 131,072 tokens and 18.5 GB of memory. They last passed (6 of 6:
   five with the automatically chosen `llama3.2`, the reasoning test with `qwen3:14b`) before that change and
   were not run again afterwards.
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
10. **Only partly looked at:** the dark theme and narrow (phone) layouts were checked by eye for the task form, the
    chat, the reviews and the handbook, not for every page. There was no full accessibility audit. Form labels are
    associated with their inputs (the browser tests depend on it).
11. **`make` itself was not run** (not installed here); each target was run as
    `uv run python scripts/dev.py <target>`, which is all the Makefile does.
12. **The code editor can lose text typed while the browser is stalled.** Seen once, in a browser test that
    typed a query key by key while a Docker build was loading the machine: part of the query was missing
    afterwards. The editor (SQL console, JSON fields) is a controlled component, and a re-render that arrives late
    can put back the text of a moment ago. Not seen in normal use, and not fixed; the browser test now enters its
    text in one step.
13. **The assistant commits nothing on its own.** The first two commits of this repository were made by its owner;
    the changes of 2026-12-17 are in the working tree.

## How this was built (relevant for trust)

The four hand-written gyms other than Helpdesk, the provider adapters and the unit tests for core / sdk / toolexec /
envruntime were written by parallel agents working from the specification and the Helpdesk gym as a pattern.
Their output was accepted on evidence — the strict validator, the tool test cases, oracle validation and the
test-suite above — not by reading every line. One of them also edited engine code while writing tests
(identifier validation, parameter-name collisions in the query builder, crash containment and output-size edge
cases in the tool executor, cross-platform package hashing); those edits were read and kept.

The seven imported gyms are the output of the importer run on `new-gyms/`. Everything that was decided by
hand is in each gym's `import.json` and `tools/handlers.py`, and each `IMPORT_REPORT.md` lists every tool with
how it was bound. They were accepted on the same kind of evidence — tool tests on every seed database, the
strict validator, oracle validation of their 56 tasks — and not on a comparison with the original services,
which was not possible.

## Known issues

- Uploaded gyms pay one container start per tool call (about 2–4 s here); built-in gyms run in-process.
- The first start validates 106 tasks one after another in a single background job; tasks show
  *Validating…* until their turn. If the worker alone is restarted meanwhile, the remaining tasks keep that
  label until the platform is started again (start-up queues every task still waiting).
- Local models are slow on the large gyms: the description of every allowed tool is sent on every step
  (65–115 tools for the imported gyms). Restrict a task's **Allowed tools**; see the handbook, chapter 17.
- Rate limits use fixed one-minute windows.
- `apps/web/AGENTS.md` is generated by `next dev`; it is not part of the application.

## Where to look

- Start and use: [README.md](README.md) · the plain-language handbook: [docs/handbook/](docs/handbook/README.md)
- Decisions and their reasons: [docs/DECISIONS.md](docs/DECISIONS.md)
- Security model and residual risks: [docs/SECURITY.md](docs/SECURITY.md)
- API map: [docs/API.md](docs/API.md) · gym package format: [docs/GYM_PACKAGE_SPEC.md](docs/GYM_PACKAGE_SPEC.md)
