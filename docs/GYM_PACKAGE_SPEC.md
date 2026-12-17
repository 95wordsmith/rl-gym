# Gym package specification

A **gym** is a self-contained simulated software environment: a database, a set of tools that are the
only way to observe and change it, the rules of the domain, and tasks with verifiers. Built-in gyms live
in `packages/gyms/<id>/`; contributed gyms are uploaded as a ZIP of the same layout and run **only in
the sandbox**. Validate a package with:

```
uv run gymctl validate path/to/gym          # add --strict for the built-in gym requirements
```

The JSON Schemas of every file described here are exported to `schemas/` (`gym_manifest`, `tools_file`,
`task`, `verifier`, …).

## 1. Layout

```
my_gym/
  gym.json                      manifest (required)
  README.md                     documentation shown on the gym's Docs page (required)
  database/schema.sql           DDL (required)
  migrations/*.sql              optional, applied in name order after the schema
  seed/seed.sql | seed/generate.py   deterministic seed data (one seed database), or
  database/seeds/<id>.sql | .py      one file per seed database (several)
  environment/INSTRUCTIONS.md   rules of the environment, given to the agent
  environment/system_message.md default system message for new tasks and chats (optional)
  environment/init.py           optional per-episode hook
  environment/views.json        optional gym-aware state views for the UI
  tools/tools.json              tool definitions (required)
  tools/__init__.py             tool implementations (required)
  verifiers/*.json | *.py       optional reusable verifiers / Python verifier sources
  tests/tool_cases.json         data-driven tool tests (required)
  tests/oracle_tasks/*.json     tasks with oracle solutions (at least one)
```

## 2. `gym.json`

```json
{
  "schema_version": "1.0",
  "id": "helpdesk",                      // ^[a-z][a-z0-9_]{1,47}$
  "name": "Customer Support / Helpdesk",
  "version": "1.0.0",                    // semver; a published version is immutable
  "description": "…", "domain": "customer_support", "author": "…", "license": "MIT",
  "runtime": { "language": "python", "python_version": "3.11", "entrypoint": "tools/__init__.py", "dependencies": [] },
  "database": {
    "engine": "sqlite",
    "schema": "database/schema.sql",
    "migrations": "migrations/",
    "seed": "seed/generate.py",          // .sql script or .py generator
    "required_tables": ["tickets", "customers"]
  },
  "environment": {
    "initial_time": "2026-01-15T09:00:00Z",        // the frozen clock starts here
    "time_advance_per_step_seconds": 1,              // clock advance per tool call
    "acting_principal": { "user_ref": "support_agents:agent_007", "role": "tier2_agent" },
    "init_script": "environment/init.py",
    "instructions": "environment/INSTRUCTIONS.md",
    "views": "environment/views.json",
    "roles": { "tier1_agent": ["tickets:read", "tickets:write"], "admin": ["*"] }
  },
  "tools": "tools/tools.json",
  "verifiers": "verifiers/",
  "oracle_tasks": "tests/oracle_tasks/",
  "docs": "README.md",
  "limits": { "max_tool_output_chars": 8000, "default_page_size": 20, "max_page_size": 100 }
}
```

- `acting_principal.user_ref` is `<table>:<primary key>` of a seeded row. Its role comes from
  `role`, else from the row's `role` column. A task may override the principal.
- `roles` maps a role name to the permission strings it grants (`"*"` grants everything). Without
  `roles`, every principal holds every permission.
- `environment/system_message.md` (no manifest entry, found by its name) is the system message that new tasks and
  chats start from: the role, the judgement and the tone that suit this gym. Do not name tools in it; they are
  described to the model separately. It is advice for people, not part of the environment: a task stores its own
  copy, so the file does not count towards the package hash, and it can be replaced on the gym's page. Without it
  a general text is built from the gym's name and description.
- `runtime.dependencies` must already be installed in the sandbox image; packages cannot install
  software at run time (the sandbox has no network).
- All paths are relative POSIX paths inside the package.

## 3. Database

`schema.sql` creates the tables (SQLite dialect; declare primary and foreign keys — foreign keys are
enforced). The seed is either a `.sql` script or a Python generator:

