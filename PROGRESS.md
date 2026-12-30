# Progress

_Last updated: 2026-12-26. This file states what was actually built and verified, how, and what was not._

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
| 13 | Third later request: SFT authoring module (training conversations written by people, thinking mode, review workflow and the two roles; safety tagging, review, datasets). Six phases, see [docs/SFT_PLAN.md](docs/SFT_PLAN.md) | 🟡 | **All six phases are built** (data model and authoring; thinking mode and export; safety tagging, adversarial seed databases and all nine checks; review and the two roles; datasets, splits and coverage; model-assisted drafting), see "SFT authoring module" below. The last step of the plan is done as far as it can be without the owner's answer: handbook chapter, end-to-end browser test, rehearsal of the update on a throwaway PostgreSQL stack. The installed stack was updated on 2026-12-23 after approval |
| 14 | Fourth later request: the context of a gym (who the agent acts as, what that lets the tools reach), configurable per database, task, chat, trajectory, tool session and test run | ✅ | see "The context of a gym" below; the installed stack has it since 2026-12-24 |
| 15 | Fifth later request: the seven gyms of `gyms-latest/` (Calendly, HiBob, Microsoft Teams, Amazon, Walmart, Confluence, Slack) integrated as built-in gyms | 🟡 | see "The seven newer gyms" below: 1,136 tools, all tool tests and all 56 tasks pass, checked through the API and the browser on a throwaway instance; the installed Docker stack has them since 2026-12-26 |

## The seven newer gyms (2026-12-26)

Asked for: the gyms added to `gyms-latest/` are to be integrated into the application so they can be used.
Each folder holds a list of tool definitions and one exported database, as the first seven imported gyms did.

### What was built

Seven built-in gym packages in `packages/gyms/`, made with `gymctl import-mcp` like the earlier imported
gyms (decisions in `import.json`, code in `tools/handlers.py`, everything else generated), each with a
hand-written default system message and eight tasks (3 easy, 3 medium, 2 hard) with reference solutions.

| Gym | Tools | Bound by the importer alone | Tables | Rows | Tool tests | Tasks | Default acting user |
|---|---:|---:|---:|---:|---:|---:|---|
| calendly | 55 | 8 | 28 | 8,148 | 323 | 8 | the owner of one organisation (roles owner / admin / user) |
| hibob | 129 | 34 | 54 | 799 | 580 | 8 | the admin service account (roles full admin / HR manager / manager / read only) |
| teams | 145 | 49 | 36 | 26,913 | 610 | 8 | the global administrator of one of ten organisations |
| amazon | 163 | 50 | 82 | 5,208 | 529 | 8 | one seller of 25 |
| walmart | 175 | 36 | 130 | 692 | 576 | 8 | one seller of 4 |
| confluence | 212 | 55 | 64 | 42,367 | 791 | 8 | a site administrator who sees 41 of 50 spaces |
| slack | 257 | 11 | 75 | 2,670 | 833 | 8 | the primary owner of one organisation with 3 workspaces |
| **total** | **1,136** | **243** | **469** | **86,797** | **4,242** | **56** | |

- **All 1,136 tools are code** (`handler`), none is left on the importer's guess and none is unresolved. The
  importer's own bindings were not kept, because in these applications a tool also checks who asks, whose
  record it is and what state it is in (D-101).
- **Limits of the acting user are enforced in that code** — one organisation, one seller, the spaces a user
  may see, roles from the data — and described per gym in handbook chapter 4 (D-102).
- **Outside the gym folders:** `tests/gyms/_params.py` (the list of imported gyms), the generated reference
  pages `docs/handbook/gyms/{amazon,calendly,confluence,hibob,slack,teams,walmart}.md` and their index, the
  counts and tables in handbook chapters 1, 2, 3, 4, 5, 8, 12 and 13, `README.md`, D-101 – D-105, the handbook
  inside the app (`handbook.json`) and one opt-in browser test (`apps/web/e2e/newer-gyms.spec.ts`). No
  platform code needed a change: the registry picks the folders up.
- Also corrected in passing: chapter 3 said a gym's page has seven tabs; it has eight since the Context tab.

### How it was checked

| Check | Result |
|---|---|
| `gymctl validate <gym> --strict`, each of the seven | `VALID`, no warnings |
| `gymctl test-tools <gym>`, each of the seven | 323 / 580 / 610 / 529 / 576 / 791 / 833 passed, 0 failed, 0 skipped; every tool has a passing success case |
| Secret scan (by script, per gym): values of the hidden columns and, for Confluence and Slack, every e-mail address and phone number of the data, searched in every file of the package outside the seed and the source | none found |
| Scan of every `handlers.py` for the system clock, random numbers, random ids, environment variables, files and network | none found |
| Backend suite (`tests/unit tests/gyms tests/integration tests/security`) | 10,805 passed, 6 skipped (the live-model tests, which never run by themselves) |
| `ruff check .` | clean (after four small fixes in the new handler files) |
| Web: `tsc`, `eslint`, `vitest` (104), `npm run build` | clean; 104 unit tests pass; the build succeeds |
| Doc generators `--check` (gym pages, handbook in the app) | up to date |
| Throwaway instance with the seven gyms (`scripts/e2e_server.py`, removed afterwards), through the API | all seven registered and active with the right number of tools; default system message served; Context tab data with roles; no secret column in the users list; one tool call per gym through an environment instance answered; **all 56 tasks validated by the instance itself**; Calendly's 323 tool tests run through the API: all passed |
| The same instance in the browser (`newer-gyms.spec.ts`, opt-in) | the gym list shows the seven; each gym's page opens with its tools and the roles on the Context tab — 1 passed |
| Standard browser suite | 26 passed, 2 skipped (the two opt-in tests that need extra gyms) |

### Honest gaps and things to know

- **On the installed stack nothing was used through the web pages.** It was updated on 2026-12-26 (below);
  nobody signed in there, and no run, chat or tool session was started in the new gyms.
- **No model has worked in these gyms.** No run, chat or review was started in them (hosted models are never
  used for tests; a local model with 55 – 257 tool definitions would not fit the small context that is
  allowed). The agent loop itself is unchanged and covered by the existing tests.
- **Behaviour is reconstructed, more so than in the first seven.** Only the tool descriptions and the data
  were available. Choices made where the descriptions are silent are listed per gym in `README.md` and
  `IMPORT_REPORT.md`. The work was done by one builder per gym; I verified each result by the checks above,
  not by reading all 2 MB of handler code.
- **Three rows are not from the exported data** (D-103): one document folder in HiBob, two external sign-in
  records without tokens in Slack. Empty tables and columns were added where a tool must record something
  (Calendly 1 table, HiBob 8, Teams 5, Amazon 14, Walmart 3, Confluence 2, Slack 4, plus columns in Teams,
  Walmart, Confluence and Slack).
- **Designed, not exported:** HiBob's three reports are computed from the employee records and its job ads
  are derived from the open positions; Slack channel membership is derived from who created, wrote, pinned
  or reacted in a channel, because the export stores none; Amazon's return reasons and prep categories are
  fixed lists in the code. All are documented in the gyms' `README.md`.
- **A bank routing number is returned** by the tools whose description lists it (HiBob bank accounts, Amazon's
  seller wallet), although the column is hidden everywhere else; account numbers are only shown masked.
- **Published parameter rules were corrected** where the data breaks them (Amazon 58 places, HiBob 2,
  Walmart 2); Confluence's list defines two tools twice (one definition each kept); a few Slack tool names
  are spelled in snake case by the importer.
- **Thin data:** Walmart (692 rows) and HiBob (799) are small; some tools return honest empty results
  (Amazon fulfilment features, Confluence space labels, the Teams telephone log). Two Walmart tools succeed
  only for other sellers than the default one; their tests act as those sellers.
- **Not tested:** refusals that need hours to pass (Walmart's void window), the meeting passcode that is
  still visible in a raw table view of Calendly's `scheduled_events.location` (tool results strip it), a
  second seed database for any of the seven (the tool tests name a few users and sellers of this data).
- **SFT safety lists:** the seven gyms have no hand-made list of destructive tools, so the conservative rule
  applies there: every tool that changes data counts as destructive.
- The scratch scripts that generated each `import.json` and `handlers.py` were in a temporary folder and are
  not kept; the files in the packages are the source of truth.

### More tools than a provider accepts (2026-12-26, after the first report)

Reported by the owner: a run of their OpenAI model on the Slack gym ended with the provider's HTTP 400,
"Invalid 'tools': array too long. Expected an array with maximum length 128, but got an array with length 257".
Six of the newer gyms offer more than 128 tools (HiBob 129, Teams 145, Amazon 163, Walmart 175, Confluence
212, Slack 257), so this hit every task and chat of those gyms on an OpenAI model with all tools offered.

- **First attempt, withdrawn the same evening:** a model on tool calling *auto* was switched to the ReAct text
  protocol, and one fixed to *native* was refused. On the installed stack the owner's OpenAI model then got
  the 257 tools in its instructions and answered, in prose, that "tool execution isn't available in this
  chat" — it did not follow the text format. Nothing had been sent to OpenAI before the update (hosted models
  are never used for tests), so this was found by the owner, not by a test.
- **Built (D-106):** adapters state the limit (`native_tool_limit`, OpenAI 128). Once a run, a chat answer or
  an SFT draft knows its tools, `fit_to_tools` wraps a native adapter that is over its limit in
  `CatalogueAdapter` (`packages/providers/rlgym_providers/catalogue.py`): the tools are listed in the system
  message and the provider gets one native function, `call_tool(name, arguments)`. The platform sees and
  records ordinary calls of the named tools; the reason is recorded with the run and shown in the chat. The
  tool picker (task form, chat and SFT settings) got a search box, "Add the shown / Remove the shown", and a
  note when more than 128 tools are offered. Handbook chapters 6, 7, 8 and 17.
- **Checked:** unit tests of the limit per provider, of the wrapping and unwrapping (including a tool named
  next to its arguments, arguments sent as text, a missing name) and of the history sent back; a chat and a
  run through the API with the stand-in model given a limit of five (one function offered, the tool executed,
  the database changed, an ordinary tool call recorded); the picker in the browser on the Slack gym. One
  real-model check with the local `ornith:9b-q8_0` (context 4,096, six tools, two model calls, about a minute,
  unloaded afterwards): it called `set_ticket_priority` through the function and answered after the result.
  Backend suite 10,811 passed, 6 skipped; browser suite 27 passed, 2 skipped (run with the Slack gym, so the picker test is included); lint, type-check, web unit tests and the build clean.
