# 4. Databases

[← Gyms](03-gyms.md) · [Handbook](README.md) · Next: [Tools →](05-tools.md)

## What a database is

A **database** is an organised store of records. Think of a filing cabinet of spreadsheets:

- each spreadsheet is a **table** — `customers`, `orders`, `tickets`;
- each line in it is a **row** (also called a *record*) — one customer, one order;
- each heading is a **column** — the customer's name, the order's total.

Rows in different tables point at each other: an order row names the customer it belongs to. The platform
knows these links and refuses data that breaks them — an order for a customer who does not exist.

Everything a gym "knows" lives in its database, and everything an agent does ends up as a change to it. That
is why the platform can check an agent's work so strictly: it compares the database before and after.

## Four things that are called "database" here

| Name | What it is | Who can change it |
|---|---|---|
| **Seed database** | A named *starting state* of a gym: the data a run begins with. A gym has one or more. | Nobody during a run. An administrator can rebuild or replace it. |
| **Private copy** | The copy that a single run, chat session, Tool Explorer session or open task form works on. Made fresh from a seed database every time. | The agent (through tools) or you (by trying tools by hand). |
| **Snapshot** | A frozen picture of a database at one moment, kept so it can be inspected, compared or reused. | Nobody. A snapshot never changes. |
| **Registered database** | A database of your own that you uploaded or connected, for use as a starting state or just to look at. | Nobody through the platform; access is read-only. |

The rule that ties them together: **agents only ever touch private copies.** A seed database is the mould,
not the casting.

## Seed databases

Open **Gyms → a gym → Databases**. The table lists every seed database of that gym:

| Column | Meaning |
|---|---|
| **Database** | Its name, its short id, and a `default` label on the one the gym uses when nothing else is asked for. `not built` means the working file has not been prepared yet; it is built the first time it is needed, or when you press **Reset**. |
| **Origin** | *package* — it shipped with the gym. *uploaded* — somebody added it later. |
| **Rows** | How many records it holds, over all tables. |
| **Starts at** | The date and time the gym's clock shows at the start of a run on this data (see [the frozen clock](#the-frozen-clock-and-the-acting-user)). |
| **Agent acts as** | The user in the data whose identity and permissions the agent gets. |
| **Tasks** | How many tasks start from this database by name. |

### Why a gym can have several

Every seed database of a gym has **the same tables and columns** — the same filing cabinet — but different
contents. Because the tools only depend on the layout, every tool and every task works on each of them. That
makes extra databases useful for:

- **a different scenario** — a quiet day against a day with a major outage;
- **a different size** — a handful of records for a quick check, tens of thousands for a hard search;
- **a fairness check** — if a model only succeeds on the data it has seen before, it has memorised rather
  than understood.

Four of the gyms that come with the platform ship more than one:

| Gym | Seed databases |
|---|---|
| [Jibble Time & Attendance](gyms/jibble.md) | three (3,723 · 3,548 · 3,519 records), each seen through a different person's eyes |
| [HR Service Delivery](gyms/hr.md) | three (1,388 · 288 · 1,389 records) |
| [IT Service Management](gyms/itsm.md) | two (6,666 and 23,841 records) |
| [Freshdesk Helpdesk](gyms/freshdesk.md) | two (18,096 and 21,490 records) |

The other eight ship one each, and you can add more to any of them.

### Looking inside one

Press **Browse** on a row. A browser opens underneath with these tabs:

- **Data** — pick a table on the left, page through its rows on the right.
- **Schema & relationships** — the columns of every table, which column identifies a row (*primary key*),
  and which columns point at another table (*foreign key*).
- **SQL console** — for people who know the database question language SQL. It is strictly for reading:
  one `SELECT` or `WITH` statement at a time, at most 500 rows back, and it gives up after 5 seconds. A
  statement that tries to change anything is refused before it runs. Press **Run query** or Ctrl/⌘ + Enter.
- **Views** — only when the gym defines friendlier ways of looking at its data.

