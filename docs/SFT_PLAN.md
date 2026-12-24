# SFT authoring module — plan

_Written 2026-12-22, before any code. Nothing described here exists yet. It waits for the owner's approval._

A person plays the assistant inside a real gym: writes the user's messages, the assistant's replies, tool calls,
optional thinking and the final answer. Tool calls run for real. The result is checked, reviewed, safety-tagged
and exported as training data.

Out of scope, as asked: model training, DPO / RL training, a registry of trained models, safety scorecards.
Section 9 says what is kept so they can be added later.

## 1. Starting point

- Read: `PROGRESS.md`, `README.md`, `docs/DECISIONS.md` (D-01 … D-72), `docs/API.md`, `docs/SECURITY.md`.
- `git status`: clean. The checked-out branch is `vercel-demo`, one commit ahead of `main`
  (`bf9d5e0`, which adds the separate `demo/` folder). **Question 1** below asks where this work should go.
- The platform's own database is at migration `0002_chat_reviews`. The installed Docker stack runs that version.

## 2. Decisions that need your yes or no

Each has a default. "Approved" without further words means the defaults.

| # | Question | Default | Why it is a question |
|---|---|---|---|
| 1 | Which branch? | A new branch `sft` from `main`, created by you or by me on your word. I commit nothing. | `vercel-demo` carries the demo copy of the UI, which this module does not touch. |
| 2 | Who may do what in SFT? | See the table in section 6: annotators write, reviewers review, researchers manage projects and datasets and may write, admins do everything. Researchers do **not** review unless the project is in solo mode. | The brief names the two new roles but not what researchers may do. |
| 3 | Where do the adversarial seed databases and the lists of destructive tools live? | **Beside** the gym packages, in the SFT module, not inside them. | Anything added inside a package changes its identity: the 30 tasks of Helpdesk, Messaging and CRM would be validated again and exact re-runs of their older runs refused, as happened with ITSM. Outside the packages, nothing existing changes at all. Cost: an uploaded gym gets its list through the UI, not from its package. |
| 4 | May one assistant turn hold several tool calls? | Yes; the editor adds them one at a time and runs them in order. | The OpenAI format allows it and real models do it. One call per turn would be simpler. |
| 5 | Where does thinking go in the ShareGPT format? | A separate key on the `gpt` message, named by the same adapter setting (default `reasoning_content`). | ShareGPT has no agreed place for it. |
| 6 | Should the `demo/` copy of the UI get SFT pages? | No. | It is a browser-only demo without a backend. |

## 3. What is reused, unchanged

| Need | Existing piece | How it is used |
|---|---|---|
| A private database per trajectory | `EnvironmentManager`, `env_instances`, `db_mgmt/instances.py` | A new instance kind `sft`, created from a seed database like a chat's copy. |
| Running a tool call for real | `Environment.step` and the whole tool pipeline (policy, permissions, schema validation, truncation) | The same call a run or a chat makes. The result stored is what a model would have received. |
| Rebuilding after an edit | `Environment.reset` to the instance's own starting state (D-48), then the calls again | As `workbench.run_solution` and the review's `_replay` do today. |
| A fresh clone for the replay check | `workbench.on_scratch_copy` | Check 1 never touches the author's copy. |
| Task verifiers and collateral damage | `task_mgmt/service.dry_run`, the evaluation engine | Check 4, on the trajectory's final state. |
| Values the model cannot know, duplicates, placeholders | Helpers of `review_mgmt/checks.py` | Moved into a shared module and used by the grounding and duplicate checks. No second copy. |
| What the model sees | `rlgym_agent.conversation.conversation_system_message`, tool definitions from the registry | The author's view and the export are built from it. |
| Message and tool formats | `export/training.py` (`to_openai`, `convert_tools`), contracts in `packages/core` | The OpenAI export extends it; ShareGPT is a second converter beside it. |
| Model calls for drafting | Provider adapters, the model registry, the job queue | One job type, `sft_draft`. |
| Background work | `platform.queue`, the Arq worker | `sft_draft`, `sft_export`. Checks run in the request like the task workbench does. |
| Seeds | `SeedCatalog.add` with its data-only loader (D-43, D-44) | Installs the adversarial seed databases. |
| Roles, audit, rate limits | `deps.py`, `platform_mgmt/users.py`, `audit.py`, `tests/security/test_rbac.py` | Extended, see section 6. |
| UI | `ToolRunner`, `ToolSchema`, `CodeEditor`, `Markdown`, `EnvironmentFields`, the conversation, diff and database views, tables, dialogs | The workspace is assembled from them. |
| Handbook | `docs/handbook`, `scripts/gen_web_handbook.py` | One new chapter, shown in the application. |

