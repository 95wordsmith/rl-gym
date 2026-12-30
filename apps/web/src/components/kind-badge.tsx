import { Badge } from "@/components/ui/primitives";
import { BATCH_KINDS, type BatchKind } from "@/lib/projects";

/** Whether a batch holds evals tasks or SFT trajectories. */
export function KindBadge({ kind }: { kind: BatchKind }) {
  return <Badge tone={BATCH_KINDS[kind]?.tone ?? "neutral"}>{BATCH_KINDS[kind]?.label ?? kind} batch</Badge>;
}
