# 1. What this platform is

[← Handbook](README.md) · Next: [Getting started →](02-getting-started.md)

## The problem it solves

An AI model that only chats is easy to judge: you read its answer. An AI model that *acts* — one that can
look up a customer, change an order, send a reply — is much harder to judge, because:

- You cannot let it practise on a real company's data.
- "I have refunded the order" is only a sentence. The refund either exists in the records or it does not.
- Doing the right thing is not enough. An assistant that refunds the right order *and* cancels two others
  has failed, even though the thing you asked for was done.
- A model that succeeds once may fail the next time on the very same job.

This platform deals with all four. It is best thought of as a **flight simulator and an examiner for AI
assistants**.

## The main words

You will meet these eight words everywhere in the application. Each has its own chapter.

| Word | In plain terms | Compare it to | Chapter |
|---|---|---|---|
| **Gym** | A practice copy of a business application: its data and its buttons. | The simulator cockpit | [3](03-gyms.md) |
| **Database** | The gym's data — customers, orders, tickets… — arranged in tables, like a workbook with many sheets. | The world outside the cockpit window | [4](04-databases.md) |
| **Tool** | One action the agent may take, such as `search_customers` or `refund_order`. Tools are the *only* way to see or change the data. | A button or lever in the cockpit | [5](05-tools.md) |
| **Model** | The AI being tested, for example a model running on your own computer or one from a provider such as OpenAI, Anthropic or Google. | The trainee pilot | [6](06-models.md) |
| **Agent** | A model at work: reading the request, choosing tools, reacting to what they return. | The pilot flying | [11](11-runs.md) |
| **Task** | One job: the request in ordinary language, where to start from, the limits, and the answer key. | The exam exercise | [8](08-tasks.md) |
| **Verifier** | One check from the answer key, made against the data after the agent has finished. | The examiner's checklist | [9](09-verifiers.md) |
| **Run** | One attempt by one model at one task, recorded from start to finish. | One exam flight, with the black-box recording | [11](11-runs.md) |

Two more words appear once you run many attempts:

- A **rollout** (also called a **batch**) runs a set of tasks with one or more models, several times each.
- A **benchmark** is a named set of tasks, so that different models can be compared on exactly the same exam.

Both are covered in [chapter 12](12-batches-and-analytics.md).

And two ways to look closer, without an exam:

- A **chat session** is a conversation with a model inside a gym. You ask, it uses the tools, you ask again,
  and you see every step. Nothing is scored ([chapter 7](07-chat.md)).
- A **task review** examines the exercise instead of the pupil: is the request clear, can it be solved, do the
  checks judge fairly? ([chapter 10](10-task-reviews.md))

## What happens during a run

Suppose the task is: *"The customer Maria Keller wrote in about a damaged lamp. Refund that item."*

1. **A private copy is made.** The platform copies the gym's database for this run alone. Whatever the agent
   does, it does to the copy. The original is never touched, and two runs can never disturb each other.
2. **The agent is briefed.** The model receives the instructions for the gym (its rules), the request, and
   the list of tools with a description of each.
3. **The agent works in steps.** It asks for a tool — say `search_customers` with the name "Maria Keller".
   The platform checks that the request is well formed and allowed, runs the tool on the private copy, and
   hands back the result. The agent reads it and decides what to do next: look at her orders, find the lamp,
   issue the refund.
4. **Everything is recorded.** Each message, each tool request, each result and each record that changed is
   stored in order. This recording is called the **trajectory**.
5. **The run ends** when the agent says it is finished, or when a limit is reached (too many steps, too much
   time, too many tokens — a token is roughly a word-piece, the unit models are measured and billed in).
6. **The verifiers examine the result.** They look at the private copy: Is there a refund for the lamp? For
   the right amount? Is every *other* record exactly as it was? They do not read the agent's closing message
   as evidence.
7. **You get a verdict**: passed or failed, a score between 0 and 1 called the **reward**, and — if it
   failed — exactly which check failed, what was expected and what was found.

You can watch all of this live, step by step, in the browser.

## Why the results can be trusted

