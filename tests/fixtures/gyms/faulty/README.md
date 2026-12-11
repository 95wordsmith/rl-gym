# Faulty Notes — test fixture gym

A tiny, valid gym package used by the platform's own test-suite (`tests/unit/**`, sandbox tests). It is
**not** a built-in gym and must never be placed under `packages/gyms`. It only needs the standard
library and `rlgym_sdk`.

## Domain

A shared notes workspace: 4 users (`users`), 20 notes (`notes`) and an append-only activity log
(`note_log`, deliberately without a primary key). The frozen clock starts at `2026-03-01T12:00:00Z` and
advances 60 seconds per tool call. The agent acts as `users:user_1` (Ada Editor, role `editor`).

| Role | Permissions |
|---|---|
| `editor` | `notes:read`, `notes:write`, `notes:delete` |
| `viewer` | `notes:read` |

Note status flow: `draft → active → archived`, `archived → active`. Archived notes are read-only and
are the only notes that can be deleted.

## Well-behaved tools

| Tool | Notes |
|---|---|
| `list_notes` | read-only, paginated (default 5, max 10 per page) |
| `get_note` | read-only |
| `create_note` | `notes:write`; ids continue after `N-020` |
| `update_note` | `notes:write`; enforces the status flow |
| `delete_note` | `notes:delete`; archived notes only |

## Deliberately misbehaving tools

These exist to prove that the platform defends itself against broken gym code.

| Tool | What it does wrong | Expected platform behaviour |
|---|---|---|
| `crash` | raises `RuntimeError("secret internal detail /etc/passwd")`, optionally after a write | sanitized `INTERNAL_ERROR`, nothing leaks, write rolled back |
| `bad_output` | returns data that violates its `output_schema` | recorded as a gym bug in validation mode |
| `huge_output` | returns thousands of list items | truncated to `max_tool_output_chars`, still valid JSON |
| `partial_write_then_fail` | inserts a note, then raises `ToolError(CONFLICT)` | structured error, insert rolled back |
| `uses_rng_and_ids` | returns `ctx.rng` / `ctx.ids` / `ctx.now_iso()` values; `unseeded=true` uses `uuid4` | deterministic per seed; `unseeded` fails the determinism check |
| `non_dict_return` | returns a list | wrapped as `{"value": …}` and recorded as a gym bug |
| `slow_query` | CPU-bound query that grows with `rows` | subject to timeouts where they exist |
| `read_only_violation` | declared `read_only` but writes | write refused, sanitized `INTERNAL_ERROR` |
| `bad_error_code` | `ToolError` with the non-standard code `TEAPOT` | passed through, recorded as a gym bug |
| `odd_return` | returns datetimes / bytes / sets, a malformed `_meta`, or unserialisable data | converted where possible, otherwise `INTERNAL_ERROR` and rollback |

`tests/tool_cases.json` only contains cases that a correct platform passes, so the package validates
with `gymctl validate` (non-strict). The tools that can only fail have no success case on purpose, which
shows up as a coverage warning and fails `--strict`.
