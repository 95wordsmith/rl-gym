# 11. Runs

[← Task reviews](10-task-reviews.md) · [Handbook](README.md) · Next: [Rollouts and analytics →](12-batches-and-analytics.md)

## What a run is

A **run** is one attempt by one model at one task. (Researchers also call it an *episode*.) It produces:

- a **trajectory** — the complete record of everything that happened, step by step;
- the **final state** — the database as the agent left it;
- an **evaluation** — the verifiers' verdict.

All three are kept, so a result can always be traced back to exactly what the agent did.

## Starting a run

Open a task and press **Run**. Choose a **Model** and press **Start run**. Optionally enter a **Seed**; left
empty, the task's own seed is used. You need the *researcher* role.

Two things are worth knowing at this moment:

- **The configuration is frozen.** The platform takes a copy of the task, the model's settings, the gym
  version and the starting data, and the run uses that copy. Editing the task or the model afterwards
  changes nothing about this run, and its page will always show exactly what it ran with.
- **A run needs a worker.** Runs are carried out by a background program called a *worker*. The **Workers**
  light at the bottom of the menu shows whether one is running. If none is, the run waits in the queue:
  *"Waiting for a worker. The run starts as soon as a run slot is free; this page updates on its own."*

Choosing the model marked *Scripted (testing only)* replays the task's golden solution instead of calling a
model. The dialog reminds you: *"It checks the pipeline, not a model."*

## Watching a run

The run's page updates live while the run is in progress. Across the top are the figures:

