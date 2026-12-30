# 3. Gyms

[← Getting started](02-getting-started.md) · [Handbook](README.md) · Next: [Databases →](04-databases.md)

## What a gym is

A **gym** is a practice copy of a business application. It has three parts:

1. **Data** — the customers, orders, tickets, employees… held in a [database](04-databases.md).
2. **Tools** — the actions that can be taken on that data, such as *look up a ticket* or *issue a refund*
   ([chapter 5](05-tools.md)). An agent cannot touch the data in any other way.
3. **Rules** — what the application allows. A closed ticket cannot be edited. A refund cannot be larger than
   the payment. Only a manager may reassign a lead. The tools enforce these rules and refuse a request that
   breaks one, with an explanation the agent can read and act on.

A gym also ships its own instructions for the agent, its own tests, and usually some ready-made tasks.

The word comes from machine-learning research, where a "gym" is a place a program practises in. Nothing
about it is athletic.

## The gyms that come with the platform

| Gym | What it simulates | Tools | Origin |
|---|---|---:|---|
| [Customer Support / Helpdesk](gyms/helpdesk.md) | A support desk in the style of Zendesk: tickets, customers, teams, response-time targets, a knowledge base. | 20 | written for the platform |
| [Messaging & Collaboration](gyms/messaging.md) | Team chat in the style of Slack: workspaces, channels, threads, reactions, direct messages. | 24 | written for the platform |
| [CRM](gyms/crm.md) | A sales system in the style of Salesforce: accounts, contacts, leads, deals, notes, follow-ups. | 25 | written for the platform |
| [Project Management](gyms/projects.md) | Work tracking in the style of Jira or Asana: projects, issues, sprints, labels, comments. | 23 | written for the platform |
| [E-commerce & Order Management](gyms/ecommerce.md) | The back office of an online shop: catalogue, stock, customers, orders, payments, refunds, shipments. | 23 | written for the platform |
| [IT Service Management](gyms/itsm.md) | An IT service desk in the style of ServiceNow: incidents, problems, changes, equipment records, knowledge articles. | 93 | imported |
| [HR Service Delivery](gyms/hr.md) | An HR service desk: HR cases and their tasks, services, employee profiles, skills, surveys. | 89 | imported |
| [Freshdesk Helpdesk](gyms/freshdesk.md) | A support desk in the style of Freshdesk: tickets, conversations, contacts, automation rules, forums. | 84 | imported |
| [Jibble Time & Attendance](gyms/jibble.md) | Time tracking for one organisation: clock-ins and clock-outs, schedules, time off, pay periods. | 65 | imported |
| [DoorDash Delivery Platform](gyms/doordash.md) | A food-delivery marketplace seen from the inside: stores, menus, carts, orders, refunds, disputes. | 80 | imported |
| [PayPal Merchant Platform](gyms/paypal.md) | A merchant's payments account: orders, payouts, subscriptions, invoices, disputes. | 115 | imported |
| [Workday HR and Finance](gyms/workday.md) | A company's HR and finance system: people, time off, approvals, expenses, purchasing, recruiting. | 85 | imported |
| [Calendly Scheduling](gyms/calendly.md) | A meeting-scheduling service in the style of Calendly: members and groups, event types and availability, booked meetings and their guests, routing forms. | 55 | imported |
| [HiBob](gyms/hibob.md) | The HR system of a mid-sized company in the style of HiBob: employees and their work, pay and employment history, time off, goals, workforce planning, documents, tasks. | 129 | imported |
| [Microsoft Teams](gyms/teams.md) | Team chat and meetings in the style of Microsoft Teams: users, chats, teams and channels with their messages, groups, calls, webinars and town halls. | 145 | imported |
| [Amazon Seller Account](gyms/amazon.md) | A seller's account on a marketplace in the style of Amazon: listings, orders, stock, prices, reports, shipments into the warehouses, the seller's wallet. | 163 | imported |
| [Walmart Marketplace Seller Account](gyms/walmart.md) | A seller's account on a marketplace in the style of Walmart: items, prices, promotions, stock, orders, returns and refunds, shipments into the warehouses, advertising. | 175 | imported |
| [Confluence](gyms/confluence.md) | A team wiki in the style of Confluence: spaces with pages, blog posts, whiteboards and folders, comments, attachments, labels, tasks, permissions. | 212 | imported |
| [Slack](gyms/slack.md) | Team chat in the style of Slack as its administrators see it: workspaces of one organisation, channels, messages, files, reminders, apps, and the administration of all of these. | 257 | imported |

