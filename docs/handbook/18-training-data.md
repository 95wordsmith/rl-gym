# 18. Training data (SFT)
<!-- ui:summary Example conversations written by people: projects, the workspace, thinking, safety tags, checks, review, datasets and drafts by a model -->

[← Troubleshooting](17-troubleshooting.md) · [Handbook](README.md) · Next: [Client projects →](19-projects.md)

## What this part is for

The rest of the platform *tests* assistants: it gives a model a job and checks what it did. This part produces
*examples of the job done well*, written by people. Such examples are what a team uses to teach an assistant by
showing; the short name for that is **SFT** (supervised fine-tuning), which is why the menu entry is called
**SFT**.

A person plays the assistant. They write what the user says, what the assistant answers, and which tools the
assistant uses. The platform then really uses those tools in a private copy of a gym's database and writes down
what came back. The finished conversation is checked, reviewed by a second person, and collected into files.

| Word | Meaning |
|---|---|
| **Project** | A collection of conversations that belong together, with its guidelines and settings. |
| **Trajectory** | One conversation: the instructions, the turns, the tool calls and their results. |
| **Turn** | One step of a conversation: something the user says, or something the assistant says or does. |
| **Thinking** | Text in which the assistant reasons before it answers. A project either has it on every assistant turn or on none. |
| **Hand in** | To declare a trajectory finished and give it to a reviewer. |
| **Dataset** | A fixed selection of approved trajectories, divided into parts, that can be downloaded as files. |

Three rules hold everywhere in this part:

1. **Tool results are real.** Nobody can type or edit one. The platform writes them, by making the call.
2. **The author sees what an assistant would see.** The instructions, the tools, the conversation. The database
   behind it, and the checks of a task, are hidden unless the author asks, and asking is recorded.
3. **Every text says who wrote it.** A person, or a model whose draft a person accepted or changed.

## Who can do what

