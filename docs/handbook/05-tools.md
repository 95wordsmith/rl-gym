# 5. Tools

[← Databases](04-databases.md) · [Handbook](README.md) · Next: [Models →](06-models.md)

## What a tool is

A **tool** is one action that can be taken in a gym. It is the equivalent of a button or a form in the real
application: *look up a ticket*, *add a comment*, *issue a refund*.

Tools are the **only** way an agent can read or change a gym's data. An agent cannot open the database, and
it cannot do anything a tool does not offer. This is what makes the practice realistic — a human support
agent cannot edit the company's database directly either — and it is what makes the results checkable.

Every tool has:

| Part | What it is | Example (`set_ticket_priority` in the helpdesk gym) |
|---|---|---|
| **Name** | What the agent calls it. | `set_ticket_priority` |
| **Description** | What it does, in a sentence or two. The agent reads this to decide when to use it. | "Change a ticket's priority. The SLA due time is recomputed from the ticket's creation time and the new priority." |
| **Inputs** | The pieces of information it needs, also called *arguments* or *parameters*. Each has a type (text, number, yes/no, one of a fixed list…), and is either required or optional. | `ticket_id` (text, required) and `priority` (one of `low`, `normal`, `high`, `urgent`; required) |
| **Kind** | **Read-only** tools only look. **State-changing** tools alter the data. | State-changing |
| **Permission** | What the acting user must be allowed to do. | `tickets:write` |
| **Output** | What comes back. | The ticket as it is after the change. |

Between them the nineteen gyms have 1,862 tools. The [gym reference](gyms/README.md) lists every one.

## What comes back from a tool

Every tool answers in the same shape, so agents and people always know where to look.

**When it worked:**

```
ok:   true
data: { the ticket, the list, the confirmation… }
```

**When it did not:**

```
ok:    false
error: code:    NOT_FOUND
       message: Ticket 'T-9999' was not found.
       details: { entity: ticket, id: T-9999 }
```

An error is not a crash. It is the gym *answering*: "that cannot be done, and here is why." A good agent
reads the message and tries something sensible. Whether an agent recovers from errors is one of the most
telling things a run shows.

There are exactly eight error codes, the same in every gym:

