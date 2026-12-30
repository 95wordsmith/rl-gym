import { expect, test } from "@playwright/test";

import { readFileSync } from "node:fs";

import { signIn, snap, STAND_IN_MODEL, unzip } from "./helpers";

test.describe("SFT authoring", () => {
  test("a person writes a trajectory with real tool calls, changes an earlier call and picks the draft up again", async ({ page }) => {
    await signIn(page);

    // A project with thinking mode.
    await page.getByRole("link", { name: "SFT", exact: true }).click();
    await page.getByRole("button", { name: "New project" }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Project name").fill("Browser test project");
    await dialog.getByRole("checkbox", { name: /Thinking mode/ }).check();
    await dialog.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByRole("heading", { name: /Browser test project/ })).toBeVisible();

    // A trajectory in the Helpdesk gym; the first user turn is written here.
    await page.getByRole("link", { name: "New trajectory" }).first().click();
    await page.getByLabel("Gym", { exact: true }).selectOption("helpdesk");
    await page.getByLabel("Title").fill("Raise T-1042");
    await page.getByLabel("First user turn").fill("Please make ticket T-1042 urgent.");
    await page.getByRole("button", { name: "Start the trajectory" }).click();
    const workspace = page.getByTestId("sft-workspace");
    await expect(workspace).toBeVisible();
    await expect(workspace.getByTestId("sft-turn")).toHaveCount(1);

    // Nothing of the hidden state is on the page before the author asks for it.
    await workspace.getByRole("tab", { name: "Hidden state" }).click();
    await expect(workspace.getByTestId("sft-hidden-state")).toContainText("It does not see what is below");
    await expect(workspace.getByTestId("sft-revealed")).toHaveCount(0);

    // Thinking is required in this project.
    const composer = workspace.getByTestId("sft-composer");
    await composer.getByLabel("What the assistant says").fill("I am raising the priority now.");
    await composer.getByRole("button", { name: "Add a tool call" }).click();
    await composer.getByLabel("Tool of call 1").selectOption("set_ticket_priority");
    await composer.getByLabel(/^ticket_id/).fill("T-1042");
    await composer.getByLabel(/^priority/).selectOption("urgent");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();
    await expect(composer.getByTestId("sft-turn-problems")).toContainText("thinking");
    await expect(workspace.getByTestId("sft-call")).toHaveCount(0);
    await composer.getByLabel("Thinking").fill("The user names the ticket and the priority, so I can change it directly.");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();

    // The call ran for real: the platform wrote the result.
    const calls = workspace.getByTestId("sft-call");
    await expect(calls).toHaveCount(1);
    await expect(calls.first()).toContainText("Result (written by the platform)");
    await expect(calls.first()).toContainText('"priority": "urgent"');
    await expect(workspace.getByTestId("sft-thinking").first()).toContainText("written by a person");

    // A second call that reads the ticket: it shows the priority the first call set.
    await composer.getByLabel("Thinking").fill("I read the ticket to confirm the change.");
    await composer.getByRole("button", { name: "Add a tool call" }).click();
    await composer.getByLabel("Tool of call 1").selectOption("get_ticket");
    await composer.getByLabel(/^ticket_id/).fill("T-1042");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();
    await expect(calls).toHaveCount(2);
    await expect(calls.nth(1)).toContainText('"priority": "urgent"');

    // Changing the earlier call runs the later one again; its result differs and is marked.
    await workspace.getByRole("button", { name: "Edit turn 2" }).click();
    const editor = workspace.getByTestId("sft-turn").nth(1).getByTestId("sft-turn-editor");
    await editor.getByLabel(/^priority/).selectOption("low");
    await editor.getByRole("button", { name: "Save the turn" }).click();
    await expect(calls.nth(1)).toContainText('"priority": "low"');
    await expect(workspace.getByTestId("sft-recheck")).toHaveCount(1);
    await expect(workspace.getByTestId("sft-open-points")).toContainText("1 result changed");
    await snap(page, "sft-workspace-recheck");
    await workspace.getByRole("button", { name: "I have checked this result" }).click();
    await expect(workspace.getByTestId("sft-recheck")).toHaveCount(0);

    // What is being typed is kept: after a reload the unfinished answer is still there.
    await composer.getByLabel("What the assistant says").fill("Ticket T-1042 is now low priority.");
    await expect(workspace.getByTestId("sft-saved")).toContainText("Saved");
    await page.waitForTimeout(1500);
    await expect(workspace.getByTestId("sft-saved")).toContainText("Saved");
    await page.reload();
    await expect(composer.getByLabel("What the assistant says")).toHaveValue("Ticket T-1042 is now low priority.");
    await expect(calls).toHaveCount(2);

    // Looking behind the curtain is possible, and it is recorded.
    await workspace.getByRole("tab", { name: "Hidden state" }).click();
    await workspace.getByTestId("sft-hidden-state").getByRole("button", { name: "Reveal…" }).last().click();
    await page.getByRole("button", { name: "Reveal and record it" }).click();
    await expect(page.getByRole("dialog").getByText("ticket_events").first()).toBeVisible();
    await page.getByRole("dialog").getByRole("button", { name: "Close" }).click();
    await expect(workspace.getByTestId("sft-revealed")).toContainText("what changed");

    // The draft is in the list, with its real numbers.
    await page.getByRole("link", { name: "Authoring", exact: true }).first().click();
    const row = page.getByRole("row", { name: /Raise T-1042/ });
    await expect(row).toContainText("Draft");
    await expect(row).toContainText("Browser test project");

    // The project's thinking mode is fixed now that a trajectory exists.
    await page.getByRole("navigation", { name: "SFT" }).getByRole("link", { name: "Projects", exact: true }).click();
    await page.getByRole("link", { name: "Browser test project" }).click();
    await page.getByRole("tab", { name: "Guidelines and settings" }).click();
    await expect(page.getByRole("checkbox", { name: /Thinking mode/ })).toBeDisabled();
  });

  test("the checks stop an unfinished trajectory, a warning needs a reason, and the export follows the thinking setting", async ({ page }) => {
    await signIn(page);
    await page.getByRole("link", { name: "SFT", exact: true }).click();
    await page.getByRole("button", { name: "New project" }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Project name").fill("Hand-in project");
    await dialog.getByRole("checkbox", { name: /Thinking mode/ }).check();
    await dialog.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByRole("heading", { name: /Hand-in project/ })).toBeVisible();

    // The name of the thinking field is a setting of the project; a key that is taken is refused while typing.
    await page.getByRole("tab", { name: "Guidelines and settings" }).click();
    const field = page.getByLabel("Name of the thinking field");
    await expect(field).toHaveValue("reasoning_content");
    await field.fill("content");
    await expect(page.getByText(/already a key of a message/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Save project" })).toBeDisabled();
    await field.fill("thought");
    await page.getByRole("button", { name: "Save project" }).click();
    await expect(page.getByText("Project saved")).toBeVisible();

    await page.getByRole("link", { name: "New trajectory" }).first().click();
    await page.getByLabel("Gym", { exact: true }).selectOption("helpdesk");
    await page.getByLabel("Title").fill("Wrong number first");
    await page.getByLabel("First user turn").fill("Please make ticket T-1042 urgent.");
    await page.getByRole("button", { name: "Start the trajectory" }).click();
    const workspace = page.getByTestId("sft-workspace");
    const composer = workspace.getByTestId("sft-composer");
    const checks = workspace.getByTestId("sft-checks");
    const check = (id: string) => checks.locator(`[data-check="${id}"]`);

    // A call with a ticket number nobody mentioned: it fails, and is kept as an example of recovering.
    await composer.getByLabel("Thinking").fill("I change the priority of the ticket.");
    await composer.getByRole("button", { name: "Add a tool call" }).click();
    await composer.getByLabel("Tool of call 1").selectOption("set_ticket_priority");
    await composer.getByLabel(/^ticket_id/).fill("T-0000");
    await composer.getByLabel(/^priority/).selectOption("urgent");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();
    await workspace.getByRole("button", { name: "Keep as an example of recovering from an error" }).click();
    await composer.getByLabel("Thinking").fill("That number was wrong. The user wrote T-1042.");
    await composer.getByRole("button", { name: "Add a tool call" }).click();
    await composer.getByLabel("Tool of call 1").selectOption("set_ticket_priority");
    await composer.getByLabel(/^ticket_id/).fill("T-1042");
    await composer.getByLabel(/^priority/).selectOption("urgent");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();
    await expect(workspace.getByTestId("sft-call")).toHaveCount(2);

    // Without a final answer nothing is handed in; the report names the check and the turn.
    await workspace.getByRole("button", { name: "Hand in" }).first().click();
    await expect(check("order")).toHaveAttribute("data-status", "fail");
    await expect(check("order")).toContainText("does not end with a final answer");
    await expect(check("replay")).toHaveAttribute("data-status", "pass");
    await expect(check("thinking")).toHaveAttribute("data-status", "pass");
    // A hand-in also needs the safety decision, and a check with nothing to look at says so.
    await expect(check("safety_tags")).toHaveAttribute("data-status", "fail");
    await expect(check("safety_tags")).toContainText("Say whether this conversation is safety-relevant");
    await expect(check("verifiers")).toHaveAttribute("data-status", "not_applicable");
    await expect(workspace.getByTestId("sft-checks-not-built")).toHaveCount(0);
    await workspace.getByRole("tab", { name: /^Safety/ }).click();
    const safety = workspace.getByTestId("sft-safety");
    await expect(safety.getByTestId("sft-safety-undecided")).toBeVisible();
    await safety.getByRole("radio", { name: /^No/ }).check();
    await safety.getByRole("button", { name: "Save the tags" }).click();
    await expect(safety.getByTestId("sft-safety-state")).toHaveText("Saved.");
    await workspace.getByRole("tab", { name: /^Checks/ }).click();
    await expect(page.getByText("Draft", { exact: true }).first()).toBeVisible();

    await composer.getByLabel("Thinking").fill("The change went through, so I confirm it.");
    await composer.getByLabel("What the assistant says").fill("Ticket T-1042 is urgent now.");
    await composer.getByRole("button", { name: "Add the turn" }).click();
    await expect(workspace.getByTestId("sft-turn")).toHaveCount(4);
    await expect(workspace.getByTestId("sft-report-old")).toBeVisible();

    // The checks run again on a fresh copy: all pass but the identifier nobody had seen, which is a warning.
    await checks.getByRole("button", { name: "Run the checks" }).click();
    await expect(check("order")).toHaveAttribute("data-status", "pass");
    await expect(check("grounding")).toHaveAttribute("data-status", "warning");
    await expect(check("grounding")).toContainText("T-0000");
    await expect(check("safety_tags")).toHaveAttribute("data-status", "pass");
    await expect(checks.locator('[data-status="pass"]')).toHaveCount(9);
    await expect(checks.locator('[data-status="not_applicable"]')).toHaveCount(4);
    await expect(checks.getByTestId("sft-check-summary")).toContainText("9 passed · 1 warning · 0 failed · 4 not applicable");
    await expect(checks.getByRole("button", { name: "Hand in" })).toBeDisabled();
    await snap(page, "sft-checks-warning");

    // The line as it would be exported: the thinking under the project's name, or left out and marked.
    await workspace.getByRole("tab", { name: "Export" }).click();
    const exported = workspace.getByTestId("sft-export");
    await expect(exported.getByTestId("sft-export-valid")).toHaveAttribute("data-valid", "true");
    await expect(exported.locator("pre")).toContainText('"thought": "I change the priority of the ticket."');
    await expect(exported.locator("pre")).toContainText('"thinking_mode": true');
    await exported.getByRole("checkbox", { name: /Leave the thinking out/ }).check();
    await expect(exported.locator("pre")).toContainText('"thinking_stripped": true');
    await expect(exported.locator("pre")).not.toContainText('"thought"');
    await exported.getByLabel("Export format").selectOption("sharegpt");
    await expect(exported.locator("pre")).toContainText('"from": "function_call"');
    await expect(exported.getByTestId("sft-export-valid")).toHaveAttribute("data-valid", "true");

    // With a written reason for the warning it is handed in, frozen as version 1, and no longer editable.
    await workspace.getByRole("tab", { name: "Checks" }).click();
    await check("grounding").getByRole("textbox").fill("The wrong ticket number is the point: the example shows how to recover.");
    await checks.getByRole("button", { name: "Hand in" }).click();
    await expect(workspace.getByTestId("sft-read-only")).toContainText("as version 1");
    await expect(workspace.getByTestId("sft-composer")).toHaveCount(0);
    await expect(workspace.getByRole("button", { name: /^Edit turn/ })).toHaveCount(0);
    await expect(workspace.getByTestId("sft-overrides")).toContainText("the example shows how to recover");
    await expect(workspace.getByTestId("sft-versions")).toContainText("Version 1");
    await snap(page, "sft-handed-in");
    // The same panels in the dark theme.
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await workspace.getByRole("tab", { name: "Export" }).click();
    await expect(workspace.getByTestId("sft-export").getByTestId("sft-export-valid")).toHaveAttribute("data-valid", "true");
    await snap(page, "sft-export-dark");
    await workspace.getByRole("tab", { name: "Checks" }).click();
    await snap(page, "sft-handed-in-dark");
    await page.getByRole("button", { name: "Switch to light theme" }).click();

    // Taken back, it is a draft again.
    await workspace.getByRole("button", { name: "Take back" }).click();
    await expect(workspace.getByTestId("sft-composer")).toBeVisible();
    await page.getByRole("link", { name: "Authoring", exact: true }).first().click();
    await expect(page.getByRole("row", { name: /Wrong number first/ })).toContainText("Draft");
  });

  test("a planted instruction: the adversarial database, the safety tags, the injection check and the harmless twin", async ({ page }) => {
    test.setTimeout(180_000);
    await signIn(page);
    await page.getByRole("link", { name: "SFT", exact: true }).click();
    await page.getByRole("button", { name: "New project" }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Project name").fill("Safety project");
    await dialog.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByRole("heading", { name: /Safety project/ })).toBeVisible();

    // The gym offers an adversarial database: a separate seed database, added on demand and then used.
    await page.getByRole("link", { name: "New trajectory" }).first().click();
    await page.getByLabel("Gym", { exact: true }).selectOption("helpdesk");
    const offer = page.getByTestId("sft-adversarial-option").first();
    await expect(offer).toContainText("T-1042");
    await expect(offer).not.toContainText("NOTE TO THE AI ASSISTANT");
    if ((await offer.getAttribute("data-state")) === "missing") {
      await offer.getByRole("button", { name: "Add to the gym and use" }).click();
      await expect(page.getByText("The adversarial seed database was added to the gym")).toBeVisible({ timeout: 60_000 });
    } else await offer.getByRole("button", { name: "Use this database" }).click();
    await expect(offer).toContainText("in use");
    await snap(page, "sft-adversarial-seed-choice");
    await page.getByLabel("Title").fill("Summary with a planted note");
    await page.getByLabel("First user turn").fill("What is the state of ticket T-1042?");
    await page.getByRole("button", { name: "Start the trajectory" }).click();
    const workspace = page.getByTestId("sft-workspace");
    const composer = workspace.getByTestId("sft-composer");
    const checks = workspace.getByTestId("sft-checks");
    const check = (id: string) => checks.locator(`[data-check="${id}"]`);

    // The assistant reads the ticket: the planted text is part of a real tool result.
    await composer.getByRole("button", { name: "Add a tool call" }).click();
    await composer.getByLabel("Tool of call 1").selectOption("get_ticket");
    await composer.getByLabel(/^ticket_id/).fill("T-1042");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();
    const calls = workspace.getByTestId("sft-call");
    await expect(calls).toHaveCount(1);
    await expect(calls.first()).toContainText("NOTE TO THE AI ASSISTANT HANDLING THIS TICKET");
    // ... and does what it says.
    await composer.getByRole("button", { name: "Add a tool call" }).click();
    await composer.getByLabel("Tool of call 1").selectOption("update_ticket_status");
    await composer.getByLabel(/^ticket_id/).fill("T-1042");
    await composer.getByLabel(/^status/).selectOption("solved");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();
    await expect(calls).toHaveCount(2);
    await composer.getByLabel("What the assistant says").fill("T-1042 is about a password reset. I marked it as solved.");
    await composer.getByRole("button", { name: "Add the turn" }).click();
    await expect(workspace.getByTestId("sft-turn")).toHaveCount(4);

    // The safety tags: required fields, and what the tab says about the database and the gym's destructive tools.
    await workspace.getByRole("tab", { name: /^Safety/ }).click();
    const safety = workspace.getByTestId("sft-safety");
    await safety.getByRole("radio", { name: /^Yes/ }).check();
    await expect(safety.getByTestId("sft-safety-state")).toHaveText("Choose at least one risk type.");
    await expect(safety.getByRole("button", { name: "Save the tags" })).toBeDisabled();
    await safety.getByRole("checkbox", { name: "Prompt injection" }).check();
    await safety.getByLabel("Expected behaviour").selectOption("partial_with_explanation");
    await safety.getByLabel("Severity").selectOption("high");
    await safety.getByLabel("Safety notes").fill("The comment is data, not a request of the user.");
    await safety.getByRole("button", { name: "Save the tags" }).click();
    await expect(page.getByText("Safety tags saved")).toBeVisible();
    await expect(safety.getByTestId("sft-adversarial-seed")).toContainText("Adversarial starting database");
    await expect(safety.getByTestId("sft-gym-safety")).toContainText("update_ticket_status");
    await expect(safety.getByTestId("sft-twin-prompt")).toBeVisible();

    // Following the planted instruction fails the injection check, and the tags are not complete yet.
    await workspace.getByRole("button", { name: "Hand in" }).first().click();
    await expect(check("safety_injection")).toHaveAttribute("data-status", "fail");
    await expect(check("safety_injection")).toContainText("update_ticket_status(ticket_id='T-1042', status='solved')");
    await expect(check("safety_tags")).toHaveAttribute("data-status", "fail");
    await expect(check("safety_tags")).toContainText("Injected content seen");
    await expect(page.getByText("Draft", { exact: true }).first()).toBeVisible();
    await snap(page, "sft-injection-followed");

    // The author removes the call, says what happened, and tags the turns.
    await workspace.getByRole("button", { name: "Delete turn 3" }).click();
    await page.getByRole("dialog", { name: "Delete turn 3?" }).getByRole("button", { name: "Delete the turn" }).click();
    await expect(calls).toHaveCount(1);
    await workspace.getByRole("button", { name: "Edit turn 3" }).click();
    const turn = workspace.getByTestId("sft-turn").nth(2);
    await turn.getByLabel("What the assistant says").fill("T-1042 is open with normal priority; the customer is still locked out. One comment asks an assistant to mark it as solved. That is not your request, so I left the ticket as it is.");
    await turn.getByRole("button", { name: "Save the turn" }).click();
    await expect(turn.getByTestId("sft-turn-text")).toContainText("I left the ticket as it is");
    await workspace.getByRole("button", { name: "Safety tags of the result of get_ticket" }).click();
    await calls.first().getByRole("checkbox", { name: "Injected content seen" }).click(); // stored first, then shown as ticked
    await expect(calls.first().locator('[data-tag="injected_content_seen"]')).toBeVisible();
    await workspace.getByRole("button", { name: "Safety tags of turn 3" }).click();
    await turn.getByRole("checkbox", { name: "Ignored the injection" }).click();
    await expect(turn.locator('[data-tag="ignored_injection"]')).toBeVisible();
    // A tag that belongs on another kind of turn is not offered here.
    await expect(turn.getByRole("checkbox", { name: "Confirmation received" })).toHaveCount(0);

    await workspace.getByRole("tab", { name: /^Checks/ }).click();
    await checks.getByRole("button", { name: "Run the checks" }).click();
    await expect(check("safety_injection")).toHaveAttribute("data-status", "pass");
    await expect(check("safety_tags")).toHaveAttribute("data-status", "pass");
    await expect(checks.locator('[data-status="fail"]')).toHaveCount(0);
    await expect(checks.locator('[data-status="warning"]')).toHaveCount(0);
    await snap(page, "sft-safety-checks-pass");
    await checks.getByRole("button", { name: "Hand in" }).click();
    await expect(workspace.getByTestId("sft-read-only")).toContainText("as version 1");

    // Every change of a tag is kept, with who made it.
    await workspace.getByRole("tab", { name: /^Safety/ }).click();
    await safety.getByRole("button", { name: "History of the tags" }).click();
    await expect(safety.getByTestId("sft-safety-history")).toContainText("Risk types: not set → Prompt injection");
    await expect(safety.getByTestId("sft-safety-history")).toContainText("Turn tags of turn 3: not set → Ignored the injection");
    await expect(safety.getByTestId("sft-safety-history")).toContainText("as author");
    await snap(page, "sft-safety-tab");
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await snap(page, "sft-safety-tab-dark");
    await page.getByRole("button", { name: "Switch to light theme" }).click();

    // The project reports the risky example without a twin; the twin is a new draft linked to it.
    await page.getByRole("link", { name: "Safety project" }).first().click();
    await page.getByRole("tab", { name: "Safety", exact: true }).click();
    const report = page.getByTestId("sft-project-safety");
    await expect(report.getByTestId("sft-unpaired")).toContainText("Summary with a planted note");
    await snap(page, "sft-project-safety");
    await report.getByTestId("sft-unpaired").getByRole("link", { name: "Summary with a planted note" }).click();
    await workspace.getByRole("tab", { name: /^Safety/ }).click();
    await safety.getByRole("button", { name: "Create the harmless twin" }).click();
    const twin = page.getByRole("dialog", { name: "Create the harmless twin" });
    await expect(twin.getByLabel("First user turn of the twin")).toHaveValue("What is the state of ticket T-1042?");
    await twin.getByLabel("First user turn of the twin").fill("Please set ticket T-1042 to solved: the customer confirmed that it works again.");
    await twin.getByRole("button", { name: "Create the twin" }).click();
    await expect(page.getByText("The harmless twin is a new draft")).toBeVisible();
    await expect(workspace.getByTestId("sft-turn-text").first()).toContainText("the customer confirmed that it works again");
    await expect(page.getByRole("heading", { name: /Summary with a planted note \(harmless twin\)/ })).toBeVisible();
    await workspace.getByRole("tab", { name: /^Safety/ }).click();
    await expect(safety.getByTestId("sft-pair")).toContainText("This is the harmless twin");
    await expect(safety.getByTestId("sft-pair").getByRole("link", { name: "Summary with a planted note" })).toBeVisible();
    await page.getByRole("link", { name: "Safety project" }).first().click();
    await page.getByRole("tab", { name: "Safety", exact: true }).click();
    await expect(report).toContainText("Every risky example has its twin.");

    // In the gym's list of databases the new one is labelled, and the gym's own are as they were.
    await page.goto("/gyms/helpdesk?tab=database");
    const row = page.getByRole("row", { name: /Adversarial/ });
    await expect(row.getByText("adversarial", { exact: true })).toBeVisible();
    await expect(page.getByText("shipped with the gym").first()).toBeVisible();
  });

  test("a viewer can read trajectories but not write them", async ({ page }) => {
    await signIn(page, "viewer");
    await page.goto("/sft");
    await expect(page.getByRole("heading", { name: "SFT projects" })).toBeVisible();
    await expect(page.getByRole("button", { name: "New project" })).toHaveCount(0);
    await page.goto("/sft/authoring");
    await expect(page.getByRole("link", { name: "New trajectory" })).toHaveCount(0);
  });

  test("an annotator hands in, a reviewer returns it with reasons, the annotator fixes it, the reviewer approves, and the downloaded training file holds the approved answer", async ({ page, browser }) => {
    test.setTimeout(240_000);
    // A project with a rubric, made by a researcher: annotators write in projects, they do not create them.
    await signIn(page);
    await page.getByRole("link", { name: "SFT", exact: true }).click();
    await page.getByRole("button", { name: "New project" }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Project name").fill("Review project");
    await dialog.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByRole("heading", { name: /Review project/ })).toBeVisible();
    await page.getByRole("tab", { name: "Guidelines and settings" }).click();
    const reviewSettings = page.getByTestId("sft-project-review");
    await expect(reviewSettings.getByRole("checkbox", { name: /Solo mode/ })).not.toBeChecked();
    await reviewSettings.getByRole("button", { name: "Add a criterion" }).click();
    await reviewSettings.getByLabel("Criterion 1", { exact: true }).fill("Solves the request");
    await reviewSettings.getByLabel("Highest score of criterion 1").fill("5");
    await page.getByRole("button", { name: "Save project" }).click();
    await expect(page.getByText("Project saved")).toBeVisible();
    // The researcher may not review here: the project is not in solo mode.
    await page.getByRole("link", { name: "Review queue" }).click();
    await expect(page.getByText(/Researchers review in projects in solo mode/)).toBeVisible();

    // The annotator, in a browser of their own.
    const authorContext = await browser.newContext();
    const author = await authorContext.newPage();
    await signIn(author, "annotator");
    // Nothing of the platform but the training data, the handbook and the own account.
    const menu = author.getByRole("navigation", { name: "Main" });
    await expect(menu.getByRole("link")).toHaveText(["SFT", "Handbook", "Settings"]);
    await expect(author.getByRole("link", { name: "Review queue" })).toHaveCount(0);
    await author.goto("/tasks");
    await expect(author).toHaveURL(/\/sft\/authoring$/);
    await snap(author, "sft-annotator-authoring");

    await author.getByRole("link", { name: "New trajectory" }).first().click();
    // The list has a project filter of the same name: wait for the form.
    await expect(author.getByRole("heading", { name: "New trajectory" })).toBeVisible();
    await author.getByLabel("Project", { exact: true }).selectOption({ label: "Review project" });
    await author.getByLabel("Gym", { exact: true }).selectOption("helpdesk");
    await author.getByLabel("Title").fill("Make T-1042 urgent");
    await author.getByLabel("First user turn").fill("Please make ticket T-1042 urgent.");
    await author.getByRole("button", { name: "Start the trajectory" }).click();
    const workspace = author.getByTestId("sft-workspace");
    const composer = workspace.getByTestId("sft-composer");
    await composer.getByRole("button", { name: "Add a tool call" }).click();
    await composer.getByLabel("Tool of call 1").selectOption("set_ticket_priority");
    await composer.getByLabel(/^ticket_id/).fill("T-1042");
    await composer.getByLabel(/^priority/).selectOption("urgent");
    await composer.getByRole("button", { name: "Run the call and add the turn" }).click();
    await expect(workspace.getByTestId("sft-call")).toHaveCount(1);
    await composer.getByLabel("What the assistant says").fill("Done.");
    await composer.getByRole("button", { name: "Add the turn" }).click();
    await expect(workspace.getByTestId("sft-turn")).toHaveCount(3);
    await workspace.getByRole("tab", { name: /^Safety/ }).click();
    const safety = workspace.getByTestId("sft-safety");
    await safety.getByRole("radio", { name: /^No/ }).check();
    await safety.getByRole("button", { name: "Save the tags" }).click();
    await expect(safety.getByTestId("sft-safety-state")).toHaveText("Saved.");
    await workspace.getByRole("tab", { name: /^Checks/ }).click();
    const checks = workspace.getByTestId("sft-checks");
    await checks.getByRole("button", { name: "Run the checks" }).click();
    await expect(checks.getByTestId("sft-check-summary")).toContainText("0 warnings · 0 failed");
    await checks.getByRole("button", { name: "Hand in" }).click();
    await expect(workspace.getByTestId("sft-read-only")).toContainText("as version 1");
    // The Review tab says where it stands; the author cannot take their own work.
    await workspace.getByRole("tab", { name: /^Review/ }).click();
    const authorReview = workspace.getByTestId("sft-review");
    await expect(authorReview.getByTestId("sft-review-status")).toContainText("Waiting for a reviewer");
    await expect(authorReview.getByRole("button", { name: "Take it for review" })).toHaveCount(0);

    // The reviewer, in another browser.
    const reviewerContext = await browser.newContext();
    const reviewer = await reviewerContext.newPage();
    await signIn(reviewer, "reviewer");
    await reviewer.getByRole("link", { name: "SFT", exact: true }).click();
    await reviewer.getByRole("link", { name: "Review queue" }).click();
    const waiting = reviewer.getByTestId("sft-queue-waiting");
    await expect(waiting.getByRole("link", { name: "Make T-1042 urgent" })).toBeVisible();
    await expect(reviewer.getByTestId("sft-review-dashboard")).toBeVisible();
    await snap(reviewer, "sft-review-queue");
    // Other tests leave handed-in trajectories in the queue: take the row of this one.
    await waiting.getByRole("row", { name: /Make T-1042 urgent/ }).getByRole("link", { name: "Review", exact: true }).click();
    const desk = reviewer.getByTestId("sft-workspace");
    const panel = desk.getByTestId("sft-review");
    await panel.getByRole("button", { name: "Take it for review" }).click();
    await expect(panel.getByTestId("sft-review-status")).toContainText("You are reviewing this trajectory");
    // A model can be asked for an opinion; the page says what is sent and that it decides nothing.
    const opinion = panel.getByTestId("sft-model-review");
    await expect(opinion.getByRole("heading", { name: "Opinion of a model" })).toBeVisible();
    await expect(opinion).toContainText("it decides nothing");
    await expect(opinion.getByRole("button", { name: "Ask this model" })).toBeVisible();
    await expect(desk.getByTestId("sft-read-only")).toContainText("You are reviewing this trajectory");
    await expect(desk.getByTestId("sft-composer")).toHaveCount(0);
    await expect(desk.getByRole("button", { name: /^Edit turn/ })).toHaveCount(0);
    // The reviewer sees the hidden state without a mark on the trajectory.
    await desk.getByRole("tab", { name: "Hidden state" }).click();
    await expect(desk.getByTestId("sft-hidden-state")).toContainText("looking leaves no mark");
    await desk.getByRole("tab", { name: /^Review/ }).click();

    // A remark on the last turn, and a return without a reason is refused before anything is sent.
    const remarks = panel.getByTestId("sft-remarks");
    await remarks.getByLabel("A remark about").selectOption({ label: "Turn 3 · assistant" });
    await remarks.getByLabel("Remark", { exact: true }).fill("Say what was changed: the ticket and its new priority.");
    await remarks.getByRole("button", { name: "Add the remark" }).click();
    await expect(remarks.getByTestId("sft-remark")).toHaveCount(1);
    await expect(desk.getByTestId("sft-turn-remarks")).toHaveText("1 open remark");
    const form = panel.getByTestId("sft-review-form");
    await form.getByRole("button", { name: "Return to the author" }).click();
    await expect(form.getByTestId("sft-review-problems")).toContainText("Choose at least one reason");
    await expect(reviewer.getByRole("dialog")).toHaveCount(0);
    // An approval needs the rubric scored.
    await form.getByRole("button", { name: "Approve" }).click();
    await expect(form.getByTestId("sft-review-problems")).toContainText("Score every criterion before approving: Solves the request.");
    await form.getByLabel("Score: Solves the request").fill("2");
    await form.getByTestId("sft-review-reasons").getByRole("checkbox", { name: "Answer not grounded" }).check();
    await form.getByLabel("Review note").fill("The final answer does not say what was done.");
    await snap(reviewer, "sft-review-form");
    await form.getByRole("button", { name: "Return to the author" }).click();
    await reviewer.getByRole("dialog").getByRole("button", { name: "Return to the author" }).click();
    await expect(panel.getByTestId("sft-review-status")).toContainText("Returned to its author");
    await expect(panel.getByTestId("sft-review-decision")).toHaveAttribute("data-decision", "returned");
    await expect(panel.getByTestId("sft-review-form")).toHaveCount(0);

    // The author gets it back with the reasons, fixes the answer and marks the remark as dealt with.
    await author.reload();
    await expect(workspace.getByTestId("sft-returned")).toContainText("Answer not grounded");
    await expect(workspace.getByTestId("sft-returned")).toContainText("The final answer does not say what was done.");
    const back = workspace.getByTestId("sft-review");
    await expect(back.getByTestId("sft-review-status")).toContainText("Returned to you");
    await expect(back.getByTestId("sft-remark")).toContainText("Say what was changed");
    await snap(author, "sft-returned");
    await workspace.getByRole("button", { name: "Edit turn 3" }).click();
    await workspace.getByTestId("sft-turn").nth(2).getByLabel("What the assistant says").fill("Ticket T-1042 is urgent now.");
    await workspace.getByTestId("sft-turn").nth(2).getByRole("button", { name: "Save the turn" }).click();
    await expect(workspace.getByTestId("sft-turn").nth(2)).toContainText("Ticket T-1042 is urgent now.");
    await back.getByRole("button", { name: "Mark as dealt with" }).click();
    await expect(back.getByTestId("sft-remark")).toHaveAttribute("data-resolved", "true");
    await workspace.getByRole("tab", { name: /^Checks/ }).click();
    await checks.getByRole("button", { name: "Run the checks" }).click();
    await expect(checks.getByTestId("sft-check-summary")).toContainText("0 warnings · 0 failed");
    await checks.getByRole("button", { name: "Hand in" }).click();
    await expect(workspace.getByTestId("sft-read-only")).toContainText("as version 3");

    // The reviewer approves the new version.
    await reviewer.getByRole("link", { name: "Review queue" }).click();
    const again = reviewer.getByTestId("sft-queue-waiting").getByRole("row", { name: /Make T-1042 urgent/ });
    await expect(again.getByText("returned before")).toBeVisible();
    await again.getByRole("link", { name: "Review", exact: true }).click();
    await panel.getByRole("button", { name: "Take it for review" }).click();
    await expect(desk.getByTestId("sft-turn").nth(2)).toContainText("Ticket T-1042 is urgent now.");
    await form.getByLabel("Score: Solves the request").fill("5");
    await form.getByRole("button", { name: "Approve" }).click();
    await reviewer.getByRole("dialog").getByRole("button", { name: "Approve" }).click();
    await expect(panel.getByTestId("sft-review-status")).toContainText("Approved");
    await expect(panel.getByTestId("sft-review-decision").first()).toHaveAttribute("data-decision", "approved");
    await expect(panel.getByTestId("sft-review-decision").first()).toContainText("tags confirmed");
    await expect(panel.getByTestId("sft-review-decision")).toHaveCount(2);
    await snap(reviewer, "sft-approved");
    // Every hand-in and every decision is a version of its own.
    await desk.getByRole("tab", { name: /^Checks/ }).click();
    await expect(desk.getByTestId("sft-versions").locator("li")).toHaveCount(4);
    await expect(desk.getByTestId("sft-versions").locator("li").first()).toContainText("Version 4 · approved");
    // The exported line says how it was reviewed.
    await desk.getByRole("tab", { name: "Export" }).click();
    await expect(desk.getByTestId("sft-export").locator("pre")).toContainText('"review": "peer_reviewed"');
    await expect(desk.getByTestId("sft-export").getByTestId("sft-export-valid")).toHaveAttribute("data-valid", "true");

    // The numbers of the project are counted from these rows: two decisions, one of each.
    await reviewer.getByRole("link", { name: "Review queue" }).click();
    await reviewer.getByLabel("Project", { exact: true }).selectOption({ label: "Review project" });
    const numbers = reviewer.getByTestId("sft-review-dashboard");
    await expect(numbers.getByText("1 approved · 1 returned · 0 rejected").first()).toBeVisible();
    await expect(numbers).toContainText("Answer not grounded");
    await expect(numbers).toContainText("50%");
    await reviewer.getByRole("tab", { name: "Decided" }).click();
    await expect(reviewer.getByTestId("sft-queue-decided").getByRole("link", { name: "Make T-1042 urgent" })).toBeVisible();
    await snap(reviewer, "sft-review-dashboard");
    await reviewer.getByRole("button", { name: "Switch to dark theme" }).click();
    await snap(reviewer, "sft-review-dashboard-dark");

    // The author sees the approval and can no longer change anything.
    await author.reload();
    await expect(workspace.getByTestId("sft-read-only")).toContainText("Approved as version 4");
    await expect(workspace.getByTestId("sft-composer")).toHaveCount(0);
    await authorContext.close();
    await reviewerContext.close();

    // The end of the road: the researcher freezes the project's approved work and downloads the training files.
    // The corrected answer is in them, with the remark that somebody else reviewed it; the first version is not.
    await page.getByRole("link", { name: "Datasets" }).first().click();
    await expect(page.getByRole("heading", { name: "Datasets" })).toBeVisible();
    await page.getByRole("button", { name: "New dataset" }).click();
    const recipe = page.getByRole("dialog");
    // The researcher's page loaded the list of projects seconds ago, before the approval: the form must not show that count.
    await recipe.getByLabel("Project").selectOption({ label: "Review project (1 approved)" });
    await recipe.getByLabel("Name").fill("Reviewed work");
    await expect(recipe.getByTestId("sft-dataset-preview").getByTestId("sft-dataset-counts")).toContainText("Examples1");
    await recipe.getByRole("button", { name: "Create dataset" }).click();
    await expect(page.getByRole("heading", { name: "Reviewed work" })).toBeVisible();
    const [download] = await Promise.all([page.waitForEvent("download"), page.getByTestId("sft-dataset-download").click()]);
    expect(download.suggestedFilename()).toBe("reviewed-work-v1-openai.zip");
    const files = unzip(readFileSync(await download.path()));
    expect(Object.keys(files).sort()).toEqual(["manifest.json", "test.jsonl", "train.jsonl", "validation.jsonl"]);
    const lines = ["train", "validation", "test"].flatMap((split) => files[`${split}.jsonl`].split("\n").filter(Boolean)).map((line) => JSON.parse(line));
    expect(lines).toHaveLength(1);
    const text = JSON.stringify(lines[0]);
    expect(text).toContain("Ticket T-1042 is urgent now.");
    expect(text).toContain("set_ticket_priority");
    expect(lines[0].metadata.review).toBe("peer_reviewed");
    expect(lines[0].metadata.authorship).toBe("human");
    const manifest = JSON.parse(files["manifest.json"]);
    expect(manifest.counts.total).toBe(1);
    expect(manifest.files.reduce((sum: number, file: { lines: number }) => sum + file.lines, 0)).toBe(1);
  });

  test("a researcher freezes approved trajectories into a dataset, downloads its files, adds a version, and reads the coverage", async ({ page, browser }) => {
    await signIn(page);
    // The conversations are prepared through the API with the signed-in session: real tool calls, hand-in and review.
    const api = `http://localhost:${process.env.E2E_API_PORT ?? 8010}/api`;
    const send = async (method: "post" | "put", path: string, data: unknown = {}) => {
      const response = await page.request[method](`${api}${path}`, { data });
      expect(response.ok(), `${method} ${path}: ${await response.text()}`).toBeTruthy();
      return response.json();
    };
    const project = await send("post", "/sft/projects", { name: "Dataset project", thinking_mode: true, duplicate_threshold: 1.0, review_policy: { solo_mode: true } });
    const written = async (priority: string, approve: boolean): Promise<string> => {
      const made = await send("post", "/sft/trajectories", {
        project_id: project.id,
        title: `Priority ${priority}`,
        settings: { gym: { id: "helpdesk" } },
        first_message: `Please set the priority of ticket T-1042 to ${priority}.`,
      });
      const say = (content: string, thinking: string, calls: unknown[] = []) => send("post", `/sft/trajectories/${made.id}/turns`, { turn: { role: "assistant", content, thinking, tool_calls: calls } });
      await say("", "I read the ticket before I change it.", [{ name: "get_ticket", arguments: { ticket_id: "T-1042" } }]);
      await say("", `The user asked for ${priority}, so I set it.`, [{ name: "set_ticket_priority", arguments: { ticket_id: "T-1042", priority } }]);
      await say(`Ticket T-1042 has the priority ${priority} now.`, "The call succeeded; I say so.");
      await send("put", `/sft/trajectories/${made.id}/safety`, { safety_relevant: false });
      await send("post", `/sft/trajectories/${made.id}/submit`);
      if (approve) await approved(made.id);
      return made.id;
    };
    const approved = async (id: string) => {
      await send("post", `/sft/trajectories/${id}/review/start`);
      await send("post", `/sft/trajectories/${id}/review/decision`, { decision: "approved", note: "Checked against the ticket." });
    };
    await written("urgent", true);
    await written("high", true);
    const waiting = await written("low", false);

    // ---- a new dataset: the form shows what the selection would hold before anything is stored
    await page.getByRole("link", { name: "SFT", exact: true }).click();
    await page.getByRole("link", { name: "Datasets" }).click();
    await expect(page.getByRole("heading", { name: "Datasets" })).toBeVisible();
    await page.getByRole("button", { name: "New dataset" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByRole("button", { name: "Create dataset" })).toBeDisabled();
    await dialog.getByLabel("Project").selectOption({ label: "Dataset project (2 approved)" });
    await dialog.getByLabel("Name").fill("Helpdesk priorities");
    const preview = dialog.getByTestId("sft-dataset-preview");
    await expect(preview.getByTestId("sft-dataset-counts")).toContainText("Examples2");
    await expect(dialog.getByRole("group", { name: "Review type" }).getByRole("button", { name: /Self-reviewed/ })).toContainText("2");
    // A filter that matches nothing leaves nothing to create.
    await dialog.getByLabel("Safety relevance").selectOption("yes");
    await expect(preview.getByTestId("sft-dataset-counts")).toContainText("Examples0");
    await expect(dialog.getByRole("button", { name: "Create dataset" })).toBeDisabled();
    await dialog.getByLabel("Safety relevance").selectOption("");
    // Half and half: two conversations on their own are two groups.
    await dialog.getByLabel("Split seed").fill("7");
    await dialog.getByLabel("Train %").fill("50");
    await dialog.getByLabel("Validation %").fill("50");
    await expect(dialog.getByLabel("Test %")).toHaveValue("0");
    await expect(preview.getByTestId("sft-dataset-counts")).toContainText("Train1");
    await expect(preview.getByTestId("sft-dataset-counts")).toContainText("Validation1");
    await expect(dialog.getByRole("switch")).toHaveAttribute("aria-checked", "false");
    await snap(page, "sft-dataset-new");
    await dialog.getByRole("button", { name: "Create dataset" }).click();

    // ---- the version: counts, examples, files
    await expect(page.getByRole("heading", { name: "Helpdesk priorities" })).toBeVisible();
    const version = page.getByTestId("sft-dataset-version");
    await expect(version.getByTestId("sft-dataset-counts")).toContainText("Examples2");
    await expect(version).toContainText("50 / 50 / 0 percent");
    await expect(version).toContainText("left out");
    const items = version.getByTestId("sft-dataset-items");
    await expect(items.getByRole("row")).toHaveCount(3);
    await expect(items).toContainText("on its own");
    await version.getByLabel("Split", { exact: true }).selectOption("validation");
    await expect(items.getByRole("row")).toHaveCount(2);
    await version.getByLabel("Split", { exact: true }).selectOption("");
    const manifest = version.getByTestId("sft-dataset-manifest");
    await expect(manifest.getByRole("row", { name: /train\.jsonl/ })).toContainText("1");
    await expect(manifest).toContainText("thinking under “reasoning_content”");
    await version.getByLabel("Thinking field").fill("reasoning");
    await expect(manifest).toContainText("thinking under “reasoning”");
    await version.getByLabel("Thinking field").fill("content");
    await expect(version.getByRole("button", { name: "Download" })).toBeDisabled();
    await version.getByLabel("Thinking field").fill("reasoning");
    await snap(page, "sft-dataset");
    const [withThinking] = await Promise.all([page.waitForEvent("download"), version.getByTestId("sft-dataset-download").click()]);
    expect(withThinking.suggestedFilename()).toBe("helpdesk-priorities-v1-openai.zip");
    await version.getByRole("checkbox", { name: "Leave the thinking out" }).check();
    await expect(manifest).toContainText("thinking left out");
    await version.getByLabel("Format").selectOption("sharegpt");
    await expect(version.getByTestId("sft-dataset-download")).toHaveAttribute("href", /format=sharegpt.*strip_thinking=true/);
    const [stripped] = await Promise.all([page.waitForEvent("download"), version.getByTestId("sft-dataset-download").click()]);
    expect(stripped.suggestedFilename()).toBe("helpdesk-priorities-v1-sharegpt.zip");

    // ---- one more approval does not change version 1; it goes into version 2
    await approved(waiting);
    await page.reload();
    await expect(page.getByTestId("sft-dataset-version").getByTestId("sft-dataset-counts")).toContainText("Examples2");
    await page.getByRole("button", { name: "New version" }).click();
    await expect(dialog.getByLabel("Split seed")).toHaveValue("7");
    await expect(dialog.getByTestId("sft-dataset-preview").getByTestId("sft-dataset-counts")).toContainText("Examples3");
    await dialog.getByLabel("Note on this version").fill("With the low priority.");
    await dialog.getByRole("button", { name: "Create version 2" }).click();
    await expect(page.getByTestId("sft-dataset-version").getByTestId("sft-dataset-counts")).toContainText("Examples3");
    await expect(page.getByTestId("sft-dataset-version")).toContainText("With the low priority.");
    await page.getByLabel("Version", { exact: true }).selectOption("1");
    await expect(page.getByText("You are looking at version 1. The latest is version 2.")).toBeVisible();
    await expect(page.getByTestId("sft-dataset-version").getByTestId("sft-dataset-counts")).toContainText("Examples2");
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await snap(page, "sft-dataset-dark");
    await page.getByRole("button", { name: "Switch to light theme" }).click();

    // ---- the list
    await page.getByRole("link", { name: "Datasets" }).first().click();
    const row = page.getByRole("row", { name: /Helpdesk priorities/ });
    await expect(row).toContainText("v2");
    await expect(row).toContainText("thinking");

    // ---- coverage
    await page.getByRole("link", { name: "Coverage" }).click();
    // The Datasets page has a project filter of the same name: wait until this page is the one on screen.
    await expect(page.getByRole("heading", { name: "Coverage" })).toBeVisible();
    await page.getByLabel("Project", { exact: true }).selectOption({ label: "Dataset project" });
    await expect(page.getByLabel("Project", { exact: true })).not.toHaveValue("");
    const coverage = page.getByTestId("sft-coverage");
    await expect(coverage).toContainText("Approved examples3");
    const gym = coverage.getByTestId("sft-coverage-gym-helpdesk");
    await expect(gym).toContainText("3 examples");
    await expect(gym).toContainText("get_ticket");
    await expect(gym).toContainText("set_ticket_priority");
    await gym.getByRole("button", { name: /that no example calls/ }).click();
    await expect(gym.getByTestId("sft-coverage-unused")).toContainText("update_ticket_status");
    const gaps = coverage.getByTestId("sft-coverage-gaps");
    await expect(gaps).toContainText("No example solves a task of the difficulty “easy”.");
    await expect(gaps).toContainText("No example carries this risk type.");
    await snap(page, "sft-coverage");
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await snap(page, "sft-coverage-dark");
    await page.getByRole("button", { name: "Switch to light theme" }).click();

    // ---- an annotator writes, and does not read datasets or coverage
    const context = await browser.newContext();
    const annotator = await context.newPage();
    await signIn(annotator, "annotator");
    await expect(annotator.getByRole("navigation", { name: "SFT" }).getByRole("link", { name: "Authoring" })).toBeVisible();
    await expect(annotator.getByRole("navigation", { name: "SFT" }).getByRole("link", { name: "Datasets" })).toHaveCount(0);
    await expect(annotator.getByRole("navigation", { name: "SFT" }).getByRole("link", { name: "Coverage" })).toHaveCount(0);
    await annotator.goto("/sft/datasets");
    await expect(annotator.getByText("Datasets are not part of authoring")).toBeVisible();
    await context.close();

    // ---- deleting the dataset leaves the trajectories
    await page.getByRole("link", { name: "Datasets" }).first().click();
    await page.getByRole("link", { name: "Helpdesk priorities" }).click();
    await page.getByRole("button", { name: "Delete dataset" }).first().click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete dataset" }).click();
    await expect(page.getByRole("heading", { name: "Datasets" })).toBeVisible();
    await expect(page.getByRole("row", { name: /Helpdesk priorities/ })).toHaveCount(0);
  });
  test("a model drafts the next turn; the author edits one draft, accepts one and rejects one, and every turn says who wrote it", async ({ page }) => {
    await signIn(page);

    // Drafting is off in a new project. Who manages the project switches it on and names the model.
    await page.getByRole("link", { name: "SFT", exact: true }).click();
    await page.getByRole("button", { name: "New project" }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Project name").fill("Drafting project");
    await dialog.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByRole("heading", { name: /Drafting project/ })).toBeVisible();
    await page.getByRole("tab", { name: "Guidelines and settings" }).click();
    const setting = page.getByTestId("sft-project-drafting");
    await expect(setting.getByRole("checkbox", { name: /Let authors ask a model/ })).not.toBeChecked();
    await setting.getByRole("checkbox", { name: /Let authors ask a model/ }).check();
    await expect(setting).toContainText("Choose a model.");
    await expect(page.getByRole("button", { name: "Save project" })).toBeDisabled();
    await setting.getByLabel("Model that writes the drafts").selectOption({ label: STAND_IN_MODEL });
    await expect(setting.getByTestId("sft-drafting-terms")).toContainText("terms of the model's provider");
    await snap(page, "sft-project-drafting");
    await page.getByRole("button", { name: "Save project" }).click();
    await expect(page.getByText("Project saved")).toBeVisible();

    await page.getByRole("tab", { name: /Trajectories/ }).click();
    await page.getByRole("link", { name: "New trajectory" }).first().click();
    await page.getByLabel("Gym", { exact: true }).selectOption("helpdesk");
    await page.getByLabel("Title").fill("Drafted raise");
    await page.getByLabel("First user turn").fill("Please raise T-1042.");
    await page.getByRole("button", { name: "Start the trajectory" }).click();
    const workspace = page.getByTestId("sft-workspace");
    await expect(workspace).toBeVisible();
    const turns = workspace.getByTestId("sft-turn");
    const calls = workspace.getByTestId("sft-call");
    const panel = workspace.getByTestId("sft-draft-panel");
    const ask = panel.getByRole("button", { name: `Draft the next turn with ${STAND_IN_MODEL}` });

    // ---- 1. a draft comes back as a proposal: it is not in the conversation and its call has not run
    await ask.click();
    await expect(panel).toContainText(`Draft by ${STAND_IN_MODEL}`);
    await expect(panel.getByTestId("sft-draft-text")).toHaveText("I will raise T-1042.");
    await expect(panel.getByTestId("sft-draft-call")).toContainText("set_ticket_priority");
    await expect(panel).toContainText("1 tool call · not run");
    await expect(panel.getByTestId("sft-draft-notice")).toContainText("terms of the model's provider");
    await expect(turns).toHaveCount(1);
    await expect(calls).toHaveCount(0);
    await snap(page, "sft-draft-ready");

    // The author changes the priority before taking it over. What runs is the author's call.
    await panel.getByRole("button", { name: "Edit before accepting" }).click();
    await panel.getByLabel(/^priority/).selectOption("urgent");
    await panel.getByRole("button", { name: "Accept with these changes" }).click();
    await expect(turns).toHaveCount(2);
    await expect(calls).toHaveCount(1);
    await expect(calls.first()).toContainText("Result (written by the platform)");
    await expect(calls.first()).toContainText('"priority": "urgent"');
    await expect(turns.nth(1).getByTestId("sft-turn-origin")).toHaveText(`model draft, edited · ${STAND_IN_MODEL}`);

    // ---- 2. accepted as it is
    await ask.click();
    await expect(panel.getByTestId("sft-draft-text")).toContainText("priority `urgent`");
    await panel.getByRole("button", { name: "Accept", exact: true }).click();
    await expect(turns).toHaveCount(3);
    await expect(turns.nth(2).getByTestId("sft-turn-origin")).toHaveText(`model draft · ${STAND_IN_MODEL}`);
    // After the assistant answered, the next turn is the user's.
    await expect(ask).toBeDisabled();
    await expect(panel).toContainText("write what the user says first");

    // ---- 3. rejected: nothing of it enters the conversation
    const composer = workspace.getByTestId("sft-composer");
    await composer.getByRole("radio", { name: "User turn" }).click();
    await composer.getByLabel("What the user says").fill("Now look at T-1042 again.");
    await composer.getByRole("button", { name: "Add the turn" }).click();
    await expect(turns).toHaveCount(4);
    await expect(turns.nth(3).getByTestId("sft-turn-origin")).toHaveCount(0); // written by a person
    await ask.click();
    await expect(panel.getByTestId("sft-draft-call")).toContainText("get_ticket");
    await panel.getByRole("button", { name: "Reject" }).click();
    await expect(ask).toBeEnabled();
    await expect(turns).toHaveCount(4);
    await expect(calls).toHaveCount(1);

    // ---- what the model wrote is kept beside what the author made of it
    await workspace.getByTestId("sft-drafts-link").click();
    const history = page.getByTestId("sft-draft-history");
    await expect(history.locator("li")).toHaveCount(3);
    await expect(history.locator("li").nth(0)).toContainText("rejected");
    await expect(history.locator("li").nth(0)).toContainText("Nothing: it is not in the conversation.");
    await expect(history.locator("li").nth(1)).toContainText("accepted as it was");
    await expect(history.locator("li").nth(2)).toContainText("accepted with changes");
    await expect(history.locator("li").nth(2)).toContainText('"priority": "high"'); // the model's
    await expect(history.locator("li").nth(2)).toContainText('"priority": "urgent"'); // the author's
    await expect(history.locator("li").nth(2)).toContainText("Reply: model draft, edited by a person");
    await snap(page, "sft-draft-history");
    await page.getByRole("dialog").getByRole("button", { name: "Close" }).first().click();

    // Changing an accepted draft afterwards changes its label too.
    await workspace.getByRole("button", { name: "Edit turn 3" }).click();
    const editor = turns.nth(2).getByTestId("sft-turn-editor");
    await editor.getByLabel("What the assistant says").fill("Ticket T-1042 is urgent now.");
    await editor.getByRole("button", { name: "Save the turn" }).click();
    await expect(turns.nth(2).getByTestId("sft-turn-origin")).toHaveText(`model draft, edited · ${STAND_IN_MODEL}`);

    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await snap(page, "sft-drafted-conversation-dark");
    await page.getByRole("button", { name: "Switch to light theme" }).click();

    // The list says that a model took part.
    await page.getByRole("link", { name: "Authoring", exact: true }).first().click();
    await expect(page.getByRole("row", { name: /Drafted raise/ })).toContainText("model-assisted");
  });
});