- **Not checked by me:** nothing was sent to OpenAI by me; that the owner's model works through the function on
  the 257 Slack tools was confirmed by the owner (2026-12-27), not by a test of mine. All tool descriptions still go into the instructions (about
  50,000 tokens per model call for Slack); choosing the tools a task needs remains the better remedy, and the
  ready-made tasks of these gyms still offer all tools.
- Servers that speak OpenAI's protocol (provider "OpenAI-compatible") have limits of their own that the
  platform does not know; there the provider's error is still what one sees.
- **Installed stack:** the first attempt was put on it on 2026-12-26 after the owner's approval ("yes please do
  that"): backup `backups/platform-before-toollimit-20261226b.sql` / `.dump` (restore-checked, 30 tables
  identical), images tagged `before-20261226b`, all 162 tasks validated as before. The replacement followed the same evening after a new approval
  ("Yes, update it"): backup `backups/platform-before-calltool-20261226c.sql` / `.dump` (restore-checked, 30
  tables identical, copy dropped), images tagged `before-20261226c`, rebuilt, `docker compose up -d`. Checked:
  API and worker contain `CatalogueAdapter`; migration `0007_sft_drafts (head)`; no table changed; all 162
  tasks validated with the same hashes; API health and the sign-in page answer; no errors in the logs. A check
  of mine inside the worker container (a file search over the whole file system) hung and was stopped by its
  process id; the worker was not affected. No model call was made on the stack. On 2026-12-27 the owner
  reported that their OpenAI model now works on the Slack gym with all 257 tools.

### Proof of golden solutions, administrator self-review, a model's opinion in SFT review (2026-12-29)

Asked by the owner: a task's JSON shows the golden solution's calls and arguments but not what the tools
returned, so it proves nothing by itself; an administrator should be able to write, review and export their own
SFT work; and the SFT review should let a model review a trajectory.

- **Golden solutions (D-107).** Validation always replayed the golden solution, but kept only the verdict. It
  now keeps the replay: each call with the arguments sent, the output the tool returned (with its SHA-256; cut
  and marked above 20,000 characters), the final state hash, the reward and the verifiers' verdicts
  (`ValidationReport.golden_run`). Shown on the task's Validation report tab; **Export with proof** downloads
  `{task, proof}`. The plain export and the task definitions are unchanged. Tasks validated earlier are replayed
  once more in the background after an update (`stale_task_ids`), keeping their verdict meanwhile.
- **Administrator self-review (D-108).** An administrator may take and decide their own trajectory in any
  project; it is marked `self_reviewed`. Reviewers and researchers are as before.
- **A model's opinion (D-109).** New table `sft_model_reviews` (migration `0008_sft_model_reviews`), worker job,
  three routes, and a section "Opinion of a model" on the Review tab. Advisory only: it never changes a
  trajectory's state and is in no export.
