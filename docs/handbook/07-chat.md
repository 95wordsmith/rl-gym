# 7. Chat

[← Models](06-models.md) · [Handbook](README.md) · Next: [Tasks →](08-tasks.md)

## What chat is for

**Chat** is a conversation with a model that works inside a gym. You write what you want, the model uses the
gym's tools, and you see every step it takes. Then you ask the next question, and it goes on from there.

It is a place to play: try out a wording, a system message, another model, other data. Nothing is scored and
no verifier looks at the result. When you have found something worth measuring, turn it into a
[task](08-tasks.md).

| | Chat | Run |
|---|---|---|
| Who speaks | You and the model, as often as you like | One request, then the model works alone |
| How it ends | When you stop writing | When the model is finished or a limit is reached |
| Judged by verifiers | No | Yes |
| Counted in statistics | No | Yes |
| Can be repeated exactly | Not meant to be | Yes |

## Starting a session

A **session** is one conversation together with everything that belongs to it: the model, the instructions, the
gym and a private copy of its database. Open **Chat** in the menu. The form for a new session is shown at once;
from inside another session, press **New session**. You need the *researcher* role.

| Field | What to enter |
|---|---|
| **Model** | Who you talk to. The scripted stand-in is not offered: it can only replay solutions. |
| **Gym** | The application the model works in. |
| **Gym version** | Normally the active one. The session stays with the version it was created with. |
| **Starting database** | The gym's default database, another seed database, a snapshot, a registered database or the final state of a run, as for a [task](08-tasks.md#section-f--initial-state). |
| **System message** | Who the model is and how it should work. The [gym's default](03-gyms.md#the-default-system-message) is filled in; change it as you like. |
| **First message** | What you want. Leave it empty to write it later. **Or take the prompt of a task** copies a task's request. |
| **Name of the session** | Optional. Left empty, it becomes the first line of your first message. |

Press **Create and send** (or **Create session** when there is no message yet).

Three shortcuts fill in the form for you: **Chat** on a gym's page, **Try in chat** on a task's page, which
takes over that task's request, system message, starting database and tools, and **Duplicate** in a session.

### More settings

Fold out **More settings** for the rest. All of it has sensible values already.

| Setting | Meaning |
|---|---|
| **Limits for the answer to one message** | How far the model may go before it has to stop and ask you: 20 steps, 40 tool calls, 15 minutes and 1,000,000 tokens unless you change them. They start anew with every message. |
| **Temperature**, **Max output tokens** | Override the model's own settings for this session. |
| **Context window** | How much the model can read at once. For a model on your own computer, smaller means less memory. Left empty, the model's own value is used; an Ollama model that has none gets 16,384. |
| **Seed**, **Frozen start time** | As in a [task](08-tasks.md#section-g--execution). |
| **Context: who the agent acts as** | The user, role and context values of this conversation. See [the context](04-databases.md#the-context-who-the-agent-acts-as). |
| **Allow tools that change the database** | Switch it off for a conversation that only looks. |
| **Allowed tools** | Offer only some of the gym's tools. A search box finds them by name. More than 128 is more than an OpenAI model accepts ([chapter 6](06-models.md#gyms-with-more-tools-than-a-provider-accepts)). |

> **Large gyms and small models.** A model reads the description of every tool it is offered, in every step. If
> they take up most of its context window, the form warns you and names the numbers. Offer fewer tools, or give
> the model a larger context window.

## Talking

Write in the box at the bottom. **Enter** sends, **Shift + Enter** starts a new line. While the model works you
see its text and each tool it uses; click a tool to see what was asked and what came back.

**Follow-up messages** continue the same conversation. The model remembers what was said, and the database is
as the earlier steps left it. *"Now do the same for the second one"* works.

Under the box a small meter shows how much of the context window is used. The longer the conversation, the
fuller it gets. When it is full the model can no longer answer: start over, or raise the context window in the
settings.

| While or after it answers | |
|---|---|
| **Stop** | Ends the answer after the present step. What was done so far stays. |
| **Continue** | Lets the model go on after it was stopped or reached a limit, without a new message. |
| **Try again** | Asks again after an error, for example when the model's server could not be reached. |

You can leave the page while the model is working. It finishes in the background, and everything is there when
you come back.

## Looking at what happened

A session has six tabs.

| Tab | Shows |
|---|---|
| **Conversation** | The messages and, folded in between, the tools that were used. |
| **Trajectory** | The complete record from start to finish: every message, every tool call with its arguments and result, how long each step took and how many tokens it used. You can narrow it to your messages, the model's replies, tool calls or errors. |
| **Database** | The session's copy of the database as it is now, table by table. |
| **Changes** | Every row that differs from the starting database, with old and new values. |
| **What the model sees** | The instructions, tools and messages exactly as they would be sent next. Look here when a model behaves in a way you cannot explain. |
| **Settings** | Everything from the form above, to look at and to change. |

**Export as JSON**, behind the button with three dots, saves the whole session as a file.

## Changing the settings

Open **Settings**, change what you like and press **Save settings**.

- **In the middle of a conversation** you can change the model, the system message, the tools, the limits and
  the sampling. The next message uses them. This is how you let a second model take over where the first one
  stopped.
- **Another gym, starting database, seed, clock or acting user** is a different world. What was said before
  would no longer be true in it, so the session starts over. You are asked first.

## Starting over

Press **Reset…** and choose what goes back to the beginning. The session itself stays.

| Tick | Effect |
|---|---|
| **Database** | Every change the tools made is undone: the session gets a fresh copy of its starting database. |
| **Conversation** | All messages, the trajectory and the counters are deleted. |
| **Settings** | The model, the system message, the tools and the rest go back to what the session was created with. |

The first two are ticked already: that gives you the same session, as new. If you reset only the database, the
model is not told. It still remembers the changes it made, which can be confusing, or exactly what you want to
try out.

**Delete session**, behind the three dots, removes the session with its messages, its trajectory and its
database copy for good.

## Several sessions

You can have as many sessions as you like. They are listed at the left; click one to switch to it. A session in
which a model is still working shows a turning circle. Text you typed but did not send waits for you until you
come back.

- **Duplicate** makes a new session with the same settings and an untouched database. The conversation is not
  copied. It is the quickest way to ask two models the same question: duplicate, choose the other model, send
  the same message.
- The pencil next to the name renames a session.
- The list shows your own sessions. **Show everyone's sessions** adds the others: anyone with an account can
  read them, but only the person who created a session (or an administrator) can write in it or change it.
  Duplicate someone else's session to go on with its settings.

A session is kept, with its database copy, until somebody deletes it.

## Common questions

**Can the model damage anything?** No. It works on the session's own copy. The gym's databases, tasks, runs and
other sessions are out of its reach.

**Does it cost money?** With a hosted model, yes: every message is sent to the provider together with the whole
conversation so far, so long conversations cost more per message. The line under the message box shows the
tokens used and, if prices are entered for the model, the estimated cost.

**Can I turn a chat into a task?** Not with one button. Create a task for the same gym, copy the request and the
system message, and solve it once by hand in the form ([chapter 8](08-tasks.md#section-h--golden-solution)).

**The answer is very slow.** A model on your own computer first has to be loaded, and reads all tool descriptions
in every step. Offer fewer tools under **More settings**.

Next: [writing a job for an agent →](08-tasks.md)
