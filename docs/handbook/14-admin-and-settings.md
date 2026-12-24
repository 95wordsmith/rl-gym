# 14. Administration and settings
<!-- ui:summary Accounts and roles, access keys, storage and clean-up, the activity log -->

[← Building a gym](13-building-a-gym.md) · [Handbook](README.md) · Next: [Safety and security →](15-security.md)

Everything in this chapter is under **Settings** in the menu. What you see there depends on your role.

## Roles

Every account has a role. Three of them form a ladder: each can do everything the one before it can, and more.

| Role | In one line | Can |
|---|---|---|
| **viewer** | read only | See everything: gyms, databases, tools, models, tasks and their reviews, chat sessions, runs, results, analytics. Change nothing. |
| **researcher** | create and run | Everything a viewer can, plus: create, edit and review tasks, change a gym's default system message, register models, start runs and rollouts, chat with models, use the Tool Explorer and the SQL console, upload databases and seed databases, run tool tests, upload gym packages and validate them. |
| **admin** | manage the platform | Everything a researcher can, plus: activate, archive and delete gym versions; reset seed databases, choose a gym's default database and delete seed databases; connect external databases; manage users; change settings; run the clean-up; read the activity log. |

Two more roles exist for the people who write and review [training data](18-training-data.md#who-can-do-what).
They stand beside the ladder:

| Role | In one line | Can |
|---|---|---|
| **annotator** | writes training conversations | Write and hand in their own conversations under **SFT**. Sees nothing else of the platform: no gyms, databases, models, tasks or runs. |
| **reviewer** | reviews them | Read the platform like a viewer, write conversations of their own, and review those of other people. |

The dividing line between researcher and administrator is drawn at actions that affect *everyone*:
activating a gym makes it available to all; changing a default database changes what every "default" task
starts from.

**Chat sessions and reviews belong to the person who started them.** Everybody can read them, but only that person
or an administrator can change or delete them.

The role is checked by the server on every request. Hiding a button is a courtesy; the real check cannot
be bypassed from the browser.

## Account & API keys

Open to everyone.

**Your account** — change your password (at least 12 characters; you must give the current one).

**API keys** — for programs. A script or an external training system signs in with a key instead of a
password.

- Press **Create key**, give it a name (*training cluster*), and choose when it expires: in 30 days, in 90
  days, in 1 year, or never.
- The key is shown **once**: *"This is the only time the key is shown. Store it somewhere safe; it cannot
  be recovered."* The platform keeps only a fingerprint of it, so nobody — including an administrator — can
  look it up later.
- A key has exactly the permissions of your account.
- **Revoke** disables a key immediately and for good. Do this the moment a key may have been seen by
  someone else.

A program sends the key with every request, in the header `X-API-Key` or as `Authorization: Bearer …`.<!-- ui:skip --> What it
can ask for is described in the [API reference](../API.md).<!-- /ui:skip -->

## Users & roles

Administrators only.

- **Add user** — e-mail address, role (one of the five above), and an initial password of at least 12 characters. Ask the person to
  change it after signing in.
- Change a user's **Role**, **Set password** for someone who has forgotten theirs, or deactivate an
  account.
- *"Role changes and deactivation take effect on the user's next request."* A deactivated person is locked
  out at once, even if they are signed in.

There is no self-registration: an account exists only if an administrator created it.<!-- ui:skip --> The first
administrator is created when the platform is installed ([chapter 2](02-getting-started.md)), or from the
[command line](16-command-line.md#accounts).<!-- /ui:skip -->

## Platform and retention

Everyone can read this tab; only administrators can change it.

### Runtime settings

Settings that take effect immediately, without restarting anything. **Save settings** applies them.

| Setting | Default | Meaning |
|---|---:|---|
| `retention_days` | 7 | How long the working database of a finished run is kept ([below](#storage-and-clean-up)). |
| `explorer_instance_ttl_hours` | 72 | How long an unused Tool Explorer session is kept. |
| `default_batch_concurrency` | 4 | How many runs of a rollout proceed at once when the rollout does not say. |
| `include_scripted_by_default` | off | Whether runs of the testing-only model are included in the dashboard and analytics unless someone asks otherwise. Leave it off: those runs are not model results. |
| `max_package_upload_mb` | 20 | Largest gym package (ZIP) that may be uploaded. |
| `max_database_upload_mb` | 200 | Largest database or seed file that may be uploaded. |

### System status

The health of the moving parts: the platform's own record-keeping database, the queue that hands work to
the workers, how many workers are running, and whether the security sandbox is reachable. The **Workers**
and **Sandbox** lights at the bottom of the menu are the short version of the same information.

**Gyms that could not be loaded** lists any gym whose files are damaged or inconsistent, with the reason.
A gym in this list is not offered anywhere until it is fixed.

### Storage and clean-up

Every run works on its own copy of a database, and those copies add up. The platform therefore removes
what is no longer needed, and keeps what gives results their meaning.

| Removed after the retention period | Always kept |
|---|---|
| The **working database** of each finished run | The run's record, configuration and figures |
| Tool Explorer sessions nobody has used for the idle period | The **trajectory** — every step |
| Left-overs from interrupted uploads and crashed runs | The **evaluation** — every verifier's result |
| | The **final-state snapshot** of the run |
| | **Chat sessions**, with their database copy, until somebody deletes them |
| | **Reviews** of tasks |

So nothing you would use to understand or reproduce a result is lost. After the clean-up a run's
**Environment state** tab shows the saved final state instead of the working copy.

The clean-up runs by itself every night. To free space now:

1. Press **Clean up now…**. The platform first shows what *would* be removed and how much space that
   frees — nothing has been deleted yet.
2. Press **Delete these now** to go ahead.

Runs that are still queued, running or paused are never touched.

**Storage and retention** on the same tab shows how much space each kind of data occupies.

## Audit log

Administrators only. A permanent record of who did what and when: *"Sign-ins, changes to users, models,
gyms, tasks and settings, uploads and clean-ups. Secrets are never recorded."*

Each line shows **When**, **Who** (or *system* for automatic actions), the **Action**, its **Target** and
**Details**. Filter by action or by a user's e-mail address.

Use it to answer questions such as: Who activated this gym version? When was the default database of the
helpdesk gym changed, and by whom? Who created that API key?

<!-- ui:skip -->
## Looking after an installation

A short checklist for whoever runs the platform for others.

- **Back up two things together:** the platform's record-keeping database, and its data folder (the
  databases, snapshots and uploaded gyms). One without the other is of little use.
- **Keep the encryption key safe.** Stored model keys and database passwords are encrypted with a key held
  in the installation's settings file. If that key is lost, they cannot be recovered and must be entered
  again.
- **Change the first administrator's password** after the first sign-in.
- **Use HTTPS** if the platform is reachable by anyone but you. [Chapter 15](15-security.md#if-other-people-can-reach-your-installation)
  lists what to set.
- **After updating the platform**, start it again in the usual way; it brings its own record-keeping
  database up to date and re-checks the built-in gyms and tasks — see
  [Backing up and updating](#backing-up-and-updating) below.
- **Watch the disk.** Large gyms with long retention and many runs use space quickly; lower
  `retention_days` or run the clean-up.

### Backing up and updating

**Before you update, save a copy of the record-keeping database.** In a terminal, in the platform's folder:

```
docker compose exec -T postgres pg_dump -U rlgym -d rlgym --clean --if-exists -f /tmp/platform-backup.sql
docker compose cp postgres:/tmp/platform-backup.sql platform-backup.sql
```

The file `platform-backup.sql` now holds everything the platform has recorded: accounts (passwords in
scrambled form), tasks, runs, registered models and their encrypted keys. Keep it somewhere private.

**Then update:**

```
docker compose up --build -d
```

What to expect:

- **Your data is kept** — accounts, tasks, runs, models, snapshots, uploaded databases and gyms.
- The platform is away for about a minute while it restarts.
- **The ready-made tasks are checked again** in the background wherever the new version changed them or
  their gyms. They are checked one after another, and a task shows **Validating…** until its turn has come
  and its check has finished. Nothing needs to be done, and tasks that are already validated can be run
  meanwhile.
- **There is no "undo" button.** Docker replaces the previous version of the program while it builds the new
  one. Going back would need the older source code and the backup made above.

**Putting a backup back** replaces everything the platform has recorded since the backup was made:

```
docker compose cp platform-backup.sql postgres:/tmp/platform-backup.sql
docker compose exec -T postgres psql -U rlgym -d rlgym -v ON_ERROR_STOP=1 -f /tmp/platform-backup.sql
docker compose restart api worker
```

The backup covers the record-keeping database only. The data folder — the gyms' databases, snapshots and
uploaded files — lives in the Docker volume `rl-gym_platform-data` and is not touched by an update.
<!-- /ui:skip -->

Next: [what protects you →](15-security.md)
