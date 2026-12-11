// Copies the Monaco editor's static files into public/, so the editor is served by this app instead of
// being fetched from a CDN at runtime (no third-party requests, works offline).
import { cpSync, existsSync, mkdirSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const source = join(root, "node_modules", "monaco-editor", "min", "vs");
const target = join(root, "public", "monaco", "vs");

if (!existsSync(source)) {
  console.warn("[copy-monaco] monaco-editor is not installed yet; skipped.");
} else {
  rmSync(target, { recursive: true, force: true });
  mkdirSync(dirname(target), { recursive: true });
  cpSync(source, target, { recursive: true });
  console.log("[copy-monaco] copied editor assets to public/monaco/vs");
}