<!-- ui:skip -->
Each name links to a reference page listing every table, every tool, every database and every ready-made
task of that gym. Those pages are generated from the gyms themselves, so they are always current.
<!-- /ui:skip -->
<!-- ui:only
Each name leads to the gym's own page, with every table, tool, database and ready-made task.
-->

The product names describe the *style* of application being simulated. None of these gyms is connected to
the real product, and none was made or endorsed by its maker.

### "Written for the platform" and "imported" — what is the difference?

- The five gyms **written for the platform** were designed as a whole: data, tools and rules together. Their
  data is generated by a small program from a fixed starting number, so it is identical everywhere. They
  contain deliberate traps for careless agents — two customers with almost the same name (John Doe and
  John Dough), an outdated help article with a different link from the current one, an old closed ticket
  with a nearly identical subject.
- The fourteen **imported** gyms were built from two things supplied from outside: a published list of tool
  definitions (the name, description and inputs of each tool) and exported data files. The platform's
  importer worked out the table layout from the data and rebuilt each tool to do what its description says.
  **The original program code was not available**, so the behaviour is a careful reconstruction, not a copy.<!-- ui:skip -->
  Each imported gym has an `IMPORT_REPORT.md` recording what was decided and why.
  [Chapter 13](13-building-a-gym.md) explains the importer.<!-- /ui:skip -->

## The gym list

**Gyms** in the menu shows every gym with its field of work, status, version, number of tools and tasks,
and where it came from:

- **built-in** — shipped with the platform; its tools run directly.
- **uploaded · sandboxed** — added by someone through the upload wizard; everything it does runs inside a
  locked-down container ([chapter 15](15-security.md)).

