import { expect, test } from "@playwright/test";

import { signIn, snap } from "./helpers";

/**
 * The context: who the agent acts as, and what that lets the tools reach.
 *
 * The second half needs the ITSM gym, whose tools only show the records of one organisation:
 *   E2E_EXTRA_GYMS=itsm E2E_API_PORT=8012 E2E_WEB_PORT=3112 npm run e2e -- context.spec.ts
 */
const WITH_ITSM = (process.env.E2E_EXTRA_GYMS ?? "").split(",").includes("itsm");

test("context: the gym page explains it, and a tool session acts as the chosen user", async ({ page }) => {
  await signIn(page);
  await page.goto("/gyms/helpdesk");
  await page.getByRole("tab", { name: "Context" }).click();
  const tab = page.getByTestId("gym-context");
  await expect(tab.getByTestId("context-effects")).toContainText("depends on the acting user's role");
  await expect(tab.getByTestId("context-effects")).toContainText("written as code");
  await expect(tab.getByRole("cell", { name: "tier1_agent" })).toBeVisible();
  await expect(tab.getByText("The gym's own default user.")).toBeVisible();
  // A researcher reads the default; changing it is for administrators.
  await expect(tab.getByText("Changing the default needs the administrator role.")).toBeVisible();
  await snap(page, "context-gym-helpdesk");

  await page.goto("/tools?gym=helpdesk");
  await page.getByRole("button", { name: "New instance" }).first().click();
  const picker = page.getByTestId("context-picker");
  await expect(picker.getByText("default of this database")).toBeVisible();
  const before = (await picker.getByTestId("context-summary").innerText()).trim();
  await picker.getByRole("button", { name: "Change…" }).click();
  const dialog = page.getByRole("dialog", { name: "Who the agent acts as" });
  await dialog.getByLabel("Search users").fill("a");
  const row = dialog.getByTestId("context-users").locator("tbody tr").nth(1);
  const name = (await row.locator("td").first().locator("div").first().innerText()).trim();
  await row.click();
  await dialog.getByLabel("Role").selectOption("light_agent");
  await expect(dialog.getByTestId("context-summary")).toContainText(name);
  await expect(dialog.getByTestId("context-summary")).toContainText("(light_agent)");
  await snap(page, "context-dialog-helpdesk");
  await dialog.getByRole("button", { name: "Use this context" }).click();
  await expect(picker.getByText("chosen here")).toBeVisible();
  await expect(picker.getByTestId("context-summary")).toContainText(name);
  expect((await picker.getByTestId("context-summary").innerText()).trim()).not.toBe(before);
  await page.getByRole("button", { name: "Create", exact: true }).click();
  await expect(page.getByText(`acting as ${name} (light_agent)`)).toBeVisible();
});

test("context: ITSM shows one organisation, and the context chooses which", async ({ page }) => {
  test.skip(!WITH_ITSM, "needs E2E_EXTRA_GYMS=itsm");
  await signIn(page, "admin");
  await page.goto("/gyms/itsm");
  await page.getByRole("tab", { name: "Context" }).click();
  const tab = page.getByTestId("gym-context");
  await expect(tab.getByTestId("context-effects")).toContainText("only read and change records of the acting organisation");
  await expect(tab.getByRole("cell", { name: "Evergreen Innovation Group, LLC" })).toBeVisible();
  await expect(tab.getByRole("cell", { name: "Summit Peak Financial Services Co." })).toBeVisible();
  await expect(tab.getByText("default context", { exact: true })).toHaveCount(1);
  await expect(tab.getByTestId("context-reach").first()).toContainText("1,064 of 5,629");
  await snap(page, "context-gym-itsm");

  // A tool session in another organisation: the same user, another context value.
  await page.goto("/tools?gym=itsm");
  await page.getByRole("button", { name: "New instance" }).first().click();
  const picker = page.getByTestId("context-picker");
  await picker.getByRole("button", { name: "Change…" }).click();
  const dialog = page.getByRole("dialog", { name: "Who the agent acts as" });
  await dialog.getByLabel("Organisation the tools see").selectOption({ label: "Summit Peak Financial Services Co. — 1,089 records" });
  await expect(dialog.getByText("not the user's own")).toBeVisible();
  await expect(dialog.getByTestId("context-reach")).toContainText("1,195 of 5,629");
  await snap(page, "context-dialog-itsm");
  await dialog.getByRole("button", { name: "Use this context" }).click();
  await page.getByRole("button", { name: "Create", exact: true }).click();
  await expect(page.getByTestId("context-values")).toContainText("organisation 62ea6d5ec12c4e30b8282c7bffe1d2b9");
  await snap(page, "context-session-itsm");

  // The other seed database has no default user of its own: an administrator chooses one.
  await page.goto("/gyms/itsm");
  await page.getByRole("tab", { name: "Context" }).click();
  await tab.getByLabel("Database").selectOption({ label: "blaise-sn-itsm-seed-2026-05-11" });
  await expect(tab.getByText(/picked a user by rule/)).toBeVisible();
  await tab.getByTestId("context-picker").getByRole("button", { name: "Change…" }).click();
  const second = page.getByRole("dialog", { name: "Who the agent acts as" });
  const user = second.getByTestId("context-users").locator("tbody tr").first();
  const chosen = (await user.locator("td").first().locator("div").first().innerText()).trim();
  await user.click();
  await second.getByRole("button", { name: "Use this context" }).click();
  await tab.getByRole("button", { name: "Save as default" }).click();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(tab.getByText("Chosen on this page for this database.")).toBeVisible();
  await expect(tab.getByTestId("context-summary").first()).toContainText(chosen);
  await tab.getByRole("button", { name: "Clear the saved default" }).click();
  await page.getByRole("button", { name: "Clear", exact: true }).click();
  await expect(tab.getByText(/picked a user by rule/)).toBeVisible();
});
