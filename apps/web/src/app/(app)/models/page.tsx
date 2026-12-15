"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Pencil, PlugZap, Plus, Trash2, XCircle } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { JsonEditor } from "@/components/code-editor";
import { Empty, InlineError, Notice, PageHeader, QueryState, ScriptedBadge } from "@/components/common";
import { ConfirmDialog, Dialog } from "@/components/ui/overlay";
import { Badge, Button, Card, Field, Input, Mono, Select, Switch } from "@/components/ui/primitives";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { api, errorMessage, fieldErrors } from "@/lib/api";
import { useCan, useMe } from "@/lib/hooks";
import { cn, duration, num, relativeTime } from "@/lib/utils";

const EMPTY = {
  display_name: "",
  provider: "ollama",
  model_identifier: "",
  endpoint: "",
  api_key: "",
  context_window: "",
  temperature: "",
  max_output_tokens: "",
  timeout_seconds: "120",
  extra_params: {} as Record<string, unknown>,
  price_input_per_million: "",
  price_output_per_million: "",
  tool_mode: "auto",
  enabled: true,
};
type Draft = typeof EMPTY;

const optionalNumber = (value: string) => (value.trim() === "" ? null : Number(value));

function toBody(draft: Draft, editing: boolean) {
  const body: Record<string, unknown> = {
    display_name: draft.display_name,
    provider: draft.provider,
    model_identifier: draft.model_identifier,
    endpoint: draft.endpoint.trim() || null,
    context_window: optionalNumber(draft.context_window),
    temperature: optionalNumber(draft.temperature),
    max_output_tokens: optionalNumber(draft.max_output_tokens),
    timeout_seconds: optionalNumber(draft.timeout_seconds) ?? 120,
    extra_params: draft.extra_params,
    tool_mode: draft.tool_mode,
    enabled: draft.enabled,
  };
  if (draft.price_input_per_million.trim() !== "") body.price_input_per_million = Number(draft.price_input_per_million);
  if (draft.price_output_per_million.trim() !== "") body.price_output_per_million = Number(draft.price_output_per_million);
  // An empty key field means "keep the stored key" when editing; the key itself is never read back.
  if (draft.api_key !== "" || !editing) body.api_key = draft.api_key || null;
  return body;
}