| Code | Plain meaning | Typical cause |
|---|---|---|
| `VALIDATION_ERROR` | The request itself is malformed. | A required input is missing; a value is not in the allowed list. The message names the input: *"priority: 'sky-high' is not one of ['low', 'normal', 'high', 'urgent']"*. |
| `NOT_FOUND` | The thing asked for does not exist. | A wrong or invented identifier — or a tool name that does not exist, in which case the answer lists the tools that do. |
| `PERMISSION_DENIED` | The acting user is not allowed to do this. | A junior agent trying a manager's action; a tool the task has switched off. |
| `INVALID_TRANSITION` | The step is not allowed from the current state. | Reopening a ticket that is closed for good; shipping a cancelled order. |
| `CONFLICT` | The request clashes with what is already there. | Creating something that exists; editing an archived record. |
| `LIMIT_EXCEEDED` | A business limit would be broken. | Refunding more than was paid; ordering more items than are in stock. |
| `WRITE_DISABLED` | Changes are switched off for this run. | The task was set up as look-only ([chapter 8](08-tasks.md#section-g--execution)). |
| `INTERNAL_ERROR` | The tool itself failed. | A defect in the gym. The platform records it as a gym bug (see below). |

**A failed call changes nothing.** The platform runs every call as one all-or-nothing step. If a tool
reports an error, everything it had begun is undone and the database is exactly as it was before the call —
never half-changed. A read-only tool is additionally run in a mode in which writing is impossible, so a
defect in a "look-up" tool cannot alter data.

### Long lists come in pages

A tool that could return thousands of records returns them a page at a time, with the page number, the page
size and the total alongside the data. To see more, the agent asks for the next page. Such tools are
labelled *paginated*. An agent that reads only the first page and assumes that is everything is making a
classic mistake, and several ready-made tasks are designed to catch it.

An answer is also limited in length (8,000 characters unless the gym sets another figure). One that would be
longer is shortened, and says so in plain words: *"Output truncated… showing 12 of 250 items… Narrow the
query with filters, request a smaller page_size, or fetch a single record by id."*

## Looking tools up

There are two places.

**Gyms → a gym → Tools** shows that gym's tools with full detail, each with a **Try** button.

**Tools → All tools** is a catalogue across every gym. Filter by gym, by kind (**Read and write**,
**Read-only**, **State-changing**), or search names and descriptions. Click a tool to read everything about it,
with a sample call from the gym's own data. **Try it in the Tool Explorer** opens it ready to run.

### The description of a tool

Wherever a tool appears, the same panel explains it: in the catalogue, on the gym's page, in the Tool Explorer
and in the task form. It has four parts.

| Part | What it tells you |
|---|---|
| **Parameters** | Every input in a table: its name, whether it is *required* or *optional*, its type, what it means, the values it accepts (**One of: low, normal, high, urgent**), its limits and what is used when you leave it out. Inputs that consist of several fields can be unfolded. |
| **What it returns** | The fields of a successful answer. |
| **When it refuses** | The error codes this tool can answer with, and the situations that lead to each. |
| **JSON schema** | The same in the exact, machine-readable form a model is given. |

## Trying a tool by hand

The **Tool Explorer** lets you press the buttons yourself. It is the fastest way to understand a gym, to
find out why an agent got stuck, and to prepare a task.

### 1. Create a session

Open **Tools → Tool Explorer** and choose a gym. If you have used this gym before, your latest session opens by
itself; otherwise press **New instance**. An *environment instance* is your
own private copy of the gym's data — "an isolated copy of the gym's database", as the screen puts it.
Nothing you do in it affects anyone else or any run.

| Field | Meaning |
|---|---|
| **Label** | A name so you can find the session again, e.g. *Refund flow experiments*. |
| **Purpose** | **Explore tools** for looking around. **Record an oracle solution** when you intend to turn what you do into a task's golden solution. (The shorter way is to solve the task [in the task form itself](08-tasks.md#section-h--golden-solution).) |
| **Start from** | **The gym's default database**, **Another seed database of this gym**, or **A saved snapshot**. |
| **Seed** | A number that fixes the identifiers the gym invents for new records. The same number gives the same identifiers every time. Leave it empty unless you need to reproduce something exactly. |
| **Context: who the agent acts as** | The user you act as in this session, the role, and the values the tools take from that user. If a tool does not find a record you can see in the database, look here first: in some gyms the tools only reach the records of the acting user's organisation. See [the context](04-databases.md#the-context-who-the-agent-acts-as). |

Press **Create**. The header then shows who you are *acting as*, the context values, and what the session
started from.

### 2. Run a tool

1. Pick a tool from the list on the left (type in **Filter tools…** to narrow it down). Its
   [description](#the-description-of-a-tool) opens above the form; **Hide schema** folds it away.
2. Look at the **Arguments**. They are already filled in with a call that works.
3. Change what you like, and press **Execute**.

**The arguments are ready to use.** The platform looks up values that really exist in your copy of the data,
tries the call out, takes it back, and shows you one that works: *works on this database*. You only have to change
the part you are interested in. (For a gym that somebody uploaded the call is not tried first, because its tools
run in the security sandbox. Its samples are marked *not tried*.)

| Control | What it does |
|---|---|
| The list above the form | Offers other sample calls for the same tool, where there are some. |
| **Fresh sample** | Looks values up again, in the data as it is now. |
| **Clear** | Empties the form. |
| **Edit as JSON** | Shows the same arguments as text, for people who prefer to type. The sample is filled in there too, unknown names and wrong values are marked while you type, and the names of the inputs are suggested. |
| **Run …, then …** | Appears when a tool only makes sense after another one: an order can be captured only after it was created. One press carries out the steps before it, and the arguments are filled in with what they returned. |

Mistakes are named before you press anything: *a required input is missing*, *not one of the allowed values*. You
can execute the call all the same, to see how the tool refuses it.

You then see:

- **Result** — the answer, in the shape described above.
- **State changes by table** — exactly which rows this one call inserted, updated or deleted, with old and
  new values. A read-only tool shows *no state change*. If earlier calls changed something too, a note says how
  many rows differ from the start altogether.
- **Audit events** — the entries the gym wrote to its own activity log, if any.
- **Gym bugs reported by the platform** — normally absent. See [below](#when-the-platform-reports-a-gym-bug).

Try it: in the helpdesk gym, run `get_ticket` with `ticket_id` = `T-1107`, then `set_ticket_priority` with
`priority` = `urgent`. The second call shows one row updated in `tickets` and one row inserted in
`ticket_events` — the ticket changed, and the gym wrote down that it did.

### 3. Look at the whole session

Below the tool panel:

- **Database state** — browse the tables of your private copy as they are now, with a switch to show
  **Only rows changed in this episode**.
- **Changes since reset** — every row that differs from the start, with old and new values.
- **Recorded calls** — the calls you made, in order: tool, status, arguments, and the *environment time* — the
  gym's own clock, which moves one second per call. **Oracle solution from this session** packages the successful
  ones so that a task can use them.

### 4. Tidy up, or not

| Button | Effect |
|---|---|
| **Reset** | Puts the session back to *its own* starting state — the same seed database or snapshot it was created from — and forgets the calls. The quickest way to try again. |
| **Save snapshot** | Freezes the present state as a [snapshot](04-databases.md#snapshots) that tasks can start from. |
| **Delete** | Removes the session: its database copy and its recorded calls. Snapshots saved from it are kept. |

A session you forget about is removed automatically after 72 hours without use (an administrator can change
this period).

## Testing the tools against a database

Every gym ships **test cases** for its tools — 6,691 in total across the nineteen gyms. A test case is a
recipe: *call this tool with these inputs; expect this answer; expect exactly this change in the data*.
Running them answers the question "do this gym's tools really work on this data?" without involving any AI
model.

You will want to run them:

- after [adding a seed database](04-databases.md#adding-a-seed-database), to confirm the tools behave on
  the new data;
- after registering or changing a gym;
- whenever a result looks odd and you want to rule out the gym itself.

### Running the tests

Open **Gyms → a gym → Tool tests**. You need the *researcher* role to run them; anyone can read the results.

1. **Database to test** — the gym's default database, any other seed database, or **Every database** (shown
   when the gym has more than one).
2. **Tools to test** — every tool, or a single one.
3. Press **Run tests**.

A large gym takes a minute or two. For a gym that was uploaded, the tools run inside the security sandbox
([chapter 15](15-security.md)), which takes longer.

### Reading the result

Four numbers summarise the run: **Tools passing**, **Cases passed**, **Cases failed**, **Cases skipped**.
Below them is a line per tool with its own passed / failed / skipped counts. By default only the tools that
need attention are listed; **Show all … tool(s)** lists every one.

Under **Failed cases** each failure is spelled out: which case, which tool, and what was different from the
expectation — for example *"expected error code NOT_FOUND, got ok=True"* or *"state changed although it
must not"*.

| Outcome | Meaning |
|---|---|
| **Passed** | The tool gave the expected answer *and* changed exactly what it should have — nothing more. |
| **Failed** | The answer or the change was different. Either the tool has a defect, or this database lacks something the case relies on. The explanation tells you which. |
| **Skipped** | The case needs a particular kind of record — say, an open ticket assigned to nobody — and this database has none. A skip is not a failure; it means "this case cannot be asked here". |

The line **Last complete run** shows, for each seed database, when all of the gym's tools were last tested
on it and with what result; **View report** opens the stored report. Only *complete* runs are stored. A run
of a single tool is marked *partial run* and shown once, so that a quick check can never be mistaken for a
full one.

### Why the tests can run on any seed database

A test case written as "look up ticket T-1107" would only work on the one database that contains T-1107. So
most cases are written the other way round: *"find an open ticket, whichever it is, and look that one up."*
The case searches the database it is being run on for a suitable record first, then makes the call. That is
why the same cases work on a seed database you uploaded five minutes ago — and why a case is *skipped*
rather than failed when no suitable record exists.

### Nothing is harmed

Each case runs on **its own fresh private copy** of the chosen database. The tests cannot alter a seed
database, a run, or anyone's Tool Explorer session, however many of them change data.

### The same tests elsewhere

The identical cases are used when a gym is **validated** during registration: a gym whose tool tests fail cannot
be activated.
<!-- ui:skip -->
They are also used

- by the project's own automated tests, for the built-in gyms;
- from the **command line**: `test-tools` ([chapter 16](16-command-line.md#testing-tools));
- by `gymctl test-tools`, for someone developing a gym on their own machine
  ([chapter 13](13-building-a-gym.md)).
<!-- /ui:skip -->

Writing test cases for your own gym is covered in [chapter 13](13-building-a-gym.md#tool-test-cases).

## When the platform reports a gym bug

The platform does not trust gyms blindly. On every tool call it checks that the tool kept its promises, and
it records a **gym bug** when one did not:

- the tool crashed instead of answering;
- it used an error code that is not one of the eight;
- its answer does not match the output it declared;
- it claims to return pages but did not say which page or how many records there are.

A gym bug is the gym's fault, not the agent's. When a tool crashes, the agent receives an `INTERNAL_ERROR`
(without the technical detail, which stays in the record). In every case the run notes what happened, so
that a defective gym cannot make a good agent look bad without leaving a trace.

## Common questions

**Can a tool do something outside the gym — send a real e-mail, charge a real card?** No. A tool can only
read and write its gym's database. "Sending an e-mail" in a gym means adding a row to a table of sent
messages, which a verifier can then check.

**Do the imported gyms' tools behave exactly like the real products?** They do what their published
descriptions say, on the published data. The original program code was not available, so finer points of
behaviour were reconstructed — see [chapter 3](03-gyms.md#written-for-the-platform-and-imported--what-is-the-difference).<!-- ui:skip -->
Each imported gym's `IMPORT_REPORT.md` lists the decisions that were made.<!-- /ui:skip -->

**The sample arguments say "refused as it stands".** Then this database has no record the tool could work on, for
example no open dispute to answer. The arguments still have the right shape. Create such a record with another
tool first, or choose another seed database.

**Can I add a tool to an existing gym?** Not to an active version; versions never change. Add it to the
gym's files and register a new version — [chapter 13](13-building-a-gym.md).

**Can an agent be given only some of a gym's tools?** Yes. A task can allow a chosen list, or forbid
particular tools — [chapter 8](08-tasks.md#section-g--execution).

Next: [connecting an AI model →](06-models.md)
