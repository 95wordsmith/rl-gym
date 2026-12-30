import { expect, test } from "@playwright/test";

import { EASY_TASK, MEDIUM_TASK, signIn, snap } from "./helpers";

test("a project for a client gets an evals batch and an SFT batch, and tasks go in and out", async ({ page, browser }) => {
  test.setTimeout(120_000);
  await signIn(page);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Projects", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Projects", exact: true })).toBeVisible();

  // The project.
  await page.getByRole("button", { name: "New project" }).first().click();
  await page.getByLabel("Project name").fill("Support agents");
  await page.getByLabel("Client", { exact: true }).fill("Meridian Labs");
  await page.getByLabel("Description").fill("Two deliveries.");
  await page.getByRole("button", { name: "Create project" }).click();
  const project = page.getByTestId("client-project");
  await expect(project.getByRole("heading", { name: "Support agents" })).toBeVisible();
  await expect(project).toContainText("For Meridian Labs");
  await expect(project).toContainText("No batches yet");

  // An evals batch holds tasks of the platform.
  await project.getByRole("button", { name: "New batch" }).first().click();
  await page.getByLabel("Batch name").fill("Evals 1");
  await page.getByLabel("Kind of batch").selectOption("evals");
  await page.getByRole("button", { name: "Create batch" }).click();
  const batch = page.getByTestId("client-batch");
  await expect(batch.getByRole("heading", { name: /Evals 1/ })).toContainText("Evals batch");
  await batch.getByRole("button", { name: "Add tasks" }).first().click();
  const picker = page.getByTestId("batch-add");
  await picker.getByLabel("Search tasks").fill("ticket");
  await picker.getByRole("checkbox", { name: `Select ${EASY_TASK}` }).check();
  await picker.getByRole("checkbox", { name: `Select ${MEDIUM_TASK}` }).check();
  await page.getByRole("button", { name: "Add 2 selected" }).click();
  await expect(batch.getByRole("link", { name: EASY_TASK })).toBeVisible();
  await expect(batch.getByRole("link", { name: MEDIUM_TASK })).toBeVisible();
  await snap(page, "project-batch");
  // What is in the batch cannot be added twice.
  await batch.getByRole("button", { name: "Add tasks" }).first().click();
  await picker.getByLabel("Search tasks").fill(EASY_TASK);
  await expect(picker.getByTestId("batch-candidate").filter({ hasText: EASY_TASK })).toContainText("in the batch");
  await page.getByRole("button", { name: "Cancel" }).click();
  // Taking a task out leaves the task.
  await batch.getByRole("button", { name: `Take ${MEDIUM_TASK} out of the batch` }).click();
  await expect(batch.getByRole("link", { name: MEDIUM_TASK })).toHaveCount(0);
  await batch.getByRole("link", { name: EASY_TASK }).click();
  await expect(page).toHaveURL(/\/tasks\/[^/]+$/);
  await page.goBack();

  // An SFT batch in the same project holds trajectories, not tasks.
  await page.getByRole("navigation", { name: "Breadcrumb" }).getByRole("link", { name: "Support agents" }).click();
  await project.getByRole("button", { name: "New batch" }).first().click();
  await page.getByLabel("Batch name").fill("SFT 1");
  await page.getByLabel("Kind of batch").selectOption("sft");
  await page.getByRole("button", { name: "Create batch" }).click();
  await expect(batch.getByRole("heading", { name: /SFT 1/ })).toContainText("SFT batch");
  await batch.getByRole("button", { name: "Add trajectories" }).first().click();
  await expect(page.getByRole("dialog")).toContainText("Add SFT trajectories to the batch");
  await expect(picker.getByLabel("Search trajectories")).toBeVisible();
  await expect(picker.getByLabel("Gym")).toHaveCount(0);
  await page.getByRole("button", { name: "Cancel" }).click();

  // The project counts both batches; the list shows the client.
  await page.getByRole("navigation", { name: "Breadcrumb" }).getByRole("link", { name: "Support agents" }).click();
  await expect(project.getByRole("row", { name: /Evals 1/ })).toContainText("Evals batch");
  await expect(project.getByRole("row", { name: /SFT 1/ })).toContainText("SFT batch");
  await expect(project).toContainText("2 (1 evals · 1 SFT)");
  await snap(page, "project");
  await page.getByRole("navigation", { name: "Breadcrumb" }).getByRole("link", { name: "Projects" }).click();
  await expect(page.getByRole("row", { name: /Support agents/ })).toContainText("Meridian Labs");

  // A viewer reads it and is offered no way to change it.
  const context = await browser.newContext();
  const viewer = await context.newPage();
  await signIn(viewer, "viewer");
  await viewer.goto("/projects");
  await expect(viewer.getByRole("button", { name: "New project" })).toHaveCount(0);
  await viewer.getByRole("link", { name: "Support agents" }).click();
  await expect(viewer.getByTestId("client-project")).toContainText("Evals 1");
  await expect(viewer.getByRole("button", { name: /New batch|Edit|Delete/ })).toHaveCount(0);
  await context.close();

  // Deleting the project leaves the tasks.
  await page.getByRole("link", { name: "Support agents" }).click();
  await project.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete project" }).click();
  await expect(page).toHaveURL(/\/projects$/);
  await expect(page.getByRole("link", { name: "Support agents" })).toHaveCount(0);
  await page.goto("/tasks");
  await expect(page.getByRole("link", { name: EASY_TASK }).first()).toBeVisible();
});
