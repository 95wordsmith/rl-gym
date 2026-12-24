"use client";

import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import * as React from "react";

import { callWarnings, type Draft, type DraftCall, draftPayload, type SftTool, type TurnPayload } from "@/lib/sft";
import { cn, parseJson } from "@/lib/utils";

import { CodeEditor } from "../code-editor";
import { InlineError } from "../common";
import { SchemaForm } from "../tool-runner";
import { ToolSchema } from "../tool-schema";
import { Button, Field, Select, Textarea } from "../ui/primitives";

const RAW_KEY = "rlgym.sft.raw-arguments";

/** One tool call of an assistant turn: the tool, and its arguments through the form or as JSON. */
function CallEditor({
  call,
  index,
  count,
  tools,
  onChange,
  onRemove,
  onMove,
}: {
  call: DraftCall;
  index: number;
  count: number;
  tools: SftTool[];
  onChange: (call: DraftCall) => void;
  onRemove: () => void;
  onMove: (by: number) => void;
}) {
  const [raw, setRaw] = React.useState(() => typeof window !== "undefined" && window.localStorage.getItem(RAW_KEY) === "1");
  const [showSchema, setShowSchema] = React.useState(false);
  /** The form keeps its own inputs; it starts over when the arguments are replaced from outside it. */
  const [formKey, setFormKey] = React.useState(0);
  const tool = tools.find((item) => item.name === call.name);
  const parsed = parseJson(call.text.trim() || "{}");
  const isObject = !parsed.error && parsed.value !== null && typeof parsed.value === "object" && !Array.isArray(parsed.value);
  const warnings = callWarnings(call, tools);
  const toggleRaw = (next: boolean) => {
    setRaw(next);
    setFormKey((value) => value + 1);
    window.localStorage.setItem(RAW_KEY, next ? "1" : "0");
  };

  return (
    <div className="rounded-md border border-border bg-background p-2.5" data-testid="sft-call-editor">
      <div className="flex flex-wrap items-end gap-2">
        <Field label={`Tool call ${index + 1}`} className="min-w-52 flex-1">
          <Select
            aria-label={`Tool of call ${index + 1}`}
            value={call.name}
            onChange={(event) => {
              onChange({ name: event.target.value, text: "{}" });
              setFormKey((value) => value + 1);
            }}
          >
            <option value="">Choose a tool…</option>
            {call.name && !tool && <option value={call.name}>{call.name} (not offered)</option>}
            {tools.map((item) => (
              <option key={item.name} value={item.name}>
                {item.name}
                {item.read_only ? "" : " · changes data"}
              </option>
            ))}
          </Select>
        </Field>
        <div className="flex items-center gap-1 pb-0.5">
          <Button variant="ghost" size="sm" onClick={() => toggleRaw(!raw)} disabled={!tool}>
            {raw ? "Use the form" : "Edit as JSON"}
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setShowSchema(!showSchema)} disabled={!tool} aria-expanded={showSchema}>
            {showSchema ? "Hide schema" : "Schema"}
          </Button>
          <Button variant="ghost" size="icon" aria-label={`Move call ${index + 1} up`} disabled={index === 0} onClick={() => onMove(-1)}>
            <ArrowUp />
          </Button>
          <Button variant="ghost" size="icon" aria-label={`Move call ${index + 1} down`} disabled={index === count - 1} onClick={() => onMove(1)}>
            <ArrowDown />
          </Button>
          <Button variant="ghost" size="icon" aria-label={`Remove call ${index + 1}`} onClick={onRemove}>
            <Trash2 />
          </Button>
        </div>
      </div>
      {tool && <p className="mt-1.5 text-xs text-muted">{tool.description}</p>}
      {tool && showSchema && <ToolSchema tool={tool} className="mt-2" />}
      {tool && (
        <div className="mt-2">
          {raw || !isObject ? (
            <CodeEditor
              language="json"
              height={Math.min(260, Math.max(90, call.text.split("\n").length * 19 + 20))}
              value={call.text}
              schema={tool.input_schema}
              ariaLabel={`Arguments of call ${index + 1}`}
              onChange={(text) => onChange({ ...call, text })}
            />
          ) : (
            <SchemaForm key={formKey} schema={tool.input_schema} value={parsed.value ?? {}} onChange={(value) => onChange({ ...call, text: JSON.stringify(value, null, 2) })} />
          )}
          {parsed.error && <p className="mt-1 text-xs text-danger">Not valid JSON: {parsed.error}</p>}
          {warnings.length > 0 && (
            <p className="mt-1.5 text-xs text-warning" data-testid="sft-call-warning">
              The tool&apos;s schema would refuse this: {warnings.slice(0, 3).join("; ")}. You can still run it; the result is then the error a model would get.
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Write a user turn or an assistant turn. An assistant turn can say something, call tools, or both; in a project
 * with thinking mode it also carries the thinking. There is nowhere to type a result: calls are run by the platform.
 */
export function TurnEditor({
  draft,
  onChange,
  tools,
  thinkingMode,
  fixedRole,
  submitLabel,
  onSubmit,
  onCancel,
  busy,
  error,
  note,
}: {
  draft: Draft;
  onChange: (draft: Draft) => void;
  tools: SftTool[];
  thinkingMode: boolean;
  fixedRole?: boolean;
  submitLabel?: string;
  onSubmit: (payload: TurnPayload) => void;
  onCancel?: () => void;
  busy?: boolean;
  error?: unknown;
  note?: React.ReactNode;
}) {
  const [tried, setTried] = React.useState(false);
  const set = (patch: Partial<Draft>) => onChange({ ...draft, ...patch });
  const { payload, problems } = draftPayload(draft, tools, thinkingMode);
  const setCall = (index: number, call: DraftCall) => set({ calls: draft.calls.map((item, position) => (position === index ? call : item)) });
  const moveCall = (index: number, by: number) => {
    const calls = [...draft.calls];
    const [moved] = calls.splice(index, 1);
    calls.splice(index + by, 0, moved);
    set({ calls });
  };
  const submit = () => {
    setTried(true);
    if (payload) {
      setTried(false);
      onSubmit(payload);
    }
  };
  const label = submitLabel ?? (draft.role === "assistant" && draft.calls.length ? (draft.calls.length === 1 ? "Run the call and add the turn" : `Run ${draft.calls.length} calls and add the turn`) : "Add the turn");

  return (
    <div className="flex flex-col gap-3" data-testid="sft-turn-editor">
      {!fixedRole && (
        <div className="flex gap-1" role="radiogroup" aria-label="Who speaks">
          {(["user", "assistant"] as const).map((role) => (
            <button
              key={role}
              type="button"
              role="radio"
              aria-checked={draft.role === role}
              onClick={() => set({ role })}
              className={cn(
                "rounded-md border px-3 py-1 text-xs font-medium",
                draft.role === role ? "border-accent bg-accent-soft text-foreground" : "border-border text-muted hover:text-foreground",
              )}
            >
              {role === "user" ? "User turn" : "Assistant turn"}
            </button>
          ))}
        </div>
      )}

      {draft.role === "user" ? (
        <Field label="What the user says">
          <Textarea aria-label="What the user says" rows={3} value={draft.content} onChange={(event) => set({ content: event.target.value })} />
        </Field>
      ) : (
        <>
          {thinkingMode && (
            <Field
              label="Thinking"
              required
              hint="Written by you, as training data. Use only what is known at this point of the conversation. It is stored apart from the answer, which must make sense without it."
            >
              <Textarea aria-label="Thinking" rows={3} value={draft.thinking} onChange={(event) => set({ thinking: event.target.value })} />
            </Field>
          )}
          <Field label="What the assistant says" hint={draft.calls.length ? "May stay empty when the turn only calls tools." : "Without a tool call, this is an answer to the user."}>
            <Textarea aria-label="What the assistant says" rows={3} value={draft.content} onChange={(event) => set({ content: event.target.value })} />
          </Field>
          {draft.calls.map((call, index) => (
            <CallEditor
              key={index}
              call={call}
              index={index}
              count={draft.calls.length}
              tools={tools}
              onChange={(next) => setCall(index, next)}
              onRemove={() => set({ calls: draft.calls.filter((_, position) => position !== index) })}
              onMove={(by) => moveCall(index, by)}
            />
          ))}
          <div>
            <Button size="sm" onClick={() => set({ calls: [...draft.calls, { name: "", text: "{}" }] })} disabled={draft.calls.length >= 20}>
              <Plus />
              Add a tool call
            </Button>
          </div>
        </>
      )}

      {tried && problems.length > 0 && (
        <ul className="list-disc pl-5 text-xs text-danger" data-testid="sft-turn-problems">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}
      {error != null && <InlineError error={error} />}
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="primary" loading={busy} onClick={submit}>
          {label}
        </Button>
        {onCancel && (
          <Button onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
        )}
        {note && <span className="text-xs text-muted">{note}</span>}
      </div>
    </div>
  );
}