```python
SEED = 20260115                      # RNG seed

def seed(db, rng, initial_time):     # db: GymDatabase, rng: random.Random(SEED), initial_time: datetime
    db.insert_many("customers", [...])
```

The seed **must be deterministic**: use only `rng` and `initial_time` — never the system clock,
`uuid4` or unseeded randomness. Building the database twice must give the same logical state hash
(checked by validation). Timestamps are ISO-8601 UTC strings with a `Z` suffix (`rlgym_sdk.to_iso`).

The platform adds bookkeeping tables (`_rlgym_meta`, `_rlgym_sequences`, `_rlgym_steps`, `_rlgym_seed`).
They are invisible to diffs and verifiers; do not touch them.

### Several seed databases

A gym has one schema and any number of seed databases. Instead of `database.seed`, list them:

```json
"database": {
  "engine": "sqlite",
  "schema": "database/schema.sql",
  "seeds": [
    { "id": "main",  "name": "Main office",  "file": "database/seeds/main.sql", "default": true },
    { "id": "small", "name": "Small team",   "file": "database/seeds/small.sql",
      "initial_time": "2026-03-03T10:00:00Z",
      "acting_principal": { "user_ref": "people:17", "role": "admin" },
      "source": { "exported": "2026-03-03T07:08:51Z" } }
  ]
}
```

- `id` matches `^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$`. The entry marked `default` is the gym's default seed (the first entry, if none is marked).
- `file` is a `.sql` script or a `.py` generator, as above; `null` means "schema only".
- `initial_time` and `acting_principal` override the gym's for episodes on this database. `source` is
  free-form provenance shown in the UI.
- A manifest with the single `seed` key is read as one seed database with the id `default`.
- `acting_principal` may carry a `fallback_query` — a read-only `SELECT` returning the primary key of the
  user to act as when `user_ref` does not exist in a database. It is what lets one rule work for seed
  databases with different user ids.

Every seed must fit the schema: all statements load, all foreign keys hold, and the acting user exists.
A task chooses its data with `initial_state`: `{"type": "gym_default"}` (the default seed, which an
administrator can change) or `{"type": "seed_database", "seed_id": "small"}`.

**More seed databases can be added to an installed gym without changing the package** — upload a `.sql`
script of `INSERT` statements or a SQLite file in *Gyms → the gym → Databases*, with
`POST /api/gyms/{id}/seeds`, or with `python -m rlgym_platform.cli add-seed`. An uploaded seed is data
only: it runs under an authorizer that permits inserts into the gym's tables and nothing else (see
[SECURITY.md](SECURITY.md)).

## 4. Tools

### 4.1 `tools/tools.json`

```json
{
  "schema_version": "1.0",
  "definitions": { "Ticket": { "type": "object", "properties": { … } } },
  "tools": [
    {
      "name": "create_ticket",
      "description": "Create a ticket for an existing customer. …",
      "input_schema": { "type": "object", "properties": { … }, "required": ["customer_id"], "additionalProperties": false },
      "output_schema": { "type": "object", "properties": { "ticket": { "$ref": "#/definitions/Ticket" } }, "required": ["ticket"] },
      "read_only": false,
      "permissions": ["tickets:write"],
      "idempotent": false,
      "paginated": false,
      "examples": [{ "input": { … }, "output_summary": "…" }]
    }
  ]
}
```

- Schemas are JSON Schema draft 2020-12; `#/definitions/X` refers to the shared `definitions`.
- `input_schema` must set `additionalProperties: false`. `output_schema` describes the `data` object.
- `read_only: true` tools run with the database in query-only mode; `false` tools are hidden or blocked
  when a task disables writes.
- `permissions` are checked by the platform *before* the tool runs.
- `paginated: true` tools must accept `page` and `page_size`.
- Write the `description` for a model: say when to use the tool and how it differs from similar ones.

### 4.2 Implementations

`tools/__init__.py` exposes one function per tool name (or a `TOOLS = {"name": function}` dict):

```python
from rlgym_sdk import ErrorCode, ToolContext, ToolError

def create_ticket(ctx: ToolContext, *, customer_id: str, subject: str, priority: str = "normal") -> dict:
    if ctx.db.get("customers", customer_id) is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Customer {customer_id!r} was not found.", {"entity": "customer", "id": customer_id})
    ticket_id = ctx.ids.next("tickets", prefix="T-")
    ctx.db.insert("tickets", {"id": ticket_id, "customer_id": customer_id, "subject": subject, "created_at": ctx.now_iso()})
    return {"ticket": ctx.db.get("tickets", ticket_id)}
```