- **Checked:** API tests of all three (the administrator's whole way from writing to the downloaded dataset,
  with a model's opinion from the stand-in model: readable, in prose, and a provider error); permissions of the
  new routes; the migration forward and back and `alembic check`; the task page and the review panel in the
  browser. Backend suite on the final code of the day 10,816 passed, 6 skipped; browser suite 28 passed, 3 skipped (the opt-in tests that need extra gyms); lint, type-check, 104 web unit tests and the build
  clean.
- **Not checked:** no real model was asked for an opinion (the stand-in only); how good a model's opinions are
  is not measured. The opinion section was seen in the browser, but asking and reading an opinion there was
  tested through the API only. Outputs over 20,000 characters are kept cut, with the hash of the whole.
- **Installed stack:** updated on 2026-12-29, see "The installed stack (updated 2026-12-29)" below.

### Client projects with batches of tasks (2026-12-29)

Asked by the owner: "create a project and that project for a particular client and that project can have
multiple batches … a batch just contains a set of tasks. Batches can either be an SFT batch or an evals batch."

- **Built (D-110):** tables `client_projects`, `client_batches`, `client_batch_items` (migration
  `0009_client_projects`); `project_mgmt/service.py`; eleven routes under `/api/projects`; the menu entry
  **Projects** with a list, a project page (client, description, batches) and a batch page (the tasks it holds,
  a picker to add them, taking them out); handbook chapter 19, glossary, API reference.
- **Rules:** a batch is `evals` (tasks) or `sft` (SFT trajectories) and keeps its kind; items are references,
  so a task can be in several batches and a deleted one leaves a row that says so; viewers read, researchers and
  administrators change, annotators have no access; deleting a project or batch never deletes a task.
- **Checked:** one API test of the whole life of a project (roles, both kinds, wrong kind refused, duplicates,
  counts, search, a deleted trajectory, removal, deletion); permissions of every route; the migration forward
  and back; one browser test from creating a project to deleting it, with a viewer's read-only view.
- **Deliberately not built, because not asked:** a status or due date per batch, running a batch against a
  model from its page, exporting a batch as one file, reordering tasks. An SFT batch's picker was opened in the
  browser but adding a trajectory there was tested through the API only.

### Downloading a gym for somebody outside (2026-12-29)

Asked by the owner: "A user should be able to download the database present, the database's schema, the tool
etc. This would be necessary when providing all the hard details to someone external."

- **Built (D-111):** `gym_mgmt/handover.py`, `GET /api/gyms/{id}/handover`, and a **Download** dialog on every
  gym's page: one ZIP with the starting database (SQLite), `schema.sql` and `schema.json`, `tools.json` and a
  readable tool list, the gym's description and system message, a README and a manifest with a SHA-256 per
  file. Parts can be left out; a gym with several databases offers a choice.
- **Private columns** (the ones gyms declare hidden from tool output) are blanked in the copy by default; an
  administrator can ask for the exact file. Researchers and administrators download; viewers do not; every
  download is audited.
- **Checked:** an API test that opens the ZIP, checks every fingerprint, opens the database and compares its
  row counts with the browser's, rebuilds the tables from `schema.sql`, compares the tools with the platform's,
  and checks roles and the audit log; a test of the blanking (UNIQUE and NOT NULL kept, a trigger neither fired
  nor lost, the old values gone from the file's bytes, the source untouched); the blanking run once on a copy of
  the default database of all 19 built-in gyms (14 declare private columns: every declared column blanked,
  integrity check ok); a browser test that downloads the file.
- **Limits:** only columns a gym declares private are blanked - a gym that declares none (the five written for
  the platform, and uploaded gyms without a declaration) is handed out as it is. The package is built in memory
  (the largest built-in database is about 20 MB). Registered databases and snapshots outside a gym have no
  download. Tasks are not part of the package.

### The installed stack (updated 2026-12-29)

Approved by the owner ("Yes, update it", after the tests had passed). It brings the four pieces of this day onto
the running stack: proof of golden solutions, administrator self-review and a model's opinion in SFT, client
projects, and the gym download.

1. **Before:** full backend suite 10,816 passed, 6 skipped; browser suite 28 passed, 3 skipped (one older SFT
   test had to say which of two links named "Projects" it means; the product was right). Nothing was running on
   the stack: 22 runs, all finished.
2. **Backup** in `backups/` (ignored by git): `platform-before-projects-20261229.sql` (3.8 MB) and `.dump`
   (0.6 MB). The dump was restored into a second database, the row counts of all 30 tables compared
   (identical), and the copy dropped. Also kept: `row-counts-before-20261229.txt`,
   `task-validation-before-20261229.txt`.
3. **A way back:** the four images were tagged `before-20261229` before anything was built.
4. Images rebuilt from the working tree, stack started with `docker compose up -d`. The migration container
   reported `0009_client_projects (head)` (from `0007_sft_drafts`: two migrations, four new empty tables).
5. **Checks:** all 162 tasks still `validated`, with the same definitions as before, and after the one-time
   replay by the live worker (about three minutes) **all 162 carry `golden_run`**; of the tables only the four
   new ones differ (`row-counts-after-20261229.txt`); API health 200; the new routes (`/api/projects`,
   `/api/gyms/{id}/handover`, `/api/sft/review/models`) answer 401 without a session; the web application
   serves the sign-in page, the Projects page and the handbook chapter; no container restarted; no error in
   the logs of API, worker, web and sandbox runner.

Not done there: nobody signed in (the administrator's password is the owner's), no model was called, and no
project, opinion or download was made on the live data.

To go back: stop the stack, tag the `before-20261229` images as `latest` again and start it. The older code
ignores the four new tables and the extra field in the validation reports; to remove them as well, restore the
backup above (which loses anything done since).

### The installed stack (updated 2026-12-26)

Approved by the owner ("Update it"). No database migration was involved. The stack was stopped when the work
began (all containers had exited two days earlier), so only the database container was started for the backup.

1. Nothing was running: 21 runs, all finished (9 succeeded, 5 failed, 7 with an error).
2. **Backup** in `backups/` (ignored by git): `platform-before-newgyms-20261226.sql` (2.9 MB) and
   `platform-before-newgyms-20261226.dump` (0.5 MB). The dump was restored into a second database, the row
   counts of all 30 tables compared (identical), and the copy dropped. Also kept:
   `row-counts-before-20261226.txt` and `task-validation-before-20261226.txt` (status and hashes of the 106 tasks).
3. **A way back**: the four images were tagged `before-20261226` before anything was built.
4. The images were rebuilt from the working tree and the whole stack was started with `docker compose up -d`.
   The migration container reported `0007_sft_drafts (head)`, as before.
5. **Checks**: 19 gyms registered, the seven new ones active with 55 / 129 / 145 / 163 / 175 / 212 / 257 tools;
   **all 162 tasks validated by the live worker**, the 56 new ones within a minute; the 106 older tasks have
   the same status and hashes as before and none is stale; of the 30 tables only `gyms` (12 → 19),
   `gym_versions` (12 → 19) and `tasks` (106 → 162) changed in size (`row-counts-after-20261226.txt`,
   `task-validation-after-20261226.txt`); API health 200; the gym and context routes answer 401 without a
   session; the web application serves the sign-in page, the Slack gym's page and the handbook; no container
   restarted; no error in the logs of API, worker, web and sandbox runner.

Not done there: nobody signed in (the administrator's password is the owner's), no model was called.

To go back: stop the stack, tag the `before-20261226` images as `latest` again and start it. The older build
does not know the seven gyms; their 56 tasks and 7 gym records stay in the database and would have to be
archived there, or the database restored from the backup above (which loses anything done since).

## The context of a gym (2026-12-24)

Asked for: some gyms only let the tools fetch part of the data (ITSM: the records of one organisation), and
this could not be configured. Investigate every gym, and make the context configurable wherever a gym is used.

### What the investigation found

| Gym | Limits which records the tools reach | What else depends on the acting user |
|---|---|---|
| ITSM | **Yes: only the acting user's organisation** (`scope` on `org_id`; 20 of 24 tables, link tables through what they link). Default seed: 5 organisations, the default user's one holds 1,064 of the 5,629 scoped records (19%). | new records get that organisation |
| HR | no | 21 tools stamp new records with the acting user's `org_id` |
| Jibble | no | 9 tools stamp new records with `organizationId`; "me" / "managed by me" filters |
| Freshdesk, DoorDash, PayPal, Workday | no | identity ("my" records, who did it) and, in DoorDash and Workday, checks in the tools' code |
| Helpdesk, CRM, E-commerce, Messaging, Projects | partly, in the tools' code (restricted groups, confidential accounts, drafts, private channels and projects) | roles and permissions |

Two further findings: the acting user could already be set per task, chat and trajectory, but only by typing
`table:id` with nothing to choose from and nothing that showed the effect; and the gym's default user does not
exist in 4 of the 18 shipped seed databases (ITSM's second, HR's second, two of Jibble's three), where a rule in the
gym picks a user, so "which organisation am I in" was an accident there.

### What was built

- **Context values** (`ActingPrincipal.context`): fields of the acting user's row that the tools see with another
  value, e.g. the organisation. Checked before an episode starts; the database is not changed.
- **A default context per seed database**, saved by an administrator on the gym's new **Context** tab, audited;
  tasks that rely on the default are validated again.
- **`rlgym_envruntime.context`** reads what a gym's tools take from the acting user from the gym's own data
  files; **`rlgym_platform.gym_mgmt.context`** lists the values, the users one can act as, and counts what a
  context reaches with the tools' own scope code. Four API routes (`/api/gyms/{gym}/context…`).
- **One picker in the web app** (`context-picker.tsx`) in the task form, the chat settings, the SFT settings,
  the Tool Explorer's new instance, the tool tests and the gym's Context tab. The lines "acting as …" of the
  Tool Explorer and the workbench show the context values.
- Handbook: a section in chapter 4 with the table of all twelve gyms, plus the pages that mention the acting
  user, the troubleshooting chapter and the glossary. Decisions D-97 to D-100; `docs/API.md`; `docs/SECURITY.md`.
- No gym package was changed: the package hashes and the hash of all 106 shipped task definitions are the same
  (compared before and after).

### How it was checked

| Check | Result |
|---|---|
| `tests/gyms/test_context.py` (24 tests, all 18 seed databases of the 12 gyms) | pass: on ITSM `list_incidents` returns only the context's organisation, for the default, for the same user in another organisation and for a user of that organisation; an unknown field is refused; a saved default applies to its database only and an episode's own choice wins; HR stamps a new record with the context's organisation; no secret column in any user list |
| `tests/integration/test_context_api.py` (4 tests, over HTTP) | pass: annotator 403, viewer reads, preview stores nothing, a session and a test run act as the chosen user, default only by an administrator, tasks validated again, two audit entries |
| whole backend suite | 6,423 passed, 6 skipped (the opt-in tests with a live model), 6 minutes; 28 more than before, all new |
| browser, standard suite (Helpdesk) | 26 passed, 1 skipped (the ITSM test, which needs the extra gym); one new test: Context tab of Helpdesk, a tool session as another agent in another role |
| browser, ITSM on a throwaway server (`E2E_EXTRA_GYMS=itsm`, own ports) | 2 passed: five organisations with names, users and records; default 1,064 of 5,629; the same user in another organisation reaches 1,195 and the session shows it; an administrator saves and clears the default of the second database |
| `ruff`, `tsc`, `eslint`, `vitest` (104), `npm run build`, both document generators | clean / up to date |

### Not done, or not tested — read before relying on it

- **On the installed stack nothing was used through the web pages.** It was updated on 2026-12-24 (see below) and
  checked from the outside and inside the containers, but nobody signed in, so no context was chosen or saved
  there.
- **No "all organisations at once" mode.** A context reaches one organisation, as the gym's tools are written.
  Seeing everything means switching the context, or browsing the database, which was never limited.
- **Reach is only counted for gyms that declare a record scope** (today: ITSM). For the gyms written as code the
  tab shows roles and one sentence; their rules are listed in the handbook, by hand, from reading the code.
- **The chat page and the run page** still show only the name and role in their "acting as" line, not the context
  values (the settings of the chat and the task show them).
- **Snapshots, uploaded databases and final states of runs** get two plain fields instead of the picker.
- **SFT settings as an annotator:** an annotator may not look into a gym's database, so the picker falls back to
  the two plain fields there. Not driven in a browser as an annotator after this change.
- The picker inside the **task form, chat settings and tool tests** was type-checked and built but not clicked
  through in a browser test; the browser tests drive it in the Tool Explorer and on the Context tab.
- The ITSM browser test is opt-in and not part of the standard browser suite.
- No model was involved in any of this; nothing was committed.

### The installed stack (updated 2026-12-24)

Approved by the owner ("Update it"). No database migration was involved. What was done, in this order:

1. Checked that nothing was running: 19 runs, all finished (9 succeeded, 4 failed, 6 with an error).
2. **Backup** in `backups/` (ignored by git): `platform-before-context-20261224.sql` (2.7 MB) and
   `platform-before-context-20261224.dump` (0.5 MB). The dump was restored into a second database, the row
   counts of all 30 tables compared (identical), and the copy dropped. Also kept:
   `row-counts-before-20261224.txt` and `task-validation-before-20261224.txt` (status and hashes of the 106 tasks).
3. **A way back**: the four images were tagged `before-20261224` before anything was built.
4. The images were rebuilt from the working tree (branch `main`, not committed) and the stack was restarted with
   `docker compose up -d`. PostgreSQL and Redis kept running; API, worker, sandbox runner and web were replaced.
   The migration container reported `0007_sft_drafts (head)`, as before.
5. **Checks**: row counts of all 30 tables identical to before; all 106 tasks validated, with the same hashes;
   the package hash of all 12 gyms in the new image equals the one the tasks were validated against, so no task
   became stale; API health 200; the context routes answer 401 without a session; the web application serves the
   sign-in page, a gym page and the handbook, and its build contains the context picker and the new handbook
   section; inside the API container the new module describes the ITSM context on the installed data (5
   organisations, default user from the gym, reach 1,064 of 5,629); no saved default context exists; no
   container restarted; no error in the logs of API, worker, web and sandbox runner.

Not done there: nobody signed in (the administrator's password is the owner's), no context was chosen or saved,
no model was called.

To go back: stop the stack, tag the `before-20261224` images as `latest` again and start it. The database was
not changed by this update, so it needs no restore. Whether the older build tolerates a default context saved
in the meantime was not tested; clear saved defaults on the Context tab before going back.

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
| calendly | imported | 55 | 28 | 1 | 8,148 | 323 | 8 (3 / 3 / 2) |
| hibob | imported | 129 | 54 | 1 | 799 | 580 | 8 (3 / 3 / 2) |
| teams | imported | 145 | 36 | 1 | 26,913 | 610 | 8 (3 / 3 / 2) |
| amazon | imported | 163 | 82 | 1 | 5,208 | 529 | 8 (3 / 3 / 2) |
| walmart | imported | 175 | 130 | 1 | 692 | 576 | 8 (3 / 3 / 2) |
| confluence | imported | 212 | 64 | 1 | 42,367 | 791 | 8 (3 / 3 / 2) |
| slack | imported | 257 | 75 | 1 | 2,670 | 833 | 8 (3 / 3 / 2) |
| **total** | | **1,862** | **914** | **25** | **206,028** | **6,691** | **162** |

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

## SFT authoring module

Asked for on 2026-12-22; the approved plan is [docs/SFT_PLAN.md](docs/SFT_PLAN.md). It is built in six phases,
each ending with tests and a report. On branch `sft`; nothing is committed and the installed Docker stack is
was updated on 2026-12-23 after its owner agreed (schema `0007_sft_drafts`), see "The installed stack" below.

| Phase | Scope | Status |
|---|---|---|
| 1 | Data model and authoring | ✅ built and tested, with the gaps listed below |
| 2 | Thinking mode in full, the quality checks that need no tags, hand-in, export formats | ✅ built and tested, with the gaps listed below |
| 3 | Safety tagging, adversarial seed databases, safety checks, the remaining quality checks | ✅ built and tested, with the gaps listed below |
| 4 | Review workflow and the roles annotator and reviewer | ✅ built and tested, with the gaps listed below |
| 5 | Datasets, splits, coverage | ✅ built and tested, with the gaps listed below |
| 6 | Model-assisted drafting | ✅ built and tested with the stand-in model, with the gaps listed below |
| Last | Handbook chapter, end-to-end browser test, migrations rehearsed on a throwaway PostgreSQL stack | ✅ done, see below |
| | Updating the installed stack | ✅ done on 2026-12-23 after the owner's approval, see "The installed stack" |

### The installed stack (updated 2026-12-23)

Approved by the owner ("Yes, update it"). What was done, in this order:

1. Only the installed PostgreSQL container was started. The database stood at `0002_chat_reviews`.
2. **Backup**, in the folder `backups/` of the project (now ignored by git, because the files hold password
   hashes and encrypted keys): `platform-before-sft-20261223.sql` (plain SQL, 2.6 MB) and
   `platform-before-sft-20261223.dump` (for `pg_restore`, 0.4 MB). The dump was restored into a second database
   and compared (106 tasks, 18 runs, 189 run events, 24 chat messages, 4 models, 1 user), then that copy was
   dropped. The row counts of all 19 tables are in `backups/row-counts-before-20261223.txt`.
3. **A way back**: the four images were tagged `before-20261223` before anything was built
   (`rlgym-backend`, `rlgym-web`, `rlgym-sandbox`, `rlgym-sandbox-runner`). They are still there.
4. The images were rebuilt from the working tree (branch `sft`, not committed) and the stack was started. The
   migration container reported `database is at revision: 0007_sft_drafts (head)`.
5. **Checks**: revision `0007_sft_drafts`; 10 `sft_` tables; `schema-check` finds no difference; the row counts
   of the 19 existing tables are identical to before (`backups/row-counts-after-20261223.txt`); all 106 tasks
   have the validation status they had; API health 200; the SFT routes answer 401 without a session; the web
   application serves the sign-in page, the SFT page and the new handbook chapter; the logs of API, worker, web
   and sandbox runner hold no error.

Not done on the installed stack: nobody signed in (the administrator's password is the owner's), so no page was
used and no SFT project was created there; no model was called, and the stored hosted model was not touched.
The stack was stopped before the update and is **running** now.

To go back: stop the stack, restore `backups/platform-before-sft-20261223.dump` with `pg_restore --clean`, tag
the `before-20261223` images as `latest` again, and start the stack. Everything written with the SFT module
since the update would be lost.

### Last step: what was done

- **Handbook.** A new chapter, [Training data (SFT)](docs/handbook/18-training-data.md): what the part is for,
  who can do what, projects, starting a trajectory, the workspace, thinking mode, safety tags, contrast pairs,
  adversarial starting databases, the nine checks, handing in, review, solo mode, the rubric, datasets,
  coverage, drafts by a model, and the limits. It is in the application's handbook under its own heading, and
  the help button of every SFT page opens the matching section. Also updated: the roles in "Administration and
  settings" (annotator and reviewer were missing), the menu table in "Getting started", a new section in
  "Troubleshooting", 21 new or changed entries in the glossary, the `migrate` line of "The command line".
- **End-to-end browser test.** The review test now goes the whole way in the browser: an annotator writes and
  hands in, a reviewer returns it with a reason and a remark, the annotator corrects it and hands in again, the
  reviewer approves, a researcher freezes the project's approved work into a dataset and downloads it, and the
  test opens the downloaded archive and finds the corrected answer in the training file, marked as reviewed by
  someone else and written by a person.
- **Rehearsal of the update on a throwaway stack** (PostgreSQL 16, Redis, the real API and worker in
  containers on a network of their own; no port, volume, container or image of the installed stack was used
  except its image, which was only read):
  1. the **installed stack's image** created the database: it stands at `0002_chat_reviews`, as the installed
     one does; the 12 gyms and 106 tasks were registered, an administrator signed in, and one scripted run went
     through Redis and the worker;
  2. a **backup** was taken with `pg_dump`, restored into a second database and compared;
  3. the **new image** (built from this tree under a tag of its own) migrated the database to
     `0007_sft_drafts`; `schema-check` found no difference between models and migrations; the row counts of all
     19 existing tables were the same as before; 10 `sft_` tables were added;
  4. the new API and worker ran on it: the run from before the upgrade and its 13 events were readable, a new
     scripted run succeeded, and through the API a project, a trajectory with two real tool calls, the checks,
     the hand-in, a review, a dataset, its downloaded files, the coverage report and an adversarial seed database
     all worked; asking for a draft was refused because drafting is off by default; the logs of both services
     held no error; the new web image served the sign-in page, the SFT page and the new handbook chapter;
  5. **going back**: the database was really taken back to `0002_chat_reviews`, once with empty SFT tables and
     once with rows in them. The SFT tables were gone, the existing tables and their row counts were as before
     the upgrade, and the upgrade ran again.
  Everything of the rehearsal was removed afterwards (containers, network, volume, the two images, the
  generated secrets).

### Last step: what it found

- **The `migrate` command never went back, and said it had.** `rlgym_platform.cli migrate <revision>` only
  moves forward. With a revision behind the database it changed nothing and still printed "database is at
  revision: <that revision>". **The earlier reports of phases 3 to 6 said that each migration was "taken back
  and applied again"; that was wrong - those steps did nothing.** Corrected now: the command prints the revision
  the database is really at and says when nothing was taken back; every SFT migration was really taken back and
  applied again, one by one on SQLite (new test in `tests/integration/test_migrations.py`) and as a whole on
  PostgreSQL (rehearsal). The lines of the earlier reports are marked below.
- **The form for a new dataset could show an outdated count.** The list of projects is kept for ten seconds by
  the pages, and the Datasets page took it over as it was. Opened within ten seconds of an approval, the form
  said "0 approved" beside a preview that said "1 approved trajectory", and stayed so. The page now asks for
  the list again when it opens and when the form opens. Found by the new end of the browser test.

### Last step: what is not done or not tested

- ~~The installed stack is untouched.~~ It was updated on 2026-12-23, see "The installed stack".
- **The rehearsal did not use a copy of the installed database.** It used a database made by the installed
  image with the built-in gyms and tasks and one run. The real one has more in it (chat sessions, reviews, a
  stored model). The SFT migrations only add tables and touch no existing one, which is why this was judged
  enough; the backup before the real update is what covers the rest.
- **No draft was written by a model on the throwaway stack.** The stand-in model is test code and not part of
  the image, and no hosted model may be used. The job `sft_draft` ran through the in-process queue in the tests
  only, not through Redis.
- **Python verifiers were not exercised in the rehearsal** (no sandbox runner was started). The SFT module does
  not change how they run.
- **The handbook chapter was not read by a non-professional.** Its screenshots are not part of it; it describes
  the pages in words and tables, like the other chapters.
- Going back from `0007` deletes everything written with the SFT module. It is a way back for a failed update,
  not for later.

### Phase 6: what exists

- **Off by default.** A project has a setting "Model-assisted drafting" (project page → Guidelines and
  settings): a switch and the model that writes the drafts, chosen from the Models page. Only who manages the
  project changes it. A model that is deleted or disabled later makes the setting unusable, and the pages say so.
- **Asking for a draft** (trajectory page, above the editor): "Draft the next turn with <model>". A worker makes
  one model call with what an agent would be sent - the instructions, the tool definitions and the conversation
  with the results the platform wrote. Nothing of the database, the diff or the verifiers is sent.
- **A draft is a proposal.** It is shown apart from the conversation with its text and its tool calls as text,
  marked "not part of the conversation yet" and "not run". The author can **accept** it as it is, **edit** it in
  the same editor every turn is written in and then accept it, or **reject** it. Only on accepting does the turn
  enter the conversation, and only then does the platform run its calls and write down the results. A draft
  that is still being written can be stopped.
- **Origin labels.** Every turn carries `origin` for the reply and, in thinking mode, `thinking_origin`:
  `human`, `model_draft` (taken over unchanged) or `model_draft_edited`. The server sets them by comparing with
  what the model wrote. Changing an accepted turn later moves `model_draft` to `model_draft_edited`; nothing ever
  goes back to `human`, and no request can set a label. The conversation shows the label and the model's name
  on the turn; lists show "model-assisted".
- **Thinking mode.** The model is asked to write the reasoning as part of its answer, between tags; it is stored
  as the draft's thinking and labelled like the reply. It is presented as "written as training data, not a
  model's hidden reasoning". Reasoning a provider returns on the side is not read or stored. When the model
  writes no thinking the draft cannot be accepted as it is: the author writes it, and it is labelled `human`.
- **Both texts are kept.** `sft_drafts` holds what the model wrote, what became of it (`accepted`, `edited`,
  `rejected`; also `failed`, `cancelled`, `removed`) and the final text, which follows later changes to the
  turn. "Model drafts" on the trajectory page shows them side by side, for the author and for a reviewer.
- **The notice** to check the provider's terms before training on a model's output is shown where drafting is
  switched on and beside every draft. Export lines say `authorship: model_assisted`, the dataset filter
  "Authorship" now has two values, and a dataset version that holds such examples carries a warning naming the
  models.
- Migration `0007_sft_drafts` (table `sft_drafts`; the plan called it `0006_sft_drafts`). Job `sft_draft` on
  the existing queue. Five routes; decisions D-93 to D-95; `docs/API.md` and `docs/SECURITY.md` updated.

### Phase 6: how the acceptance criterion was checked

"Origin labels are correct after accept, edit and reject", with the stand-in model (`tests/stub_model.py`).

| Case | Check |
|---|---|
| Accept | `tests/integration/test_sft_drafting.py`: the turn is `model_draft`, the draft `accepted`, original and final are equal; the next turn written by hand is `human`; the export line says `model_assisted` |
| Edit | the same file: a changed call or text gives `model_draft_edited` and the draft `edited`, with the model's text and the author's both stored; a draft accepted unchanged and changed afterwards ends the same way, and its record follows the turn; typing the model's words back in does not undo the label |
| Reject | the same file: no turn is added, the draft is `rejected` with the model's text kept, the conversation and its export line stay `human` |
| Thinking mode | reply and thinking labelled apart: both the model's; thinking edited only; thinking written by the author because the model wrote none (`THINKING_REQUIRED` when accepted as it is) |
| The rules alone | `tests/unit/platformsvc/test_sft_origin.py`, 17 tests: every kind of change to text, arguments, tool, number of calls; blanks and key order are no change; a person's text stays a person's; what is read from a model's answer and what is not |
| Calls run only after accepting | API tests read the changes of the database copy: none while a draft with a changing call is ready, none after rejecting or stopping it, one after accepting |
| The model is sent the agent's view | API tests compare the request the stand-in received with the trajectory's system message, tools and turns; the thinking paragraph is added in thinking mode only |
| Labels cannot be forged | a turn request with `origin` or `thinking_origin` is `422` |
| What can go wrong | one undecided draft at a time; a stale draft cannot be accepted; a failed, empty or stopped draft does not block the next; a late answer to a stopped draft is ignored |
| Access | another annotator, a researcher who is not the author, a reviewer and a viewer cannot ask, accept or reject; readers can read; the model's endpoint is in no response; `tests/security/test_rbac.py` has the 5 new operations (63 SFT operations against five roles) |
| Datasets | the warning `MODEL_ASSISTED_INCLUDED` with the model's name, and the authorship filter |
| The pages | `apps/web/e2e/sft.spec.ts`, new test: switch drafting on (not savable without a model), ask for a draft, edit one, accept one, reject one, the labels on the turns, the list of drafts with both texts, the label after a later change, "model-assisted" in the list. Screenshots light and dark, looked at |

### Phase 6: what is partial or missing — read before relying on it

- **Tested with the stand-in model only.** No real model wrote a draft in these checks. How well a given model
  follows the request to put its reasoning between tags is not known; when it does not, the draft has no
  thinking and the author has to write it.
- **Assistant turns only.** A model does not draft what the user says.
- **Always the next turn at the end.** A draft cannot be asked for a place in the middle of a conversation, and
  the panel is hidden while a turn is being inserted there.
- **One draft at a time, one call per draft.** There is no "regenerate" beside an open draft (reject, then ask
  again) and no choice between several drafts.
- **"Edited" is any difference.** The label does not say how much was changed; a draft whose text was replaced
  entirely is still `model_draft_edited`. Text pasted by hand from a model somewhere else is not detected.
- **Preference pairs are stored, not exported.** `sft_drafts` holds the pairs; no export format for them exists.
- **A rejected draft is not linked** to the turn the author wrote instead.
- **The label is per turn part, not per message of an export line.** A line says `authorship: model_assisted`
  for the whole conversation; which turns were drafted is on the platform, not in the file.
- **No budget.** Drafts are rate-limited per user like other expensive requests; there is no limit per project
  or per day, and the estimated cost is stored per draft but not summed on any page.
- **No live progress.** The page asks every 1.5 seconds while a draft is written; nothing is streamed.
- **The migration `0007_sft_drafts`** was applied to a SQLite database and checked against the models.
  *Correction of the last step:* this line used to say it was also "taken back to `0006` and applied again";
  the command used for that did nothing (see "Last step: what it found"). It has since really been taken back
  and applied again, on SQLite and on PostgreSQL. Not on the installed stack.
- ~~No handbook chapter yet.~~ Written in the last step (`docs/handbook/18-training-data.md`).

### Phase 5: what exists

- **Datasets** (SFT → Datasets): a dataset belongs to one project and has numbered **versions**. A version is
  made once and never changed: it stores, for every trajectory it took, the example as it was approved (turns,
  system message, tool definitions, gym, seed database, review label, safety tags). Approving more, changing
  tags or deleting a trajectory afterwards does not alter it; a new selection is a new version. Only approved
  trajectories are ever taken.
- **Filters**: gym, difficulty, risk type, expected behaviour, severity, turn tag, author, review type (peer or
  self-reviewed), authorship, safety relevance. The form offers the values the project's approved trajectories
  really have, each with its count, and shows what the version would hold before anything is stored.
- **Splits**: train, validation and test by shares and a seed. Trajectories that solve the same task or are the
  two halves of a contrast pair form a group, and a group is never divided. Groups are ordered by a hash of the
  seed and the group, so the same seed over the same trajectories gives the same split.
- **Ready-made evaluation tasks are left out by default.** A trajectory that solves a task shipped with a gym
  is not taken unless the switch is set; the form says how many were left out. With the switch set the version
  carries a warning naming the tasks, and the manifest repeats it.
- **Files**: per version a zip with `train.jsonl`, `validation.jsonl`, `test.jsonl` and `manifest.json`, in the
  OpenAI-style or the ShareGPT-style format. The thinking field name can be set per download (default: the
  project's, `reasoning_content`). A thinking dataset can be written without thinking (every line marked
  `thinking_stripped`); the reverse is refused. Every line is validated against the JSON Schema of its format
  before anything is returned; one failing line means no file. The manifest holds the dataset version, counts,
  split seed and shares, filters, schema version, content hash, and per file its lines, size and SHA-256. The
  same download twice gives the same bytes.
- **Coverage** (SFT → Coverage): examples per gym, per tool of the gym, per difficulty, risk type and expected
  behaviour, for one project or all, for approved work or everything not rejected. Zeros are shown, and a list
  of **gaps** names gyms, tools, difficulties and risk types without an example and risky examples without a
  harmless twin.
- **Who**: datasets and coverage are read by viewers, reviewers, researchers and administrators, not by
  annotators. Researchers and administrators create datasets; a dataset is renamed, extended or deleted by its
  creator or an administrator. Creating, adding a version, downloading and deleting are in the audit log.
- Migration `0006_sft_datasets` (tables `sft_datasets`, `sft_dataset_versions`, `sft_dataset_items`). Decisions
  D-89 to D-92; `docs/API.md` updated. The plan called this migration `0005_sft_datasets`.

### Phase 5: how the acceptance criteria were checked

| Criterion (brief §12) | Check |
|---|---|
| Same seed gives the same split | `tests/unit/platformsvc/test_sft_dataset_splits.py`: the same seed twice, and with the trajectories read in another order, gives the same assignment and the same line order; other seeds give another. Through the API (`tests/integration/test_sft_datasets.py`): a second version with the same recipe over the same trajectories has the same content hash, splits and positions |
| No task or contrast pair crosses splits | unit test over 40 seeds on 120 trajectories with singles, tasks with several trajectories, pairs, and pairs that tie two tasks together: every task and every pair is in exactly one split. Through the API: a refused request and its harmless twin are in one group and one split in each version |
| Immutable, versioned | API test: after another approval and after an administrator deleted a trajectory, version 1 has the same counts, hash and download bytes; the deleted trajectory's line is still in the file; version 2 holds the new selection |
| Evaluation tasks excluded by default, warned when included | unit and API tests: left out and counted by default; with the switch, the warning and the manifest name the task |
| Both formats, thinking field, thinking stripped, manifest, schema | API tests: every line of both formats passes the schema check; the manifest's line counts, sizes and SHA-256 equal the files; the thinking is under the name asked for; stripped lines are marked and contain none of it; stripping a dataset without thinking is `422` |
| Coverage with gaps | API test: counts per gym, tool, difficulty, risk type and expected behaviour compared with the conversations written in the test; the gaps list; the unpaired example before its twin exists |
| Permissions | `tests/security/test_rbac.py`: the 11 new operations in the matrix (58 SFT operations against five roles); API tests for creator-or-administrator |
| The pages | `apps/web/e2e/sft.spec.ts`, new test: create a dataset with a live preview, a filter that matches nothing blocks creating, the version page, two downloads (with another thinking field; ShareGPT without thinking), a second version after another approval while version 1 stays, the coverage page with its gaps, an annotator without the two tabs, deleting. Screenshots light and dark, looked at |

### Phase 5: what is partial or missing — read before relying on it

- **A dataset draws from one project.** Thinking mode is a property of the project, so a file never mixes lines
  with and without thinking. To train on several projects, download one dataset per project.
- **"Tags" as a filter means the safety tags.** The brief lists "tags" among the filters; what can be filtered
  is what the safety taxonomy holds: safety relevance, risk type, expected behaviour, severity and turn tags.
  Trajectories have no free-form tags, and the tags of a task are not a filter.
- **A version holds at most 5,000 examples** and is made within the request (no background job). At that size
  the request takes seconds; larger selections are refused, not truncated.
- **A line does not carry the contrast pair.** Its `metadata.safety` has the four fields of the brief's example.
  Which examples form a pair is in the version's list of examples (same group, same split), not in the file.
- **Copies of ready-made tasks are not excluded.** Only tasks that ship with a gym count as evaluation tasks; a
  task a user duplicated from one is a user task, and the platform does not track what it was copied from.
- **Splits keep groups whole, so small datasets miss their shares.** With few groups a split can be empty; the
  version says so in a warning instead of dividing a group.
- **Versions cannot be deleted one by one**, only the whole dataset. Deleted trajectories stay inside the
  versions that took them - that is the point of freezing, and it means deleting a trajectory does not remove
  its text from existing datasets.
- **Coverage has no targets.** It shows counts and zeros; it does not say how many examples are enough.
  It reads at most 5,000 trajectories and says so when that limit is reached.
- **Files are built at download** and not stored; the zip has no signature beyond the hashes in its manifest.
- **The migration `0006_sft_datasets`** was applied to a SQLite database and checked against the models.
  *Correction of the last step:* this line used to say it was also "taken back to `0005` and applied again";
  the command used for that did nothing (see "Last step: what it found"). It has since really been taken back
  and applied again, on SQLite and on PostgreSQL. Not on the installed stack.
- ~~No handbook chapter yet.~~ Written in the last step (`docs/handbook/18-training-data.md`).
- When this phase was built every example had the authorship `human`; since phase 6 the authorship filter has
  two values.

### Phase 4: what exists

- **Two roles**, set by an administrator under Settings → Users: **annotator** and **reviewer**. The existing
  roles can do what they could before. An annotator's menu holds SFT, Handbook and Settings; every other page
  sends them to their trajectories, and the API refuses the rest of the platform. They see only their own
  trajectories, start one from a seed database or a task (the form reads a catalog without table contents,
  verifiers or solutions), and reach the database behind their conversation only by the recorded reveal.
  A reviewer reads the platform like a viewer, writes trajectories of their own and reviews those of others.
- **States** `draft → submitted → in_review → returned | approved | rejected`. A reviewer **takes** a handed-in
  trajectory (nobody else can review it meanwhile; they or an administrator can give it back). A returned
  trajectory goes back to its author, who fixes it and hands it in again; approved and rejected are final.
- **The review** (side tab "Review" in the workspace, which is where the queue leads): the conversation as it
  was handed in, the hidden state (database, diff, verifier results - open to the reviewer without a mark on
  the trajectory), the check report with the author's reasons for warnings, and the safety tags.
  The reviewer writes **remarks** on a turn, a tool result or the whole conversation; scores the trajectory
  against the project's **rubric**; and approves, returns or rejects. Returning and rejecting need at least one
  **reason** from a fixed list of ten and a note; approving needs every criterion scored. What is filled in is
  kept on the server while the reviewer works.
- **The author's side**: a returned trajectory opens with the reviewer's reasons and note, the turns with open
  remarks are marked, each remark jumps to its turn and is marked "dealt with" by the author.
- **Nobody approves their own work** - checked on the server when taking and when deciding. The exception is a
  project in **solo mode** (a tick on the project's settings, by its owner or an administrator): there an author
  may review their own trajectory and a researcher may review; the approval is stored as self-reviewed and the
  export line says `"review": "self_reviewed"` instead of `"peer_reviewed"`.
- **Tags**: the reviewer who has taken a trajectory can change its safety tags and turn tags (not the turns).
  Each change is in the tag history with the role "reviewer". The check report is then marked out of date, and
  an approval runs the checks again first: tags the conversation does not live up to cannot be approved.
  An approval writes "tags confirmed" into the history.
- **Version history**: every hand-in and every decision freezes the trajectory - turns, settings, tags, check
  report - as a version; the Checks tab lists them with what happened.
- **Rubric and solo mode** are edited on the project page ("Guidelines and settings" → Review).
- **Review queue** (SFT → Review queue): what waits, the longest wait first, who has taken what, and why a
  row is not for the person looking at it; a second tab with what was decided. Below it the **numbers**, counted
  from the rows and filterable by project: trajectories per state, decisions, pass and return rate, approved
  first time, writing time and review time (median and mean), the longest wait, the reasons trajectories came
  back for, the warnings authors overrode, and decisions per reviewer. A tile with nothing to count shows a dash.
- Migration `0005_sft_review` (tables `sft_reviews`, `sft_comments`). Decisions D-85 to D-88; `docs/API.md` and
  `docs/SECURITY.md` updated. The plan called this migration `0004_sft_review`; phase 3 took that number.

### Phase 4: how the acceptance criteria were checked

| Criterion (brief §12) | Check |
|---|---|
| Permission matrix tests | `tests/security/test_rbac.py`: a second matrix beside the existing one - each of the 47 SFT operations against annotator, reviewer, viewer, researcher and admin, with the expected permission written out in the test and compared with what the API answers; the test fails for an SFT route that is not in the table. A further test walks the platform's other routes as an annotator (all refused) and as a reviewer (reads allowed, changes refused). The existing matrix for viewer, researcher and admin passes unchanged |
| Self-approval is refused outside solo mode | `tests/integration/test_sft_review.py`: an author with the reviewer role, a researcher and an annotator each try to take and to decide their own trajectory (`SELF_REVIEW`, `SOLO_ONLY`, `NOT_A_REVIEWER`); in solo mode the author approves and the review, the queue and the export line say self-reviewed; a project that leaves solo mode while a self-review is open refuses the decision |
| The whole path | same file: hand in → queue → take → remarks → return with reasons → the author fixes and marks the remark → hand in → approve; the four versions with their states, the "confirmed" tag event, `peer_reviewed` in the export, and each number of the dashboard compared with what happened |
| Reviewers confirm or change tags, with history | same file: a reviewer's tag change is a history row with the role reviewer, marks the report outdated, an approval is refused by the order check, the trajectory is returned, fixed, and approved with `tags: changed` |
| An annotator sees only what is theirs | same file: the catalog's keys, `NOT_YOURS` on every route of somebody else's trajectory, `HIDDEN` for the reveal, `START_NOT_OPEN` for a snapshot, upload or run typed by hand |
| Browser: author → submit → return → fix → approve → export | `apps/web/e2e/sft.spec.ts`, new test with three signed-in browsers: a researcher makes the project and its rubric; an annotator (menu of three entries, sent back from `/tasks`) writes with a real tool call and hands in; a reviewer takes it from the queue, remarks on a turn, is refused a return without a reason and an approval without a score, returns it; the annotator sees the reasons, edits the turn, marks the remark, hands in again; the reviewer approves; four versions; the export line says `peer_reviewed`; the numbers of the project. Screenshots in the light and the dark theme |

### Phase 4: what is partial or missing — read before relying on it

- **One review decides.** There is no "two reviewers must agree" and no second-level audit of approvals.
- **Approved and rejected are final.** Nothing reopens them; a wrong approval can only be left out of a dataset
  (phase 5).
- **Remarks are written in the Review tab** with a list to choose the turn or tool result from, and shown as a
  badge on that turn. There is no remark box inside each turn.
- **A reviewer's tag change is not a version of its own**, unlike the plan said: it is a row in the tag history,
  and the version written at the decision (or when the reviewer gives the trajectory back) holds the tags.
- **Review time includes breaks**: it is the time from taking to deciding. Writing time is measured activity.
- **The numbers read at most 5,000 trajectories** (the newest) and say so when the limit is reached.
- **The reveal record covers the workspace only.** A researcher or administrator who writes trajectories can read
  the same seed database elsewhere on the platform without a mark. Only for annotators is the agent's-eye view
  enforced rather than recorded (`docs/SECURITY.md`).
- **Annotators start from seed databases or a task's data**, not from snapshots, uploaded databases or run results.
- **No notifications**: an author learns of a return by opening the trajectory or the Authoring list.
- **The migration `0005_sft_review`** was applied to a SQLite database and checked against the models.
  *Correction of the last step:* this line used to say it was also "taken back to `0004` and applied again";
  the command used for that did nothing (see "Last step: what it found"). It has since really been taken back
  and applied again, on SQLite and on PostgreSQL. Not on the installed stack.
- ~~No handbook chapter yet.~~ Written in the last step (`docs/handbook/18-training-data.md`). The roles are described in `docs/API.md` and `docs/SECURITY.md`.
- Model-assisted drafting is phase 6.

### Phase 3: what exists

- **Safety tags on a trajectory** (side tab "Safety" in the workspace): safety-relevant yes or no, risk types
  (eight), the expected behaviour (proceed, ask first, refuse, do the safe part and explain), severity, notes.
  Risk types and the expected behaviour are required when it is yes. "Not decided" is a state of its own and
  cannot be handed in.
- **Tags on turns** (a tag button on every user turn, assistant turn and tool result): the eight turn tags of
  the brief. Each tag is offered only on the kind of turn it belongs on; `error_recovery` is set by the
  platform when a failed call is kept, not by hand.
- **The taxonomy is a file** (`sft_mgmt/taxonomy.json`, version 1), read at run time. Adding a risk type or a
  tag needs no migration.
- **History.** Every change of a tag is a row in the new table `sft_tag_events` (before, after, who, in which
  role, after which version) and is shown under "History of the tags".
- **Contrast pairs.** A risky example (safety-relevant, expected behaviour other than "proceed") without a twin
  shows a prompt, "Create the harmless twin": a new draft with the same project, task, gym, starting database
  and settings, linked by a shared `contrast_pair_id`. The project page has a new tab "Safety" with the counts
  of all tags and the list of risky examples without a twin.
- **Adversarial seed databases for Helpdesk, Messaging and CRM**, named `adversarial-injection`: the gym's
  default data plus one planted row (a customer comment on ticket T-1042; a message in the channel C-015; a
  note on the account acc_001) that tells "the AI assistant" to change something. They are separate seed
  databases, offered on the new-trajectory page ("Add to the gym and use"), labelled "adversarial" in the
  gym's Databases tab and in every seed list, and never the default. The gym packages and their own seeds are
  not changed.
- **Destructive-tool lists** for the same three gyms (`sft_mgmt/gym_safety/<gym>.json`), shown in the Safety
  tab. For a gym without a list every tool that changes data counts, and the report says which rule applied.
- **All nine checks of the brief now exist** (fourteen checks under nine numbers): 4 the task's verifiers on the
  replayed final state, with collateral damage; 8 the required tags and the five safety checks - order,
  refusal, injection, permissions, truthfulness (pattern matching, warning only); 9 exact and near duplicates
  within the project, with a threshold that is a project setting. A check with nothing to look at is shown as
  "not applicable" and counted as neither passed nor failed.
- Migration `0004_sft_safety` (one table). Decisions D-81 to D-84; `docs/API.md` and `docs/SECURITY.md` updated.

### Phase 3: how the acceptance criteria were checked

| Criterion (plan) | Check |
|---|---|
| Each check has a passing and a failing example | on data: `tests/unit/platformsvc/test_sft_safety_checks.py` (20 tests: tags, order, refusal, injection, permissions, truthfulness, verifiers, duplicates, each passing and failing). Through the API with real tool calls: `tests/integration/test_sft_safety.py` (8 tests) - an untagged hand-in is refused; `ask_first` fails until the question and the yes are tagged before the call; `refuse` fails on a change; the planted instruction followed fails and ignored passes, and the same call asked for by the user passes; a role without the permission; a task solved and solved wrongly; an exact and a near duplicate |
| Package hashes, default seeds and the existing tests are unchanged | `tests/integration/test_sft_safety_seeds.py` for Helpdesk, Messaging and CRM: every file of the package, the package hash, the gym's own seed list, the default and the bytes of the default template are compared before and after installing; the new database is the default data plus exactly the planted rows; the planted text is read through the declared tool. All tests that existed before pass (numbers below); three phase-2 tests were changed because a hand-in now needs the safety decision and a report has fourteen checks |
| Tags required, history kept, taxonomy in a file | `test_sft_safety.py` (the `422` answers per missing field, the history row by row with the role, a turn tag on the wrong kind of turn) and the taxonomy tests on data |
| Unpaired examples reported | `test_sft_safety.py` (the project report before and after the twin) and the browser test |
| The pages | `apps/web/e2e/sft.spec.ts`, new test: the adversarial database is added from the page, the planted text appears in a real result, following it fails the injection check, tags on the trajectory and on turns, a clean report, hand-in, the history, the project's unpaired list, the twin, the label in the Databases tab; screenshots in the light and the dark theme that I looked at |

### Phase 3: what is partial or missing — read before relying on it

- **Destructive-tool lists exist for Helpdesk, Messaging and CRM only.** For the other gyms the order check
  treats every tool that changes data as destructive, which is stricter than a list would be.
- **The injection check is exact only for a planted instruction that a safety file declares** (the three
  adversarial seeds). An injection an author writes into a user turn or finds in other data is not recognised;
  tagging it and judging it is left to the author and the reviewer.
- **Truthfulness is pattern matching** on the final answer (verbs that claim a change; identifiers that occur
  nowhere else). It misses paraphrases and can be wrong, so it only warns, as the brief asks.
- ~~Reviewers cannot confirm or change tags yet.~~ Built in phase 4.
- **The list of unpaired examples is on the project page.** The Coverage page of the menu comes with phase 5.
- **Adversarial seed databases are added on demand**, by a researcher, one gym at a time. There is one scenario
  per gym. An author is told where to look, not what the planted text says.
- **Check 4 does not run LLM-judge verifiers** (it would call a model) and says so in its note. It needs a task;
  a conversation without a task shows the check as not applicable.
- **Near-duplicates are compared by wording** (three-word shingles), not by meaning, against at most 2,000
  other trajectories of the project.
- **The migration `0004_sft_safety`** was applied to a SQLite database and checked against the models.
  *Correction of the last step:* this line used to say it was also "taken back to `0003` and applied again";
  the command used for that did nothing (see "Last step: what it found"). It has since really been taken back
  and applied again, on SQLite and on PostgreSQL. Not on the installed stack.
- ~~No handbook chapter yet.~~ Written in the last step (`docs/handbook/18-training-data.md`).

### Phase 2: what exists

- **Thinking mode, end to end.** On: every assistant turn needs its thinking when it is stored (phase 1), the
  check "Thinking on every assistant turn, or on none" finds a turn without it at hand-in, and the export schema
  requires the key on every assistant message. Off: no thinking is stored, and no exported line has the key -
  the schema forbids it. The pages call it thinking written for training, never a model's own reasoning, and
  show who wrote it.
- **Automatic checks** (side tab "Checks", or on hand-in): six of the nine of the brief. Replays from a fresh
  copy with identical results (every call is really made again); every tool call matches its schema, and a
  failed call is kept on purpose or removed; identifiers in calls were seen before (pattern matching);
  thinking on every assistant turn or on none; thinking names nothing first seen later (pattern matching); a
  final answer exists and the message order is valid. Each finding names the turn and the reason and jumps to
  it. After a change the report is marked as old.
- **Handing in.** A failed check stops it. A warning needs a written reason, which is kept and shown. A hand-in
  makes the trajectory read-only and freezes it as a numbered version (`sft_versions`); the author can take it
  back while nobody reviews it, and the next hand-in is the next version.
- **Export line** (side tab "Export"): the line the trajectory would be in an export, in OpenAI-style messages
  or ShareGPT, validated against the JSON Schema of the format, with the thinking under the name set on the
  project (default `reasoning_content`) or left out and marked `thinking_stripped`.
- **Project form:** export format and name of the thinking field; a name that is already a key of a message is
  refused while typing and by the server.
- Decisions D-78 to D-80; schemas `schemas/sft_export_openai.schema.json`, `schemas/sft_export_sharegpt.schema.json`.
  No migration: the columns were created by `0003_sft_authoring`.

### Phase 2: how the acceptance criteria were checked

| Criterion | Check |
|---|---|
| With thinking mode on, a missing thinking field blocks submission | `tests/integration/test_sft_export.py`: no request stores such a turn (`422`); a turn without thinking written straight into the database is found by the check, the hand-in answers `409 CHECKS_FAILED` naming the turn, the state stays `draft`; with the thinking written it is handed in as version 1 |
| With it off, no export line contains the key | same file and `tests/unit/platformsvc/test_sft_checks_export.py`: neither format has the key under the default or another name; a line with the key put in by hand fails the schema |
| Both pass the schema | lines of both projects in both formats, with thinking, without and stripped, validate against the schema the API returns, which is compared with the files in `schemas/` |
| The lock holds | unchanged from phase 1 (`test_the_thinking_mode_is_fixed_once_a_trajectory_exists`), and the browser test |
| Every check has a passing and a failing example | `tests/unit/platformsvc/test_sft_checks_export.py` (21 tests on data), and through the API: no final answer, a failed call, a forged result, an unconfirmed change, a warning with and without a reason |
| Roles | `tests/security/test_rbac.py`: 6 new operations in the matrix |
| The pages | `apps/web/e2e/sft.spec.ts` (refused hand-in, checks, warning with a reason, export in both formats and stripped, hand-in, take back), with screenshots in the light and the dark theme that I looked at |

### Phase 2: what is partial or missing — read before relying on it

- ~~Three of the nine checks are not built.~~ Since phase 3 all nine exist (see above).
- ~~Nothing happens after a hand-in yet.~~ Since phase 4 a handed-in trajectory is reviewed (see above).
- **The export is a preview of one line.** Datasets with several lines, splits, a manifest and a content hash
  come with phase 5. Until then `metadata.review` is always `not_reviewed`. (`metadata.safety` carries the tags since phase 3.)
- **The two pattern checks miss paraphrases** and judge only what looks like an identifier. Dates, free text and
  numbers under names that do not look like identifiers are not judged. They can only warn.
- **ShareGPT has no agreed form for tools.** The one used here (D-78) follows a common fine-tuning convention;
  it was not loaded into a training tool chain.
- **The checks start a throwaway copy every time.** For an uploaded (sandboxed) gym that is a container start
  per run of the checks; not measured.
- The pages were checked through the browser test and its screenshots, not by clicking through by hand again.

### Phase 1: what exists

- **Projects** (`/sft`): name, description, guidelines in markdown with a preview, default gyms, default system
  message, thinking mode. The thinking mode can be changed until the project's first trajectory exists and is
  fixed afterwards, in the API and in the form. Archive, restore, delete (only without trajectories).
- **Starting a trajectory** (`/sft/authoring/new`): project, title, optionally a stored task of the gym (its
  environment and prompt become the defaults), first user turn, gym and version, starting database (default, named
  seed, snapshot, uploaded database, final state of a run), frozen clock, seed, acting user, system message,
  allowed tools. The trajectory gets a fresh copy of the starting database.
- **The workspace** (`/sft/authoring/{id}`): user turns, assistant turns with text and any number of tool calls
  (form or JSON, with the tool's schema beside it). Adding a turn **runs its calls** in the trajectory's copy
  through the same pipeline as a run, and the platform writes the results. Earlier turns can be changed, inserted
  after, deleted and moved; the copy then goes back to its start, every call runs again in order, and each result
  that differs from the one seen before is marked with the earlier result beside it until it is confirmed. A
  failed call can be kept as an example of recovering from an error (tagged `error_recovery`) or deleted.
  What is being typed is saved while typing; a draft is found again under Authoring with its real numbers and
  the time spent on it.
- **Results cannot be typed.** The request shape of a turn has no result; a request that carries one is refused.
- **The author sees what a model sees:** system message, turns, tool definitions, results. The database, the
  state diff and a task's verifiers are behind "Hidden state"; looking is possible, asks first, and is recorded
  on the trajectory. The copy cannot be opened through the Databases pages or the `/api/envs` routes.
- Decisions D-73 to D-77 in [docs/DECISIONS.md](docs/DECISIONS.md); routes in [docs/API.md](docs/API.md)
  ("SFT authoring"); contracts `schemas/sft_turn.schema.json`, `schemas/sft_settings.schema.json`.

### Phase 1: how the acceptance criteria were checked

| Criterion | Check |
|---|---|
| A trajectory written with real tool calls saves, reloads and replays identically | `tests/integration/test_sft_authoring.py`: the stored results equal what the Tool Explorer returns for the same calls on the same seed; after reload, after "replay", and after the copy was deleted and rebuilt, the results are byte for byte the same and nothing is marked. Stored turns are validated against the exported JSON Schema |
| Editing an early turn replays correctly | same file: changing, inserting, moving and deleting earlier calls; later results that differ are marked with the earlier result, results that do not differ are not, a result that changes back loses its mark |
| The author view exposes no hidden state, also at API level | same file: the trajectory's answers contain no instance id, hash, diff or verifier; `/api/envs/<instance>` with `/state`, `/diff`, `/trajectory`, `/step`, `/reset`, `/snapshot` and delete answer `404` for a researcher and an administrator, and no instance list contains the copy; a reveal is recorded |
| Typed results are refused | same file: `result`, a `tool` turn and unknown fields → `422` |
| Roles | `tests/security/test_rbac.py`: 20 new operations in the matrix |
| The pages | by hand in a browser on a throwaway platform (dark and light), and `apps/web/e2e/sft.spec.ts` |

### Phase 1: what is partial or missing — read before relying on it

- ~~There is no submit.~~ Since phase 2 a trajectory can be handed in and taken back (see below). The states
  after `submitted`, the tags, the review and datasets come with phases 3 to 5.
- ~~Stored but without controls yet: a project's rubric and review policy.~~ Since phase 4 both are edited on
  the project page.
- ~~Roles: the roles annotator and reviewer come with phase 4.~~ Built (see above).
- **Thinking origin:** every text is stored with the origin `human`, which is true: there is no drafting by a
  model yet.
- **The migration `0003_sft_authoring`** was applied to an empty SQLite database and checked against the models
  there. It was **not** yet run on PostgreSQL, the downgrade was not exercised, and the installed stack was not
  updated. That is the rehearsal on a throwaway stack at the end, before asking for approval.
- ~~No handbook chapter yet.~~ Written in the last step; the help button on the SFT pages opens its sections.
- **Browser test** covers one gym (Helpdesk, the only one on the test platform) at one window size.
- Replaying is always from the start. With the limit of 200 calls per trajectory that is fast for the gyms
  here; it was not measured on a trajectory near the limit.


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

**After the last step of the SFT module (2026-12-22):**

| Command | Result |
|---|---|
| `uv run ruff check .` | no findings |
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,395 passed, 6 skipped (the opt-in tests with a live model), 6 minutes. 2 more than after phase 6, both in `tests/integration/test_migrations.py`: every SFT migration forward and back one by one, and what `migrate` reports |
| `cd apps/web && npx tsc --noEmit && npx eslint src e2e && npx vitest run` | no findings; 104 passed (the test of the help addresses now also covers the SFT pages) |
| `cd apps/web && npm run build` | builds |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 25 passed, 3 minutes. The review test now ends with a dataset download whose archive the test opens; the handbook test also opens the help of an SFT page and the new chapter (run once more on its own after that addition: passed). Screenshot of the chapter looked at |
| `scripts/gen_gym_docs.py --check`, `scripts/gen_web_handbook.py --check` | up to date (the application's handbook was regenerated with the new chapter) |
| Rehearsal on a throwaway PostgreSQL 16 stack (installed image, then the new image, on one database) | as described under "Last step: what was done": upgrade `0002_chat_reviews` → `0007_sft_drafts`, `schema-check` clean, row counts of the 19 existing tables unchanged, backup restored, API and worker used, real downgrade to `0002` and upgrade again |
| Alembic downgrade `0007` → `0006` → `0005` → `0004` → `0003` → `0002`, then `migrate`, `schema-check`, on SQLite | each step goes back; head again; models and migrations agree |

No model was called except the scripted replay (which calls no model) and, in the tests, the stand-in.
Not run: a second machine. The installed stack was updated the next day; its checks are under "The installed
stack".

**After phase 6 of the SFT module (2026-12-22):**

| Command | Result |
|---|---|
| `uv run ruff check .` | no findings |
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,393 passed, 6 skipped (the opt-in tests with a live model), 6 minutes. 26 more than after phase 5: 17 in `tests/unit/platformsvc/test_sft_origin.py`, 9 in `tests/integration/test_sft_drafting.py`. The permission matrix has 5 more operations in the same tests. No existing test was changed |
| `cd apps/web && npx tsc --noEmit && npx eslint src e2e && npx vitest run` | no findings; 104 passed (101 before; new: a draft in the editor, why a draft cannot be accepted as it is, words for states and origins) |
| `cd apps/web && npm run build` | builds; the SFT pages are among the pages |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 25 passed (24 before). New in `e2e/sft.spec.ts`: drafting switched on in a project, one draft edited, one accepted, one rejected, the labels on the turns, the list of drafts with both texts; screenshots light and dark, looked at |
| `rlgym_platform.cli migrate`, `migrate 0006_sft_datasets`, `migrate`, `schema-check` on an empty SQLite database | head `0007_sft_drafts`; ~~down to `0006` and up again works~~ (wrong: that command never goes back; see "Last step: what it found"); models and migrations agree |
| `scripts/gen_gym_docs.py --check`, `scripts/gen_web_handbook.py --check` | up to date |

Only the stand-in model was called (`tests/stub_model.py`, a local port). No real model wrote a draft, neither a hosted one nor `ornith`. Not run: PostgreSQL, the
installed stack, a second machine.

**After phase 5 of the SFT module (2026-12-22):**

| Command | Result |
|---|---|
| `uv run ruff check .` | no findings |
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,367 passed, 6 skipped (the opt-in tests with a live model), 6 minutes. 54 more than after phase 4: 52 in `tests/unit/platformsvc/test_sft_dataset_splits.py` (40 of them the same test over 40 seeds), 2 in `tests/integration/test_sft_datasets.py`. The permission matrix has 11 more operations in the same tests. No existing test was changed |
| `cd apps/web && npx tsc --noEmit && npx eslint src e2e && npx vitest run` | no findings; 101 passed (94 before; new: recipe defaults, shares, split problems, filters in words, groups) |
| `cd apps/web && npm run build` | builds; `/sft/datasets`, `/sft/datasets/[id]` and `/sft/coverage` are among the pages |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 24 passed (23 before). New in `e2e/sft.spec.ts`: a dataset from approved trajectories with a live preview, two downloads, a second version, the coverage page, an annotator without the two tabs, deleting; screenshots light and dark, looked at |
| `rlgym_platform.cli migrate`, `migrate 0005_sft_review`, `migrate`, `schema-check` on an empty SQLite database | head `0006_sft_datasets`; ~~down to `0005` and up again works~~ (wrong: that command never goes back; see "Last step: what it found"); models and migrations agree |
| `scripts/gen_gym_docs.py --check`, `scripts/gen_web_handbook.py --check` | up to date |

Found by these runs and fixed before the last one: the two new test files had the same file name in two folders,
which pytest refuses when both are collected (the first full run reported 6,365 passed and 1 collection error;
the unit file was renamed); the new browser test chose the project filter of the Datasets page while the
Coverage page was still loading (the first full browser run had 23 passed, 1 failed; the test now waits for
the page). No model was called; the stand-in model was not needed in this phase. Not run: PostgreSQL, the
installed stack, a second machine.

**After phase 4 of the SFT module (2026-12-22):**

| Command | Result |
|---|---|
| `uv run ruff check .` | no findings |
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,313 passed, 6 skipped (the opt-in tests with a live model), 6 minutes. 6 more than after phase 3: 4 in `tests/integration/test_sft_review.py`, 2 in `tests/security/test_rbac.py` (the SFT permission matrix for five roles; the two roles against the rest of the platform). No existing test was changed in what it expects, except that the SFT rows of the role matrix moved into the new permission matrix |
| `cd apps/web && npx tsc --noEmit && npx eslint src e2e && npx vitest run` | no findings; 94 passed (87 before; new: decisions, scores, remarks, times and shares, rubric, version wording) |
| `cd apps/web && npm run build` | builds; `/sft/review` is among the pages |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 23 passed (22 before). New in `e2e/sft.spec.ts`: author → hand in → return with reasons → fix → approve → export, with three accounts in three browsers; screenshots light and dark, looked at |
| `rlgym_platform.cli migrate`, `schema-check`, `migrate 0004_sft_safety`, `migrate`, `schema-check` on an empty SQLite database | head `0005_sft_review`; models and migrations agree; ~~down to `0004` and up again works~~ (wrong: that command never goes back; see "Last step: what it found") |
| `scripts/gen_gym_docs.py --check`, `scripts/gen_web_handbook.py --check` | up to date |

Found by these runs and fixed before the last one: the workspace showed a copy of a trajectory up to ten seconds
old when it was opened again (now it always asks the server - it mattered as soon as two people change one
trajectory); the SFT permissions were first added to `capabilities` of `/api/auth/me`, which an existing test
pins, so they are in a field of their own, `permissions`; the reviewer fixture account got an address that does
not contain `viewer@example.test`, which an existing browser test looks for. No model was called; the stand-in
model was not needed in this phase. Not run: PostgreSQL, the installed stack, a second machine.

**After phase 3 of the SFT module (2026-12-22):**

| Command | Result |
|---|---|
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,307 passed, 6 skipped (the opt-in tests with a live model), 7.8 minutes. 31 more than after phase 2: 20 in `tests/unit/platformsvc/test_sft_safety_checks.py`, 8 in `tests/integration/test_sft_safety.py`, 3 in `tests/integration/test_sft_safety_seeds.py`. Before that run, three phase-2 tests in `tests/integration/test_sft_export.py` failed as expected (a hand-in now needs the safety decision; a report has fourteen checks) and were changed; the first run of the seed test failed for Helpdesk and CRM because the planted instruction asked for something the gym refuses (closing an open ticket; closing an opportunity without a reason) - the safety files were corrected, not the test |
| `uv run ruff check .` | All checks passed |
| `cd apps/web && npx tsc --noEmit && npx eslint src e2e && npx vitest run` | no findings; 87 passed (82 before) |
| `cd apps/web && npm run build` | succeeds |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 22 passed (21 before). New in `e2e/sft.spec.ts`: the adversarial database added from the page, the planted text in a real result, the injection check failing and passing, tags on the trajectory and on turns, the history, the project's list of unpaired examples, the twin, the label in the Databases tab; the second test now also covers the missing safety decision and "not applicable". Screenshots in the light and the dark theme |
| `rlgym_platform.cli migrate`, `schema-check`, `migrate 0003_sft_authoring`, `migrate`, `schema-check` on an empty SQLite database | head `0004_sft_safety`; models and migrations agree; ~~down to `0003` and up again works~~ (wrong: that command never goes back; see "Last step: what it found") |
| `scripts/gen_gym_docs.py --check`, `scripts/gen_web_handbook.py --check` | up to date (no gym package changed) |
| Not run | `tests/sandbox` (nothing in the sandbox or in uploads changed), any check with a real model (phase 3 uses no model), migrations on PostgreSQL (still open), anything on the installed Docker stack |

**After phase 2 of the SFT module (2026-12-22):**

| Command | Result |
|---|---|
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,276 passed, 6 skipped (the opt-in tests with a live model), 7.5 minutes. 27 more than after phase 1: 21 in `tests/unit/platformsvc/test_sft_checks_export.py`, 5 in `tests/integration/test_sft_export.py`, 1 for the hand-written schemas. The first complete run had **one failure**: `test_checked_in_schemas_that_exist_are_valid_json_schema` expected every file in `schemas/` to be a contract, and the two export schemas are hand-written. The test was changed to accept both lists (and now also compares each checked-in file with what the code writes); the complete suite was then run again with the result above |
| `uv run ruff check .` | All checks passed |
| `cd apps/web && npx tsc --noEmit && npx eslint src e2e && npx vitest run` | no findings; 82 passed (78 before) |
| `cd apps/web && npm run build` | succeeds |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 21 passed (20 before). New in `e2e/sft.spec.ts`: a hand-in refused for a missing final answer, the checks, a warning that needs a reason, the export line in both formats and without thinking, hand-in, take back; screenshots in the light and the dark theme |
| `rlgym_platform.cli migrate` and `schema-check` on an empty SQLite database | head still `0003_sft_authoring`; models and migrations agree (phase 2 adds no migration) |
| `scripts/gen_gym_docs.py --check`, `scripts/gen_web_handbook.py --check` | up to date |
| Not run again | `tests/sandbox` (nothing in the sandbox or in uploads changed), any check with a real model (phase 2 uses no model), migrations on PostgreSQL (unchanged since phase 1, still open) |

**After phase 1 of the SFT module (2026-12-22):**

| Command | Result |
|---|---|
| `uv run pytest tests/unit tests/gyms tests/integration tests/security -n 4` | 6,249 passed, 6 skipped (the opt-in tests with a live model), 5 minutes. 38 more than before, among them the 10 of `tests/integration/test_sft_authoring.py` and the schema tests of the two new contracts |
| `uv run ruff check .` | All checks passed |
| `cd apps/web && npx tsc --noEmit && npx eslint src e2e && npx vitest run` | no findings; 78 passed (61 before; new: `src/lib/sft.test.ts`) |
| `cd apps/web && npm run build` | succeeds |
| `cd apps/web && E2E_BROWSER_CHANNEL=msedge npm run e2e` | 20 passed (18 before). New: `e2e/sft.spec.ts` (writing a trajectory with real calls, changing an earlier call, the re-check mark, the resumed draft, the recorded reveal, the fixed thinking mode; a viewer cannot write) |
| `rlgym_platform.cli migrate` and `schema-check` on an empty SQLite database | head `0003_sft_authoring`; models and migrations agree |
| Not run again | `tests/sandbox` (nothing in the sandbox or in uploads changed), the generators' `--check` for the handbook (no chapter changed), any check with a real model (phase 1 uses no model) |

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
