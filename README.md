# Agentic RL Environment Platform

Build simulated applications ("gyms") with their own database and tools, give language-model agents tasks in
them, watch the agents work, and score the result from the **final state of the environment** — not from what
the agent says it did.

- **Gyms** — nineteen applications: five written for the platform (helpdesk, messaging, CRM, project
  management, e-commerce) and fourteen imported from MCP tool definitions and exported data (ITSM, HR service
  delivery, Freshdesk, Jibble, DoorDash, PayPal, Workday, Calendly, HiBob, Microsoft Teams, Amazon, Walmart,
  Confluence, Slack). Together 1,862 tools, 914 tables, about 206,000 seeded records and 162 ready-made
  tasks with reference solutions. Import another with
  `gymctl import-mcp`, or upload your own as a ZIP package; uploaded code runs only in a sandbox.
- **Seed databases** — a gym can have several starting databases. Adding one is uploading a `.sql` script or
  a SQLite file that fits the gym's schema; any of them can be reset to its seed at any time, chosen as the
  gym's default, or named by a task as its starting state.
- **Tool tests** — every gym carries data-driven test cases (6,691 in total) that run its tools against any
  of its databases, from the UI, the API or the command line.
- **Tool Explorer** — call any tool by hand: its description with types and allowed values, and arguments that
  are already filled in with values that work on the open database.
- **Task form that proves the task** — solve the task by performing the tool calls, run each verifier before and
  after that golden solution, and validate the whole task, all before it is saved.
- **Chat** — talk to a model inside a gym over any number of follow-up messages and watch every step. Sessions
  keep their own settings and database copy, and can be reset, duplicated and deleted.
- **Task reviews** — automatic checks for weak tasks, optionally with the opinion of a model you choose, and a
  history per task.
- **Uniform environment contract** — `reset / step / close` with observations, rewards, `terminated` /
  `truncated`, deterministic seeds, isolated per-run databases, content-addressed snapshots and row-level
  diffs. Also over HTTP, for external RL trainers.
- **Agents** — Ollama, OpenAI, Anthropic, Gemini and any OpenAI-compatible endpoint, with native tool calling
  or a ReAct text fallback, limits, retries, pause / stop / cancel and token + cost tracking.
- **Evaluation** — SQL, state-diff (collateral damage), tool-output, composite and Python (sandboxed) verifiers;
  oracle validation proves a task is solvable, non-trivial and deterministic before it counts.
- **Rollouts** — tasks × models × repeats with success rate, pass@k, pass^k, failure breakdowns, and exports
  (CSV / JSON / training JSONL in native, OpenAI and Anthropic message formats).
- **UI** — live run monitoring (SSE), database browser with change highlighting, run comparison, dashboard,
  analytics, gym registration wizard, users / roles / audit log, and the handbook with a search.

**New here? Read the [handbook](docs/handbook/README.md)** — every feature and workflow explained in plain
language, with a page per gym. The application shows the same handbook under **Handbook**; the book symbol at the
top of a page opens the fitting chapter.

Status, what was verified and how, and what is not done: **[PROGRESS.md](PROGRESS.md)**.

## Quick start (Docker)

