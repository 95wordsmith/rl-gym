# Team To-Do Lists — example gym package

A deliberately small gym that shows everything a package needs. Copy this folder, rename the `id` in
`gym.json`, and replace the schema, seed, tools and tasks with your own application.

The full reference is `docs/GYM_PACKAGE_SPEC.md`.

## What is in the package

| Path | Purpose |
|---|---|
| `gym.json` | Manifest: identity, database, acting principal, roles and permissions, limits. |
| `database/schema.sql` | The gym's own tables (SQLite). |
| `seed/generate.py` | `seed(db, rng, initial_time)` builds the template database deterministically. |
| `tools/tools.json` | Tool names, descriptions, JSON Schemas for input and output, permissions. |
| `tools/*.py` | One Python function per tool: `tool(ctx, **arguments) -> dict`. |
| `environment/INSTRUCTIONS.md` | Text added to the agent's system message for every task of this gym. |
| `environment/system_message.md` | The system message that new tasks and chats of this gym start from. |
| `environment/init.py` | Optional `on_reset(ctx)` hook; its return value is shown in the first observation. |
| `environment/views.json` | Named read-only queries for the database browser. |
| `verifiers/` | Reusable verifier templates and Python verifier sources. |
| `tests/tool_cases.json` | Unit tests for every tool (success, invalid input, permission, state machine). |
| `tests/oracle_tasks/*.json` | Tasks with verifiers and an oracle solution that must reach reward 1.0. |

## The application

Shared to-do lists for a small team: 8 users, 5 lists (one archived), 158 tasks and their audit trail.

Tools: `list_lists`, `search_users`, `search_tasks` (paginated), `get_task`, `create_task`,
`update_task_status`, `assign_task`.

Rules the tools enforce:

- Status moves: `open → in_progress | done`, `in_progress → open | done`, `done → open`. A finished task
  cannot go straight back to `in_progress` (`INVALID_TRANSITION`).
- Archived lists are read-only (`CONFLICT`).
- Tasks can only be assigned to active members with write access (`CONFLICT`).
- The `viewer` role cannot change anything (`PERMISSION_DENIED`).

Deliberate distractors: two tasks with almost the same title, two users called Sam Rivera / Sam Riviera, two
customers called Harbor Foods / Harbor Freight, and one user who has left the team.

## Check the package

```
uv run gymctl validate examples/gym-package/todo_list            # everything except Python verifiers
uv run gymctl validate examples/gym-package/todo_list --sandbox  # the same checks inside the sandbox container
uv run gymctl pack examples/gym-package/todo_list                # writes todo_list-1.0.0.zip for upload
```

`medium_hand_over_departed` uses a **Python verifier** (`verifiers/reassigned_from_inactive.py`). Python
verifiers and the code of uploaded packages only ever run inside the sandbox, so that task validates with
`--sandbox` (or after uploading the package in the UI: Gyms → Register gym).

## Writing your own

1. Start from the schema and the seed. Seed look-alike records so that tasks cannot be solved by guessing.
2. Declare each tool in `tools.json` first (precise descriptions, strict `additionalProperties: false`),
   then implement it. Raise the errors from `rlgym_sdk`; never return free-text failures.
3. Write tool cases for every rule you enforce.
4. Write tasks whose verifiers check the **final state**, and always include a `state_diff` verifier with
   `allowed_changes`, so side effects on other records fail the task.
5. Run `gymctl validate` until it reports `VALID`, then upload the ZIP.
