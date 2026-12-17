import { expect, type Locator, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

type Role = "admin" | "researcher" | "viewer";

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
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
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
