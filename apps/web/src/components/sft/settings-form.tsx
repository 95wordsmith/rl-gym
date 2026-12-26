"use client";

import { useQuery } from "@tanstack/react-query";
import * as React from "react";

import { api } from "@/lib/api";
import type { SftSettings } from "@/lib/sft";

import { InitialStatePicker, PrincipalFields, ToolPolicyPicker } from "../environment-fields";
import { SystemMessageEditor } from "../system-message";
import { Card, CardBody, CardHeader, Field, Input, Select, Switch } from "../ui/primitives";

/**
 * The environment of a trajectory: gym, starting database, clock, acting user, instructions and offered tools.
 * `fallbackMessage` is what the server fills in when no system message is written: the project's default.
 * `platformStates`: also offer snapshots, uploaded databases and the results of runs as a start. Those lists belong to
 * the platform pages, which annotators do not reach.
 */
export function SftSettingsForm({
  value,
  onChange,
  fallbackMessage,
  preferredGyms,
  platformStates = true,
}: {
  value: SftSettings;
  onChange: (value: SftSettings) => void;
  fallbackMessage?: string | null;
  preferredGyms?: string[];
  platformStates?: boolean;
}) {
  const set = (patch: Partial<SftSettings>) => onChange({ ...value, ...patch });
  const gymId = value.gym.id;
  // The catalog holds what the form needs and nothing a model would not be told: no table contents, no verifiers.
  const gyms = useQuery({ queryKey: ["sft-catalog-gyms"], queryFn: () => api("/sft/catalog/gyms") });
  const gym = useQuery({ queryKey: ["sft-catalog-gym", gymId], queryFn: () => api(`/sft/catalog/gyms/${gymId}`), enabled: !!gymId });
  const toolNames: string[] = (gym.data?.tools ?? []).map((tool: any) => tool.name);
  const gymDefault: string | undefined = gym.data?.system_message?.content;
  const usual = fallbackMessage || gymDefault;
  const active: any[] = (gyms.data?.items ?? []).filter((item: any) => item.active_version);
  const preferred = active.filter((item) => preferredGyms?.includes(item.id));
  const others = active.filter((item) => !preferredGyms?.includes(item.id));

  const chooseGym = (id: string) =>
    set({
      gym: { id, version: null },
      initial_state: { type: "gym_default" },
      episode: { ...value.episode, initial_time: null },
      acting_principal_override: null,
      tool_policy: { ...value.tool_policy, allowed_tools: null, denied_tools: [] },
      system_message: null,
    });

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader title="Environment" description="The world the conversation takes place in. The trajectory gets a fresh copy of the starting database." />
        <CardBody className="flex flex-col gap-3">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Gym" required hint={gym.data ? `${toolNames.length} tools` : undefined}>
              <Select aria-label="Gym" value={gymId} onChange={(event) => chooseGym(event.target.value)}>
                <option value="">Choose a gym…</option>
                {preferred.length > 0 && (
                  <optgroup label="Gyms of this project">
                    {preferred.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </optgroup>
                )}
                {preferred.length > 0 ? (
                  <optgroup label="Other gyms">
                    {others.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </optgroup>
                ) : (
                  others.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))
                )}
              </Select>
            </Field>
            <Field label="Gym version">
              <Select value={value.gym.version ?? ""} onChange={(event) => set({ gym: { id: gymId, version: event.target.value || null } })} disabled={!gym.data}>
                <option value="">Active version{gym.data ? ` (${gym.data.active_version})` : ""}</option>
                {(gym.data?.versions ?? [])
                  .filter((version: any) => ["active", "archived"].includes(version.status))
                  .map((version: any) => (
                    <option key={version.version} value={version.version}>
                      {version.version} · {version.status}
                    </option>
                  ))}
              </Select>
            </Field>
          </div>
          {gymId && (
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted">Starting database</p>
              <InitialStatePicker gym={gym.data} gymId={gymId} value={value.initial_state} onChange={(initial_state) => set({ initial_state })} kinds={platformStates ? undefined : ["gym_default", "seed_database"]} />
            </div>
          )}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Field label="Frozen start time" hint="ISO 8601; empty = the gym's default" className="col-span-2">
              <Input value={value.episode.initial_time ?? ""} placeholder={gym.data?.environment?.initial_time} onChange={(event) => set({ episode: { ...value.episode, initial_time: event.target.value || null } })} />
            </Field>
            <Field label="Seed" hint="For tools that use randomness">
              <Input type="number" value={value.episode.seed} onChange={(event) => set({ episode: { ...value.episode, seed: Number(event.target.value) } })} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <PrincipalFields gymId={gymId} initialState={value.initial_state} value={value.acting_principal_override} onChange={(acting_principal_override) => set({ acting_principal_override })} />
          </div>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="System message" description="The assistant's job description. The gym's own rules and the list of tools are added automatically." />
        <CardBody>
          <SystemMessageEditor value={value.system_message ?? usual ?? ""} onChange={(system_message) => set({ system_message })} gymName={gym.data?.name} gymDefault={usual} height={200} />
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Allowed tools" description="The tools the assistant is offered. A call to another tool is refused by the environment." />
        <CardBody className="flex flex-col gap-3">
          <Switch id="sft-allow-writes" label="Allow tools that change the database" checked={value.tool_policy.allow_writes} onCheckedChange={(allow_writes) => set({ tool_policy: { ...value.tool_policy, allow_writes } })} />
          <ToolPolicyPicker tools={toolNames} value={value.tool_policy} onChange={(patch) => set({ tool_policy: { ...value.tool_policy, ...patch } })} />
        </CardBody>
      </Card>
    </div>
  );
}