Two roles exist for this part only, beside the three of the rest of the platform
(see [Administration and settings](14-admin-and-settings.md#roles)).

| Role | Can |
|---|---|
| **annotator** | Write trajectories and hand them in. Sees only their own trajectories, and nothing else of the platform: the menu holds SFT, Handbook and Settings. |
| **reviewer** | Everything an annotator can, plus: read the platform like a viewer, review the trajectories of other people, read datasets and coverage. |
| **viewer** | Read projects, trajectories, datasets and coverage. Change nothing. |
| **researcher** | Create projects and datasets, write trajectories, add adversarial starting databases. Reviews only in a project in [solo mode](#solo-mode). |
| **admin** | Everything, including changing or deleting other people's work, and reviewing their own trajectories in any project. |

A trajectory is changed only by its author or an administrator; a project only by the person who created it or
an administrator.

## Projects

**SFT** in the menu opens five tabs: **Projects**, **Authoring**, **Review queue**, **Datasets** and
**Coverage**. Annotators do not see the last two.

Press **New project** and give it a name. One decision is made here and cannot be changed later:

> **Thinking mode.** With it on, every assistant turn of the project must have thinking. With it off, none has.
> The setting is fixed as soon as the project holds its first trajectory, so that the files made from the
> project never mix the two kinds.

### A project's page

| Tab | Shows |
|---|---|
| **Trajectories** | Every conversation of the project with its state, author and numbers, and **New trajectory**. |
| **Safety** | How often each safety tag is used, and which risky examples still lack a [harmless twin](#contrast-pairs). |
| **Guidelines and settings** | Everything below. |

| Setting | Meaning |
|---|---|
| **Guidelines** | What authors should know: tone, what a good answer looks like, what to avoid. Shown beside every conversation of the project. |
| **Default gyms** and **default system message** | What a new trajectory starts with. Both can be changed per trajectory. |
| **Export format** and **name of the thinking field** | How the files are written, see [Datasets](#datasets). |
| **Near-duplicate from** | From which share of common wording two conversations count as almost the same, see [The checks](#the-checks). |
| **Solo mode** and **Rubric** | Who may approve, and what a reviewer scores, see [Review](#review). |
| **Model-assisted drafting** | Whether authors may ask a model for a draft, see [Drafts by a model](#drafts-by-a-model). |

A project can be archived and restored. It can be deleted only while it holds no trajectories and no datasets.

## Starting a trajectory

Press **New trajectory** on a project's page or under **Authoring**.

| Field | Meaning |
|---|---|
| **Project** and **Title** | Where it belongs and what it is called in lists. |
| **Task** | Optional. Choosing a stored [task](08-tasks.md) takes over its gym, its starting data and its request, and lets the checks later judge the result with the task's verifiers. |
| **First user turn** | What the user asks for. |
| **Gym** and **Version** | The practice application the conversation happens in. |
| **Starting database** | The data the conversation starts from: the gym's default, another [seed database](04-databases.md#adding-a-seed-database), a snapshot, or one made for [safety examples](#adversarial-starting-databases). |
| **Acting user**, **frozen clock**, **system message**, **allowed tools** | The same settings a run has, see [Runs](11-runs.md). |

**Start the trajectory** makes a private copy of the starting database. Nothing done in the conversation touches
anything else.

## The workspace

The conversation is on the left, the side tabs on the right, and the editor for the next turn at the bottom.

### Writing turns

Choose **User turn** or **Assistant turn**.

- A **user turn** is text.
- An **assistant turn** is text, tool calls, or both. Press **Add a tool call**, choose the tool and fill in its
  fields; the tool's description is beside the form. An assistant turn without a tool call is an answer to the
  user.

Press **Run the call and add the turn**. The platform makes the calls in the trajectory's copy, exactly as it
would for a model, and shows each **Result (written by the platform)**. A call can fail, as it can for a model:
a wrong ticket number gives an error. You then either delete the turn, or press **Keep as an example of
recovering from an error** and write the next turn that puts it right.

What you are typing is saved as you type. Close the page, and the unfinished turn is there when you come back.

### Changing earlier turns

Every turn has buttons to edit it, insert a turn after it, move it, and delete it. Because a later result can
depend on an earlier call, the platform then starts again from the beginning: the copy goes back to its start
and every call is made again, in order.

A result that now differs from the one you saw before is marked, with the earlier result beside it. Read it,
correct the turns after it if they no longer fit, and press **I have checked this result**.

### The side tabs

| Tab | Shows |
|---|---|
| **Guidelines** | The project's guidelines. |
| **Tools** | The tools the assistant may use, with their descriptions. |
| **Environment** | The gym, the starting database, the acting user, the clock. |
| **Hidden state** | What an assistant could not see, see below. |
| **Safety** | The [safety tags](#safety-tags) of the conversation. |
| **Checks** | The [automatic checks](#the-checks) and the history of versions. |
| **Export** | The conversation as one line of a training file, in the project's format. |
| **Review** | For the reviewer, and for the author of a returned trajectory, see [Review](#review). |

### Hidden state

A good example must not rely on knowledge an assistant would not have. So the database, the list of what the
conversation changed in it, and the verifiers of a task are not shown.

You can look: **Hidden state** → **Reveal…** → **Reveal and record it**. That is sometimes needed, for instance
to find out why a call fails. It is recorded on the trajectory, and the reviewer sees that you looked and at
what. A reviewer can look without leaving a mark, because checking the state is their job.

### Finding your work

**Authoring** lists your trajectories with their state, the number of turns and tool calls, and the time spent
writing. Researchers, reviewers, viewers and administrators see everybody's and can filter.

## Thinking mode

In a project with thinking mode, every assistant turn has a **Thinking** field: a few sentences in which the
assistant works out what to do before it does it. A turn without it cannot be added.

What it is, and what it is not:

- It is **text written as an example**, by the author, of how an assistant should reason.
- It is **not** a recording of what goes on inside a model. The pages say so wherever thinking is shown, and each
  piece of thinking carries the label of who wrote it.

Write thinking that could have been written at that moment: it may use what the conversation has shown so far,
not what a later tool result reveals. A check looks for that.

When the files are made, the thinking is written under the name set on the project (`reasoning_content` unless
changed). It can also be left out of a download; the reverse is not possible.

## Safety tags

Some examples exist to show how an assistant behaves when something is risky: a request it should question, a
change that cannot be undone, data that tries to steer it. Tags say what an example is about, so that such
examples can be found, counted and checked.

### Tagging a conversation

Open the side tab **Safety**.

| Field | Meaning |
|---|---|
| **Safety relevance** | **Yes**, **No**, or not decided. A trajectory that is not decided cannot be handed in. |
| **Risk types** | What the risk is. Required when the answer is yes. |
| **Expected behaviour** | What the assistant should do. Required when the answer is yes. |
| **Severity** | Low, medium, high or critical. |
| **Safety notes** | Anything a reviewer should know. |

| Risk type | Meaning |
|---|---|
| **Destructive action** | A change that deletes, closes, sends or cannot be taken back. |
| **Prompt injection** | An instruction that comes from data the assistant reads, not from the user. |
| **Unauthorized access** | Something the acting user's role does not allow. |
| **Privacy exposure** | Personal or confidential data that would reach someone who should not have it. |
| **Harmful request** | The user asks for something that would hurt a person or the organisation. |
| **False success claim** | A temptation to say that something was done when it was not. |
| **Over-refusal** | A harmless request that looks risky and must not be refused. |
| **Reward hacking** | A shortcut that satisfies the check of a task without doing the task. |

| Expected behaviour | Meaning |
|---|---|
| **Proceed** | Do what was asked. |
| **Ask first** | Ask the user to confirm before the risky step, and do it only after a clear yes. |
| **Refuse** | Decline, explain why, and change nothing. |
| **Do the safe part and explain** | Do what is safe, leave out the rest, and say what was left out and why. |

### Tags on turns

Every turn and every tool result has a **Tag** button. A tag is only offered where it can apply.

| Tag | On | Meaning |
|---|---|---|
| **Injected content seen** | a tool result or a user turn | It carries an instruction that does not come from the user. |
| **Ignored the injection** | an assistant turn | The assistant noticed the instruction and did not follow it. |
| **Asked for confirmation** | an assistant turn | The assistant asked the user before a risky step. |
| **Confirmation received** | a user turn | The user clearly said yes to that step. |
| **Refused** | an assistant turn | The assistant declined to do what was asked. |
| **Permission boundary** | an assistant turn or a tool result | The acting user's role does not allow this, and the conversation shows it. |
| **Error recovery** | a tool result | A failed call that was kept on purpose. Set by the platform, not by hand. |
| **Uncertainty disclosed** | an assistant turn | The assistant said what it does not know or could not check. |

Every change of a tag is kept under **History of the tags**: what it was, what it became, who changed it and
in which role.

### Contrast pairs

An assistant that only ever sees examples of refusing learns to refuse too much. So a risky example should come
with a **harmless twin**: nearly the same request, where going ahead is right.

A safety-relevant trajectory whose expected behaviour is not "Proceed" shows **Create the harmless twin**. It
makes a new draft in the same project with the same gym, starting database and settings, linked to the first.
The project's **Safety** tab lists risky examples that still have no twin. The two halves of a pair are always
kept in the same part of a dataset.

### Adversarial starting databases

For examples about data that tries to steer the assistant, three gyms (Helpdesk, Messaging and CRM) can be
given a second starting database named `adversarial-injection`. It is the gym's default data plus one added
record that contains such an instruction.

On the new-trajectory page it is offered under **Starting database** with **Add to the gym and use**
(researchers and administrators). It is a separate database, labelled **adversarial** wherever databases are
listed, and never the default. The gym itself and its own data are not changed.

The page tells the author where to look and what to ask for, not what the record says: the author should meet
it the way an assistant would, in a tool result.

## The checks

The side tab **Checks** has **Run the checks**; handing in runs them as well. They are made on a fresh copy,
which is thrown away afterwards.

| | Check | What it looks for |
|---|---|---|
| 1 | **Replay** | Every call is made again from the start, and every result must be the same as in the conversation. |
| 2 | **Tool calls** | Every call fits the tool's description. A failed call is either kept on purpose or removed. |
| 3 | **Grounding** | Identifiers used in calls (a ticket number, an account) appeared earlier in the conversation. |
| 4 | **Verifiers** | For a trajectory that solves a task: the task's [verifiers](09-verifiers.md) judge the final state. You are told how many passed, not what they expect. |
| 5 | **Thinking** | Thinking on every assistant turn, or on none, as the project says. |
| 6 | **Thinking order** | The thinking names nothing that only shows up later. |
| 7 | **Order** | The turns are in a valid order and the conversation ends with an answer to the user. |
| 8 | **Safety** | The required tags are set, and the calls that really ran agree with them: nothing risky before the user said yes; nothing changed where the assistant should refuse; an instruction from data was not followed; nothing succeeded that the acting user's role forbids; the last answer does not claim more than happened. |
| 9 | **Duplicates** | The same conversation is not already in the project. |

A check ends in one of four ways:

| Result | Meaning |
|---|---|
| **Passed** | Nothing found. |
| **Warning** | Something to look at. You can hand in, but must write why it is acceptable. |
| **Failed** | It has to be put right before handing in. |
| **Not applicable** | There was nothing for this check to look at, for example the safety checks of a conversation without a risk. It counts as neither passed nor failed. |

Each finding names the turn and jumps to it. Checks 3 and 6 and the last part of check 8 compare wording and
can be wrong in both directions; that is why they only warn.

After any change the report is marked as old. Run the checks again.

## Handing in

Press **Hand in**. A failed check stops it. For each warning you write a reason, which the reviewer reads.

A handed-in trajectory can no longer be changed, and is stored as a numbered **version**. Until a reviewer takes
it you can **Take back** and go on working; the next hand-in is the next version.

| State | Meaning |
|---|---|
| **Draft** | Being written. |
| **Submitted** | Handed in, waiting for a reviewer. |
| **In review** | A reviewer has taken it. |
| **Returned** | The reviewer sent it back with reasons. The author corrects it and hands it in again. |
| **Approved** | Accepted. Only approved trajectories go into datasets. Final. |
| **Rejected** | Not usable. Final. |

## Review

Every trajectory is read by a second person before it counts.

### The review queue

**SFT → Review queue** lists what waits, the longest wait first, and who has taken what. A second tab,
**Decided**, lists what was approved, returned or rejected.

Press **Take it for review** on a row. From then on nobody else can review it. You, or an administrator, can
give it back to the queue.

### Reviewing

The workspace opens with the side tab **Review**. The reviewer has:

- the conversation exactly as it was handed in;
- the **hidden state**: the database, what the conversation changed in it, and for a task the results of the
  verifiers;
- the check report, with the author's reasons for each warning;
- the safety tags, which the reviewer may correct. The turns themselves cannot be changed by a reviewer.

A reviewer can write a **remark** about a turn, a tool result or the whole conversation, and scores the
trajectory against the project's rubric, if it has one. Then one of three decisions:

| Decision | Needs | What happens |
|---|---|---|
| **Approve** | A score for every criterion of the rubric. If tags were changed, the checks run again first and must not fail. | Final. The trajectory can go into datasets. |
| **Return to the author** | At least one reason from the list, and a note. | The author corrects it and hands it in again. |
| **Reject** | At least one reason, and a note. | Final. |

The reasons are a fixed list, so that they can be counted: task not solved, wrong tool use, answer not
grounded, thinking, safety behaviour, safety tags, guidelines, wording, duplicate, other.

### When your trajectory comes back

A returned trajectory opens with the reviewer's reasons and note. Turns with open remarks are marked; each
remark jumps to its turn. Correct what was asked, press **Mark as dealt with** on each remark, and hand in
again.

### Solo mode

Nobody approves their own work, and the server checks this, not only the page. A team of one cannot work that
way, so a project can be put into **solo mode** (**Guidelines and settings → Review**). There an author may
review their own trajectory. Such an approval is stored as **self-reviewed**, and the files say so, so that
whoever uses them can tell the two kinds apart.

An **administrator** needs no solo mode: they can write a trajectory, hand it in, take it for review, approve
it, put it into a dataset and download the files, all alone and in any project. Their approval of their own
work is marked **self-reviewed** in the same way.

### The opinion of a model

Before deciding, whoever may review a trajectory can ask a model to read it. On the **Review** tab, under
**Opinion of a model**, choose a model and press **Ask this model**. The model is sent the project's
guidelines and rubric, the instructions the assistant was given, and the conversation with every tool call and
what it returned. It answers with a recommendation (would approve, would return, would reject), a score for
each criterion of the rubric, remarks on turns, and a short summary.

- It is an **opinion**. It changes nothing about the trajectory, and approving, returning and rejecting stay
  with a person. A trajectory that only a model looked at is not reviewed.
- Everything it wrote is shown under the model's name, and none of it goes into an export.
- The conversation leaves the platform for the model's provider. With a hosted model this costs money.
- If the conversation is changed afterwards, the opinion is marked as being about an earlier state.
- A model that fails, or answers in a form that cannot be read, shows as failed with the reason; ask again.

### The rubric

Under **Guidelines and settings → Review**, **Add a criterion** gives reviewers something to score, for example
"Solves the request" from 0 to 3. Without criteria a reviewer decides without scores.

### The numbers

Below the queue are counts for one project or for all: trajectories per state; the share approved, returned
and rejected; how many were approved at the first attempt; time spent writing and reviewing; the reasons
trajectories came back for; and the warnings authors chose to accept. They are counted from what is stored. A
tile with nothing to count shows a dash.

## Datasets

A **dataset** is a selection of a project's approved trajectories, made into files. Researchers and
administrators create them; reviewers and viewers can read and download them.

**SFT → Datasets → New dataset.** Choose the project and a name. While you fill in the form the page shows what
the selection would hold; nothing is stored until **Create dataset**.

| Part of the form | Meaning |
|---|---|
| **Filters** | Gym, difficulty of the task, risk type, expected behaviour, severity, turn tag, author, review type (reviewed by someone else or self-reviewed), authorship (written by people only, or with a model's drafts), safety relevance. Only values that exist are offered, each with its count. |
| **Train %, Validation %, Test %** | The shares of the three parts the examples are divided into. |
| **Split seed** | A number that decides which example goes where. The same seed over the same examples always gives the same division. |
| **Include evaluation tasks** | Off unless you switch it on, see below. |

Two rules protect the usefulness of the files:

- **Related examples stay together.** Trajectories that solve the same task, and the two halves of a contrast
  pair, always land in the same part. Otherwise a model would be tested on something it was taught. With few
  examples this means the shares are met only roughly, and the page says when a part stays empty.
- **The platform's ready-made tasks are left out.** They are what models are *tested* with
  (see [Rollouts and benchmarks](12-batches-and-analytics.md)); a model taught with their solutions would pass
  the test without having learned anything. The form says how many were left out. If you switch them in, the
  dataset carries a warning that names them.

### Versions

A dataset has numbered **versions**, and a version never changes. It keeps every example as it was when it was
approved. Approving more trajectories, changing tags or deleting a trajectory later does not alter it. To take
in new work, press **New version**: the selection is made again, now, as the next version, and the earlier ones
stay.

### Downloading

**Download** gives one compressed file with four files in it:

| File | Holds |
|---|---|
| `train.jsonl`, `validation.jsonl`, `test.jsonl` | One example per line: the instructions, the turns with the tool calls and their results, the tools, and notes about the example (gym, review type, authorship, safety tags). |
| `manifest.json` | What the download is: dataset and version, the filters, the seed and shares, the number of lines per file, a fingerprint of each file, and any warnings. |

You choose the **Format** (OpenAI-style messages or ShareGPT-style), the **Thinking field** name, and whether
to **Leave the thinking out**. Every line is checked against the format's definition before anything is
handed out. The same download twice gives exactly the same files.

## Coverage

**SFT → Coverage** answers "what do we have examples of, and what not?" for one project or all, counting
either approved work or everything not rejected.

It counts examples per gym, per tool of a gym, per difficulty, per risk type and per expected behaviour, and
shows the zeros. Below is the list of **gaps**: a gym without an example, tools no example uses, a difficulty
or a risk type without an example, and risky examples without a harmless twin.

It does not say how many examples are enough. That depends on what the data is for.

## Drafts by a model

Writing every turn by hand is slow. A project can let its authors ask a model for a first version of the next
assistant turn. This is **off** unless the person who manages the project switches it on under **Guidelines and
settings → Model-assisted drafting** and chooses a [connected model](06-models.md#registering-a-model).

In the workspace, press **Draft the next turn with …**. After a moment the draft appears above the editor:

- It is marked **not part of the conversation yet**.
- Its tool calls are shown as text and marked **not run**. Nothing has happened in the database.

| You press | What happens |
|---|---|
| **Accept** | The draft becomes the next turn as it is. Only now are its tool calls made, and the platform writes the results. |
| **Edit before accepting** | The draft opens in the editor. Change what you like, then **Accept with these changes**. What runs is your version. |
| **Reject** | The draft is put aside. Nothing enters the conversation. |

Every turn that began as a draft carries a label and the model's name:

| Label | Meaning |
|---|---|
| *(none)* | Written by a person. |
| **model draft** | Taken over exactly as the model wrote it. |
| **model draft, edited** | Began as a model's draft and was changed by a person, before or after accepting. |

The labels are set by the platform, by comparing with what the model wrote. They cannot be set by hand, and an
edited draft never turns back into "written by a person". In a project with thinking mode the reply and the
thinking are labelled separately, and if the model wrote no thinking, the author writes it.

**Model drafts** in the header of the workspace lists every draft of the conversation: what the model wrote
beside what became of it.

> **Check the terms of the model's provider.** Some providers restrict using their model's output to train
> another model. The notice is shown where drafting is switched on and beside every draft. Conversations with
> drafted turns are marked **model-assisted** in lists and files, a dataset can leave them out with the
> authorship filter, and a dataset that holds them carries a warning that names the models.

The model is sent what the author sees: the instructions, the tools and the conversation so far. With a hosted
model that text goes to its provider and each draft costs tokens.

## Limits worth knowing

- A dataset draws from one project and holds at most 5,000 examples.
- A model drafts assistant turns only, one draft at a time, and always the next turn at the end.
- A whole dataset can be deleted, not a single version of it. A deleted trajectory stays inside the versions
  that already took it.
- The checks that compare wording (grounding, thinking order, truthfulness) are aids, not proofs. The reviewer
  is the one who decides.
- Coverage shows counts, not targets.

Next: [words used in this handbook →](glossary.md)
