# 8. Tasks

[← Chat](07-chat.md) · [Handbook](README.md) · Next: [Verifiers →](09-verifiers.md)

## What a task is

A **task** is one job for an agent, written down so precisely that a computer can tell whether it was done.
It has three parts:

1. **The request** — what the agent is asked to do, phrased as a person would phrase it.
2. **The setting** — which gym, which starting data, which rules for this job (time allowed, tools
   allowed, who the agent acts as).
3. **The checks** — the [verifiers](09-verifiers.md) that inspect the result and decide pass or fail.

Most tasks also carry a fourth part that the agent never sees: the **golden solution**, a known-correct
sequence of tool calls. Its job is to prove that the task itself is sound. (It is also called the *oracle
solution* or the *reference solution*; all three names mean the same.)

### An example

This task ships with the helpdesk gym:

| Part | Content |
|---|---|
| **Name** | Raise the priority of an outage ticket |
| **Request** | "Ticket T-1107 is about a checkout outage that is hitting all of the customer's users. Raise its priority to urgent." |
| **Setting** | Helpdesk gym, its default database; at most 12 turns, 15 tool calls and 5 minutes. |
| **Check 1** | Ticket T-1107 now has priority *urgent*. |
| **Check 2** | The gym recorded a "priority changed" event for it during this run. |
| **Check 3** | Nothing else changed: only that ticket's priority (and the fields that follow from it) and its own history may differ from the start. |
| **Golden solution** | One call: `set_ticket_priority` with `ticket_id` = `T-1107`, `priority` = `urgent`. |

Check 3 is what makes the difference between "the ticket ended up urgent" and "the job was done properly".
An agent that sets the right ticket to urgent *and* closes three others fails.

The platform comes with 162 ready-made tasks: ten for each of the five gyms written for the platform, and
eight for each of the fourteen imported gyms. Every gym's tasks span three levels — easy, medium, hard.

## The task list

**Tasks** in the menu lists every task. Use the controls above the list to narrow it:

