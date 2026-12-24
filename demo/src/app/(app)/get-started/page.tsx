"use client";

import { ExternalLink, GitFork } from "lucide-react";

import { PageHeader } from "@/components/common";
import { Markdown } from "@/components/markdown";
import { Button, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { GITHUB_URL } from "@/lib/demo-data";

const SETUP = `
This site is a browser-only demo. The full platform runs on your own machine or server: a FastAPI service, a
worker that runs agents, PostgreSQL, Redis, a Docker sandbox for uploaded code, and this web UI.

## Quick start with Docker

Requirements: Docker with Compose v2. Optional: [Ollama](https://ollama.com) for local models.

1. Clone the repository: \`git clone ${GITHUB_URL}.git\`
2. Create \`.env\` with fresh secrets: \`python scripts/dev.py env\`
3. Open \`.env\` and set \`RLGYM_ADMIN_EMAIL\` and \`RLGYM_ADMIN_PASSWORD\` for the first administrator.
4. Start everything: \`docker compose up --build\`
5. Open **http://localhost:3000** and sign in.

The first start applies the migrations, registers the built-in gyms, builds their databases and validates all
ready-made tasks (several minutes).

## First steps

1. **Models → Register model**: pick Ollama and one of your installed models (or a hosted provider and its key), test the connection, save.
2. **Chat → New session**: choose the model, a gym and a seed database, and ask for something.
3. **Tasks**: open a validated task, press **Run**, choose the model, and watch the trajectory stream live.
4. **Rollouts & Benchmarks → New rollout**: run a benchmark with several repeats to get pass@k / pass^k.
5. **Gyms → Register gym**: upload your own gym package; it is validated in the sandbox before it can be used.

## Development setup

Python 3.11+ with uv, Node.js 20+, Docker. \`make setup\`, \`make seed\`, \`make dev\` — on Windows,
\`uv run python scripts/dev.py <target>\`. The full instructions, the API and the security model are in the
repository's README and in the handbook.
`;

export default function GetStartedPage() {
  return (
    <div>
      <PageHeader
        title="Run it yourself"
        description="Everything in this demo — and live models, rollouts, uploads, users and API keys — in the full platform."
        actions={
          <Button asChild variant="primary">
            <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer">
              <GitFork /> Open the GitHub repository <ExternalLink />
            </a>
          </Button>
        }
      />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <Card>
          <CardBody className="px-5 py-4">
            <Markdown source={SETUP} anchors className="max-w-3xl text-[13.5px] leading-relaxed" />
          </CardBody>
        </Card>
        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader title="What this demo shows" />
            <CardBody className="text-xs text-muted">
              <ul className="list-disc space-y-1 pl-4">
                <li>All 12 gyms with their real seed databases, opened in the browser with SQLite/WebAssembly</li>
                <li>Every tool with its schema; recorded calls of the real tools with their results and row changes</li>
                <li>The gyms&apos; tool-test reports, as the platform produced them</li>
                <li>All ready-made tasks, their verifiers run live on the database, and replays of their reference solutions with the real evaluation</li>
                <li>Scripted chat sessions whose tool calls are real recordings</li>
                <li>The complete handbook</li>
              </ul>
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="What needs the full platform" />
            <CardBody className="text-xs text-muted">
              <ul className="list-disc space-y-1 pl-4">
                <li>Running real models (Ollama, OpenAI, Anthropic, Gemini, OpenAI-compatible)</li>
                <li>Live runs with pause / stop, rollouts and benchmarks, analytics of real results</li>
                <li>Creating and validating your own tasks, AI task reviews</li>
                <li>Uploading gyms and seed databases, snapshots</li>
                <li>Users, roles, audit log, API keys and the HTTP environment API for RL trainers</li>
              </ul>
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
