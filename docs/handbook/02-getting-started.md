# 2. Getting started
<!-- ui:summary The layout of the screen, and a guided first session -->

[← What this platform is](01-what-is-this.md) · [Handbook](README.md) · Next: [Gyms →](03-gyms.md)

<!-- ui:skip -->
This chapter takes you from nothing to a finished run. Installing takes about ten minutes, most of it
waiting; the guided session afterwards takes about fifteen.

## What you need

| You need | Why | Where to get it |
|---|---|---|
| **Docker Desktop** | It runs the platform's parts (the website, the engine behind it, its storage) in sealed boxes called *containers*, so you do not have to install each part yourself. | docker.com |
| **Python 3** (any recent version) | Only to create the settings file in step 1. | python.org — or skip it and fill the file in by hand |
| **An AI model** *(optional for the first session)* | To have something to test. Free option: [Ollama](https://ollama.com), which runs models on your own computer. Paid option: an API key from a provider such as OpenAI, Anthropic or Google. | See [chapter 6](06-models.md) |

You can do the whole first session without a model, using the built-in *scripted* stand-in described below.

## Installing

Open a terminal in the project folder (the one that contains `docker-compose.yml`).

**1. Create the settings file.**

```
python scripts/dev.py env
```

This writes a file called `.env` containing freshly generated secret keys. Nothing is installed.

**2. Choose the first administrator.** Open `.env` in any text editor and fill in two lines:

```
RLGYM_ADMIN_EMAIL=you@example.com
RLGYM_ADMIN_PASSWORD=choose-at-least-12-characters
```

This is the account you will sign in with. Keep the file private: it holds the keys that protect stored
passwords and API keys.

**3. Start everything.**

```
docker compose up --build
```

The first start downloads and builds the parts, creates the platform's own storage, registers the nineteen
gyms, builds their databases and checks all 162 ready-made tasks against their reference solutions. Allow
several minutes. Tasks show **Validating…** until their check is finished; you can already look around.

**4. Open the application.** In your browser go to **http://localhost:3000** and sign in with the email and
password from step 2.

| What | Address |
|---|---|
| The application | http://localhost:3000 |
| The programming interface and its interactive documentation | http://localhost:8000/api/docs |

To stop the platform press `Ctrl+C` in the terminal (or run `docker compose down`). Your data is kept and
is there again the next time you start it. To start it in the background, add `-d`:
`docker compose up -d`.

> **Updating after the code changed** (for example after new gyms were added): run
> `docker compose up --build -d` again. Without `--build`, Docker keeps running the older copy it built
> before. Your data is kept, and the ready-made tasks are checked again in the background for a few minutes.
> [Chapter 14](14-admin-and-settings.md#backing-up-and-updating) explains how to make a backup first.

Developers who want to run the parts directly on their computer instead of in containers will find that
set-up in [chapter 16](16-command-line.md#developer-commands).

<!-- /ui:skip -->
<!-- ui:only
This chapter shows you around and then takes you through a first session of about twenty minutes. You need no
model for it: where one is missing, a built-in stand-in takes its place.

-->
## The layout of the screen

Down the left side is the menu. Every item has its own chapter.

| Menu item | What you do there | Chapter |
|---|---|---|
| **Dashboard** | See totals and trends at a glance. | [12](12-batches-and-analytics.md#the-dashboard) |
| **Gyms** | Browse the practice applications; add a new one. | [3](03-gyms.md) |
| **Databases** | Look into the data, save and compare snapshots, bring your own database. | [4](04-databases.md) |
| **Tools** | Read what each tool does and try tools by hand. | [5](05-tools.md) |
| **Models** | Connect the AI models you want to test. | [6](06-models.md) |
| **Chat** | Talk to a model inside a gym and watch every step it takes. | [7](07-chat.md) |
| **Tasks** | Browse, write, check and [review](10-task-reviews.md) tasks. | [8](08-tasks.md) |
| **SFT** | Write example conversations for training, review them, collect them into files. | [18](18-training-data.md) |
| **Runs** | Every attempt, live and finished. | [11](11-runs.md) |
| **Rollouts & Benchmarks** | Run many tasks with many models at once. | [12](12-batches-and-analytics.md) |
| **Analytics** | Compare models, gyms and tasks. | [12](12-batches-and-analytics.md#analytics) |
| **Handbook** | Read this handbook and search in it. | |
| **Settings** | Your password and access keys; for administrators, people, storage and the activity log. | [14](14-admin-and-settings.md) |

At the bottom of the menu are two small status lights:

- **Workers** — *online* means the part that actually carries out runs is working. If it says *offline*,
  runs you start will wait in a queue and not begin.
- **Sandbox** — *online* means the locked-down container used for uploaded gyms and custom check code is
  available. The gyms that come with the platform work without it.

Hover over either one for details.

In the top corner, the **book** opens the chapter that belongs to the page you are on, in a new tab, so nothing
you are typing is lost. Beside it you can switch between a light and a dark screen, and sign out.

## A guided first session

### Step 1 — Look at a gym (2 minutes)

1. Open **Gyms** and click **Customer Support / Helpdesk**.
2. On the **Overview** tab, read *Supported operations* and *Environment instructions*. This is what an
   agent is told about the helpdesk: how a ticket moves from new to solved, who may be assigned, and so on.
3. Open the **Databases** tab and press **Browse**. You are looking at the helpdesk's data: 420 tickets,
   220 customers, the support agents. Click a table name on the left to see its rows.

### Step 2 — Press a button yourself (3 minutes)

Before watching an AI use the tools, use one yourself.

1. Open **Tools** in the menu and stay on the **Tool Explorer** tab.
2. Choose the gym **Customer Support / Helpdesk** and press **New instance**, then **Create**. An
   *instance* is your own private copy of the helpdesk's data; nothing you do here affects anyone else.
3. In the list of tools pick `get_ticket`. Its **Parameters** are explained in a table, and the **Arguments**
   below are already filled in with a ticket that exists in your copy. Type `T-1107` instead and press
   **Execute**. The result appears underneath: the ticket *"Checkout page returns 500 for all users"*, with
   priority *normal*.
4. Now pick `set_ticket_priority`, enter `T-1107` and choose `urgent`, and press **Execute**.
5. Look at **State changes by table** and the **Database state** panel: one ticket row changed, and a line
   was added to the ticket's history. That is the whole effect of the call, shown record by record.
6. Press **Reset**. Your copy is back exactly as it started.

You have just done by hand what the next step asks an AI to do.

### Step 3 — Connect a model (3 minutes)

**If you have Ollama** with at least one model installed:

1. Open **Models** and press **Register model**.
2. Leave the provider on *Ollama*. Under **Model identifier**, pick one of your installed models from the
   list. Give it a **Display name**.
3. Press **Test connection**. The platform sends the model one small real request. When it reports
   success, save.

**If you have an API key** from a provider, choose that provider instead, paste the key into **API key**,
type the provider's name for the model, test and save. The key is stored encrypted and is never shown
again. [Chapter 6](06-models.md) has the details for each provider.

**If you have neither,** skip this step and use the entry called *Scripted oracle replay (testing only)*
in the next one. It is not an AI: it simply plays back a task's reference solution. It lets you see how a
run looks, and proves the machinery works, without measuring anything.

### Step 4 — Run a task (5 minutes)

1. Open **Tasks**. Find **Raise the priority of an outage ticket** (it is marked *easy* and *Validated*)
   and click it.
2. Read the **User prompt**: *"Ticket T-1107 is about a checkout outage that is hitting all of the
   customer's users. Raise its priority to urgent."*
3. Press **Run**, choose your model, and press **Start run**.
4. You are taken to the run's page, which updates by itself:
   - **Trajectory** shows each step as it happens — what the model said, which tool it asked for, what
     came back.
   - **Environment state** shows the data, with the changed rows marked.
   - When the run ends, **Evaluation** shows each check with *expected* and *actual* values, and whether
     anything was changed that should not have been.
5. At the top you see the verdict (**Result**), the score (**Reward**), how long it took, how many steps
   and tool calls it needed, how many tokens it used and an estimated cost.

If your model failed, that is a real and useful result: the **Evaluation** tab tells you which requirement
it missed.

### Step 5 — Talk to a model (optional)

A run is an exam. To get a feeling for a model first, talk to it:

1. Open **Chat**, choose your model and the gym **Customer Support / Helpdesk**.
2. Write *"Which urgent tickets are still open?"* and press **Create and send**. You see each tool the model
   uses and what it gets back.
3. Ask a follow-up question. The model remembers the conversation, and its changes to the data stay.

Chatting needs a real model; the scripted stand-in has nothing to say. [Chapter 7](07-chat.md) has the details.

### Step 6 — Run a whole exam (optional)

1. Open **Rollouts & Benchmarks** and press **New rollout**.
2. Pick the benchmark `helpdesk-v1` (the ten helpdesk tasks), tick your model, and set **Repeats per task
   and model** to 3.
3. Press **Start 30 runs** (ten tasks × one model × three repeats). The batch page fills in as runs
   finish: success rate, a grid with one square per attempt, and which requirements were failed most often.

[Chapter 12](12-batches-and-analytics.md) explains every number on that page.

<!-- ui:skip -->
## Where your data lives

Everything the platform stores is in Docker *volumes* on your computer — nothing is sent anywhere except
the requests to the model providers you configure yourself.

- The platform's own records (accounts, tasks, runs, results) are in its PostgreSQL storage.
- The gyms' databases, the private copies made for runs, snapshots and uploads are in the platform's data
  folder.

`docker compose down` keeps all of it. `docker compose down -v` deletes all of it — use that only if you
really want to start from nothing.
<!-- /ui:skip -->

Next: [the gyms in detail →](03-gyms.md)
