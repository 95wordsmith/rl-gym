# 16. The command line

[← Safety and security](15-security.md) · [Handbook](README.md) · Next: [Troubleshooting →](17-troubleshooting.md)

Everything in the earlier chapters is done in the browser. This chapter is for the things that are quicker,
or only possible, by typing commands: installing, maintenance, automation, and developing gyms.

## Before you type anything

A **terminal** is a window in which you type commands — *PowerShell* on Windows, *Terminal* on a Mac or
Linux. Open one in the platform's folder (the folder that contains `README.md`).

There are three families of commands:

| Family | For | Starts with |
|---|---|---|
| **Operator commands** | Looking after an installation: accounts, seed databases, tool tests, clean-up. | `python -m rlgym_platform.cli` |
| **Gym developer commands** | Building, testing and packaging a gym. | `gymctl` |
| **Developer commands** | Working on the platform's own program. | `python scripts/dev.py` |

### How to start a command

It depends on how the platform was installed.

**Installed with Docker** (the usual way): run operator commands *inside* the running platform by putting
`docker compose exec api` in front:

```
docker compose exec api python -m rlgym_platform.cli list-seeds
```

**Running from the source folder** (developers): put `uv run` in front:

```
uv run python -m rlgym_platform.cli list-seeds
uv run gymctl validate packages/gyms/helpdesk
```

The examples below show only the command itself; add the right beginning for your installation.

Every command explains itself: add `-h` to see its options, for example
`python -m rlgym_platform.cli add-seed -h`.

## Seed databases

These commands do what the **Databases** tab of a gym does ([chapter 4](04-databases.md)).

### List them

```
python -m rlgym_platform.cli list-seeds
python -m rlgym_platform.cli list-seeds jibble hr
```

For each gym: its seed databases — the id, whether it came with the gym or was uploaded, its size and its
name — with a `*` marking the default. Name gyms to see only those.

### Add one

```
python -m rlgym_platform.cli add-seed jibble office_b.sql --name "Office B" --id office_b
```

Checks the file against the gym's tables and, if it fits, adds it. If it does not fit, the command lists
the reasons and adds nothing.

| Option | Meaning |
|---|---|
| `--id` | Short id (letters, digits, `-`, `_`). Worked out from the name or file name when omitted. |
| `--name`, `--description` | What people see. |
| `--initial-time` | The moment the clock starts on this data, e.g. `2026-03-01T09:00:00Z`. Default: the gym's. |
| `--acting-user` | Who the agent acts as, as `table:primary key`. Default: the gym's rule. |
| `--acting-role` | A role for that user, if not the user's own. |
| `--default` | Make it the gym's default straight away. |

In a Docker installation the file must be inside the container. Copy it in first, or simply use the
browser:

```
docker compose cp office_b.sql api:/tmp/office_b.sql
docker compose exec api python -m rlgym_platform.cli add-seed jibble /tmp/office_b.sql --name "Office B"
```

### Choose the default

```
python -m rlgym_platform.cli set-default-seed jibble office_b
python -m rlgym_platform.cli set-default-seed jibble
```

