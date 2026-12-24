import { expect, type Locator, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { inflateRawSync } from "node:zlib";

type Role = "admin" | "researcher" | "viewer" | "annotator" | "annotator2" | "reviewer";

/** Fixture accounts of the isolated test platform, written by scripts/e2e_server.py when it starts. */
function accounts(): Record<Role, { email: string; password: string }> {
  return JSON.parse(readFileSync(join(__dirname, ".accounts.json"), "utf-8"));
}

export async function signIn(page: Page, role: Role = "researcher"): Promise<void> {
  const account = accounts()[role];
  await page.goto("/login");
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  // An annotator has no part in the rest of the platform and lands on the authoring page.
  await expect(page.getByRole("heading", { name: role.startsWith("annotator") ? "Authoring" : "Dashboard" })).toBeVisible();
}

/** The Helpdesk gym's own data without its knowledge base, as an uploadable seed file (scripts/e2e_server.py). */
export const SEED_FILE = join(__dirname, ".seed-helpdesk.sql");

export const EASY_TASK = "Raise the priority of an outage ticket";
export const MEDIUM_TASK = "Close out a duplicate ticket";
export const SCRIPTED_MODEL = "Scripted oracle replay (testing only)";
/** Not a language model: a local endpoint that follows a few fixed rules (tests/stub_model.py). */
export const STAND_IN_MODEL = "Stand-in model (tests)";

/** Choose a tool in a tool runner and wait until its ready-made arguments are filled in. */
export async function chooseTool(runner: Locator, name: string): Promise<void> {
  await runner.getByLabel("Filter tools").fill(name);
  await runner.getByRole("button", { name }).first().click();
  await expect(runner.getByText("Looking up a working example…")).toHaveCount(0);
}

/** Carry out a tool call with the given values; the other arguments stay as they were filled in. */
export async function callTool(runner: Locator, name: string, values: Record<string, string>): Promise<void> {
  await chooseTool(runner, name);
  for (const [label, value] of Object.entries(values)) {
    const field = runner.getByLabel(new RegExp(`^${label}( \\*)?$`)).first();
    if ((await field.evaluate((node) => node.tagName)) === "SELECT") await field.selectOption(value);
    else await field.fill(value);
  }
  await runner.getByRole("button", { name: /^Execute/ }).click();
  await expect(runner.getByTestId("tool-result")).toBeVisible();
}

/**
 * Replace the text of the first code editor on the page.
 *
 * The text arrives as one input event. Typed key by key it can be garbled on a busy machine: the editor is a
 * controlled component, and a late re-render can put back the text of a few keystrokes ago.
 */
export async function setEditorText(page: Page, text: string): Promise<void> {
  const editor = page.locator(".monaco-editor").first();
  await editor.click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText(text);
  await expect(editor.locator(".view-lines")).toContainText(text.slice(0, 12));
}

/** Screenshots for reviewing layout by eye (test-results/screens). */
export async function snap(page: Page, name: string): Promise<void> {
  await page.screenshot({ path: `test-results/screens/${name}.png`, fullPage: false });
}

/** Start a run of a task with the scripted provider and wait until it has finished. */
export async function runTask(page: Page, taskName: string = EASY_TASK): Promise<string> {
  await page.goto("/tasks");
  await page.getByRole("link", { name: taskName, exact: true }).click();
  await page.getByRole("button", { name: "Run", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Run this task" });
  await dialog.getByRole("combobox").first().selectOption({ label: `${SCRIPTED_MODEL} (scripted) — scripted, testing only` });
  await dialog.getByRole("button", { name: "Start run" }).click();
  await page.waitForURL(/\/runs\/[0-9A-Z]{26}$/);
  await expect(page.getByText("Succeeded").first()).toBeVisible({ timeout: 60_000 });
  return page.url().split("/").pop()!;
}

/** The files of a zip archive as text, by name. Enough for the archives the platform writes (stored or deflated, no zip64). */
export function unzip(archive: Buffer): Record<string, string> {
  const end = archive.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  if (end < 0) throw new Error("not a zip archive");
  const files: Record<string, string> = {};
  let at = archive.readUInt32LE(end + 16);
  for (let entry = 0; entry < archive.readUInt16LE(end + 10); entry += 1) {
    const method = archive.readUInt16LE(at + 10);
    const size = archive.readUInt32LE(at + 20);
    const nameLength = archive.readUInt16LE(at + 28);
    const local = archive.readUInt32LE(at + 42);
    const name = archive.toString("utf8", at + 46, at + 46 + nameLength);
    const start = local + 30 + archive.readUInt16LE(local + 26) + archive.readUInt16LE(local + 28);
    const data = archive.subarray(start, start + size);
    files[name] = (method === 0 ? data : inflateRawSync(data)).toString("utf8");
    at += 46 + nameLength + archive.readUInt16LE(at + 30) + archive.readUInt16LE(at + 32);
  }
  return files;
}
