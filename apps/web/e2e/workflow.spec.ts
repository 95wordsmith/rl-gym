import { expect, test } from "@playwright/test";

import { callTool, EASY_TASK, MEDIUM_TASK, signIn, snap, STAND_IN_MODEL } from "./helpers";

test("a task is solved, verified and checked inside the form before it is saved", async ({ page }) => {
  test.setTimeout(180_000);
  await signIn(page);
  await page.goto("/tasks/new?gym=helpdesk");
  // The gym's default system message is already there.
  await expect(page.locator("#section-D").locator(".monaco-editor")).toContainText(/support/i);
  await page.locator("#section-A").getByRole("textbox", { name: "Name" }).fill("E2E: escalate the outage");
  await page.getByLabel("User prompt").fill("Ticket T-1042 is about an outage. Raise its priority to urgent and leave an internal note that engineering was informed.");

  // Solve it on a private copy of the starting database: the calls become the golden solution.
  const bench = page.getByTestId("workbench");
  await bench.getByRole("button", { name: "Open a working copy" }).click();
  const runner = bench.getByTestId("tool-runner");
  await expect(runner).toBeVisible();
  await callTool(runner, "set_ticket_priority", { ticket_id: "T-1042", priority: "urgent" });
  await expect(bench.getByTestId("solution-step")).toHaveCount(1);
  await callTool(runner, "add_internal_note", { ticket_id: "T-1042", body: "Engineering was informed about the outage." });
  await expect(bench.getByTestId("solution-step")).toHaveCount(2);
  await expect(bench.getByTestId("workbench-changes")).not.toHaveText("no row changed");
  await snap(page, "task-golden-solution");

  // Verifiers are drafted from what the solution changed, then tried before and after it.
  const verifiers = page.locator("#section-I");
  await verifiers.getByRole("button", { name: "Suggest from the solution" }).click();
  const suggestion = page.getByRole("dialog");
  await suggestion.getByRole("button", { name: /^Add \d/ }).click();
  await verifiers.getByRole("button", { name: "Run all verifiers" }).click();
  await expect(page.getByTestId("trial-summary")).toHaveAttribute("data-good", "true", { timeout: 60_000 });
  const results = verifiers.getByTestId("verifier-result");
  for (const result of await results.all()) await expect(result).toHaveAttribute("data-verdict", /^(works|guard)$/);
  await snap(page, "task-verifiers-tried");

  // Playing on the copy does not touch the solution, and the copy can be reset here.
  await bench.getByLabel("Which calls become steps").selectOption("off");
  await callTool(runner, "set_ticket_priority", { ticket_id: "T-1107", priority: "low" });
  await expect(bench.getByTestId("solution-step")).toHaveCount(2);
  await bench.getByRole("button", { name: "Reset database" }).click();
  await expect(bench.getByTestId("workbench-changes")).toHaveText("no row changed");

  await page.locator("#section-J").getByRole("button", { name: "Check everything" }).click();
  await expect(page.locator("[data-testid=check-status][data-state=passed]").first()).toBeVisible({ timeout: 60_000 });
  await page.getByRole("button", { name: "Save and validate" }).click();
  await page.waitForURL(/\/tasks\/[0-9A-Z]{26}$/);
  await expect(page.getByText("Validated").first()).toBeVisible({ timeout: 60_000 });
});

test("a verifier that proves nothing is called out before the task is used", async ({ page }) => {
  await signIn(page);
  await page.goto("/tasks");
  await page.getByRole("link", { name: EASY_TASK, exact: true }).click();
  await page.getByRole("button", { name: "Duplicate" }).click();
  await page.waitForURL(/\/edit$/);
  const verifiers = page.locator("#section-I");
  await verifiers.getByRole("button", { name: "Add verifier" }).click();
  const added = verifiers.getByTestId("verifier").last();
  await added.getByLabel("Expected values").fill('{"n": 1}');
  await added.locator(".monaco-editor").first().click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText("SELECT COUNT(*) AS n FROM tickets WHERE id = 'T-1107'");
  await added.getByRole("button", { name: /^Run verifier/ }).click();
  await expect(added.getByTestId("verifier-result")).toHaveAttribute("data-verdict", "always_passes", { timeout: 60_000 });
  await snap(page, "task-verifier-always-passes");
});