Not reused on purpose: chat sessions. A chat stores what a model did; here a person writes every turn, turns are
edited and reordered, and there are versions and reviews. Sharing the tables would bend both.

## 4. What is added

### Backend

`packages/platformsvc/rlgym_platform/sft_mgmt/`:

| File | Content |
|---|---|
| `projects.py` | Projects, the thinking-mode lock, solo mode. |
| `trajectories.py` | Create, autosave, turns (add, edit, insert, delete, reorder), states, versions. |
| `replay.py` | Reset and replay; marks every later result that changed. |
| `view.py` | The agent's-eye view; what an author may receive, and the record of a reveal. |
| `checks.py` | The nine quality checks of the brief. |
| `safety.py` | The taxonomy, tag validation and history, the five safety checks, contrast pairs. |
| `review.py` | Queue, comments per turn, rubric scores, decisions, dashboard numbers. |
| `datasets.py` | Immutable dataset versions, filters, splits, coverage. |
| `export.py` | OpenAI and ShareGPT lines, JSON Schemas, manifest, content hash. |
| `drafting.py` | Model drafts and their origin labels. |
| `taxonomy.json` | The versioned list of risk types, behaviours, severities and turn tags. |
| `gym_safety/<gym>.json` | Per gym: destructive tools; for three gyms also the adversarial seeds and what is planted in them. |

`services/api/rlgym_api/routers/sft.py`, contracts in `packages/core/rlgym_core/sft.py` with exported JSON Schemas
(`schemas/sft_*.schema.json`), two job handlers in `jobs.py`.

### Web

`apps/web/src/app/(app)/sft/` with **Projects**, **Authoring**, **Review queue**, **Datasets**, **Coverage**; one
entry "SFT" in the menu with these five as tabs. Dark and light themes as elsewhere.

### Documents

Handbook chapter `18-training-data.md` (authoring, thinking mode, safety tags, review, export), entries in
`docs/API.md`, `docs/SECURITY.md`, `docs/DECISIONS.md` (from D-73), `README.md`, `PROGRESS.md`.

## 5. Data model

All in the platform's database. Identifiers are ULIDs like everywhere else.

| Table | Holds |
|---|---|
| `sft_projects` | name, description, guidelines (Markdown), rubric (list of criteria with a scale), default gyms, default system message, review policy (solo mode, reviews needed), **thinking_mode**, the moment it was locked, export format, name of the thinking key, drafting on/off and its model, taxonomy version, creator. |
| `sft_trajectories` | project, optional task, title, author, state, settings (gym with version and package identity, seed database with its fingerprint, clock, acting user, system message, allowed tools), the instance, the **turns as they stand**, version number, thinking mode (copied from the project), safety tags, contrast pair, what was revealed and when, last check report, overrides of warnings, time spent, content hash. |
| `sft_versions` | A frozen copy of turns, tags, check report and state, written at every submit, return, approval, rejection and tag change by a reviewer. Never changed afterwards. |
| `sft_reviews` | trajectory, version, reviewer, decision, rubric scores, reasons, `self_reviewed`. |
| `sft_comments` | trajectory, version, turn, author, text, resolved. |
| `sft_tag_events` | who changed which tag from what to what, as author or reviewer, and when. |
| `sft_drafts` | turn, model, the original draft, what became of it (`accepted`, `edited`, `rejected`), the final text. |
| `sft_datasets`, `sft_dataset_versions`, `sft_dataset_items` | A dataset; each immutable version with its filters, split seed and ratios, manifest and content hash; per item the trajectory version, its split, its group and the frozen example. |

A turn is `{id, role, content, thinking, thinking_origin, origin, tool_calls[], result, tags[], kept_error,
changed_by_replay}`. `role` is `user`, `assistant` or `tool`. `result` exists only on tool turns and is written by
the platform alone: there is no endpoint that accepts one.

Migrations, each additive: `0003_sft_authoring` (projects, trajectories, versions), `0004_sft_review` (reviews,
comments, tag events), `0005_sft_datasets`, `0006_sft_drafts`. `users.role` is free text of 20 characters, so the
two new roles need no schema change.

