"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";
import * as React from "react";

import { CodeBlock, CopyButton, QueryState } from "@/components/common";
import { Checkbox, Field, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import type { SftExport, SftFormat, SftTrajectory } from "@/lib/sft";

const FORMATS: Array<{ value: SftFormat; label: string }> = [
  { value: "openai", label: "OpenAI-style messages" },
  { value: "sharegpt", label: "ShareGPT" },
];

/**
 * The line this trajectory would be in an export, as it stands now. It holds what a model would see and what
 * the assistant did - nothing of the hidden state - and it is checked against the JSON Schema of its format.
 */
export function ExportPanel({ trajectory }: { trajectory: SftTrajectory }) {
  const [format, setFormat] = React.useState<SftFormat>(trajectory.project.export_format);
  const [strip, setStrip] = React.useState(false);
  const preview = useQuery<SftExport>({
    queryKey: ["sft-export", trajectory.id, trajectory.revision, format, strip],
    queryFn: () => api(`/sft/trajectories/${trajectory.id}/export`, { params: { format, strip_thinking: strip } }),
  });

  return (
    <div className="flex flex-col gap-3" data-testid="sft-export">
      <Field label="Format">
        <Select aria-label="Export format" value={format} onChange={(event) => setFormat(event.target.value as SftFormat)}>
          {FORMATS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
              {item.value === trajectory.project.export_format ? " (the project's format)" : ""}
            </option>
          ))}
        </Select>
      </Field>
      {trajectory.thinking_mode ? (
        <Checkbox
          checked={strip}
          onChange={setStrip}
          label={
            <span>
              <span className="font-medium">Leave the thinking out</span>
              <span className="block text-xs text-muted">The line is then marked “thinking_stripped”.</span>
            </span>
          }
        />
      ) : (
        <p className="text-xs text-muted">This project does not use thinking mode: no line has a thinking key.</p>
      )}

      <QueryState query={preview} loadingLabel="Building the line…">
        {(data) => (
          <>
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs" data-testid="sft-export-valid" data-valid={data.valid}>
              {data.valid ? (
                <>
                  <CheckCircle2 className="size-4 text-success" />
                  <span>Passes the schema of this format (version {data.schema_version}).</span>
                </>
              ) : (
                <>
                  <XCircle className="size-4 text-danger" />
                  <span>Does not pass the schema yet:</span>
                </>
              )}
            </div>
            {!data.valid && (
              <ul className="list-disc pl-5 text-xs text-muted" data-testid="sft-export-problems">
                {data.problems.map((problem) => (
                  <li key={problem} className="break-words">
                    {problem}
                  </li>
                ))}
              </ul>
            )}
            {data.thinking_mode && !data.thinking_stripped && (
              <p className="text-xs text-muted">
                The thinking is written under the key <span className="font-mono">{data.thinking_field}</span>, the name set on the project. It is text written for training, not a model&apos;s own reasoning.
              </p>
            )}
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium">The line, laid out for reading</span>
              <CopyButton value={data.text} label="Copy the line as it is written into a file" />
            </div>
            <CodeBlock maxHeight={420} className="text-[11px]">
              {JSON.stringify(data.line, null, 2)}
            </CodeBlock>
          </>
        )}
      </QueryState>
      <p className="text-[11px] text-subtle">This is a preview of one line; its metadata says how the trajectory was reviewed. Whole files - approved trajectories with splits and a manifest - are made under Datasets.</p>
    </div>
  );
}
