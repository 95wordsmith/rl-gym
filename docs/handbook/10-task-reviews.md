# 10. Task reviews

[← Verifiers](09-verifiers.md) · [Handbook](README.md) · Next: [Runs →](11-runs.md)

## What a review is

A task can be flawed even though everything in it works: the request leaves out something the agent cannot know,
a verifier accepts sloppy work, or another correct way of doing the job would be marked as wrong. Results
measured with such a task say little about a model.

A **review** looks for exactly that. It examines *the task*, not the agent. It is optional, changes nothing, and
can be repeated as often as you like.

It has two parts:

1. **Automatic checks.** The platform tries the task out on private copies of its database and looks for known
   weaknesses. This needs no model and sends nothing anywhere.
2. **The opinion of a model**, if you choose one. It reads the task the way an experienced colleague would and
   says how clear, fair and realistic it is.

### Validation or review?

| | [Validation](08-tasks.md#validation-proving-a-task-is-sound) | Review |
|---|---|---|
| Question | Does the task work? | Is the task good? |
| How | Mechanical proof with the golden solution | The same proof, further checks, and an opinion if you want one |
| Needed for a benchmark | Yes | No |
| Result | Validated or invalid | A verdict with reasons and suggestions |

## Starting a review

Open a saved task and press **Review**. You need the *researcher* role.

| Field | Meaning |
|---|---|
| **Reviewing model** | **None: automatic checks only**, or any connected model. The scripted stand-in has no opinion and is not offered. |
| **Look at a run as well** | Optional, with a model. Choose a finished run, and the review also says whether that run got the verdict it deserved. |
| **Remark for the reviewer** | Optional. Something you want it to pay attention to, for example *"Is the wording natural for a help desk?"* |

The checks take a few seconds. A model takes as long as a long answer takes. You can leave the page; the result
waits under **Reviews**.

You can also start from a finished run: press **Review** there, and that run is already chosen.

> **What is sent to the model.** The request, the system message, the rules of the gym, the tools, the golden
> solution, the verifiers and the results of the automatic checks; with a run, also what the agent did. For a
> hosted model this goes to its provider and costs tokens. Afterwards **What the reviewer was shown** lets you
> read exactly what was sent.

## Reading the result

### The verdict

| Verdict | Meaning |
|---|---|
| **Ready** | Nothing speaks against using this task. |
| **Needs attention** | The task can be used, but look at the points listed first. |
| **Not valid** | A check has proven that results of this task would be wrong. Correct it before you run models. |

The reasons are listed right underneath. Only an automatic check can say **Not valid**, because it can prove it.
A model can only raise doubts.

### The automatic checks

| Check | What it looks for |
|---|---|
| **The golden solution** | |
| A golden solution is recorded | Without one, nobody has shown that the task can be solved. |
| The golden solution solves the task | It is carried out, and every required verifier must accept the result. |
| The result is the same every time | Carried out twice, it must lead to the same data and the same verdicts. |
| The agent can find every record it needs | Identifiers in the solution must appear in the request or be something a tool shows. |
| The limits leave room | An agent needs more steps than the shortest solution. Limits that barely fit it punish careful work. |
| **The verifiers** | |
| The task has verifiers | At least one that decides. |
| Doing nothing does not count as solved | The untouched database must not pass. |
| Unwanted changes are noticed | There is a check against [collateral damage](09-verifiers.md#the-collateral-damage-check). |
| Every verifier does its job | Each one is tried before and after the golden solution. One that fails on the solution, or cannot be carried out, is named. |
| A step that is left out is noticed | The solution is carried out with one step missing, for each step that changes data. If the task still passes, the verifiers do not look at that step. |
| The allowed changes are narrow | A list that allows any change to a whole table lets mistakes through. |
| **The request** | |
| The request does not give away what must be looked up | Values the agent is supposed to find. |
| The request leaves the choice of tools to the agent | A request that names tools tests obedience, not judgement. |
| Nothing is left unfinished | Placeholders such as TODO. |
| No other task asks the same | Two tasks with the same request count the same ability twice. |
| **The runs so far** | |
| Models have tried it | How many runs there are and how they went. A task that every model fails deserves a second look. |
| Runs end by themselves | Many runs that hit a limit point to a limit that is too tight. |
| The verifiers worked in the runs | A verifier that could not be evaluated makes runs fail for no fault of the agent. |

Each check passed, needs a look, failed, or was *not possible* (for example because there is no golden solution
to try). What to do about it is written under **What to do**.

### The opinion of the model

The model gives one to five points for each of eight questions, always with a reason.

| Score | Question |
|---|---|
| **Clear request** | Would a competent person know what is wanted? |
| **Solvable** | Can everything needed be found with the tools that are offered? |
| **Verifiers match the request** | Do they check what was asked, and all of it? |
| **Other correct ways pass** | Would a different but correct solution be accepted? |
| **Wrong work fails** | Would a wrong or half-finished solution be noticed? |
| **Golden solution** | Is it the right way to do it? |
| **Realistic** | Would somebody really ask for this? |
| **Difficulty fits** | Does the stated difficulty match the work? |

Below are its **Suggestions**, marked *important*, *should improve* or *detail*.

**It is an opinion, not a proof.** Models overlook things and sometimes complain about nothing. Read the reasons
and decide for yourself. A larger model usually gives a better review than a small one.

### The judgement about a run

If you included a run, the review also says whether that run got the verdict it deserved, was judged **too
strictly** (the agent did the job but was failed), was judged **too leniently** (it passed although something was
wrong), or whether this is **not clear** — and where the cause lies: with the agent, the request, the verifiers or
the gym. A verdict that was too strict is the most useful finding of all: the verifiers need a correction, and
every other run of this task may be affected.

## The history

The **Reviews** tab of a task keeps every review: who asked for it, when, with which model, and the verdict.
Click one to read it. The task list shows the latest verdict in the column **Review**.

- **Compared with the review before** lists what got better and what got worse. Correct the task, review it
  again, and you see whether it helped.
- If the task or its gym changed after a review, the review is marked: it says nothing about the present
  version any more.
- **The version of the task that was reviewed** is kept with every review.
- **Review again** repeats a review with the same choices. The person who asked for a review (or an
  administrator) can stop it while it is under way, and delete it afterwards.

## Common questions

**Must I review every task?** No. Validation is enough to use a task. A review pays off before you put many runs,
or money, into a task, and whenever results look odd.

**Does the review change my task?** Never. It suggests; you decide.

**Which model should review?** One that is at least as capable as the models you want to test, and preferably not
the one whose run is being judged. The form warns you about that.

**The review failed.** Its page says why: the model could not be reached, or did not hand in a usable answer
within three attempts, which happens with very small models. The automatic checks are kept in either case.

Next: [running a task and reading the result →](11-runs.md)
