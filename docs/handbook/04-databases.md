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
  Who that is, and what it lets the tools reach, is the *context* — the next section.

## The context: who the agent acts as

Every tool call is made *as* one user of the gym's database, exactly as in the real application, where
somebody is always signed in. That user, together with a few values taken from the user's record, is the
**context** of a run, a chat, a tool session or a test. It matters more than it looks:

- **It can decide which records exist at all for the tools.** In the IT Service Management gym every
  record belongs to an organisation, and the tools only read and change the records of the acting user's
  organisation. The database holds five organisations; with one context you reach about a fifth of it.
  A record of another organisation is simply "not found".
- **It decides what new records get.** In the HR and Jibble gyms a record a tool creates is stamped with
  the acting user's organisation.
- **It decides what is allowed.** In gyms with roles a tool refuses an action the acting user's role does
  not permit, and some tools only show what that user may see.

### What each gym takes from the acting user

| Gym | Which records the tools can reach | What else depends on the acting user |
|---|---|---|
| **IT Service Management** | Only the records of the acting user's **organisation** (20 of its 24 tables carry one; link tables follow the records they link). | New records get that organisation. Two tools record the acting user as requester or opener. |
| **HR Service Delivery** | Everything. | 21 tools give the records they create the acting user's organisation. Offboarding in bulk skips the acting user's own profile. |
| **Jibble** | Everything. | 9 tools give new records the acting user's organisation. "Who is in" can be limited to *me* or *the people I manage*. A person cannot remove themself. |
| **Freshdesk** | Everything. | The ticket filters "my open tickets" and "tickets I watch" mean the acting user. Notes and edits are written in that user's name. |
| **DoorDash** | Everything can be read. | Some tools need an administrator; a store is changed by an administrator or its owner; a record that belongs to another user is refused. Refunds and cancellations record who did them. |
| **PayPal** | Everything (the data holds one merchant account). | Webhook look-ups need an active application of the acting account. New records name the acting user as creator. |
| **Workday** | Everything. | "My" requests, time off and expenses mean the worker behind the acting user. A worker's records are changed by that worker, an administrator or an HR manager. New analytics buckets belong to the acting user. |
| **Calendly** | Only the acting user's **organisation**. A record of another organisation is refused. | Three roles (owner, admin, user). Ten tools that manage the organisation need an owner or an admin. |
| **HiBob** | Everything (the data holds one company). | Four roles taken from the data's permission groups, from *full admin* to *read only*; a tool refuses what the role does not permit. The default acting user is a service account, not an employee. |
| **Microsoft Teams** | Only the acting user's **organisation** (the data holds ten). Chats are visible to their members; teams and channels to their members and to global administrators. | Four roles. Every tool checks the permission the user holds in the data. Posting needs real membership; a team's settings bind everyone but its owners. |
| **Amazon** | The acting **seller's** own listings, stock, wallet and warehouse orders; another seller's are "not found". An order counts as the seller's when one of its items is one of the seller's listings. Catalogue, reports, feeds and inbound plans name no seller and are shared. | One role. The wallet tools need a marketplace the seller takes part in. |
| **Walmart** | Only the acting **seller's** records; another seller's are "not found". | One role. |
| **Confluence** | The spaces in which the acting user holds a permission, with their content (41 of 50 for the default user). Page restrictions pass down to the pages below; drafts exist only for their author and owner. | What the user's active access token allows, and the permission the user holds in the space. Two roles (site admin, user). |
| **Slack** | Only the **organisation** of the acting user's workspace. Private channels and direct messages are visible to their members only. | Five roles, from *primary owner* to *guest*. The administration tools need an admin or an owner; a guest cannot create, join, invite, remove or archive. Writing needs membership of a channel that is not archived. |
| **Helpdesk** | Tickets of a *restricted* group are visible only to the agents of that group and to administrators. | Four roles, from *light agent* (read, internal comments) to *admin*. |
| **CRM** | A confidential account, with its contacts, is visible to its owner and to roles that may read confidential accounts. | Five roles. Tasks can be assigned to others only with the right permission. |
| **E-commerce** | Draft products are visible only to roles that may edit the catalogue. | Five roles. Refunds record who asked and who decided. |
| **Messaging** | Channels of a workspace are visible to the members of that workspace; private channels to their own members only. | Three roles (guest, member, admin). A guest only sees the channels they are in. |
| **Projects** | Private projects are visible to their members and to administrators. | Four roles, from *stakeholder* to *admin*. |

The platform reads the first three rows from the gym's own description of its tools, so the **Context**
tab of a gym always shows what applies to that gym, including one you built or imported yourself. The
rules of all the other gyms are part of their tools' code; for those the tab shows the roles and
permissions, and this table says the rest.

### The Context tab of a gym

**Gyms → a gym → Context** shows, for the database you choose at the top right:

- **What the tools take from the acting user** — the sentences that apply to this gym.
- One table per **context value**. For IT Service Management: the five organisations, each with its
  name, its identifier, how many users belong to it and how many records the tools can reach in it. The
  one marked *default context* is where everything happens unless you choose otherwise.
- **Roles** — which permissions each role grants (gyms with roles).
- **Default context of this database** — who the agent acts as when nothing else is chosen, the
  organisation that follows from it, and how many records that reaches, for example
  *Tools reach 1,064 of 5,629 records (19%) in 21 tables*. One line says where the default comes from:
  the gym's own default user, the user the database was registered with, a choice made on this page, or —
  when the gym's default user does not exist in this database — a user the gym picked by rule.

An administrator can change the default here: **Change…**, choose, **Save as default**. **Clear the saved
default** goes back to the gym's own choice. Changing the default changes what every task without a
context of its own works on, so those tasks are marked *not validated* and validated again; a task that
was written for records of the old organisation will then fail, and says so.

### Choosing a context

Wherever a gym is put to work, a box titled **Context: who the agent acts as** shows the user, the role,
each context value and how much the tools can reach. **Change…** opens the chooser:

1. **Find the user.** Search by name, e-mail address or identifier, or narrow the list to one
   organisation. Click a row to choose that user. The organisation follows the user.
2. **Role** (gyms with roles) — act in another role than the user's own, for example to see what a tool
   answers when a permission is missing.
3. **Organisation the tools see** (gyms with a context value) — keep the user but work in another
   organisation. The summary then marks the value *not the user's own*.
4. The box at the bottom shows the result before you accept it. **Use this context** applies it; **Back
   to the default of this database** drops your choice.

| Where | What the context applies to |
|---|---|
| **Gyms → a gym → Context** | The default of one database: everything that does not choose for itself. |
| **Tasks → section G** | Every run of that task. |
| **Chat → settings** | That conversation. Changing it starts the conversation on a fresh copy. |
| **SFT → new trajectory** | That trajectory. |
| **Tools → New instance** | That tool session. The header then shows who you act as and the context values. |
| **Gyms → a gym → Tool tests** | That test run. It is shown, but does not replace the database's last complete run. |

The order is always the same: what is chosen in the place itself, then the default saved for the
database, then the user the database was registered with, then the gym's own default user.

A context can only be listed and counted for seed databases. For a snapshot, an uploaded database or the
final state of a run, the box shows two plain fields instead — the user as `table:id` and the role.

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
