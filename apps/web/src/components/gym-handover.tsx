"use client";

import { Download } from "lucide-react";
import * as React from "react";

import { Notice } from "@/components/common";
import { Dialog } from "@/components/ui/overlay";
import { Button, Checkbox, Field, Select } from "@/components/ui/primitives";
import { apiUrl } from "@/lib/api";
import { useCan } from "@/lib/hooks";

const PARTS: Array<{ id: string; label: string; detail: string }> = [
  { id: "database", label: "Database", detail: "The starting database as a SQLite file." },
  { id: "schema", label: "Schema", detail: "The statements that create the tables, and a list of tables, columns and keys." },
  { id: "tools", label: "Tools", detail: "Every tool with its description and its input and output schema." },
  { id: "docs", label: "Description", detail: "The gym's description, the instructions for agents and the default system message." },
];

/** One ZIP of a gym to hand to somebody outside: starting database, schema, tools and description. */
export function GymHandover({ gym }: { gym: { id: string; name: string; version: string; database?: { seeds?: Array<{ id: string; name?: string; is_default?: boolean }> } } }) {
  const can = useCan();
  const seeds = gym.database?.seeds ?? [];
  const [open, setOpen] = React.useState(false);
  const [seed, setSeed] = React.useState("");
  const [parts, setParts] = React.useState<string[]>(PARTS.map((part) => part.id));
  const [exact, setExact] = React.useState(false);
  if (!can.write) return null;

  const chosen = PARTS.filter((part) => parts.includes(part.id)).map((part) => part.id);
  const href = apiUrl(`/gyms/${gym.id}/handover`, { version: gym.version, seed_id: seed, parts: chosen.join(","), secrets: exact ? "kept" : undefined });
  const withData = chosen.includes("database");

  return (
    <>
      <Button size="sm" onClick={() => setOpen(true)}>
        <Download /> Download
      </Button>
      {open && (
        <Dialog
          open
          onOpenChange={setOpen}
          title={`Download ${gym.name}`}
          description="One ZIP to hand to somebody outside: it opens without this platform. Tasks, golden solutions, verifiers and the code behind the tools are not part of it."
          footer={
            <>
              <Button onClick={() => setOpen(false)}>Close</Button>
              {chosen.length === 0 ? (
                <Button variant="primary" disabled>
                  <Download /> Download the package
                </Button>
              ) : (
                <Button asChild variant="primary">
                  <a href={href} data-testid="handover-link" onClick={() => setOpen(false)}>
                    <Download /> Download the package
                  </a>
                </Button>
              )}
            </>
          }
        >
          <div className="flex flex-col gap-4" data-testid="gym-handover">
            {seeds.length > 1 && (
              <Field label="Database" hint="A gym can have several starting databases; one goes into a package.">
                <Select aria-label="Database to hand over" value={seed} onChange={(event) => setSeed(event.target.value)}>
                  <option value="">The default database of the gym</option>
                  {seeds.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name || item.id}
                    </option>
                  ))}
                </Select>
              </Field>
            )}
            <fieldset className="flex flex-col gap-2">
              <legend className="mb-1 text-xs font-medium text-muted">What goes into the package</legend>
              {PARTS.map((part) => (
                <Checkbox
                  key={part.id}
                  checked={parts.includes(part.id)}
                  onChange={(on) => setParts((current) => (on ? [...current, part.id] : current.filter((item) => item !== part.id)))}
                  label={
                    <span>
                      <span className="font-medium">{part.label}</span>
                      <span className="block text-xs text-muted">{part.detail}</span>
                    </span>
                  }
                />
              ))}
            </fieldset>
            {withData &&
              (exact ? (
                <Notice tone="warning">
                  The exact file holds the columns the gym marks as private: tokens, password hashes, account numbers. Hand it only to somebody who may have them.
                </Notice>
              ) : (
                <Notice>
                  Columns the gym marks as private (tokens, password hashes, account numbers) are blanked in the copy. The README in the package lists them. The tools
                  never return these columns.
                </Notice>
              ))}
            {withData && can.admin && (
              <Checkbox
                checked={exact}
                onChange={setExact}
                label={
                  <span>
                    <span className="font-medium">Keep the private columns (exact file)</span>
                    <span className="block text-xs text-muted">For administrators. Needed only when the other side must reproduce the database fingerprints of this platform.</span>
                  </span>
                }
              />
            )}
            <p className="text-xs text-muted">Every download is written to the audit log.</p>
          </div>
        </Dialog>
      )}
    </>
  );
}
