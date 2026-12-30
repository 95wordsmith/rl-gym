# The RL Gym Platform Handbook

This handbook explains everything the platform does, in plain language. You do not need to be a programmer
or to know anything about artificial intelligence to follow it. Where a technical word cannot be avoided it is
explained the first time it appears, and again in the [glossary](glossary.md).

## The idea in one minute

Companies want AI assistants that can *do* things in business software: close a support ticket, refund an
order, approve a holiday request. Before trusting an assistant with the real software, you want to see how it
behaves in a safe copy.

This platform is that safe copy, plus the examiner:

1. It contains practice versions of business applications, called **gyms** — a helpdesk, a shop, an HR
   system and others. Each has realistic data and the same kind of buttons the real application has.
2. You give an AI model a job to do in one of them, called a **task** — "refund the damaged item in Maria's
   last order".
3. The platform lets the model work, records every step, and then **checks the records** to see whether the
   job was really done correctly and nothing else was damaged. It never takes the model's word for it.
4. You can repeat this for many jobs and many models and compare the results.

Nothing in a gym is connected to a real company's systems. An AI can make any mistake here and the only
consequence is a failed test.

## Where to start

| If you want to… | Read |
|---|---|
| Understand what this is and why it works the way it does | [1. What this platform is](01-what-is-this.md)<!-- ui:skip --> |
| Install it | [2. Getting started](02-getting-started.md)<!-- /ui:skip --> |
| Find your way around and do something useful in twenty minutes | [The layout of the screen, and a guided first session](02-getting-started.md#the-layout-of-the-screen) |
| Talk to a model and watch it work | [7. Chat](07-chat.md) |
| Write a task and make sure that it is sound | [8. Tasks](08-tasks.md#creating-a-task) |
| Write example conversations for training, have them reviewed and collect them into files | [18. Training data (SFT)](18-training-data.md) |
| Keep the work for each client together, in batches of tasks | [19. Client projects](19-projects.md) |
| Look up a word | [Glossary](glossary.md) |
| Fix something that is not working | [17. Troubleshooting](17-troubleshooting.md) |

<!-- ui:skip -->
## All chapters

| | Chapter | What it covers |
|---|---|---|
| 1 | [What this platform is](01-what-is-this.md) | The idea, the main words, what happens during a run, why the results can be trusted |
| 2 | [Getting started](02-getting-started.md) | Installing, signing in, a guided first session, the layout of the screen |
| 3 | [Gyms](03-gyms.md) | The practice applications: what is included, how to read a gym's page, versions |
| 4 | [Databases](04-databases.md) | Seed databases, adding one by uploading a file, resetting, snapshots, your own databases |
| 5 | [Tools](05-tools.md) | What a tool is, how to read its description, trying tools by hand, testing every tool against its database |
| 6 | [Models](06-models.md) | Connecting AI models, checking the connection, costs, the testing-only model |
| 7 | [Chat](07-chat.md) | Talking to a model inside a gym, with follow-up questions, sessions and resets |
| 8 | [Tasks](08-tasks.md) | Writing a job for an agent, solving it by hand, trying its checks, validating it |
| 9 | [Verifiers](09-verifiers.md) | The checks that decide whether a task was solved, how to try them, and how the score is worked out |
| 10 | [Task reviews](10-task-reviews.md) | Finding the weak points of a task, with automatic checks and the opinion of a model |
| 11 | [Runs](11-runs.md) | Starting a run, watching it live, reading the result, comparing runs |
| 12 | [Rollouts, benchmarks, dashboard and analytics](12-batches-and-analytics.md) | Running many tasks with many models, the numbers and what they mean, exporting data |
| 13 | [Building a gym](13-building-a-gym.md) | Adding a new practice application: importing one, writing one, uploading one |
| 14 | [Administration and settings](14-admin-and-settings.md) | Accounts and roles, access keys, storage and clean-up, the activity log |
| 15 | [Safety and security](15-security.md) | What protects your data and your computer, and what the limits are |
| 16 | [The command line](16-command-line.md) | Every command, with examples |
| 17 | [Troubleshooting](17-troubleshooting.md) | Common problems and their fixes |
| 18 | [Training data (SFT)](18-training-data.md) | Example conversations written by people: projects, the workspace, thinking, safety tags, checks, review, datasets and drafts by a model |
| 19 | [Client projects](19-projects.md) | Work for clients: a project for one client, its batches, and the tasks each batch holds |
| | [Glossary](glossary.md) | Every term in one place |
| | [Gym reference](gyms/README.md) | One page per gym: its tables, its tools, its databases, its tasks |
<!-- /ui:skip -->

## How the pieces fit together

```
   YOU                                  THE PLATFORM
   ───                                  ────────────
   choose a task  ───────────────►  makes a private copy of the gym's database
   choose a model                           │
                                            ▼
                                   gives the model the request and the list of tools
                                            │
                              ┌─────────────┴─────────────┐
                              ▼                           │
                     the model asks for a tool            │   repeats until the model
                     ("look up customer Maria")           │   says it is finished, or a
                              │                           │   limit is reached
                              ▼                           │
                     the platform runs the tool on        │
                     the private copy and returns         │
                     the result  ─────────────────────────┘
                                            │
                                            ▼
                                   the verifiers inspect the private copy:
                                   was the right thing changed? was anything else touched?
                                            │
   read the result  ◄───────────────────────┘
   (passed / failed, score, every step, every changed record)
```

## How to read the instructions

- **Bold words** are things you will see on the screen: a button, a tab, a heading. **Gyms → Register gym**
  means "open *Gyms* in the left-hand menu, then press *Register gym*".
- `Text like this` is something you type, or the exact name of a file, a tool or a field.<!-- ui:skip -->
- Boxes like the one below are commands for a terminal (the text window where you type commands — PowerShell
  on Windows, Terminal on a Mac). You only need them for installing and for the optional
  [command line](16-command-line.md) chapter; everything else is done in the browser.

```
uv run python scripts/dev.py test
```
<!-- /ui:skip -->

## How accurate is this handbook?

- The wording of buttons, tabs and messages was taken from the application itself.
- This handbook is also part of the application: press **Handbook** in the menu.<!-- ui:skip -->
- What the application shows is generated from these files (`uv run python scripts/gen_web_handbook.py`), without
  the parts about installing and operating it. An automated test fails if it falls out of date.
- The [gym reference](gyms/README.md) pages are produced by a program that reads the gyms
  (`uv run python scripts/gen_gym_docs.py`), and an automated test fails if they fall out of date.<!-- /ui:skip -->
- Where something is not built, or was not checked, the handbook says so instead of glossing over it.<!-- ui:skip --> The
  project's record of what was verified and how is [PROGRESS.md](../../PROGRESS.md).

For programmers, the technical references sit next to this handbook:
[API](../API.md) · [gym package format](../GYM_PACKAGE_SPEC.md) · [security model](../SECURITY.md) ·
[design decisions](../DECISIONS.md) · [architecture](../PLAN.md).<!-- /ui:skip -->