Requirements: Docker (with Compose v2). Optional: [Ollama](https://ollama.com) for local models.

Create `.env` with freshly generated secrets (any Python 3 will do; nothing is installed):

```
python scripts/dev.py env
```

Then open `.env` and set `RLGYM_ADMIN_EMAIL` and `RLGYM_ADMIN_PASSWORD` (at least 12 characters) for the first
administrator. Without Python, copy `.env.example` to `.env` and fill in the four required values yourself
(`RLGYM_ENCRYPTION_KEY` is the url-safe base64 of 32 random bytes).

```
docker compose up --build
```

| Service | Address |
|---|---|
| Web UI | http://localhost:3000 |
| API + interactive docs | http://localhost:8000/api/docs |
| PostgreSQL (metadata) | localhost:5433 |
| Redis | localhost:6379 |

The first start applies the database migrations, registers the built-in gyms, builds their databases and
validates all 106 ready-made tasks (several minutes; tasks show "Validating…" until then).

**Local models:** containers reach Ollama on the host through `host.docker.internal:11434`. Ollama listens on
127.0.0.1 by default, which containers cannot reach — start it with `OLLAMA_HOST=0.0.0.0` (mind your
firewall), or use the development setup below, where the API and worker run on the host.

## First steps in the UI

1. Sign in with the administrator from `.env`.
2. **Models → Register model**: pick *Ollama* and one of your installed models (or a hosted provider and its
   API key), press *Test connection*, save.
3. **Chat → New session**: choose the model, a gym and a seed database, and ask for something. Every tool call
   and every changed row appears in the conversation.
4. **Tasks**: open a validated task of a built-in gym, press **Run**, choose the model. The run page streams
   the trajectory live; the *Environment state* tab shows the rows the agent changed; *Evaluation* shows each
   verifier with expected and actual values. **Review** looks for weak points of the task itself.
5. **Tasks → New task**: write the request, solve it in section H, try the verifiers in section I, check the
   whole task in section J, save.
6. **Rollouts & Benchmarks → New rollout**: run a benchmark (e.g. `helpdesk-v1`) with several repeats to get
   pass@k / pass^k.
7. **Tools**: call any tool by hand in an isolated environment instance and see the state diff.
8. **Gyms → a gym → Databases**: see its seed databases, add one from a file, reset one, choose the default,
   and run the gym's tool tests against any of them.
9. **Gyms → Register gym**: download the example package, upload it, validate it in the sandbox, activate it.

The model called *Scripted oracle replay (testing only)* is not a model: it replays a task's reference
solution to test the pipeline. Its runs are labelled everywhere and are excluded from the dashboard, analytics
and training exports unless you switch them on.

## Development setup

Requirements: Python 3.11+ with [uv](https://docs.astral.sh/uv/), Node.js 20+, Docker (for Postgres, Redis and
the sandbox).

```
make setup        # uv sync, web dependencies, .env with fresh secrets, sandbox image
make seed         # start Postgres + Redis, migrate, register gyms, validate oracle tasks, create the admin
make dev          # API (reload) + worker + web UI on the host; Ctrl+C stops them
make test         # the Python test-suite: unit, gyms, integration, security
make reset-gyms   # rebuild every gym's template database from its seed
```

No `make` (Windows)? Every target is `uv run python scripts/dev.py <target>` — for example
`uv run python scripts/dev.py test`.

The test-suite never loads an AI model on its own. The few tests that talk to a real Ollama model are skipped
unless `RLGYM_OLLAMA_MODEL=<installed model>` is set (they request a 4096-token context; `RLGYM_OLLAMA_NUM_CTX`
changes it). `test` uses at most 8 worker processes; pass `-n 4` after it to use fewer.

More commands:

| Command | What it does |
|---|---|
| `make test-sandbox` | sandbox containment + gym upload flow in real containers (needs Docker) |
| `make test-web` | web UI type-check, lint, unit tests |
| `cd apps/web && npm run e2e` | browser tests of the real UI against an isolated test API (`E2E_BROWSER_CHANNEL=msedge` or `chrome` uses an installed browser; otherwise `npx playwright install chromium` once) |
| `make lint` | ruff |
| `make schemas` | re-export the JSON Schemas of all contracts to `schemas/` |
| `uv run gymctl validate <path> [--sandbox] [--strict]` | validate a gym package |
| `uv run gymctl import-mcp <source> <dest>` | build a gym package from MCP tool definitions and seed `.sql` files |
| `uv run gymctl test-tools <gym> [--seed ID \| --all-seeds] [--tool NAME]` | run a gym's tools against its database(s) |
| `uv run gymctl reset-db <gym> [--seed ID]` | rebuild a gym's database(s) from the seed files |
| `uv run gymctl pack <path>` | build the ZIP for upload |
| `uv run python -m rlgym_platform.cli --help` | operator commands: `migrate`, `create-admin`, `seed`, `cleanup`, `gen-keys`, `list-seeds`, `add-seed`, `set-default-seed`, `remove-seed`, `reset-gyms`, `test-tools`, … |
| `uv run python scripts/gen_gym_docs.py [--check]` | regenerate the per-gym reference pages of the handbook |
| `uv run python scripts/gen_web_handbook.py [--check]` | prepare the handbook for the application; run it after every change in `docs/handbook` |

## Driving an environment over HTTP

```
POST /envs                      {"gym_id": "helpdesk", "seed": 7}     → instance id + first observation
POST /envs/{id}/step            {"tool_name": "get_ticket", "arguments": {"ticket_id": "T-1107"}}
POST /envs/{id}/step            {"type": "final_answer", "content": "Done."}
POST /envs/{id}/reset           {"seed": 7}
POST /envs/{id}/close
```

`step` returns `{observation, reward, terminated, truncated, info}`. Create the instance with
`{"task_id": "..."}` to have the task's verifiers score the episode on the final step. Authenticate with an
API key (Settings → API keys): `Authorization: Bearer rlg_…`. See [docs/API.md](docs/API.md).

## Repository layout

```
packages/core          contracts (Pydantic) + JSON Schema export
packages/sdk           what gym code is written against (ToolContext, errors, database helpers)
packages/toolexec      tool registry, validation, permissions, execution pipeline, output truncation
packages/envruntime    environments, isolation, snapshots, diffs, gym packages, SQL guard
packages/evaluation    verifiers and evaluation reports
packages/providers     model adapters (Ollama, OpenAI, Anthropic, Gemini, OpenAI-compatible, scripted)
packages/agent         the agent loop, oracle validation, gymctl
packages/platformsvc   platform services: persistence, auth, tasks, runs, chat, reviews, rollouts, analytics, exports
packages/gyms/*        the nineteen gyms (five hand-written, fourteen imported — each imported one keeps its
                       import.json settings and an IMPORT_REPORT.md)
new-gyms/              the source material of the first seven imported gyms (tool definitions + seed SQL; read-only input)
gyms-latest/           the source material of the seven newer imported gyms (same form; read-only input)
services/api           FastAPI application
services/worker        Arq worker (runs, chat answers, batches, validations, reviews, clean-up)
sandbox/               harness (inside the container), runner service, image
apps/web               Next.js UI
examples/gym-package   a small complete gym to copy from
schemas/               exported JSON Schemas
tests/                 unit · gyms · integration · security · sandbox
docs/                  PLAN, DECISIONS, GYM_PACKAGE_SPEC, API, SECURITY
docs/handbook/         the plain-language handbook (18 chapters, glossary, one page per gym); also shown in the UI
```

## Documentation

- **[docs/handbook/](docs/handbook/README.md) — the handbook: what everything is and how to use it, written
  for readers without a technical background**
- [docs/PLAN.md](docs/PLAN.md) — architecture and build plan
- [docs/DECISIONS.md](docs/DECISIONS.md) — decision log
- [docs/GYM_PACKAGE_SPEC.md](docs/GYM_PACKAGE_SPEC.md) — how to write a gym
- [docs/API.md](docs/API.md) — HTTP API overview
- [docs/SECURITY.md](docs/SECURITY.md) — security model and residual risks

## Troubleshooting

- **Runs stay "Queued"** — no worker is running (sidebar: *Workers offline*). `docker compose ps worker`, or
  start one with `make worker`.
- **"Connection failed" for an Ollama model in Docker** — see *Local models* above.
- **Uploaded gyms cannot be validated** — the sandbox is unavailable (sidebar: *Sandbox offline*): the
  `sandbox-runner` service must be up and the `rlgym-sandbox` image built (`docker compose up` does both).
- **Port 5432 is taken** — the stack publishes Postgres on 5433 for that reason; change `RLGYM_POSTGRES_PORT`.
- **Windows: `localhost` connection timeouts to Postgres/Redis** — use `127.0.0.1` in connection URLs
  (`scripts/dev.py` already does).
