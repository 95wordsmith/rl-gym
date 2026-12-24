"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { BarList } from "@/components/charts";
import { CopyButton, Empty, InlineError, KeyValue, Loading, Notice, PageHeader, QueryState } from "@/components/common";
import { DatasetWarnings, RecipeEditor, SplitStats, useDatasetPreview, useSftTaxonomy } from "@/components/sft/dataset-recipe";
import { ConfirmDialog, Dialog } from "@/components/ui/overlay";
import { Badge, Button, Card, CardBody, CardHeader, Checkbox, Field, Input, Select } from "@/components/ui/primitives";
import { type Column, DataTable, Pagination } from "@/components/ui/table";
import { api, apiUrl, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import {
  AUTHORSHIP_LABELS,
  type DatasetItem,
  type DatasetManifest,
  type DatasetVersion,
  DIFFICULTY_LABELS,
  filterSummary,
  groupLabel,
  labelOf,
  percentOf,
  recipeOf,
  recipeProblems,
  REVIEW_LABELS,
  type SftDataset,
  type SftFormat,
  SPLIT_LABELS,
  SPLITS,
  thinkingFieldProblem,
} from "@/lib/sft";
import { bytes, dateTime, plural, relativeTime, shortHash } from "@/lib/utils";

const PAGE = 50;

function Breakdown({ title, values, name = (id) => id }: { title: string; values: Record<string, number> | undefined; name?: (id: string) => string }) {
  const entries = Object.entries(values ?? {});
  return (
    <div className="flex flex-col gap-2">
      <h4 className="text-[11px] font-medium uppercase tracking-wide text-subtle">{title}</h4>
      {entries.length ? <BarList items={entries.map(([id, count]) => ({ key: id, label: name(id), value: count }))} format={(value) => String(value ?? 0)} /> : <p className="text-xs text-muted">None.</p>}
    </div>
  );
}

function Items({ datasetId, version }: { datasetId: string; version: DatasetVersion }) {
  const [split, setSplit] = React.useState("");
  const [page, setPage] = React.useState(1);
  const query = useQuery<{ total: number; items: DatasetItem[] }>({
    queryKey: ["sft-dataset-items", datasetId, version.version, split, page],
    queryFn: () => api(`/sft/datasets/${datasetId}/versions/${version.version}/items`, { params: { split, limit: PAGE, offset: (page - 1) * PAGE } }),
    placeholderData: keepPreviousData,
  });
  const columns: Column<DatasetItem>[] = [
    { key: "position", header: "Line", align: "right", cell: (row) => <span className="tabular text-subtle">{row.position + 1}</span> },
    {
      key: "title",
      header: "Example",
      cell: (row) => (
        <span className="flex flex-col">
          {row.trajectory_exists ? (
            <Link href={`/sft/authoring/${row.trajectory_id}`} className="font-medium hover:underline">
              {row.title || "Untitled trajectory"}
            </Link>
          ) : (
            <span className="font-medium">{row.title || "Untitled trajectory"}</span>
          )}
          <span className="text-[11px] text-subtle">
            {row.gym ?? "—"} · version {row.trajectory_version} · {row.author ?? "—"}
            {!row.trajectory_exists && " · the trajectory was deleted; this version keeps its example"}
          </span>
        </span>
      ),
    },
    { key: "split", header: "Split", cell: (row) => <Badge tone={row.split === "train" ? "info" : row.split === "validation" ? "violet" : "orange"}>{SPLIT_LABELS[row.split]}</Badge> },
    { key: "group", header: "Kept together as", cell: (row) => <span className="text-muted">{groupLabel(row.group)}</span> },
    {
      key: "tags",
      header: "",
      cell: (row) => (
        <span className="flex flex-wrap gap-1.5">
          {row.evaluation_task && <Badge tone="warning">evaluation task</Badge>}
          {row.difficulty && row.difficulty !== "none" && <Badge tone="outline">{row.difficulty}</Badge>}
          {(row.risk_types ?? []).length > 0 && <Badge tone="violet">safety</Badge>}
          {row.review === "self_reviewed" && <Badge tone="orange">self-reviewed</Badge>}
          {row.authorship === "model_assisted" && <Badge tone="outline">model-assisted</Badge>}
        </span>
      ),
    },
    { key: "calls", header: "Tool calls", align: "right", cell: (row) => <span className="tabular text-muted">{row.tool_calls ?? "—"}</span> },
  ];
  return (
    <Card>
      <CardHeader
        title="Examples"
        description="In the order of the lines. The text of an example is in the files."
        actions={
          <Select
            aria-label="Split"
            className="w-40"
            value={split}
            onChange={(event) => {
              setSplit(event.target.value);
              setPage(1);
            }}
          >
            <option value="">All splits</option>
            {SPLITS.map((name) => (
              <option key={name} value={name}>
                {SPLIT_LABELS[name]} ({version.counts.splits[name]})
              </option>
            ))}
          </Select>
        }
      />
      <QueryState query={query}>
        {(data) => (
          <div data-testid="sft-dataset-items">
            <DataTable columns={columns} rows={data.items} rowKey={(row) => row.trajectory_id} empty={<Empty title="This split is empty" />} />
            {data.total > PAGE && (
              <div className="border-t border-border px-3 py-2">
                <Pagination page={page} pageSize={PAGE} total={data.total} onPage={setPage} />
              </div>
            )}
          </div>
        )}
      </QueryState>
    </Card>
  );
}

/** The files of a version: format and thinking settings, the manifest they give, and the download. */
function Files({ dataset, version }: { dataset: SftDataset; version: DatasetVersion }) {
  const [format, setFormat] = React.useState<SftFormat>(dataset.export_format);
  const [field, setField] = React.useState(dataset.thinking_field);
  const [strip, setStrip] = React.useState(false);
  const fieldProblem = version.thinking_mode && !strip ? thinkingFieldProblem(field) : null;
  const params = { format, thinking_field: version.thinking_mode && !strip ? field : undefined, strip_thinking: strip ? "true" : undefined };
  const manifest = useQuery<DatasetManifest>({
    queryKey: ["sft-dataset-manifest", dataset.id, version.version, format, version.thinking_mode && !strip ? field : "", strip],
    queryFn: () => api(`/sft/datasets/${dataset.id}/versions/${version.version}/manifest`, { params }),
    enabled: !fieldProblem,
    placeholderData: keepPreviousData,
    staleTime: Infinity, // a version never changes, so neither does the manifest of one setting
  });
  return (
    <Card>
      <CardHeader title="Files" description="One JSONL file per split and manifest.json, in a zip. Every line is checked against the JSON Schema of its format before it is written." />
      <CardBody className="flex flex-col gap-3">
        <div className="grid gap-3 md:grid-cols-3">
          <Field label="Format">
            <Select value={format} onChange={(event) => setFormat(event.target.value as SftFormat)}>
              <option value="openai">OpenAI-style messages</option>
              <option value="sharegpt">ShareGPT-style conversations</option>
            </Select>
          </Field>
          {version.thinking_mode && (
            <Field label="Thinking field" hint="The key the thinking is written under, to match the chat template of the model to be trained." error={fieldProblem ?? undefined}>
              <Input value={field} disabled={strip} onChange={(event) => setField(event.target.value)} />
            </Field>
          )}
          {version.thinking_mode && (
            <div className="flex flex-col justify-center gap-1">
              <Checkbox checked={strip} onChange={setStrip} label="Leave the thinking out" />
              <span className="text-[11px] text-subtle">Each line is then marked “thinking_stripped”.</span>
            </div>
          )}
        </div>
        {!version.thinking_mode && <p className="text-xs text-muted">This dataset was written without thinking mode: no line has a thinking field, and none can be added.</p>}
        {manifest.error ? (
          <InlineError error={manifest.error} />
        ) : manifest.data ? (
          <div className="flex flex-col gap-2" data-testid="sft-dataset-manifest">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-subtle">
                  <th className="py-1 font-medium">File</th>
                  <th className="py-1 text-right font-medium">Lines</th>
                  <th className="py-1 text-right font-medium">Size</th>
                  <th className="py-1 pl-4 font-medium">SHA-256</th>
                </tr>
              </thead>
              <tbody>
                {manifest.data.files.map((file) => (
                  <tr key={file.name} className="border-t border-border">
                    <td className="py-1 font-mono">{file.name}</td>
                    <td className="tabular py-1 text-right">{file.lines}</td>
                    <td className="tabular py-1 text-right text-muted">{bytes(file.bytes)}</td>
                    <td className="py-1 pl-4 font-mono text-muted" title={file.sha256}>
                      {shortHash(file.sha256, 16)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-[11px] text-subtle">
              Schema version {manifest.data.schema_version} · split seed {manifest.data.split.seed} ·{" "}
              {manifest.data.thinking_mode ? (manifest.data.thinking_stripped ? "thinking left out" : `thinking under “${manifest.data.thinking_field}”`) : "no thinking"} · content hash{" "}
              <span className="font-mono">{shortHash(manifest.data.content_hash, 16)}</span>
            </p>
          </div>
        ) : (
          !fieldProblem && <p className="text-xs text-muted">Building the lines…</p>
        )}
        <div className="flex items-center gap-2">
          {fieldProblem || manifest.error ? (
            <Button disabled>
              <Download /> Download
            </Button>
          ) : (
            <Button asChild>
              <a href={apiUrl(`/sft/datasets/${dataset.id}/versions/${version.version}/export`, params)} data-testid="sft-dataset-download">
                <Download /> Download
              </a>
            </Button>
          )}
          {manifest.data && <CopyButton value={JSON.stringify(manifest.data, null, 2)} label="Copy manifest" />}
        </div>
      </CardBody>
    </Card>
  );
}

/** A further version: the selection is made again, starting from the recipe of the latest one. */
function NewVersion({ dataset, onClose, onMade }: { dataset: SftDataset; onClose: () => void; onMade: (version: number) => void }) {
  const queryClient = useQueryClient();
  const [recipe, setRecipe] = React.useState(() => recipeOf(dataset.latest?.recipe));
  const [note, setNote] = React.useState("");
  const preview = useDatasetPreview(dataset.project_id, recipe);
  const create = useMutation({
    mutationFn: () => api<SftDataset>(`/sft/datasets/${dataset.id}/versions`, { method: "POST", body: { recipe, note } }),
    onSuccess: (made) => {
      queryClient.setQueryData(["sft-dataset", dataset.id], made);
      queryClient.invalidateQueries({ queryKey: ["sft-datasets"] });
      toast.success(`Version ${made.versions} created`);
      onMade(made.versions);
    },
  });
  const blocked = recipeProblems(recipe).length > 0 || !preview.data || preview.data.counts.total === 0 || preview.data.too_many || preview.isFetching;
  return (
    <Dialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={`New version of “${dataset.name}”`}
      description={`The selection is made again from what is approved now and frozen as version ${dataset.versions + 1}. Earlier versions stay as they are.`}
      size="lg"
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => create.mutate()} disabled={blocked} loading={create.isPending}>
            Create version {dataset.versions + 1}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <RecipeEditor recipe={recipe} onChange={setRecipe} preview={preview} />
        <Field label="Note on this version" hint="Optional. Shown in the version history.">
          <Input value={note} onChange={(event) => setNote(event.target.value)} maxLength={2000} />
        </Field>
        {create.error && <InlineError error={create.error} />}
      </div>
    </Dialog>
  );
}

function Version({ dataset, version }: { dataset: SftDataset; version: DatasetVersion }) {
  const taxonomy = useSftTaxonomy();
  const percent = percentOf(version.recipe.ratios);
  const filters = filterSummary(version.recipe.filters, (field, id) =>
    field === "risk_types"
      ? labelOf(taxonomy.data?.risk_types, id)
      : field === "expected_behaviors"
        ? labelOf(taxonomy.data?.expected_behaviors, id)
        : field === "severities"
          ? labelOf(taxonomy.data?.severities, id)
          : field === "turn_tags"
          ? labelOf(taxonomy.data?.turn_tags, id)
          : field === "review"
            ? (REVIEW_LABELS[id] ?? id)
            : field === "authorship"
              ? (AUTHORSHIP_LABELS[id] ?? id)
              : field === "difficulties"
                ? (DIFFICULTY_LABELS[id] ?? id)
                : field === "authors"
                  ? "chosen by account"
                  : id,
  );
  return (
    <div className="flex flex-col gap-4" data-testid="sft-dataset-version">
      <SplitStats counts={version.counts} />
      <DatasetWarnings warnings={version.warnings} />
      <Card>
        <CardHeader title={`Version ${version.version}`} description={version.note || undefined} />
        <CardBody className="flex flex-col gap-4">
          <KeyValue
            columns={3}
            items={[
              ["Made", `${dateTime(version.created_at)}${version.created_by ? ` by ${version.created_by}` : ""}`],
              ["Split seed", <span key="seed" className="tabular">{version.recipe.split_seed}</span>],
              ["Shares", `${percent.train} / ${percent.validation} / ${percent.test} percent`],
              ["Filters", filters.length ? filters.join(" · ") : "none: every approved trajectory of the project"],
              ["Ready-made evaluation tasks", version.recipe.include_evaluation_tasks ? `included (${plural(version.counts.evaluation_tasks, "example")})` : "left out"],
              ["Thinking mode", version.thinking_mode ? "on" : "off"],
              [
                "Content hash",
                <span key="hash" className="font-mono" title={version.content_hash}>
                  {shortHash(version.content_hash, 16)}
                </span>,
              ],
              ["Contrast pairs", version.counts.contrast_pairs],
              ["Tool calls", version.counts.tool_calls],
            ]}
          />
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-4">
            <Breakdown title="Gym" values={version.counts.by_gym} />
            <Breakdown title="Difficulty" values={version.counts.by_difficulty} name={(id) => DIFFICULTY_LABELS[id] ?? id} />
            <Breakdown title="Risk type" values={version.counts.by_risk_type} name={(id) => labelOf(taxonomy.data?.risk_types, id)} />
            <Breakdown title="Review" values={version.counts.by_review} name={(id) => REVIEW_LABELS[id] ?? id} />
          </div>
        </CardBody>
      </Card>
      <Files key={version.version} dataset={dataset} version={version} />
      <Items key={`items-${version.version}`} datasetId={dataset.id} version={version} />
    </div>
  );
}

export default function SftDatasetPage() {
  const { id } = useParams<{ id: string }>();
  const can = useCan();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [chosen, setChosen] = React.useState<number | null>(null);
  const [adding, setAdding] = React.useState(false);
  const [removing, setRemoving] = React.useState(false);
  const query = useQuery<SftDataset>({ queryKey: ["sft-dataset", id], queryFn: () => api(`/sft/datasets/${id}`), enabled: can.sftData });
  const remove = useMutation({
    mutationFn: () => api(`/sft/datasets/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sft-datasets"] });
      toast.success("Dataset deleted");
      router.push("/sft/datasets");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  if (!can.known) return <Loading />;
  if (!can.sftData) return <Empty title="Datasets are not part of authoring" description="Your trajectories and what reviewers wrote about them are under Authoring." />;

  return (
    <QueryState query={query}>
      {(dataset) => {
        const history = dataset.history ?? [];
        const version = history.find((item) => item.version === chosen) ?? history[0];
        return (
          <div>
            <PageHeader
              title={dataset.name}
              description={dataset.description || `From the project “${dataset.project_name ?? "—"}”.`}
              breadcrumb={[{ label: "Datasets", href: "/sft/datasets" }, { label: dataset.name }]}
              actions={
                <>
                  <Select aria-label="Version" className="w-64" value={String(version?.version ?? "")} onChange={(event) => setChosen(Number(event.target.value))}>
                    {history.map((item) => (
                      <option key={item.version} value={item.version}>
                        Version {item.version} · {plural(item.counts.total, "example")} · {relativeTime(item.created_at)}
                      </option>
                    ))}
                  </Select>
                  {can.sftManage && dataset.can_manage && (
                    <>
                      <Button variant="secondary" onClick={() => setAdding(true)}>
                        <Plus /> New version
                      </Button>
                      <Button variant="ghost" size="icon" aria-label="Delete dataset" onClick={() => setRemoving(true)}>
                        <Trash2 />
                      </Button>
                    </>
                  )}
                </>
              }
            />
            {version ? (
              <>
                {version.version !== dataset.versions && (
                  <Notice className="mb-4">
                    You are looking at version {version.version}. The latest is version {dataset.versions}.
                  </Notice>
                )}
                <Version key={version.version} dataset={dataset} version={version} />
              </>
            ) : (
              <Empty title="This dataset has no version" />
            )}
            {adding && (
              <NewVersion
                dataset={dataset}
                onClose={() => setAdding(false)}
                onMade={(made) => {
                  setAdding(false);
                  setChosen(made);
                }}
              />
            )}
            <ConfirmDialog
              open={removing}
              onOpenChange={setRemoving}
              title={`Delete “${dataset.name}”?`}
              description={`All ${plural(dataset.versions, "version")} and their frozen examples are deleted. The trajectories stay. Files that were downloaded are not affected. This cannot be undone.`}
              confirmLabel="Delete dataset"
              danger
              loading={remove.isPending}
              onConfirm={() => remove.mutate()}
            />
          </div>
        );
      }}
    </QueryState>
  );
}
