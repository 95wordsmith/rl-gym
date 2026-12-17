# 15. Safety and security

[← Administration](14-admin-and-settings.md) · [Handbook](README.md) · Next: [The command line →](16-command-line.md)

This chapter explains, without jargon where possible, what protects your data and your computer, and where
the protection ends.<!-- ui:skip --> The technical account, with the tests that back each claim, is the
[security model](../SECURITY.md).<!-- /ui:skip -->

## The four things being protected

1. **Your computer**, from program code that came from someone else.
2. **Your secrets** — the keys to paid AI services, passwords.
3. **The integrity of results** — so that a score means what it says.
4. **Each person's access** — so that people can only do what their role allows.

## 1. Code from someone else: the sandbox

Two things in the platform are *program code written by users*: an uploaded gym package (its tools, its
data-building scripts) and a Python verifier. Code can do anything its author wants, so the platform
treats all of it as untrusted and **never runs it itself**. It runs only inside a **sandbox**.

A sandbox here is a *container*: a sealed, temporary mini-computer that exists for one job and is then
thrown away. Each one is started with these restrictions:

| Restriction | What it prevents |
|---|---|
| **No network at all** | Sending your data anywhere; downloading anything. |
| **Read-only file system**, with only a small temporary scratch area | Changing or planting files. The scratch area vanishes with the container. |
| **No access to your files or settings** | Reading anything on your computer. The gym's files and the database are *handed in* and the result *handed back*; nothing is shared. |
| **Runs as an unprivileged user**, with every special permission removed | Taking control of the machine. |
| **Limits on memory, processor time and number of processes** | Hogging the computer. |
| **A time limit**, after which it is stopped | Running forever. |

What the sandboxed code returns is not trusted either: the platform checks it again on the outside. All
decisions — is this tool allowed, are these inputs valid, has a limit been reached, did the verifiers pass
— stay outside the sandbox.

The gyms that ship with the platform are part of the platform's own program and run directly, without a
sandbox.

The **Sandbox** light in the menu shows whether the sandbox is available. Without it, uploaded gyms cannot
run and Python verifiers cannot be evaluated — the platform refuses rather than running such code
unprotected.

## 2. Data from someone else: seed files and databases

A data file is less dangerous than a program, but a database file can still carry instructions. So:

- **A seed file may only add rows.** A SQL seed script is run under a filter that permits inserting rows
  into the gym's own tables and nothing else: no creating, altering or deleting tables, no reaching other
  files, no special commands. A script that tries is refused before anything is stored.
- **An uploaded SQLite file is never used as a database.** It is opened read-only, with its built-in
  programmable features switched off, and its rows are copied one table at a time into a database the
  platform built itself.
- **Size and time limits** apply to every upload.
- **A gym package (ZIP) is unpacked with checks**: no files escaping the folder, no links, limits on size
  and on the number of files.

## 3. Reading data: the SQL console

The SQL console and SQL verifiers can only *read*. A statement is examined before it runs; it must be a
single `SELECT` (or `WITH`) statement; it runs on a read-only connection, with a limit on rows and on time.
This applies to seed databases, snapshots, run databases and connected external databases alike.

## 4. Your secrets

| Secret | How it is handled |
|---|---|
| **Keys to AI services** | Encrypted before being stored. Never sent back to the browser — the form shows only a masked hint. Never written to logs; blanked out of error messages. Sent only to the address of the model they belong to. |
| **Passwords of connected databases** | Encrypted in the same way; never sent back to the browser. |
| **Your account password** | Never stored. Only a one-way scramble of it is kept, from which the password cannot be worked out. |
| **API keys you create** | Shown once. Only a fingerprint is kept. |
| **Secret-looking data inside gyms** | Columns such as password hashes, access tokens and payment tokens in the imported gyms' data are hidden from tool answers, so an agent never sees them. |

The activity log records that a secret was *set* or *changed*, never the secret.

**Never paste a key or password into a chat, a task, a system message or a gym file.** The only place a
model key belongs is the **API key** field of the model form.

