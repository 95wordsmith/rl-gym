/** Client projects: a project for a client holds batches, and a batch holds a set of tasks of one kind. */

export type BatchKind = "evals" | "sft";

export const BATCH_KINDS: Record<BatchKind, { label: string; holds: string; tone: "info" | "violet" }> = {
  evals: { label: "Evals", holds: "Tasks of the platform: a request, a golden solution and verifiers.", tone: "info" },
  sft: { label: "SFT", holds: "Trajectories written in the SFT module.", tone: "violet" },
};

export interface ClientBatch {
  id: string;
  project_id: string;
  name: string;
  kind: BatchKind;
  description: string;
  items: number;
  created_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface ClientProject {
  id: string;
  name: string;
  client: string;
  description: string;
  created_by: string | null;
  created_at: string;
  updated_at: string;
  batch_count: number;
  task_count: number;
  kinds: Record<BatchKind, number>;
  batches?: ClientBatch[];
}

/** One task in a batch, as it is now. `exists` is false when it was deleted after it was added. */
export interface BatchTask {
  id: string;
  ref_id: string;
  added_at: string;
  exists: boolean;
  name?: string;
  gym_id?: string | null;
  // evals
  difficulty?: string | null;
  category?: string | null;
  validation_status?: string;
  validation_stale?: boolean;
  archived?: boolean;
  // sft
  state?: string;
  sft_project?: string | null;
  author?: string | null;
}

export interface ClientBatchDetail extends ClientBatch {
  project: { id: string; name: string; client: string };
  tasks: BatchTask[];
}