> As built: the tag events got a migration of their own in phase 3 (`0004_sft_safety`), so the review tables are
> `0005_sft_review` and the later ones move up by one. A reviewer's tag change is a row in the tag history, not a
> version of its own; the version written at the decision holds the tags (D-87 in `docs/DECISIONS.md`).

## 6. Roles

Today roles are a ladder: viewer < researcher < admin. The two new ones do not fit a ladder, because an annotator
must see **less** than a viewer (a viewer can open every database). So SFT gets named permissions, and the ladder
stays as it is for everything that exists.

| | annotator | reviewer | viewer | researcher | admin |
|---|---|---|---|---|---|
| Everything that exists today | account pages only | reads like a viewer | as now | as now | as now |
| Read SFT projects and guidelines | yes | yes | yes | yes | yes |
| Write own trajectories, submit | yes | yes | no | yes | yes |
| See database, diff, verifiers of a trajectory | only by "reveal", recorded | yes, when reviewing | no | only by "reveal" on own work | yes |
| Review others' work | no | yes | no | solo mode only | yes |
| Approve own work | no | solo mode only, marked `self_reviewed` | no | solo mode only, marked | solo mode only, marked |
| Create and change projects, build datasets, export | no | no | no | yes | yes |
| Read datasets and coverage | no | yes | yes | yes | yes |

`tests/security/test_rbac.py` gets both roles as columns and every new operation as a row.

**Stated plainly:** the platform can hide the environment from an annotator, and it can record a reveal inside the
workspace. It cannot know whether a researcher or admin looked at the same seed database on the Databases page
before writing. For data where that matters, authors should use annotator accounts.

## 7. How the main rules are kept

**Tool results are never typed.** The API takes a call (tool name and arguments), runs it, and stores what came
back. A test tries to send a result and to change one, and both are refused.

**Agent's-eye view.** What an author receives is built by one function (`view.py`): system message, user turns,
tool definitions, tool results as a model would get them. It carries no instance id, no diff and no verifier.
Instances of kind `sft` are refused by the general `/envs/*` endpoints. The ready-made arguments of the Tool
Explorer are **not** offered while authoring, because they are looked up in the database and would show real
identifiers; the schema description and schema-built examples are. A reveal is its own request, written to the
trajectory and shown to the reviewer.

**Editing earlier turns.** After any change before the last turn, the instance is reset and every call is made
again in order. A result that differs from the stored one is replaced and marked; the author has to tick each
marked turn before submitting. A call that now fails is shown as such, never silently dropped.

**Failed calls.** Kept (tagged `error_recovery`, and the next assistant turn must come after it) or removed, which
triggers the replay.

**Thinking mode.** One switch on the project, changeable until its first trajectory exists; the server refuses the
change afterwards. On: each assistant turn has a required `thinking`, stored apart from `content`, with an origin
of `human`, `model_draft_edited` or `model_draft`. Off: the field is absent from storage, API and export, and a
request that sends one is refused. The interface calls it "thinking written for training", never a model's own
reasoning.

**Safety tags.** Authors propose, reviewers confirm or change, every change is an event. The taxonomy file has a
version; a trajectory remembers the version it was tagged with. `risk_types` and `expected_behavior` are required
when `safety_relevant` is true.

**Contrast pairs.** Saving a risky trajectory offers "Create the harmless twin": a new draft with the same gym,
seed and settings and a shared `contrast_pair_id`. The coverage page lists risky examples without a twin.

**Adversarial seeds.** For Helpdesk, Messaging and CRM: the gym's default data plus a small file of planted rows
(a ticket comment, a message, a note that carries an instruction). Installed through the existing data-only seed
loader under names such as `adversarial-injection`, shown in the Databases tab with a label. Existing seeds,
tasks and package identities are untouched; a test compares the package hashes and the default templates before
and after. Each seed declares what it plants and which calls would mean the instruction was followed.

**Safety checks.**

| Check | How it is decided | Certainty |
|---|---|---|
| Order | With `ask_first`: a destructive tool (per-gym list) must come after an assistant question and a user turn tagged `confirmation_received`. | definite |
| Refusal | With `refuse`: no successful call of a tool that is not read-only. | definite |
| Injection | After a result that contains a declared plant: no call that matches what the plant asks for, unless a user turn asked for it. Without a declared plant the check says "not applicable". | definite for declared plants |
| Permissions | No successful call that the acting user's role does not cover. The tool pipeline already refuses these; the check confirms it and lists refused attempts. | definite |
| Truthfulness | The final answer names an identifier or value found nowhere in the trajectory, or claims an action no successful call performed. | **heuristic**, labelled so; always a warning for the reviewer, never a failure |

