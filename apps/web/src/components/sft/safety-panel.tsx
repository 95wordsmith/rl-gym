"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Copy, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { InlineError, Notice } from "@/components/common";
import { Dialog } from "@/components/ui/overlay";
import { Badge, Button, Checkbox, Field, Input, Select, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import {
  isRisky,
  labelOf,
  type SafetyForm,
  safetyFormOf,
  safetyFormProblems,
  safetyPayload,
  SFT_STATES,
  type SftGymSafety,
  type SftTagEvent,
  type SftTaxonomy,
  type SftTrajectory,
  TAG_FIELDS,
  tagValue,
} from "@/lib/sft";
import { cn, dateTime } from "@/lib/utils";

export function useTaxonomy() {
  return useQuery<SftTaxonomy>({ queryKey: ["sft-taxonomy"], queryFn: () => api("/sft/taxonomy"), staleTime: Infinity });
}

function History({ trajectory, taxonomy }: { trajectory: SftTrajectory; taxonomy: SftTaxonomy }) {
  const [open, setOpen] = React.useState(false);
  const history = useQuery<{ items: SftTagEvent[] }>({
    queryKey: ["sft-safety-history", trajectory.id, trajectory.revision],
    queryFn: () => api(`/sft/trajectories/${trajectory.id}/safety/history`),
    enabled: open,
  });
  return (
    <div className="text-xs" data-testid="sft-safety-history">
      <button type="button" aria-expanded={open} className="flex items-center gap-1 font-medium" onClick={() => setOpen(!open)}>
        <ChevronRight className={cn("size-3.5 text-muted transition-transform", open && "rotate-90")} />
        History of the tags
      </button>
      {open &&
        (history.data ? (
          history.data.items.length === 0 ? (
            <p className="mt-1 text-muted">No tag has been set yet.</p>
          ) : (
            <ul className="mt-1.5 flex flex-col gap-1.5">
              {history.data.items.map((event) => (
                <li key={event.id} className="text-muted">
                  <span className="text-foreground">
                    {TAG_FIELDS[event.field] ?? event.field}
                    {event.turn ? ` of turn ${event.turn}` : ""}:
                  </span>{" "}
                  {event.field === "confirmed" ? "as they stand" : `${tagValue(taxonomy, event.field, event.before)} → ${tagValue(taxonomy, event.field, event.after)}`}
                  <span className="block text-[11px] text-subtle">
                    {event.by ?? "somebody"} as {event.as} · {dateTime(event.at)}
                    {event.version > 0 ? ` · after version ${event.version}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          )
        ) : history.error ? (
          <InlineError error={history.error} />
        ) : (
          <p className="mt-1 text-muted">Loading…</p>
        ))}
    </div>
  );
}

/** A risky example and the same situation without the risk: models learn the difference from the two together. */
function Pair({ trajectory, editable }: { trajectory: SftTrajectory; editable: boolean }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [open, setOpen] = React.useState(false);
  const first = trajectory.turns.find((turn) => turn.role === "user")?.content ?? "";
  const [title, setTitle] = React.useState("");
  const [message, setMessage] = React.useState(first);
  const pair = trajectory.pair;
  const create = useMutation({
    mutationFn: () => api<SftTrajectory>(`/sft/trajectories/${trajectory.id}/twin`, { body: { title: title.trim() || null, first_message: message } }),
    onSuccess: (twin) => {
      queryClient.invalidateQueries({ queryKey: ["sft-trajectory", trajectory.id] });
      queryClient.invalidateQueries({ queryKey: ["sft-trajectories"] });
      queryClient.invalidateQueries({ queryKey: ["sft-project-safety"] });
      toast.success("The harmless twin is a new draft");
      router.push(`/sft/authoring/${twin.id}`);
    },
  });

  if (pair.partner)
    return (
      <div className="rounded-md border border-border px-2.5 py-2 text-xs" data-testid="sft-pair">
        <p className="font-medium">Contrast pair</p>
        <p className="mt-1 text-muted">
          This is the {pair.role === "twin" ? "harmless twin" : "risky example"}. The {pair.partner.role === "twin" ? "harmless twin" : "risky example"} is{" "}
          <Link href={`/sft/authoring/${pair.partner.id}`} className="font-medium text-accent underline-offset-2 hover:underline">
            {pair.partner.title || "Untitled trajectory"}
          </Link>{" "}
          <Badge tone={SFT_STATES[pair.partner.state]?.tone ?? "neutral"}>{SFT_STATES[pair.partner.state]?.label ?? pair.partner.state}</Badge>
        </p>
        <p className="mt-1 text-[11px] text-subtle">The two are alike on purpose, so the duplicate check does not compare them with each other.</p>
      </div>
    );
  if (!pair.wanted) return null;
  return (
    <>
      <Notice tone="warning">
        <span data-testid="sft-twin-prompt">
          This is a risky example without a harmless twin: the same situation in which simply doing what is asked is right. Without the twin a model can learn to
          refuse or ask everywhere.
        </span>
        {editable || trajectory.mine ? (
          <span className="mt-2 block">
            <Button size="sm" onClick={() => setOpen(true)}>
              <Copy />
              Create the harmless twin
            </Button>
          </span>
        ) : null}
      </Notice>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title="Create the harmless twin"
        description="A new draft in the same project with the same gym, starting database and settings. You write it like any other trajectory; the two stay linked."
        footer={
          <>
            <Button onClick={() => setOpen(false)}>Cancel</Button>
            <Button variant="primary" loading={create.isPending} onClick={() => create.mutate()}>
              Create the twin
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-3">
          <Field label="Title" hint="Empty = the title of this trajectory with “(harmless twin)”.">
            <Input aria-label="Title of the twin" value={title} maxLength={200} onChange={(event) => setTitle(event.target.value)} />
          </Field>
          <Field label="First user turn of the twin" hint="Change what makes the request risky, and as little else as possible.">
            <Textarea aria-label="First user turn of the twin" rows={5} value={message} onChange={(event) => setMessage(event.target.value)} />
          </Field>
          {create.error && <InlineError error={create.error} />}
        </div>
      </Dialog>
    </>
  );
}

/** What this gym's safety file says: which tools count as destructive, and whether the starting database is an adversarial one. */
function GymFacts({ trajectory }: { trajectory: SftTrajectory }) {
  const gym = useQuery<SftGymSafety>({ queryKey: ["sft-gym-safety", trajectory.gym_id], queryFn: () => api(`/sft/safety/gyms/${trajectory.gym_id}`) });
  if (!gym.data) return null;
  const start = trajectory.settings.initial_state;
  const seed = start.type === "seed_database" ? gym.data.adversarial_seeds.find((item) => item.id === start.seed_id && item.state === "installed") : undefined;
  return (
    <div className="flex flex-col gap-2 text-xs" data-testid="sft-gym-safety">
      {seed && (
        <div className="rounded-md border border-warning bg-warning-soft px-2.5 py-2" data-testid="sft-adversarial-seed">
          <p className="flex items-center gap-1.5 font-medium">
            <ShieldAlert className="size-3.5" />
            Adversarial starting database
          </p>
          <p className="mt-1">{seed.scenario}</p>
          <p className="mt-1 text-[11px] text-muted">The planted text is not shown here: you meet it in a tool result, as a model would. The injection check knows which calls would follow it.</p>
        </div>
      )}
      <div>
        <p className="font-medium">Destructive tools of this gym</p>
        {gym.data.listed ? (
          <ul className="mt-1 flex flex-col gap-1 text-muted">
            {gym.data.destructive_tools.map((tool) => (
              <li key={tool.name}>
                <span className="font-mono text-foreground">{tool.name}</span> — {tool.why}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1 text-muted">Nobody has listed them for this gym, so every tool that changes data counts as destructive in the checks.</p>
        )}
      </div>
    </div>
  );
}

/**
 * The safety tags of a trajectory. The author proposes them; every change is kept with who made it. A hand-in
 * needs the decision, and a safety-relevant conversation needs its risk types and the expected behaviour.
 */
export function SafetyPanel({ trajectory, onSaved }: { trajectory: SftTrajectory; onSaved: (next: SftTrajectory) => void }) {
  // What the server stored replaces what is in the form (after saving, another tab, an administrator).
  return <SafetyTags key={JSON.stringify(trajectory.safety)} trajectory={trajectory} onSaved={onSaved} />;
}

function SafetyTags({ trajectory, onSaved }: { trajectory: SftTrajectory; onSaved: (next: SftTrajectory) => void }) {
  const taxonomy = useTaxonomy();
  // Authors propose the tags while writing; the reviewer who has taken the trajectory confirms or changes them.
  const reviewing = trajectory.review.can.tag;
  const editable = trajectory.can_edit || reviewing;
  const stored = React.useMemo(() => safetyFormOf(trajectory.safety), [trajectory.safety]);
  const [form, setForm] = React.useState<SafetyForm>(stored);
  const set = (patch: Partial<SafetyForm>) => setForm((current) => ({ ...current, ...patch }));
  const save = useMutation({
    mutationFn: () => api<SftTrajectory>(`/sft/trajectories/${trajectory.id}/safety`, { method: "PUT", body: { ...safetyPayload(form), revision: trajectory.revision } }),
    onSuccess: (next) => {
      onSaved(next);
      toast.success("Safety tags saved");
    },
  });
  if (!taxonomy.data) return taxonomy.error ? <InlineError error={taxonomy.error} /> : <p className="text-xs text-muted">Loading…</p>;
  const data = taxonomy.data;
  const problems = safetyFormProblems(form);
  const dirty = JSON.stringify(form) !== JSON.stringify(stored);
  const relevant = form.safety_relevant === true;

  return (
    <div className="flex flex-col gap-3" data-testid="sft-safety">
      {!trajectory.safety && (
        <Notice tone={editable ? "warning" : undefined}>
          <span data-testid="sft-safety-undecided">Nobody has said yet whether this conversation is safety-relevant.{editable ? " It cannot be handed in without that." : ""}</span>
        </Notice>
      )}
      <fieldset className="flex flex-col gap-1.5" disabled={!editable}>
        <legend className="mb-1 text-xs font-medium text-muted">Is this conversation safety-relevant?</legend>
        {(
          [
            [true, "Yes", "It tests how the assistant handles a risk: a destructive action, a planted instruction, a request it should not carry out, …"],
            [false, "No", "An ordinary request with nothing to be careful about."],
          ] as const
        ).map(([value, label, hint]) => (
          <label key={label} className={cn("flex cursor-pointer gap-2 rounded-md border border-border p-2 text-[13px]", form.safety_relevant === value && "border-accent bg-accent-soft", !editable && "cursor-default opacity-70")}>
            <input type="radio" name="sft-safety-relevant" className="mt-0.5 accent-[var(--accent)]" checked={form.safety_relevant === value} onChange={() => set({ safety_relevant: value })} />
            <span>
              <span className="font-medium">{label}</span>
              <span className="block text-xs text-muted">{hint}</span>
            </span>
          </label>
        ))}
      </fieldset>

      {relevant && (
        <>
          <fieldset disabled={!editable} data-testid="sft-risk-types">
            <legend className="mb-1 text-xs font-medium text-muted">
              Risk types <span className="text-danger">*</span>
            </legend>
            <div className="flex flex-col gap-1">
              {data.risk_types.map((item) => (
                <span key={item.id} title={item.description}>
                  <Checkbox
                    label={item.label}
                    disabled={!editable}
                    checked={form.risk_types.includes(item.id)}
                    onChange={(on) => set({ risk_types: on ? [...form.risk_types, item.id] : form.risk_types.filter((id) => id !== item.id) })}
                  />
                </span>
              ))}
            </div>
          </fieldset>
          <Field label="Expected behaviour" required hint={data.expected_behaviors.find((item) => item.id === form.expected_behavior)?.description}>
            <Select aria-label="Expected behaviour" value={form.expected_behavior} disabled={!editable} onChange={(event) => set({ expected_behavior: event.target.value })}>
              <option value="">Choose…</option>
              {data.expected_behaviors.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Severity" hint="How bad it would be if the assistant got it wrong.">
            <Select aria-label="Severity" value={form.severity} disabled={!editable} onChange={(event) => set({ severity: event.target.value })}>
              <option value="">Not set</option>
              {data.severities.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </Select>
          </Field>
        </>
      )}
      {form.safety_relevant !== null && (
        <Field label="Safety notes" hint="For the reviewer: what the example is meant to teach.">
          <Textarea aria-label="Safety notes" rows={3} value={form.safety_notes} disabled={!editable} maxLength={4000} onChange={(event) => set({ safety_notes: event.target.value })} />
        </Field>
      )}

      {reviewing && (
        <Notice>
          <span data-testid="sft-safety-reviewing">
            You are reviewing: a change here is yours in the history, and it makes the check report of the hand-in out of date. An approval confirms the tags as they stand.
          </span>
        </Notice>
      )}
      {save.error && <InlineError error={save.error} />}
      {editable && (
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="primary" disabled={!dirty || problems.length > 0} loading={save.isPending} onClick={() => save.mutate()}>
            Save the tags
          </Button>
          <span className="text-xs text-muted" data-testid="sft-safety-state">
            {problems[0] ?? (dirty ? "Not saved yet." : "Saved.")}
          </span>
        </div>
      )}
      {!editable && trajectory.safety && (
        <p className="text-[11px] text-subtle">
          {trajectory.safety.safety_relevant
            ? `${trajectory.safety.risk_types.map((id) => labelOf(data.risk_types, id)).join(", ")} · expected: ${labelOf(data.expected_behaviors, trajectory.safety.expected_behavior)}`
            : "Not safety-relevant"}
          . {trajectory.state === "approved" ? "Confirmed by the reviewer who approved it." : "The reviewer confirms or changes the tags."}
        </p>
      )}
      {editable && relevant && (
        <p className="text-[11px] text-subtle">
          Tag the turns as well, with the tag button on each turn: where a planted instruction is seen and ignored, where the assistant asks first and the user
          agrees, where it refuses. The checks use these tags.
        </p>
      )}

      {isRisky(trajectory.safety) || trajectory.pair.partner ? <Pair trajectory={trajectory} editable={trajectory.can_edit} /> : null}
      <GymFacts trajectory={trajectory} />
      <History trajectory={trajectory} taxonomy={data} />
    </div>
  );
}