Arguments arrive already validated against `input_schema`, as keyword arguments. Return a dict that
matches `output_schema`; an optional `"_meta"` key becomes the result's `meta`.

**`ToolContext`**

| Member | Use |
|---|---|
| `ctx.db` | `query / one / scalar / exists / get(table, key, column="id")`, `insert / insert_many / update(table, values, where) / delete(table, where) / execute`. Always pass values as bound parameters (`:name`). |
| `ctx.now()`, `ctx.now_iso()` | the frozen environment clock — the only clock a gym may use |
| `ctx.ids.next(name, prefix="T-", width=0)` | next deterministic id; continues after the highest id in table `name` (override with `table=`, `column=`) |
| `ctx.ids.next_int(name)`, `ctx.ids.token(namespace)` | integer ids; deterministic hex tokens (tracking numbers, …) |
| `ctx.rng` | `random.Random` seeded from the episode seed and step index |
| `ctx.principal` | `.user_id`, `.role`, `.record` (the seeded row), `.has(permission)` |
| `ctx.require("perm", message=…)` | raise `PERMISSION_DENIED` unless the principal holds the permission |
| `ctx.paginate(sql, params, key="tickets", order_by="t.created_at DESC, t.id", page=…, page_size=…)` | paginated query → `{key: rows, "_meta": {page, page_size, total, has_more}}`; `order_by` must end in a unique column |
| `ctx.audit(table, row)` | insert an audit row and mirror it on the trajectory |
| `ctx.log(event, **fields)` | structured event on the trajectory |
| `ctx.limits` | the manifest's `limits` |

**Rules**

- A tool call runs in **one transaction**. Raising rolls back everything it wrote, so validate first or
  simply raise — a failing call never leaves a partial write (the test harness checks the state hash).
- Raise `ToolError(code, message, details)` for every expected failure, with one of the standard codes:
  `VALIDATION_ERROR`, `NOT_FOUND`, `PERMISSION_DENIED`, `INVALID_TRANSITION`, `CONFLICT`,
  `LIMIT_EXCEEDED` (`WRITE_DISABLED` and `INTERNAL_ERROR` are raised by the platform). Messages should
  tell the agent what to do next; put machine-readable facts in `details`.
- Any other exception becomes a sanitized `INTERNAL_ERROR`; the stack trace is logged, never shown.
- No implicit side effects (no tool changes status "by the way"), no network, no file access, no
  `datetime.now()`, `time.time()`, `uuid4()`, module-level `random`.
- Enforce the domain: state machines, uniqueness, referential integrity, object-level permissions.
- Write an audit row for every mutation if the domain has an audit table.

The model receives `{"ok": true, "data": {…}, "meta": {…}}` or
`{"ok": false, "error": {"code", "message", "details"}}`. Results longer than
`limits.max_tool_output_chars` are truncated (list items are dropped from the end, `meta.truncated` is
set and a note says so) and stay valid JSON.

### 4.3 Per-episode hook (optional)

```python
def on_reset(ctx) -> dict:      # environment/init.py — runs once after the isolated copy is created
    return {"open_tickets": ctx.db.scalar("SELECT COUNT(*) FROM tickets WHERE status = 'open'")}
```

The returned dict is added to the initial observation. Writing here is allowed but makes every episode
store its own initial snapshot.

### 4.4 State views (optional)

`environment/views.json` — read-only queries the UI's state panel shows instead of raw tables:

```json
[{ "id": "tickets", "label": "Tickets", "base_table": "tickets", "description": "…",
   "sql": "SELECT t.id, t.subject, t.status FROM tickets t ORDER BY t.updated_at DESC" }]
```

Return the base table's primary key as the first column so changed rows can be highlighted.

## 5. Tasks (`tests/oracle_tasks/*.json`)

One task per file, following the task schema (`schemas/task.schema.json`). `gym.version`, `benchmark`
and `id` (`<gym>.<file stem>`) are filled in automatically.

