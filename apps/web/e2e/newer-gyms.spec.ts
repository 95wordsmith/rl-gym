import { expect, test } from "@playwright/test";

import { signIn, snap } from "./helpers";

/**
 * The seven gyms imported from `gyms-latest/` show up and open in the UI. Opt-in, because registering them
 * and validating their 56 tasks takes the test platform a few minutes:
 *   E2E_EXTRA_GYMS=calendly,hibob,teams,amazon,walmart,confluence,slack E2E_API_PORT=8012 E2E_WEB_PORT=3112 npm run e2e -- newer-gyms.spec.ts
 * The tool picker test needs only `slack` in that list.
 */
const EXTRA = (process.env.E2E_EXTRA_GYMS ?? "").split(",");
const GYMS: [id: string, name: string, tool: string, role: string][] = [
  ["calendly", "Calendly Scheduling", "get_user", "owner"],
  ["hibob", "HiBob", "get_policy_type_names", "full_admin"],
  ["teams", "Microsoft Teams", "list_users", "global_administrator"],
  ["amazon", "Amazon Seller Account", "get_listing_item", "seller"],
  ["walmart", "Walmart Marketplace Seller Account", "get_recommendations", "seller"],
  ["confluence", "Confluence", "get_tasks", "site_admin"],
  ["slack", "Slack", "get_users_list", "primary_owner"],
];

test("newer gyms: listed, with their tools and the roles of their context", async ({ page }) => {
  test.skip(!GYMS.every(([id]) => EXTRA.includes(id)), "needs E2E_EXTRA_GYMS with the seven newer gyms");
  test.setTimeout(240_000);
  await signIn(page);
  await page.goto("/gyms");
  for (const [, name] of GYMS) await expect(page.getByText(name, { exact: true }).first()).toBeVisible();
  await snap(page, "newer-gyms-list");

  for (const [id, name, tool, role] of GYMS) {
    await page.goto(`/gyms/${id}`);
    await expect(page.getByRole("heading", { name }).first()).toBeVisible();
    await page.getByRole("tab", { name: /^Tools\b/ }).click();
    await expect(page.getByText(tool, { exact: true }).first()).toBeVisible();
    await page.getByRole("tab", { name: "Context" }).click();
    await expect(page.getByTestId("gym-context").getByRole("cell", { name: role, exact: true }).first()).toBeVisible();
  }
  await snap(page, "newer-gyms-slack-context");
});

test("newer gyms: the tool picker says when a gym offers more tools than OpenAI accepts, and finds tools by name", async ({ page }) => {
  test.skip(!EXTRA.includes("slack"), "needs E2E_EXTRA_GYMS with slack");
  await signIn(page);
  await page.goto("/tasks/new?gym=slack");
  const policy = page.getByTestId("tool-policy");
  await policy.scrollIntoViewIfNeeded();
  await expect(policy.getByTestId("tool-limit-hint")).toContainText("257 tools are offered");
  await expect(policy.getByTestId("tool-limit-hint")).toContainText("at most 128");

  await policy.getByText("All tools of the gym").click();
  await expect(policy.getByText("257 of 257 chosen")).toBeVisible();
  await policy.getByRole("button", { name: "Clear" }).click();
  await policy.getByLabel("Search tools").fill("no-such-tool");
  await expect(policy.getByText("No tool has these words in its name.").first()).toBeVisible();
  await policy.getByLabel("Search tools").fill("pins");
  await policy.getByRole("button", { name: /^Add the \d+ shown$/ }).click();
  await expect(policy.getByText(/^[1-9]\d? of 257 chosen/)).toBeVisible();
  await expect(policy.getByTestId("tool-limit-hint")).toHaveCount(0);
  await snap(page, "newer-gyms-tool-picker");
});
