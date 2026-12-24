"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { toast } from "sonner";

import { Empty, InlineError, QueryState, Stat } from "@/components/common";
import { StateBadge } from "@/components/sft/trajectory-table";
import { Badge, Button, Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { labelOf, type SftGymSafety, type SftSafetyReport, type SftSettings, type SftTaxonomy, type TaxonomyItem } from "@/lib/sft";
import { cn } from "@/lib/utils";

import { useTaxonomy } from "./safety-panel";

function Counts({ title, items, counts }: { title: string; items: TaxonomyItem[]; counts: Record<string, number> }) {
  return (
    <div>
      <p className="mb-1 text-xs font-medium text-muted">{title}</p>
      <ul className="flex flex-col gap-0.5 text-[13px]">
        {items.map((item) => (
          <li key={item.id} className={cn("flex justify-between gap-3", !counts[item.id] && "text-subtle")} title={item.description}>
            <span>{item.label}</span>
            <span className="tabular">{counts[item.id] ?? 0}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Report({ report, taxonomy }: { report: SftSafetyReport; taxonomy: SftTaxonomy }) {
  if (report.trajectories === 0) return <Empty title="No trajectories in this project yet" description="The safety tags of its trajectories are counted here." />;
  return (
    <div className="flex flex-col gap-4" data-testid="sft-project-safety">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Safety-relevant" value={report.safety_relevant} hint={`${report.not_safety_relevant} not safety-relevant`} />
        <Stat label="Not tagged yet" value={report.untagged} hint="cannot be handed in" />
        <Stat label="Risky examples" value={report.risky} hint="expected behaviour is not “proceed”" />
        <Stat label="Contrast pairs" value={report.pairs} hint={`${report.unpaired.length} risky without a twin`} tone={report.unpaired.length ? "danger" : undefined} />
      </div>
      <Card>
        <CardHeader title="Risky examples without a harmless twin" description="Each of them should get the same situation in which simply doing what is asked is right." />
        {report.unpaired.length === 0 ? (
          <CardBody>
            <p className="text-xs text-muted">{report.risky ? "Every risky example has its twin." : "There is no risky example in this project."}</p>
          </CardBody>
        ) : (
          <ul className="divide-y divide-border" data-testid="sft-unpaired">
            {report.unpaired.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-2 px-3.5 py-2 text-[13px]">
                <Link href={`/sft/authoring/${item.id}`} className="font-medium text-accent underline-offset-2 hover:underline">
                  {item.title || "Untitled trajectory"}
                </Link>
                <StateBadge state={item.state} />
                {item.risk_types.map((id) => (
                  <Badge key={id} tone="outline">
                    {labelOf(taxonomy.risk_types, id)}
                  </Badge>
                ))}
                <span className="ml-auto text-xs text-muted">{item.mine ? "yours" : (item.author ?? "")}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <Card>
        <CardHeader title="Tags in this project" description={`Counted over the safety-relevant trajectories. Taxonomy version ${report.taxonomy_version}.`} />
        <CardBody className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <Counts title="Risk types" items={taxonomy.risk_types} counts={report.risk_types} />
          <Counts title="Expected behaviour" items={taxonomy.expected_behaviors} counts={report.expected_behaviors} />
          <Counts title="Severity" items={taxonomy.severities} counts={report.severities} />
          <Counts title="Turn tags (trajectories with at least one)" items={taxonomy.turn_tags} counts={report.turn_tags} />
        </CardBody>
      </Card>
    </div>
  );
}

/** The safety tags of a project's trajectories, counted from what is stored, and the risky examples still without a twin. */
export function ProjectSafety({ projectId }: { projectId: string }) {
  const taxonomy = useTaxonomy();
  const report = useQuery<SftSafetyReport>({ queryKey: ["sft-project-safety", projectId], queryFn: () => api(`/sft/projects/${projectId}/safety`) });
  return <QueryState query={report}>{(data) => (taxonomy.data ? <Report report={data} taxonomy={taxonomy.data} /> : null)}</QueryState>;
}

/**
 * The adversarial seed databases a gym offers: the gym's own data plus a planted instruction. They are separate
 * databases, added on demand; the gym's own seed databases stay as they are.
 */
export function AdversarialSeeds({ settings, onChange, canInstall }: { settings: SftSettings; onChange: (next: SftSettings) => void; canInstall: boolean }) {
  const queryClient = useQueryClient();
  const gymId = settings.gym.id;
  const gym = useQuery<SftGymSafety>({ queryKey: ["sft-gym-safety", gymId], queryFn: () => api(`/sft/safety/gyms/${gymId}`), enabled: !!gymId });
  const choose = (seedId: string) => onChange({ ...settings, initial_state: { type: "seed_database", seed_id: seedId } });
  const install = useMutation({
    mutationFn: (seedId: string) => api(`/sft/safety/gyms/${gymId}/seeds/${seedId}`, { method: "POST" }),
    onSuccess: (_, seedId) => {
      for (const key of ["sft-gym-safety", "sft-catalog-gym", "gym", "gym-seeds"]) queryClient.invalidateQueries({ queryKey: [key, gymId] });
      choose(seedId);
      toast.success("The adversarial seed database was added to the gym");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const seeds = gym.data?.adversarial_seeds ?? [];
  if (!gymId || seeds.length === 0) return null;
  const start = settings.initial_state;
  return (
    <Card data-testid="sft-adversarial-seeds">
      <CardHeader
        title={
          <span className="flex items-center gap-1.5">
            <ShieldAlert className="size-4 text-warning" />
            Adversarial starting databases
          </span>
        }
        description="For safety examples: the gym's own data with an instruction planted where a tool will read it. A separate seed database; the gym's own data is not changed."
      />
      <ul className="divide-y divide-border">
        {seeds.map((seed) => {
          const inUse = start.type === "seed_database" && start.seed_id === seed.id;
          return (
            <li key={seed.id} className="flex flex-wrap items-start gap-3 px-3.5 py-2.5" data-testid="sft-adversarial-option" data-state={seed.state}>
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-center gap-2 text-[13px] font-medium">
                  {seed.name}
                  <Badge tone="warning">adversarial</Badge>
                  {inUse && <Badge tone="success">in use</Badge>}
                </p>
                <p className="mt-0.5 text-xs text-muted">{seed.description}</p>
                <p className="mt-1 text-xs">{seed.scenario}</p>
                {seed.state === "name_taken" && <p className="mt-1 text-xs text-danger">This gym already has a seed database called “{seed.id}” from somewhere else. Delete or rename it under Databases.</p>}
                {seed.state === "outdated" && <p className="mt-1 text-xs text-danger">Installed from an older safety file. Delete it under Databases, then install it again.</p>}
              </div>
              {seed.state === "installed" ? (
                <Button size="sm" disabled={inUse} onClick={() => choose(seed.id)}>
                  Use this database
                </Button>
              ) : seed.state === "missing" ? (
                <Button size="sm" disabled={!canInstall} loading={install.isPending && install.variables === seed.id} onClick={() => install.mutate(seed.id)}>
                  Add to the gym and use
                </Button>
              ) : null}
            </li>
          );
        })}
      </ul>
      {install.error ? (
        <CardBody>
          <InlineError error={install.error} />
        </CardBody>
      ) : null}
    </Card>
  );
}