Two buttons sit above the list: **Example gym package** downloads a small, complete gym you can study or
copy, and **Register gym** starts the upload wizard ([chapter 13](13-building-a-gym.md#uploading-a-gym-through-the-browser)).

## A gym's own page

Click a gym to open its page. Three buttons at the top take you straight to work: **Tool Explorer** (try this
gym's tools by hand), **Chat** (talk to a model in this gym) and **New task** (write a job for an agent in this
gym). **Download** packs the gym into one file for somebody outside
([see below](#downloading-a-gym-for-somebody-outside)). Below them are eight tabs.

| Tab | What you find there |
|---|---|
| **Overview** | *Supported operations* — everything an agent can do here, with the tools that change data marked. *[Default system message](#the-default-system-message)* — who the agent is and how it should work. *Environment instructions* — the briefing every agent gets. *Roles and permissions* — which kinds of user may use which tools. *Facts* — id, version, numbers. *Views* — friendlier ways of looking at the data, if the gym defines any. |
| **Tools** | Every tool, with its description, its inputs (which are required, what type each is), what it returns, an example call, and a **Try** button that opens it in the Tool Explorer. Labels mark tools that return long lists page by page (*paginated*), that are safe to repeat (*idempotent*) or that follow a fixed sequence of states (*state machine*). |
| **Databases** | The gym's seed databases: browse them, add one, reset one, choose the default. See [chapter 4](04-databases.md). |
| **Context** | What the gym's tools take from the user the agent acts as — which records can be reached, which values new records get, which roles exist — and the default for each database. See [chapter 4](04-databases.md#the-context-who-the-agent-acts-as). |
| **Tool tests** | Run the gym's own tests of its tools against any of its databases. See [chapter 5](05-tools.md#testing-the-tools-against-a-database). |
| **Oracle tasks** | The ready-made tasks that ship with the gym, with difficulty, category and tags. ("Oracle" means each one comes with a known-correct reference solution.) |
| **Documentation** | The gym's own write-up, and its *manifest* — the file (`gym.json`) that declares what the gym consists of. |
| **Versions** | Every version of the gym that has been registered, with its status, and the latest validation report. |

### The default system message

A **system message** tells an agent who it is and how it should work, before any request arrives: *"You are a
support agent in the company's help desk. Look a customer up before you act on their ticket…"* A good one
depends on the gym: careful work looks different at a help desk and in a payments department.

Every gym therefore comes with a system message of its own. It describes the role, the habits of good work in
that field and what to do when something is unclear. It does not name any tool and does not give away any
answer, so it suits every task of the gym.

It is used in two places: a new [task](08-tasks.md#section-d--system-message) and a new
[chat session](07-chat.md#starting-a-session) start with this text, and you can change it there for that one task
or session.

To change the default itself, press **Edit** on the card **Default system message** (the *researcher* role is
needed). From then on new tasks and sessions start with your text; existing ones keep the text they were saved
with. **Restore the original** brings back the text that came with the gym. A gym that brings none gets a
general text, and says so.

## Downloading a gym for somebody outside

Sometimes the facts of a gym have to leave the platform: a client wants to see the data their tasks run on, or
somebody has to build against the same tools. **Download** at the top of a gym's page packs them into one ZIP
file that opens without this platform.

| In the package | What it is |
|---|---|
| **Database** | The starting database as a SQLite file — what every episode of the gym begins with. Any SQLite program opens it. If the gym has several databases, you choose one. |
| **Schema** | The statements that create the tables, indexes, views and triggers, and a list of every table with its columns, keys and number of rows. |
| **Tools** | Every tool with its description and the exact shape of what it takes and returns, once as data and once as a readable list. |
| **Description** | The gym's own description, the instructions for agents and the default system message. |

Untick what you do not need. The package also holds a short README that says what is inside, and a manifest
with the version of the gym and a fingerprint of every file, so that the receiver can check nothing was changed
on the way.

**Private columns.** Many gyms hold columns that look like secrets: tokens, password hashes, bank account
numbers. The tools never return them, and in a download they are **blanked**: text reads `hidden-` and the row
number, numbers are empty. Everything else is unchanged, and the README lists what was blanked. An
administrator can tick **Keep the private columns (exact file)** instead, for the rare case that the other side
must reproduce the platform's database fingerprints to the byte. The platform's own database is never changed
by a download.

Not in the package: tasks, their golden solutions and verifiers, runs and results, and the program code behind
the tools. For a single task, use **Export with proof** on the task's page
([Tasks](08-tasks.md#the-proof-what-each-step-returned)).

Researchers and administrators can download; every download is written to the audit log.

## Versions and their status

A gym can exist in several **versions** (1.0.0, 1.1.0, …). At most one is **active**: that is the one new
tasks and runs use.

| Status | Meaning |
|---|---|
| **uploaded** | The package has arrived; nothing has been checked yet. |
| **validating** | The checks are running. |
| **validated** | Every required check passed. Waiting for an administrator to activate it. |
| **invalid** | A required check failed. The report says which one. |
| **active** | In use. Its tasks are available to everyone. |
| **archived** | Retired. Old runs still point at it; new ones cannot use it. |

Three rules follow from the platform's promise that results stay reproducible:

- **An active version never changes.** To change a gym you register a new version. Runs record which
  version they used and keep pointing at it.
- **Only an administrator can activate, archive or delete a version**, because activation makes a gym and
  its tasks available to everyone.
- **A version that was never activated can be replaced or deleted**; one that was active can only be
  archived.

On the **Versions** tab an administrator sees **Archive** on the active version and **Delete** on versions
that were never activated; **Continue registration** reopens the wizard for a version that is not finished.

## Common questions

**Can an agent damage a gym?** No. Every run works on a private copy of the gym's data. The gym's own
databases are never written to by an agent. If you want to be certain a database is in its original state,
you can [reset it](04-databases.md#resetting-a-database) at any time.

**Can I change the data a gym starts with?** Yes, without touching the gym: add another
[seed database](04-databases.md#adding-a-seed-database), or start a task from a
[snapshot](04-databases.md#snapshots).

**Can I add my own gym?** Yes — see [chapter 13](13-building-a-gym.md).

**How do I know a gym's tools really work?** Every gym ships test cases for its tools, and you can run them
yourself at any time: **Gyms → the gym → Tool tests**.

Next: [the data inside a gym →](04-databases.md)