test("chat: a conversation over several messages, every step, the changed rows, reset, a second session, delete", async ({ page }) => {
  test.setTimeout(180_000);
  await signIn(page);
  await page.goto("/chat");
  await expect(page.getByRole("heading", { name: "New chat session" })).toBeVisible();
  await page.getByLabel("Model *", { exact: true }).selectOption({ label: STAND_IN_MODEL });
  await page.getByLabel("Gym *", { exact: true }).selectOption({ label: "Customer Support / Helpdesk" });
  await page.getByLabel("First message", { exact: true }).fill("Please raise T-1042.");
  await page.getByRole("button", { name: "Create and send" }).click();
  await page.waitForURL(/\/chat\/[0-9A-Z]{26}$/);
  await expect(page.getByTestId("chat-call").first()).toContainText("set_ticket_priority", { timeout: 60_000 });
  await expect(page.getByText("now has:")).toBeVisible({ timeout: 60_000 });

  // The follow-up is answered on the same database.
  await page.getByLabel("Message", { exact: true }).fill("look at T-1042");
  await page.keyboard.press("Enter");
  await expect(page.getByText("now has:")).toHaveCount(2, { timeout: 60_000 });
  await expect(page.getByTestId("chat-call")).toHaveCount(2);
  await expect(page.getByRole("list", { name: "Conversation" }).locator("code", { hasText: "high" })).toHaveCount(2);
  await snap(page, "chat-conversation");
  await page.getByRole("tab", { name: "Changes" }).click();
  await expect(page.getByRole("tabpanel", { name: /Changes/ })).toContainText("priority");
  await page.getByRole("tab", { name: "What the model sees" }).click();
  await expect(page.getByRole("tabpanel", { name: "What the model sees" })).toContainText(/support/i);

  // Only the database is reset; the conversation says so and goes on.
  await page.getByRole("tab", { name: "Changes" }).click();
  await page.getByRole("button", { name: "Reset the database" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Reset", exact: true }).click();
  await expect(page.getByText("No differences")).toBeVisible({ timeout: 60_000 });
  await page.getByRole("tab", { name: "Conversation" }).click();
  await expect(page.getByText(/The database was reset to its starting state/)).toBeVisible();

  // A second session beside the first one.
  const first = page.url();
  await page.getByRole("button", { name: "Rename this session" }).click();
  await page.getByLabel("Name of the session").fill("E2E first session");
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Duplicate" }).click();
  await expect(page).not.toHaveURL(first);
  await page.waitForURL(/\/chat\/[0-9A-Z]{26}$/);
  await expect(page.getByText("Nothing was said yet")).toBeVisible();
  const sessions = page.getByRole("navigation", { name: "Chat sessions" });
  await sessions.getByText("E2E first session", { exact: true }).click();
  await expect(page).toHaveURL(first);
  await expect(page.getByText("now has:")).toHaveCount(2);

  await page.getByRole("button", { name: "More actions" }).click();
  await page.getByRole("menuitem", { name: "Delete session" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page).toHaveURL(/\/chat$/);
  await expect(sessions.getByText("E2E first session", { exact: true })).toHaveCount(0);
});

test("task reviews: automatic checks, the opinion of a model, and the history", async ({ page }) => {
  test.setTimeout(180_000);
  await signIn(page);
  // Not the easy task: other tests leave copies of it behind, and a review rightly complains about those.
  await page.goto("/tasks/helpdesk.medium_close_duplicate?tab=reviews");
  await expect(page.getByText("This task has not been reviewed")).toBeVisible();
  const detail = page.getByTestId("review-detail");
  const dialog = page.getByRole("dialog");

  await page.getByRole("button", { name: "Review", exact: true }).click();
  await dialog.getByLabel("Reviewing model").selectOption({ index: 0 }); // none: automatic checks only
  await dialog.getByRole("button", { name: "Start review" }).click();
  await expect(detail).toHaveAttribute("data-status", "completed", { timeout: 90_000 });
  await expect(detail).toHaveAttribute("data-verdict", "ready");
  await expect(page.getByTestId("review-checks")).toBeVisible();

  await page.getByRole("button", { name: "New review" }).click();
  await dialog.getByLabel("Reviewing model").selectOption({ label: `${STAND_IN_MODEL} (openai_compatible)` });
  await dialog.getByLabel("Remark for the reviewer").fill("be strict");
  await dialog.getByRole("button", { name: "Start review" }).click();
  await expect(detail).toHaveAttribute("data-verdict", "needs_attention", { timeout: 90_000 });
  await expect(page.getByText("The request does not name the ticket.").first()).toBeVisible();
  await snap(page, "task-review");
  await page.goto("/tasks");
  const row = page.getByRole("row").filter({ has: page.getByRole("link", { name: MEDIUM_TASK, exact: true }) });
  await expect(row).toContainText("Needs attention"); // the list of tasks shows the latest verdict

  // Another opinion is compared with the one before.
  await page.goBack();
  await page.getByRole("button", { name: "Review again" }).click();
  await dialog.getByLabel("Remark for the reviewer").fill("");
  await dialog.getByRole("button", { name: "Start review" }).click();
  await expect(page.locator("[data-testid=review-detail][data-status=completed][data-verdict=ready]")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByText("Compared with the review before")).toBeVisible();
  await expect(page.getByTestId("review-history").getByRole("listitem")).toHaveCount(3);
});

test("the handbook: the chapter for a page, the search, links between chapters", async ({ page, context }) => {
  await signIn(page);
  await page.goto("/tools");
  const [help] = await Promise.all([context.waitForEvent("page"), page.getByLabel("Help for this page").click()]);
  await expect(help).toHaveURL(/\/handbook\/tools#trying-a-tool-by-hand$/);
  await expect(help.getByRole("heading", { name: "Trying a tool by hand" })).toBeInViewport();
  await help.close();

  // The pages for training data have their chapter too.
  await page.goto("/sft/review");
  const [training] = await Promise.all([context.waitForEvent("page"), page.getByLabel("Help for this page").click()]);
  await expect(training).toHaveURL(/\/handbook\/training-data#the-review-queue$/);
  await expect(training.getByRole("heading", { name: "The review queue" })).toBeInViewport();
  await training.goto("/handbook/training-data");
  await expect(training.getByRole("heading", { name: "Training data (SFT)", level: 1 })).toBeVisible();
  await snap(training, "handbook-training-data");
  await training.close();

  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Handbook" }).click();
  await expect(page.getByRole("heading", { name: "Handbook", level: 1 })).toBeVisible();
  await page.getByLabel("Search the handbook").fill("collateral damage");
  const results = page.getByTestId("handbook-results");
  await expect(results.getByRole("listitem").first()).toContainText(/collateral/i);
  await snap(page, "handbook-search");
  await results.getByRole("link").first().click();
  await expect(page).toHaveURL(/\/handbook\/[a-z-]+#/);

  await page.goto("/handbook/glossary");
  await page.getByRole("article").getByRole("link", { name: "Chat" }).first().click();
  await expect(page).toHaveURL(/\/handbook\/chat/);
  await expect(page.getByRole("heading", { name: "Chat", level: 1 })).toBeVisible();
});

test("a gym's default system message can be changed and restored", async ({ page }) => {
  await signIn(page);
  await page.goto("/gyms/helpdesk");
  const card = page.getByTestId("gym-system-message");
  await card.getByRole("button", { name: "Edit" }).click();
  await card.locator(".monaco-editor").first().click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText("You work at the E2E desk.");
  await card.getByRole("button", { name: "Save as default" }).click();
  await expect(card.getByText("You work at the E2E desk.")).toBeVisible();
  await expect(card.getByText(/changed here/)).toBeVisible();
  await page.goto("/tasks/new?gym=helpdesk");
  await expect(page.locator("#section-D").locator(".monaco-editor")).toContainText("You work at the E2E desk.");
  await page.goto("/gyms/helpdesk");
  await card.getByRole("button", { name: "Restore the original" }).click();
  await expect(card.getByText(/changed here/)).toHaveCount(0);
});