| Principle | What it means | Why it matters |
|---|---|---|
| **Judge the outcome, not the claim** | Success is decided from the final state of the data and the recorded steps. | A model cannot talk its way to a pass. |
| **Check for side effects** | A task states which changes are allowed. Any other change is reported as **collateral damage**, and the check that guards against it fails. | An agent that does the job but breaks something else is caught. |
| **Private copies** | Every run and every experiment works on its own copy of the data. | Runs cannot affect each other, and nothing needs "cleaning up" afterwards. |
| **A frozen clock** | Inside a gym, time starts at a fixed moment and moves forward by a fixed amount with every tool call (one second, in every gym that comes with the platform). It does not follow your computer's clock. | "Overdue since yesterday" means the same thing today and in a year. |
| **Repeatability** | The same starting data, the same settings and the same sequence of actions always give the same result. Identifiers the gym creates (ticket numbers and so on) are predictable too. | A result can be reproduced and checked by someone else. |
| **Tasks are proven before they count** | Each task has a reference solution. The platform replays it and confirms the task can be solved, cannot be passed by doing nothing, and gives the same result twice. | You do not waste time measuring models on a broken exam. |
| **A frozen record** | When a run starts, the exact task text, tool list, model settings and starting data are stored with it. | Editing a task later does not rewrite history. |
| **No pretend results** | The application shows only numbers computed from runs that actually happened in your installation. A built-in testing "model" that simply replays reference solutions is labelled everywhere and left out of the statistics unless you switch it on. | Nothing on the screen is a demo figure. |

## What is included

| | |
|---|---|
| **Gyms** | 19 practice applications with 1,862 tools between them. Five were written for the platform (helpdesk, messaging, customer relationship management, project management, online shop). Fourteen were imported from published tool lists and exported data (IT service desk, HR service desk, Freshdesk-style helpdesk, time tracking, food delivery, payments, HR and finance, meeting scheduling, a second HR system, team chat in the styles of Microsoft Teams and Slack, a team wiki, and two marketplace seller accounts). See the [gym reference](gyms/README.md). |
| **Data** | 18 ready-made starting databases holding about 173,000 records in total. Several gyms have more than one, and you can add your own by uploading a file. |
| **Tasks** | 106 ready-made tasks, each with a reference solution and checks. You can write your own in the browser. |
| **Models** | Connections for models on your own computer (through Ollama), for OpenAI, Anthropic and Google Gemini, and for any service that speaks the OpenAI-style interface. |
| **Checks** | Five working kinds of verifier, from a simple "this record must now say X" to custom program code that runs in a locked-down container. (A sixth kind, grading by another AI model, can be written into a task but is not connected to a grading model in this version — see [chapter 9](09-verifiers.md#llm-judge).) |
| **Chat** | Sessions in which you talk to a model inside any gym, with as many follow-up questions as you like. Each session has its own copy of the data, which you can reset. |
| **Task reviews** | Automatic checks of any task, with the opinion of a model of your choice if you want one, and the history of every review. |
| **Tests of the gyms themselves** | 6,691 test cases that call every tool against its database and confirm it behaves as described. You can run them at any time from the browser<!-- ui:skip --> or the command line<!-- /ui:skip -->. |
| **Measurement** | Live monitoring, side-by-side comparison of runs, success rates, consistency measures, cost and time per model, and exports of the recordings as training data. |
| **Administration** | Accounts with three levels of permission, access keys for scripts, an activity log, storage clean-up. |
| **This handbook** | It is part of the application: **Handbook** in the menu. The book symbol at the top of every page opens the chapter that belongs to that page. |

## What it is not

- **It is not connected to real systems.** The "PayPal" gym does not move money and the "DoorDash" gym does
  not order food. They are simulations with made-up or exported sample data.
- **The imported gyms are reconstructions.** For the fourteen imported gyms the platform had the published
  description of each tool and the data, but not the original application's program code. Each tool was
  rebuilt to do what its description says. Where a description is silent, the rebuilt tool may differ from
  the original. Every imported gym carries a report of the decisions made<!-- ui:skip -->
  (`packages/gyms/<gym>/IMPORT_REPORT.md`)<!-- /ui:skip -->.
- **It does not train models by itself.** It produces the things training needs — environments that can be
  reset and stepped, scores, and recordings in the formats training tools expect — and leaves the training
  to your own tools. (The "RL" in the name stands for *reinforcement learning*: teaching by trial, score
  and repetition.)
- **It does not include a model.** You connect your own, either free ones running on your computer or paid
  ones from a provider.

## Who does what

The application has three levels of permission ([chapter 14](14-admin-and-settings.md)):

- A **viewer** can look at everything but change nothing.
- A **researcher** can also create and review tasks, connect models, start runs, chat with models, try tools,
  upload databases and upload new gyms.
- An **administrator** can also manage people, switch a new gym on for everyone, reset databases and change
  the platform's settings.

Next: [install it and try it →](02-getting-started.md)
