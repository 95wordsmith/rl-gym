// Build-time only: lists of ids for pre-rendering the detail pages (static export).
import fs from "node:fs";
import path from "node:path";

function read(file: string): any {
  return JSON.parse(fs.readFileSync(path.join(process.cwd(), "public", "data", file), "utf-8"));
}

export const gymIds = (): string[] => read("catalog.json").gyms.map((g: any) => g.id);
export const taskIds = (): string[] => read("tasks.json").map((t: any) => t.id);