## 5. Who may do what

- Every account has a role — viewer, researcher or administrator
  ([chapter 14](14-admin-and-settings.md#roles)) — and **the server checks the role on every request**.
- Actions that affect everyone need an administrator: activating a gym, changing a default database,
  resetting or deleting seed databases, managing users and settings.
- Signing in is protected against guessing: the number of attempts is limited, and the answer never
  reveals whether the e-mail address exists.
- A deactivated account stops working on its next request.
- Chat sessions and reviews can be read by everybody who has an account, and changed only by the person who started
  them or an administrator.

## 6. The integrity of results

Security is also about not being fooled by your own numbers.

| Protection | Against |
|---|---|
| **Verifiers check the database, not the agent's words** | An agent that claims success. |
| **Every run gets a private copy** | One run disturbing another. |
| **Frozen clock, fixed seed, fixed starting data** | Results that change with the day they were run. |
| **Frozen configuration per run** | Edits made afterwards changing what a result means. |
| **Active gym versions never change** | A gym being altered under existing results. |
| **Validation before benchmarking** | Tasks that are unsolvable, trivial or inconsistent. |
| **The collateral-damage check** | An agent that does the job and breaks something else. |
| **Testing-only runs are labelled and left out of statistics** | A replayed solution being mistaken for a model's result. |
| **The agent never sees the verifiers, the golden solution or the task description** | The answer leaking into the question. |
| **Chats and reviews stay out of the statistics** | An attempt with a person helping being counted as a result. |
| **No sample data in charts** | An empty installation looking busy. Every figure is computed from stored runs. |

## What the protection does not cover

Being honest about limits is part of being secure.

1. **A gym can lie.** Validation proves that an uploaded gym behaves as *its own tests* say. It cannot
   prove the gym is an honest simulation: an author could write tools that do something other than their
   description claims. **Read a package before activating it** — this is why activation needs an
   administrator.
2. **The sandbox is strong, not perfect.** Containers share the computer's core with everything else. A serious
   flaw in the container software or the operating system could in principle be used by hostile code to get
   out. Only let people you trust upload gyms.<!-- ui:skip --> Keep Docker up to date.
3. **The sandbox controller is powerful.** The small service that starts containers has, by necessity,
   wide control of the computer. It accepts only a fixed list of commands, requires its own password and is
   not reachable from outside — but if it were ever taken over, the computer would be too. For a shared or
   exposed installation, run it on a separate machine.<!-- /ui:skip -->
4. **Hosted models see what you send them.** In a run and in a chat, the instructions, the messages, the tool
   descriptions and the tool answers go to the provider you chose. In a review, the model also gets the golden
   solution and the verifiers. Use a local model for data that must not leave your computer.
5. **Imported gyms contain data that was exported from elsewhere.** It was supplied as test data. Look at
   it before sharing an installation widely.
6. **A stolen session stays valid for a while.** Signing out removes the session from your browser; a copy
   taken beforehand would work until it expires (12 hours by default) or the account is deactivated.
7. **Expensive work can be queued.** A researcher can start many runs. Limits on concurrency and request
   rates bound the damage, and hosted models bill for every run, every chat message and every review.

<!-- ui:skip -->
## If other people can reach your installation

On your own computer, the defaults are appropriate. Before putting the platform where others can reach it:

- Generate fresh secrets (`gen-keys`, [chapter 16](16-command-line.md#installation-and-maintenance)) —
  never reuse the ones from a trial installation.
- Serve it over **HTTPS**, and switch on the setting that makes the sign-in cookie HTTPS-only.
- Keep the record-keeping database, the queue and the sandbox controller off public networks. The standard
  installation already restricts them to the computer itself.
- Change the first administrator's password.
- Give people the lowest role that lets them work.
- Back up the database and the data folder, and keep the encryption key somewhere safe.

The exact setting names are in the [security model](../SECURITY.md#11-deployment-checklist).
<!-- /ui:skip -->

Next: [working without the browser →](16-command-line.md)
