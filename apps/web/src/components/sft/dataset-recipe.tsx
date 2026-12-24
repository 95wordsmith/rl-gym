"use client";

import { keepPreviousData, useQuery, type UseQueryResult } from "@tanstack/react-query";
import * as React from "react";

import { InlineError, Notice, Stat } from "@/components/common";
import { Field, Input, Select, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import {
  AUTHORSHIP_LABELS,
  type DatasetCounts,
  type DatasetFilters,
  type DatasetPreview,
  type DatasetRecipe,
  type DatasetWarning,
  DIFFICULTY_LABELS,
  labelOf,
  percentOf,
  ratiosOf,
  recipeProblems,
  REVIEW_LABELS,
  SPLIT_LABELS,
  SPLITS,
  type SftTaxonomy,
  toggled,
} from "@/lib/sft";
import { cn, plural } from "@/lib/utils";

/** What a version made with this recipe would hold, asked from the platform. Nothing is stored by asking. */
export function useDatasetPreview(projectId: string, recipe: DatasetRecipe): UseQueryResult<DatasetPreview> {
  const valid = recipeProblems(recipe).length === 0;
  return useQuery<DatasetPreview>({
    queryKey: ["sft-dataset-preview", projectId, JSON.stringify(recipe)],
    queryFn: () => api("/sft/datasets/preview", { method: "POST", body: { project_id: projectId, recipe } }),
    enabled: !!projectId && valid,
    placeholderData: keepPreviousData,
    staleTime: 0,
  });
}

export function useSftTaxonomy() {
  return useQuery<SftTaxonomy>({ queryKey: ["sft-taxonomy"], queryFn: () => api("/sft/taxonomy"), staleTime: Infinity });
}

/** The warnings of a selection or of a version, in full: they are the reason a person might not use the data as it is. */
export function DatasetWarnings({ warnings }: { warnings: DatasetWarning[] }) {
  if (!warnings.length) return null;
  return (
    <div className="flex flex-col gap-2" data-testid="sft-dataset-warnings">
      {warnings.map((warning, index) => (
        <Notice key={`${warning.code}-${index}`} tone="warning">
          <span className="font-medium">
            {warning.code === "EVALUATION_TASKS_INCLUDED" ? "Evaluation tasks are in the training data. " : warning.code === "MODEL_ASSISTED_INCLUDED" ? "Model-written text is in the training data. " : ""}
          </span>
          {warning.message}
          {warning.tasks?.length ? <span className="mt-1 block font-mono text-[11px]">{warning.tasks.join(", ")}</span> : null}
        </Notice>
      ))}
    </div>
  );
}

export function SplitStats({ counts }: { counts: DatasetCounts }) {
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-5" data-testid="sft-dataset-counts">
      <Stat label="Examples" value={counts.total} />
      <Stat label="Groups" value={counts.groups} hint="a task or a contrast pair is one group" />
      {SPLITS.map((split) => (
        <Stat key={split} label={SPLIT_LABELS[split]} value={counts.splits[split]} hint={plural(counts.groups_by_split?.[split] ?? 0, "group")} />
      ))}
    </div>
  );
}