The second form, without a database name, goes back to the gym's own default. Either way the command tells
you how many tasks now need validating again; they are validated the next time the platform starts, or at
once with `seed --validate` ([below](#installation-and-maintenance)).

### Reset

```
python -m rlgym_platform.cli reset-gyms
python -m rlgym_platform.cli reset-gyms jibble hr
python -m rlgym_platform.cli reset-gyms jibble --database office_b
```

Rebuilds seed databases from their seed files: all of them, those of the named gyms, or one particular
database. It prints the outcome for each database. Existing runs and sessions are not
affected ([chapter 4](04-databases.md#resetting-a-database)).

### Remove an uploaded one

```
python -m rlgym_platform.cli remove-seed jibble office_b
```

A database that shipped with the gym cannot be removed, nor one that tasks start from.

## Testing tools

Runs a gym's tool test cases ([chapter 5](05-tools.md#testing-the-tools-against-a-database)).

```
python -m rlgym_platform.cli test-tools
python -m rlgym_platform.cli test-tools jibble
python -m rlgym_platform.cli test-tools jibble --database office_b
python -m rlgym_platform.cli test-tools hr --all-databases
python -m rlgym_platform.cli test-tools jibble --tool clock_in_basic --tool get_people
```

| Form | Tests |
|---|---|
| no gym named | every gym, each on its default database |
| `--database NAME` | on that seed database |
| `--all-databases` | on every seed database of each gym |
| `--tool NAME` (repeatable) | only those tools |

The output gives, per gym and database, the cases passed, failed and skipped, and the tools that passed
out of the tools tested. The command ends with an error status if anything failed, so it can be used in an
automated check.

## Accounts

```
python -m rlgym_platform.cli create-admin you@example.com --name "Your Name"
```

Creates an administrator, or promotes an existing account to administrator. The password (at least 12
characters) is taken from the `RLGYM_ADMIN_PASSWORD` setting when that is set — as it is in a Docker
installation — and otherwise asked for at the keyboard, where it is not shown while you type. Use this if
you are locked out, or to create the first administrator when none was set up at installation.

## Installation and maintenance

| Command | What it does | When |
|---|---|---|
| `gen-keys` | Prints fresh secret keys for the settings file. | Before putting an installation where others can reach it. |
| `migrate` | Brings the platform's record-keeping database up to date, and says which revision it is at afterwards. It only moves forward: to go back to an earlier state, restore a backup. | Done automatically when the Docker installation starts. |
| `seed` | Registers the built-in gyms and their tasks. With `--validate`, also validates every task that needs it, printing progress. | After adding a gym to the platform's folder; after changing a default database from the command line. |
| `cleanup` | Removes expired working databases ([chapter 14](14-admin-and-settings.md#storage-and-clean-up)). `--dry-run` only reports what would go; `--retention-days N` overrides the setting for this one time. | When disk space is short. It also runs by itself every night. |
| `schema-check` | Confirms the record-keeping database matches what the program expects. | When diagnosing a problem after an update. |
| `export-schemas` | Writes the exact formats of the platform's files (task, gym manifest and others) into the `schemas` folder. | For programmers who generate such files. |
| `revision` | Prepares a change to the record-keeping database's layout. | Platform developers only. |

## Gym developer commands

For building a gym ([chapter 13](13-building-a-gym.md)). These work on a gym *folder* and need no running
platform.

| Command | What it does |
|---|---|
| `gymctl import-mcp SOURCE DEST` | Builds a gym package from a folder of tool definitions and seed files. `SOURCE` is never modified. `--no-test` skips running the generated tests. |
| `gymctl validate PATH` | Runs every check on a gym package and prints a report. `--strict` applies the standard the built-in gyms meet; `--sandbox` runs the gym's code inside the security sandbox; `--json` prints the report for a program to read. |
| `gymctl test-tools GYM` | Runs the gym's tool tests. `GYM` is a folder, or the id of a built-in gym. `--seed NAME` for one seed database, `--all-seeds` for all, `--tool NAME` for particular tools, `-v` to see every case. |
| `gymctl reset-db GYM` | Rebuilds the gym's seed database(s) from the seed files, as a check that they build. `--seed NAME` for one; `--data-dir FOLDER` rebuilds them inside a platform's data folder instead of a temporary one. |
| `gymctl pack PATH` | Makes the ZIP file to upload. `-o FILE` chooses its name. |

A typical session while developing:

```
uv run gymctl import-mcp new-gyms/Jibble packages/gyms/jibble
uv run gymctl test-tools packages/gyms/jibble --all-seeds
uv run gymctl validate packages/gyms/jibble --strict
uv run gymctl pack packages/gyms/jibble
```

## Developer commands

For people changing the platform itself. They work the same on Windows, macOS and Linux:

```
uv run python scripts/dev.py <command>
```

| Command | What it does |
|---|---|
| `help` | Lists the commands. |
| `env` | Creates the settings file `.env` with freshly generated secrets. Needs nothing but Python. |
| `setup` | Installs everything needed for development. |
| `migrate`, `seed` | As the operator commands of the same name; `seed` also validates the tasks and creates the administrator named in `.env`. |
| `dev` | Starts the whole platform for development: the supporting services in Docker; the API, a worker and the web interface on your computer. |
| `api`, `worker` | Starts just that part. |
| `test` | Runs the automated tests of the program (several thousand; a few minutes). It uses up to 8 processes at once; add `-n 4` after the command to use fewer on a computer that is short of memory. |
| `test-fast` | A quicker subset. |
| `test-sandbox` | The tests that need Docker: they run deliberately hostile code in the sandbox and check that it is contained. |
| `test-web` | The tests of the web interface. |
| `lint` | Checks the program's source for mistakes of form. |
| `schemas` | Same as `export-schemas`. |
| `reset-gyms` | Same as the operator command. |
| `clean` | Removes temporary files left by the tools above. Data is untouched. |

The tests never start an AI model by themselves. A handful of them can talk to a real local model through
Ollama; they are skipped unless you name the model to use, because loading a model takes several gigabytes of
memory. To include them, set `RLGYM_OLLAMA_MODEL` to an installed model before running `test`; they ask
Ollama for a small context window (4096 tokens, or what `RLGYM_OLLAMA_NUM_CTX` says).

Two more, for the documentation you are reading:

```
uv run python scripts/gen_gym_docs.py
uv run python scripts/gen_web_handbook.py
```

The first writes the [gym reference](gyms/README.md) pages from the gyms. The second prepares the chapters for the
**Handbook** page of the application; run it after changing a chapter. With `--check` behind it, each of them
only reports whether its result is up to date.

## Using the platform from your own programs

Everything the browser does goes through the platform's **API** — a set of web addresses a program can
call. Sign in with an API key ([chapter 14](14-admin-and-settings.md#account--api-keys)). The
[API reference](../API.md) lists what is available, and a running installation serves an interactive
version of it.

Next: [when something does not work →](17-troubleshooting.md)