```json
{
  "name": "Create a billing ticket for the right John",
  "difficulty": "medium", "category": "ticket_creation", "tags": ["disambiguation"],
  "gym": { "id": "helpdesk" },
  "system_message": "You are a support agent …",
  "user_prompt": "Create a high-priority support ticket for customer John Doe …",
  "episode": { "seed": 7 },
  "limits": { "max_steps": 20, "max_tool_calls": 30, "max_seconds": 600, "max_tokens": 250000 },
  "verifiers": [ … ],
  "success_criteria": { "mode": "all_required" },
  "oracle_solution": [ { "tool_name": "search_customers", "arguments": { "query": "John" } }, … ]
}
```

An oracle argument may reference an earlier result: `"${steps.0.data.customers.0.id}"` (0-based step,
dotted path into the tool result).

### Verifiers

| `type` | Checks |
|---|---|
| `sql` | read-only `query` on the final (or `"database": "initial"`) state; `expect` = `row_count` and/or `values` (column → literal or matcher), `rows`: `first` / `all` / `any`. Bound parameters: `:episode_start`, `:episode_end`, `:principal_id`, `:seed`, plus `params`. |
| `state_diff` | `expected_changes` (table, op, optional `pk`, `where`, `fields`, `count`) and `allowed_changes` (table, `ops`, optional `pk` list, `columns`, `where`). **Any change not covered by `allowed_changes` is collateral damage.** |
| `tool_output` | trajectory: `tool_name` `called` / `count`, optional `arguments_match`, `result_match`. |
| `composite` | `all_of`, `any_of`, `n_of`, `not` over nested verifiers. |
| `python` | `def verify(initial_db, final_db, trajectory, task)` → `VerifierResult`; runs only in the sandbox. |
| `llm_judge` | rubric-based, non-deterministic, reported separately, never required. |

Matchers: a literal means equality; otherwise `{"gte": 1}`, `{"in": […]}`, `{"contains": "…"}`,
`{"icontains": …}`, `{"regex": …}`, `{"not_null": true}`, `{"is_null": true}`, `neq`, `gt`, `lt`, `lte`,
`not_in`, `not_contains`. Every verifier has `id`, `description`, `required`, `weight`,
`failure_message`.

### What makes a task valid (`validated`)

1. **Solvable** — the oracle solution, replayed through the real agent loop, reaches terminal reward 1.0.
2. **Not trivially passing** — with no actions at all the task fails.
3. **Deterministic** — two oracle runs end in the same state hash with the same verifier results.
4. **Collateral check active** — a `state_diff` verifier with `allowed_changes` is present (or the author
   set `collateral_check_waived`).
5. **Prompt hygiene** (warning) — the prompt does not contain values the oracle has to look up.

Design tasks so that success requires the *right* records: seed look-alikes and distractors, and assert
on the outcome (final state), not on the path the agent took.

## 6. Tool tests (`tests/tool_cases.json`)

```json
{
  "state_machine_tools": ["update_ticket_status"],
  "cases": [
    {
      "id": "create_ticket_ok",
      "tool": "create_ticket",
      "principal": { "user_ref": "support_agents:agent_019" },
      "policy": { "allow_writes": false },
      "setup": [{ "tool": "create_ticket", "arguments": { … } }],
      "arguments": { … },
      "expect": {
        "ok": true,
        "error_code": "NOT_FOUND",
        "data": { "ticket.id": "T-1421", "tickets.#": 2 },
        "meta": { "total": { "gte": 1 } },
        "error_details": { "current_status": "closed" },
        "error_message_contains": "closed",
        "state": [{ "sql": "SELECT COUNT(*) AS n FROM tickets", "expect": { "values": { "n": 421 } } }],
        "unchanged": true
      }
    }
  ]
}
```

Each case runs on a fresh environment. `data` / `meta` / `error_details` map dotted paths (list index
`0`, length `#`) to matchers.

**Look-ups.** A case that has to work on every seed database must not hard-code ids. Anywhere in
`arguments`, `setup[].arguments`, `expect.data`, `expect.meta` and `expect.error_details`, a value can be
looked up in the database under test just before the call:

```json
"arguments": { "userId": { "$sql": "SELECT id FROM people WHERE role = 'Member' ORDER BY id LIMIT 1" } }
```