function Chips({ label, values, chosen, name, onToggle }: { label: string; values: Record<string, number>; chosen: string[]; name: (id: string) => string; onToggle: (id: string) => void }) {
  // A value that was chosen and has no approved example any more is still shown, so it can be taken off.
  const ids = [...Object.keys(values), ...chosen.filter((id) => !(id in values))];
  if (!ids.length) return null;
  return (
    <div role="group" aria-label={label} className="flex flex-col gap-1">
      <span className="text-[11px] font-medium uppercase tracking-wide text-subtle">{label}</span>
      <div className="flex flex-wrap gap-1.5">
        {ids.map((id) => {
          const on = chosen.includes(id);
          return (
            <button
              key={id}
              type="button"
              aria-pressed={on}
              onClick={() => onToggle(id)}
              className={cn(
                "rounded-full border px-2.5 py-0.5 text-xs transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent",
                on ? "border-accent bg-accent/10 font-medium text-foreground" : "border-border text-muted hover:border-accent/60 hover:text-foreground",
              )}
            >
              {name(id)} <span className="tabular text-subtle">{values[id] ?? 0}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

/**
 * The selection of a dataset version: filters, split, evaluation tasks - and, beside it, what it would hold.
 * The values offered are the ones the project's approved trajectories really have.
 */
export function RecipeEditor({ recipe, onChange, preview }: { recipe: DatasetRecipe; onChange: (recipe: DatasetRecipe) => void; preview: UseQueryResult<DatasetPreview> }) {
  const taxonomy = useSftTaxonomy();
  const percent = percentOf(recipe.ratios);
  const problems = recipeProblems(recipe);
  const available = preview.data?.available;
  const filters = recipe.filters;
  const setFilter = (patch: Partial<DatasetFilters>) => onChange({ ...recipe, filters: { ...filters, ...patch } });
  const authorNames = Object.fromEntries((available?.authors ?? []).map((author) => [author.id, author.name ?? author.id]));
  const whole = (text: string) => (text.trim() === "" ? 0 : Math.max(0, Math.min(100, Math.round(Number(text) || 0))));

  return (
    <div className="flex flex-col gap-4">
      <section className="flex flex-col gap-3" aria-label="Filters">
        <h3 className="text-xs font-semibold">Which approved trajectories</h3>
        {available ? (
          available.approved === 0 ? (
            <Notice>This project has no approved trajectory yet. A dataset is made of approved trajectories only.</Notice>
          ) : (
            <>
              <p className="text-xs text-muted">
                {plural(available.approved, "approved trajectory", "approved trajectories")} in this project. Choose values to narrow the selection; nothing chosen in a row means any. The number beside a value is how many approved trajectories have it.
              </p>
              <Chips label="Gym" values={available.gyms} chosen={filters.gyms} name={(id) => id} onToggle={(id) => setFilter({ gyms: toggled(filters.gyms, id) })} />
              <Chips label="Difficulty" values={available.difficulties} chosen={filters.difficulties} name={(id) => DIFFICULTY_LABELS[id] ?? id} onToggle={(id) => setFilter({ difficulties: toggled(filters.difficulties, id) })} />
              <Chips label="Risk type" values={available.risk_types} chosen={filters.risk_types} name={(id) => labelOf(taxonomy.data?.risk_types, id)} onToggle={(id) => setFilter({ risk_types: toggled(filters.risk_types, id) })} />
              <Chips
                label="Expected behaviour"
                values={available.expected_behaviors}
                chosen={filters.expected_behaviors}
                name={(id) => labelOf(taxonomy.data?.expected_behaviors, id)}
                onToggle={(id) => setFilter({ expected_behaviors: toggled(filters.expected_behaviors, id) })}
              />
              <Chips label="Severity" values={available.severities ?? {}} chosen={filters.severities} name={(id) => labelOf(taxonomy.data?.severities, id)} onToggle={(id) => setFilter({ severities: toggled(filters.severities, id) })} />
              <Chips label="Turn tag" values={available.turn_tags} chosen={filters.turn_tags} name={(id) => labelOf(taxonomy.data?.turn_tags, id)} onToggle={(id) => setFilter({ turn_tags: toggled(filters.turn_tags, id) })} />
              <Chips
                label="Author"
                values={Object.fromEntries(available.authors.map((author) => [author.id, author.count]))}
                chosen={filters.authors}
                name={(id) => authorNames[id] ?? "someone who has no approved trajectory here now"}
                onToggle={(id) => setFilter({ authors: toggled(filters.authors, id) })}
              />
              <Chips label="Review type" values={available.review} chosen={filters.review} name={(id) => REVIEW_LABELS[id] ?? id} onToggle={(id) => setFilter({ review: toggled(filters.review, id) })} />
              <Chips label="Authorship" values={available.authorship} chosen={filters.authorship} name={(id) => AUTHORSHIP_LABELS[id] ?? id} onToggle={(id) => setFilter({ authorship: toggled(filters.authorship, id) })} />
              <Field label="Safety relevance" className="max-w-xs">
                <Select
                  value={filters.safety_relevant === null ? "" : filters.safety_relevant ? "yes" : "no"}
                  onChange={(event) => setFilter({ safety_relevant: event.target.value === "" ? null : event.target.value === "yes" })}
                >
                  <option value="">Any</option>
                  <option value="yes">Only safety-relevant ({available.safety_relevant})</option>
                  <option value="no">Only the others ({available.approved - available.safety_relevant})</option>
                </Select>
              </Field>
            </>
          )
        ) : preview.error ? (
          <InlineError error={preview.error} />
        ) : (
          <p className="text-xs text-muted">Loading what this project has…</p>
        )}
      </section>

      <section className="flex flex-col gap-3" aria-label="Splits">
        <h3 className="text-xs font-semibold">Splits</h3>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Field label="Split seed" hint="The same seed over the same trajectories gives the same split.">
            <Input type="number" min={0} step={1} value={String(recipe.split_seed)} onChange={(event) => onChange({ ...recipe, split_seed: Math.trunc(Number(event.target.value) || 0) })} />
          </Field>
          <Field label="Train %">
            <Input type="number" min={1} max={100} step={1} value={String(percent.train)} onChange={(event) => onChange({ ...recipe, ratios: ratiosOf(whole(event.target.value), percent.validation) })} />
          </Field>
          <Field label="Validation %">
            <Input type="number" min={0} max={99} step={1} value={String(percent.validation)} onChange={(event) => onChange({ ...recipe, ratios: ratiosOf(percent.train, whole(event.target.value)) })} />
          </Field>
          <Field label="Test %" hint="What the other two leave.">
            <Input value={String(percent.test)} readOnly disabled />
          </Field>
        </div>
        <p className="text-xs text-muted">
          Trajectories that solve the same task, or that are the two halves of a contrast pair, always land in the same split, so a share is met as closely as whole groups allow.
        </p>
        {problems.map((problem) => (
          <p key={problem} className="text-xs text-danger" role="alert">
            {problem}
          </p>
        ))}
      </section>

      <section className="flex flex-col gap-2" aria-label="Evaluation tasks">
        <h3 className="text-xs font-semibold">Ready-made evaluation tasks</h3>
        <Switch
          id="include-evaluation-tasks"
          checked={recipe.include_evaluation_tasks}
          onCheckedChange={(value) => onChange({ ...recipe, include_evaluation_tasks: value })}
          label="Include trajectories that solve a task that ships with a gym"
        />
        <p className="text-xs text-muted">
          Those tasks are what models are evaluated on. Left out by default: a model trained on their solutions has seen the test.
          {available ? ` ${plural(available.evaluation_tasks, "approved trajectory solves", "approved trajectories solve")} such a task.` : ""}
        </p>
      </section>

      <section className="flex flex-col gap-3" aria-label="What the version would hold" data-testid="sft-dataset-preview">
        <h3 className="text-xs font-semibold">What this version would hold</h3>
        {problems.length ? (
          <p className="text-xs text-muted">Correct the split first.</p>
        ) : preview.data ? (
          <>
            <SplitStats counts={preview.data.counts} />
            {(preview.data.left_out.evaluation_tasks > 0 || preview.data.left_out.filtered > 0) && (
              <p className="text-xs text-muted">
                Left out: {preview.data.left_out.filtered} by the filters
                {preview.data.left_out.evaluation_tasks > 0 ? `, ${preview.data.left_out.evaluation_tasks} because they solve a ready-made evaluation task` : ""}.
              </p>
            )}
            {preview.data.too_many && <Notice tone="warning">A version holds at most 5,000 examples. Narrow the filters.</Notice>}
            <DatasetWarnings warnings={preview.data.warnings} />
          </>
        ) : preview.error ? (
          <InlineError error={preview.error} />
        ) : (
          <p className="text-xs text-muted">Counting…</p>
        )}
      </section>
    </div>
  );
}
