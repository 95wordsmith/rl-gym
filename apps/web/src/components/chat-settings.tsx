"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { api } from "@/lib/api";
import { type ChatSettings, contextWindowOf, offeredTools } from "@/lib/chat";
import { estimateToolTokens } from "@/lib/schema";
import { cn, num, titleCase } from "@/lib/utils";

import { Notice } from "./common";
import { InitialStatePicker, PrincipalFields, ToolPolicyPicker } from "./environment-fields";
import { SystemMessageEditor } from "./system-message";
import { Badge, Card, CardBody, CardHeader, Field, Input, Select, Switch } from "./ui/primitives";

const KEYLESS = ["ollama", "openai_compatible"];
const optionalNumber = (value: string) => (value.trim() === "" ? null : Number(value));

/** Everything a chat session is made of. Used to create a session and to change one. */
export function ChatSettingsForm({ value, onChange }: { value: ChatSettings; onChange: (value: ChatSettings) => void }) {
  const set = (patch: Partial<ChatSettings>) => onChange({ ...value, ...patch });
  const gymId = value.gym.id;
  const gyms = useQuery({ queryKey: ["gyms"], queryFn: () => api("/gyms") });
  const gym = useQuery({ queryKey: ["gym", gymId], queryFn: () => api(`/gyms/${gymId}`), enabled: !!gymId });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });

  // The scripted provider only replays golden solutions: there is nobody to talk to.
  const usable: any[] = (models.data?.items ?? []).filter((item: any) => !item.is_scripted);
  const model = usable.find((item) => item.id === value.model_id);
  const providers = [...new Set(usable.map((item) => item.provider as string))];
  const tools: any[] = gym.data?.tools ?? [];
  const offered = offeredTools(tools, value.tool_policy);
  const toolTokens = estimateToolTokens(offered);
  const contextWindow = contextWindowOf(value, model);
  const tight = contextWindow !== null && toolTokens > contextWindow * 0.5;
  const gymDefault: string | undefined = gym.data?.system_message?.content;
  const [more, setMore] = React.useState(false);

  const chooseGym = (id: string) =>
    set({
      gym: { id, version: null },
      initial_state: { type: "gym_default" },
      episode: { ...value.episode, initial_time: null },
      acting_principal_override: null,
      tool_policy: { ...value.tool_policy, allowed_tools: null, denied_tools: [] },
      // The default of the old gym makes no sense in the new one; a text somebody wrote stays.
      system_message: value.system_message === gymDefault ? null : value.system_message,
    });

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader title="Model and environment" description="Who you talk to, and the world their tools work in." />
        <CardBody className="flex flex-col gap-3">
          <div className="grid gap-3 md:grid-cols-3">
            <Field
              label="Model"
              required
              hint={
                models.data && usable.length === 0 ? (
                  <>
                    No model yet. <Link href="/models" className="text-accent hover:underline">Add one under Models</Link>.
                  </>
                ) : model && !model.has_api_key && !KEYLESS.includes(model.provider) ? (
                  <span className="text-warning">No API key is stored for this model.</span>
                ) : contextWindow ? (
                  `Reads up to ${num(contextWindow)} tokens at a time`
                ) : undefined
              }
            >
              <Select value={value.model_id} onChange={(event) => set({ model_id: event.target.value })}>
                <option value="">Choose a model…</option>
                {value.model_id && models.data && !model && <option value={value.model_id}>(no longer exists)</option>}
                {providers.map((provider) => (
                  <optgroup key={provider} label={titleCase(provider)}>
                    {usable
                      .filter((item) => item.provider === provider)
                      .map((item) => (
                        <option key={item.id} value={item.id} disabled={!item.enabled}>
                          {item.display_name}
                          {item.enabled ? "" : " (disabled)"}
                        </option>
                      ))}
                  </optgroup>
                ))}
              </Select>
            </Field>
            <Field label="Gym" required hint={gym.data ? `${tools.length} tools · acting as ${gym.data.environment.principal?.name ?? gym.data.environment.acting_principal?.user_ref}` : undefined}>
              <Select value={gymId} onChange={(event) => chooseGym(event.target.value)}>
                <option value="">Choose a gym…</option>
                {(gyms.data?.items ?? []).filter((item: any) => item.active_version).map((item: any) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Gym version">
              <Select value={value.gym.version ?? ""} onChange={(event) => set({ gym: { id: gymId, version: event.target.value || null } })} disabled={!gym.data}>
                <option value="">Active version{gym.data ? ` (${gym.data.active_version})` : ""}</option>
                {(gym.data?.versions ?? []).filter((version: any) => ["active", "archived"].includes(version.status)).map((version: any) => (
                  <option key={version.version} value={version.version}>
                    {version.version} · {version.status}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          {tight && (
            <Notice tone="warning">
              The descriptions of the {offered.length} tools take about {num(toolTokens)} tokens in every step, and this model reads {num(contextWindow)} in total.{" "}
              {toolTokens > contextWindow! * 0.9 ? "They do not fit" : "That leaves little room for the conversation"}:{" "}
              <button type="button" className="underline" onClick={() => setMore(true)}>
                offer fewer tools or enlarge the context window
              </button>
              .
            </Notice>
          )}
          {gymId && (
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted">Starting database</p>
              <InitialStatePicker gym={gym.data} gymId={gymId} value={value.initial_state} onChange={(initial_state) => set({ initial_state })} />
            </div>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="System message" description="The model's job description. The gym's own rules and the list of tools are added automatically." />
        <CardBody>
          <SystemMessageEditor value={value.system_message ?? gymDefault ?? ""} onChange={(system_message) => set({ system_message })} gymName={gym.data?.name} gymDefault={gymDefault} height={220} />
        </CardBody>
      </Card>

      <Card>
        <button type="button" aria-expanded={more} onClick={() => setMore(!more)} className="flex w-full items-center gap-2 px-3.5 py-2.5 text-left">
          <ChevronRight className={cn("size-4 shrink-0 text-muted transition-transform", more && "rotate-90")} />
          <span className="text-[13px] font-semibold">More settings</span>
          <span className="truncate text-xs text-muted">tools, limits, temperature, context window, clock, acting user</span>
          {gym.data && (
            <span className="ml-auto flex shrink-0 gap-1">
              <Badge tone={tight ? "warning" : "neutral"}>
                {offered.length} of {tools.length} tools
              </Badge>
              {!value.tool_policy.allow_writes && <Badge tone="info">read-only</Badge>}
            </span>
          )}
        </button>
        {more && (
          <CardBody className="flex flex-col gap-4 border-t border-border">
            <div>
              <p className="mb-2 text-xs font-medium text-muted">Limits for the answer to one message</p>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                {(
                  [
                    ["max_steps", "Max steps", "Model replies"],
                    ["max_tool_calls", "Max tool calls", ""],
                    ["max_seconds", "Max time (seconds)", ""],
                    ["max_tokens", "Max tokens", "Read and written"],
                  ] as const
                ).map(([key, label, hint]) => (
                  <Field key={key} label={label} hint={hint}>
                    <Input type="number" min={1} value={value.limits[key]} onChange={(event) => set({ limits: { ...value.limits, [key]: Number(event.target.value) } })} />
                  </Field>
                ))}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Field label="Temperature" hint="Empty = the model's setting">
                <Input type="number" step={0.1} min={0} max={2} value={value.sampling.temperature ?? ""} onChange={(event) => set({ sampling: { ...value.sampling, temperature: optionalNumber(event.target.value) } })} />
              </Field>
              <Field label="Max output tokens" hint="Empty = the model's setting">
                <Input type="number" min={1} value={value.sampling.max_output_tokens ?? ""} onChange={(event) => set({ sampling: { ...value.sampling, max_output_tokens: optionalNumber(event.target.value) } })} />
              </Field>
              <Field label="Context window" hint={model?.provider === "ollama" ? "Smaller = less memory on your machine" : "Empty = the model's setting"}>
                <Input type="number" min={1024} step={1024} placeholder={contextWindow ? String(contextWindow) : undefined} value={value.context_window ?? ""} onChange={(event) => set({ context_window: optionalNumber(event.target.value) })} />
              </Field>
              <Field label="Seed" hint="For tools that use randomness">
                <Input type="number" value={value.episode.seed} onChange={(event) => set({ episode: { ...value.episode, seed: Number(event.target.value) } })} />
              </Field>
              <Field label="Frozen start time" hint="ISO 8601; empty = the gym's default" className="col-span-2">
                <Input value={value.episode.initial_time ?? ""} placeholder={gym.data?.environment?.initial_time} onChange={(event) => set({ episode: { ...value.episode, initial_time: event.target.value || null } })} />
              </Field>
              <PrincipalFields gymId={gymId} initialState={value.initial_state} value={value.acting_principal_override} onChange={(acting_principal_override) => set({ acting_principal_override })} />
            </div>
            <Switch id="chat-allow-writes" label="Allow tools that change the database" checked={value.tool_policy.allow_writes} onCheckedChange={(allow_writes) => set({ tool_policy: { ...value.tool_policy, allow_writes } })} />
            <ToolPolicyPicker tools={tools.map((tool) => tool.name)} value={value.tool_policy} onChange={(patch) => set({ tool_policy: { ...value.tool_policy, ...patch } })} />
            {gym.data && (
              <p className="text-xs text-subtle">
                The {offered.length} offered tools take about {num(toolTokens)} tokens of the model&apos;s context in every step.
              </p>
            )}
          </CardBody>
        )}
      </Card>
    </div>
  );
}
