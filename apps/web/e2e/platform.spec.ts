import { expect, test } from "@playwright/test";

import { EASY_TASK, SCRIPTED_MODEL, SEED_FILE, runTask, setEditorText, signIn, snap } from "./helpers";

test.describe("authentication and roles", () => {
  test("anonymous visitors are sent to the sign-in page and wrong passwords are refused", async ({ page }) => {
    await page.goto("/tasks");
    await expect(page).toHaveURL(/\/login\?next=%2Ftasks/);
    await page.getByLabel("Email").fill("researcher@example.test");
    await page.getByLabel("Password").fill("not-the-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.locator("p[role=alert]")).toContainText(/email or password/i);
    await snap(page, "login");
  });

  test("a viewer can read but is offered no way to change anything", async ({ page }) => {
    await signIn(page, "viewer");
    await page.goto("/tasks");
    await expect(page.getByRole("link", { name: EASY_TASK })).toBeVisible();
    await expect(page.getByRole("link", { name: "New task" })).toHaveCount(0);
    await page.getByRole("link", { name: EASY_TASK }).click();
    await expect(page.getByRole("button", { name: "Run", exact: true })).toHaveCount(0);
    await page.goto("/settings");
    await expect(page.getByRole("tab", { name: "Users & roles" })).toHaveCount(0);
    await expect(page.getByRole("tab", { name: "Audit log" })).toHaveCount(0);
  });

  test("an administrator sees users, the audit log and system status", async ({ page }) => {
    await signIn(page, "admin");
    await page.goto("/settings");
    await page.getByRole("tab", { name: "Users & roles" }).click();
    await expect(page.getByText("viewer@example.test")).toBeVisible();
    await page.getByRole("tab", { name: "Audit log" }).click();
    await expect(page.getByText("auth.login").first()).toBeVisible();
    await page.getByRole("tab", { name: "Platform & retention" }).click();
    await expect(page.getByText("Retention days")).toBeVisible();
    await snap(page, "settings-platform");
  });
});

test.describe("gyms, tools and databases", () => {
  test("the gym documentation page shows tools, roles, schema and oracle tasks", async ({ page }) => {
    await signIn(page);
    await page.goto("/gyms");
    await page.getByRole("link", { name: "Customer Support / Helpdesk" }).click();
    await expect(page.getByText("Supported operations")).toBeVisible();
    await expect(page.getByText("Roles and permissions")).toBeVisible();
    await snap(page, "gym-overview");
    await page.getByRole("tab", { name: /Tools/ }).click();
    await expect(page.getByText("update_ticket_status").first()).toBeVisible();
    await page.getByRole("tab", { name: "Database" }).click();
    await expect(page.getByRole("button", { name: /tickets/ }).first()).toBeVisible();
    await page.getByRole("tab", { name: "Schema & relationships" }).click();
    await expect(page.getByText(/→ customers\.id/).first()).toBeVisible();
    await snap(page, "gym-schema");
    await page.getByRole("tab", { name: /Oracle tasks/ }).click();
    await expect(page.getByRole("link", { name: EASY_TASK })).toBeVisible();
  });

  test("the SQL console runs read-only queries and refuses writes", async ({ page }) => {
    await signIn(page);
    await page.goto("/gyms/helpdesk?tab=database");
    await page.getByRole("tab", { name: "SQL console" }).click();
    await setEditorText(page, "SELECT status, COUNT(*) AS n FROM tickets GROUP BY status ORDER BY status");
    await page.getByRole("button", { name: "Run query" }).click();
    await expect(page.getByRole("columnheader", { name: "status" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "solved" })).toBeVisible();
    await setEditorText(page, "DELETE FROM tickets");
    await page.getByRole("button", { name: "Run query" }).click();
    await expect(page.locator("p[role=alert]")).toBeVisible();
    await snap(page, "sql-console-refused");
  });

  test("Tool Explorer: create an instance, call tools, see the result and the state diff", async ({ page }) => {
    await signIn(page);
    await page.goto("/tools?gym=helpdesk");
    await page.getByRole("button", { name: "New instance" }).first().click();
    await page.getByRole("dialog").getByLabel("Label").fill("e2e explorer");
    await page.getByRole("dialog").getByRole("button", { name: "Create" }).click();
    await expect(page.getByText(/acting as/)).toBeVisible();

    await page.getByRole("button", { name: "set_ticket_priority" }).click();
    await page.getByLabel("ticket_id").fill("T-1107");
    await page.getByLabel("priority").selectOption("urgent");
    await page.getByRole("button", { name: "Execute" }).click();
    await expect(page.getByText(/2 row change\(s\)/)).toBeVisible();
    await snap(page, "tool-explorer");

    // An invalid call is a tool error with a standard code, not a crash.
    await page.getByLabel("priority").selectOption("");
    await page.getByRole("button", { name: "Execute" }).click();
    await expect(page.getByText("VALIDATION_ERROR").first()).toBeVisible();

    await page.getByRole("tab", { name: /Changes since reset/ }).click();
    await expect(page.getByText("ticket_events").first()).toBeVisible();
    await page.getByRole("tab", { name: /Recorded calls/ }).click();
    await expect(page.getByText("Oracle solution from this session")).toBeVisible();

    await page.getByRole("button", { name: "Reset" }).click();
    await page.getByRole("tab", { name: /Changes since reset/ }).click();
    await expect(page.getByText("No differences")).toBeVisible();
  });

  test("seed databases: a file that fits is added, reset, used for tool tests and deleted; one that does not fit is refused", async ({ page }) => {
    test.setTimeout(240_000);
    await signIn(page, "admin");
    await page.goto("/gyms/helpdesk?tab=database");
    await expect(page.getByText("Seed databases").first()).toBeVisible();
    await page.getByRole("button", { name: "Add seed database" }).click();
    const dialog = page.getByRole("dialog", { name: "Add a seed database" });

    // Data for a table the gym does not have is refused, with the reason, before anything is stored.
    await dialog.getByLabel("Seed file").setInputFiles({ name: "wrong.sql", mimeType: "text/plain", buffer: Buffer.from("INSERT INTO no_such_table (id) VALUES (1);\n") });
    await dialog.getByRole("button", { name: "Check file" }).click();
    await expect(dialog.getByText("This file does not fit the gym's database.")).toBeVisible({ timeout: 60_000 });

    // The gym's own data without the knowledge base fits.
    await dialog.getByLabel("Seed file").setInputFiles(SEED_FILE);
    await dialog.getByPlaceholder("Europe office").fill("E2E office");
    await dialog.getByRole("button", { name: "Check file" }).click();
    await expect(dialog.getByText(/This file fits the gym's database/)).toBeVisible({ timeout: 60_000 });
    await dialog.getByRole("button", { name: "Add database" }).click();
    await expect(page.getByText(/Seed database “E2E office” added/)).toBeVisible({ timeout: 60_000 });
    const row = page.getByRole("row", { name: /E2E office/ });
    await expect(row).toBeVisible();
    await snap(page, "gym-seed-databases");

    // Reset: the database is rebuilt from the uploaded file.
    await row.getByRole("button", { name: "Reset" }).click();
    await page.getByRole("dialog", { name: /Reset “E2E office” to its seed/ }).getByRole("button", { name: "Reset" }).click();
    await expect(page.getByText("Database rebuilt from its seed")).toBeVisible({ timeout: 60_000 });

    // The tools are tested against the new database: a ticket tool passes on it, a knowledge-base tool cannot.
    await page.getByRole("tab", { name: "Tool tests" }).click();
    await page.getByLabel("Database to test").selectOption({ label: "E2E office" });
    await page.getByLabel("Tools to test").selectOption("set_ticket_priority");
    await page.getByRole("button", { name: "Run tests" }).click();
    await expect(page.getByText(/All tool tests passed/)).toBeVisible({ timeout: 120_000 });
    await snap(page, "gym-tool-tests");
    await page.getByLabel("Tools to test").selectOption("get_kb_article");
    await page.getByRole("button", { name: "Run tests" }).click();
    await expect(page.getByText(/tool test case\(s\) failed/)).toBeVisible({ timeout: 120_000 });

    await page.getByRole("tab", { name: /Databases/ }).click();
    await row.getByRole("button", { name: "Delete E2E office" }).click();
    await page.getByRole("dialog", { name: /Delete the seed database “E2E office”/ }).getByRole("button", { name: "Delete database" }).click();
    await expect(page.getByText("Seed database deleted")).toBeVisible({ timeout: 60_000 });
    await expect(row).toHaveCount(0);
  });
});

test.describe("runs", () => {
  test("run a task, follow the trajectory, inspect state, evaluation and frozen configuration", async ({ page }) => {
    await signIn(page);
    const runId = await runTask(page);
    await expect(page.getByText("scripted · test").first()).toBeVisible();
    await expect(page.locator('[data-event-type="tool_call"]').first()).toContainText("set_ticket_priority");
    await expect(page.locator('[data-event-type="tool_result"]').first()).toContainText("ok");
    await snap(page, "run-timeline");

    await page.getByRole("tab", { name: "Environment state" }).click();
    await expect(page.getByText(/changed/).first()).toBeVisible();
    await page.getByRole("button", { name: /^tickets/ }).click();
    await page.getByText("Only rows changed in this episode").click();
    await expect(page.getByRole("cell", { name: "T-1107" })).toBeVisible();
    await snap(page, "run-state");

    await page.getByRole("tab", { name: /State diff/ }).click();
    await expect(page.getByText("priority").first()).toBeVisible();

    await page.getByRole("tab", { name: "Evaluation" }).click();
    await expect(page.getByText("no_collateral_damage")).toBeVisible();
    await expect(page.getByText("Success", { exact: true })).toBeVisible();
    await snap(page, "run-evaluation");

    await page.getByRole("tab", { name: "Configuration" }).click();
    await expect(page.getByText("Exactly as sent to the model.")).toBeVisible();

    // Reloading the page of a finished run replays the same trajectory from the server.
    const events = await page.getByRole("tab", { name: /Trajectory/ }).innerText();
    await page.reload();
    await expect(page.getByRole("tab", { name: /Trajectory/ })).toHaveText(events);
    expect(runId).toMatch(/^[0-9A-Z]{26}$/);
  });

  test("history filters and side-by-side comparison", async ({ page }) => {
    await signIn(page);
    await runTask(page);
    await runTask(page, "Close out a duplicate ticket");
    await page.goto("/runs");
    await expect(page.getByRole("link", { name: EASY_TASK }).first()).toBeVisible();
    await page.getByLabel("Difficulty").selectOption("medium");
    await expect(page.getByRole("link", { name: EASY_TASK })).toHaveCount(0);
    await page.getByLabel("Difficulty").selectOption("");
    const boxes = page.getByRole("row").getByRole("checkbox");
    await boxes.nth(0).check();
    await boxes.nth(1).check();
    await page.getByRole("button", { name: /Compare \(2\)/ }).click();
    await expect(page.getByRole("heading", { name: "Compare 2 runs" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Trajectory by step" })).toBeVisible();
    await page.getByRole("tab", { name: /Configuration diff/ }).click();
    await expect(page.getByText("task.name").first()).toBeVisible();
    await snap(page, "run-compare");
  });
});

test.describe("tasks", () => {
  test("duplicate a task, edit it in the form, preview the instructions and validate it", async ({ page }) => {
    await signIn(page);
    await page.goto("/tasks");
    await page.getByRole("link", { name: EASY_TASK, exact: true }).click();
    await page.getByRole("button", { name: "Duplicate" }).click();
    await page.waitForURL(/\/tasks\/[0-9A-Z]{26}\/edit$/);
    await expect(page.getByText("Task info")).toBeVisible();
    // By role: the form's "A named seed database" option has "name" in its label too.
    await page.getByRole("textbox", { name: "Name" }).fill("E2E: raise priority (copy)");
    await snap(page, "task-form");

    await page.getByRole("button", { name: "Preview assembled instructions" }).click();
    const preview = page.getByRole("dialog", { name: "Assembled instructions" });
    await expect(preview.getByText(/Tools \(20\)/)).toBeVisible();
    await preview.getByRole("button", { name: "Close" }).click();

    await page.getByRole("button", { name: "Test verifiers against current state" }).click();
    const dryRun = page.getByRole("dialog", { name: "Verifier dry run" });
    await expect(dryRun.getByText("Failure")).toBeVisible(); // nothing has been done to the initial state
    await dryRun.getByRole("button", { name: "Close" }).click();

    await page.getByRole("button", { name: "Save and validate" }).click();
    await page.waitForURL(/\/tasks\/[0-9A-Z]{26}$/);
    await expect(page.getByRole("heading", { name: /E2E: raise priority \(copy\)/ })).toBeVisible();
    await expect(page.getByText("Validated").first()).toBeVisible({ timeout: 60_000 });
    await page.getByRole("tab", { name: "Validation report" }).click();
    await expect(page.getByText(/oracle solution/i).first()).toBeVisible();
    await snap(page, "task-validation");
  });
});

test.describe("rollouts and analytics", () => {
  test("run a batch with repeats and read its metrics; scripted runs stay out of the dashboard by default", async ({ page }) => {
    await signIn(page);
    await page.goto("/batches");
    await page.getByRole("button", { name: "New rollout" }).first().click();
    const dialog = page.getByRole("dialog", { name: "New rollout" });
    await dialog.getByLabel("Name").fill("e2e batch");
    await dialog.getByRole("button", { name: "Selected tasks" }).click();
    await dialog.getByLabel("Filter tasks").fill("priority");
    await dialog.getByText(EASY_TASK).click();
    await dialog.getByText(SCRIPTED_MODEL).click();
    await dialog.getByLabel("Repeats per task and model").fill("3");
    await dialog.getByRole("button", { name: /Start 3 runs/ }).click();
    await page.waitForURL(/\/batches\/[0-9A-Z]{26}$/);
    await expect(page.getByText("3 of 3 runs finished")).toBeVisible({ timeout: 90_000 });
    await expect(page.getByText("100.0%").first()).toBeVisible();
    await expect(page.getByText("Consistency across repeats")).toBeVisible();
    await snap(page, "batch-results");

    await page.goto("/");
    await expect(page.getByText(/scripted test runs? (is|are) not counted here/)).toBeVisible();
    await page.getByRole("switch", { name: "Include scripted test runs" }).click();
    await expect(page.getByText("Completion rate over time")).toBeVisible();
    await snap(page, "dashboard");

    await page.goto("/analytics");
    await page.getByRole("switch", { name: "Include scripted test runs" }).click();
    await expect(page.getByText("Model comparison")).toBeVisible();
    await page.getByRole("tab", { name: "Tool usage" }).click();
    await expect(page.getByText("set_ticket_priority").first()).toBeVisible();
    await page.getByRole("tab", { name: "Consistency" }).click();
    await expect(page.getByText("pass@k and pass^k")).toBeVisible();
    await snap(page, "analytics-consistency");
    await page.getByRole("tab", { name: "Failure breakdown" }).click();
    await expect(page.getByText("no_collateral_damage").first()).toBeVisible();
  });
});

test("models: the scripted provider is labelled, an unreachable endpoint is reported, a local model without a context window is marked", async ({ page }) => {
  await signIn(page);
  await page.goto("/models");
  await expect(page.getByText("scripted · test").first()).toBeVisible();
  await page.getByRole("button", { name: "Register model" }).click();
  const dialog = page.getByRole("dialog", { name: "Register a model" });
  await dialog.getByLabel("Display name").fill("Unreachable local model");
  await dialog.getByLabel("API endpoint").fill("http://127.0.0.1:9");
  await dialog.getByLabel("Model identifier").fill("no-such-model");
  await dialog.getByLabel("Timeout (seconds)").fill("3");
  await dialog.getByRole("button", { name: "Test connection" }).click();
  await expect(dialog.getByText("Connection failed")).toBeVisible({ timeout: 30_000 });
  await snap(page, "model-test-failed");

  // A local model saved without a context window is marked in the list until it gets one.
  await dialog.getByRole("button", { name: "Register model" }).click();
  const row = page.getByRole("row", { name: /Unreachable local model/ });
  await expect(row.getByText("no context window")).toBeVisible();
  await page.getByRole("button", { name: "Edit Unreachable local model" }).click();
  const edit = page.getByRole("dialog");
  await edit.getByLabel("Context window").fill("8192");
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(edit).toHaveCount(0);
  await expect(row).toBeVisible();
  await expect(row.getByText("no context window")).toHaveCount(0);
});
