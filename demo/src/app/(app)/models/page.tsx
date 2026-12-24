"use client";

import { Bot, Plus } from "lucide-react";

import { Notice, PageHeader } from "@/components/common";
import { Tooltip } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { Table, Td, Th, Tr } from "@/components/ui/table";

const PROVIDERS = [
  { name: "Ollama", text: "Local models on your own machine. Native tool calling where the model supports it, a ReAct text fallback where it does not; context size and options per model." },
  { name: "OpenAI", text: "Hosted GPT models with native function calling. API keys are stored encrypted and never shown again." },
  { name: "Anthropic", text: "Claude models with native tool use, including reasoning summaries where the model provides them." },
  { name: "Google Gemini", text: "Gemini models with function calling." },
  { name: "OpenAI-compatible", text: "Any endpoint that speaks the OpenAI chat API: vLLM, LM Studio, OpenRouter, Together, your own server…" },
  { name: "Scripted oracle replay", text: "Not a model: replays a task's reference solution to test the pipeline. Its runs are labelled everywhere and left out of analytics and training exports." },
];

const DEMO_MODELS = [
  { name: "Scripted demo model", provider: "demo", mode: "scripted chat replay", note: "Plays the scripted chat sessions of this demo." },
  { name: "Scripted oracle replay (testing only)", provider: "scripted", mode: "reference solution", note: "Replays tasks' reference solutions." },
];

export default function ModelsPage() {
  return (
    <div>
      <PageHeader
        title="Models"
        description="Register the models agents run on. Each has a provider, its settings, limits, retries and cost per token, and can be tested before it is saved."
        actions={
          <Tooltip content="Registering a model needs the full platform (and your own API key or a local Ollama).">
            <span>
              <Button variant="primary" disabled>
                <Plus /> Register model
              </Button>
            </span>
          </Tooltip>
        }
      />
      <Notice className="mb-4">No model runs in this demo, so nothing is sent anywhere and nothing costs money. Chat answers here are scripted; the tool calls in them are real recordings.</Notice>
      <Card className="mb-5">
        <CardHeader title="Models in this demo" />
        <Table>
          <thead>
            <tr>
              <Th>Name</Th>
              <Th>Provider</Th>
              <Th>Mode</Th>
              <Th>Notes</Th>
            </tr>
          </thead>
          <tbody>
            {DEMO_MODELS.map((m) => (
              <Tr key={m.name}>
                <Td className="font-medium">
                  <span className="inline-flex items-center gap-2">
                    <Bot className="size-4 text-muted" /> {m.name}
                  </span>
                </Td>
                <Td>
                  <Badge tone="violet">{m.provider}</Badge>
                </Td>
                <Td className="text-xs">{m.mode}</Td>
                <Td className="text-xs text-muted">{m.note}</Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      </Card>
      <h2 className="mb-2 text-[13px] font-semibold">Providers of the full platform</h2>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {PROVIDERS.map((p) => (
          <Card key={p.name}>
            <CardBody>
              <p className="text-[13px] font-semibold">{p.name}</p>
              <p className="mt-1 text-xs text-muted">{p.text}</p>
            </CardBody>
          </Card>
        ))}
      </div>
    </div>
  );
}
