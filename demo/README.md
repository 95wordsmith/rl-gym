# RL Gym Platform — browser-only demo

A static copy of the platform's web UI that runs entirely in the browser, for hosting on Vercel (or any static
host). It has no backend, no sign-in and no AI model. For the full platform, see the
[repository README](../README.md#quick-start-docker).

## What it shows

| Page | What is real | What is replayed or scripted |
|---|---|---|
| Gyms | all 12 gyms: manifests, instructions, roles, tools, README | — |
| Databases | every gym's real seed database, opened with [sql.js](https://sql.js.org) (SQLite/WebAssembly); browse or run any SQL | — |
| Tools | every tool and its JSON schema | calls replay recordings of the **real tool code** (results and row-level diffs) |
| Gym → Tool tests | the gyms' data-driven tool-test reports, produced by the real test runner | — |
| Tasks | all ready-made tasks and verifiers; SQL verifiers run **live** on the in-browser database before and after the replay | the reference solution replays recorded real tool calls; the evaluation is the real evaluator's report |
| Chat | the tool calls and their database changes are real recordings | the assistant's words are scripted ([`scripts/chat_scripts.py`](scripts/chat_scripts.py)) |
| Rollouts & Analytics | task-suite statistics | rollout charts use **illustrative** numbers and are labelled so |
| Handbook | the complete handbook of the platform | — |

## Deploy on Vercel

The repository root has a `vercel.json` that builds this folder, so importing the repository (this branch) needs
no settings:

1. Push this branch to GitHub.
2. In Vercel: **Add New → Project**, import the repository, choose this branch as the production branch (or
   deploy it as a preview), and press **Deploy**.

Alternatively set **Root Directory** to `demo` in the project settings; `demo/vercel.json` then applies.
The output is plain static files in `demo/out`, so any static host works too.

## Run locally

```
cd demo
npm install
npm run dev          # http://localhost:3100
npm run build        # static site in out/
```

## Refresh the recorded data

`public/data` is produced by running the real platform packages locally (no model is loaded):

```
uv run python demo/scripts/record_demo_data.py            # all gyms, tasks and chats
uv run python demo/scripts/record_demo_data.py helpdesk   # one gym
```

It rebuilds each gym's seed database in a temporary folder, runs the tool tests, records sample calls of every
tool, replays every task's reference solution through the environment and the evaluator, and replays the scripted
chats. Nothing outside `demo/public/data` is written.