**Snapshot this database** saves the seed database's present state as a [snapshot](#snapshots).

### Adding a seed database

You add a seed database by uploading **one file that contains the data**. You never have to describe the
tables: the gym already knows its layout and checks your file against it. You need the *researcher* role.

1. Open **Gyms → the gym → Databases** and press **Add seed database**.
2. Fill in the dialog:

   | Field | What to enter |
   |---|---|
   | **File** | The data. Either a SQL script made of `INSERT` statements (`.sql`), or a SQLite database file (`.sqlite`, `.sqlite3`, `.db`). |
   | **Name** | What people will see wherever a database is chosen, e.g. *Europe office*. |
   | **Short id** | Optional. Letters, digits, `-` and `_`. Worked out from the name when left empty. Tasks refer to the database by this id, so it cannot be changed later. |
   | **Description** | Optional. What is different about this data? |
   | **Start time** | Optional. The date and time the clock shows at the start of a run on this data, e.g. `2026-03-01T09:00:00Z`. Empty means the gym's own start time. |
   | **Acting user** | Optional. Which user in *your* data the agent should act as, written as `table:primary key`, e.g. `users:12`. Empty means the gym's own rule decides. |
   | **Make this the gym's default database** | Tick to make it the default straight away (administrators only — see [below](#choosing-the-default-database)). |

3. Press **Check file**. The platform loads your file into a throwaway copy of the gym's tables and reports
   back. Nothing is stored at this point.
   - If the data fits, you see how many rows each table received, and under **Worth knowing** anything you
     might not have intended — for example *"3 table(s) of the gym are absent from the upload and stay
     empty"*.
   - If it does not fit, you see **This file does not fit the gym's database** with the exact reasons, each
     with the line or the table concerned.
4. Press **Add database**. The same check runs again, the database is built, and it appears in the list.

