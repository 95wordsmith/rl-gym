# 12. Rollouts, benchmarks, dashboard and analytics

[← Runs](11-runs.md) · [Handbook](README.md) · Next: [Building a gym →](13-building-a-gym.md)

A single run tells you what one model did once. To say anything about how *good* a model is, you need many
runs: many tasks, and each task several times. This chapter covers the tools for that.

## The words

| Word | Meaning |
|---|---|
| **Benchmark** | A named set of tasks, used as a standard test. |
| **Rollout** | The act of running a set of tasks with one or more models, several times each. |
| **Batch** | The group of runs a rollout produces. "Rollout" and "batch" are two views of the same thing. |
| **Repeat** | One of several attempts at the same task by the same model. |

## Benchmarks

A benchmark is nothing more than tasks that share a **Benchmark / project** name
([task form, section A](08-tasks.md#section-a--task-info)). Every gym's ready-made tasks form one, named
after the gym: `helpdesk-v1`, `jibble-v1`, `paypal-v1` and so on — nineteen in all.

**Rollouts & Benchmarks** lists them under **Benchmarks**, each with its gyms, number of tasks, mix of
difficulties, and whether all its tasks are validated. **Run** starts a rollout over that benchmark.

To make your own benchmark, give your tasks a common benchmark name.

*"Benchmarks only run when every task in them is validated."* This protects comparisons: a broken task
would lower every model's score for a reason that has nothing to do with the models.

## Starting a rollout

On **Rollouts & Benchmarks**, press **New rollout** (or **Run** next to a benchmark). You need the
*researcher* role.

| Field | Meaning |
|---|---|
| **Name** | Optional, for finding the batch later: *qwen3 vs llama3.2 on helpdesk-v1*. |
| **Benchmark** | Choose one to select all its tasks at once… |
| **Tasks** | …or pick tasks individually. **Filter tasks…** narrows the list; **Select shown** ticks everything visible. Tasks that are not validated are marked and cannot be ticked unless you allow them (below). |
| **Models** | One or more. |
| **Repeats per task and model** | How many times each model attempts each task (up to 50). One repeat tells you *whether* a model can do a task; several tell you *how reliably*. |
| **Concurrency** | How many runs proceed at once. Empty means the installation's default. Lower it if a local model or your provider's rate limit cannot keep up. |
| **Seeds** | **Different seed per repeat** (the task's seed plus the repeat number) or **Same seed for every repeat**. |

The button shows the total before you commit: three models × ten tasks × three repeats is **Start 90
runs**. With hosted models that is 90 runs' worth of cost.

Before you spend money on a large rollout, a [review](10-task-reviews.md) of the tasks is worth its few seconds:
a flawed task wastes every run made with it.

Two cautions built into the dialog:

- **Allow tasks that have not passed validation** carries its own warning: "their results may be
  meaningless".
- Selecting the scripted testing model shows: *"The scripted provider replays each task's oracle solution.
  Its runs are labelled and excluded from statistics by default."*

If no worker is running, the batch is queued and starts when one comes up.

## Reading a batch

Click a batch to open it. The header shows progress and the headline figures: **Success rate**, **Mean
reward**, **Errors**, **Timeouts**, **Mean steps**, **Mean tokens**, **Cost** and **Mean duration**.

**Cancel batch** stops it: runs that have not started are cancelled and not counted; runs already finished
keep their results.

The **Results** tab has four views.

### Task × model

A grid with a row per task and a column per model. *"Each square is one repeat, in order: filled = passed.
Click a square to open that run."* At a glance you see the tasks every model passes, the tasks none does,
and the tasks where a model passes on some attempts and not others.

### Models

One line per model: runs, success rate, mean reward, steps, tokens, cost per run, duration.

Below it, **Consistency across repeats** — see [the next section](#consistency-passk-and-passk).

### Tasks

One line per task with its difficulty and how the models fared on it. A task every model fails may be too
hard — or may be flawed. A task every model passes tells you little.

### Failure breakdown

**Which requirements are failed most** — for each verifier, in how many evaluated runs it did not pass.
This turns "the model fails this task 60% of the time" into "the model does the work but forgets to notify
the customer", which is something you can act on.

**All runs** opens the batch's runs in the runs list.

## Consistency: pass@k and pass^k

A model that solves a task on two attempts out of three is not the same as one that solves it every time.
Two measures capture the difference. Both need a task to have been repeated at least *k* times.

| Measure | Question | In words |
|---|---|---|
| **pass@k** ("pass at k") | If I let the model try *k* times, will it succeed **at least once**? | Capability: *can* it do this? |
| **pass^k** ("pass hat k") | If I let the model try *k* times, will it succeed **every time**? | Reliability: can I *depend* on it? |

An example. A model attempts a task four times and succeeds on three.

- pass@1 = pass^1 = 75%. One attempt succeeds three times in four.
- pass@2 = 100%. Pick any two of the four attempts: at least one is a success, since there is only one
  failure.
- pass^2 = 50%. Pick any two of the four: both are successes in three of the six possible pairs.

As *k* grows, pass@k can only rise and pass^k can only fall. The gap between them is the model's
inconsistency. *"A model whose pass^k falls quickly with k solves tasks only some of the time."* For an
assistant that is to be trusted with real work, pass^k is the figure that matters.

The platform works these out exactly from the runs you have, averaged over tasks. With a single repeat,
only *k* = 1 can be shown.

## Exporting a batch

**Export** on a batch page:

| Choice | Contents | For |
|---|---|---|
| **Runs (CSV)** | One line per run with its figures. | A spreadsheet. |
| **Runs and metrics (JSON)** | The runs and the computed statistics. | Your own analysis programs. |
| **Training data (JSONL)** | The conversations of the runs, in *native*, *openai* or *anthropic* message format. | Training or fine-tuning a model. |

## The dashboard

**Dashboard** is the first page after signing in: the state of the installation at a glance. *"Everything
on this page is computed from runs stored in this installation"* — there are no sample figures; an empty
installation shows empty charts.

Choose the **Time range** — last 7, 30 or 90 days.

| Part | Shows |
|---|---|
| The counters | How many **Gyms**, **Tools**, **Models**, **Tasks** (and how many validated) and **Runs** exist; the **Success rate**, **Failure rate** and **Avg. duration** of finished runs in the period. |
| **Completion rate over time** | Per day, the share of finished runs that passed all required verifiers. |
| **Execution trend** | Runs finished per day, split into **Succeeded**, **Failed verification**, **Error** and **Timed out**. |
| **Performance by gym** / **Performance by model** | Success rate of finished runs. |
| **Score distribution** | How the terminal rewards are spread between 0 and 1. A cluster just below 1 means "nearly right, one check failed". |
| **Recent runs** | The latest runs, updating as they execute. |
| **Agent performance** | A line per model for the period. |
| **Recent gym registrations** | Gyms added lately. |

**Include scripted test runs** is off by default, so the testing-only model does not flatter the figures.

## Analytics

**Analytics** is for questions that go beyond one batch. It works on **every finished run in the
installation**, narrowed by the filters at the top: gym, model, benchmark, difficulty, category.

*"Cancelled runs are never counted; errors and timeouts count as failures."*

| Tab | Question it answers |
|---|---|
| **Models** | Which model is best, and at what cost? A sortable table of quality (success, mean reward), effort (steps, tool calls, tokens), cost (per run and total), duration, errors and timeouts, with a chart of success rate by model. |
| **Same task, different models** | On which tasks do the models differ? A grid of tasks against models, darker meaning a higher success rate. |
| **Gyms** | Is a model good everywhere or only in some applications? *"Read across a row for one model across gyms, down a column for models on one gym."* |
| **Difficulty & category** | Do results fall as tasks get harder? Which kinds of task are weak spots? Includes the score distribution. |
| **Tool usage** | Which tools are used, in how many runs, and how often their calls return an error. A tool with a high error rate is one the models misunderstand — or one whose description could be clearer. |
| **Consistency** | pass@k and pass^k per model, over every task that has been repeated. |
| **Failure breakdown** | *"Which requirements do agents fail most?"* — per verifier, across all tasks. |

**Export** downloads the figures of any of these sections, as CSV (for a spreadsheet) or JSON, for the
filters in force. **Include scripted test runs** adds the testing-only model.

When an installation holds more runs than can be analysed at once, a notice says the figures cover the most
recent ones and suggests narrowing the filters for exact numbers.

## Reading the numbers honestly

- **Small numbers are noisy.** Ten tasks run once each cannot separate a 70% model from an 80% one. Use
  repeats, and more tasks.
- **Compare like with like.** Two models are comparable only on the same tasks, the same gym version and
  the same starting data. A rollout guarantees this; figures gathered at different times may not.
- **Success rate is not the whole story.** Look at cost and duration, at consistency, and at *what* is
  failed.
- **An error is not a failure of the model.** A batch with many errors needs its infrastructure fixed, not
  its model blamed.
- **Easy tasks flatter.** A benchmark every model passes has stopped measuring. Add harder tasks.
- **A benchmark seen is a benchmark learned.** If a model was trained on these very tasks, its score says
  little. A fresh [seed database](04-databases.md#adding-a-seed-database) with different records is a good
  test of whether a model understood or memorised.

Next: [adding a practice application of your own →](13-building-a-gym.md)
