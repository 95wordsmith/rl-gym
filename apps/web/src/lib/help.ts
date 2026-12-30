/**
 * Which part of the handbook explains which page. Kept apart from `handbook.ts`, so that the text of the handbook is
 * only loaded by the pages that show it. A test checks that every address exists.
 */
const HELP: Array<[RegExp, string]> = [
  [/^\/$/, "batches-and-analytics#the-dashboard"],
  [/^\/gyms\/register/, "building-a-gym#uploading-a-gym-through-the-browser"],
  [/^\/gyms\/./, "gyms#a-gyms-own-page"],
  [/^\/gyms/, "gyms#the-gym-list"],
  [/^\/databases/, "databases#your-own-databases"],
  [/^\/snapshots/, "databases#snapshots"],
  [/^\/tools/, "tools#trying-a-tool-by-hand"],
  [/^\/models/, "models#registering-a-model"],
  [/^\/chat\/./, "chat#talking"],
  [/^\/chat/, "chat#starting-a-session"],
  [/^\/tasks\/(new|[^/]+\/edit)/, "tasks#creating-a-task"],
  [/^\/tasks\/./, "tasks#a-tasks-page"],
  [/^\/tasks/, "tasks#the-task-list"],
  [/^\/runs\/compare/, "runs#comparing-runs"],
  [/^\/runs\/./, "runs#the-tabs"],
  [/^\/runs/, "runs#the-list-of-all-runs"],
  [/^\/batches\/./, "batches-and-analytics#reading-a-batch"],
  [/^\/batches/, "batches-and-analytics#starting-a-rollout"],
  [/^\/analytics/, "batches-and-analytics#analytics"],
  [/^\/projects\/[^/]+\/batches/, "projects#a-batch"],
  [/^\/projects\/./, "projects#a-projects-page"],
  [/^\/projects/, "projects#the-project-list"],
  [/^\/sft\/authoring\/new/, "training-data#starting-a-trajectory"],
  [/^\/sft\/authoring\/./, "training-data#the-workspace"],
  [/^\/sft\/authoring/, "training-data#finding-your-work"],
  [/^\/sft\/review/, "training-data#the-review-queue"],
  [/^\/sft\/datasets/, "training-data#datasets"],
  [/^\/sft\/coverage/, "training-data#coverage"],
  [/^\/sft\/projects\/./, "training-data#a-projects-page"],
  [/^\/sft/, "training-data#projects"],
  [/^\/settings/, "admin-and-settings"],
];

export const HELP_TARGETS = HELP.map(([, target]) => target);

export function helpFor(pathname: string): string {
  const entry = HELP.find(([pattern]) => pattern.test(pathname));
  return entry ? `/handbook/${entry[1]}` : "/handbook";
}
