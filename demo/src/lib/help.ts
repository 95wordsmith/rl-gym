/** Which part of the handbook explains which page. */
const HELP: Array<[RegExp, string]> = [
  [/^\/$/, "batches-and-analytics#the-dashboard"],
  [/^\/gyms\/./, "gyms#a-gyms-own-page"],
  [/^\/gyms/, "gyms#the-gym-list"],
  [/^\/databases/, "databases"],
  [/^\/tools/, "tools#trying-a-tool-by-hand"],
  [/^\/models/, "models#registering-a-model"],
  [/^\/chat/, "chat"],
  [/^\/tasks\/./, "tasks#a-tasks-page"],
  [/^\/tasks/, "tasks#the-task-list"],
  [/^\/analytics/, "batches-and-analytics"],
  [/^\/get-started/, "getting-started"],
];

export function helpFor(pathname: string): string {
  const entry = HELP.find(([pattern]) => pattern.test(pathname));
  return entry ? `/handbook/${entry[1]}` : "/handbook";
}
