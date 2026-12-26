# 13. Building a gym
<!-- ui:summary Adding a practice application of your own: what it consists of, the rules for its tools, uploading it -->

[← Rollouts and analytics](12-batches-and-analytics.md) · [Handbook](README.md) · Next: [Administration →](14-admin-and-settings.md)

This is the most technical chapter. The first sections need no programming; the later ones are written for
someone who is comfortable editing files, or who will hand the chapter to a programmer.

<!-- ui:skip -->
## Three ways to get a new gym

| Way | You start with | Effort | Section |
|---|---|---|---|
| **Add data to a gym that exists** | A file of records | Minutes; no programming | [chapter 4](04-databases.md#adding-a-seed-database) |
| **Import** | A list of tool definitions and exported data from an existing system | Hours; mostly reviewing and deciding | [Importing a gym](#importing-a-gym) |
| **Write one** | An idea | Days; programming in Python and SQL | [Writing a gym by hand](#writing-a-gym-by-hand) |

If all you need is different *data* for an application the platform already has, the first way is the one
you want. A new gym is for a new *application*: different tables, different tools.
<!-- /ui:skip -->
<!-- ui:only
## Do you need a new gym?

If all you need is different *data* for an application the platform already has, you do not. Add a
[seed database](04-databases.md#adding-a-seed-database) instead: that takes minutes and no programming. A new gym is
for a new *application*: different tables, different tools.

A new gym comes as a ZIP file that somebody has written, and is [uploaded in the browser](#uploading-a-gym-through-the-browser).
-->

## What a gym is made of

A gym is a folder of files, called a **gym package**. Every gym — built-in, imported or uploaded — has the
same parts:

| File or folder | What it holds | Plain description |
|---|---|---|
| `gym.json` | The **manifest** | The gym's identity card: name, version, which seed databases it has, who the agent acts as, when its clock starts. |
| `README.md` | Documentation | What the gym simulates; shown on its **Documentation** tab. |
| `database/schema.sql` | The **schema** | The list of tables and columns, and the rules linking them. |
| `database/seeds/` | **Seed data** | One file per seed database. |
| `environment/instructions.md` | The briefing | What every agent is told about this application. |
| `environment/system_message.md` | The **default system message** (optional) | Who the agent is and how it should work. New tasks and chats start with it ([chapter 3](03-gyms.md#the-default-system-message)). |
| `tools/tools.json` | **Tool definitions** | Name, description, inputs and outputs of each tool. |
| `tools/__init__.py` | **Tool code** | What each tool actually does. |
| `tests/tool_cases.json` | **Tool tests** | Proof that the tools behave ([chapter 5](05-tools.md#testing-the-tools-against-a-database)). |
| `tests/oracle_tasks/` | **Tasks** | Ready-made tasks with golden solutions. |

**Gyms → Example gym package** downloads a small, complete gym to study and copy from.<!-- ui:skip --> It is also in
`examples/gym-package/todo_list/`. The complete, exact format is in the
[gym package specification](../GYM_PACKAGE_SPEC.md).<!-- /ui:skip -->

<!-- ui:skip -->
## Importing a gym

The fourteen imported gyms were built this way, from the contents of the `new-gyms/` and `gyms-latest/`
folders. Importing suits
you when an application already has a published list of tools — for instance for the *Model Context
Protocol* (MCP), a common way of describing tools to AI models — and you can export some of its data.

### What you need

A folder containing:

- **a tool file** (`…-tools.json`): for each tool, its name, its description and its inputs;
- **one or more data files** (`db_…_seed.sql`): `INSERT` statements only. Each file becomes one seed
  database, so several files give you a gym with several databases from the start.

You do **not** need the application's program code, and you do not need a description of the tables.

### What the importer does

```
uv run gymctl import-mcp new-gyms/Jibble packages/gyms/jibble
```

The first folder is read and never changed. The second is the gym package to create. The importer then:

1. **Works out the table layout from the data.** It reads every `INSERT`, and from the values decides each
   column's type, which column identifies a row, and which columns point at other tables.
2. **Works out what each tool does.** From a tool's name and inputs it guesses the operation —
   `list_incidents` *lists* the `incident` table; `create_client` *creates* a row in `clients` — and notes
   how confident the guess is.
3. **Builds a database from each data file** and checks that the data fits the layout.
4. **Writes tool tests** for every tool it bound, and runs them.
5. **Writes a report**, `IMPORT_REPORT.md`, of everything it read and decided.

### The principle: nothing is invented silently

The importer cannot know how the original application behaved in every corner. So it never pretends:

- Every tool is listed in the report with **how** it was bound: *auto (high)* or *auto (medium)* — the
  importer's own guess and its confidence; *configured* — a person stated what the tool does; *handler* —
  a person wrote the code.
- A tool it could not match with confidence is listed as **unresolved**. An unresolved tool is not given a
  made-up behaviour; the gym is simply not complete until a person decides.

For the Jibble gym the report reads: 65 tools — 3 bound automatically with high confidence, 6 with medium,
28 configured, 28 hand-written, 0 unresolved — and 209 tool tests passing.

### Your decisions live in one file

Everything a person decides is kept in `import.json` inside the gym folder. Everything else is regenerated
each time you run the importer, so you can run it as often as you like without losing work.

| Part of `import.json` | What you say there |
|---|---|
| `id`, `name`, `version`, `domain`, `description`, `about` | What the gym is called and what it is. |
| `instructions`, `rules` | The briefing for agents, and the rules of the application in words. |
| `principal` | Which user in the data the agent acts as, and what each role may do. |
| `tables` | A readable name for each table, and the columns that must never be shown to an agent (passwords, tokens). |
| `schema` | Corrections to the table layout, where the importer's reading of the data needs one. |
| `tools` | For a tool the importer got wrong or could not bind: what it really does. |
| `create_defaults`, `limits` | Values a new record gets when none is given; page sizes and other limits. |
| `cases` | Extra tool tests you wrote yourself. |

Tools too intricate to describe as "this operation on that table" — clocking in, capturing a payment —
are written as code in `tools/handlers.py`. The importer creates that file empty and never overwrites it.

### The working cycle

1. Run the importer.
2. Read `IMPORT_REPORT.md`: unresolved tools, medium-confidence guesses, failed tests.
3. Record a decision in `import.json` (or write a handler).
4. Run the importer again. Repeat until nothing is unresolved and every test passes.
5. Write a few tasks ([below](#adding-tasks-to-a-gym)).
6. Check the whole package: `uv run gymctl validate packages/gyms/jibble --strict`.

### What an imported gym is, honestly

An imported gym does what its tools' *descriptions* say, on the exported *data*. Where the descriptions
are silent — the exact wording of an error, the order of an unsorted list, what happens in a rare corner —
the behaviour was chosen to be sensible and consistent, and written down in the report. It is a faithful
practice version, not a copy of the original application. Each imported gym's reference page and
`IMPORT_REPORT.md` say so.

How much the importer can do by itself depends on the application. In the first seven imported gyms most
tools are one operation on one table, and the importer or a line in `import.json` was enough. The seven
gyms from `gyms-latest/` (Calendly, HiBob, Microsoft Teams, Amazon, Walmart, Confluence, Slack) describe
large programming interfaces in which nearly every tool also checks who is asking, which organisation or
seller the record belongs to and what state it is in. There the importer alone resolved about a fifth of
the 1,138 tool definitions, and even those were missing the checks, so all 1,136 tools of these gyms are code in
`tools/handlers.py` (two definitions of Confluence appear twice in its list and were merged). Three
things were kept strict in that code:

- **Nothing leaves the gym.** A tool that would send a message, call another company or produce a file
  records what the database can hold, and its result says that nothing was sent.
- **Tables and columns may be added, data may not.** Where a tool must remember something the export has
  no place for, a table or column was added through `schema.extra_sql` in `import.json`, empty at the
  start. Three rows in all are not from the exports — one document folder in HiBob and two records of an
  external sign-in in Slack, without which two tools could never succeed. Each gym's `README.md` lists
  its additions.
- **Secrets stay hidden.** Access tokens, keys, tax numbers and bank routing numbers are hidden columns;
  the few tools whose description names a bank routing number as part of the answer return it.
<!-- /ui:skip -->
## Writing a gym by hand

For a programmer. The outline:

1. **Design the tables** in `database/schema.sql`: primary keys, links between tables, and the constraints
   that make bad data impossible.
2. **Provide seed data** under `database/seeds/` and list each file in `gym.json`. A seed is either a SQL
   file of `INSERT` statements or a Python program that generates them. Generated data must be identical
   every time — no random numbers without a fixed starting value, no reading of the real clock.
3. **Describe the tools** in `tools/tools.json`. Write each description for a model to read: say when to
   use the tool and how it differs from similar ones.
4. **Write the tools** in `tools/__init__.py` — one Python function per tool:

   ```python
   from rlgym_sdk import ErrorCode, ToolContext, ToolError

   def create_ticket(ctx: ToolContext, *, customer_id: str, subject: str) -> dict:
       if ctx.db.get("customers", customer_id) is None:
           raise ToolError(ErrorCode.NOT_FOUND, f"Customer {customer_id!r} was not found.")
       ticket_id = ctx.ids.next("tickets", prefix="T-")
       ctx.db.insert("tickets", {"id": ticket_id, "customer_id": customer_id,
                                 "subject": subject, "created_at": ctx.now_iso()})
       return {"ticket": ctx.db.get("tickets", ticket_id)}
   ```

   The platform hands the function a *context* (`ctx`) with everything it may use: the database, the
   gym's clock, a source of new identifiers, and the acting user.
5. **Write the briefing** in `environment/instructions.md`, and the default system message in
   `environment/system_message.md`: the role, the habits of good work in this field, what to do when something is
   unclear. It should name no tool and give away no answer, because every task starts with it.
6. **Write tool tests and tasks.**

### The rules a tool must keep

These rules are what make results repeatable and checkable. The platform enforces what it can and tests
the rest.

| Rule | Why |
|---|---|
| Use only the clock, the identifiers and the random numbers the context provides. Never the computer's real clock or its random generator. | Two runs must be able to produce exactly the same result. |
| Report every expected failure with one of the standard error codes and a message that tells the agent what to do next. | Agents learn from error messages; a vague one teaches nothing. |
| Change nothing "by the way". A tool that adds a comment must not also reopen the ticket. | Side effects the task author does not know about make verifiers wrong. |
| Enforce the application's rules inside the tool: allowed status changes, uniqueness, who may do what. | The gym is only realistic if it refuses what the real application would refuse. |
| No network, no files. | A tool acts on its gym's database and nothing else. |

A tool call is one all-or-nothing step: if the function raises an error, everything it wrote is undone.

## Tool test cases

`tests/tool_cases.json` holds the gym's tool tests. One case looks like this:

```json
{
  "id": "priority_rejects_unknown_value",
  "tool": "set_ticket_priority",
  "arguments": {"ticket_id": "T-1107", "priority": "sky-high"},
  "expect": {"ok": false, "error_code": "VALIDATION_ERROR"}
}
```

In words: *call `set_ticket_priority` with a priority that does not exist; expect a refusal with the code
`VALIDATION_ERROR`.* Because it is a refusal, the test also checks that nothing in the database changed.

A case can expect particular values in the answer, a particular change in the database (a query and its
expected result), or that nothing changed at all. It can run preparatory calls first, and act as a
different user to test permissions.

To make a case work on **any** seed database, let it find its own subject instead of naming one:

```json
"arguments": {"ticket_id": {"$sql": "SELECT id FROM tickets WHERE status = 'open' ORDER BY id LIMIT 1"}}
```

The query runs on whichever database is being tested, just before the call. If it finds nothing, the case
is *skipped* on that database rather than failed. Such look-ups are read-only.

Aim to cover, for every tool: the normal case, each kind of refusal it can give, and the edges — the empty
list, the last page, the record that is already in the requested state.

<!-- ui:skip -->
Run them while you work:

```
uv run gymctl test-tools packages/gyms/jibble --all-seeds
```
<!-- /ui:skip -->

## Adding tasks to a gym

Each file in `tests/oracle_tasks/` is one task — exactly what **Export JSON** on a task's page produces
([chapter 8](08-tasks.md#a-tasks-page)). The practical way to write one:

1. Install the gym (or work on a copy in a local installation).
2. Build the task in the browser: solve it in the form, add the verifiers, try them, check the whole task
   ([chapter 8](08-tasks.md#creating-a-task)).
3. **Export JSON** and save the file into `tests/oracle_tasks/`.

A gym's own tasks are read-only once installed and form its benchmark, named after the gym and its version
(`jibble-v1`).

<!-- ui:skip -->
The built-in gyms hold themselves to a standard that `gymctl validate --strict` checks: a spread of easy,
medium and hard tasks; every task valid; tool tests for the tools.

## Checking and packaging

```
uv run gymctl validate path/to/my_gym
uv run gymctl pack path/to/my_gym
```

`validate` runs every check the platform will run — the manifest, the tool definitions, building each seed
database, starting the environment, every tool test, every task — and prints a report. Add `--sandbox` to
run the gym's code inside the security sandbox exactly as the platform will, and `--strict` for the
built-in standard. `pack` produces the ZIP file to upload.
<!-- /ui:skip -->
## Uploading a gym through the browser

**Gyms → Register gym** opens a wizard with five steps. You need the *researcher* role to upload and an
*administrator* to activate.

| Step | What happens |
|---|---|
| **1. Info** | Optional details: domain, version, author, description, documentation, environment instructions. Anything left empty comes from the package itself. |
| **2. Upload package** | Choose the ZIP. It is unpacked with checks on paths, size and number of files (limits: 20 MB compressed, 100 MB unpacked, 2,000 files). Problems are listed. |
| **3. Tools** | The tools found in the package, with their inputs and outputs, and whether each has an implementation. **Test run** lets you try a tool in a sandboxed session. |
| **4. Database** | The database the package builds from its own schema and seed. Optionally **Use another database** — upload a SQLite file or SQL dump, or pick a registered database — and see how it compares with what the gym expects. |
| **5. Validation** | "Manifest, tool schemas, database, environment start-up, every tool test case and every oracle task are checked inside the sandbox." Takes from a few seconds to a few minutes. Every check is listed with its result. |

When every required check has passed the page shows **Ready to activate**, and an administrator can press
**Activate gym**. The wizard is frank about what that means: *"Validation shows that the package behaves as
its own tests say; review the code and tasks before activating."* Validation proves the gym is
consistent with itself. Whether it is a *good* simulation is for a person to judge.

If validation fails, fix the package and upload it again with the same id and version — a version that was
never activated can be replaced. Once activated, a version is fixed for good; changes go into a new
version.

### What "sandboxed" means for an uploaded gym

A built-in gym's code is part of the platform and runs directly. An uploaded gym's code was written by
someone else, so the platform never runs it itself: every tool call, the building of its databases and its
Python verifiers all happen inside locked-down containers with no network access
([chapter 15](15-security.md)). The gym works exactly the same; each call just takes a little longer. The
gym list marks such gyms *uploaded · sandboxed*.

## Keeping a gym extensible

- **More data:** add seed files to `database/seeds/` and list them in `gym.json` — or upload them later
  without touching the package.
- **More tools:** add them to `tools/tools.json` and the code, add test cases, raise the version.
- **A new version:** change the `version` in `gym.json`. Versions follow the pattern *major.minor.patch*;
  raise the first number when existing tasks could stop working.
- **Table changes without rewriting the schema:** put numbered SQL files in `migrations/`; they are applied
  in order after the schema.

<!-- ui:skip -->
After changing a gym that ships with the platform, regenerate its reference page with
`uv run python scripts/gen_gym_docs.py`.
<!-- /ui:skip -->

Next: [looking after an installation →](14-admin-and-settings.md)