From that moment the new database can be chosen as the starting data of a [task](08-tasks.md), of a Tool
Explorer session, and of a [tool test](05-tools.md#testing-the-tools-against-a-database).

#### What the check accepts and refuses

| Your file… | Result |
|---|---|
| has rows for only some of the gym's tables | **Accepted.** The other tables stay empty, and you are told which. |
| has tables or columns the gym does not have | **Accepted.** The extras are ignored, and you are told which. |
| leaves out a column | **Accepted** if the column may be empty; refused if the gym requires a value there. |
| has a row pointing at a row that does not exist (an order for an unknown customer) | **Refused**, naming the table and the missing link. |
| has two rows with the same identifier | **Refused.** |
| shares no table at all with the gym | **Refused** — it is data for something else. |
| tries to create, alter or delete tables, or to reach outside the database | **Refused.** A seed file may only add rows. |
| is larger than 200 MB, or takes longer than three minutes to load | **Refused.** |

The last two rows are a safety measure, not a formality. A seed file is treated as untrusted: it is loaded
under a filter that permits adding rows to the gym's own tables and nothing else, so a file cannot alter the
gym, read other files or run commands. An uploaded SQLite file is opened read-only and its rows are copied
across; the file itself is never used as a database. [Chapter 15](15-security.md) has the details.

#### Where do I get a file from?

- **From a spreadsheet or another system:** export it as SQL `INSERT` statements, with the same table and
  column names the gym uses. The gym's reference page ([gym reference](gyms/README.md)) lists every table and
  column, and **Schema & relationships** shows them on screen.<!-- ui:skip -->
- **From an existing seed database:** each gym's own seed files are in its folder under
  `packages/gyms/<gym>/database/seeds/`. Copy one, change the rows, upload the result.
- **From the command line:** `add-seed` does the same as the dialog — see
  [chapter 16](16-command-line.md#seed-databases).<!-- /ui:skip -->

### Choosing the default database

Wherever the platform says **the gym's default database** — a task that does not name a database, a new Tool
Explorer session, a tool test — it means the one carrying the `default` label.

An administrator changes it with **Make default** on another row. Two things then happen:

1. New runs, sessions and tests that ask for "the default" use the new database.
2. **Every task that starts from "the gym's default" is validated again, automatically**, because the proof
   that a task can be solved was made on the old data and says nothing about the new data. While this is in
   progress such a task shows *Validating…*. A task that cannot be solved on the new data — it asks for a
   customer who is not in it — is marked **invalid**, with the reason in its validation report. Tasks that
   name a specific database are not affected.

Switch back at any time with **Make default** on the original row; the tasks are checked once more.

### Resetting a database

**Reset** rebuilds a seed database from scratch: the platform throws away the working file and builds a new
one from the gym's table layout and the seed file. **Reset all** does this for every seed database of the
gym. Both need the *administrator* role.

The confirmation says exactly what happens: *"The database is rebuilt from the gym's schema and the seed
file. Runs and instances that already exist keep their own copies; new ones start from the rebuilt
database."*

Because agents never write to a seed database, a reset is not part of normal use. It is for when you want
certainty, or after something outside the platform went wrong:

- a working file was deleted or damaged on disk;
- you are developing a gym and changed its seed file;
- you simply want to know that the starting data is exactly what the gym ships.

A reset is safe to run at any time, as often as you like. Building the same seed always gives the same
database, record for record. Old runs are unaffected: each run keeps a snapshot of the data it started from.

Most of the time people mean something else by "reset": putting a *private copy* back to how it started. That
needs no administrator and takes a second.

| You want to start over in… | Do this |
|---|---|
| a **Tool Explorer session** | **Tools → Tool Explorer → Reset** ([chapter 5](05-tools.md#trying-a-tool-by-hand)) |
| a **chat session** | **Reset** in the session: only the database, or everything ([chapter 7](07-chat.md#starting-over)) |
| the **task form**, after solving the task by hand | **Reset** in section H ([chapter 8](08-tasks.md#section-h--golden-solution)) |
<!-- ui:skip -->
To rebuild seed databases without the browser, use `reset-gyms` on the
[command line](16-command-line.md#seed-databases).
<!-- /ui:skip -->

### Deleting a seed database

**Delete** (the bin icon, administrators only) removes an *uploaded* seed database: the uploaded file and
the database built from it. Three safeguards apply:

- A database that shipped with the gym cannot be deleted.
- A database that tasks start from cannot be deleted; change or delete those tasks first.
- If you delete the database that is currently the default, the gym goes back to its own default, and the
  tasks that start from "the default" are validated again.

### The frozen clock and the acting user

Two facts travel with every seed database, because a test must give the same result today and next year:

- **The clock.** Inside a gym, time does not follow your computer. A run starts at the seed database's
  **Starts at** moment and moves forward one second for every step the agent takes. "Tickets opened in the
  last 24 hours" therefore always means the same tickets.
- **The acting user.** Tools act on behalf of somebody: *my* open tickets, *my* team's requests. Each seed
  database names the user the agent acts as, and that user's role decides what the agent is allowed to do.
  A task can override this for itself ([chapter 8](08-tasks.md#section-g--execution)).

## Snapshots

A **snapshot** is a frozen copy of a database at one moment. Snapshots are how the platform remembers what
the data looked like, and how you carry a state from one place to another.

They are created:

- **automatically, at the end of every run** — the final state of the run's private copy;
- from a seed database — **Snapshot this database**;
- from a Tool Explorer session — **Save snapshot**;
- from a registered database — **Save as snapshot**.

Open **Databases → Snapshots** to see them. You can filter by gym and by source. Each row shows the label,
the gym, where it came from, the number of tables, a *state hash* and the date.

The **state hash** is a fingerprint worked out from the contents. Two snapshots with the same hash contain
exactly the same data, and the platform then stores that data only once, however many snapshots point at it.

What you can do with a snapshot:

| Action | What it does |
|---|---|
| Click its label | Browse its tables and run read-only queries, exactly as for a seed database. |
| Tick two, then **Compare selected** | Shows a **Snapshot diff**: every row that was *inserted*, *updated* or *deleted* between the first and the second, table by table, with the old and new values. |
| **Restore** | Opens the snapshot as a new Tool Explorer session, so you can continue from that state by hand. The snapshot itself is not changed. |
| Start a task from it | In the task form, **F — Initial state → Saved snapshot** ([chapter 8](08-tasks.md#section-f--initial-state)). |
| **Delete** | Removes the record. The data is kept for as long as a task, a run or another snapshot still refers to the same state. A snapshot that a task starts from cannot be deleted. |

A snapshot marked *data removed* is one whose stored data is no longer on disk — for example because
files were deleted outside the platform. The record stays so that old runs still make sense, but such a
snapshot can no longer be browsed, compared or used as a starting state. The platform's own clean-up never
causes this: it keeps the final state of every run.

A typical use: you want a task that starts in the middle of a situation — a half-processed refund. Open a
Tool Explorer session, carry out the first half by hand, press **Save snapshot**, and choose that snapshot
as the task's starting state.

## Your own databases

**Databases → Databases** has two lists.

**Gym template databases** — one line per gym, with **Browse, query, reset** leading to that gym's
**Databases** tab described above.

**Registered databases** — databases you bring yourself:

| Button | What it does | Role needed |
|---|---|---|
| **Upload SQLite** | Stores a SQLite database file (up to 200 MB). | researcher |
| **Import SQL dump** | Builds a SQLite database from a text file of SQL statements (up to 50 MB). | researcher |
| **Connect PostgreSQL** | Records the address of an existing PostgreSQL server so you can look at it. | administrator |

Click a registered database to browse it. Its page adds:

- **Test connection** — checks that the database can still be opened.
- **Compatibility with a gym** — choose a gym, and the platform answers *"Does this database have the tables
  and columns a gym's tools expect?"*, listing what is missing.
- **Save as snapshot** — makes it available as a starting state.

**Remove** deletes the registration (and an uploaded file). Snapshots already taken from it, and runs that
started from it, keep their data.

### Registered database or seed database — which do I want?

| | Seed database | Registered database |
|---|---|---|
| Belongs to | one gym | nobody in particular |
| Checked against the gym's layout when added | yes, strictly | no — use **Compatibility with a gym** to find out |
| Can be the gym's default | yes | no |
| Can a task start from it | yes — *A named seed database* | yes, if it is SQLite — *Uploaded database* |
| Used by tool tests | yes | no |

If the data is meant for a gym, add it as a **seed database**. Registered databases are for looking at data
you already have, and for one-off experiments.

### About PostgreSQL

A connected PostgreSQL database is **for reading only**: you can browse it, query it and check it against a
gym. It cannot be the data an agent works on. Gym data is always held in SQLite files, because copying a
file is what makes it cheap to give every run its own private, identical starting point.

When you connect one, use a database account that may only read. The platform adds its own protection on
top — it opens the connection read-only and checks every statement — and it stores the address and password
encrypted. They are never sent back to your browser.

## Common questions

**An agent made a mess. How do I clean up?** There is nothing to clean. The mess is in that run's private
copy, which you can inspect on the run's page. The next run starts from a fresh copy.

**Do I have to reset before every run?** No. Every run gets a fresh copy automatically.

**Can two runs disturb each other?** No. Each has its own copy, even when they start from the same seed
database at the same moment.

**I uploaded a seed database and want to change one row.** Seed databases are not edited in place. Change
the file, upload it under a new name, and delete the old one. (This is deliberate: results are only
comparable if the starting data is fixed.)

**How much disk space does all this use?** A private copy is as large as its seed database. The working
copies of finished runs are removed after the retention period — seven days unless an administrator changes
it. The snapshot of each run's final state is kept, and identical states are stored only once. See
[chapter 14](14-admin-and-settings.md#storage-and-clean-up).

Next: [the tools that act on the data →](05-tools.md)