| Figure | Meaning |
|---|---|
| **Result** | Passed or failed, once evaluated. |
| **Reward** | The terminal reward, 0 to 1 ([chapter 9](09-verifiers.md#from-verifiers-to-a-result)). |
| **Elapsed** | Time taken so far. |
| **Step** | Turns used, with the limit. |
| **Tool calls** | Calls made, with the limit. |
| **Tokens** | Text read by the model and written by it. |
| **Estimated cost** | From the prices entered for the model, if any ([chapter 6](06-models.md#tokens-and-cost)). |
| **Seed** | The seed number used. |

### Controlling a run in progress

| Button | Effect |
|---|---|
| **Pause** | Holds the run after its current step. Nothing is lost. |
| **Resume** | Continues a paused run. |
| **Stop & evaluate** | Ends the run now and judges it on what it has done so far. Use it when an agent is clearly going round in circles and you still want the verdict. |
| **Cancel** | Abandons the run. A cancelled run is **not evaluated and is never counted** in any statistic. |

## The tabs

### Trajectory

Everything that happened, in order. Each entry is one of:

| Entry | What it is |
|---|---|
| **System** | The instructions the model was given. |
| **Agent** | Something the model wrote. If the provider supplies a summary of the model's reasoning, it is shown here, labelled as such. |
| **Tool call** | A tool the agent asked for, with its arguments. |
| **Tool result** | The gym's answer, and what the call changed. *no state change* marks a call that altered nothing; *gym bug reported* marks a defect in the gym ([chapter 5](05-tools.md#when-the-platform-reports-a-gym-bug)). |
| **Error** | Something that went wrong — for example a reply the platform could not understand. |

Use the buttons above the list to show **All events**, only **Agent messages**, only **Tool calls and
results**, **Errors** or **System events**, and **Filter events** to search. **Follow new events** keeps the
view scrolled to the latest entry during a live run.

Reading a trajectory is the single most useful thing you can do to understand a model. Look for: Did it
search before acting, or guess? When a tool returned an error, did it read the message? Did it check its
work? Did it stop when it was done?

### Environment state and State diff

**Environment state** is the run's database: browse any table as it is now. **State diff** is the valuable part:
every row inserted, updated or deleted since the start, with old and new values.

After the retention period the run's working database is deleted to save space, and these tabs show the
saved final-state snapshot instead. The information is the same.

### Evaluation

The **Evaluation report**: *"Verifiers check the final database state and the trajectory; the agent's own
claims are never trusted."*

- the **Result**, **Score**, **Terminal reward**, **Shaped reward** and the **Success rule** applied;
- **Verifier results** — every verifier, passed or not, marked *required*, *optional* or
  *non-deterministic*, with what was **Expected** and what was **Actual**;
- **Collateral damage** — *"Changes outside the set this task allows"*, listed row by row;
- **Final answer** — *"What the agent said at the end. Not used as evidence of success."*

If a verifier could not be evaluated, a notice says so; a verifier error counts as not passed.

### Reviews

For a finished run: was the verdict deserved? Press **Review** to have the task and this run examined, with the
opinion of a model if you like. It tells you whether the agent, the request or the verifiers were to blame for a
failure. [Chapter 10](10-task-reviews.md#the-judgement-about-a-run) explains the result.

### Configuration

Exactly what this run ran with: the model and its settings, the gym and its version, the **System message**
"exactly as sent to the model", the **User prompt**, the list of tools the agent was given, and the
**Complete frozen configuration (JSON)**.

## How a run ends

A run stops for one of these reasons, shown on its page:

| Reason | Meaning |
|---|---|
| *final answer* | The agent said it was finished. The normal ending. |
| *max steps* / *max tool calls* / *token limit* | A limit set in the task was reached. |
| *timeout* | The task's time limit ran out. |
| *stopped* | You pressed **Stop & evaluate**. |
| *cancelled* | You pressed **Cancel**. |
| *error* | Something outside the agent failed — see below. |

Except for *cancelled* and *error*, the run is then evaluated: the verifiers judge whatever state it left
behind. An agent that had finished the job but was cut off by a limit before saying so still passes.

That gives each run one of these final states:

| Status | Meaning | Counted in statistics as |
|---|---|---|
| **Succeeded** | Evaluated, and the success rule was met. | a success |
| **Failed** | Evaluated, and it was not. | a failure |
| **Timed out** | Ran out of time. It is still evaluated, and you can see how far it got. | a failure |
| **Error** | The run could not be completed for a reason that is not the agent's doing — the model's provider was unreachable after all retries, the sandbox was down. | a failure, listed separately as an error |
| **Cancelled** | Abandoned by a person. | not counted |

While it is under way a run is **Queued**, **Running** or **Paused**.

An **Error** is not a verdict on the model. If many runs end in error, look at the model's connection and
at the **Workers** and **Sandbox** lights before drawing conclusions.

## Running it again

**Re-run** offers two choices:

| Choice | What it uses | Good for |
|---|---|---|
| **With the exact frozen configuration** | "Same task text, tools, model settings, seed and initial state as this run." | Seeing whether a model gives the same result twice. |
| **With the current configuration** | "The task and model as they are defined now." | Checking whether an edit to the task or the model made a difference. |

## Taking a run out of the platform

**Export** offers:

- **Full record → Run record (JSON)** — everything: configuration, trajectory, evaluation. For archiving
  and for your own analysis.
- **Training example** — the conversation in a form that model-training tools accept, in one of three
  layouts: *native* (the platform's own), *openai* and *anthropic* (the message formats of those two
  providers).

## The list of all runs

**Runs** in the menu lists every run. Filter by **Status**, **Gym**, **Model**, **Difficulty** and
**Result** (passed or failed), search by task name or run id, and sort by newest, oldest, highest reward,
longest or most expensive.

**Scripted runs** decides whether runs of the testing-only model are shown: **Models + scripted** (the
default here, so that nothing is hidden from the list), **Models only**, or **Scripted only**.

**Export training data (JSONL)** downloads the runs matching the present filters as one file, one training
example per line.

## Comparing runs

Tick two to four runs in the list and press **Compare**. The comparison has four parts:

| Part | What it shows |
|---|---|
| **Configuration diff** | Every setting that differs between the runs. Read this first: if two runs differ in model *and* temperature *and* task version, you cannot say which caused the difference in outcome. |
| **Trajectory by step** | The runs side by side, step 1 against step 1, with *differs* where they part ways. This is where you see the moment one model searched and the other guessed. |
| **Verifier results** | Which checks each run passed. |
| **Final state diff** | How the databases they left behind differ, row by row. |

If the runs did not start from the same data, the page warns that differences in the final state "are not
only due to the agents".

## Common questions

**The run is stuck on "queued".** No worker is running, or all are busy. See
[troubleshooting](17-troubleshooting.md#runs).

**The model did the job but the run says failed.** Open **Evaluation**: it names the check that failed and what
it found. If you think the check is wrong, press **Review** and let a model judge the case. See also the questions
at the end of [chapter 9](09-verifiers.md#common-questions).

**Can I see what the model was "thinking"?** Only what its provider chooses to return. Some provide a
summary of the reasoning, which the trajectory shows; the platform never invents one.

**Are runs deleted?** The record of a run — its configuration, trajectory, evaluation and final-state
snapshot — is kept. Only its working database is removed after the retention period
([chapter 14](14-admin-and-settings.md#storage-and-clean-up)).

**Can an outside program drive a gym instead of the platform's own agent loop?** Yes. Programmers can
create an environment, send actions and read the results over the platform's API, which is how an external
training system would use it.<!-- ui:skip --> See the [API reference](../API.md).<!-- /ui:skip -->

Next: [many tasks, many models →](12-batches-and-analytics.md)