| Control | Narrows by |
|---|---|
| **Search tasks** | Words in the name, description or id. |
| **All gyms** / **Any difficulty** / **Any category** / **Any benchmark** | The obvious. |
| **Any validation** | *Validated*, *Not validated* or *Invalid* — see [validation](#validation-proving-a-task-is-sound). |
| **Model of the last runs** + **Run history** | Tasks that a particular model has passed, failed, errored on or timed out on. Good for "show me everything this model still gets wrong". |
| **Sort** | Recently updated, recently created, name, difficulty. |

Each row shows the task's gym, category, difficulty, benchmark, validation state, the verdict of its latest
[review](10-task-reviews.md), and how its last run went. *built-in* marks a task that shipped with a gym; *never run* speaks for itself.

## A task's page

Click a task. The buttons across the top:

| Button | What it does |
|---|---|
| **Run** | Starts a run: choose a model, optionally a seed number, press **Start run** ([chapter 11](11-runs.md)). |
| **Try in chat** | Opens a [chat session](07-chat.md) with this task's gym, request, system message and starting data, to play with. Nothing is scored. |
| **Validate** | Checks the task again ([below](#validation-proving-a-task-is-sound)). |
| **Review** | Looks for weaknesses in the task, with or without the opinion of a model ([chapter 10](10-task-reviews.md)). |
| **Edit** | Opens the task form. Not available for *built-in* tasks, which are read-only — duplicate one to change it. |
| **Duplicate** | Makes a copy you can change freely. The copy is not validated and not part of any benchmark. |
| **Export JSON** | Downloads the complete definition as a file — for keeping, sharing or putting in a gym package. |
| **Export with proof** | The same definition together with [what validation saw](#the-proof-what-each-step-returned): every golden step with the output its tool returned, and the verdict. Shown once the task has been validated. |
| **Delete** | Removes the task. A task that already has runs is *archived* instead: it leaves the list, but its runs stay readable with their own frozen copy of the task. Built-in tasks cannot be deleted. |

And the tabs:

- **Overview** — the user prompt, the system message, the settings, and the golden solution.
- **Verifiers** — each check, marked *required* or *optional*, with its weight.
- **Validation report** — the result of the last validation, check by check, and below it the golden solution
  as it was replayed: each call, what was sent, and what the tool answered.
- **Reviews** — every [review](10-task-reviews.md) of this task, the latest first.
- **Runs** — every run of this task.
- **Definition (JSON)** — the task exactly as stored.

## Creating a task

Press **New task** (you need the *researcher* role). The form has ten sections, lettered A to J. Only a few
fields are compulsory; everything else has a sensible default.

You never have to leave the form to find out whether the task works. In sections A to G you describe it; then
you **solve it yourself** (H), **try every verifier** (I) and **check the whole task** (J). All of this happens on
private copies of the starting database that you can reset at any time. Nothing is saved until you press a save
button, and no model is called.

The quickest way to a good task is usually **Duplicate** on a similar one.

> **Your work is not lost.** The browser keeps what you typed. If you close the page by accident, the form offers
> **Continue with it** the next time you open it.

### Section A — Task info

| Field | Notes |
|---|---|
| **Name** | Short and specific: *Close the duplicate ticket*. |
| **Category** | A label of your choosing for grouping, e.g. `ticket_triage`. |
| **Description** | For people browsing the list. **The agent never sees it**, so it may give the trick away. |
| **Difficulty** | Easy, Medium or Hard — your judgement; it is used to group results. |
| **Tags** | Free labels, separated by commas. |
| **Benchmark / project** | Optional. Tasks with the same benchmark name form a set that can be run together ([chapter 12](12-batches-and-analytics.md#benchmarks)). |

### Section B — Agent

The model this task is normally run with. It is only a default: any model can be chosen when a run or a
rollout is started. **Test now** checks the model's connection without leaving the form.

### Section C — Gym

The gym the agent works in, and optionally a **Version**. Left empty, the task is tied to the version that
is active at the moment you save. A task always stays with the version it was written for, so that a later
change to the gym cannot silently change what the task means.

### Section D — System message

The standing instructions for the agent — its job description. As soon as you choose a gym, the
[default system message of that gym](03-gyms.md#the-default-system-message) is filled in. It suits most tasks as it
is. If you change it, the form says *edited*, and **Use the gym's default** brings the original back. Your change
concerns only this task.

You do not have to describe the application or list the tools. The platform adds that itself. Press
**Preview assembled instructions** to see "exactly what the model receives at the start of an episode":

1. your system message;
2. *Environment* — the gym's name, the current date and time inside the gym, and the reminder that the
   gym can only be observed and changed through the tools;
3. *Who you are* — the acting user's name, role and team, and the note that permissions are enforced;
4. *Environment instructions* — the gym's own briefing;
5. *Finishing* — how to signal that the work is complete.

The tools themselves are handed to the model separately, with their descriptions and inputs.

**Start from a template** fills the box from a text you saved earlier, and **Save as template** keeps the present
text for reuse in any gym.

### Section E — User task prompt

The request itself, "in natural language, as a user would phrase it".

The most important rule of task writing lives here: **do not put in the request what the agent is supposed
to find out.** If the job is "refund Maria Lopez's latest order", the order number must not be in the
request — finding it is part of the job. Validation looks for this mistake and warns you
([prompt hygiene](#what-validation-checks)).

Equally, say everything the agent *cannot* find out. If the refund should be for one item only, say which.

### Section F — Initial state

The data every run of this task starts from. Each run gets its own private copy.

| Choice | Meaning | Use it when |
|---|---|---|
| **Gym default database** | Whichever seed database is the gym's default at the time of the run. | Nearly always. |
| **A named seed database** | One specific seed database. "The task keeps using this database even when the gym's default changes." | The task depends on particular records. |
| **Saved snapshot** | A [snapshot](04-databases.md#snapshots) of a seed database, a Tool Explorer session or a run. | The task starts in the middle of a situation you prepared. |
| **Uploaded database** | A SQLite database registered under **Databases**. It must contain the tables the gym requires. | One-off experiments with your own data. |
| **Final state of a run** | Wherever an earlier run ended. | Chains of tasks: "now undo what you just did". |

A task on **Gym default database** is validated again automatically whenever an administrator changes the
gym's default ([chapter 4](04-databases.md#choosing-the-default-database)).

### Section G — Execution

**Limits.** A run stops when any one is reached, and is then judged on the state it left behind.

| Field | Default | Meaning |
|---|---:|---|
| **Max steps** | 30 | Turns: the number of times the model may reply. |
| **Max tool calls** | 40 | Total tool calls. One turn can contain several. |
| **Max time (seconds)** | 300 | Wall-clock time for the whole run. Raise it for slow local models or long tasks. |
| **Max tokens** | 100,000 | Total text the model may read and write, in tokens. |

**Model settings for this task.** **Temperature** and **Max output tokens** override the model's own
settings for runs of this task only. Empty means "use the model's setting".

**Repeatability.**

| Field | Meaning |
|---|---|
| **Seed** | A number that fixes the identifiers the gym invents for new records, so two runs create "ticket T-5001" rather than two different numbers. |
| **Frozen start time** | The date and time the gym's clock shows at the start. Empty means the seed database's own start time. |

**When the model's provider has a hiccup.** **Model retries** (2 in a new task) is how many times a failed
request to the provider is repeated before the run is given up as an error; **Retry backoff** is how the
waiting time grows between attempts (**Exponential**: doubling; **Fixed**; **None**). This concerns
network and service errors only — a wrong answer from the model is never retried.

**Who the agent is.**

| Field | Meaning |
|---|---|
| **Context: who the agent acts as** | The user in the gym's data whose identity the agent takes, the role, and the values the tools take from that user — in some gyms this decides which records the tools can reach at all. The box shows the default of the starting database; **Change…** chooses another user, role or organisation for this task. See [the context](04-databases.md#the-context-who-the-agent-acts-as). |

**What the agent may do.**

| Field | Meaning |
|---|---|
| **Allow state-changing tools** | Untick for a look-only task. Tools that would change data then answer `WRITE_DISABLED`. |
| **All tools of the gym** / **Allowed tools** | Either every tool, or only the ones you tick. Fewer tools make a task easier and cheaper. In a large gym, type in the search box to find tools by name; *Add the shown* ticks all it found. A note appears when more than 128 tools are offered, the most an OpenAI model accepts ([chapter 6](06-models.md#gyms-with-more-tools-than-a-provider-accepts)). |
| **Denied tools (hidden from the agent)** | Tools to take away. The agent is not told they exist. |
| **Stop when the agent answers without a tool call** | Ticked (the default): the run ends as soon as the model replies in plain words without asking for a tool; that reply is its final answer. Unticked: the agent must end by calling a special `submit_final_answer` tool, and a plain reply only earns it a reminder. |

### Section H — Golden solution

Here you solve the task yourself, once, by carrying out the tool calls a perfect agent would make. The platform
records them. Validation later repeats them to prove that the task can be solved. The agent never sees them.

1. Press **Open a working copy**. You get a private copy of exactly the database the task starts from, with the
   user, the clock and the tool rules of sections F and G.
2. Under **Perform tool calls**, pick a tool. Its [description](05-tools.md#the-description-of-a-tool) is shown,
   and the arguments are already filled in with values that work. Change them to what the task needs and press
   **Execute and record**.
3. The call appears as a step in the list **Golden solution** at the right. Go on until the job is done.

The tabs **Database** and **Changes** show the working copy at any moment: all its tables, or only the rows that
differ from the start.

**The list of steps** can be changed: open a step to see its arguments and result, edit it, move it up or down,
or remove it. When a step uses something an earlier step returned, such as the number of a ticket that was only
just created, the platform notices it and links the two. The solution then keeps working when the number changes.

**Record** decides which calls become steps: **every successful call**, **only calls that change data**, or
**nothing — just trying things out**. Calls that were refused are never recorded.

| Button | What it does |
|---|---|
| **Reset database** | Puts the working copy back to the untouched starting data. The recorded steps stay. |
| **Replay solution** | Resets the copy and carries out the recorded steps from the beginning. Use it after editing steps. If one is refused, it is marked with the reason. |
| **Clear** | Removes all steps and resets the copy. |

If you change the starting database, the acting user or the tool rules afterwards, a note tells you that the copy
is out of date, and one button opens a new one with the new settings.

People who prefer to write find the steps as text under **Edit as JSON**. The format is a list of calls:

```
[{"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1107", "priority": "urgent"}}]
```

`${steps.0.data.ticket.id}` stands for "the id of the ticket returned by the first call". On the same tab you can
take over the successful calls of a Tool Explorer session, if you did the job there.

The golden solution is one correct way, not the only one. An agent that reaches the same end state by a
different route passes just the same, because the verifiers look at the result, not the route.

### Section I — Verifiers

The checks that decide the result. They have their own chapter, [chapter 9](09-verifiers.md). In this section you

- add, edit, upload and remove verifiers, marking each *required* or *optional* and giving it a weight;
- let the platform write a first draft: **Suggest from the solution** reads off what the golden solution changed
  and proposes matching verifiers, which you look through and add;
- **run** a single verifier, or **Run all verifiers**, before and after the golden solution, and see at once
  whether each one does its job ([how to read the result](09-verifiers.md#trying-verifiers-before-you-rely-on-them));
- choose **Success when**: **All required verifiers pass**, **Weighted score ≥ threshold**, or **Both**;
- switch on **Reward shaping** — small penalties during a run for sloppy behaviour
  ([chapter 9](09-verifiers.md#reward-shaping));
- **Waive the collateral-damage check for this task** — see the warning in
  [chapter 9](09-verifiers.md#the-collateral-damage-check).

### Section J — Check the whole task

**Check everything** carries out the complete [validation](#validation-proving-a-task-is-sound) on what is in the
form right now, without saving. The state is always shown at the bottom of the page: *Not checked yet*, *All checks
passed*, *2 checks failed*, or *Changed since the last check*.

When everything has passed here, the task is ready for a model.

### Saving

| Button | What it does |
|---|---|
| **Save task** | Saves. The task is *not validated* until you validate it. |
| **Save and validate** | Saves and starts validation. |
| **Save and run** | Saves and queues a run with the model chosen in section B (the button is unavailable until one is chosen). |

## Validation: proving a task is sound

A task can be wrong in ways that would poison every result built on it: impossible to solve, already
"solved" before the agent does anything, or giving different verdicts on different days. **Validation**
rules these out mechanically, using the golden solution. No AI model is involved.

You can do it before saving, with **Check everything** in section J of the form. The task counts as *validated*
once it has been validated after saving (**Save and validate**, or **Validate** on its page).

### What validation checks

| Check | Question it answers | If it fails |
|---|---|---|
| **Gym is available** / **Environment can be initialised** | Do the gym and the starting data exist and load? | The task cannot run at all. |
| **Oracle solution is present** | Is there a golden solution to test with? | Add one (section H). |
| **At least one deterministic verifier** | Is there at least one check that a computer decides? | Add one (section I). |
| **Oracle solution reaches terminal reward 1.0** | Played through the real agent machinery, does the golden solution pass every check? | The task is unsolvable as written, or a verifier is wrong. |
| **Verifiers fail on the untouched initial state** | Before anything is done, do the checks say "not solved"? | The task is trivial — an agent that does nothing would pass. |
| **Two oracle runs produce identical final states and verifier results** | Does the same solution give exactly the same outcome twice? | Something in the task or the gym depends on chance or on the real clock. |
| **Collateral-damage check is active** | Would unrelated changes be noticed? | Add a state-diff verifier with a list of allowed changes, or knowingly waive the check. |
| **Tool outputs match their declared schemas** | Did every tool the solution used answer in the shape it promised? | A defect in the gym. |
| **Prompt does not leak values the agent must discover** *(advisory)* | Does the request contain something the golden solution had to look up first? | A warning, not a failure: remove the value from the request if finding it is meant to be part of the job. |

An *advisory* check warns but does not block. All others must pass.

### The states a task can be in

| State | Meaning |
|---|---|
| **Not validated** | Never validated, or changed since. |
| **Validating…** | The checks are running. It usually takes a few seconds. |
| **Validated** | Every required check passed, on the task exactly as it is now. |
| **Invalid** | A required check failed. The **Validation report** tab says which and why. |

### Validation goes out of date on its own

A "validated" verdict belongs to one exact combination of task, gym version and starting data. Change any
of them and the platform no longer shows the task as validated:

- you change the task's definition;
- the gym gets a new version;
- the gym's default seed database is changed, for a task that starts from "the gym default".

In the last two cases the platform validates the affected tasks again by itself. After editing, press
**Validate**.

### The proof: what each step returned

A task stores its golden solution as a list of calls and their inputs, nothing more. That list alone proves
nothing: whether it is right depends on what the tools answer and on how the database ends up. The proof is
the replay. Validation plays the list on a private copy of the starting database, and keeps what happened:

- every call with the inputs that were actually sent (references to earlier results filled in);
- the **output each tool returned**, with a fingerprint of it (very long outputs are cut and say so);
- the fingerprint of the database at the end, the reward, and what each verifier said.

You read this on the **Validation report** tab, and **Export with proof** downloads it together with the task
as one file. The file also says whether the proof is still current: it stops counting once the task, its gym
or its starting database changes, exactly like the validation itself. The outputs are not written into the
task's own definition on purpose: they would be a second copy of facts that live in the database, and would
go stale silently when the data changes.

### Why it matters

- **Benchmarks only run validated tasks.** A benchmark can be run only when every task in it is validated,
  so one broken task cannot distort a comparison.
- You can still **Run** an unvalidated task on its own — that is how you try out a draft — but treat the
  result as a draft too.

The ready-made tasks are validated automatically when the platform starts.

Validation proves that a task *works*. Whether it is a *good* task, clearly worded and fairly judged, is what a
[review](10-task-reviews.md) looks at.

## Writing tasks that measure something

- **Ask for one clear outcome.** "Sort out Maria's order" cannot be checked. "Refund the damaged kettle in
  Maria Lopez's most recent order, to her original payment method" can.
- **Make the agent look things up.** Give names and descriptions, not identifiers.
- **Check the end state, not the wording.** Verifiers should look at records. What the agent *says* it did
  is not evidence.
- **Always guard against side effects.** Keep the collateral-damage check.
- **Do it by hand first.** If you cannot solve your own task in section H of the form, neither can an agent —
  and your steps become the golden solution.
- **Build in a reason to think.** The best tasks contain something a careless agent gets wrong: two
  customers with similar names, a record on the second page of results, a rule that forbids the obvious
  move.
- **Remember the clock is frozen.** "Today" inside a gym is the seed database's start date, not the date on
  your wall.

## Common questions

**Can I change a built-in task?** No — the tasks that ship with a gym are read-only, so that everyone's
results on them stay comparable. **Duplicate** it and change the copy.

**Can the agent see the verifiers or the golden solution?** No. It sees the system message, the request,
the tools and the tool answers. Nothing else.

**Can a task have no golden solution?** It can be saved and run, but it cannot be validated, so it cannot
be part of a benchmark.

**How do I move a task to another installation?** **Export JSON** gives you the definition as a file. It
can be created on the other installation through the API<!-- ui:skip --> ([API reference](../API.md))<!-- /ui:skip -->, or placed in a gym
package so that it ships with the gym ([chapter 13](13-building-a-gym.md#adding-tasks-to-a-gym)).

**Can one task be run on several seed databases?** A task names one starting state. Duplicate it and choose
a different one in section F — provided the records the task mentions exist there. Validation will tell
you.

Next: [the checks that decide the result →](09-verifiers.md)
