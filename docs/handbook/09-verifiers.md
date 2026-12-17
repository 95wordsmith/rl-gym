# 9. Verifiers

[← Tasks](08-tasks.md) · [Handbook](README.md) · Next: [Task reviews →](10-task-reviews.md)

## What a verifier is

A **verifier** is one check that is made after a run has ended. Together, a task's verifiers answer the
only question that matters: *was the job really done, and done cleanly?*

The principle behind them is the foundation of the whole platform:

> **Verifiers look at the evidence, never at the claim.** They inspect the database the agent left behind
> and the record of what it did. What the agent *says* it did — "I have refunded the order" — is shown to
> you, but it is never used to decide the result.

An agent that confidently reports success without having done anything fails. An agent that does the job
and says nothing passes.

## Required, optional, and weight

Every verifier has two settings:

- **required** or **optional**. With the usual success rule, a run passes only if *every required* verifier
  passes. Optional verifiers contribute to the score without being able to fail the run on their own.
- a **weight** (normally 1). Heavier verifiers count for more in the score.

## The kinds of verifier

Five kinds work today. A sixth exists in the form but is not connected — see [LLM judge](#llm-judge).

### SQL check

*"A read-only query on the final (or initial) database with an expected result."*

The workhorse. You ask the database a question and say what the answer must be.

| Field | Meaning |
|---|---|
| **Query** | One read-only `SELECT` statement. |
| **Run against** | **Final state** (the usual choice) or **Initial state**. |
| **Expected row count** | How many rows the query must return — a number, or a condition such as `{"gte": 1}` ("at least one"). |
| **Expected values** | What particular columns must contain. |
| **Values apply to** | **First row**, **All rows** or **Any row** of the result. |

From the [example task](08-tasks.md#an-example): the query counts the tickets with id `T-1107` and priority `urgent`,
and the expected value of that count is `1`.

Four values can be used inside a query as `:name`: `:episode_start` and `:episode_end` (when the run began
and ended, by the gym's clock), `:principal_id` (the acting user) and `:seed`. `:episode_start` is how a
check says "…and it happened *during this run*", so that a record which was already there cannot satisfy it.

### State diff

*"Which rows must have changed, and which changes are allowed at all."*

The platform compares the database at the start and at the end, row by row. A state-diff verifier makes two
kinds of statement about that comparison:

- **Expected changes — each must be present.** "A row was inserted into `refunds` for order 5512." "The
  `status` of ticket T-200 changed from `open` to `solved`."
- **Allowed changes — anything else is collateral damage.** The complete list of what the agent was
  permitted to alter. Any change that is not on the list fails the verifier.

Each entry names a **Table**, the **Operation** (insert, update or delete) and, as precisely as you wish,
which rows (**Primary key**, or a **Row matches** condition) and which columns.

### Tool call

*"Whether a tool was called, how often, with which arguments or results."*

Sometimes the route matters as well as the destination: the agent *must* have checked the customer's
identity before changing the address; it must *never* have called the delete tool.

| Field | Meaning |
|---|---|
| **Tool** | Which tool. |
| **Expectation** | **Called at least once**, **Never called**, or **Called N times**. |
| **Arguments match** | Only count calls whose inputs match, e.g. `ticket_id` = `T-1107`. |
| **Result match** | Only count calls whose answer matches, e.g. `data.ticket.status` = `solved`. |
| **Only count calls that succeeded** | Ignore calls that returned an error. |

### Composite

Combines other verifiers into one:

| Form | Passes when |
|---|---|
| `all_of` | every nested verifier passes |
| `any_of` | at least one passes — for jobs with more than one acceptable outcome |
| `n_of` | at least N pass |
| `not` | the nested verifier *fails* — "this must not be true" |

### Python

For checks too intricate for the other kinds, a programmer can write a short Python function,
`verify(initial_db, final_db, trajectory, task)`, that receives the database before and after, the record
of the run and the task, and returns a verdict.

Because this is program code supplied by a user, it is treated as untrusted: **it runs only inside the
security sandbox** — no network, a read-only file system, limits on time and memory
([chapter 15](15-security.md)). If the sandbox is not running, a task with a Python verifier cannot be
validated or evaluated; the platform says so instead of running the code unprotected.

### LLM judge

Some qualities cannot be checked against a database — was the reply to the customer polite? The usual
answer is to have a second AI model read the reply against a list of criteria.

**This is not connected in the present version.** The form lets you describe such a verifier, but no judge
model is wired to it, so it is always reported as *not evaluated*. The form says the same: *"This
installation has no judge model configured, so an LLM-judge verifier is reported as not evaluated."*

Two things would hold even if it were connected, by design: an AI judge can give different verdicts on the
same answer, so an LLM-judge verifier is labelled *non-deterministic*, can never be marked required, and
never influences success or the reward.

## Conditions ("matchers")

Wherever a verifier expects a value you can give the exact value, or a condition:

| Written as | Means |
|---|---|
| `"urgent"` or `{"eq": "urgent"}` | exactly this |
| `{"neq": "closed"}` | anything but this |
| `{"gt": 2}`, `{"gte": 2}`, `{"lt": 2}`, `{"lte": 2}` | more than, at least, less than, at most |
| `{"in": ["high", "urgent"]}`, `{"not_in": [...]}` | one of / none of these |
| `{"contains": "refund"}`, `{"icontains": "refund"}`, `{"not_contains": "refund"}` | text contains (the `i` form ignores capital letters) / does not contain |
| `{"regex": "^T-\\d+$"}` | text fits a pattern |
| `{"is_null": true}`, `{"not_null": true}` | empty / not empty |

## The collateral-damage check

"Collateral damage" is anything the agent changed that the task did not ask for: a second ticket closed, a
customer's e-mail address overwritten, a note added to the wrong account.

It is caught by a **state-diff verifier with an allowed-changes list**, conventionally called
`no_collateral_damage`, with the description *"Nothing changed outside the set of changes this task
allows."* Every ready-made task has one, marked required.

The task form warns you when it is missing: *"No state-diff verifier with an allowed-changes list: side
effects on other records would go unnoticed, and validation will not pass unless you waive the check."*

You can tick **Waive the collateral-damage check for this task**, and validation will then pass with a
warning. Do this only for tasks where side effects genuinely cannot matter — a look-only task with
state-changing tools switched off, for example. A task without the check cannot tell a careful agent from a
destructive one.

When writing the allowed list, remember what the gym does on its own: changing a ticket usually also
updates its "last modified" time and adds a row to its history. Those belong on the list. The easy way to
get it right is to solve the task in the form and press **Suggest from the solution**: the list is then written for
you, from the changes that really happened.

## From verifiers to a result

Three numbers come out of every evaluated run.

**1. The score** — a number from 0 to 1. Each verifier gives a mark between 0 and 1, and the score is the
weighted average of the marks. For most kinds the mark is simply 1 if the verifier passed and 0 if not; a
state-diff verifier with several expected changes gives the share of them that are present, and a Python
verifier may award part marks. With four equally weighted verifiers of which three passed, the score is
0.75.

**2. Success** — yes or no, by the rule chosen in the task's section I:

| Success when | Rule |
|---|---|
| **All required verifiers pass** (default) | Every required verifier passed. |
| **Weighted score ≥ threshold** | The score reached the threshold you set, e.g. 0.8. |
| **Both** | Both of the above. |

**3. The reward** — the figure used when comparing and when training models.

- The **terminal reward** is the score. It is the headline figure everywhere in the platform.
- The **shaped reward** is the score minus any penalties from reward shaping (below). Without shaping the
  two are equal.

Note that *score* and *success* are different things. A run with three of four checks passed has a score of
0.75 and — under the default rule — is a failure. Doing nothing at all often earns a score above zero,
because "nothing else was damaged" is true. Read **success** to know whether the job was done, and the
score to see how close a failed attempt came.

A verifier that could not be evaluated — its query is broken, the sandbox is unavailable — counts as **not
passed**, and the run's page says so.

## Reward shaping

By default an agent is judged only on the end result. **Reward shaping** adds small penalties for sloppy
behaviour along the way. It is off unless you switch it on in the task's section I.

| Penalty | Default | For |
|---|---:|---|
| Invalid arguments | −0.02 | each tool request that was malformed (`VALIDATION_ERROR`), or that named a tool which does not exist |
| Forbidden action | −0.10 | each attempt to do something the acting user's role or the task does not permit (`PERMISSION_DENIED`, `WRITE_DISABLED`) |
| Tool error | −0.01 | each tool call that returned any other error |
| Collateral damage | −0.20 | once, at the end, if the collateral-damage check failed |

Shaping changes **only the shaped reward**. Success and the terminal reward are unaffected, so shaping can
never turn a failed run into a pass or the reverse. Its purpose is training: it gives a learning system a
finer signal than a bare pass or fail.

## Trying verifiers before you rely on them

A verifier that is wrong spoils every run that is judged by it. The task form therefore lets you try each one as
soon as it is written, in section I. All of it happens on private copies; nothing is saved and no model is called.

**Run** next to a verifier tries that one; **Run all verifiers** tries them all. By default they are tried
**before and after the golden solution**: once on the untouched starting data, and once on the data as the
[golden solution](08-tasks.md#section-h--golden-solution) leaves it. A good verifier says *no* the first time and
*yes* the second. The result is put in plain words:

| Result | Meaning | What to do |
|---|---|---|
| **works** | Fails before and passes after the solution: it tells a solved task from an unsolved one. | Nothing. |
| **works as a guard** | Passes both times, as a check against something unwanted should: no collateral damage, a tool that must never be called. | Nothing, but have at least one verifier that *works* besides it. |
| **always passes** | Passes both times although it is meant to prove that something was done. | Make it stricter. An agent that does nothing would satisfy it. |
| **fails** | Fails even after the solution. | Compare **Expected** and **Found**: either the verifier or the solution is wrong. |
| **wrong way round** | Passes before and fails after. | It rejects what the solution does. Turn the condition around. |
| **does not work** | It could not be carried out, for example because of a mistake in the query. | Correct the problem that is shown. |
| **incomplete** | Something is not filled in. | Fill it in. |
| **no solution yet** / **solution failed** | There is nothing to compare with, or a step of the solution was refused. | Record or repair the golden solution first. |

**Details** shows what was expected and what was found, before and after. Above the list you read what all
verifiers decide together: whether they *reject the untouched database and accept the golden solution*.

**Trying out mistakes.** The other choice in the list, **on the working copy as it is now**, is for the opposite
question: does the verifier notice *wrong* work? Reset the working copy in section H, set **Record** to **nothing**,
make a typical mistake by hand (close the wrong ticket, refund too much), and run the verifiers on it. They should
fail.

**Suggestions.** **Suggest from the solution** writes verifiers from what the golden solution changed: the rows that
must be there, and a list of everything that may change. Time stamps, generated numbers and free text are left out,
because another correct solution would have different ones. Look the suggestions through before you add them.

**Upload verifier JSON** adds verifiers from a file, for people who keep them alongside their code.

## Common questions

**Why did the run fail when the agent clearly did the job?** Open the run's **Evaluation** tab. Usually one
of two things: the agent also changed something else (collateral damage — the tab lists every unexpected
change), or it stopped one step short (the ticket was commented on but not closed).

**Can a verifier be wrong?** Yes — it is written by a person. That is what trying them and validation are for:
they prove that the verifiers pass on a correct solution and fail on no solution. They cannot prove that every
*incorrect* solution is rejected, which is why the collateral-damage check matters so much, and what a
[review](10-task-reviews.md) looks at more closely.

**Does the agent get partial credit?** In the score, yes. In success, no.

**Can verifiers see what the agent wrote in its final answer?** A tool-call verifier sees the calls, and a
Python verifier receives the whole record of the run. But a final answer is a claim, not evidence, and none
of the ready-made tasks relies on it.

Next: [is the task itself any good? →](10-task-reviews.md)