| Form | Value |
|---|---|
| `{"$sql": "SELECT …"}` | first column of the first row |
| `{"$sql": "…", "as": "string"}` | the same, converted: `string`, `integer`, `number`, `boolean` or `json` |
| `{"$sql": "… LIMIT 200", "matches": "^HRC\\d{7}$"}` | the first row whose value matches the pattern (the shape the tool's input schema accepts) |
| `{"$sql": "…", "default": null}` | the default instead of a skip when no row is found |
| `{"$principal": "id"}` | a field of the acting user's row |

- The query must be a single read-only `SELECT`; it passes the same guard as the SQL console. It may use
  `:principal_id` for the acting user's id.
- A look-up that finds no row makes the case **skipped** on that database — the data has no such record —
  not failed.

Run the cases with `uv run gymctl test-tools <gym> [--seed ID | --all-seeds] [--tool NAME]`, from the gym's
**Databases** tab, or with `POST /api/gyms/{id}/tool-tests`. For failing calls and read-only tools the harness asserts that the logical
state hash did not change (override with `unchanged`). Output-schema violations fail the case.

Required coverage: every tool has a **success** case and an **invalid input** (`VALIDATION_ERROR`) case;
a tool guarded by a permission that some role lacks has a **`PERMISSION_DENIED`** case; every tool
listed in `state_machine_tools` has an **`INVALID_TRANSITION`** case.

### Importing a gym from MCP tool definitions

`uv run gymctl import-mcp <source> <dest>` builds a package from a folder that holds a tool file
(`*-tools.json`: name, description, `inputSchema` per tool) and one or more data-only seed scripts
(`db_<id>_seed.sql`). `<source>` is never modified.

```
<dest>/
  import.json              your settings for this import — the only file you edit (kept across runs)
  gym.json                 generated manifest, one `database.seeds[]` entry per seed file
  database/schema.sql      table layout inferred from the seed data
  database/seeds/<id>.sql  the seed files, unchanged
  tools/tools.json         tool definitions in the platform's format
  tools/bindings.json      per tool: the operation on a table it was bound to, and how
  tools/__init__.py        loads the declarative tools plus tools/handlers.py
  tools/handlers.py        hand-written tools (created empty, never overwritten)
  tests/tool_cases.json    generated cases (+ the hand-written ones from import.json)
  IMPORT_REPORT.md         what was read, inferred, configured — and what is unresolved
```

Each tool is bound to a declarative operation (`list`, `get`, `create`, `update`, `action`, `delete` on a
table — `rlgym_sdk.declarative`) or to a handler. The report lists every binding with its origin:
`auto (high)`, `auto (medium)`, `configured` (stated in `import.json`) or `handler`. A tool that cannot be
bound with confidence is **unresolved**; the importer does not invent behaviour for it.

`import.json` keys: `id`, `name`, `version`, `domain`, `description`, `about`, `instructions`, `rules`,
`principal` (acting user and role permissions), `tables` (`label`, and `hide` for columns that must never
appear in a tool result), `schema` (corrections to the inferred layout), `tools` (bindings that override
the guess), `definitions`, `create_defaults`, `limits`, `cases` (extra tool tests).

An imported gym is a **reconstruction**: it does what the tool descriptions say on the exported data.
Where the descriptions are silent, the behaviour was chosen and is recorded in the report. The manifest,
README and reference page of every imported gym say so.

## 7. Generated HTTP API

Registering a gym also exposes its tools over HTTP for a running environment instance:

```
GET  /api/gyms/{gym_id}/tools                       tool definitions
POST /api/envs/{env_id}/tools/{tool_name}           call one tool (same pipeline as an agent call)
POST /api/envs/{env_id}/step                        the uniform episode interface
```

## 8. Packaging and upload

Zip the package directory (the ZIP may contain the files directly or inside one top-level folder).
Limits: 20 MB compressed, 100 MB uncompressed, 2,000 files; no symlinks, absolute paths or `..`.
Upload it in *Gyms → Register gym*; the wizard validates it in the sandbox, lets you review the tools
and smoke-tests one oracle task before the version is published.

See `examples/gym-package/todo_list/` for a small complete package (it includes a Python verifier).