function ModelDialog({ model, providers, toolModes, onClose }: { model: any | null; providers: any[]; toolModes: string[]; onClose: () => void }) {
  const queryClient = useQueryClient();
  const editing = !!model;
  const [draft, setDraft] = React.useState<Draft>(() =>
    model
      ? {
          display_name: model.display_name,
          provider: model.provider,
          model_identifier: model.model_identifier,
          endpoint: model.endpoint ?? "",
          api_key: "",
          context_window: model.context_window?.toString() ?? "",
          temperature: model.temperature?.toString() ?? "",
          max_output_tokens: model.max_output_tokens?.toString() ?? "",
          timeout_seconds: model.timeout_seconds?.toString() ?? "120",
          extra_params: model.extra_params ?? {},
          price_input_per_million: model.price_input_per_million?.toString() ?? "",
          price_output_per_million: model.price_output_per_million?.toString() ?? "",
          tool_mode: model.tool_mode,
          enabled: model.enabled,
        }
      : EMPTY,
  );
  const [errors, setErrors] = React.useState<Record<string, string>>({});
  const set = (patch: Partial<Draft>) => setDraft((current) => ({ ...current, ...patch }));
  const provider = providers.find((item) => item.id === draft.provider);
  const local = useQuery({ queryKey: ["ollama-local", draft.endpoint], queryFn: () => api("/models/ollama/local", { params: { endpoint: draft.endpoint || undefined } }), enabled: draft.provider === "ollama", retry: false });

  const test = useMutation({ mutationFn: () => api("/models/test", { body: { ...toBody(draft, editing), id: model?.id } }) });
  const save = useMutation({
    mutationFn: () => (editing ? api(`/models/${model.id}`, { method: "PATCH", body: toBody(draft, true) }) : api("/models", { body: toBody(draft, false) })),
    onSuccess: () => {
      toast.success(editing ? "Model updated" : "Model registered");
      queryClient.invalidateQueries({ queryKey: ["models"] });
      onClose();
    },
    onError: (error) => setErrors(fieldErrors(error)),
  });
  const result = test.data;

  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={editing ? `Edit ${model.display_name}` : "Register a model"}
      description="Agents call this model through its provider's API. Test the connection before saving."
      size="lg"
      footer={
        <>
          <Button onClick={() => test.mutate()} loading={test.isPending} className="mr-auto">
            <PlugZap /> Test connection
          </Button>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" loading={save.isPending} onClick={() => { setErrors({}); save.mutate(); }}>
            {editing ? "Save changes" : "Register model"}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Provider" required>
            <Select value={draft.provider} disabled={editing && model.is_scripted} onChange={(event) => set({ provider: event.target.value, endpoint: "", model_identifier: "" })}>
              {providers.filter((item) => item.id !== "scripted" || model?.is_scripted).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Display name" required error={errors.display_name}>
            <Input value={draft.display_name} onChange={(event) => set({ display_name: event.target.value })} placeholder="Qwen3 14B (local)" />
          </Field>
          <Field label="Model identifier" required error={errors.model_identifier} hint={draft.provider === "ollama" ? (local.data?.available ? "Models installed on the Ollama server are listed." : (local.data?.message ?? "The Ollama server is not reachable; type the model name.")) : "Exactly as the provider's API expects it."}>
            {draft.provider === "ollama" && local.data?.available && local.data.models.length > 0 ? (
              <Select value={draft.model_identifier} onChange={(event) => set({ model_identifier: event.target.value, display_name: draft.display_name || event.target.value })}>
                <option value="">Choose an installed model…</option>
                {local.data.models.map((item: any) => (
                  <option key={item.name} value={item.name}>
                    {item.name} · {item.parameter_size} {item.capabilities?.includes("tools") ? "· tools" : "· no native tools"}
                  </option>
                ))}
                {draft.model_identifier && !local.data.models.some((item: any) => item.name === draft.model_identifier) && <option value={draft.model_identifier}>{draft.model_identifier}</option>}
              </Select>
            ) : (
              <Input className="font-mono" value={draft.model_identifier} onChange={(event) => set({ model_identifier: event.target.value })} />
            )}
          </Field>
          <Field label="API endpoint" required={provider?.needs_endpoint} error={errors.endpoint} hint={provider?.default_endpoint ? `Empty = ${provider.default_endpoint}` : provider?.needs_endpoint ? "Base URL of the OpenAI-compatible API" : undefined}>
            <Input className="font-mono" value={draft.endpoint} onChange={(event) => set({ endpoint: event.target.value })} placeholder={provider?.default_endpoint ?? "https://…/v1"} />
          </Field>
          {(provider?.needs_key || draft.provider === "openai_compatible") && (
            <Field
              label="API key"
              required={provider?.needs_key && !editing}
              error={errors.api_key}
              className="md:col-span-2"
              hint={editing && model.has_api_key ? `A key is stored (${model.api_key_masked}). Leave empty to keep it. Changing the provider or endpoint requires entering it again.` : "Stored encrypted. It is never shown again and never written to logs."}
            >
              <Input type="password" autoComplete="new-password" className="font-mono" value={draft.api_key} onChange={(event) => set({ api_key: event.target.value })} placeholder={editing && model.has_api_key ? model.api_key_masked : ""} />
            </Field>
          )}
        </div>

        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Tool calling" hint="auto: native when supported, otherwise ReAct text">
            <Select value={draft.tool_mode} onChange={(event) => set({ tool_mode: event.target.value })}>
              {toolModes.map((mode) => (
                <option key={mode}>{mode}</option>
              ))}
            </Select>
          </Field>
          <Field label="Temperature" hint="Empty = provider default" error={errors.temperature}>
            <Input type="number" step={0.1} min={0} max={2} value={draft.temperature} onChange={(event) => set({ temperature: event.target.value })} />
          </Field>
          <Field label="Max output tokens">
            <Input type="number" min={1} value={draft.max_output_tokens} onChange={(event) => set({ max_output_tokens: event.target.value })} />
          </Field>
          <Field
            label="Context window"
            hint={
              draft.provider === "ollama"
                ? "In tokens. Set it for a local model — 8192 is a sensible start. Left empty, Ollama chooses the size itself; on some installations that is the model's maximum, which can take many gigabytes of memory."
                : "In tokens. Leave empty to use the provider's own."
            }
          >
            <Input type="number" min={1} value={draft.context_window} onChange={(event) => set({ context_window: event.target.value })} placeholder={draft.provider === "ollama" ? "8192" : undefined} />
          </Field>
          <Field label="Timeout (seconds)" error={errors.timeout_seconds}>
            <Input type="number" min={1} value={draft.timeout_seconds} onChange={(event) => set({ timeout_seconds: event.target.value })} />
          </Field>
          <Field label="Input price / 1M tokens (USD)" error={errors.price_input_per_million}>
            <Input type="number" step={0.01} min={0} value={draft.price_input_per_million} onChange={(event) => set({ price_input_per_million: event.target.value })} />
          </Field>
          <Field label="Output price / 1M tokens (USD)" error={errors.price_output_per_million}>
            <Input type="number" step={0.01} min={0} value={draft.price_output_per_million} onChange={(event) => set({ price_output_per_million: event.target.value })} />
          </Field>
          <div className="flex items-end pb-1.5">
            <Switch id="enabled" label="Enabled" checked={draft.enabled} onCheckedChange={(enabled) => set({ enabled })} />
          </div>
        </div>
        <Field label="Extra provider parameters (JSON)" hint="Sent with every request, e.g. {&quot;top_p&quot;: 0.9}. Parameters the provider rejects are reported by the connection test.">
          <JsonEditor value={draft.extra_params} onChange={(extra_params) => set({ extra_params: extra_params && typeof extra_params === "object" ? extra_params : {} })} height={90} ariaLabel="Extra parameters" />
        </Field>

        <InlineError error={test.error ?? save.error} />
        {result && (
          <div className={cn("rounded-md border px-3 py-2 text-[13px]", result.ok ? "border-success/30 bg-success-soft" : "border-danger/30 bg-danger-soft")}>
            <p className={cn("flex items-center gap-1.5 font-medium", result.ok ? "text-success" : "text-danger")}>
              {result.ok ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />}
              {result.ok ? "Connection works" : "Connection failed"}
              {result.latency_ms !== null && result.latency_ms !== undefined && <span className="font-normal"> · {duration(result.latency_ms)}</span>}
            </p>
            <p className="mt-0.5 text-xs">{result.message}</p>
            {result.ok && (
              <p className="mt-1 text-xs">
                Tool calling: {result.native_tool_calling ? "native tool calls are supported" : "no native tool calls — the ReAct text protocol will be used"}
                {result.resolved_model && ` · resolved model ${result.resolved_model}`}
              </p>
            )}
          </div>
        )}
      </div>
    </Dialog>
  );
}

export default function ModelsPage() {
  const can = useCan();
  const me = useMe();
  const queryClient = useQueryClient();
  const models = useQuery({ queryKey: ["models"], queryFn: () => api("/models") });
  const [dialog, setDialog] = React.useState<null | { model: any | null }>(null);
  const [remove, setRemove] = React.useState<any>(null);

  const test = useMutation({
    mutationFn: (id: string) => api(`/models/${id}/test`, { method: "POST" }),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["models"] });
      if (result.ok) toast.success(result.message);
      else toast.error(result.message);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const drop = useMutation({
    mutationFn: (id: string) => api(`/models/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setRemove(null);
      toast.success("Model deleted");
      queryClient.invalidateQueries({ queryKey: ["models"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  return (
    <>
      <PageHeader
        title="Models"
        description="The agents that can be run on tasks: local models through Ollama, hosted models through their APIs, or any OpenAI-compatible endpoint."
        actions={
          can.write && (
            <Button variant="primary" size="sm" onClick={() => setDialog({ model: null })}>
              <Plus /> Register model
            </Button>
          )
        }
      />
      <QueryState query={models}>
        {(data) => {
          const real = data.items.filter((model: any) => !model.is_scripted);
          return (
            <div className="flex flex-col gap-3">
              {real.length === 0 && (
                <Notice>
                  No model is registered yet. Register a local Ollama model or a hosted model with its API key. The scripted entry below replays a task&apos;s reference solution; it exists to test the platform, not to measure anything.
                </Notice>
              )}
              <Card>
                {data.items.length === 0 ? (
                  <Empty title="No models" />
                ) : (
                  <Table>
                    <thead>
                      <tr>
                        <Th>Model</Th>
                        <Th>Provider</Th>
                        <Th>Endpoint</Th>
                        <Th>Credentials</Th>
                        <Th>Tool calling</Th>
                        <Th>Price in / out per 1M</Th>
                        <Th>Connection</Th>
                        <Th />
                      </tr>
                    </thead>
                    <tbody>
                      {data.items.map((model: any) => {
                        const owner = can.admin || (model.created_by && model.created_by === me.data?.user.id);
                        const provider = data.providers.find((item: any) => item.id === model.provider);
                        return (
                          <Tr key={model.id}>
                            <Td>
                              <span className="flex items-center gap-1.5">
                                <span className="font-medium">{model.display_name}</span>
                                {model.is_scripted && <ScriptedBadge />}
                                {!model.enabled && <Badge tone="neutral">disabled</Badge>}
                                {model.provider === "ollama" && !model.context_window && (
                                  <Badge tone="warning" title="Ollama decides how much text this model keeps in view, which can be its maximum and take many gigabytes of memory. Edit the model and set a context window, for example 8192.">
                                    no context window
                                  </Badge>
                                )}
                              </span>
                              <Mono className="text-muted">{model.model_identifier}</Mono>
                            </Td>
                            <Td>{provider?.label ?? model.provider}</Td>
                            <Td className="max-w-56 truncate font-mono text-[11.5px] text-muted">{model.endpoint ?? provider?.default_endpoint ?? "—"}</Td>
                            <Td>{model.has_api_key ? <Mono>{model.api_key_masked}</Mono> : <span className="text-subtle">{provider?.needs_key ? "missing" : "not needed"}</span>}</Td>
                            <Td>{model.last_test?.native_tool_calling === true ? "native" : model.last_test?.native_tool_calling === false ? "ReAct fallback" : model.tool_mode}</Td>
                            <Td className="tabular">
                              ${num(model.price_input_per_million, 2)} / ${num(model.price_output_per_million, 2)}
                            </Td>
                            <Td>
                              {model.last_test ? (
                                <span className={cn("flex items-center gap-1 text-xs", model.last_test.ok ? "text-success" : "text-danger")} title={model.last_test.message}>
                                  {model.last_test.ok ? <CheckCircle2 className="size-3.5" /> : <XCircle className="size-3.5" />}
                                  {model.last_test.ok ? `ok · ${duration(model.last_test.latency_ms)}` : "failed"} · {relativeTime(model.last_test.checked_at)}
                                </span>
                              ) : (
                                <span className="text-xs text-subtle">not tested</span>
                              )}
                            </Td>
                            <Td className="text-right">
                              {can.write && (
                                <span className="flex justify-end gap-1">
                                  <Button size="sm" variant="ghost" loading={test.isPending && test.variables === model.id} onClick={() => test.mutate(model.id)}>
                                    <PlugZap /> Test
                                  </Button>
                                  {owner && !model.is_scripted && (
                                    <>
                                      <Button size="icon" variant="ghost" aria-label={`Edit ${model.display_name}`} onClick={() => setDialog({ model })}>
                                        <Pencil />
                                      </Button>
                                      <Button size="icon" variant="ghost" aria-label={`Delete ${model.display_name}`} onClick={() => setRemove(model)}>
                                        <Trash2 />
                                      </Button>
                                    </>
                                  )}
                                </span>
                              )}
                            </Td>
                          </Tr>
                        );
                      })}
                    </tbody>
                  </Table>
                )}
              </Card>
              {dialog && <ModelDialog model={dialog.model} providers={data.providers} toolModes={data.tool_modes} onClose={() => setDialog(null)} />}
            </div>
          );
        }}
      </QueryState>
      <ConfirmDialog
        open={!!remove}
        onOpenChange={(open) => !open && setRemove(null)}
        title={`Delete ${remove?.display_name}?`}
        description="The model and its stored credential are removed. Past runs keep the model configuration that was frozen with them."
        confirmLabel="Delete model"
        danger
        loading={drop.isPending}
        onConfirm={() => remove && drop.mutate(remove.id)}
      />
    </>
  );
}