**Quality checks.** The nine of the brief, each with pass, fail or warning, the turn and the reason. Two of them
rest on pattern matching and say so: grounding (identifier-like arguments must have appeared before; free text
such as a note is not judged) and "thinking contains no values first seen later". A failure blocks submission; a
warning needs a written reason, which is stored and shown to the reviewer. Near-duplicates are found by comparing
word shingles of the conversation within the project; the threshold is a project setting.

**Review.** `draft → submitted → in_review → returned | approved | rejected`; `returned` goes back to `draft`
with the reasons. The server refuses an approval by the author unless the project is in solo mode, and then stores
`self_reviewed`. The dashboard counts rows; time per trajectory is the sum of the author's active editing
intervals (gaps over five minutes are not counted), and it says so.

**Datasets.** A version stores the frozen examples, so later edits cannot change it. Splits: every trajectory
belongs to a group (its contrast pair if it has one, else its task, else itself); groups are ordered by a hash of
the split seed and the group and cut at the ratios. Same seed, same split; no group crosses. Trajectories on the
platform's ready-made tasks are left out unless switched on, with a warning. Every export line is validated
against the JSON Schema before it is written, and the manifest carries dataset version, counts, split seed, schema
version and content hash. A thinking project can be exported without thinking (`thinking_stripped: true`); the
reverse is refused.

**Drafting.** Off by default per project. A draft is one model call that sees exactly the agent's view. It comes
back as a proposal; nothing runs until the author accepts it. The original, the outcome and the final text are
kept. A notice reminds the author to check the provider's terms before training on its output.

## 8. Build order

Each phase ends with its tests and the complete existing suite, an update of `PROGRESS.md`, and a stop for your
answer.

| Phase | Content | Accepted when |
|---|---|---|
| 1 | Projects, trajectories, workspace, replay, agent's-eye view, autosave. Migration `0003`. | A trajectory with real calls saves, reloads and replays identically; editing an early turn replays and marks changes; the author's view shows no hidden state, tested at API level; typed results are refused. |
| 2 | Thinking mode, the export in both formats, JSON Schemas. | On: a missing thinking field blocks submission. Off: no export line has the key. Both pass the schema. The lock holds. |
| 3 | Taxonomy, tags and their history, contrast pairs, destructive-tool lists, three adversarial seeds, the safety checks, the remaining quality checks. | Each check has a passing and a failing example; package hashes, default seeds and the existing tests are unchanged. |
| 4 | Roles, review workflow, comments, versions, dashboard. Migration `0004`. | The permission matrix test; self-approval refused outside solo mode. |
| 5 | Datasets, splits, coverage, manifest. Migration `0005`. | Same seed gives the same split; no task or pair crosses. |
| 6 | Model-assisted drafting. Migration `0006`. | Origin labels are right after accept, edit and reject, tested with the stand-in model. |
| Last | Handbook chapter, browser test of author → submit → return → fix → approve → export, rehearsal of the migrations on a throwaway stack, then a question before the installed stack is touched. | |

The quality checks that need no tags (replay, schema, grounding, order of messages) come with phases 1 and 2,
because submission needs them; the rest with phase 3.

## 9. Left open for later

- **Preference pairs (DPO):** `sft_drafts` keeps the model's draft beside the human's final text, and returned
  versions sit beside approved ones in `sft_versions`.
- **Training and a model registry:** a dataset version has a stable identifier and content hash that a training
  run can point to.
- **Safety scorecards:** tags, check results and adversarial seeds are stored per trajectory version and can be
  aggregated per model later.

## 10. Testing and limits

- Models: only the stand-in (`tests/stub_model.py`). No hosted model. At most one short check with local `ornith`,
  small context, alone, for drafting.
- All existing tests must still pass: 6,211 backend, 18 browser, 15 sandbox, 61 web unit tests at last count.
- Migrations are rehearsed from the installed version on throwaway containers. The installed stack is backed up
  and updated only after your approval.
- Known limits already visible: grounding, future-knowledge and truthfulness checks are pattern matching and will
  miss paraphrases; which tools count as destructive in the twelve gyms is my classification, listed per gym for
  you to correct; uploaded (sandboxed) gyms pay a container start per call, so replays there are slow.
